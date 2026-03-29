"""
Flipkart review scraper for luggage brands.
Flipkart has minimal anti-bot protection, so we can scrape reviews directly.
"""

import os
import re
import time
import logging

import requests
import pandas as pd
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

BRANDS = ["Safari", "Skybags", "American Tourister", "VIP", "Nasher Miles"]
REQUEST_DELAY = 1  # seconds between requests

CLEANED_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "cleaned")
os.makedirs(CLEANED_DIR, exist_ok=True)


class FlipkartReviewScraper:
    """Scrapes product reviews from Flipkart."""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        })

    def _get(self, url: str) -> BeautifulSoup | None:
        """GET with error handling and polite delay."""
        try:
            resp = self.session.get(url, timeout=15)
            time.sleep(REQUEST_DELAY)
            if resp.status_code != 200:
                logger.warning("Non-200 status %s for %s", resp.status_code, url)
                return None
            return BeautifulSoup(resp.text, "lxml")
        except Exception as exc:
            logger.error("Request failed for %s: %s", url, exc)
            return None

    # ------------------------------------------------------------------
    # Step 1: Search Flipkart to find product PIDs
    # ------------------------------------------------------------------
    def search_products(self, brand: str, max_products: int = 10) -> list[dict]:
        """Search Flipkart for luggage products and return list of {pid, name, url}."""
        query = f"{brand} luggage trolley"
        url = f"https://www.flipkart.com/search?q={requests.utils.quote(query)}&sort=popularity"
        logger.info("Searching Flipkart for: %s", query)

        soup = self._get(url)
        if not soup:
            return []

        products = []
        # Find all product links
        links = soup.find_all("a", href=re.compile(r"/p/itm"))
        seen_pids = set()

        for link in links:
            href = link.get("href", "")
            m = re.search(r"pid=([A-Z0-9]+)", href)
            if not m:
                continue
            pid = m.group(1)
            if pid in seen_pids:
                continue
            seen_pids.add(pid)

            # Extract title from innerText or title attr
            title = link.get("title", "") or link.get_text(strip=True)

            products.append({
                "pid": pid,
                "name": title[:100],
                "url": f"https://www.flipkart.com{href}",
            })

            if len(products) >= max_products:
                break

        logger.info("Found %d product links for %s on Flipkart", len(products), brand)
        return products

    # ------------------------------------------------------------------
    # Step 2: Scrape reviews for a product
    # ------------------------------------------------------------------
    def scrape_product_reviews(self, pid: str, product_name: str, brand: str,
                                max_pages: int = 3) -> list[dict]:
        """Scrape reviews for a single product PID."""
        reviews = []

        for page in range(1, max_pages + 1):
            # Flipkart review URL
            url = (
                f"https://www.flipkart.com/reviews/{requests.utils.quote(product_name)}"
                f"/product-reviews/itm?pid={pid}&page={page}"
            )
            logger.info("Scraping reviews for %s page %d", pid[:8], page)
            soup = self._get(url)
            if not soup:
                break

            # Find review containers
            review_divs = soup.find_all("div", class_=re.compile(r"_27M-vq"))
            if not review_divs:
                # Try alternate class names
                review_divs = soup.find_all("div", attrs={"class": re.compile(r"col _2wzgFH|EKIDcK")})
            if not review_divs:
                break

            for div in review_divs:
                # Star rating
                star_el = div.find("div", class_=re.compile(r"_3LWZlK|XQDdHH"))
                star = None
                if star_el:
                    try:
                        star = float(star_el.get_text(strip=True))
                    except ValueError:
                        pass

                # Review title
                title_el = div.find("p", class_=re.compile(r"_2-N8zT|z9E0IG"))
                title = title_el.get_text(strip=True) if title_el else ""

                # Review body
                body_el = div.find("div", class_=re.compile(r"t-ZTKy|ZmyHeo"))
                body = ""
                if body_el:
                    # Remove "READ MORE" text
                    body = body_el.get_text(strip=True).replace("READ MORE", "").strip()

                if body and len(body) > 10:
                    reviews.append({
                        "asin": pid,  # Compatibility with existing pipeline
                        "review_title": title,
                        "review_text": body,
                        "star_rating": star,
                        "brand": brand,
                    })

        logger.info("Scraped %d reviews for PID %s", len(reviews), pid[:8])
        return reviews

    # ------------------------------------------------------------------
    # Full pipeline for one brand
    # ------------------------------------------------------------------
    def scrape_brand_reviews(self, brand: str, target_reviews: int = 50) -> list[dict]:
        """Scrape reviews for a brand until we hit the target count."""
        products = self.search_products(brand)
        all_reviews = []

        for prod in products:
            if len(all_reviews) >= target_reviews:
                break
            revs = self.scrape_product_reviews(
                prod["pid"], prod["name"], brand, max_pages=3
            )
            all_reviews.extend(revs)

        logger.info("Total %d reviews for brand %s", len(all_reviews), brand)
        return all_reviews

    def scrape_all_brands(self) -> pd.DataFrame:
        """Scrape reviews for all brands and return a combined DataFrame."""
        all_reviews = []
        for brand in BRANDS:
            logger.info("=== Scraping Flipkart reviews for: %s ===", brand)
            reviews = self.scrape_brand_reviews(brand, target_reviews=50)
            all_reviews.extend(reviews)

        df = pd.DataFrame(all_reviews)

        # Drop the 'brand' column used internally — the dashboard joins on ASIN
        # Actually keep brand for reviews that don't match product ASINs
        if not df.empty:
            csv_path = os.path.join(CLEANED_DIR, "reviews.csv")
            df.to_csv(csv_path, index=False)
            logger.info("Saved %d reviews to %s", len(df), csv_path)
        return df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s — %(levelname)s — %(message)s")
    scraper = FlipkartReviewScraper()
    df = scraper.scrape_all_brands()
    print(f"Total reviews: {len(df)}")
    if not df.empty:
        print(df.head())
