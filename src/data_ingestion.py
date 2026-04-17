"""
data_ingestion.py
------------------
Stage 1 — Ingestion
Loads raw CSV files from data/raw/, validates schema, and writes
a lightweight ingestion report to the logs directory.
"""

import os
import logging
import pandas as pd
from datetime import datetime

# ── Logging setup ─────────────────────────────────────────────────────────────
LOG_DIR = os.path.join(os.path.dirname(__file__), "..", "logs")
os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "pipeline.log")),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR  = os.path.join(BASE_DIR, "data", "raw")

# ── Expected schemas  ─────────────────────────────────────────────────────────
SCHEMAS = {
    "customers": {
        "required_cols": [
            "customer_id", "name", "email", "phone",
            "city", "state", "segment", "signup_date",
        ],
        "dtypes": {
            "customer_id": "object",
            "name":        "object",
            "email":       "object",
            "segment":     "object",
        },
    },
    "products": {
        "required_cols": [
            "product_id", "product_name", "category",
            "cost_price", "sell_price", "stock",
        ],
        "dtypes": {
            "product_id":   "object",
            "product_name": "object",
            "category":     "object",
            "cost_price":   "float64",
            "sell_price":   "float64",
        },
    },
    "orders": {
        "required_cols": [
            "order_id", "customer_id", "product_id", "order_date",
            "quantity", "unit_price", "discount", "total_amount", "status",
        ],
        "dtypes": {
            "order_id":     "object",
            "customer_id":  "object",
            "product_id":   "object",
            "quantity":     "int64",
            "unit_price":   "float64",
            "total_amount": "float64",
        },
    },
}


# ── Core function ──────────────────────────────────────────────────────────────
def ingest_csv(filename: str, table_name: str) -> pd.DataFrame:
    """
    Load a single CSV file, validate its schema, and return a DataFrame.

    Parameters
    ----------
    filename   : CSV file name (e.g. 'customers.csv')
    table_name : Logical name used for schema look-up ('customers' | 'products' | 'orders')

    Returns
    -------
    pd.DataFrame – raw data as loaded from disk
    """
    filepath = os.path.join(RAW_DIR, filename)

    # ── File existence check ──────────────────────────────────────────────────
    if not os.path.exists(filepath):
        logger.error(f"File not found: {filepath}")
        raise FileNotFoundError(
            f"'{filename}' missing from {RAW_DIR}. "
            "Run src/generate_data.py first."
        )

    # ── Load ──────────────────────────────────────────────────────────────────
    logger.info(f"Loading -> {filename}")
    df = pd.read_csv(filepath)

    # ── Schema validation ─────────────────────────────────────────────────────
    schema = SCHEMAS.get(table_name, {})
    required = schema.get("required_cols", [])
    missing  = [c for c in required if c not in df.columns]

    if missing:
        logger.error(f"Schema mismatch in '{filename}': missing columns {missing}")
        raise ValueError(f"Missing columns in {filename}: {missing}")

    # ── Stats ─────────────────────────────────────────────────────────────────
    logger.info(
    f"[OK] {table_name:<12} | rows={len(df):>5,} | "
    f"cols={len(df.columns)} | nulls={df.isnull().sum().sum()}"
)

    return df


def ingest_all() -> dict[str, pd.DataFrame]:
    """
    Ingest all three source files and return a dict of DataFrames.

    Returns
    -------
    {"customers": df, "products": df, "orders": df}
    """
    logger.info("=" * 60)
    logger.info("STAGE 1 — DATA INGESTION")
    logger.info("=" * 60)

    datasets = {
        "customers": ingest_csv("customers.csv", "customers"),
        "products":  ingest_csv("products.csv",  "products"),
        "orders":    ingest_csv("orders.csv",     "orders"),
    }

    total_rows = sum(len(v) for v in datasets.values())
    logger.info(f"Ingestion complete | total rows loaded = {total_rows:,}")
    return datasets


# ── Standalone test ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    data = ingest_all()
    for name, df in data.items():
        print(f"\n── {name.upper()} ──")
        print(df.head(3).to_string())