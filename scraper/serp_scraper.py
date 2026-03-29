"""
SerpAPI-based scraper for Amazon India product listings.
Uses serpapi.com free tier (100 searches/month) to get structured product data.
"""

import os
import re
import logging
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

BRANDS = ["Safari", "Skybags", "American Tourister", "VIP", "Nasher Miles"]

CLEANED_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "cleaned")
os.makedirs(CLEANED_DIR, exist_ok=True)


class SerpScraper:
    """Fetches Amazon India product listings via SerpAPI."""

    def __init__(self):
        self.api_key = os.getenv("SERPAPI_KEY", "")
        if not self.api_key:
            raise ValueError(
                "SERPAPI_KEY not found in environment. "
                "Sign up at https://serpapi.com (free tier = 100 searches) "
                "and add SERPAPI_KEY=<your_key> to your .env file."
            )

    def search_brand(self, brand: str) -> list[dict]:
        """Run one SerpAPI Amazon search for a brand and return product dicts."""
        from serpapi import GoogleSearch

        params = {
            "engine": "amazon",
            "amazon_domain": "amazon.in",
            "k": f"{brand} luggage trolley",
            "api_key": self.api_key,
        }

        logger.info("SerpAPI search for: %s luggage trolley", brand)
        search = GoogleSearch(params)
        results = search.get_dict()

        products = []
        organic = results.get("organic_results", [])

        for item in organic:
            asin = item.get("asin", "")
            if not asin:
                continue

            title = item.get("title", "")
            if not title:
                continue

            # Price extraction
            price_info = item.get("price", {})
            if isinstance(price_info, dict):
                selling_price = price_info.get("value") or price_info.get("raw", "")
                if isinstance(selling_price, str):
                    selling_price = self._parse_price(selling_price)
            elif isinstance(price_info, (int, float)):
                selling_price = float(price_info)
            else:
                selling_price = self._parse_price(str(price_info))

            # Original price
            orig_price_info = item.get("price_strikethrough") or item.get("old_price", {})
            if isinstance(orig_price_info, dict):
                original_price = orig_price_info.get("value") or orig_price_info.get("raw", "")
                if isinstance(original_price, str):
                    original_price = self._parse_price(original_price)
            elif isinstance(orig_price_info, (int, float)):
                original_price = float(orig_price_info)
            else:
                original_price = self._parse_price(str(orig_price_info)) if orig_price_info else selling_price

            if original_price is None:
                original_price = selling_price

            # Discount
            discount_pct = 0.0
            if selling_price and original_price and original_price > selling_price:
                discount_pct = round((1 - selling_price / original_price) * 100, 1)

            # Rating
            rating = item.get("rating")
            if rating is not None:
                try:
                    rating = float(rating)
                except (ValueError, TypeError):
                    rating = None

            # Review count
            reviews_count = item.get("reviews", 0) or item.get("ratings_total", 0)
            if isinstance(reviews_count, str):
                reviews_count = int(re.sub(r"[^\d]", "", reviews_count) or "0")

            products.append({
                "asin": asin,
                "title": title,
                "selling_price": selling_price,
                "original_price": original_price,
                "discount_pct": discount_pct,
                "rating": rating,
                "review_count": int(reviews_count),
                "brand": brand,
            })

        logger.info("SerpAPI returned %d products for %s", len(products), brand)
        return products

    @staticmethod
    def _parse_price(text: str) -> float | None:
        if not text:
            return None
        nums = re.sub(r"[^\d.]", "", text.replace(",", ""))
        try:
            return float(nums) if nums else None
        except ValueError:
            return None

    def scrape_all_brands(self) -> pd.DataFrame:
        """Scrape all brands and return a combined DataFrame."""
        all_products = []
        for brand in BRANDS:
            products = self.search_brand(brand)
            all_products.extend(products)

        df = pd.DataFrame(all_products)
        if not df.empty:
            csv_path = os.path.join(CLEANED_DIR, "products.csv")
            df.to_csv(csv_path, index=False)
            logger.info("Saved %d products to %s", len(df), csv_path)
        return df

    def scrape_reviews(self, products_df: pd.DataFrame, max_api_calls: int = 80) -> pd.DataFrame:
        """Fetch reviews using SerpAPI amazon_product engine."""
        from serpapi import GoogleSearch
        all_reviews = []
        api_calls_made = 0
        
        for brand, group in products_df.groupby("brand"):
            brand_asins = group["asin"].dropna().unique().tolist()
            brand_api_calls = 0
            
            for asin in brand_asins:
                if brand_api_calls >= 16:
                    break
                if api_calls_made >= max_api_calls:
                    logger.warning("Reached max API calls limit (%d)", max_api_calls)
                    break
                    
                params = {
                    "engine": "amazon_product",
                    "amazon_domain": "amazon.in",
                    "asin": asin,
                    "api_key": self.api_key
                }
                logger.info("SerpAPI review search for ASIN: %s (Brand: %s)", asin, brand)
                
                try:
                    search = GoogleSearch(params)
                    results = search.get_dict()
                except Exception as e:
                    logger.error("SerpAPI review request failed: %s", e)
                    continue
                
                api_calls_made += 1
                brand_api_calls += 1
                
                # Extract reviews from amazon_product endpoint structure
                reviews_list = []
                reviews_info = results.get("reviews_information", {})
                if "authors_reviews" in reviews_info:
                    reviews_list = reviews_info.get("authors_reviews", [])
                elif "top_reviews" in results:
                    reviews_list = results.get("top_reviews", [])
                
                for rev in reviews_list:
                    review_text = rev.get("text") or rev.get("body", "")
                    title = rev.get("title", "")
                    rating = rev.get("rating")
                    if review_text:
                        all_reviews.append({
                            "asin": asin,
                            "review_title": title,
                            "review_text": review_text,
                            "star_rating": float(rating) if rating is not None else None,
                            "brand": brand
                        })
                        
                if api_calls_made >= max_api_calls:
                    break
                    
        df = pd.DataFrame(all_reviews)
        if not df.empty:
            original_len = len(df)
            df = df.drop_duplicates(subset=["review_text"])
            logger.info("Deduplicated reviews: removed %d identical reviews. Total remaining: %d", original_len - len(df), len(df))
            
            csv_path = os.path.join(CLEANED_DIR, "reviews.csv")
            df.to_csv(csv_path, index=False)
            logger.info("Saved %d SerpAPI reviews to %s", len(df), csv_path)
            
        return df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s — %(levelname)s — %(message)s")
    scraper = SerpScraper()
    df = scraper.scrape_all_brands()
    print(f"Total products: {len(df)}")
    print(df.head())
