# -*- coding: utf-8 -*-
"""多市场前复权行情与全球基准指数抓取引擎。

支持四大市场基准指数（均已实测 Yahoo Finance v8 返回完整 2 年日线）：
- JP 日股: ^N225（日经225）、^SOX（费城半导体）
- US 美股: ^GSPC（标普500）、^IXIC（纳斯达克）
- HK 港股: ^HSI（恒生指数）、3033.HK（恒生科技ETF）
- CN 大A: 000001.SS（上证指数）、510300.SS（沪深300ETF）

输出：
- data/global_indices.json           （顶部全球行情条 Ticker Tape）
- data/stocks/{slug}_series.json     （每只股票的对齐序列、MA20/60/200、专属双基准与 1Y 量化统计）
- data/market_history.csv            （4062.T 向下兼容）
- data/market_meta.json              （4062.T 向下兼容）
- data/chart_series.json             （4062.T 向下兼容）
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import math
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
STOCKS_DIR = DATA_DIR / "stocks"
PORTFOLIO_PATH = DATA_DIR / "portfolio.json"
FUNDAMENTALS_PATH = DATA_DIR / "fundamentals.json"
GLOBAL_INDICES_PATH = DATA_DIR / "global_indices.json"
HISTORY_CSV_PATH = DATA_DIR / "market_history.csv"
META_JSON_PATH = DATA_DIR / "market_meta.json"
SERIES_JSON_PATH = DATA_DIR / "chart_series.json"

YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=2y&interval=1d&events=splits"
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


def fetch_yahoo_chart(ticker: str) -> dict[str, Any]:
    encoded = quote(ticker, safe="")
    url = YAHOO_URL.format(ticker=encoded)
    resp = requests.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    payload = resp.json()
    chart = payload.get("chart", {})
    if chart.get("error"):
        raise RuntimeError(f"Yahoo Chart API error for {ticker}: {chart['error']}")
    results = chart.get("result") or []
    if not results:
        raise RuntimeError(f"Yahoo Chart API returned empty result for {ticker}.")
    return results[0]


def parse_close_map(result: dict[str, Any]) -> tuple[dict[str, float], dict[str, Any]]:
    """返回 ({YYYY-MM-DD: adj_close}, summary_dict)。"""
    timestamps = result.get("timestamp") or []
    quote_obj = (result.get("indicators", {}).get("quote") or [{}])[0]
    adj_list = (result.get("indicators", {}).get("adjclose") or [{}])[0].get("adjclose") or []
    closes = quote_obj.get("close") or []
    mapping: dict[str, float] = {}
    ordered_vals: list[float] = []
    latest_date = ""
    for i, ts in enumerate(timestamps):
        c = closes[i] if i < len(closes) else None
        if c is None:
            continue
        adj_c = adj_list[i] if i < len(adj_list) and adj_list[i] is not None else c
        val = round(float(adj_c), 3 if adj_c < 20 else 2)
        d = dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime("%Y-%m-%d")
        mapping[d] = val
        ordered_vals.append(val)
        latest_date = d

    latest_val = ordered_vals[-1] if ordered_vals else None
    prev_val = ordered_vals[-2] if len(ordered_vals) >= 2 else latest_val
    day_chg_pct = round((latest_val / prev_val - 1.0) * 100.0, 2) if (latest_val and prev_val) else 0.0
    w = min(252, len(ordered_vals))
    ret_1y_pct = (
        round((ordered_vals[-1] / ordered_vals[-w] - 1.0) * 100.0, 2)
        if w >= 2 and ordered_vals[-w] > 0
        else None
    )
    return mapping, {
        "latest_date": latest_date,
        "latest_price": latest_val,
        "day_chg_pct": day_chg_pct,
        "return_1y_pct": ret_1y_pct,
        "points": len(ordered_vals),
    }


def align_forward_fill(target_dates: list[str], source_map: dict[str, float]) -> list[float | None]:
    if not source_map:
        return [None] * len(target_dates)
    sorted_src_dates = sorted(source_map.keys())
    out: list[float | None] = []
    last_val: float | None = None
    j = 0
    for d in target_dates:
        while j < len(sorted_src_dates) and sorted_src_dates[j] <= d:
            last_val = source_map[sorted_src_dates[j]]
            j += 1
        out.append(last_val)
    return out


def moving_average(values: list[float], window: int) -> list[float | None]:
    out: list[float | None] = []
    running = 0.0
    for i, v in enumerate(values):
        running += v
        if i >= window:
            running -= values[i - window]
        if i + 1 >= window:
            out.append(round(running / window, 2))
        else:
            out.append(None)
    return out


def daily_returns(values: list[float | None]) -> list[float | None]:
    out: list[float | None] = [None]
    for i in range(1, len(values)):
        prev_v, cur_v = values[i - 1], values[i]
        if prev_v and cur_v is not None and prev_v > 0:
            out.append((cur_v / prev_v) - 1.0)
        else:
            out.append(None)
    return out


def calc_period_return(values: list[float | None]) -> float | None:
    valid = [v for v in values if v is not None and v > 0]
    if len(valid) < 2:
        return None
    return round((valid[-1] / valid[0] - 1.0) * 100.0, 2)


def calc_beta(stock_rets: list[float | None], bench_rets: list[float | None]) -> float | None:
    pairs = [(s, b) for s, b in zip(stock_rets, bench_rets) if s is not None and b is not None]
    if len(pairs) < 20:
        return None
    xs = [p[1] for p in pairs]
    ys = [p[0] for p in pairs]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    var_x = sum((x - mx) ** 2 for x in xs)
    if var_x <= 0:
        return None
    cov = sum((x - mx) * (y - my) for x, y in pairs)
    return round(cov / var_x, 2)


def calc_corr(rets_a: list[float | None], rets_b: list[float | None]) -> float | None:
    pairs = [(a, b) for a, b in zip(rets_a, rets_b) if a is not None and b is not None]
    if len(pairs) < 20:
        return None
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    num = sum((x - mx) * (y - my) for x, y in pairs)
    den_x = sum((x - mx) ** 2 for x in xs)
    den_y = sum((y - my) ** 2 for y in ys)
    if den_x <= 0 or den_y <= 0:
        return None
    return round(num / math.sqrt(den_x * den_y), 2)


def calc_max_drawdown(values: list[float]) -> float | None:
    if len(values) < 2:
        return None
    peak, mdd = values[0], 0.0
    for v in values:
        if v > peak:
            peak = v
        if peak > 0:
            dd = (v / peak) - 1.0
            if dd < mdd:
                mdd = dd
    return round(mdd * 100.0, 2)


def calc_annualized_vol(rets: list[float | None]) -> float | None:
    valid = [r for r in rets if r is not None]
    if len(valid) < 20:
        return None
    mean_r = sum(valid) / len(valid)
    var_r = sum((r - mean_r) ** 2 for r in valid) / (len(valid) - 1)
    return round(math.sqrt(var_r * 252.0) * 100.0, 2)


def process_stock(
    stock_cfg: dict[str, Any],
    market_cfg: dict[str, Any],
    bench_maps: dict[str, dict[str, float]],
    fetched_at: str,
) -> dict[str, Any] | None:
    ticker = stock_cfg["ticker"]
    slug = stock_cfg.get("slug") or ticker.replace(".", "_").replace("^", "")
    out_path = STOCKS_DIR / f"{slug}_series.json"
    print(f"[fetch] 正在抓取个股 {ticker} ({stock_cfg.get('short_name', '')}) ...")
    try:
        res = fetch_yahoo_chart(ticker)
    except Exception as exc:
        print(f"[WARN] {ticker} 拉取失败，保留已有缓存: {exc}")
        return None

    meta_raw = res.get("meta", {})
    timestamps = res.get("timestamp") or []
    quote_obj = (res.get("indicators", {}).get("quote") or [{}])[0]
    adjclose_list = (res.get("indicators", {}).get("adjclose") or [{}])[0].get("adjclose") or []
    opens = quote_obj.get("open") or []
    highs = quote_obj.get("high") or []
    lows = quote_obj.get("low") or []
    closes = quote_obj.get("close") or []
    volumes = quote_obj.get("volume") or []

    rows: list[dict[str, Any]] = []
    for i, ts in enumerate(timestamps):
        c = closes[i] if i < len(closes) else None
        if c is None:
            continue
        adj_c = adjclose_list[i] if i < len(adjclose_list) and adjclose_list[i] is not None else c
        d = dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime("%Y-%m-%d")
        rows.append(
            {
                "date": d,
                "open": round(float(opens[i]), 3) if i < len(opens) and opens[i] is not None else "",
                "high": round(float(highs[i]), 3) if i < len(highs) and highs[i] is not None else "",
                "low": round(float(lows[i]), 3) if i < len(lows) and lows[i] is not None else "",
                "close": round(float(c), 2),
                "adj_close": round(float(adj_c), 2),
                "volume": int(volumes[i]) if i < len(volumes) and volumes[i] is not None else 0,
            }
        )

    if not rows:
        print(f"[WARN] {ticker} 无有效日线")
        return None

    splits_raw = (res.get("events") or {}).get("splits") or {}
    splits_list = []
    for _, sp in sorted(splits_raw.items(), key=lambda x: x[1].get("date", 0)):
        sp_date = dt.datetime.fromtimestamp(sp["date"], tz=dt.timezone.utc).strftime("%Y-%m-%d")
        splits_list.append(
            {
                "date": sp_date,
                "ratio": sp.get("splitRatio") or f"{sp.get('numerator')}:{sp.get('denominator')}",
            }
        )

    b_cfgs = market_cfg.get("benchmarks", [])
    b1_cfg = b_cfgs[0] if len(b_cfgs) >= 1 else {"ticker": "^N225", "short_name": "基准1", "color": "#94A3B8"}
    b2_cfg = b_cfgs[1] if len(b_cfgs) >= 2 else {"ticker": "^SOX", "short_name": "基准2", "color": "#F0B90B"}

    dates = [r["date"] for r in rows]
    adj_vals = [float(r["adj_close"]) for r in rows]
    ma20 = moving_average(adj_vals, 20)
    ma60 = moving_average(adj_vals, 60)
    ma200 = moving_average(adj_vals, 200)
    b1_aligned = align_forward_fill(dates, bench_maps.get(b1_cfg["ticker"], {}))
    b2_aligned = align_forward_fill(dates, bench_maps.get(b2_cfg["ticker"], {}))

    s_rets = daily_returns(adj_vals)
    b1_rets = daily_returns(b1_aligned)
    b2_rets = daily_returns(b2_aligned)

    w = min(252, len(rows))
    ret_1y = calc_period_return(adj_vals[-w:])
    b1_ret_1y = calc_period_return(b1_aligned[-w:])
    b2_ret_1y = calc_period_return(b2_aligned[-w:])
    alpha_b1 = round(ret_1y - b1_ret_1y, 2) if (ret_1y is not None and b1_ret_1y is not None) else None
    alpha_b2 = round(ret_1y - b2_ret_1y, 2) if (ret_1y is not None and b2_ret_1y is not None) else None

    latest = rows[-1]
    prev_close = rows[-2]["adj_close"] if len(rows) >= 2 else latest["adj_close"]
    latest_day_abs = round(latest["adj_close"] - prev_close, 2)
    latest_day_pct = round(s_rets[-1] * 100.0, 2) if s_rets[-1] is not None else 0.0

    series_rows = []
    for i, r in enumerate(rows):
        day_pct = round(s_rets[i] * 100.0, 2) if s_rets[i] is not None else 0.0
        series_rows.append(
            {
                "d": r["date"],
                "c": r["adj_close"],
                "chg": day_pct,
                "v": r["volume"],
                "m20": ma20[i],
                "m60": ma60[i],
                "m200": ma200[i],
                "b1": b1_aligned[i],
                "b2": b2_aligned[i],
            }
        )

    window_52w = adj_vals[-w:]
    metrics_1y = {
        "window_days": w,
        "return_1y_pct": ret_1y,
        "b1_return_1y_pct": b1_ret_1y,
        "b2_return_1y_pct": b2_ret_1y,
        "alpha_vs_b1_pct": alpha_b1,
        "alpha_vs_b2_pct": alpha_b2,
        "beta_vs_b1": calc_beta(s_rets[-w:], b1_rets[-w:]),
        "corr_vs_b2": calc_corr(s_rets[-w:], b2_rets[-w:]),
        "max_drawdown_1y_pct": calc_max_drawdown(window_52w),
        "volatility_1y_pct": calc_annualized_vol(s_rets[-w:]),
        "latest_ma20": ma20[-1],
        "latest_ma60": ma60[-1],
        "latest_ma200": ma200[-1],
        "latest_day_chg_pct": latest_day_pct,
        "latest_day_chg_abs": latest_day_abs,
    }

    payload = {
        "ticker": ticker,
        "market": stock_cfg.get("market", "JP"),
        "source": "yahoo_finance_v8",
        "fetched_at": fetched_at,
        "currency": meta_raw.get("currency", market_cfg.get("currency", "JPY")),
        "exchange_name": meta_raw.get("exchangeName", stock_cfg.get("exchange", "")),
        "latest_date": latest["date"],
        "latest_close": latest["close"],
        "latest_adj_close": latest["adj_close"],
        "high_52w_adj": round(max(window_52w), 2),
        "low_52w_adj": round(min(window_52w), 2),
        "rows_count": len(rows),
        "splits": splits_list,
        "benchmarks": [b1_cfg, b2_cfg],
        "metrics_1y": metrics_1y,
        "series": series_rows,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(
        f"[OK] {ticker}: {len(rows)} 条 | {latest['date']} {latest['adj_close']} ({latest_day_pct:+.2f}%) "
        f"| 1Y: {ret_1y}% vs {b1_cfg['short_name']} {b1_ret_1y}% / {b2_cfg['short_name']} {b2_ret_1y}% "
        f"| Beta: {metrics_1y['beta_vs_b1']} | MaxDD: {metrics_1y['max_drawdown_1y_pct']}%"
    )

    # 向下兼容 4062.T 旧路径（供 valuation_sensitivity.py 与外部引用）
    if ticker == "4062.T":
        with HISTORY_CSV_PATH.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["date", "open", "high", "low", "close", "adj_close", "volume"])
            writer.writeheader()
            writer.writerows(rows)

        compat_meta = {
            "ticker": ticker,
            "source": "yahoo_finance_v8",
            "source_note": "实时拉取自 Yahoo Finance v8 Chart API（含 adjclose 前复权价、拆股事件及多市场基准）",
            "fetched_at": fetched_at,
            "currency": payload["currency"],
            "exchange_name": payload["exchange_name"],
            "latest_date": latest["date"],
            "latest_close": latest["close"],
            "latest_adj_close": latest["adj_close"],
            "high_52w_adj": payload["high_52w_adj"],
            "low_52w_adj": payload["low_52w_adj"],
            "rows_count": len(rows),
            "splits": splits_list,
            "benchmarks_loaded": [b1_cfg["ticker"], b2_cfg["ticker"]],
            "metrics_1y": {
                **metrics_1y,
                "n225_return_1y_pct": b1_ret_1y,
                "sox_return_1y_pct": b2_ret_1y,
                "alpha_vs_n225_pct": alpha_b1,
                "alpha_vs_sox_pct": alpha_b2,
                "beta_vs_n225": metrics_1y["beta_vs_b1"],
                "corr_vs_sox": metrics_1y["corr_vs_b2"],
            },
        }
        META_JSON_PATH.write_text(json.dumps(compat_meta, ensure_ascii=False, indent=2), encoding="utf-8")

        compat_series = {
            "ticker": ticker,
            "source": "yahoo_finance_v8",
            "fetched_at": fetched_at,
            "benchmarks": compat_meta["benchmarks_loaded"],
            "splits": splits_list,
            "metrics_1y": compat_meta["metrics_1y"],
            "series": [
                {**r, "n225": r["b1"], "sox": r["b2"]} for r in series_rows
            ],
        }
        SERIES_JSON_PATH.write_text(json.dumps(compat_series, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    return payload


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STOCKS_DIR.mkdir(parents=True, exist_ok=True)

    portfolio = load_json(PORTFOLIO_PATH)
    markets = portfolio.get("markets", {})
    fetched_at = dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")

    # 1. 收集并批量抓取全部 4 大市场基准指数
    bench_tickers: list[str] = []
    for m in markets.values():
        for b in m.get("benchmarks", []):
            if b["ticker"] not in bench_tickers:
                bench_tickers.append(b["ticker"])

    bench_maps: dict[str, dict[str, float]] = {}
    bench_summaries: dict[str, dict[str, Any]] = {}
    for bt in bench_tickers:
        try:
            res = fetch_yahoo_chart(bt)
            b_map, b_sum = parse_close_map(res)
            bench_maps[bt] = b_map
            bench_summaries[bt] = b_sum
            print(f"[IDX] {bt:10s}: {b_sum['latest_price']} ({b_sum['day_chg_pct']:+.2f}%) | 1Y: {b_sum['return_1y_pct']}% | {b_sum['points']}d")
        except Exception as exc:
            print(f"[WARN] 基准指数 {bt} 拉取失败: {exc}")

    # 输出顶部全球指数行情条
    tape_items = []
    for item in portfolio.get("ticker_tape", []):
        bt = item["ticker"]
        s = bench_summaries.get(bt)
        if s and s.get("latest_price") is not None:
            tape_items.append(
                {
                    "ticker": bt,
                    "short_name": item["short_name"],
                    "price": s["latest_price"],
                    "day_chg_pct": s["day_chg_pct"],
                    "return_1y_pct": s["return_1y_pct"],
                    "date": s["latest_date"],
                }
            )
    if tape_items:
        GLOBAL_INDICES_PATH.write_text(
            json.dumps({"fetched_at": fetched_at, "indices": tape_items}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"[OK] 已更新全球指数行情条: {GLOBAL_INDICES_PATH.name} ({len(tape_items)} 个指数)")

    # 2. 遍历全部已收录股票
    for st in portfolio.get("stocks", []):
        m_cfg = markets.get(st.get("market", "JP"), markets.get("JP", {}))
        process_stock(st, m_cfg, bench_maps, fetched_at)


if __name__ == "__main__":
    main()
