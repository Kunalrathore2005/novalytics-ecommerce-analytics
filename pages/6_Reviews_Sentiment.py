"""pages/6_Reviews_Sentiment.py"""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from collections import Counter
import pandas as pd
import plotly.express as px
import streamlit as st
from src.ui_helpers import ai_insight_box, friendly_empty, merge_extra_into_master, missing_data_uploader, page_css, safe_stop, section_header, warn_box
from src.viz_utils import bar_chart, fmt_number, kpi_card
from src._branding import inject_sidebar_logo

st.set_page_config(page_title="Reviews · Novalytics", page_icon="⭐", layout="wide")
st.markdown(page_css(), unsafe_allow_html=True)
inject_sidebar_logo()
st.title("⭐ Reviews & Sentiment Insights")

if "master" not in st.session_state or "role_mapping" not in st.session_state:
    safe_stop("Please complete <strong>1 — Data Setup</strong> before using this page.")

master   = st.session_state["master"]
role_map = st.session_state["role_mapping"]
text_col  = role_map.get("review_text")
score_col = role_map.get("review_score")
has_text  = bool(text_col  and text_col  in master.columns and master[text_col].dropna().shape[0]>0)
has_score = bool(score_col and score_col in master.columns and master[score_col].dropna().shape[0]>0)

if not has_text and not has_score:
    friendly_empty("No review or rating data found", "This page needs a review text or numeric rating column. Upload a supplementary file below.", icon="⭐")
    extra_df = missing_data_uploader(key="reviews", reason="Upload a file with customer reviews or ratings.", required_hint="Text: review, comment, feedback. Rating: stars, score, rating (numeric 1–5).")
    if extra_df is not None:
        new_master, new_role_map = merge_extra_into_master(extra_df, master, role_map)
        st.session_state["master"]=new_master; st.session_state["role_mapping"]=new_role_map
        st.success("✅ Merged — reloading…"); st.rerun()
    st.stop()

with st.sidebar:
    st.markdown("### ⚙️ Settings")
    sample_size = st.slider("Max reviews for sentiment", 200, 5000, 1000, step=200)
    wc_words = st.slider("Word cloud max words", 30, 100, 60) if has_text else 60

if has_score:
    section_header("Rating Distribution", "⭐")
    score_data = pd.to_numeric(master[score_col], errors="coerce").dropna()
    if score_data.empty:
        friendly_empty("No valid rating values found.", "Ensure the rating column contains numbers.")
    else:
        c1,c2,c3 = st.columns(3)
        c1.markdown(kpi_card("Avg Rating",    f"{score_data.mean():.2f} ⭐"),   unsafe_allow_html=True)
        c2.markdown(kpi_card("Total Reviews", fmt_number(len(score_data))),      unsafe_allow_html=True)
        c3.markdown(kpi_card("% High Ratings",f"{float((score_data>=score_data.quantile(0.8)).mean()*100):.1f}%"), unsafe_allow_html=True)
        try:
            fig1 = px.histogram(score_data.to_frame("rating"), x="rating", nbins=20, template="plotly_dark", color_discrete_sequence=["#3B82F6"], title="Rating Distribution")
            fig1.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig1, use_container_width=True)
        except Exception as e: friendly_empty("Could not render rating chart.", f"Error: {e}", icon="📊")
        if "_date" in master.columns:
            try:
                rt = master.dropna(subset=[score_col,"_date"]).copy()
                rt[score_col] = pd.to_numeric(rt[score_col], errors="coerce")
                rt = rt.dropna(subset=[score_col])
                rt["month"] = rt["_date"].dt.to_period("M").dt.to_timestamp()
                monthly = rt.groupby("month")[score_col].mean().reset_index().rename(columns={score_col:"avg_rating"})
                if len(monthly)>1:
                    section_header("Average Rating Over Time","📅")
                    fig2 = px.line(monthly, x="month", y="avg_rating", template="plotly_dark", color_discrete_sequence=["#7C3AED"], title="Monthly Average Rating")
                    fig2.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
                    st.plotly_chart(fig2, use_container_width=True)
            except Exception as e: friendly_empty("Could not render rating trend.", f"Error: {e}", icon="📅")

sent_df = None; pos_pct = neg_pct = neu_pct = 0.0

if has_text:
    st.markdown("---"); section_header("Sentiment Analysis (VADER)","🧠")
    raw_texts = master[text_col].dropna()
    if raw_texts.empty:
        friendly_empty("No review text found.", "The review text column is present but empty.")
    else:
        n_sample = min(sample_size, len(raw_texts)); sample = raw_texts.sample(n_sample, random_state=42)
        with st.spinner(f"Analysing sentiment for {n_sample:,} reviews…"):
            try:
                from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
                sia = SentimentIntensityAnalyzer(); records=[]
                for text in sample.astype(str):
                    sc=sia.polarity_scores(text); comp=sc["compound"]
                    label="Positive" if comp>=0.05 else "Negative" if comp<=-0.05 else "Neutral"
                    records.append({"text":text,"compound":comp,"sentiment_label":label})
                sent_df = pd.DataFrame(records)
            except ImportError: warn_box("Install <code>vaderSentiment</code>: <code>pip install vaderSentiment</code>")
            except Exception as e: warn_box(f"Sentiment analysis failed: {e}")

        if sent_df is not None and not sent_df.empty:
            pos_pct=float((sent_df["sentiment_label"]=="Positive").mean()*100)
            neg_pct=float((sent_df["sentiment_label"]=="Negative").mean()*100)
            neu_pct=float((sent_df["sentiment_label"]=="Neutral").mean()*100)
            c1,c2,c3=st.columns(3)
            c1.markdown(kpi_card("😊 Positive",f"{pos_pct:.1f}%"),unsafe_allow_html=True)
            c2.markdown(kpi_card("😐 Neutral", f"{neu_pct:.1f}%"),unsafe_allow_html=True)
            c3.markdown(kpi_card("😠 Negative",f"{neg_pct:.1f}%"),unsafe_allow_html=True)
            try:
                counts=sent_df["sentiment_label"].value_counts().reset_index(); counts.columns=["Sentiment","Count"]
                fig3=px.bar(counts,x="Sentiment",y="Count",color="Sentiment",color_discrete_map={"Positive":"#3B82F6","Neutral":"#FFD93D","Negative":"#FF6B6B"},template="plotly_dark",title="Sentiment Distribution")
                fig3.update_layout(paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",showlegend=False)
                st.plotly_chart(fig3, use_container_width=True)
            except Exception as e: friendly_empty("Could not render sentiment chart.",f"Error: {e}",icon="📊")
            try:
                fig4=px.histogram(sent_df,x="compound",nbins=40,template="plotly_dark",color_discrete_sequence=["#7C3AED"],title="Compound Sentiment Score (−1 negative → +1 positive)")
                fig4.update_layout(paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(fig4, use_container_width=True)
            except Exception as e: friendly_empty("Could not render score histogram.",f"Error: {e}",icon="📊")
            with st.expander("📝 Sample reviews by sentiment", expanded=False):
                for label in ["Positive","Negative","Neutral"]:
                    subset=sent_df[sent_df["sentiment_label"]==label].head(3)
                    if not subset.empty:
                        st.markdown(f"**{label}**")
                        for _,row in subset.iterrows():
                            preview=str(row.get("text",""))
                            st.markdown(f"> {preview[:250]}{'…' if len(preview)>250 else ''}")

        st.markdown("---"); section_header("Word Cloud","☁️")
        try:
            stop={"the","a","an","and","or","but","in","on","at","to","for","of","with","is","it","this","that","was","i","my","very","not","so","be","are","as","by","from","have","had","has","were","they","we","you","he","she","its","our","their"}
            all_words=[]
            for text in sample.astype(str):
                all_words.extend(w for w in re.findall(r"\b[a-zA-Z]{3,}\b",text.lower()) if w not in stop)
            freq_dict=dict(Counter(all_words).most_common(wc_words))
            if not freq_dict: friendly_empty("Not enough words to build a word cloud.",icon="☁️")
            else:
                try:
                    from wordcloud import WordCloud; import matplotlib.pyplot as plt
                    wc=WordCloud(width=800,height=380,background_color=None,mode="RGBA",colormap="cool",prefer_horizontal=0.85,max_words=wc_words).generate_from_frequencies(freq_dict)
                    fig_wc,ax=plt.subplots(figsize=(10,4)); ax.imshow(wc,interpolation="bilinear"); ax.axis("off"); fig_wc.patch.set_alpha(0)
                    st.pyplot(fig_wc, use_container_width=True)
                except ImportError:
                    warn_box("Install <code>wordcloud</code>: <code>pip install wordcloud</code>")
                    wc_df=pd.DataFrame(freq_dict.items(),columns=["Word","Count"]).sort_values("Count",ascending=False).head(20)
                    st.markdown("**Top words:**"); st.dataframe(wc_df, use_container_width=True)
        except Exception as e: friendly_empty("Word cloud could not be generated.",f"Error: {e}",icon="☁️")

cat_col=role_map.get("category")
if has_score and cat_col and cat_col in master.columns:
    st.markdown("---"); section_header("Rating by Category","🏷️")
    try:
        cat_scores=(master.dropna(subset=[score_col,cat_col]).copy().assign(_s=lambda d:pd.to_numeric(d[score_col],errors="coerce")).dropna(subset=["_s"]).groupby(cat_col)["_s"].mean().reset_index().rename(columns={cat_col:"category","_s":"avg_rating"}).sort_values("avg_rating",ascending=False))
        if cat_scores.empty: friendly_empty("No category-level rating data available.")
        else: st.plotly_chart(bar_chart(cat_scores,x="category",y="avg_rating",horizontal=True,title="Avg Rating by Category"),use_container_width=True)
    except Exception as e: friendly_empty("Could not compute category ratings.",f"Error: {e}",icon="🏷️")

insights: list = []
try:
    if has_score:
        ar=float(pd.to_numeric(master.get(score_col,pd.Series(dtype=float)),errors="coerce").dropna().mean()) if hasattr(master,"get") else float(pd.to_numeric(master[score_col],errors="coerce").dropna().mean())
        if ar>=4.0: insights.append(f"Average rating **{ar:.2f}** is excellent. Encourage more reviews to amplify social proof.")
        elif ar>=3.0: insights.append(f"Average rating **{ar:.2f}** is adequate. Investigate 1–3 star complaints.")
        else: insights.append(f"⚠️ Average rating **{ar:.2f}** is concerning. Urgent quality review recommended.")
    if sent_df is not None and not sent_df.empty:
        if neg_pct>30: insights.append(f"**{neg_pct:.1f}%** negative sentiment — above the 20% benchmark.")
        elif pos_pct>70: insights.append(f"**{pos_pct:.1f}%** positive sentiment reflects strong customer satisfaction.")
except Exception: pass

if not insights: insights.append("Add review text or rating columns to unlock sentiment insights.")
ai_insight_box(insights,"🤖 AI Review Insight")
