# Stock Tracker

A web application to **recommend** and **track** stocks. Add stocks manually by entering their ticker symbol (e.g. `AAPL`, `MSFT`, `TSLA`).

## Features

- **Watchlist** — Add stocks by ticker code; prices persist in your browser
- **Live quotes** — Price, daily change, and company name from Yahoo Finance
- **Recommendations** — Curated picks scored by momentum and stability heuristics
- **One-click track** — Add recommended stocks directly to your watchlist

## Quick start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the server

**Windows (PowerShell):**

```powershell
cd C:\Users\david\stock-tracker
python -m pip install -r requirements.txt
python app.py
```

**macOS / Linux:**

```bash
pip install -r requirements.txt
python app.py
```

### 3. Open the app

Visit [http://localhost:5000](http://localhost:5000) in your browser.

## Usage

1. Type a stock code in the **Add to watchlist** field and click **Add stock**
2. View live prices and daily changes in **Your watchlist**
3. Browse **Recommended picks** and click **Track** to add any pick
4. Click **Refresh** to update all quotes

> **Note:** This app is for informational purposes only — not financial advice.
