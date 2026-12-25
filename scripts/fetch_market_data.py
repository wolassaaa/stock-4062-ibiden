# -*- coding: utf-8 -*-
"""拉取 4062.T 前复权日线行情与拆股事件（Yahoo Finance v8 Chart API）。

当网络受限或接口失败时，自动回退至 data/fundamentals.json 中的参考价，
保证下游估值与看板脚本可稳定执行。
"""

from __future__ import annotations

import csv
import datetime as dt
import json
from pathlib import Path
from typing import Any

import requests

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
FUNDAMENTALS_PATH = DATA_DIR / "fundamentals.json"
HISTORY_CSV_PATH = DATA_DIR / "market_history.csv"
META_JSON_PATH = DATA_DIR / "market_meta.json"

YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=2y&interval=1d&events=splits"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}


def load_fundamentals() -> dict[str, Any]:
    with FUNDAMENTALS_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_fallback_meta(fund: dict[str, Any], reason: str) -> dict[str, Any]:
    ref = fund["market_reference"]
    meta = {
        "ticker": fund["ticker"],
        "source": "fallback_reference",
        "source_note": f"实时行情拉取失败，已回退至 fundamentals.json 参考价。原因: {reason}",
        "fetched_at": dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds"),
        "currency": fund.get("currency", "JPY"),
        "latest_date": fund["as_of_date"],
        "latest_close": ref["reference_price_jpy"],
        "latest_adj_close": ref["reference_price_jpy"],
        "high_52w_adj": None,
        "low_52w_adj": None,
        "rows_count": 0,
        "splits": fund.get("stock_splits", []),
    }
    META_JSON_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def parse_and_save(payload: dict[str, Any], fund: dict[str, Any]) -> dict[str, Any]:
    chart = payload.get("chart", {})
    if chart.get("error"):
        raise RuntimeError(f"Yahoo Chart API error: {chart['error']}")
    results = chart.get("result") or []
    if not results:
        raise RuntimeError("Yahoo Chart API returned empty result list.")

    res = results[0]
    meta_raw = res.get("meta", {})
    timestamps = res.get("timestamp") or []
    quote = (res.get("indicators", {}).get("quote") or [{}])[0]
    adjclose_list = (res.get("indicators", {}).get("adjclose") or [{}])[0].get("adjclose") or []

    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []
    volumes = quote.get("volume") or []

    rows: list[dict[str, Any]] = []
    for i, ts in enumerate(timestamps):
        c = closes[i] if i < len(closes) else None
        if c is None:
            continue
        date_str = dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime("%Y-%m-%d")
        adj_c = adjclose_list[i] if i < len(adjclose_list) and adjclose_list[i] is not None else c
        rows.append(
            {
                "date": date_str,
                "open": round(float(opens[i]), 2) if i < len(opens) and opens[i] is not None else "",
                "high": round(float(highs[i]), 2) if i < len(highs) and highs[i] is not None else "",
                "low": round(float(lows[i]), 2) if i < len(lows) and lows[i] is not None else "",
                "close": round(float(c), 2),
                "adj_close": round(float(adj_c), 2),
                "volume": int(volumes[i]) if i < len(volumes) and volumes[i] is not None else 0,
            }
        )

    if not rows:
        raise RuntimeError("Parsed 0 valid price rows.")

    with HISTORY_CSV_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["date", "open", "high", "low", "close", "adj_close", "volume"]
        )
        writer.writeheader()
        writer.writerows(rows)

    splits_raw = (res.get("events") or {}).get("splits") or {}
    splits_list = []
    for _, sp in sorted(splits_raw.items(), key=lambda x: x[1].get("date", 0)):
        sp_date = dt.datetime.fromtimestamp(sp["date"], tz=dt.timezone.utc).strftime("%Y-%m-%d")
        splits_list.append(
            {
                "date": sp_date,
                "ratio": sp.get("splitRatio") or f"{sp.get('numerator')}:{sp.get('denominator')}",
                "numerator": sp.get("numerator"),
                "denominator": sp.get("denominator"),
            }
        )

    # 52 周前复权区间（近 252 个交易日）
    window_52w = rows[-252:] if len(rows) >= 252 else rows
    adj_vals = [float(r["adj_close"]) for r in window_52w]
    latest = rows[-1]

    meta = {
        "ticker": fund["ticker"],
        "source": "yahoo_finance_v8",
        "source_note": "实时拉取自 Yahoo Finance v8 Chart API（含 adjclose 前复权价与拆股事件）",
        "fetched_at": dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds"),
        "currency": meta_raw.get("currency", fund.get("currency", "JPY")),
        "exchange_name": meta_raw.get("exchangeName", "JPX"),
        "latest_date": latest["date"],
        "latest_close": latest["close"],
        "latest_adj_close": latest["adj_close"],
        "high_52w_adj": round(max(adj_vals), 2),
        "low_52w_adj": round(min(adj_vals), 2),
        "rows_count": len(rows),
        "splits": splits_list,
    }
    META_JSON_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fund = load_fundamentals()
    url = YAHOO_URL.format(ticker=fund["ticker"])
    print(f"[fetch_market_data] 正在请求 {url} ...")
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        meta = parse_and_save(resp.json(), fund)
        print(
            f"[OK] 已保存 {meta['rows_count']} 条日线至 {HISTORY_CSV_PATH.name} | "
            f"最新日期: {meta['latest_date']} | 前复权收盘: ¥{meta['latest_adj_close']} | "
            f"52周区间: ¥{meta['low_52w_adj']} - ¥{meta['high_52w_adj']} | "
            f"拆股事件: {len(meta['splits'])} 条"
        )
    except Exception as exc:
        print(f"[WARN] 实时行情拉取失败，将回退至参考价模式。原因: {exc}")
        meta = write_fallback_meta(fund, str(exc))
        print(
            f"[FALLBACK] 已生成 {META_JSON_PATH.name} | "
            f"参考日期: {meta['latest_date']} | 参考价: ¥{meta['latest_adj_close']}"
        )


if __name__ == "__main__":
    main()
