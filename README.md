# Stock & Portfolio Analytics Dashboard

Streamlit application built from `presentation_project.py` for single-stock technical analysis (`NVDA`, 6-month daily data) and 5-stock portfolio evaluation (`AAPL`, `ZETA`, `MRNA`, `JPM`, `APLD` vs. `SPY`, 1-year daily data).

## Run Locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Streamlit Community Cloud

1. Push `app.py`, `requirements.txt`, `.gitignore`, and `README.md` to a public GitHub repository.
2. Select the repository and `main` branch on [share.streamlit.io](https://share.streamlit.io/) with **Main file path** set to `app.py`.
