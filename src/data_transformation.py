"""
data_transformation.py
------------------------
Stage 3 — Transformation & Feature Engineering
Builds dimension and fact tables ready for the star-schema warehouse.
Also computes business aggregates used by the dashboard.
"""

import os
import logging
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

PROCESSED_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data", "processed",
)


# ══════════════════════════════════════════════════════════════════════════════
#  DIMENSION — CUSTOMERS
# ══════════════════════════════════════════════════════════════════════════════
def build_dim_customers(customers_df: pd.DataFrame) -> pd.DataFrame:
    """
    dim_customers: SCD Type-1 snapshot
    Adds:
      - customer_since_year
      - tenure_days  (from signup to pipeline run date)
      - age_group    (18-24, 25-34, …)
    """
    logger.info("  Building dim_customers ...")
    df = customers_df.copy()

    run_date = pd.Timestamp("today")
    df["tenure_days"]        = (run_date - df["signup_date"]).dt.days
    df["customer_since_year"] = df["signup_date"].dt.year

    bins   = [17, 24, 34, 44, 54, 64, 200]
    labels = ["18-24", "25-34", "35-44", "45-54", "55-64", "65+"]
    df["age_group"] = pd.cut(df["age"], bins=bins, labels=labels).astype(str)

    # Select and rename to final schema
    dim = df[[
        "customer_id", "name", "email", "city", "state",
        "segment", "age", "age_group", "signup_date",
        "customer_since_year", "tenure_days",
    ]].copy()

    logger.info(f"    dim_customers -> {len(dim):,} rows")
    return dim


# ══════════════════════════════════════════════════════════════════════════════
#  DIMENSION — PRODUCTS
# ══════════════════════════════════════════════════════════════════════════════
def build_dim_products(products_df: pd.DataFrame) -> pd.DataFrame:
    """
    dim_products: product catalogue with enriched fields
    Adds:
      - price_tier   (Budget / Mid / Premium / Luxury)
      - margin_pct   (already added in cleaning)
    """
    logger.info("  Building dim_products ...")
    df = products_df.copy()

    # Price tier based on sell_price
    conditions = [
        df["sell_price"] < 500,
        df["sell_price"].between(500, 2999),
        df["sell_price"].between(3000, 9999),
        df["sell_price"] >= 10000,
    ]
    choices    = ["Budget", "Mid-Range", "Premium", "Luxury"]
    df["price_tier"] = np.select(conditions, choices, default="Mid-Range")

    dim = df[[
        "product_id", "product_name", "category", "sub_category",
        "brand", "cost_price", "sell_price", "margin_pct",
        "price_tier", "stock",
    ]].copy()

    logger.info(f"    dim_products  -> {len(dim):,} rows")
    return dim


# ══════════════════════════════════════════════════════════════════════════════
#  FACT — ORDERS
# ══════════════════════════════════════════════════════════════════════════════
def build_fact_orders(
    orders_df:    pd.DataFrame,
    customers_df: pd.DataFrame,
    products_df:  pd.DataFrame,
) -> pd.DataFrame:
    """
    fact_orders: transaction grain
    Adds date parts, computed revenue metrics, and denormalised
    category / segment for quick slice-and-dice.
    """
    logger.info("  Building fact_orders ...")
    df = orders_df.copy()

    # ── Date parts ────────────────────────────────────────────────────────────
    df["order_year"]    = df["order_date"].dt.year
    df["order_month"]   = df["order_date"].dt.month
    df["order_quarter"] = df["order_date"].dt.quarter
    df["order_week"]    = df["order_date"].dt.isocalendar().week.astype(int)
    df["order_day_of_week"] = df["order_date"].dt.day_name()
    df["order_month_name"]  = df["order_date"].dt.strftime("%b")
    df["year_month"]        = df["order_date"].dt.to_period("M").astype(str)

    # ── Denormalise category & segment ───────────────────────────────────────
    prod_mini = products_df[["product_id", "category", "price_tier"]].copy()
    cust_mini = customers_df[["customer_id", "segment"]].copy()

    df = df.merge(prod_mini, on="product_id", how="left")
    df = df.merge(cust_mini, on="customer_id", how="left")

    # ── Revenue metrics ───────────────────────────────────────────────────────
    df["revenue"]          = df["total_amount"]          # alias
    df["discount_amount"]  = df["unit_price"] * df["quantity"] * df["discount"]
    df["net_revenue"]      = df["revenue"] - df["discount_amount"]

    # ── Select final columns ──────────────────────────────────────────────────
    fact = df[[
        "order_id", "customer_id", "product_id",
        "order_date", "order_year", "order_month", "order_quarter",
        "order_week", "order_day_of_week", "order_month_name", "year_month",
        "quantity", "unit_price", "discount", "discount_amount",
        "subtotal", "tax", "total_amount", "revenue", "net_revenue",
        "status", "payment_method", "channel",
        "shipping_city", "category", "price_tier", "segment",
        "is_outlier",
    ]].copy()

    logger.info(f"    fact_orders   -> {len(fact):,} rows")
    return fact


# ══════════════════════════════════════════════════════════════════════════════
#  AGGREGATES  (pre-computed for dashboard speed)
# ══════════════════════════════════════════════════════════════════════════════
def build_aggregates(fact: pd.DataFrame) -> dict:
    """
    Returns a dict of pre-computed summary DataFrames:
      - monthly_revenue
      - top_customers    (by revenue)
      - category_sales
      - payment_mix
      - channel_mix
      - status_mix
    """
    logger.info("  Computing aggregates ...")

    delivered = fact[fact["status"] == "Delivered"]

    monthly_revenue = (
        delivered.groupby("year_month", as_index=False)
        .agg(total_revenue=("revenue", "sum"), order_count=("order_id", "count"))
        .sort_values("year_month")
    )

    top_customers = (
        delivered.groupby("customer_id", as_index=False)
        .agg(total_spent=("revenue", "sum"), order_count=("order_id", "count"))
        .sort_values("total_spent", ascending=False)
        .head(20)
    )

    category_sales = (
        delivered.groupby("category", as_index=False)
        .agg(total_revenue=("revenue", "sum"), units_sold=("quantity", "sum"))
        .sort_values("total_revenue", ascending=False)
    )

    payment_mix = (
        fact.groupby("payment_method", as_index=False)
        .agg(order_count=("order_id", "count"))
    )

    channel_mix = (
        fact.groupby("channel", as_index=False)
        .agg(order_count=("order_id", "count"))
    )

    status_mix = (
        fact.groupby("status", as_index=False)
        .agg(order_count=("order_id", "count"))
    )

    aggs = {
        "monthly_revenue": monthly_revenue,
        "top_customers":   top_customers,
        "category_sales":  category_sales,
        "payment_mix":     payment_mix,
        "channel_mix":     channel_mix,
        "status_mix":      status_mix,
    }

    # Persist aggregates
    for name, df in aggs.items():
        path = os.path.join(PROCESSED_DIR, f"agg_{name}.csv")
        df.to_csv(path, index=False)

    logger.info(f"    {len(aggs)} aggregates saved to {PROCESSED_DIR}")
    return aggs


# ══════════════════════════════════════════════════════════════════════════════
#  ORCHESTRATOR
# ══════════════════════════════════════════════════════════════════════════════
def transform_all(cleaned: dict) -> dict:
    """
    Run all transformation steps.

    Parameters
    ----------
    cleaned : dict returned by data_cleaning.clean_all()

    Returns
    -------
    dict with keys: dim_customers, dim_products, fact_orders, aggregates
    """
    logger.info("=" * 60)
    logger.info("STAGE 3 — DATA TRANSFORMATION")
    logger.info("=" * 60)

    dim_customers = build_dim_customers(cleaned["customers"])
    dim_products  = build_dim_products(cleaned["products"])
    fact_orders   = build_fact_orders(
        cleaned["orders"], dim_customers, dim_products
    )
    aggregates    = build_aggregates(fact_orders)

    result = {
        "dim_customers": dim_customers,
        "dim_products":  dim_products,
        "fact_orders":   fact_orders,
        "aggregates":    aggregates,
    }

    # Persist transformed tables
    for name in ["dim_customers", "dim_products", "fact_orders"]:
        path = os.path.join(PROCESSED_DIR, f"{name}.csv")
        result[name].to_csv(path, index=False)
        logger.info(f"  Saved -> {path}")

    logger.info("Transformation stage complete.")
    return result


# ── Standalone test ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    from data_ingestion import ingest_all
    from data_cleaning  import clean_all

    raw     = ingest_all()
    cleaned = clean_all(raw)
    result  = transform_all(cleaned)

    print("\n── FACT ORDERS sample ──")
    print(result["fact_orders"].head(3).to_string())
    print("\n── MONTHLY REVENUE ──")
    print(result["aggregates"]["monthly_revenue"].tail(6).to_string())