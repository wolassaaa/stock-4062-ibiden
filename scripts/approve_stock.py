# -*- coding: utf-8 -*-
"""解析网页提交的股票申请单，验证行情后自动添加到 data/portfolio.json。

使用方式：
  python scripts/approve_stock.py --title "[ADD-STOCK] US | NVDA | 英伟达" --body "..."
  python scripts/approve_stock.py --title "[ADD-STOCK] HK | 700 | 腾讯控股" --dry-run
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
STOCKS_DIR = DATA_DIR / "stocks"
PORTFOLIO_PATH = DATA_DIR / "portfolio.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def normalize_ticker(market: str, raw_ticker: str) -> str:
    t = raw_ticker.strip().upper()
    if not t:
        return ""
    if market == "JP":
        if re.fullmatch(r"\d{4,5}", t):
            return f"{t}.T"
        return t if t.endswith(".T") else t
    if market == "HK":
        if re.fullmatch(r"\d{1,5}", t):
            return f"{t.zfill(4)}.HK"
        return t if t.endswith(".HK") else t
    if market == "CN":
        if re.fullmatch(r"\d{6}", t):
            if t.startswith(("6", "9", "5")):
                return f"{t}.SS"
            return f"{t}.SZ"
        return t
    return t


def parse_request(title: str, body: str) -> tuple[str, str, str, str]:
    """返回 (market, raw_ticker, name, note)。"""
    market, raw_ticker, name, note = "US", "", "", ""

    m = re.match(r"\[ADD-STOCK\]\s*([A-Z]{2})\s*\|\s*([^|]*)\|\s*(.+)", title.strip(), re.I)
    if m:
        market = m.group(1).upper()
        raw_ticker = m.group(2).strip()
        name = m.group(3).strip()

    for line in body.splitlines():
        line_s = line.strip()
        if line_s.startswith("- 市场:") or line_s.startswith("- 市场："):
            val = re.split(r"[:：]", line_s, maxsplit=1)[1].strip().upper()
            if val in ("JP", "US", "HK", "CN"):
                market = val
        elif line_s.startswith("- 代码:") or line_s.startswith("- 代码："):
            val = re.split(r"[:：]", line_s, maxsplit=1)[1].strip()
            if val and val != "自动匹配":
                raw_ticker = val
        elif line_s.startswith("- 名称:") or line_s.startswith("- 名称："):
            val = re.split(r"[:：]", line_s, maxsplit=1)[1].strip()
            if val:
                name = val
        elif line_s.startswith("- 备注:") or line_s.startswith("- 备注："):
            note = re.split(r"[:：]", line_s, maxsplit=1)[1].strip()

    if market not in ("JP", "US", "HK", "CN"):
        market = "US"
    return market, raw_ticker, name, note


def search_yahoo_ticker(query: str, market: str) -> str:
    url = f"https://query1.finance.yahoo.com/v1/finance/search?q={quote(query)}&quotesCount=10&newsCount=0"
    resp = requests.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    quotes = resp.json().get("quotes") or []
    suffix_map = {"JP": (".T",), "HK": (".HK",), "CN": (".SS", ".SZ"), "US": ()}
    preferred = suffix_map.get(market, ())
    if preferred:
        for q in quotes:
            sym = str(q.get("symbol", "")).upper()
            if sym.endswith(preferred):
                return sym
    elif market == "US":
        for q in quotes:
            sym = str(q.get("symbol", "")).upper()
            if q.get("quoteType") == "EQUITY" and "." not in sym:
                return sym
    if quotes:
        return str(quotes[0].get("symbol", "")).upper()
    raise RuntimeError(f"未能通过名称 '{query}' 自动匹配到 {market} 股票代码")


def verify_ticker(ticker: str) -> dict[str, Any]:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(ticker, safe='')}?range=5d&interval=1d"
    resp = requests.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    results = resp.json().get("chart", {}).get("result") or []
    if not results:
        raise RuntimeError(f"Yahoo Finance 未找到 {ticker} 的行情数据")
    meta = results[0].get("meta") or {}
    price = meta.get("regularMarketPrice")
    if price is None:
        raise RuntimeError(f"{ticker} 缺少有效价格")
    return {
        "ticker": ticker,
        "price": price,
        "currency": meta.get("currency", ""),
        "exchange": meta.get("exchangeName", ""),
        "short_name": meta.get("shortName") or meta.get("longName") or ticker,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--title", required=True)
    parser.add_argument("--body", default="")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    market, raw_ticker, name, note = parse_request(args.title, args.body)
    ticker = normalize_ticker(market, raw_ticker)
    if not ticker:
        if not name:
            raise SystemExit("申请单缺少股票代码和股票名称。")
        ticker = search_yahoo_ticker(name, market)
        print(f"[SEARCH] 根据名称 '{name}' ({market}) 匹配到代码: {ticker}")

    info = verify_ticker(ticker)
    display_name = name or info["short_name"]
    slug = re.sub(r"[^A-Za-z0-9]+", "_", ticker).strip("_")

    print(
        f"[VERIFIED] {ticker} | 市场: {market} | 名称: {display_name} | "
        f"最新价: {info['price']} {info['currency']} | 交易所: {info['exchange']}"
    )

    if args.dry_run:
        print("[DRY-RUN] 验证通过，未写入 portfolio.json。")
        return

    portfolio = load_json(PORTFOLIO_PATH)
    existing = {s["ticker"].upper() for s in portfolio.get("stocks", [])}
    if ticker.upper() in existing:
        print(f"[SKIP] {ticker} 已在 portfolio.json 中。")
        return

    STOCKS_DIR.mkdir(parents=True, exist_ok=True)
    profile_path = STOCKS_DIR / f"{slug}_profile.json"
    profile = {
        "ticker": ticker,
        "market": market,
        "name": display_name,
        "exchange": info["exchange"],
        "currency": info["currency"],
        "reference_price": info["price"],
        "added_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
        "note": note or "通过网页审核申请自动上线；可继续补充深度财务与竞品拆解。",
    }
    profile_path.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")

    portfolio.setdefault("stocks", []).append(
        {
            "ticker": ticker,
            "slug": slug,
            "market": market,
            "short_name": display_name,
            "name_zh": display_name,
            "sector": note[:16] if note else "新增跟踪标的",
            "exchange": info["exchange"],
            "summary": note or f"已审核上线 {display_name}（{ticker}），支持实时行情、均线、市场专属基准指数对比与量化风险指标。",
            "profile_file": f"data/stocks/{slug}_profile.json",
            "series_file": f"data/stocks/{slug}_series.json",
            "has_deep_report": False,
            "active": True,
        }
    )
    PORTFOLIO_PATH.write_text(json.dumps(portfolio, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] 已将 {ticker} ({display_name}) 加入 data/portfolio.json 并生成档案 {profile_path.name}")


if __name__ == "__main__":
    main()
