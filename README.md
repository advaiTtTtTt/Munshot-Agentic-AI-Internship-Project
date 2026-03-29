# 🧳 Luggage Brand Competitive Intelligence Dashboard

> Scrape, analyze, and visualize competitive intelligence for luggage brands on Amazon India & Flipkart.

![Python](https://img.shields.io/badge/Python-3.10+-3776ab?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-ff4b4b?logo=streamlit&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)
[![Repository](https://img.shields.io/badge/GitHub-Repository-181717?logo=github)](https://github.com/advaiTtTtTt/Munshot-Agentic-AI-Internship-Project)

## 📋 Overview

This project provides an end-to-end pipeline for competitive intelligence on India's luggage market. It fetches product listings and reviews for **5 major brands**, performs sentiment analysis, and presents the findings through an interactive Streamlit dashboard with AI-powered insights.

### Brands Tracked
- Safari
- Skybags
- American Tourister
- VIP
- Nasher Miles

## 🏗️ Architecture

```
Munshot/
├── scraper/
│   ├── serp_scraper.py        # SerpAPI → Amazon India products & reviews
│   ├── amazon_scraper.py      # (Legacy) Direct Amazon scraper
│   └── data_cleaner.py        # Raw JSON → cleaned CSV pipeline
├── analysis/
│   ├── sentiment.py           # NLTK VADER sentiment + aspect analysis
│   └── agent_insights.py      # Groq API (Llama 3.3 70B) AI insights
├── data/
│   ├── raw/                   # Raw JSON per brand
│   ├── cleaned/               # products.csv, reviews.csv
│   └── generate_sample_data.py  # Synthetic data fallback generator
├── dashboard/
│   └── app.py                 # Streamlit dashboard (4 tabs)
├── main.py                    # Pipeline orchestrator
├── requirements.txt
└── README.md
```

## 🔌 Data Collection Strategy

> **Honest note:** Amazon India aggressively blocks traditional scrapers. We bypass this entirely by using SerpAPI.

### Source 1 — Amazon India product data via SerpAPI
- **SerpAPI** provides structured Amazon search results as JSON via their API
- Free tier: 100 searches/month at [serpapi.com](https://serpapi.com)
- We run **1 search per brand** (5 searches total), extracting: title, ASIN, price, rating, review count, discount
- This gives us real, up-to-date product listing data from Amazon India

### Source 2 — Real Amazon Reviews via SerpAPI
- We use SerpAPI's `amazon_product` engine (which extracts from Amazon's internal `reviews_information` endpoint).
- We dynamically iterate through the collected ASINs and fetch up to 16 product review queries per brand.
- The pipeline securely caps at **80 review API calls** total, keeping us safely under the 100/month free tier limit when combined with the 5 product searches.
- Reviews are deduplicated by text to maintain analytical integrity.

### Fallback — Synthetic Data
- If SerpAPI limits are exhausted and zero reviews are returned, the pipeline **automatically generates realistic synthetic data** using `data/generate_sample_data.py`
- Synthetic data includes 15 products/brand and 60 reviews/brand with realistic prices, ratings, and review text mentioning aspects like wheels, handles, zippers, durability, size, and material
- The dashboard works identically with both real and synthetic data

## 🚀 Setup

### 1. Install Dependencies
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Create `.env` File
```bash
cp .env.template .env
```
Then fill in your keys:
```env
SERPAPI_KEY=your_serpapi_key_here       # Required for real product data
GROQ_API_KEY=your_groq_api_key_here    # Required for AI insights tab
```

- **SerpAPI**: Free tier at [serpapi.com](https://serpapi.com) (100 searches/month)
- **Groq**: Free API at [console.groq.com](https://console.groq.com)

### 3. Run the Pipeline
```bash
python main.py
```
This will:
1. Fetch product data from Amazon India via SerpAPI (5 API calls)
2. Fetch genuine Amazon product reviews via SerpAPI (max 80 API calls distributed across all brands)
3. Deduplicate reviews to ensure data quality
4. Fall back to synthetic data ONLY if scraping completely fails
5. Run VADER sentiment analysis on all reviews

### 4. Launch the Dashboard
```bash
streamlit run dashboard/app.py
```

## 📊 Dashboard Features

| Tab | Features |
|-----|----------|
| **📊 Overview** | Metric cards, Price vs Rating scatter, Sentiment bar chart |
| **🏷️ Brand Comparison** | Sortable comparison table, grouped bar chart, radar/spider chart |
| **🔍 Product Drilldown** | Brand/product selectors, top positive/negative reviews, aspect sentiment |
| **🤖 Agent Insights** | AI-generated market intelligence via Groq Llama 3.3 70B |

### Sidebar Filters
- Brand multiselect
- Price range slider (₹500 – ₹15,000)
- Minimum rating slider
- Sentiment filter (All / Positive / Negative)

## 🔬 Methodology

### Data Collection
- **Products**: Amazon India via SerpAPI (`amazon` engine, structured JSON)
- **Reviews**: Amazon India via SerpAPI (`amazon_product` engine, structured JSON)
- **Data Quality**: Hardcoded API limits (to conserve free tier) and deduplication for identical review texts across variants.
- **Fallback**: Synthetic data generator safely bridged to scraped ASINs.

### Sentiment Analysis
- **Engine**: NLTK VADER (Valence Aware Dictionary and sEntiment Reasoner)
- **Scoring**: Compound score from -1 (most negative) to +1 (most positive)
- **Thresholds**: Positive (> 0.05), Negative (< -0.05), Neutral (in between)
- **Aspect Analysis**: Keyword-based detection for 6 luggage aspects:
  - Wheels, Handle, Material, Zipper, Durability, Size

### AI Insights
- **Model**: Llama 3.3 70B Versatile (via Groq)
- **Context**: Brand summary statistics (price, discount, rating, reviews, sentiment)
- **Output**: 5 actionable, non-obvious competitive insights

## ⚠️ Limitations

1. **SerpAPI free tier**: Limited to 100 searches/month. The pipeline deliberately restricts runs to ~85 calls total to remain viable on a free account.
2. **Data freshness**: Data is a snapshot at scrape time; prices and reviews change continuously.
3. **VADER limitations**: Rule-based sentiment may miss sarcasm, context-dependent language, and non-English reviews.
4. **Keyword-based aspects**: Aspect detection relies on exact keyword matches.

## 📄 License

MIT License — feel free to use and modify for your own competitive intelligence needs.
