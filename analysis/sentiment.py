"""
Sentiment analysis module using NLTK VADER.
Provides review-level and aspect-level sentiment scoring.
"""

import os
import logging

import pandas as pd
import nltk
from nltk.sentiment.vader import SentimentIntensityAnalyzer

logging.basicConfig(level=logging.INFO, format="%(asctime)s — %(levelname)s — %(message)s")
logger = logging.getLogger(__name__)

# Ensure VADER lexicon is available
try:
    nltk.data.find("sentiment/vader_lexicon.zip")
except LookupError:
    nltk.download("vader_lexicon", quiet=True)

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
CLEANED_DIR = os.path.join(BASE_DIR, "data", "cleaned")

# Aspect keywords mapping
ASPECT_KEYWORDS: dict[str, list[str]] = {
    "wheels": ["wheel", "rolling", "spinner", "smooth"],
    "handle": ["handle", "grip", "telescopic", "extend"],
    "material": ["material", "fabric", "shell", "hard", "soft", "plastic"],
    "zipper": ["zipper", "zip", "lock", "open", "close"],
    "durability": ["durable", "broke", "cracked", "damage", "strong", "quality", "lasted"],
    "size": ["size", "spacious", "capacity", "fit", "large", "small", "compact"],
}


def analyze_sentiment(reviews_df: pd.DataFrame) -> pd.DataFrame:
    """
    Add sentiment scores and labels to the reviews dataframe.
    Columns added: sentiment_score, sentiment_label
    """
    if reviews_df.empty:
        reviews_df["sentiment_score"] = []
        reviews_df["sentiment_label"] = []
        return reviews_df

    sia = SentimentIntensityAnalyzer()

    scores = reviews_df["review_text"].astype(str).apply(
        lambda text: sia.polarity_scores(text)["compound"]
    )
    reviews_df = reviews_df.copy()
    reviews_df["sentiment_score"] = scores

    def _label(score: float) -> str:
        if score > 0.05:
            return "positive"
        elif score < -0.05:
            return "negative"
        return "neutral"

    reviews_df["sentiment_label"] = reviews_df["sentiment_score"].apply(_label)
    return reviews_df


def brand_sentiment_summary(reviews_df: pd.DataFrame, products_df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute per-brand sentiment summary.
    Returns DataFrame with columns:
      brand, avg_sentiment, pct_positive, pct_negative, pct_neutral
    """
    if reviews_df.empty or products_df.empty:
        return pd.DataFrame(columns=["brand", "avg_sentiment", "pct_positive", "pct_negative", "pct_neutral"])

    # Map ASIN → brand
    asin_brand = products_df.set_index("asin")["brand"].to_dict()
    df = reviews_df.copy()
    df["brand"] = df["asin"].map(asin_brand)
    df = df.dropna(subset=["brand"])

    summary = df.groupby("brand").agg(
        avg_sentiment=("sentiment_score", "mean"),
        total=("sentiment_label", "count"),
        positive=("sentiment_label", lambda x: int((x == "positive").sum())),
        negative=("sentiment_label", lambda x: int((x == "negative").sum())),
        neutral=("sentiment_label", lambda x: int((x == "neutral").sum())),
    ).reset_index()

    summary["pct_positive"] = (summary["positive"] / summary["total"] * 100).round(1)
    summary["pct_negative"] = (summary["negative"] / summary["total"] * 100).round(1)
    summary["pct_neutral"] = (summary["neutral"] / summary["total"] * 100).round(1)
    summary["avg_sentiment"] = summary["avg_sentiment"].round(3)

    return summary[["brand", "avg_sentiment", "pct_positive", "pct_negative", "pct_neutral"]]


def aspect_sentiment(reviews_df: pd.DataFrame, products_df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute aspect-level sentiment per brand.
    Returns DataFrame: brand, aspect, avg_score, mention_count
    """
    if reviews_df.empty or products_df.empty:
        return pd.DataFrame(columns=["brand", "aspect", "avg_score", "mention_count"])

    sia = SentimentIntensityAnalyzer()
    asin_brand = products_df.set_index("asin")["brand"].to_dict()
    df = reviews_df.copy()
    df["brand"] = df["asin"].map(asin_brand)
    df = df.dropna(subset=["brand"])

    rows: list[dict] = []
    for brand, group in df.groupby("brand"):
        for aspect, keywords in ASPECT_KEYWORDS.items():
            pattern = "|".join(keywords)
            matches = group[group["review_text"].str.lower().str.contains(pattern, na=False)]
            if not matches.empty:
                avg_score = matches["review_text"].apply(
                    lambda t: sia.polarity_scores(str(t))["compound"]
                ).mean()
                rows.append({
                    "brand": brand,
                    "aspect": aspect,
                    "avg_score": round(avg_score, 3),
                    "mention_count": len(matches),
                })
            else:
                rows.append({
                    "brand": brand,
                    "aspect": aspect,
                    "avg_score": 0.0,
                    "mention_count": 0,
                })

    return pd.DataFrame(rows)


def run_sentiment_analysis() -> pd.DataFrame:
    """
    Load cleaned reviews, run sentiment analysis, save updated CSV.
    Returns the updated reviews DataFrame.
    """
    reviews_path = os.path.join(CLEANED_DIR, "reviews.csv")
    if not os.path.exists(reviews_path):
        logger.warning("reviews.csv not found at %s", reviews_path)
        return pd.DataFrame()

    try:
        reviews_df = pd.read_csv(reviews_path)
    except pd.errors.EmptyDataError:
        logger.warning("reviews.csv is empty. No sentiment analysis performed.")
        return pd.DataFrame()

    reviews_df = analyze_sentiment(reviews_df)
    reviews_df.to_csv(reviews_path, index=False)
    logger.info("Sentiment analysis complete. Updated %s (%d reviews)", reviews_path, len(reviews_df))
    return reviews_df


if __name__ == "__main__":
    run_sentiment_analysis()
