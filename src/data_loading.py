"""
data_loading.py
----------------
Stage 4 — Loading
Writes the transformed dimension and fact tables into a SQLite database
using a star-schema design. Also runs the analytical SQL queries and
saves their results as CSV reports.
"""

import os
import logging
import sqlite3
import pandas as pd

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH  = os.path.join(BASE_DIR, "data", "database", "ecommerce.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

REPORT_DIR = os.path.join(BASE_DIR, "data", "processed")


# ══════════════════════════════════════════════════════════════════════════════
#  SCHEMA DDL
# ══════════════════════════════════════════════════════════════════════════════
DDL = """
-- ── Dimension: Customers ────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS dim_customers (
    customer_id          TEXT PRIMARY KEY,
    name                 TEXT,
    email                TEXT,
    city                 TEXT,
    state                TEXT,
    segment              TEXT,
    age                  INTEGER,
    age_group            TEXT,
    signup_date          TEXT,
    customer_since_year  INTEGER,
    tenure_days          INTEGER
);

-- ── Dimension: Products ─────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS dim_products (
    product_id    TEXT PRIMARY KEY,
    product_name  TEXT,
    category      TEXT,
    sub_category  TEXT,
    brand         TEXT,
    cost_price    REAL,
    sell_price    REAL,
    margin_pct    REAL,
    price_tier    TEXT,
    stock         INTEGER
);

-- ── Fact: Orders ────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS fact_orders (
    order_id          TEXT PRIMARY KEY,
    customer_id       TEXT,
    product_id        TEXT,
    order_date        TEXT,
    order_year        INTEGER,
    order_month       INTEGER,
    order_quarter     INTEGER,
    order_week        INTEGER,
    order_day_of_week TEXT,
    order_month_name  TEXT,
    year_month        TEXT,
    quantity          INTEGER,
    unit_price        REAL,
    discount          REAL,
    discount_amount   REAL,
    subtotal          REAL,
    tax               REAL,
    total_amount      REAL,
    revenue           REAL,
    net_revenue       REAL,
    status            TEXT,
    payment_method    TEXT,
    channel           TEXT,
    shipping_city     TEXT,
    category          TEXT,
    price_tier        TEXT,
    segment           TEXT,
    is_outlier        INTEGER,
    FOREIGN KEY (customer_id) REFERENCES dim_customers (customer_id),
    FOREIGN KEY (product_id)  REFERENCES dim_products  (product_id)
);
"""

# ── Analytical queries ─────────────────────────────────────────────────────────
QUERIES = {
    # Q1 — Overall KPIs
    "overall_kpis": """
        SELECT
            COUNT(DISTINCT order_id)   AS total_orders,
            COUNT(DISTINCT customer_id) AS unique_customers,
            ROUND(SUM(revenue), 2)     AS total_revenue,
            ROUND(AVG(revenue), 2)     AS avg_order_value,
            ROUND(SUM(quantity), 0)    AS units_sold
        FROM fact_orders
        WHERE status = 'Delivered';
    """,

    # Q2 — Monthly revenue trend
    "monthly_revenue": """
        SELECT
            year_month,
            COUNT(order_id)            AS order_count,
            ROUND(SUM(revenue), 2)     AS revenue,
            ROUND(AVG(revenue), 2)     AS avg_order_value
        FROM fact_orders
        WHERE status = 'Delivered'
        GROUP BY year_month
        ORDER BY year_month;
    """,

    # Q3 — Top 10 customers by revenue
    "top_10_customers": """
        SELECT
            fo.customer_id,
            dc.name,
            dc.city,
            dc.segment,
            COUNT(fo.order_id)         AS order_count,
            ROUND(SUM(fo.revenue), 2)  AS total_spent,
            ROUND(AVG(fo.revenue), 2)  AS avg_order_value
        FROM fact_orders fo
        JOIN dim_customers dc ON fo.customer_id = dc.customer_id
        WHERE fo.status = 'Delivered'
        GROUP BY fo.customer_id
        ORDER BY total_spent DESC
        LIMIT 10;
    """,

    # Q4 — Best-selling products by revenue
    "top_products_revenue": """
        SELECT
            fo.product_id,
            dp.product_name,
            dp.category,
            dp.price_tier,
            SUM(fo.quantity)           AS units_sold,
            ROUND(SUM(fo.revenue), 2)  AS total_revenue
        FROM fact_orders fo
        JOIN dim_products dp ON fo.product_id = dp.product_id
        WHERE fo.status = 'Delivered'
        GROUP BY fo.product_id
        ORDER BY total_revenue DESC
        LIMIT 10;
    """,

    # Q5 — Revenue by category
    "revenue_by_category": """
        SELECT
            category,
            COUNT(order_id)            AS order_count,
            SUM(quantity)              AS units_sold,
            ROUND(SUM(revenue), 2)     AS total_revenue,
            ROUND(AVG(revenue), 2)     AS avg_order_value
        FROM fact_orders
        WHERE status = 'Delivered'
        GROUP BY category
        ORDER BY total_revenue DESC;
    """,

    # Q6 — Revenue by customer segment
    "revenue_by_segment": """
        SELECT
            segment,
            COUNT(DISTINCT customer_id) AS customers,
            COUNT(order_id)             AS orders,
            ROUND(SUM(revenue), 2)      AS total_revenue,
            ROUND(AVG(revenue), 2)      AS avg_order_value
        FROM fact_orders
        WHERE status = 'Delivered'
        GROUP BY segment
        ORDER BY total_revenue DESC;
    """,

    # Q7 — Order status distribution
    "order_status": """
        SELECT
            status,
            COUNT(order_id)                                    AS count,
            ROUND(100.0 * COUNT(order_id) / SUM(COUNT(order_id))
                  OVER (), 2)                                  AS pct
        FROM fact_orders
        GROUP BY status
        ORDER BY count DESC;
    """,

    # Q8 — Payment method preference
    "payment_methods": """
        SELECT
            payment_method,
            COUNT(order_id)            AS order_count,
            ROUND(SUM(revenue), 2)     AS total_revenue
        FROM fact_orders
        WHERE status = 'Delivered'
        GROUP BY payment_method
        ORDER BY order_count DESC;
    """,

    # Q9 — Quarter-over-quarter growth
    "quarterly_growth": """
        SELECT
            order_year,
            order_quarter,
            ROUND(SUM(revenue), 2) AS quarterly_revenue,
            ROUND(SUM(revenue) - LAG(SUM(revenue))
                  OVER (ORDER BY order_year, order_quarter), 2) AS revenue_delta
        FROM fact_orders
        WHERE status = 'Delivered'
        GROUP BY order_year, order_quarter
        ORDER BY order_year, order_quarter;
    """,

    # Q10 — City-level revenue
    "revenue_by_city": """
        SELECT
            dc.city,
            COUNT(DISTINCT fo.customer_id) AS customers,
            ROUND(SUM(fo.revenue), 2)      AS total_revenue
        FROM fact_orders fo
        JOIN dim_customers dc ON fo.customer_id = dc.customer_id
        WHERE fo.status = 'Delivered'
        GROUP BY dc.city
        ORDER BY total_revenue DESC;
    """,
}


# ══════════════════════════════════════════════════════════════════════════════
#  LOADER
# ══════════════════════════════════════════════════════════════════════════════
def load_to_db(transformed: dict) -> None:
    """
    Write dim and fact tables to SQLite, then run analytical queries.

    Parameters
    ----------
    transformed : dict returned by data_transformation.transform_all()
    """
    logger.info("=" * 60)
    logger.info("STAGE 4 — DATA LOADING")
    logger.info("=" * 60)

    conn = sqlite3.connect(DB_PATH)
    logger.info(f"  Connected to SQLite -> {DB_PATH}")

    try:
        # Create schema
        conn.executescript(DDL)
        conn.commit()
        logger.info("  Schema created (or already exists)")

        # Load tables (replace existing data on each run — idempotent)
        table_map = {
            "dim_customers": transformed["dim_customers"],
            "dim_products":  transformed["dim_products"],
            "fact_orders":   transformed["fact_orders"],
        }
        for table, df in table_map.items():
            # Convert Timestamps to strings for SQLite compatibility
            for col in df.select_dtypes(include=["datetime64[ns]", "datetime64[ns, UTC]"]).columns:
                df[col] = df[col].astype(str)

            df.to_sql(table, conn, if_exists="replace", index=False)
            logger.info(f"  Loaded  {table:<20} -> {len(df):>6,} rows")

        conn.commit()

        # Run analytical queries & export
        logger.info("  Running analytical queries ...")
        for qname, sql in QUERIES.items():
            try:
                result_df = pd.read_sql_query(sql, conn)
                out_path  = os.path.join(REPORT_DIR, f"report_{qname}.csv")
                result_df.to_csv(out_path, index=False)
                logger.info(f"    [OK] {qname:<30} -> {len(result_df)} rows")
            except Exception as e:
                logger.warning(f"    [FAIL] {qname}: {e}")

    finally:
        conn.close()

    logger.info(f"  Database path : {DB_PATH}")
    logger.info("Loading stage complete.")


def query_db(sql: str) -> pd.DataFrame:
    """
    Utility function — run any ad-hoc SQL against the warehouse and
    return a DataFrame. Used by the dashboard.
    """
    conn = sqlite3.connect(DB_PATH)
    try:
        return pd.read_sql_query(sql, conn)
    finally:
        conn.close()


# ── Standalone test ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    from data_ingestion     import ingest_all
    from data_cleaning      import clean_all
    from data_transformation import transform_all

    raw         = ingest_all()
    cleaned     = clean_all(raw)
    transformed = transform_all(cleaned)
    load_to_db(transformed)

    # Quick check
    df = query_db("SELECT * FROM fact_orders LIMIT 5;")
    print(df.to_string())