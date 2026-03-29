# 🧳 Luggage Brand Competitive Intelligence Dashboard

> Scrape, analyze, and visualize competitive intelligence for luggage brands on Amazon India & Flipkart.

![Python](https://img.shields.io/badge/Python-3.10+-3776ab?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-ff4b4b?logo=streamlit&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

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
│   ├── serp_scraper.py        # SerpAPI → Amazon India product data
│   ├── flipkart_reviews.py    # Flipkart → review scraping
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

> **Honest note:** Amazon India aggressively blocks scrapers. We use a two-source approach.

### Source 1 — Amazon India product data via SerpAPI
- **SerpAPI** provides structured Amazon search results as JSON via their API
- Free tier: 100 searches/month at [serpapi.com](https://serpapi.com)
- We run **1 search per brand** (5 searches total), extracting: title, ASIN, price, rating, review count, discount
- This gives us real, up-to-date product listing data from Amazon India

### Source 2 — Reviews via Flipkart
- All 5 luggage brands are available on both Amazon India and Flipkart
- Flipkart is scraped directly using `requests` + `BeautifulSoup` (no proxy needed)
- We search for each brand, find product pages, then scrape review text + ratings
- Target: **50+ reviews per brand**

### Fallback — Synthetic Data
- If either SerpAPI or Flipkart scraping fails (e.g., no API key, CAPTCHA blocks), the pipeline **automatically generates realistic synthetic data** using `data/generate_sample_data.py`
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
2. Scrape reviews from Flipkart (direct requests)
3. Fall back to synthetic data if scraping fails
4. Run VADER sentiment analysis on all reviews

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
- **Products**: Amazon India via SerpAPI (structured JSON, no HTML parsing)
- **Reviews**: Flipkart (same brands available on both platforms)
- **Fallback**: Synthetic data generator with realistic distributions
- **Rate limiting**: 1-second delay between Flipkart requests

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

1. **Two-source data**: Product listings are from Amazon India, but reviews are from Flipkart. While the brands and product lines overlap, specific product models may differ
2. **Data freshness**: Data is a snapshot at scrape time; prices and reviews change continuously
3. **Flipkart anti-bot**: Flipkart may occasionally serve CAPTCHA pages; the synthetic fallback handles this gracefully
4. **VADER limitations**: Rule-based sentiment may miss sarcasm, context-dependent language, and non-English reviews
5. **SerpAPI free tier**: Limited to 100 searches/month (sufficient for 5 brands × 1 search)
6. **Keyword-based aspects**: Aspect detection relies on exact keyword matches

## 📄 License

MIT License — feel free to use and modify for your own competitive intelligence needs.
