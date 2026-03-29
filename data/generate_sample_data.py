"""
Generates synthetic but realistic products and reviews data for the Amazon India Luggage Dashboard.
Used as a fallback when scraping fails due to Amazon HTML structure changes or ScraperAPI blocks.
"""

import os
import random
import uuid
import pandas as pd
from datetime import datetime

# Set seed for reproducibility
random.seed(42)

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
CLEANED_DIR = os.path.join(BASE_DIR, "data", "cleaned")
os.makedirs(CLEANED_DIR, exist_ok=True)

# --------------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------------

BRANDS_CONFIG = {
    "Safari": {"price_range": (2000, 8000), "rating_bias": 4.1},
    "Skybags": {"price_range": (1500, 6000), "rating_bias": 3.9},
    "American Tourister": {"price_range": (3000, 12000), "rating_bias": 4.4},
    "VIP": {"price_range": (2500, 9000), "rating_bias": 4.2},
    "Nasher Miles": {"price_range": (2000, 7000), "rating_bias": 4.0},
}

PRODUCTS_PER_BRAND = 15
REVIEWS_PER_BRAND = 60

# Realistic luggage aspect descriptors
ASPECTS = {
    "wheels": {
        "positive": ["smooth rolling", "spinner wheels glide effortlessly", "great 360 wheels", "wheels are sturdy"],
        "negative": ["wheels broke after one trip", "rolling is stiff", "spinner wheels get stuck", "flimsy wheels"],
    },
    "handle": {
        "positive": ["telescopic handle is smooth", "comfortable grip", "extendable handle works perfectly"],
        "negative": ["handle feels loose", "telescopic handle gets stuck", "grip broke easily", "wobbly handle"],
    },
    "zipper": {
        "positive": ["sturdy zippers", "zip opens smoothly", "high quality lock and zipper"],
        "negative": ["zipper broke off", "zip gets stuck", "lock mechanism failed", "cheap zipper"],
    },
    "durability": {
        "positive": ["very durable", "strong build", "survived rough airport handling", "great quality"],
        "negative": ["cracked on first use", "shell dented easily", "poor durability", "scratches very easily"],
    },
    "size": {
        "positive": ["spacious and large capacity", "perfect cabin size", "fits a lot", "compact but roomy"],
        "negative": ["smaller than expected", "not enough capacity", "too bulky", "dimensions lie"],
    },
    "material": {
        "positive": ["nice hard shell", "premium fabric material", "polycarbonate feels tough", "looks premium"],
        "negative": ["cheap plastic material", "fabric tore easily", "shell feels too thin"],
    }
}

GENERIC_GOOD = ["Loved it!", "Worth the money.", "Highly recommended.", "Good purchase.", "Value for money."]
GENERIC_BAD = ["Do not buy.", "Waste of money.", "Terrible.", "Regret buying this.", "Not worth it."]


def generate_asin() -> str:
    """Generate a realistic looking Amazon ASIN (10 chars, starting with B0)."""
    return "B0" + "".join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", k=8))


def generate_title(brand: str) -> str:
    """Generate a realistic product title."""
    materials = ["Polycarbonate", "Polypropylene", "Soft Sided", "Hard Sided"]
    types = ["Cabin Luggage", "Check-in Luggage", "Trolley Bag", "Suitcase"]
    sizes = ["55 Cms", "65 Cms", "75 Cms", "80 Cms"]
    colors = ["Black", "Blue", "Red", "Cyan", "Grey", "Teal"]
    
    return f"{brand} {random.choice(materials)} {random.choice(sizes)} {random.choice(colors)} {random.choice(types)} (4 Wheels)"


def generate_review_text(rating: int) -> str:
    """Generate review text tailored somewhat to the star rating, mentioning aspects."""
    is_positive = rating >= 4
    is_neutral = rating == 3
    
    # Pick 1-3 aspects to mention
    num_aspects = random.randint(1, 3)
    aspect_keys = random.sample(list(ASPECTS.keys()), num_aspects)
    
    sentences = []
    
    for aspect in aspect_keys:
        if is_positive:
            sentences.append(random.choice(ASPECTS[aspect]["positive"]))
        elif is_neutral:
            # 50/50 mix for a 3-star review
            sentiment = "positive" if random.random() > 0.5 else "negative"
            sentences.append(random.choice(ASPECTS[aspect][sentiment]))
        else:
            sentences.append(random.choice(ASPECTS[aspect]["negative"]))
            
    # Add a generic closer
    if is_positive:
        sentences.append(random.choice(GENERIC_GOOD))
    elif not is_neutral:
        sentences.append(random.choice(GENERIC_BAD))
        
    return ". ".join(s.capitalize() for s in sentences)


# --------------------------------------------------------------------------------
# Main Generation
# --------------------------------------------------------------------------------

def run_generation():
    print("Generating sample data...")
    products_db = []
    reviews_db = []
    
    for brand, config in BRANDS_CONFIG.items():
        min_p, max_p = config["price_range"]
        bias = config["rating_bias"]
        
        # Track ASINs for this brand to assign reviews to
        brand_asins = []
        
        # 1. Generate Products
        for _ in range(PRODUCTS_PER_BRAND):
            asin = generate_asin()
            brand_asins.append(asin)
            
            # Pricing logic
            selling_price = random.randint(min_p, max_p)
            discount_pct = round(random.uniform(20.0, 80.0), 1)
            original_price = round(selling_price / (1 - (discount_pct / 100)))
            
            # Review count & rating
            review_count = random.randint(0, 5000)
            
            # Shift the rating based on the brand's bias (add some noise)
            rating = min(5.0, max(1.0, round(random.gauss(bias, 0.4), 1)))
            
            products_db.append({
                "asin": asin,
                "title": generate_title(brand),
                "selling_price": float(selling_price),
                "original_price": float(original_price),
                "discount_pct": discount_pct,
                "rating": rating,
                "review_count": review_count,
                "brand": brand
            })
            
        # 2. Generate Reviews
        for _ in range(REVIEWS_PER_BRAND):
            asin = random.choice(brand_asins)  # attach review to a random product from this brand
            
            # Match the review star rating roughly to the brand's average rating
            star_rating = min(5, max(1, int(round(random.gauss(bias, 1.0)))))
            
            # Title based on stars
            if star_rating >= 4:
                r_title = random.choice(["Excellent", "Good quality", "Worth it", "Happy with purchase"])
            elif star_rating == 3:
                r_title = random.choice(["Okay product", "Average", "Decent but could be better"])
            else:
                r_title = random.choice(["Poor quality", "Not recommended", "Disappointed", "Bad product"])
                
            text = generate_review_text(star_rating)
            
            reviews_db.append({
                "asin": asin,
                "review_title": r_title,
                "review_text": text,
                "star_rating": float(star_rating)
            })

    # Convert to pandas and save
    df_products = pd.DataFrame(products_db)
    df_reviews = pd.DataFrame(reviews_db)
    
    prod_path = os.path.join(CLEANED_DIR, "products.csv")
    rev_path = os.path.join(CLEANED_DIR, "reviews.csv")
    
    df_products.to_csv(prod_path, index=False)
    df_reviews.to_csv(rev_path, index=False)
    
    print(f"✅ Generated {len(df_products)} products to {prod_path}")
    print(f"✅ Generated {len(df_reviews)} reviews to {rev_path}")


def generate_reviews_for_products(products_df: pd.DataFrame, reviews_per_brand: int = 60):
    """
    Generate synthetic reviews that reference REAL ASINs from a products DataFrame.
    Called when SerpAPI returns real products but Flipkart returns 0 reviews.
    """
    print("Generating synthetic reviews for real product ASINs...")
    reviews_db = []

    # Group products by brand
    for brand, group in products_df.groupby("brand"):
        brand_asins = group["asin"].tolist()
        if not brand_asins:
            continue

        # Get the average rating for this brand to bias review stars
        avg_rating = group["rating"].mean()
        bias = avg_rating if pd.notna(avg_rating) else 4.0

        for _ in range(reviews_per_brand):
            asin = random.choice(brand_asins)
            star_rating = min(5, max(1, int(round(random.gauss(bias, 1.0)))))

            if star_rating >= 4:
                r_title = random.choice(["Excellent", "Good quality", "Worth it", "Happy with purchase"])
            elif star_rating == 3:
                r_title = random.choice(["Okay product", "Average", "Decent but could be better"])
            else:
                r_title = random.choice(["Poor quality", "Not recommended", "Disappointed", "Bad product"])

            text = generate_review_text(star_rating)

            reviews_db.append({
                "asin": asin,
                "review_title": r_title,
                "review_text": text,
                "star_rating": float(star_rating),
            })

    df_reviews = pd.DataFrame(reviews_db)
    rev_path = os.path.join(CLEANED_DIR, "reviews.csv")
    df_reviews.to_csv(rev_path, index=False)
    print(f"✅ Generated {len(df_reviews)} reviews (for real ASINs) to {rev_path}")


if __name__ == "__main__":
    run_generation()

