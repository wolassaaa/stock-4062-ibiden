# -*- coding: utf-8 -*-
"""拉取 4062.T 前复权日线、拆股事件及基准指数（^N225 / ^SOX），计算均线与量化指标。

输出：
- data/market_history.csv  （保持向下兼容）
- data/market_meta.json    （行情元数据与拆股事件）
- data/chart_series.json   （对齐后的完整日线、MA20/60/200、N225/SOX 及 1Y 量化统计）

当网络受限或接口失败时，优雅回退，保证下游估值与看板脚本稳定执行。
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
FUNDAMENTALS_PATH = DATA_DIR / "fundamentals.json"
PORTFOLIO_PATH = DATA_DIR / "portfolio.json"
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
        raise RuntimeError(f"Yahoo Chart API returned empty result list for {ticker}.")
    return results[0]


def parse_close_map(result: dict[str, Any]) -> dict[str, float]:
    """返回 {YYYY-MM-DD: adj_close} 映射，用于指数对齐。"""
    timestamps = result.get("timestamp") or []
    quote_obj = (result.get("indicators", {}).get("quote") or [{}])[0]
    adj_list = (result.get("indicators", {}).get("adjclose") or [{}])[0].get("adjclose") or []
    closes = quote_obj.get("close") or []
    mapping: dict[str, float] = {}
    for i, ts in enumerate(timestamps):
        c = closes[i] if i < len(closes) else None
        if c is None:
            continue
        adj_c = adj_list[i] if i < len(adj_list) and adj_list[i] is not None else c
        d = dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime("%Y-%m-%d")
        mapping[d] = round(float(adj_c), 2)
    return mapping


def align_forward_fill(target_dates: list[str], source_map: dict[str, float]) -> list[float | None]:
    """按目标交易日列表前值填充对齐基准指数。"""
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
    pairs = [
        (s, b) for s, b in zip(stock_rets, bench_rets)
        if s is not None and b is not None
    ]
    if len(pairs) < 20:
        return None
    xs = [p[1] for p in pairs]
    ys = [p[0] for p in pairs]
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    var_x = sum((x - mx) ** 2 for x in xs)
    if var_x <= 0:
        return None
    cov = sum((x - mx) * (y - my) for x, y in pairs)
    return round(cov / var_x, 2)


def calc_corr(rets_a: list[float | None], rets_b: list[float | None]) -> float | None:
    pairs = [
        (a, b) for a, b in zip(rets_a, rets_b)
        if a is not None and b is not None
    ]
    if len(pairs) < 20:
        return None
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    num = sum((x - mx) * (y - my) for x, y in pairs)
    den_x = sum((x - mx) ** 2 for x in xs)
    den_y = sum((y - my) ** 2 for y in ys)
    if den_x <= 0 or den_y <= 0:
        return None
    return round(num / math.sqrt(den_x * den_y), 2)


def calc_max_drawdown(values: list[float]) -> float | None:
    if len(values) < 2:
        return None
    peak = values[0]
    mdd = 0.0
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

    fallback_series = {
        "ticker": fund["ticker"],
        "source": "fallback_reference",
        "fetched_at": meta["fetched_at"],
        "benchmarks": [],
        "splits": meta["splits"],
        "metrics_1y": {},
        "series": [],
    }
    SERIES_JSON_PATH.write_text(json.dumps(fallback_series, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def parse_and_save(
    res: dict[str, Any],
    fund: dict[str, Any],
    n225_map: dict[str, float],
    sox_map: dict[str, float],
) -> tuple[dict[str, Any], dict[str, Any]]:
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

    # 写 CSV（向下兼容）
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

    dates = [r["date"] for r in rows]
    adj_vals = [float(r["adj_close"]) for r in rows]
    ma20 = moving_average(adj_vals, 20)
    ma60 = moving_average(adj_vals, 60)
    ma200 = moving_average(adj_vals, 200)
    n225_aligned = align_forward_fill(dates, n225_map)
    sox_aligned = align_forward_fill(dates, sox_map)

    s_rets = daily_returns(adj_vals)
    n_rets = daily_returns(n225_aligned)
    x_rets = daily_returns(sox_aligned)

    # 1Y（近 252 个交易日）量化统计
    w = min(252, len(rows))
    ret_1y = calc_period_return(adj_vals[-w:])
    n225_ret_1y = calc_period_return(n225_aligned[-w:])
    sox_ret_1y = calc_period_return(sox_aligned[-w:])
    alpha_n225 = round(ret_1y - n225_ret_1y, 2) if (ret_1y is not None and n225_ret_1y is not None) else None
    alpha_sox = round(ret_1y - sox_ret_1y, 2) if (ret_1y is not None and sox_ret_1y is not None) else None
    beta_n225 = calc_beta(s_rets[-w:], n_rets[-w:])
    corr_sox = calc_corr(s_rets[-w:], x_rets[-w:])
    mdd_1y = calc_max_drawdown(adj_vals[-w:])
    vol_1y = calc_annualized_vol(s_rets[-w:])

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
                "n225": n225_aligned[i],
                "sox": sox_aligned[i],
            }
        )

    fetched_at = dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")
    window_52w = adj_vals[-w:]
    latest = rows[-1]

    metrics_1y = {
        "window_days": w,
        "return_1y_pct": ret_1y,
        "n225_return_1y_pct": n225_ret_1y,
        "sox_return_1y_pct": sox_ret_1y,
        "alpha_vs_n225_pct": alpha_n225,
        "alpha_vs_sox_pct": alpha_sox,
        "beta_vs_n225": beta_n225,
        "corr_vs_sox": corr_sox,
        "max_drawdown_1y_pct": mdd_1y,
        "volatility_1y_pct": vol_1y,
        "latest_ma20": ma20[-1],
        "latest_ma60": ma60[-1],
        "latest_ma200": ma200[-1],
        "latest_day_chg_pct": series_rows[-1]["chg"],
    }

    meta = {
        "ticker": fund["ticker"],
        "source": "yahoo_finance_v8",
        "source_note": "实时拉取自 Yahoo Finance v8 Chart API（含 adjclose 前复权价、拆股事件及 ^N225 / ^SOX 基准）",
        "fetched_at": fetched_at,
        "currency": meta_raw.get("currency", fund.get("currency", "JPY")),
        "exchange_name": meta_raw.get("exchangeName", "JPX"),
        "latest_date": latest["date"],
        "latest_close": latest["close"],
        "latest_adj_close": latest["adj_close"],
        "high_52w_adj": round(max(window_52w), 2),
        "low_52w_adj": round(min(window_52w), 2),
        "rows_count": len(rows),
        "splits": splits_list,
        "benchmarks_loaded": [
            name for name, m in (("^N225", n225_map), ("^SOX", sox_map)) if m
        ],
        "metrics_1y": metrics_1y,
    }
    META_JSON_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    series_payload = {
        "ticker": fund["ticker"],
        "source": "yahoo_finance_v8",
        "fetched_at": fetched_at,
        "benchmarks": meta["benchmarks_loaded"],
        "splits": splits_list,
        "metrics_1y": metrics_1y,
        "series": series_rows,
    }
    SERIES_JSON_PATH.write_text(json.dumps(series_payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return meta, series_payload


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fund = load_json(FUNDAMENTALS_PATH)
    ticker = fund["ticker"]
    print(f"[fetch_market_data] 正在拉取主标的 {ticker} ...")
    try:
        res_main = fetch_yahoo_chart(ticker)
        n225_map: dict[str, float] = {}
        sox_map: dict[str, float] = {}
        for bench_t, target_name in (("^N225", "日经225"), ("^SOX", "费城半导体")):
            try:
                print(f"[fetch_market_data] 正在拉取基准指数 {bench_t} ({target_name}) ...")
                b_res = fetch_yahoo_chart(bench_t)
                b_map = parse_close_map(b_res)
                if bench_t == "^N225":
                    n225_map = b_map
                else:
                    sox_map = b_map
                print(f"[OK] {bench_t} 获取 {len(b_map)} 个交易日")
            except Exception as bexc:
                print(f"[WARN] 基准指数 {bench_t} 拉取失败，将降级跳过: {bexc}")

        meta, _ = parse_and_save(res_main, fund, n225_map, sox_map)
        m1 = meta["metrics_1y"]
        print(
            f"[OK] {ticker}: {meta['rows_count']} 条日线 | 最新 {meta['latest_date']} ¥{meta['latest_adj_close']} "
            f"| 1Y 收益: {m1['return_1y_pct']}% | N225: {m1['n225_return_1y_pct']}% | SOX: {m1['sox_return_1y_pct']}% "
            f"| Beta: {m1['beta_vs_n225']} | MaxDD: {m1['max_drawdown_1y_pct']}%"
        )
    except Exception as exc:
        print(f"[WARN] 实时行情拉取失败，将回退至参考价模式。原因: {exc}")
        meta = write_fallback_meta(fund, str(exc))
        print(f"[FALLBACK] 已生成参考元数据: {meta['latest_date']} ¥{meta['latest_adj_close']}")


if __name__ == "__main__":
    main()
