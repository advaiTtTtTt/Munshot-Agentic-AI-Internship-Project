"""
Competitive Intelligence Dashboard — Amazon India Luggage Brands
Streamlit app with 4 tabs: Overview, Brand Comparison, Product Drilldown, Agent Insights
"""

import os
import sys

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Add project root to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from analysis.sentiment import brand_sentiment_summary, aspect_sentiment
from analysis.agent_insights import generate_insights

# ─── Page Config ──────────────────────────────────────────────────────
st.set_page_config(
    page_title="Luggage Brand Intelligence — Amazon India",
    page_icon="🧳",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ───────────────────────────────────────────────────────
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }

    .metric-card {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
        border: 1px solid #0f3460;
        border-radius: 16px;
        padding: 1.5rem;
        text-align: center;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.3);
        transition: transform 0.2s ease;
    }
    .metric-card:hover {
        transform: translateY(-2px);
    }
    .metric-value {
        font-size: 2.2rem;
        font-weight: 700;
        color: #e94560;
        line-height: 1.2;
    }
    .metric-label {
        font-size: 0.85rem;
        color: #a8a8b3;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin-top: 0.4rem;
    }

    .review-card-positive {
        background: rgba(16, 185, 129, 0.1);
        border-left: 4px solid #10b981;
        border-radius: 8px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.8rem;
    }
    .review-card-negative {
        background: rgba(239, 68, 68, 0.1);
        border-left: 4px solid #ef4444;
        border-radius: 8px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.8rem;
    }
    .review-title {
        font-weight: 600;
        margin-bottom: 0.3rem;
    }
    .review-text {
        font-size: 0.9rem;
        color: #c8c8d0;
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px 8px 0 0;
        padding: 0.5rem 1.5rem;
    }

    div[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0f0f23 0%, #1a1a3e 100%);
    }
</style>
""", unsafe_allow_html=True)

# ─── Data Loading ─────────────────────────────────────────────────────
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "cleaned")


@st.cache_data
def load_products() -> pd.DataFrame:
    path = os.path.join(DATA_DIR, "products.csv")
    if os.path.exists(path):
        return pd.read_csv(path)
    return pd.DataFrame()


@st.cache_data
def load_reviews() -> pd.DataFrame:
    path = os.path.join(DATA_DIR, "reviews.csv")
    if os.path.exists(path):
        return pd.read_csv(path)
    return pd.DataFrame()


products_df = load_products()
reviews_df = load_reviews()

# ─── Sidebar Filters ─────────────────────────────────────────────────
st.sidebar.markdown("## 🧳 Filters")
st.sidebar.markdown("---")

all_brands = sorted(products_df["brand"].unique().tolist()) if not products_df.empty else []
selected_brands = st.sidebar.multiselect("Brands", all_brands, default=all_brands)

price_min_val = int(products_df["selling_price"].min()) if not products_df.empty and products_df["selling_price"].notna().any() else 500
price_max_val = int(products_df["selling_price"].max()) if not products_df.empty and products_df["selling_price"].notna().any() else 15000
# Round to nearest 100 so values align with step=100
price_min_val = max(500, (price_min_val // 100) * 100)
price_max_val = min(15000, ((price_max_val + 99) // 100) * 100)
if price_min_val >= price_max_val:
    price_max_val = price_min_val + 100
price_range = st.sidebar.slider(
    "Price Range (₹)",
    min_value=500, max_value=15000,
    value=(price_min_val, price_max_val),
    step=100,
)

min_rating = st.sidebar.slider("Minimum Rating", 1.0, 5.0, 1.0, 0.5)

sentiment_filter = st.sidebar.radio("Sentiment Filter", ["All", "Positive only", "Negative only"])

st.sidebar.markdown("---")
st.sidebar.markdown(
    "<p style='text-align:center;color:#666;font-size:0.75rem;'>"
    "Built with ❤️ using Streamlit + Plotly</p>",
    unsafe_allow_html=True,
)

# ─── Apply Filters ───────────────────────────────────────────────────
if not products_df.empty:
    filtered_products = products_df[
        (products_df["brand"].isin(selected_brands))
        & (products_df["selling_price"].between(price_range[0], price_range[1]))
        & (products_df["rating"] >= min_rating)
    ].copy()
else:
    filtered_products = pd.DataFrame()

if not reviews_df.empty and not filtered_products.empty:
    filtered_reviews = reviews_df[reviews_df["asin"].isin(filtered_products["asin"])].copy()
    if sentiment_filter == "Positive only" and "sentiment_label" in filtered_reviews.columns:
        filtered_reviews = filtered_reviews[filtered_reviews["sentiment_label"] == "positive"]
    elif sentiment_filter == "Negative only" and "sentiment_label" in filtered_reviews.columns:
        filtered_reviews = filtered_reviews[filtered_reviews["sentiment_label"] == "negative"]
else:
    filtered_reviews = pd.DataFrame()


# ─── Helper: Plotly Theme ────────────────────────────────────────────
PLOTLY_LAYOUT = dict(
    template="plotly_dark",
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Inter, sans-serif"),
    margin=dict(l=40, r=40, t=50, b=40),
)

BRAND_COLORS = {
    "Safari": "#e94560",
    "Skybags": "#0ea5e9",
    "American Tourister": "#f59e0b",
    "VIP": "#10b981",
    "Nasher Miles": "#8b5cf6",
}

# ─── Title ────────────────────────────────────────────────────────────
st.markdown("# 🧳 Luggage Brand Intelligence")
st.markdown("##### Competitive analysis of top luggage brands on Amazon India")
st.markdown("---")

# ─── Check if data exists ────────────────────────────────────────────
if products_df.empty:
    st.warning(
        "⚠️ **No data found.** Run `python main.py` first to scrape and process data.\n\n"
        "```bash\npython main.py          # scrapes + analyzes data\n"
        "streamlit run dashboard/app.py   # launches dashboard\n```"
    )
    st.stop()

# ─── Tabs ─────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs(["📊 Overview", "🏷️ Brand Comparison", "🔍 Product Drilldown", "🤖 Agent Insights"])

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# TAB 1: Overview
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with tab1:
    # Metric Cards
    n_brands = filtered_products["brand"].nunique()
    n_products = len(filtered_products)
    n_reviews = len(filtered_reviews)
    avg_sentiment = (
        filtered_reviews["sentiment_score"].mean()
        if "sentiment_score" in filtered_reviews.columns and not filtered_reviews.empty
        else 0.0
    )

    cols = st.columns(4)
    metrics = [
        ("Brands Tracked", str(n_brands), "🏷️"),
        ("Products Analyzed", str(n_products), "📦"),
        ("Reviews Analyzed", str(n_reviews), "💬"),
        ("Avg Sentiment", f"{avg_sentiment:.2f}", "📈"),
    ]
    for col, (label, value, icon) in zip(cols, metrics):
        col.markdown(
            f"""<div class="metric-card">
                <div class="metric-value">{icon} {value}</div>
                <div class="metric-label">{label}</div>
            </div>""",
            unsafe_allow_html=True,
        )

    st.markdown("<br>", unsafe_allow_html=True)
    col_left, col_right = st.columns(2)

    # Scatter: Price vs Rating
    with col_left:
        if not filtered_products.empty:
            fig_scatter = px.scatter(
                filtered_products.dropna(subset=["selling_price", "rating"]),
                x="selling_price",
                y="rating",
                color="brand",
                size="review_count",
                size_max=30,
                hover_data=["title"],
                color_discrete_map=BRAND_COLORS,
                title="Price vs Rating",
                labels={"selling_price": "Price (₹)", "rating": "Star Rating"},
            )
            fig_scatter.update_layout(**PLOTLY_LAYOUT)
            st.plotly_chart(fig_scatter, use_container_width=True)

    # Bar: Sentiment by Brand
    with col_right:
        if not filtered_reviews.empty and "sentiment_score" in filtered_reviews.columns:
            sent_summary = brand_sentiment_summary(filtered_reviews, filtered_products)
            if not sent_summary.empty:
                fig_sent = px.bar(
                    sent_summary,
                    x="brand",
                    y="avg_sentiment",
                    color="brand",
                    color_discrete_map=BRAND_COLORS,
                    title="Average Sentiment Score by Brand",
                    labels={"avg_sentiment": "Avg Sentiment", "brand": "Brand"},
                )
                fig_sent.update_layout(**PLOTLY_LAYOUT)
                st.plotly_chart(fig_sent, use_container_width=True)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# TAB 2: Brand Comparison
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with tab2:
    if not filtered_products.empty:
        # Build comparison table
        asin_brand = filtered_products.set_index("asin")["brand"].to_dict()
        rev_with_brand = filtered_reviews.copy()
        if not rev_with_brand.empty:
            rev_with_brand["brand"] = rev_with_brand["asin"].map(asin_brand)

        comp_table = filtered_products.groupby("brand").agg(
            avg_price=("selling_price", "mean"),
            avg_discount=("discount_pct", "mean"),
            avg_rating=("rating", "mean"),
            review_count=("review_count", "sum"),
        ).reset_index()

        # Add sentiment
        if not rev_with_brand.empty and "sentiment_score" in rev_with_brand.columns:
            sent = rev_with_brand.groupby("brand")["sentiment_score"].mean().reset_index()
            sent.columns = ["brand", "sentiment_score"]
            comp_table = comp_table.merge(sent, on="brand", how="left")
        else:
            comp_table["sentiment_score"] = 0.0

        # Top themes (most frequent 2-3 word phrases in positive/negative reviews)
        def _top_theme(brand_revs: pd.DataFrame, label: str) -> str:
            subset = brand_revs[brand_revs.get("sentiment_label", pd.Series()) == label]
            if subset.empty:
                return "—"
            text = " ".join(subset["review_text"].astype(str).tolist()).lower()
            # Build bigrams for more meaningful themes
            stopwords = {"the", "a", "an", "is", "it", "and", "or", "for", "to", "of", "in",
                         "on", "with", "was", "i", "my", "this", "that", "very", "but", "not",
                         "are", "so", "its", "has", "had", "have", "been", "will", "can", "just"}
            words = [w for w in text.split() if w.isalpha() and w not in stopwords]
            if len(words) < 2:
                return "—"
            from collections import Counter
            bigrams = [f"{words[i]} {words[i+1]}" for i in range(len(words) - 1)]
            if not bigrams:
                return "—"
            phrase = Counter(bigrams).most_common(1)[0][0]
            return phrase.title()

        top_pos: list[str] = []
        top_neg: list[str] = []
        for brand in comp_table["brand"]:
            brand_revs = rev_with_brand[rev_with_brand["brand"] == brand] if not rev_with_brand.empty else pd.DataFrame()
            top_pos.append(_top_theme(brand_revs, "positive"))
            top_neg.append(_top_theme(brand_revs, "negative"))

        comp_table["top_positive_theme"] = top_pos
        comp_table["top_negative_theme"] = top_neg

        # Round values
        for c in ["avg_price", "avg_discount", "avg_rating", "sentiment_score"]:
            if c in comp_table.columns:
                comp_table[c] = comp_table[c].round(2)

        st.markdown("### Brand Comparison Table")
        st.dataframe(
            comp_table.rename(columns={
                "brand": "Brand", "avg_price": "Avg Price (₹)", "avg_discount": "Avg Discount %",
                "avg_rating": "Avg Rating", "review_count": "Amazon Reviews",
                "sentiment_score": "Sentiment", "top_positive_theme": "Top Positive Theme",
                "top_negative_theme": "Top Negative Theme",
            }).style.format({"Amazon Reviews": "{:,.0f}"}),
            use_container_width=True,
            hide_index=True,
        )

        st.markdown("<br>", unsafe_allow_html=True)
        col_a, col_b = st.columns(2)

        # Grouped bar: Price & Discount
        with col_a:
            fig_grouped = go.Figure()
            fig_grouped.add_trace(go.Bar(
                x=comp_table["brand"], y=comp_table["avg_price"],
                name="Avg Price (₹)", marker_color="#e94560",
            ))
            fig_grouped.add_trace(go.Bar(
                x=comp_table["brand"], y=comp_table["avg_discount"] * 50,  # scale for visibility
                name="Avg Discount % (×50)", marker_color="#0ea5e9",
            ))
            fig_grouped.update_layout(
                barmode="group", title="Average Price & Discount by Brand",
                yaxis_title="Value", **PLOTLY_LAYOUT,
            )
            st.plotly_chart(fig_grouped, use_container_width=True)

        # Radar / Spider chart
        with col_b:
            if len(comp_table) >= 2:
                # Normalize 0-1
                radar_metrics = ["avg_price", "avg_rating", "sentiment_score", "avg_discount", "review_count"]
                radar_labels = ["Price", "Rating", "Sentiment", "Discount", "Review Volume"]
                norm_data = comp_table[radar_metrics].copy()
                for c in radar_metrics:
                    cmin, cmax = norm_data[c].min(), norm_data[c].max()
                    range_val = cmax - cmin if cmax != cmin else 1
                    norm_data[c] = (norm_data[c] - cmin) / range_val

                fig_radar = go.Figure()
                for idx, row in comp_table.iterrows():
                    vals = [norm_data.loc[idx, c] for c in radar_metrics]
                    vals.append(vals[0])  # close the polygon
                    brand = row["brand"]
                    fig_radar.add_trace(go.Scatterpolar(
                        r=vals,
                        theta=radar_labels + [radar_labels[0]],
                        fill="toself",
                        name=brand,
                        line_color=BRAND_COLORS.get(brand, "#ffffff"),
                        opacity=0.7,
                    ))
                fig_radar.update_layout(
                    polar=dict(
                        bgcolor="rgba(0,0,0,0)",
                        radialaxis=dict(visible=True, range=[0, 1], showticklabels=False),
                    ),
                    title="Brand Comparison Radar",
                    **PLOTLY_LAYOUT,
                )
                st.plotly_chart(fig_radar, use_container_width=True)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# TAB 3: Product Drilldown
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with tab3:
    if not filtered_products.empty:
        brand_choice = st.selectbox("Select Brand", sorted(filtered_products["brand"].unique()), key="dd_brand")
        brand_products = filtered_products[filtered_products["brand"] == brand_choice]

        product_titles = brand_products["title"].tolist()
        product_choice = st.selectbox("Select Product", product_titles, key="dd_product")

        prod_row = brand_products[brand_products["title"] == product_choice].iloc[0]
        asin = prod_row["asin"]

        # Product metrics
        st.markdown("### Product Details")
        mc1, mc2, mc3, mc4, mc5 = st.columns(5)
        mc1.metric("Price", f"₹{prod_row['selling_price']:,.0f}" if pd.notna(prod_row["selling_price"]) else "N/A")
        mc2.metric("Original Price", f"₹{prod_row['original_price']:,.0f}" if pd.notna(prod_row["original_price"]) else "N/A")
        mc3.metric("Discount", f"{prod_row['discount_pct']:.1f}%" if pd.notna(prod_row["discount_pct"]) else "N/A")
        mc4.metric("Rating", f"⭐ {prod_row['rating']}" if pd.notna(prod_row["rating"]) else "N/A")
        mc5.metric("Reviews", f"{int(prod_row['review_count']):,}" if pd.notna(prod_row["review_count"]) else "N/A")

        st.markdown("---")

        # Product reviews
        prod_reviews = filtered_reviews[filtered_reviews["asin"] == asin] if not filtered_reviews.empty else pd.DataFrame()

        if not prod_reviews.empty and "sentiment_score" in prod_reviews.columns:
            col_pos, col_neg = st.columns(2)

            # Top 3 positive (compound score > 0.05)
            with col_pos:
                st.markdown("### 👍 Top Positive Reviews")
                pos_revs = prod_reviews[prod_reviews["sentiment_score"] > 0.05].nlargest(3, "sentiment_score")
                if pos_revs.empty:
                    st.info("No positive reviews found for this product.")
                for _, rev in pos_revs.iterrows():
                    st.markdown(
                        f"""<div class="review-card-positive">
                            <div class="review-title">⭐ {rev.get('star_rating', '')} — {rev.get('review_title', '')}</div>
                            <div class="review-text">{rev['review_text'][:300]}{'...' if len(str(rev['review_text'])) > 300 else ''}</div>
                        </div>""",
                        unsafe_allow_html=True,
                    )

            # Top 3 negative (compound score < -0.05)
            with col_neg:
                st.markdown("### 👎 Top Negative Reviews")
                neg_revs = prod_reviews[prod_reviews["sentiment_score"] < -0.05].nsmallest(3, "sentiment_score")
                if neg_revs.empty:
                    st.info("No negative reviews found for this product.")
                for _, rev in neg_revs.iterrows():
                    st.markdown(
                        f"""<div class="review-card-negative">
                            <div class="review-title">⭐ {rev.get('star_rating', '')} — {rev.get('review_title', '')}</div>
                            <div class="review-text">{rev['review_text'][:300]}{'...' if len(str(rev['review_text'])) > 300 else ''}</div>
                        </div>""",
                        unsafe_allow_html=True,
                    )

        # Aspect sentiment chart for brand
        st.markdown("### Aspect Sentiment Analysis")
        asp_df = aspect_sentiment(filtered_reviews, filtered_products)
        brand_asp = asp_df[asp_df["brand"] == brand_choice] if not asp_df.empty else pd.DataFrame()
        if not brand_asp.empty:
            fig_asp = px.bar(
                brand_asp,
                x="aspect",
                y="avg_score",
                color="avg_score",
                color_continuous_scale=["#ef4444", "#f59e0b", "#10b981"],
                title=f"Aspect Sentiment — {brand_choice}",
                labels={"avg_score": "Avg Sentiment Score", "aspect": "Aspect"},
                text="mention_count",
            )
            fig_asp.update_layout(**PLOTLY_LAYOUT)
            fig_asp.update_traces(texttemplate="%{text} mentions", textposition="outside")
            st.plotly_chart(fig_asp, use_container_width=True)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# TAB 4: Agent Insights
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with tab4:
    st.markdown("### 🤖 AI-Powered Market Insights")
    st.markdown("Generate competitive intelligence insights using **Llama 3.3 70B** via Groq.")
    st.markdown("---")

    if st.button("🚀 Generate AI Insights", type="primary", use_container_width=True):
        with st.spinner("Analyzing data and generating insights… this may take a moment."):
            # Build summary for AI
            if not filtered_products.empty:
                summary = filtered_products.groupby("brand").agg(
                    avg_price=("selling_price", "mean"),
                    avg_discount=("discount_pct", "mean"),
                    avg_rating=("rating", "mean"),
                    review_count=("review_count", "sum"),
                ).reset_index()

                if not filtered_reviews.empty and "sentiment_score" in filtered_reviews.columns:
                    asin_brand = filtered_products.set_index("asin")["brand"].to_dict()
                    rev_tmp = filtered_reviews.copy()
                    rev_tmp["brand"] = rev_tmp["asin"].map(asin_brand)
                    sent_agg = rev_tmp.groupby("brand")["sentiment_score"].mean().reset_index()
                    sent_agg.columns = ["brand", "avg_sentiment"]
                    summary = summary.merge(sent_agg, on="brand", how="left")

                summary = summary.round(2)
                insights = generate_insights(summary)
                st.markdown(insights)
            else:
                st.error("No product data available. Please run the scraper first.")
    else:
        st.info("👆 Click the button above to generate AI-powered competitive insights.")
