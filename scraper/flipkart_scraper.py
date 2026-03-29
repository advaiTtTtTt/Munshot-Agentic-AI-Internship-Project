"""
Flipkart scraper for luggage brand product listings and reviews.
Since Amazon blocking is tough, we use Flipkart as the primary real data source.
"""

import os
import re
import json
import time
import logging
import urllib.parse
from contextlib import suppress

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s — %(levelname)s — %(message)s")
logger = logging.getLogger(__name__)

BRANDS = ["Safari", "Skybags", "American Tourister", "VIP", "Nasher Miles"]
REQUEST_DELAY = 1  # seconds between requests

DATA_RAW_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "raw")
os.makedirs(DATA_RAW_DIR, exist_ok=True)

class FlipkartScraper:
    """Scrapes Flipkart product listings and reviews."""

    def __init__(self):
        # We can use ScraperAPI if provided, else use direct requests with headers
        self.api_key = os.getenv("SCRAPERAPI_KEY", "")
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        })

    def _proxy_url(self, target_url: str) -> str:
        """Build ScraperAPI proxy URL if available."""
        if self.api_key and self.api_key != "your_scraperapi_key_here":
            encoded = urllib.parse.quote_plus(target_url)
            return f"http://api.scraperapi.com?api_key={self.api_key}&url={encoded}&render=true&country_code=in"
        return target_url

    def _get(self, url: str) -> BeautifulSoup | None:
        """GET with error handling and delay."""
        target = self._proxy_url(url)
        try:
            resp = self.session.get(target, timeout=30)
            if resp.status_code != 200:
                logger.warning("Non-200 status %s for %s", resp.status_code, url)
                return None
            time.sleep(REQUEST_DELAY)
            return BeautifulSoup(resp.text, "lxml")
        except Exception as exc:
            logger.error("Request failed for %s: %s", url, exc)
            return None

    # ------------------------------------------------------------------
    # Extraction Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _parse_price(text: str) -> float | None:
        if not text:
            return None
        nums = re.sub(r"[^\d.]", "", text.replace(",", ""))
        try:
            return float(nums) if nums else None
        except ValueError:
            return None

    def _parse_product(self, card, brand: str) -> dict | None:
        """Parse a single search-result card into a product dict."""
        # Flipkart products usually have links like /product-name/p/itm...?pid=...
        link_el = card.find("a", href=re.compile(r"/p/"))
        if not link_el:
            return None
            
        href = link_el.get("href", "")
        m_pid = re.search(r"pid=([^&]+)", href)
        if not m_pid:
            return None
        pid = m_pid.group(1)
        
        # Title
        title_el = card.find("a", class_=re.compile(r"s1Q9rs|IRpwTa")) or link_el
        title = title_el.get("title") or title_el.get_text(strip=True)
        if not title:
            return None

        # Selling price
        price_el = card.find("div", class_=re.compile(r"_30jeq3"))
        selling_price = self._parse_price(price_el.get_text()) if price_el else None

        # Original price
        orig_el = card.find("div", class_=re.compile(r"_3I9_wc"))
        original_price = self._parse_price(orig_el.get_text()) if orig_el else selling_price

        # Rating
        rating_el = card.find("div", class_=re.compile(r"_3LWZlK"))
        rating = None
        if rating_el:
            m_rat = re.search(r"([\d.]+)", rating_el.get_text())
            if m_rat:
                rating = float(m_rat.group(1))

        # Review count
        review_el = card.find("span", class_=re.compile(r"_2_R_DZ"))
        review_count = 0
        if review_el:
            text = review_el.get_text()
            m_rev = re.search(r"([\d,]+)\s*Reviews?", text, re.IGNORECASE)
            if m_rev:
                nums = m_rev.group(1).replace(",", "")
                review_count = int(nums)

        return {
            "asin": pid,  # Using pid as asin for compatibility
            "title": title,
            "selling_price": selling_price,
            "original_price": original_price,
            "discount_pct": 0.0,  # Calculated in cleaner
            "rating": rating,
            "review_count": review_count,
            "brand": brand,
            "url": f"https://www.flipkart.com{href}"
        }

    def scrape_search(self, brand: str, max_pages: int = 1) -> list[dict]:
        """Scrape search results."""
        products = []
        seen = set()
        
        for page in range(1, max_pages + 1):
            url = f"https://www.flipkart.com/search?q={urllib.parse.quote_plus(brand + ' luggage trolley')}&page={page}"
            logger.info("Scraping Flipkart page %d for %s", page, brand)
            soup = self._get(url)
            if not soup:
                continue

            # Find product cards
            cards = soup.find_all("div", class_=re.compile(r"_4ddWcg|_1xHGtK"))
            for card in cards:
                with suppress(Exception):
                    prod = self._parse_product(card, brand)
                    if prod and prod["asin"] not in seen:
                        seen.add(prod["asin"])
                        products.append(prod)
            
            if len(products) >= 15:
                break
                
        logger.info("Found %d products for %s", len(products), brand)
        return products[:15]

    def scrape_reviews(self, pid: str, product_url: str, max_pages: int = 2) -> list[dict]:
        """Scrape Flipkart reviews. The review URL format uses the product name from the main URL."""
        reviews = []
        
        # Extract the base path for reviews
        m_path = re.search(r"flipkart\.com/([^/]+)/p/", product_url)
        if not m_path:
            return reviews
            
        base_name = m_path.group(1)
        
        for page in range(1, max_pages + 1):
            url = f"https://www.flipkart.com/{base_name}/product-reviews/itm?pid={pid}&page={page}"
            logger.info("Scraping reviews for %s page %d", pid, page)
            soup = self._get(url)
            if not soup:
                break
                
            review_divs = soup.find_all("div", class_=re.compile(r"col _2wzgFH"))
            if not review_divs:
                break
                
            for div in review_divs:
                # Rating
                star_el = div.find("div", class_=re.compile(r"_3LWZlK"))
                star = float(star_el.get_text()) if star_el else None
                
                # Title
                title_el = div.find("p", class_=re.compile(r"_2-N8zT"))
                title = title_el.get_text(strip=True) if title_el else ""
                
                # Text
                text_el = div.find("div", class_=re.compile(r"t-ZTKy"))
                text = text_el.get_text(strip=True).replace("READ MORE", "") if text_el else ""
                
                if text:
                    reviews.append({
                        "asin": pid,
                        "review_title": title,
                        "review_text": text.strip(),
                        "star_rating": star
                    })
                    
        return reviews

    def scrape_brand(self, brand: str) -> dict:
        """Full pipeline for one brand."""
        products = self.scrape_search(brand)
        all_reviews = []
        
        for prod in products:
            revs = self.scrape_reviews(prod["asin"], prod["url"])
            all_reviews.extend(revs)
            if len(all_reviews) >= 60:
                break
                
        return {"brand": brand, "products": products, "reviews": all_reviews}

    def scrape_all_brands(self) -> list[dict]:
        """Scrape all brands and save raw JSON files."""
        all_data = []
        for brand in BRANDS:
            logger.info("=== Starting Flipkart scrape for: %s ===", brand)
            data = self.scrape_brand(brand)
            fname = os.path.join(DATA_RAW_DIR, f"{brand.lower().replace(' ', '_')}.json")
            with open(fname, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            all_data.append(data)
        return all_data

if __name__ == "__main__":
    scraper = FlipkartScraper()
    scraper.scrape_all_brands()
