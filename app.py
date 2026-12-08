import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import yfinance as yf

# --- Page Configuration ---
st.set_page_config(
    page_title="Equity & Portfolio Analytics Studio",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

PALETTE = ["#2563EB", "#0D9488", "#F59E0B", "#7C3AED", "#EF4444", "#0EA5E9", "#10B981"]

# --- Custom App CSS ---
st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }
        .block-container {
            padding-top: 1.4rem;
            padding-bottom: 2.5rem;
            max-width: 1400px;
        }
        section[data-testid="stSidebar"] {
            border-right: 1px solid #E2E8F0;
        }
        .hero-card {
            background: linear-gradient(135deg, #0F172A 0%, #1E293B 55%, #1E3A8A 100%);
            color: #F8FAFC;
            padding: 1.5rem 1.85rem;
            border-radius: 16px;
            border: 1px solid rgba(148, 163, 184, 0.22);
            box-shadow: 0 10px 25px -10px rgba(15, 23, 42, 0.35);
            margin-bottom: 1.2rem;
        }
        .hero-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.75rem;
            margin-bottom: 0.5rem;
        }
        .hero-badge {
            display: inline-flex;
            align-items: center;
            background: rgba(59, 130, 246, 0.2);
            color: #93C5FD;
            border: 1px solid rgba(147, 197, 253, 0.35);
            padding: 0.22rem 0.7rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.06em;
        }
        .hero-meta {
            font-size: 0.8rem;
            color: #CBD5E1;
            background: rgba(15, 23, 42, 0.45);
            border: 1px solid rgba(148, 163, 184, 0.2);
            padding: 0.28rem 0.75rem;
            border-radius: 999px;
        }
        .hero-card h1 {
            color: #FFFFFF;
            font-size: 1.8rem;
            font-weight: 700;
            margin: 0.1rem 0 0.3rem 0;
            letter-spacing: -0.025em;
        }
        .hero-
