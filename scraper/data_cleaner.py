"""
Data cleaner — loads raw JSON scraped data and produces cleaned CSVs.
"""

import os
import json
import glob
import logging

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s — %(levelname)s — %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
CLEANED_DIR = os.path.join(BASE_DIR, "data", "cleaned")
os.makedirs(CLEANED_DIR, exist_ok=True)


def load_raw_data() -> tuple[list[dict], list[dict]]:
    """Load all raw JSON files and return (products, reviews)."""
    all_products: list[dict] = []
    all_reviews: list[dict] = []

    json_files = glob.glob(os.path.join(RAW_DIR, "*.json"))
    if not json_files:
        logger.warning("No raw JSON files found in %s", RAW_DIR)
        return all_products, all_reviews

    for fpath in json_files:
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
            brand = data.get("brand", "Unknown")
            for p in data.get("products", []):
                p.setdefault("brand", brand)
                all_products.append(p)
            for r in data.get("reviews", []):
                all_reviews.append(r)
        except Exception as exc:
            logger.error("Failed to load %s: %s", fpath, exc)

    return all_products, all_reviews


def clean_products(products: list[dict]) -> pd.DataFrame:
    """Clean and type-cast product data."""
    df = pd.DataFrame(products)
    if df.empty:
        return df

    # Type casts
    for col in ["selling_price", "original_price", "discount_pct", "rating"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "review_count" in df.columns:
        df["review_count"] = pd.to_numeric(df["review_count"], errors="coerce").fillna(0).astype(int)

    # Recalculate discount if missing
    mask = df["discount_pct"].isna() | (df["discount_pct"] == 0)
    valid = mask & df["original_price"].notna() & df["selling_price"].notna() & (df["original_price"] > 0)
    df.loc[valid, "discount_pct"] = (
        (1 - df.loc[valid, "selling_price"] / df.loc[valid, "original_price"]) * 100
    ).round(1)

    # Drop duplicates by ASIN
    df.drop_duplicates(subset=["asin"], keep="first", inplace=True)
    df.reset_index(drop=True, inplace=True)
    return df


def clean_reviews(reviews: list[dict]) -> pd.DataFrame:
    """Clean review data."""
    df = pd.DataFrame(reviews)
    if df.empty:
        return df

    if "star_rating" in df.columns:
        df["star_rating"] = pd.to_numeric(df["star_rating"], errors="coerce")

    # Drop rows with no review text
    df = df[df["review_text"].astype(str).str.strip().ne("")]
    df.drop_duplicates(subset=["asin", "review_text"], keep="first", inplace=True)
    df.reset_index(drop=True, inplace=True)
    return df


def run_cleaning() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Full cleaning pipeline. Returns (products_df, reviews_df)."""
    products_raw, reviews_raw = load_raw_data()

    products_df = clean_products(products_raw)
    reviews_df = clean_reviews(reviews_raw)

    products_path = os.path.join(CLEANED_DIR, "products.csv")
    reviews_path = os.path.join(CLEANED_DIR, "reviews.csv")

    products_df.to_csv(products_path, index=False)
    reviews_df.to_csv(reviews_path, index=False)

    logger.info("Saved %d products to %s", len(products_df), products_path)
    logger.info("Saved %d reviews to %s", len(reviews_df), reviews_path)

    return products_df, reviews_df


if __name__ == "__main__":
    run_cleaning()
