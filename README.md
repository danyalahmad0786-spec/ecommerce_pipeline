# E-Commerce Data Engineering Pipeline
## Capstone Project Report

**Course**: Data Engineering Fundamentals  
**Project Type**: End-to-End Data Pipeline  
**Tools**: Python · Pandas · SQLite · Streamlit · Plotly  

---

## 1. Title & Overview

**Project Title**: E-Commerce Data Engineering Pipeline — From Raw Data to Analytics Dashboard

This capstone project demonstrates the complete lifecycle of data in a modern data engineering system. Starting from raw, messy CSV files, the pipeline ingests, cleans, transforms, and loads data into a structured SQLite warehouse, and ultimately serves it through an interactive Streamlit dashboard.

The project simulates a realistic e-commerce business scenario with customers, products, and orders — the same foundational data model used by companies like Amazon, Flipkart, and Meesho.

---

## 2. Problem Statement

E-commerce businesses generate thousands of transactions every day. This raw transactional data is rarely ready for analysis — it contains:

- **Missing values** (null phone numbers, missing city fields)
- **Duplicate records** (same order inserted twice)
- **Inconsistent formats** (mixed-case text, wrong date formats)
- **No analytical structure** (flat files don't support efficient queries)
- **No visibility** (business stakeholders cannot access insights without a dashboard)

Without a data pipeline, business questions like *"Which product category drove the most revenue last quarter?"* or *"Who are our top 10 VIP customers?"* cannot be answered reliably or quickly.

**The challenge**: Build a production-style pipeline that transforms messy raw data into trusted, query-ready analytics — automatically, reproducibly, and with full visibility.

---

## 3. Solution

The solution is a four-stage ETL (Extract–Transform–Load) pipeline implemented entirely in Python and SQL:

### Stage 1 — Data Ingestion (`data_ingestion.py`)
- Loads three CSV source files: `customers.csv`, `products.csv`, `orders.csv`
- Validates that all required columns are present before proceeding
- Logs row counts, column counts, and null totals for each file
- Acts as a data quality gate — the pipeline fails loudly if files are missing or malformed

### Stage 2 — Data Cleaning (`data_cleaning.py`)
- **Customers**: removes duplicates, fills null age with median, validates email format, parses signup_date
- **Products**: fills null brand with "Unknown", removes products with zero/negative prices, derives profit margin percentage
- **Orders**: clips discounts to [0,1] range, fills missing shipping city, flags statistical outliers using the IQR method, standardises status values to title-case
- All cleaned data is saved to `data/processed/` for audit and reuse

### Stage 3 — Transformation (`data_transformation.py`)
Builds a **star schema** with analytical enhancements:
- **dim_customers**: adds age_group buckets, tenure_days, customer_since_year
- **dim_products**: adds price_tier classification (Budget / Mid-Range / Premium / Luxury)
- **fact_orders**: adds date parts (year, month, quarter, week, day-of-week), denormalises category and segment, computes net_revenue and discount_amount
- Pre-computes six aggregation tables for dashboard performance

### Stage 4 — Loading (`data_loading.py`)
- Creates the SQLite database with proper DDL (PRIMARY KEY, FOREIGN KEY constraints)
- Loads all three star-schema tables using `pandas.to_sql()`
- Runs 10 analytical SQL queries and saves each result as a CSV report
- The warehouse is fully idempotent — re-running the pipeline replaces old data cleanly

### Dashboard (`dashboard/app.py`)
- 6-tab Streamlit application with interactive Plotly charts
- Dynamic filters (year, category) via sidebar
- KPI cards, revenue trends, top performers, segmentation, order intelligence, and a live SQL query box

---

## 4. Features

| Feature | Description |
|---------|-------------|
| **Synthetic data generation** | 500 customers, 100 products, 5,000 orders with realistic nulls |
| **Modular pipeline** | Each stage is an independent, testable Python module |
| **Schema validation** | Pipeline halts with a clear error if source data is malformed |
| **Null handling** | Median imputation, "Unknown" fill, conditional drops |
| **Outlier detection** | IQR method flags anomalous orders (flagged, not deleted) |
| **Star schema warehouse** | dim_customers, dim_products, fact_orders with FK constraints |
| **10 SQL report queries** | Monthly revenue, top customers, category analysis, QoQ growth |
| **Interactive dashboard** | 6 tabs, sidebar filters, custom SQL query box |
| **Scheduler** | `schedule`-based recurring runs (daily or interval) |
| **Logging** | File + console logging across all stages |
| **Idempotent runs** | Safe to re-run; old data replaced cleanly |

---

## 5. Tech Stack

| Component | Technology | Why |
|-----------|-----------|-----|
| Language | Python 3.10+ | Industry-standard for data engineering |
| Data manipulation | Pandas, NumPy | Powerful DataFrame operations |
| Database | SQLite | Zero-config, embedded SQL — perfect for local projects |
| Dashboard | Streamlit | Python-native, no JavaScript needed |
| Charts | Plotly Express | Interactive, professional visualisations |
| Scheduler | schedule (pip) | Lightweight — no Airflow overhead |
| Logging | Python logging | Built-in, no extra dependencies |
| IDE support | Any (VS Code recommended) | Free and widely available |

All tools are **100% free and open-source**. No cloud account required.

---

## 6. Database Design

### Star Schema Diagram

```
         ┌──────────────────┐
         │  dim_customers   │
         │─────────────────-│
         │ customer_id  PK  │
         │ name             │
         │ city             │
         │ segment          │
         │ age_group        │
         │ tenure_days      │
         └────────┬─────────┘
                  │ FK
         ┌────────▼─────────┐         ┌──────────────────┐
         │   fact_orders    │         │  dim_products    │
         │──────────────────│─────FK──│──────────────────│
         │ order_id     PK  │         │ product_id  PK   │
         │ customer_id  FK  │         │ product_name     │
         │ product_id   FK  │         │ category         │
         │ order_date       │         │ price_tier       │
         │ revenue          │         │ margin_pct       │
         │ quantity         │         │ sell_price       │
         │ status           │         └──────────────────┘
         │ channel          │
         │ is_outlier       │
         └──────────────────┘
```

### Design Decisions
- **Star schema** was chosen over a flat table because it enables faster GROUP BY queries and clean separation of concerns
- **SQLite** is used instead of PostgreSQL to keep the project dependency-free and locally runnable
- **Idempotent loading** (`if_exists="replace"`) means the pipeline can be re-run safely

---

## 7. Key SQL Queries

```sql
-- Total Sales KPIs
SELECT COUNT(DISTINCT order_id) AS total_orders,
       ROUND(SUM(revenue), 2)   AS total_revenue,
       ROUND(AVG(revenue), 2)   AS avg_order_value
FROM fact_orders WHERE status = 'Delivered';

-- Monthly Revenue Trend
SELECT year_month,
       COUNT(order_id)        AS orders,
       ROUND(SUM(revenue), 2) AS revenue
FROM fact_orders WHERE status = 'Delivered'
GROUP BY year_month ORDER BY year_month;

-- Top 10 Customers
SELECT dc.name, dc.city, dc.segment,
       ROUND(SUM(fo.revenue), 2) AS total_spent
FROM fact_orders fo
JOIN dim_customers dc ON fo.customer_id = dc.customer_id
WHERE fo.status = 'Delivered'
GROUP BY fo.customer_id
ORDER BY total_spent DESC LIMIT 10;

-- Best-Selling Products
SELECT dp.product_name, dp.category,
       SUM(fo.quantity) AS units_sold,
       ROUND(SUM(fo.revenue), 2) AS revenue
FROM fact_orders fo
JOIN dim_products dp ON fo.product_id = dp.product_id
WHERE fo.status = 'Delivered'
GROUP BY fo.product_id
ORDER BY revenue DESC LIMIT 10;

-- Quarter-over-Quarter Growth (with LAG window function)
SELECT order_year, order_quarter,
       ROUND(SUM(revenue), 2) AS quarterly_revenue,
       ROUND(SUM(revenue) - LAG(SUM(revenue))
             OVER (ORDER BY order_year, order_quarter), 2) AS delta
FROM fact_orders WHERE status = 'Delivered'
GROUP BY order_year, order_quarter;
```

---

## 8. Dashboard Screenshots (Description)

| Tab | What to show |
|-----|-------------|
| **KPI Cards** | 6 metric cards (Total Orders, Customers, Revenue, Avg Order Value, Units Sold, Avg Discount) |
| **Revenue Trends** | Monthly area chart showing revenue peaks; quarterly bar chart; day-of-week heatmap |
| **Top Performers** | Horizontal bar charts for top 10 products (left) and top 10 customers (right) |
| **Category Analysis** | Donut chart for revenue share; grouped bar for revenue vs units sold; treemap by price tier |
| **Customer Insights** | Segment donut; age group bar; city-level revenue bar |
| **Order Intelligence** | Three donut charts: order status, payment methods, sales channels |
| **Raw Data Explorer** | Paginated table view of any DB table + custom SQL editor |

---

## 9. Future Improvements

1. **PostgreSQL / Cloud DB** — Replace SQLite with a cloud-hosted PostgreSQL database (Neon, Supabase — both free tier)
2. **Apache Airflow** — Replace the simple scheduler with a proper DAG for dependency management, retries, and alerting
3. **dbt (data build tool)** — Manage SQL transformations as version-controlled, testable models
4. **Docker + Docker Compose** — Package the entire pipeline + dashboard for one-command deployment
5. **Kafka + Spark** — Introduce real-time streaming for near-instant order analytics
6. **Machine Learning layer** — Customer churn prediction, product recommendation, demand forecasting
7. **Great Expectations** — Automated data quality validation with assertion-based tests
8. **GitHub Actions CI/CD** — Run pipeline tests on every code push
9. **Real API integration** — Pull live data from WooCommerce, Shopify, or Razorpay APIs
10. **Multi-tenant support** — Extend to serve multiple client e-commerce stores from one pipeline

---

## 10. Conclusion

This project demonstrates all the core competencies of a junior data engineer:

- **Data ingestion** from structured file sources with validation
- **Data cleaning** with defensively coded null handling and outlier detection
- **Dimensional modelling** using a star schema (industry standard in data warehousing)
- **SQL analytics** with joins, aggregations, and window functions
- **Pipeline orchestration** with modular, logged, idempotent stages
- **Data visualization** through an interactive, filter-driven dashboard

The entire project runs on a basic laptop, requires no cloud subscription, and is structured in a way that mirrors real-world data engineering team practices.

---

*Report prepared as part of the Data Engineering Capstone Project.*  
*All data is synthetically generated and used for educational purposes only.*
