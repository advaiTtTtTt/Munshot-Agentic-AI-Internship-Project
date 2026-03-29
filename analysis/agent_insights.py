"""
Agent Insights module — uses Groq API (Llama 3.3 70B) to generate
AI-powered competitive intelligence insights.
"""

import os
import logging

import pandas as pd
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s — %(levelname)s — %(message)s")
logger = logging.getLogger(__name__)


def generate_insights(summary_df: pd.DataFrame) -> str:
    """
    Call Groq API with brand summary data and return markdown insights.

    Parameters
    ----------
    summary_df : pd.DataFrame
        Brand summary table with columns like brand, avg_price, avg_discount,
        avg_rating, review_count, avg_sentiment, etc.

    Returns
    -------
    str
        Markdown-formatted insights or an error message.
    """
    api_key = os.getenv("GROQ_API_KEY", "")
    if not api_key:
        return "⚠️ **GROQ_API_KEY** not set. Please add it to your `.env` file to enable AI insights."

    try:
        from groq import Groq

        client = Groq(api_key=api_key)

        summary_text = summary_df.to_string(index=False)

        prompt = (
            "You are a market intelligence analyst. Based on this "
            "Amazon India luggage brand competitive data:\n\n"
            f"{summary_text}\n\n"
            "Generate exactly 5 non-obvious, decision-ready insights that a "
            "brand manager would find actionable. Look for anomalies, "
            "pricing patterns, sentiment gaps, and market opportunities. "
            "Format as numbered list with bold headers."
        )

        chat_completion = client.chat.completions.create(
            messages=[
                {"role": "system", "content": "You are a competitive intelligence analyst specializing in the Indian e-commerce market."},
                {"role": "user", "content": prompt},
            ],
            model="llama-3.3-70b-versatile",
            temperature=0.7,
            max_tokens=1500,
        )

        return chat_completion.choices[0].message.content

    except ImportError:
        return "⚠️ `groq` package not installed. Run `pip install groq` to enable AI insights."
    except Exception as exc:
        logger.error("Groq API call failed: %s", exc)
        return f"⚠️ AI Insights generation failed: {exc}"
