"""
main_pipeline.py
-----------------
Master orchestrator — runs all four stages in sequence:
  1. Ingestion
  2. Cleaning
  3. Transformation
  4. Loading

Usage:
    python main_pipeline.py

Optional flags:
    --generate-data   regenerate synthetic source data before running
    --stage <n>       run only up to stage n (1-4)
"""

import os
import sys
import time
import logging
import argparse
from datetime import datetime

# ── Ensure src/ is on path ────────────────────────────────────────────────────
SRC_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SRC_DIR)

# ── Configure root logger ─────────────────────────────────────────────────────
LOG_DIR  = os.path.join(os.path.dirname(SRC_DIR), "logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "pipeline.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(LOG_FILE, mode="a"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


# ── Stage wrappers with timing ────────────────────────────────────────────────
def run_stage(name: str, fn, *args):
    """Run a pipeline stage function, log timing, and return its output."""
    
    logger.info("\n" + "=" * 60)
    logger.info(f">> {name}")
    logger.info("=" * 60)

    t0 = time.perf_counter()
    result = fn(*args)
    elapsed = time.perf_counter() - t0

    logger.info(f"[OK] {name} completed in {elapsed:.2f}s")
    return result


def run_pipeline(generate_data: bool = False, stop_after_stage: int = 4):
    """
    Execute the full e-commerce data pipeline.

    Parameters
    ----------
    generate_data    : If True, (re)generate synthetic CSV files first.
    stop_after_stage : Stop execution after this stage number (1–4).
    """
    pipeline_start = datetime.now()
    logger.info("\n" + "=" * 60)
    logger.info("  E-COMMERCE DATA ENGINEERING PIPELINE")
    logger.info(f"  Started : {pipeline_start.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)

    # ── Optional: (Re)generate synthetic data ─────────────────────────────────
    if generate_data:
        import generate_data as gd_module  # runs top-level code on import
        logger.info("Synthetic data (re)generated.")

    # ── Lazy imports (keeps startup fast if only running partial pipeline) ─────
    from data_ingestion      import ingest_all
    from data_cleaning       import clean_all
    from data_transformation import transform_all
    from data_loading        import load_to_db

    results = {}

    # ── Stage 1: Ingestion ────────────────────────────────────────────────────
    results["raw"] = run_stage("STAGE 1 — INGESTION", ingest_all)
    if stop_after_stage == 1:
        _print_summary(pipeline_start, 1)
        return results

    # ── Stage 2: Cleaning ─────────────────────────────────────────────────────
    results["cleaned"] = run_stage("STAGE 2 — CLEANING", clean_all, results["raw"])
    if stop_after_stage == 2:
        _print_summary(pipeline_start, 2)
        return results

    # ── Stage 3: Transformation ───────────────────────────────────────────────
    results["transformed"] = run_stage(
        "STAGE 3 — TRANSFORMATION", transform_all, results["cleaned"]
    )
    if stop_after_stage == 3:
        _print_summary(pipeline_start, 3)
        return results

    # ── Stage 4: Loading ──────────────────────────────────────────────────────
    run_stage("STAGE 4 — LOADING", load_to_db, results["transformed"])

    _print_summary(pipeline_start, 4)
    return results


def _print_summary(start: datetime, stages_run: int):
    """Print a final run summary to the console and log."""
    elapsed = (datetime.now() - start).total_seconds()
    logger.info("\n" + "=" * 60)
    logger.info(f"  PIPELINE COMPLETE  |  stages run: {stages_run}/4")
    logger.info(f"  Total time        : {elapsed:.1f}s")
    logger.info(f"  Log file          : logs/pipeline.log")
    logger.info("=" * 60 + "\n")


# ── CLI entry point ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="E-Commerce Data Pipeline")
    parser.add_argument(
        "--generate-data",
        action="store_true",
        help="Regenerate synthetic source CSV files before running",
    )
    parser.add_argument(
        "--stage",
        type=int,
        default=4,
        choices=[1, 2, 3, 4],
        help="Stop after this stage (default: 4 = run everything)",
    )
    args = parser.parse_args()

    run_pipeline(
        generate_data=args.generate_data,
        stop_after_stage=args.stage,
    )