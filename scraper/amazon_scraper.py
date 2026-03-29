"""
Amazon India scraper for luggage brand product listings and reviews.
Uses ScraperAPI proxy for reliable scraping.
"""

import os
import re
import json
import time
import logging
import urllib.parse

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s — %(levelname)s — %(message)s")
logger = logging.getLogger(__name__)

BRANDS = ["Safari", "Skybags", "American Tourister", "VIP", "Nasher Miles"]
REQUEST_DELAY = 2  # seconds between requests

DATA_RAW_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "raw")
os.makedirs(DATA_RAW_DIR, exist_ok=True)


class AmazonScraper:
    """Scrapes Amazon India product listings and reviews via ScraperAPI."""

    def __init__(self):
        self.api_key = os.getenv("SCRAPERAPI_KEY", "")
        if not self.api_key:
            raise ValueError("SCRAPERAPI_KEY not found in environment. Set it in your .env file.")
        self.session = requests.Session()
        self.session.headers.update({
            "Accept-Language": "en-IN,en;q=0.9",
        })

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _proxy_url(self, target_url: str, render: bool = False) -> str:
        """Build ScraperAPI proxy URL."""
        encoded = urllib.parse.quote_plus(target_url)
        url = f"http://api.scraperapi.com?api_key={self.api_key}&url={encoded}"
        if render:
            url += "&render=true&country_code=in"
        return url

    def _get(self, url: str, render: bool = False) -> BeautifulSoup | None:
        """GET via proxy with error handling and delay."""
        proxy = self._proxy_url(url, render=render)
        try:
            resp = self.session.get(proxy, timeout=60)
            if resp.status_code != 200:
                logger.warning("Non-200 status %s for %s", resp.status_code, url)
                return None
            time.sleep(REQUEST_DELAY)
            return BeautifulSoup(resp.text, "lxml")
        except Exception as exc:
            logger.error("Request failed for %s: %s", url, exc)
            return None

    # ------------------------------------------------------------------
    # Product search
    # ------------------------------------------------------------------
    @staticmethod
    def _parse_price(text: str) -> float | None:
        """Extract numeric price from a string like '₹2,499'."""
        if not text:
            return None
        nums = re.sub(r"[^\d.]", "", text.replace(",", ""))
        try:
            return float(nums) if nums else None
        except ValueError:
            return None

    def _parse_product(self, card, brand: str) -> dict | None:
        """Parse a single search-result card into a product dict."""
        asin = card.get("data-asin", "").strip()
        if not asin:
            return None

        # Title
        # Title can be inside an h2 > a > span or just h2 > span
        title_el = card.select_one("h2 a span.a-text-normal, span.a-text-normal")
        title = title_el.get_text(strip=True) if title_el else ""

        # Selling price
        price_el = card.select_one("span.a-price span.a-offscreen")
        selling_price = self._parse_price(price_el.get_text()) if price_el else None

        # Original / list price
        orig_el = card.select_one("span.a-price.a-text-price span.a-offscreen")
        original_price = self._parse_price(orig_el.get_text()) if orig_el else selling_price

        # Discount %
        discount_pct = 0.0
        if selling_price and original_price and original_price > selling_price:
            discount_pct = round((1 - selling_price / original_price) * 100, 1)

        # Rating
        rating_el = card.select_one("span.a-icon-alt")
        rating = None
        if rating_el:
            m = re.search(r"([\d.]+)", rating_el.get_text())
            if m:
                rating = float(m.group(1))

        # Review count
        # Amazon puts reviewing counts inside span ending with a-size-base, inside an a-row or link
        review_el = card.select_one("span.a-size-base.s-underline-text, a span.a-size-base, span[aria-label*='reviews']")
        review_count = 0
        if review_el:
            text = review_el.get("aria-label", "") if review_el.has_attr("aria-label") else review_el.get_text()
            nums = re.sub(r"[^\d]", "", text)
            review_count = int(nums) if nums else 0

        if not title:
            return None

        return {
            "asin": asin,
            "title": title,
            "selling_price": selling_price,
            "original_price": original_price,
            "discount_pct": discount_pct,
            "rating": rating,
            "review_count": review_count,
            "brand": brand,
        }

    def scrape_search(self, brand: str, max_pages: int = 3) -> list[dict]:
        """Scrape search results for a brand, returning list of product dicts."""
        products: list[dict] = []
        seen_asins: set[str] = set()

        for page in range(1, max_pages + 1):
            url = f"https://www.amazon.in/s?k={urllib.parse.quote_plus(brand + ' luggage trolley')}&page={page}"
            logger.info("Scraping search page %d for %s", page, brand)
            soup = self._get(url)
            if not soup:
                continue

            cards = soup.select('div[data-component-type="s-search-result"]')
            for card in cards:
                prod = self._parse_product(card, brand)
                if prod and prod["asin"] not in seen_asins:
                    seen_asins.add(prod["asin"])
                    products.append(prod)

            if len(products) >= 10:
                break  # target met

        logger.info("Found %d products for %s", len(products), brand)
        return products

    # ------------------------------------------------------------------
    # Review scraping
    # ------------------------------------------------------------------
    def scrape_reviews(self, asin: str, max_pages: int = 5) -> list[dict]:
        """Scrape reviews for a single ASIN."""
        reviews: list[dict] = []

        for page in range(1, max_pages + 1):
            url = f"https://www.amazon.in/product-reviews/{asin}/?reviewerType=all_reviews&pageNumber={page}"
            logger.info("Scraping reviews for %s page %d", asin, page)
            soup = self._get(url, render=True)
            if not soup:
                break

            review_els = soup.select('div[data-hook="review"]')
            if not review_els:
                break

            for rev in review_els:
                # Star rating
                star_el = rev.select_one('i[data-hook="review-star-rating"] span, i[data-hook="cmps-review-star-rating"] span')
                star = None
                if star_el:
                    m = re.search(r"([\d.]+)", star_el.get_text())
                    if m:
                        star = float(m.group(1))

                # Title
                title_el = rev.select_one('a[data-hook="review-title"] span, span[data-hook="review-title"]')
                title = title_el.get_text(strip=True) if title_el else ""

                # Body
                body_el = rev.select_one('span[data-hook="review-body"]')
                body = body_el.get_text(strip=True) if body_el else ""

                if body:
                    reviews.append({
                        "asin": asin,
                        "review_title": title,
                        "review_text": body,
                        "star_rating": star,
                    })

        logger.info("Scraped %d reviews for ASIN %s", len(reviews), asin)
        return reviews

    # ------------------------------------------------------------------
    # Full pipeline for one brand
    # ------------------------------------------------------------------
    def scrape_brand(self, brand: str) -> dict:
        """Scrape products + reviews for a brand. Returns raw data dict."""
        products = self.scrape_search(brand)
        all_reviews: list[dict] = []

        for prod in products:
            revs = self.scrape_reviews(prod["asin"])
            all_reviews.extend(revs)
            if len(all_reviews) >= 50:
                break  # target met

        return {"brand": brand, "products": products, "reviews": all_reviews}

    def scrape_all_brands(self) -> list[dict]:
        """Scrape all brands and save raw JSON files."""
        all_data: list[dict] = []
        for brand in BRANDS:
            logger.info("=== Starting scrape for brand: %s ===", brand)
            data = self.scrape_brand(brand)
            # Save raw JSON
            fname = os.path.join(DATA_RAW_DIR, f"{brand.lower().replace(' ', '_')}.json")
            with open(fname, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            logger.info("Saved raw data to %s", fname)
            all_data.append(data)
        return all_data


if __name__ == "__main__":
    scraper = AmazonScraper()
    scraper.scrape_all_brands()
