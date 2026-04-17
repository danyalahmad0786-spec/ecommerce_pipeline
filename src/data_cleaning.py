"""
data_cleaning.py
-----------------
Stage 2 — Cleaning
Handles missing values, type coercions, duplicates, and outlier removal.
Returns cleaned DataFrames and a summary report.
"""

import os
import logging
import pandas as pd
import numpy as np
from datetime import datetime

logger = logging.getLogger(__name__)

PROCESSED_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data", "processed",
)
os.makedirs(PROCESSED_DIR, exist_ok=True)


# ══════════════════════════════════════════════════════════════════════════════
#  CUSTOMERS
# ══════════════════════════════════════════════════════════════════════════════
def clean_customers(df: pd.DataFrame) -> pd.DataFrame:
    """
    Cleaning rules applied to customers table:
      1. Remove exact duplicates
      2. Strip leading/trailing whitespace from string columns
      3. Standardise 'segment' to title-case
      4. Fill missing 'age' with median
      5. Validate email format (drop invalid rows)
      6. Parse 'signup_date' as datetime
    """
    logger.info("  Cleaning: customers ...")
    raw_count = len(df)

    # 1. Duplicates
    df = df.drop_duplicates(subset=["customer_id"])

    # 2. Strip whitespace
    str_cols = df.select_dtypes("object").columns
    df[str_cols] = df[str_cols].apply(lambda s: s.str.strip())

    # 3. Standardise segment
    df["segment"] = df["segment"].str.title()

    # 4. Fill missing age with median
    median_age = df["age"].median()
    df["age"] = df["age"].fillna(median_age).astype(int)

    # 5. Basic email validation (must contain '@' and '.')
    valid_email_mask = (
        df["email"].str.contains("@", na=False)
        & df["email"].str.contains(r"\.", na=False)
    )
    invalid = (~valid_email_mask).sum()
    if invalid:
        logger.warning(f"    Dropping {invalid} rows with invalid email")
    df = df[valid_email_mask].copy()

    # 6. Parse date
    df["signup_date"] = pd.to_datetime(df["signup_date"], errors="coerce")

    logger.info(
        f"    customers : {raw_count} -> {len(df)} rows "
        f"(removed {raw_count - len(df)})"
    )
    return df.reset_index(drop=True)


# ══════════════════════════════════════════════════════════════════════════════
#  PRODUCTS
# ══════════════════════════════════════════════════════════════════════════════
def clean_products(df: pd.DataFrame) -> pd.DataFrame:
    """
    Cleaning rules applied to products table:
      1. Remove duplicates on product_id
      2. Fill missing 'brand' with 'Unknown'
      3. Drop rows where sell_price <= 0 or cost_price <= 0
      4. Clip stock to non-negative values
      5. Derive 'margin_pct'
    """
    logger.info("  Cleaning: products ...")
    raw_count = len(df)

    df = df.drop_duplicates(subset=["product_id"])

    # Fill missing brand
    df["brand"] = df["brand"].fillna("Unknown")

    # Ensure prices are numeric and positive
    df["sell_price"]  = pd.to_numeric(df["sell_price"],  errors="coerce")
    df["cost_price"]  = pd.to_numeric(df["cost_price"],  errors="coerce")
    df = df[(df["sell_price"] > 0) & (df["cost_price"] > 0)].copy()

    # Non-negative stock
    df["stock"] = df["stock"].clip(lower=0)

    # Margin %
    df["margin_pct"] = round(
        (df["sell_price"] - df["cost_price"]) / df["sell_price"] * 100, 2
    )

    logger.info(
        f"    products  : {raw_count} -> {len(df)} rows "
        f"(removed {raw_count - len(df)})"
    )
    return df.reset_index(drop=True)


# ══════════════════════════════════════════════════════════════════════════════
#  ORDERS
# ══════════════════════════════════════════════════════════════════════════════
def clean_orders(df: pd.DataFrame) -> pd.DataFrame:
    """
    Cleaning rules applied to orders table:
      1. Remove duplicate order_ids
      2. Parse order_date as datetime
      3. Fill missing shipping_city with 'Unknown'
      4. Clip discount to [0, 1]
      5. Drop rows with quantity <= 0 or total_amount <= 0
      6. Standardise status to title-case
      7. IQR-based outlier flag for total_amount (flag, not drop)
    """
    logger.info("  Cleaning: orders ...")
    raw_count = len(df)

    df = df.drop_duplicates(subset=["order_id"])

    # Date parse
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")

    # Missing city
    df["shipping_city"] = df["shipping_city"].fillna("Unknown")

    # Clip discount
    df["discount"] = pd.to_numeric(df["discount"], errors="coerce").fillna(0)
    df["discount"] = df["discount"].clip(0, 1)

    # Ensure numeric amounts
    for col in ["quantity", "unit_price", "subtotal", "tax", "total_amount"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Drop invalid rows
    df = df[(df["quantity"] > 0) & (df["total_amount"] > 0)].copy()

    # Standardise status
    df["status"] = df["status"].str.title()

    # Outlier flag (IQR method)
    q1, q3 = df["total_amount"].quantile([0.25, 0.75])
    iqr = q3 - q1
    df["is_outlier"] = (
        (df["total_amount"] < q1 - 1.5 * iqr)
        | (df["total_amount"] > q3 + 1.5 * iqr)
    ).astype(int)

    logger.info(
        f"    orders    : {raw_count} -> {len(df)} rows "
        f"(removed {raw_count - len(df)}) | "
        f"outlier_flagged={df['is_outlier'].sum()}"
    )
    return df.reset_index(drop=True)


# ══════════════════════════════════════════════════════════════════════════════
#  ORCHESTRATOR
# ══════════════════════════════════════════════════════════════════════════════
def clean_all(raw: dict) -> dict:
    """
    Run all cleaning functions and persist cleaned CSVs to data/processed/.

    Parameters
    ----------
    raw : dict returned by data_ingestion.ingest_all()

    Returns
    -------
    dict of cleaned DataFrames
    """
    logger.info("=" * 60)
    logger.info("STAGE 2 — DATA CLEANING")
    logger.info("=" * 60)

    cleaned = {
        "customers": clean_customers(raw["customers"].copy()),
        "products":  clean_products(raw["products"].copy()),
        "orders":    clean_orders(raw["orders"].copy()),
    }

    # Persist cleaned files
    for name, df in cleaned.items():
        out_path = os.path.join(PROCESSED_DIR, f"{name}_clean.csv")
        df.to_csv(out_path, index=False)
        logger.info(f"  Saved -> {out_path}")

    logger.info("Cleaning stage complete.")
    return cleaned


# ── Standalone test ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    from data_ingestion import ingest_all

    raw  = ingest_all()
    clean = clean_all(raw)

    for name, df in clean.items():
        print(f"\n── {name.upper()} (cleaned) ──")
        print(df.dtypes)
        print(df.head(3))