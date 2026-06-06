"""Stock Tracker — Flask API for quotes and recommendations."""

from __future__ import annotations

import time
from typing import Any
import os
import sqlite3

import requests
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
app.config.setdefault("DATABASE", os.path.join(app.root_path, "stocks.db"))

CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
CACHE_TTL = 60  # seconds

# Curated universe for recommendations (large-cap, liquid names)
RECOMMENDATION_UNIVERSE = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "JPM",
    "V", "UNH", "XOM", "JNJ", "WMT", "MA", "PG", "HD", "CVX", "MRK",
    "ABBV", "KO", "PEP", "COST", "AVGO", "LLY", "ORCL", "AMD", "NFLX",
    "CRM", "DIS", "INTC", "BA", "GS", "CAT", "UBER", "SQ", "SHOP",
]


def _fetch_quote(symbol: str) -> dict[str, Any] | None:
    symbol = symbol.upper().strip()
    now = time.time()
    cached = CACHE.get(symbol)
    if cached and now - cached[0] < CACHE_TTL:
        return cached[1]

    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        resp = requests.get(url, headers=headers, params={"interval": "1d", "range": "5d"}, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        result = data.get("chart", {}).get("result")
        if not result:
            return None

        meta = result[0].get("meta", {})
        price = meta.get("regularMarketPrice") or meta.get("previousClose")
        prev = meta.get("chartPreviousClose") or meta.get("previousClose") or price
        if price is None:
            return None

        change = price - prev if prev else 0
        change_pct = (change / prev * 100) if prev else 0

        quote = {
            "symbol": symbol,
            "name": meta.get("longName") or meta.get("shortName") or symbol,
            "price": round(price, 2),
            "change": round(change, 2),
            "changePercent": round(change_pct, 2),
            "currency": meta.get("currency", "USD"),
            "marketState": meta.get("marketState", "UNKNOWN"),
        }
        CACHE[symbol] = (now, quote)
        return quote
    except (requests.RequestException, KeyError, TypeError, ValueError):
        return None


def _score_recommendation(quote: dict[str, Any]) -> float:
    """Higher score = stronger buy signal (momentum + stability heuristic)."""
    momentum = quote["changePercent"]
    # Favor moderate positive momentum; penalize sharp drops
    if momentum > 5:
        momentum_score = 3
    elif momentum > 1:
        momentum_score = 5
    elif momentum > -1:
        momentum_score = 4
    elif momentum > -3:
        momentum_score = 2
    else:
        momentum_score = 0

    # Slight bonus for very liquid large caps (price as rough proxy)
    price_bonus = 1 if quote["price"] > 50 else 0
    return momentum_score + price_bonus


@app.route("/")
def index():
    return render_template("index.html")


def get_db_connection():
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS watchlist (
                symbol TEXT PRIMARY KEY,
                added_at REAL NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


# Ensure DB exists at import time (Flask 3 removed before_first_request attribute)
init_db()


@app.route("/api/watchlist", methods=["GET"])
def api_get_watchlist():
    conn = get_db_connection()
    try:
        rows = conn.execute("SELECT symbol FROM watchlist ORDER BY added_at ASC").fetchall()
        symbols = [r["symbol"] for r in rows]
        return jsonify({"symbols": symbols})
    finally:
        conn.close()


@app.route("/api/watchlist", methods=["POST"])
def api_add_watchlist():
    body = request.get_json(silent=True) or {}
    symbol = (body.get("symbol") or "").strip().upper()
    if not symbol:
        return jsonify({"error": "symbol is required"}), 400

    # Validate symbol by attempting to fetch a quote
    q = _fetch_quote(symbol)
    if not q:
        return jsonify({"error": f"Could not find stock '{symbol}'"}), 404

    conn = get_db_connection()
    try:
        try:
            conn.execute("INSERT INTO watchlist (symbol, added_at) VALUES (?, ?)", (symbol, time.time()))
            conn.commit()
        except sqlite3.IntegrityError:
            # already exists
            pass
        rows = conn.execute("SELECT symbol FROM watchlist ORDER BY added_at ASC").fetchall()
        symbols = [r["symbol"] for r in rows]
        return jsonify({"symbols": symbols})
    finally:
        conn.close()


@app.route("/api/watchlist/<symbol>", methods=["DELETE"])
def api_remove_watchlist(symbol: str):
    symbol = symbol.strip().upper()
    conn = get_db_connection()
    try:
        conn.execute("DELETE FROM watchlist WHERE symbol = ?", (symbol,))
        conn.commit()
        return "", 204
    finally:
        conn.close()


@app.route("/api/watchlist/import", methods=["POST"])
def api_import_watchlist():
    """Import a list of symbols from client localStorage (validates via quote lookup).

    Request body: {"symbols": ["AAPL","MSFT"]}
    Response: {"imported": [...], "symbols": [...]}
    """
    body = request.get_json(silent=True) or {}
    symbols = body.get("symbols", [])
    if not isinstance(symbols, list):
        return jsonify({"error": "symbols must be a list"}), 400

    normalized = []
    for s in symbols:
        if not s:
            continue
        sym = str(s).strip().upper()
        if sym and sym not in normalized:
            normalized.append(sym)

    if not normalized:
        return jsonify({"imported": [], "symbols": []})

    imported = []
    conn = get_db_connection()
    try:
        for sym in normalized:
            # validate symbol exists via quote lookup
            q = _fetch_quote(sym)
            if not q:
                continue
            try:
                conn.execute("INSERT OR IGNORE INTO watchlist (symbol, added_at) VALUES (?, ?)", (sym, time.time()))
                imported.append(sym)
            except sqlite3.IntegrityError:
                pass
        conn.commit()
        rows = conn.execute("SELECT symbol FROM watchlist ORDER BY added_at ASC").fetchall()
        all_symbols = [r["symbol"] for r in rows]
        return jsonify({"imported": imported, "symbols": all_symbols})
    finally:
        conn.close()


@app.route("/api/quote/<symbol>")
def quote(symbol: str):
    result = _fetch_quote(symbol)
    if not result:
        return jsonify({"error": f"Could not find stock '{symbol.upper()}'"}), 404
    return jsonify(result)


@app.route("/api/quotes", methods=["POST"])
def quotes_batch():
    body = request.get_json(silent=True) or {}
    symbols = body.get("symbols", [])
    if not isinstance(symbols, list):
        return jsonify({"error": "symbols must be a list"}), 400

    results = []
    errors = []
    for sym in symbols:
        q = _fetch_quote(str(sym))
        if q:
            results.append(q)
        else:
            errors.append(str(sym).upper())

    return jsonify({"quotes": results, "errors": errors})


@app.route("/api/recommendations")
def recommendations():
    limit = request.args.get("limit", 8, type=int)
    limit = max(1, min(limit, 20))
    exclude = {s.upper() for s in request.args.getlist("exclude")}

    scored: list[tuple[float, dict[str, Any]]] = []
    for symbol in RECOMMENDATION_UNIVERSE:
        if symbol in exclude:
            continue
        quote = _fetch_quote(symbol)
        if not quote:
            continue
        score = _score_recommendation(quote)
        scored.append((score, {**quote, "score": score, "reason": _reason_text(quote)}))

    scored.sort(key=lambda x: x[0], reverse=True)
    picks = [item[1] for item in scored[:limit]]
    return jsonify({"recommendations": picks})


def _reason_text(quote: dict[str, Any]) -> str:
    pct = quote["changePercent"]
    if pct > 3:
        return "Strong upward momentum"
    if pct > 0.5:
        return "Positive daily trend"
    if pct > -0.5:
        return "Stable, low volatility"
    if pct > -2:
        return "Minor pullback — potential entry"
    return "Oversold territory"


if __name__ == "__main__":
    app.run(debug=True, port=5000)
