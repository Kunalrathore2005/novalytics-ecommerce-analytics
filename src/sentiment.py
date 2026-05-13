"""src/sentiment.py"""
from __future__ import annotations
from typing import Optional
import pandas as pd

def analyze_sentiment_vader(texts):
    try:
        from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
        sia=SentimentIntensityAnalyzer()
    except ImportError:
        try:
            import nltk; nltk.download("vader_lexicon",quiet=True)
            from nltk.sentiment.vader import SentimentIntensityAnalyzer; sia=SentimentIntensityAnalyzer()
        except Exception as e: return pd.DataFrame({"error":[str(e)]})
    results=[]
    for text in texts.fillna("").astype(str):
        sc=sia.polarity_scores(text); comp=sc["compound"]
        label="Positive" if comp>=0.05 else "Negative" if comp<=-0.05 else "Neutral"
        results.append({"text":text,"compound":comp,"sentiment_label":label})
    return pd.DataFrame(results)

def top_words(texts,n=30):
    try:
        import re; from collections import Counter
        stop={"the","a","an","and","or","but","in","on","at","to","for","of","with","is","it","this","that","was","i","my","very","not","so","be","are","as","by","from","have","had","has","were","they","we","you","he","she","its","our","their"}
        words=[]
        for t in texts.fillna("").astype(str):
            words.extend(w for w in re.findall(r"\b[a-zA-Z]{3,}\b",t.lower()) if w not in stop)
        return dict(Counter(words).most_common(n))
    except: return None

def generate_wordcloud(freq_dict):
    try:
        import matplotlib.pyplot as plt; from wordcloud import WordCloud
        wc=WordCloud(width=800,height=400,background_color=None,mode="RGBA",colormap="cool",prefer_horizontal=0.9,max_words=80).generate_from_frequencies(freq_dict)
        fig,ax=plt.subplots(figsize=(10,5)); ax.imshow(wc,interpolation="bilinear"); ax.axis("off"); fig.patch.set_alpha(0)
        return fig
    except: return None
