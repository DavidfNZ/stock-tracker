const STORAGE_KEY = "stock-tracker-watchlist";
const $ = (sel) => document.querySelector(sel);

const els = {
  form: $("#addForm"),
  input: $("#symbolInput"),
  addBtn: $("#addBtn"),
  addError: $("#addError"),
  watchlist: $("#watchlist"),
  watchlistEmpty: $("#watchlistEmpty"),
  watchlistCount: $("#watchlistCount"),
  recommendations: $("#recommendations"),
  recsLoading: $("#recsLoading"),
  recsEmpty: $("#recsEmpty"),
  refreshBtn: $("#refreshBtn"),
  lastUpdated: $("#lastUpdated"),
};

let watchlist = [];
let watchlistQuotes = [];
let recommendations = [];

async function fetchWatchlistFromServer() {
  try {
    const res = await fetch("/api/watchlist");
    const data = await res.json();
    watchlist = data.symbols || [];
  } catch {
    watchlist = [];
  }
}

function formatPrice(price, currency = "USD") {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    minimumFractionDigits: 2,
  }).format(price);
}

function formatChange(change, pct) {
  const sign = change >= 0 ? "+" : "";
  return `${sign}${change.toFixed(2)} (${sign}${pct.toFixed(2)}%)`;
}

function changeClass(pct) {
  if (pct > 0) return "change--up";
  if (pct < 0) return "change--down";
  return "";
}

function renderStockCard(quote, { showRemove = false, showRec = false } = {}) {
  const card = document.createElement("article");
  card.className = "stock-card";
  card.dataset.symbol = quote.symbol;

  const info = document.createElement("div");
  info.className = "stock-card__info";
  info.innerHTML = `
    <h3>${quote.symbol}</h3>
    <p title="${quote.name}">${quote.name}</p>
  `;

  const price = document.createElement("div");
  price.className = "stock-card__price";
  price.innerHTML = `
    <div class="amount">${formatPrice(quote.price, quote.currency)}</div>
    <div class="change ${changeClass(quote.changePercent)}">${formatChange(quote.change, quote.changePercent)}</div>
  `;

  const actions = document.createElement("div");
  actions.className = "stock-card__actions";

  if (showRec && quote.reason) {
    const reason = document.createElement("span");
    reason.className = "rec-reason";
    reason.textContent = quote.reason;
    actions.appendChild(reason);

    const addBtn = document.createElement("button");
    addBtn.type = "button";
    addBtn.className = "btn btn--primary";
    addBtn.style.cssText = "padding:0.35rem 0.75rem;font-size:0.78rem;";
    addBtn.textContent = watchlist.includes(quote.symbol) ? "Tracking" : "Track";
    addBtn.disabled = watchlist.includes(quote.symbol);
    addBtn.addEventListener("click", () => addStock(quote.symbol, { silent: true }));
    actions.appendChild(addBtn);
  }

  if (showRemove) {
    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "btn btn--danger";
    removeBtn.textContent = "Remove";
    removeBtn.addEventListener("click", () => removeStock(quote.symbol));
    actions.appendChild(removeBtn);
  }

  card.append(info, price, actions);
  return card;
}

function renderWatchlist() {
  els.watchlistCount.textContent = `${watchlist.length} stock${watchlist.length === 1 ? "" : "s"}`;
  const hasStocks = watchlist.length > 0 && watchlistQuotes.length > 0;

  els.watchlistEmpty.hidden = hasStocks;
  els.watchlist.hidden = !hasStocks;
  els.watchlist.innerHTML = "";

  if (!hasStocks) return;

  const quoteMap = Object.fromEntries(watchlistQuotes.map((q) => [q.symbol, q]));
  for (const symbol of watchlist) {
    const quote = quoteMap[symbol];
    if (quote) {
      els.watchlist.appendChild(renderStockCard(quote, { showRemove: true }));
    }
  }
}

function renderRecommendations() {
  els.recsLoading.hidden = true;
  const hasRecs = recommendations.length > 0;

  els.recsEmpty.hidden = hasRecs;
  els.recommendations.hidden = !hasRecs;
  els.recommendations.innerHTML = "";

  for (const rec of recommendations) {
    els.recommendations.appendChild(renderStockCard(rec, { showRec: true }));
  }
}

function showError(msg) {
  els.addError.textContent = msg;
  els.addError.hidden = !msg;
  if (msg) {
    // auto-clear after a short time
    setTimeout(() => {
      els.addError.hidden = true;
    }, 5000);
  }
}

async function fetchQuote(symbol) {
  const res = await fetch(`/api/quote/${encodeURIComponent(symbol)}`);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Failed to fetch quote");
  return data;
}

async function fetchWatchlistQuotes() {
  if (watchlist.length === 0) {
    watchlistQuotes = [];
    renderWatchlist();
    return;
  }
  try {
    const res = await fetch("/api/quotes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbols: watchlist }),
    });
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw new Error(data.error || "Failed to fetch watchlist quotes");
    }
    const data = await res.json();
    watchlistQuotes = data.quotes || [];
    renderWatchlist();
  } catch (err) {
    showError(err.message || "Could not load watchlist quotes");
    watchlistQuotes = [];
    renderWatchlist();
  }
}

async function fetchRecommendations() {
  els.recsLoading.hidden = false;
  els.recsEmpty.hidden = true;
  els.recommendations.hidden = true;

  const exclude = watchlist.map(encodeURIComponent).join("&exclude=");
  const url = `/api/recommendations?limit=8${exclude ? `&exclude=${exclude}` : ""}`;

  try {
    const res = await fetch(url);
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw new Error(data.error || "Failed to load recommendations");
    }
    const data = await res.json();
    recommendations = data.recommendations || [];
    renderRecommendations();
  } catch {
    els.recsLoading.hidden = true;
    els.recsEmpty.hidden = false;
    showError("Could not load recommendations");
  }
}

async function addStock(symbol, { silent = false } = {}) {
  symbol = symbol.trim().toUpperCase();
  if (!symbol) return;
  if (watchlist.includes(symbol)) {
    if (!silent) showError(`${symbol} is already in your watchlist.`);
    return;
  }

  els.addBtn.disabled = true;
  if (!silent) showError("");

  try {
    const res = await fetch("/api/watchlist", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbol }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to add symbol");
    watchlist = data.symbols || watchlist;
    els.input.value = "";
    await Promise.all([fetchWatchlistQuotes(), fetchRecommendations()]);
    setLastUpdated();
  } catch (err) {
    if (!silent) showError(err.message);
  } finally {
    els.addBtn.disabled = false;
    if (!silent) els.input.focus();
  }
}

function removeStock(symbol) {
  // request server to remove
  fetch(`/api/watchlist/${encodeURIComponent(symbol)}`, { method: "DELETE" })
    .then(() => {
      watchlist = watchlist.filter((s) => s !== symbol);
      watchlistQuotes = watchlistQuotes.filter((q) => q.symbol !== symbol);
      renderWatchlist();
      fetchRecommendations();
    })
    .catch(() => {
      // still update UI optimistically
      watchlist = watchlist.filter((s) => s !== symbol);
      watchlistQuotes = watchlistQuotes.filter((q) => q.symbol !== symbol);
      renderWatchlist();
      fetchRecommendations();
    });
}

function setLastUpdated() {
  els.lastUpdated.textContent = `Last updated: ${new Date().toLocaleString()}`;
}

async function refreshAll() {
  els.refreshBtn.disabled = true;
  await Promise.all([fetchWatchlistQuotes(), fetchRecommendations()]);
  setLastUpdated();
  els.refreshBtn.disabled = false;
}

els.form.addEventListener("submit", (e) => {
  e.preventDefault();
  addStock(els.input.value);
});

els.refreshBtn.addEventListener("click", refreshAll);

// Auto-refresh every 2 minutes
setInterval(refreshAll, 120_000);

// Init
(async function init() {
  // If the user previously stored a watchlist in localStorage, import it to the server.
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    if (Array.isArray(parsed) && parsed.length > 0) {
      // attempt server-side import, then clear localStorage
      const res = await fetch("/api/watchlist/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ symbols: parsed }),
      });
      if (res.ok) {
        const data = await res.json();
        watchlist = data.symbols || [];
        localStorage.removeItem(STORAGE_KEY);
      } else {
        // fallback to reading server list
        await fetchWatchlistFromServer();
      }
    } else {
      await fetchWatchlistFromServer();
    }
  } catch (err) {
    // on error, fall back to server list and show brief message
    await fetchWatchlistFromServer();
    console.warn("Watchlist import failed", err);
  }

  renderWatchlist();
  await refreshAll();
})();
