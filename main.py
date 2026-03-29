"""
Main pipeline — scrapes product data (SerpAPI) + reviews (Flipkart),
falls back to synthetic data if scraping fails, then runs sentiment analysis.

Usage:
    python main.py
"""

import logging
import os

logging.basicConfig(level=logging.INFO, format="%(asctime)s — %(levelname)s — %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(__file__)


def main():
    logger.info("=" * 60)
    logger.info("Competitive Intelligence Pipeline — Luggage Brands India")
    logger.info("=" * 60)

    products_scraped = 0
    reviews_scraped = 0

    # ── Step 1A: Product data via SerpAPI (Amazon India) ──────────
    logger.info("\n📡 Step 1/3: Fetching product data via SerpAPI (Amazon India)…")
    try:
        from scraper.serp_scraper import SerpScraper
        serp = SerpScraper()
        products_df = serp.scrape_all_brands()
        products_scraped = len(products_df)
        logger.info("SerpAPI returned %d products", products_scraped)
    except ValueError as ve:
        logger.warning("SerpAPI skipped: %s", ve)
    except Exception as exc:
        logger.error("SerpAPI failed: %s", exc)

    # ── Step 1B: Reviews via SerpAPI ────────────────────────────
    logger.info("\n📡 Step 1/3 (cont): Fetching reviews from SerpAPI…")
    try:
        import pandas as pd
        products_path = os.path.join(BASE_DIR, "data", "cleaned", "products.csv")
        if os.path.exists(products_path):
            existing_products_df = pd.read_csv(products_path)
            from scraper.serp_scraper import SerpScraper
            serp = SerpScraper()
            reviews_df = serp.scrape_reviews(existing_products_df, max_api_calls=80)
            reviews_scraped = len(reviews_df)
            logger.info("SerpAPI returned %d reviews", reviews_scraped)
        else:
            logger.warning("Cannot run SerpAPI reviews scraper because products.csv is missing.")
    except Exception as exc:
        logger.error("SerpAPI reviews scraper failed: %s", exc)

    # ── Step 1C: Fallback — only generate what's missing ─────────
    import pandas as pd

    products_path = os.path.join(BASE_DIR, "data", "cleaned", "products.csv")
    reviews_path = os.path.join(BASE_DIR, "data", "cleaned", "reviews.csv")

    # Check if we already have real products on disk (from a previous run)
    existing_products = 0
    if os.path.exists(products_path):
        try:
            existing_df = pd.read_csv(products_path)
            existing_products = len(existing_df)
        except Exception:
            existing_products = 0

    has_products = products_scraped > 0 or existing_products > 0

    if not has_products:
        # No products anywhere — generate full synthetic dataset
        logger.warning("No product data found (scraped or on disk). Generating full synthetic dataset…")
        from data.generate_sample_data import run_generation
        run_generation()
        logger.info("Synthetic data generation complete.")
    elif reviews_scraped == 0:
        # We have real products but no reviews — generate only synthetic reviews
        logger.warning("No reviews collected. Generating synthetic reviews for real ASINs…")
        real_products = pd.read_csv(products_path)
        from data.generate_sample_data import generate_reviews_for_products
        generate_reviews_for_products(real_products)
        logger.info("Synthetic reviews generated for %d real products.", len(real_products))

    # ── Step 2: Load cleaned data ────────────────────────────────
    logger.info("\n🧹 Step 2/3: Loading cleaned data…")
    import pandas as pd

    products_path = os.path.join(BASE_DIR, "data", "cleaned", "products.csv")
    reviews_path = os.path.join(BASE_DIR, "data", "cleaned", "reviews.csv")
    products_df = pd.read_csv(products_path)
    reviews_df = pd.read_csv(reviews_path)
    logger.info("Loaded %d products, %d reviews from CSVs", len(products_df), len(reviews_df))

    # ── Step 3: Sentiment Analysis ───────────────────────────────
    logger.info("\n📊 Step 3/3: Running sentiment analysis…")
    from analysis.sentiment import run_sentiment_analysis, brand_sentiment_summary

    reviews_df = run_sentiment_analysis()
    logger.info("Sentiment analysis complete")

    # ── Summary ──────────────────────────────────────────────────
    logger.info("\n" + "=" * 60)
    logger.info("✅ Pipeline Complete!")
    logger.info("=" * 60)
    logger.info("Products: %d", len(products_df))
    logger.info("Reviews:  %d", len(reviews_df))

    if not reviews_df.empty and "sentiment_score" in reviews_df.columns:
        avg = float(reviews_df["sentiment_score"].mean())
        pos = float((reviews_df["sentiment_label"] == "positive").astype(int).mean()) * 100
        neg = float((reviews_df["sentiment_label"] == "negative").astype(int).mean()) * 100
        logger.info("Avg Sentiment Score: %.3f", avg)
        logger.info("Positive Reviews: %.1f%%", pos)
        logger.info("Negative Reviews: %.1f%%", neg)

        summary = brand_sentiment_summary(reviews_df, products_df)
        if not summary.empty:
            logger.info("\nPer-Brand Sentiment:")
            print(summary.to_string(index=False))

    logger.info("\n🚀 Run the dashboard with:")
    logger.info("   streamlit run dashboard/app.py")


if __name__ == "__main__":
    main()
