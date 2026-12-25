# -*- coding: utf-8 -*-
"""构建 4062.T（イビデン）专业版交互式投研看板（零外部 CDN，离线与 GitHub Pages 通用）。

核心升级：
- 多股票可扩展切换栏（读取 data/portfolio.json）
- 「简洁速览 | 详细专业」一键分段切换（localStorage 记忆）
- 高清 Retina Canvas 金融主图：
  * 模式 1：价格 & 均线（MA20 / MA60 / MA200 开关 + 拆股标记 + 成交量副图）
  * 模式 2：vs 指数强弱（%）同屏归一化对比 4062.T / 日经 225 (^N225) / 费城半导体 (^SOX)
  * 区间切换：3M / 6M / 1Y / 2Y，鼠标悬停十字线 + 实时浮动 Tooltip
- 详细专业模式分层展示量化风控指标、财务与分部全表、Capex 折旧 OPM 热力矩阵、客户与全球竞品对比、PE 情景矩阵与交易纪律。
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "output"
FUNDAMENTALS_PATH = DATA_DIR / "fundamentals.json"
META_JSON_PATH = DATA_DIR / "market_meta.json"
SERIES_JSON_PATH = DATA_DIR / "chart_series.json"
PORTFOLIO_PATH = DATA_DIR / "portfolio.json"
DASHBOARD_PATH = OUTPUT_DIR / "4062_dashboard.html"
INDEX_HTML_PATH = ROOT / "index.html"


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def fmt_pct(val: float | None, signed: bool = True) -> str:
    if val is None:
        return "—"
    if signed:
        return f"{val:+.1f}%"
    return f"{val:.1f}%"


def build_opm_matrix_html(fund: dict[str, Any]) -> str:
    deprs = fund["valuation_scenarios"]["depreciation_drag_scenarios_billion_jpy"]
    revs = fund["valuation_scenarios"]["revenue_scenarios_billion_jpy"]
    base_opm = (
        fund["financials"]["fy2026_guidance"]["operating_profit"]
        / fund["financials"]["fy2026_guidance"]["revenue"]
    )
    ths = "".join(f'<th class="ctr">¥{r*10:,.0f} 亿</th>' for r in revs)
    rows_html = []
    for d in deprs:
        d_label = "基准 (+0 亿)" if d == 0 else f"+{d*10:,.0f} 亿"
        tds = [f'<td><strong>{d_label}</strong></td>']
        for r in revs:
            adj_op = r * base_opm - d
            adj_opm = adj_op / r * 100.0
            if adj_opm < 16:
                cls = "cell-red"
            elif adj_opm < 20:
                cls = "cell-amber"
            else:
                cls = "cell-green"
            tds.append(f'<td class="ctr {cls}">{adj_opm:.1f}%<br><span class="cell-sub">¥{adj_op*10:,.0f}亿</span></td>')
        rows_html.append("<tr>" + "".join(tds) + "</tr>")
    return f"""
    <table class="fin-table">
      <thead><tr><th>新增年折旧 \\ 营收规模</th>{ths}</tr></thead>
      <tbody>{''.join(rows_html)}</tbody>
    </table>
    """


def build_pe_matrix_html(fund: dict[str, Any], current_mcap_b: float) -> str:
    scenarios = fund["valuation_scenarios"]["net_profit_scenarios_billion_jpy"]
    pes = fund["valuation_scenarios"]["pe_multiples"]
    ths = "".join(f'<th class="ctr">{pe}x PE</th>' for pe in pes)
    rows_html = []
    for r_idx, sc in enumerate(scenarios):
        tds = [f'<td><strong>{html.escape(sc["label"])}</strong><br><span class="cell-sub">¥{sc["value"]*10:,.0f} 亿</span></td>']
        for c_idx, pe in enumerate(pes):
            mcap_t = sc["value"] * pe / 1000.0
            chg = (mcap_t * 1000.0 / current_mcap_b - 1.0) * 100.0
            if r_idx == 1 and c_idx == 3:
                cls = "cell-blue"
            elif chg <= -20:
                cls = "cell-red"
            elif chg < 0:
                cls = "cell-amber"
            elif chg >= 15:
                cls = "cell-green"
            else:
                cls = ""
            tds.append(f'<td class="ctr {cls}">¥{mcap_t:.2f}T<br><span class="cell-sub">{chg:+.1f}%</span></td>')
        rows_html.append("<tr>" + "".join(tds) + "</tr>")
    return f"""
    <table class="fin-table">
      <thead><tr><th>净利润情景 \\ 估值倍数</th>{ths}</tr></thead>
      <tbody>{''.join(rows_html)}</tbody>
    </table>
    """


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    fund = load_json(FUNDAMENTALS_PATH)
    meta = (
        load_json(META_JSON_PATH)
        if META_JSON_PATH.exists()
        else {
            "source": "fallback_reference",
            "latest_date": fund["as_of_date"],
            "latest_adj_close": fund["market_reference"]["reference_price_jpy"],
            "splits": fund.get("stock_splits", []),
            "metrics_1y": {},
        }
    )
    series_data = (
        load_json(SERIES_JSON_PATH)
        if SERIES_JSON_PATH.exists()
        else {"series": [], "splits": meta.get("splits", []), "metrics_1y": {}, "benchmarks": []}
    )
    portfolio = (
        load_json(PORTFOLIO_PATH)
        if PORTFOLIO_PATH.exists()
        else {"stocks": [{"ticker": "4062.T", "short_name": "イビデン", "tag": "AI 封装基板", "active": True}]}
    )

    ref = fund["market_reference"]
    current_price = float(meta.get("latest_adj_close") or ref["reference_price_jpy"])
    implied_shares_m = float(ref["implied_shares_million"])
    current_mcap_b = current_price * implied_shares_m / 1000.0
    fy26_rev = float(fund["financials"]["fy2026_guidance"]["revenue"])
    fy26_op = float(fund["financials"]["fy2026_guidance"]["operating_profit"])
    fy26_np = float(fund["financials"]["fy2026_guidance"]["net_profit"])
    forward_pe = current_mcap_b / fy26_np

    m1 = series_data.get("metrics_1y") or meta.get("metrics_1y") or {}
    is_live = meta.get("source") == "yahoo_finance_v8"
    day_chg = m1.get("latest_day_chg_pct")
    day_chg_html = (
        f'<span class="kpi-pill {"pill-up" if day_chg >= 0 else "pill-down"}">{day_chg:+.2f}%</span>'
        if isinstance(day_chg, (int, float))
        else ""
    )

    source_badge = (
        f'<span class="badge badge-green">前复权实时数据 · {html.escape(str(meta.get("latest_date")))}</span>'
        if is_live
        else f'<span class="badge badge-amber">离线参考模式 · {html.escape(str(meta.get("latest_date")))}</span>'
    )

    # 顶部多股票切换标签
    stock_tabs_html = []
    for st in portfolio.get("stocks", []):
        active_cls = "stock-tab active" if st.get("active") else "stock-tab"
        stock_tabs_html.append(
            f'<span class="{active_cls}" title="{html.escape(st.get("tag", ""))}">'
            f'<strong>{html.escape(st["ticker"])}</strong> {html.escape(st.get("short_name", ""))}</span>'
        )
    stock_tabs_html.append(
        '<button type="button" class="stock-tab-add" id="addStockBtn">+ 扩展新股票</button>'
    )

    # 嵌入前端的 JSON（转义 </ 防止脚本闭合）
    embedded_series_json = json.dumps(series_data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    pe_matrix_html = build_pe_matrix_html(fund, current_mcap_b)
    opm_matrix_html = build_opm_matrix_html(fund)

    # 财务表行
    fins = fund["financials"]
    fin_rows = [
        (fins["fy2025_actual"]["label"], "¥4,162 亿", "+12.7%", "¥620 亿", "14.9%", "—", "—"),
        (fins["fy2026_h1_actual"]["label"], "¥2,625.5 亿", "+34.3%", "¥601.2 亿", "22.9%", "¥385.7 亿", "OCF ¥1,932 亿（含预付款）"),
        (fins["fy2026_guidance"]["label"], "¥5,650 亿", "+35.8%", "¥1,330 亿", "23.5%", "¥890 亿", "全年分红 ¥20（拆股后）"),
        (fins["fy2030_target"]["label"], "¥10,000 亿", "—", "¥3,000 亿", "30.0%", "—", "中期经营框架目标"),
    ]
    fin_rows_html = "".join(
        f'<tr class="{"row-highlight" if i == 2 else ""}">'
        f'<td><strong>{r[0]}</strong></td><td class="num">{r[1]}</td><td class="num">{r[2]}</td>'
        f'<td class="num">{r[3]}</td><td class="num">{r[4]}</td><td class="num">{r[5]}</td><td>{r[6]}</td></tr>'
        for i, r in enumerate(fin_rows)
    )

    # 分部表行
    seg_rows_html = []
    for seg in fund["segments_fy2026_h1"]:
        op_s = f'¥{seg["operating_profit"]*10:,.0f} 亿' if seg["operating_profit"] is not None else "—"
        opm_s = f'{seg["opm_pct"]:.1f}%' if seg["opm_pct"] is not None else "—"
        yoy_s = f'+{seg["revenue_yoy_pct"]:.1f}%' if seg["revenue_yoy_pct"] is not None else "—"
        seg_rows_html.append(
            f'<tr><td><strong>{html.escape(seg["name"])}</strong></td>'
            f'<td class="num">¥{seg["revenue"]*10:,.0f} 亿</td><td class="num">{yoy_s}</td>'
            f'<td class="num">{op_s}</td><td class="num">{opm_s}</td><td>{html.escape(seg["note"])}</td></tr>'
        )

    page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>4062.T イビデン · 专业投研看板（支持简洁 / 详细切换 & 指数对比）</title>
<style>
  :root {{
    --navy: #0F2942;
    --navy-dark: #091B2D;
    --blue: #1E6091;
    --amber: #D97706;
    --green: #059669;
    --red: #DC2626;
    --bg: #F1F5F9;
    --card: #FFFFFF;
    --border: #CBD5E1;
    --text: #1E293B;
    --muted: #64748B;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: "Microsoft YaHei", "PingFang SC", "Segoe UI", system-ui, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
    font-variant-numeric: tabular-nums;
  }}
  /* 简洁 / 详细 一键切换核心规则 */
  body[data-mode="simple"] .detail-only {{ display: none !important; }}
  body[data-mode="detailed"] .simple-hint {{ display: none !important; }}

  /* 顶部粘性导航栏 */
  .topbar {{
    position: sticky;
    top: 0;
    z-index: 50;
    background: linear-gradient(135deg, var(--navy-dark) 0%, var(--navy) 62%, var(--blue) 100%);
    color: #fff;
    padding: 10px 20px;
    box-shadow: 0 2px 10px rgba(9, 27, 45, 0.28);
  }}
  .topbar-inner {{
    max-width: 1260px;
    margin: 0 auto;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
  }}
  .stock-bar {{
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
  }}
  .brand-mark {{
    font-size: 13px;
    font-weight: 800;
    letter-spacing: 0.5px;
    color: #93C5FD;
    margin-right: 4px;
  }}
  .stock-tab {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 5px 11px;
    border-radius: 6px;
    font-size: 12.5px;
    background: rgba(255,255,255,0.1);
    border: 1px solid rgba(255,255,255,0.18);
    color: #E2E8F0;
  }}
  .stock-tab.active {{
    background: rgba(255,255,255,0.96);
    color: var(--navy);
    border-color: #fff;
    font-weight: 700;
  }}
  .stock-tab-add {{
    padding: 5px 10px;
    border-radius: 6px;
    font-size: 12px;
    background: transparent;
    border: 1px dashed rgba(255,255,255,0.45);
    color: #CBD5E1;
    cursor: pointer;
    font-family: inherit;
  }}
  .stock-tab-add:hover {{ background: rgba(255,255,255,0.12); color: #fff; }}

  .topbar-controls {{
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
  }}
  /* 一键切换分段开关 */
  .mode-switch {{
    display: inline-flex;
    background: rgba(9, 27, 45, 0.55);
    border: 1px solid rgba(255,255,255,0.28);
    border-radius: 999px;
    padding: 3px;
  }}
  .mode-btn {{
    border: none;
    background: transparent;
    color: #CBD5E1;
    font-size: 12px;
    font-weight: 700;
    padding: 5px 13px;
    border-radius: 999px;
    cursor: pointer;
    transition: all 0.16s ease;
    font-family: inherit;
  }}
  .mode-btn.active {{
    background: #F59E0B;
    color: #091B2D;
    box-shadow: 0 1px 4px rgba(0,0,0,0.22);
  }}
  .nav-btn {{
    display: inline-flex;
    align-items: center;
    padding: 5px 10px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: 600;
    text-decoration: none;
    color: #F8FAFC;
    background: rgba(255,255,255,0.12);
    border: 1px solid rgba(255,255,255,0.25);
  }}
  .nav-btn:hover {{ background: rgba(255,255,255,0.24); }}

  /* 主容器 */
  .container {{ max-width: 1260px; margin: 16px auto 34px; padding: 0 18px; }}

  .hero-strip {{
    background: var(--card);
    border: 1px solid var(--border);
    border-left: 5px solid var(--amber);
    border-radius: 8px;
    padding: 13px 16px;
    margin-bottom: 14px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
  }}
  .hero-title {{ font-size: 18px; font-weight: 800; color: var(--navy); margin: 0; }}
  .hero-sub {{ font-size: 12.5px; color: #475569; margin: 3px 0 0; }}
  .badge {{
    display: inline-block;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 11.5px;
    font-weight: 700;
    white-space: nowrap;
  }}
  .badge-green {{ background: #DCFCE7; color: #166534; }}
  .badge-amber {{ background: #FEF3C7; color: #92400E; }}
  .badge-blue {{ background: #DBEAFE; color: #1E40AF; }}
  .badge-red {{ background: #FEE2E2; color: #991B1B; }}

  /* 多股票扩展提示抽屉 */
  .drawer {{
    display: none;
    background: #F0F9FF;
    border: 1px solid #BAE6FD;
    border-left: 4px solid var(--blue);
    border-radius: 8px;
    padding: 12px 16px;
    margin-bottom: 14px;
    font-size: 12.5px;
  }}
  .drawer.open {{ display: block; }}

  /* KPI 网格 */
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(5, minmax(150px, 1fr));
    gap: 11px;
    margin-bottom: 14px;
  }}
  @media (max-width: 960px) {{ .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }} }}
  .kpi {{
    background: var(--card);
    border: 1px solid var(--border);
    border-top: 3px solid var(--blue);
    border-radius: 8px;
    padding: 11px 13px;
  }}
  .kpi.amber {{ border-top-color: var(--amber); }}
  .kpi.navy {{ border-top-color: var(--navy); }}
  .kpi-label {{ font-size: 11.5px; color: var(--muted); }}
  .kpi-val {{ font-size: 19.5px; font-weight: 800; color: var(--navy); margin-top: 2px; display: flex; align-items: baseline; gap: 6px; }}
  .kpi-sub {{ font-size: 11px; color: var(--muted); margin-top: 2px; }}
  .kpi-pill {{ font-size: 11px; font-weight: 700; padding: 1px 6px; border-radius: 4px; }}
  .pill-up {{ background: #DCFCE7; color: #166534; }}
  .pill-down {{ background: #FEE2E2; color: #991B1B; }}

  /* 卡片 */
  .card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 15px 18px;
    margin-bottom: 15px;
  }}
  .card-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 10px;
  }}
  .card h2 {{
    margin: 0;
    font-size: 15px;
    color: var(--navy);
    border-left: 4px solid var(--amber);
    padding-left: 9px;
  }}

  /* 图表工具栏 */
  .chart-toolbar {{
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
  }}
  .seg-group {{
    display: inline-flex;
    background: #F1F5F9;
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 2px;
  }}
  .seg-btn {{
    border: none;
    background: transparent;
    color: #475569;
    font-size: 11.8px;
    font-weight: 700;
    padding: 4px 10px;
    border-radius: 4px;
    cursor: pointer;
    font-family: inherit;
  }}
  .seg-btn.active {{ background: var(--navy); color: #fff; }}
  .ma-toggle {{
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 11.5px;
    font-weight: 600;
    color: #334155;
    cursor: pointer;
    user-select: none;
  }}
  .swatch {{ display: inline-block; width: 10px; height: 3px; border-radius: 2px; }}

  .chart-wrap {{
    position: relative;
    width: 100%;
    height: 330px;
  }}
  canvas#marketChart {{
    width: 100%;
    height: 100%;
    display: block;
    cursor: crosshair;
  }}
  .chart-tooltip {{
    position: absolute;
    pointer-events: none;
    display: none;
    background: rgba(9, 27, 45, 0.94);
    color: #F8FAFC;
    border: 1px solid rgba(255,255,255,0.2);
    border-radius: 6px;
    padding: 8px 11px;
    font-size: 11.5px;
    line-height: 1.5;
    box-shadow: 0 4px 14px rgba(0,0,0,0.25);
    min-width: 195px;
    z-index: 20;
  }}
  .tt-row {{ display: flex; justify-content: space-between; gap: 12px; }}
  .tt-date {{ font-weight: 700; color: #FCD34D; border-bottom: 1px solid rgba(255,255,255,0.18); padding-bottom: 2px; margin-bottom: 3px; }}
  .chart-legend-strip {{
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
    font-size: 11.5px;
    color: #475569;
    margin-top: 6px;
    padding-top: 6px;
    border-top: 1px dashed #E2E8F0;
  }}

  /* 量化风控指标条（详细模式） */
  .quant-grid {{
    display: grid;
    grid-template-columns: repeat(6, minmax(120px, 1fr));
    gap: 9px;
    margin-bottom: 15px;
  }}
  @media (max-width: 960px) {{ .quant-grid {{ grid-template-columns: repeat(3, 1fr); }} }}
  .q-tile {{
    background: var(--card);
    border: 1px solid var(--border);
    border-left: 3px solid var(--navy);
    border-radius: 6px;
    padding: 9px 11px;
  }}
  .q-label {{ font-size: 11px; color: var(--muted); }}
  .q-val {{ font-size: 16.5px; font-weight: 800; color: var(--navy); margin-top: 2px; }}
  .q-sub {{ font-size: 10.5px; color: var(--muted); }}

  /* 模拟器 */
  .sim-grid {{ display: grid; grid-template-columns: 1.15fr 1fr; gap: 18px; align-items: start; }}
  @media (max-width: 860px) {{ .sim-grid {{ grid-template-columns: 1fr; }} }}
  .slider-row {{ margin-bottom: 13px; }}
  .slider-row label {{ display: flex; justify-content: space-between; font-size: 12.8px; font-weight: 700; margin-bottom: 3px; }}
  .slider-row input[type=range] {{ width: 100%; accent-color: var(--blue); cursor: pointer; }}
  .result-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 9px; }}
  .res-box {{ background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 6px; padding: 9px 12px; }}
  .res-label {{ font-size: 11px; color: var(--muted); }}
  .res-val {{ font-size: 18px; font-weight: 800; color: var(--navy); margin-top: 2px; }}
  .advice-box {{
    grid-column: 1 / -1;
    padding: 9px 13px;
    border-radius: 6px;
    font-size: 12.5px;
    font-weight: 700;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
  }}

  /* 财务 & 专业表格 */
  .table-wrap {{ overflow-x: auto; }}
  table.fin-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 12.2px;
    margin-top: 4px;
  }}
  table.fin-table th {{
    background: var(--navy);
    color: #fff;
    padding: 7px 8px;
    text-align: left;
    border: 1px solid var(--navy);
    white-space: nowrap;
  }}
  table.fin-table th.num, table.fin-table td.num {{ text-align: right; }}
  table.fin-table th.ctr, table.fin-table td.ctr {{ text-align: center; }}
  table.fin-table td {{
    padding: 6.5px 8px;
    border: 1px solid #E2E8F0;
    vertical-align: top;
  }}
  table.fin-table tbody tr:nth-child(even) {{ background: #F8FAFC; }}
  table.fin-table tbody tr.row-highlight {{ background: #EFF6FF !important; }}
  .cell-sub {{ font-size: 10.5px; color: #64748B; font-weight: 400; }}
  .cell-green {{ background: #DCFCE7 !important; color: #166534; font-weight: 700; }}
  .cell-amber {{ background: #FEF3C7 !important; color: #92400E; font-weight: 700; }}
  .cell-red {{ background: #FEE2E2 !important; color: #991B1B; font-weight: 700; }}
  .cell-blue {{ background: #DBEAFE !important; color: #1E3A8A; font-weight: 700; }}

  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 15px; }}
  @media (max-width: 900px) {{ .two-col {{ grid-template-columns: 1fr; }} }}
  .alert {{
    background: #FEF2F2;
    border: 1px solid #FECACA;
    border-left: 4px solid #DC2626;
    border-radius: 6px;
    padding: 9px 13px;
    font-size: 12.2px;
    color: #7F1D1D;
    margin-bottom: 14px;
  }}
  .simple-hint {{
    background: #EFF6FF;
    border: 1px dashed #60A5FA;
    border-radius: 8px;
    padding: 11px 16px;
    margin-bottom: 14px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
    font-size: 12.8px;
    color: #1E3A8A;
  }}
  .btn-expand {{
    background: var(--navy);
    color: #fff;
    border: none;
    border-radius: 6px;
    padding: 6px 13px;
    font-size: 12px;
    font-weight: 700;
    cursor: pointer;
    font-family: inherit;
  }}
  ul.checklist {{ list-style: none; padding: 0; margin: 0; font-size: 12.6px; }}
  ul.checklist li {{ padding: 6px 0; border-bottom: 1px dashed #E2E8F0; display: flex; gap: 8px; }}
  ul.checklist input {{ margin-top: 3px; accent-color: var(--navy); }}
  footer {{ text-align: center; font-size: 11.5px; color: var(--muted); margin-top: 18px; }}
</style>
</head>
<body data-mode="simple">

<!-- 顶部粘性导航栏 -->
<nav class="topbar">
  <div class="topbar-inner">
    <div class="stock-bar">
      <span class="brand-mark">EQUITY DESK</span>
      {''.join(stock_tabs_html)}
    </div>
    <div class="topbar-controls">
      <div class="mode-switch" role="group" aria-label="视图切换">
        <button type="button" class="mode-btn active" data-set-mode="simple">简洁速览</button>
        <button type="button" class="mode-btn" data-set-mode="detailed">详细专业</button>
      </div>
      <a class="nav-btn" href="./reports/4062_Ibiden_深度拆解报告_202612.pdf" target="_blank" rel="noopener">📄 PDF</a>
      <a class="nav-btn" href="./output/4062_valuation_model.xlsx" download>📊 Excel</a>
      <a class="nav-btn" href="https://github.com/wolassaaa/stock-4062-ibiden" target="_blank" rel="noopener">GitHub</a>
    </div>
  </div>
</nav>

<div class="container">
  <!-- 多股票扩展指南抽屉 -->
  <div class="drawer" id="addStockDrawer">
    <strong>多股票扩展架构已就绪：</strong>当前顶部切换栏读取 <code>data/portfolio.json</code>。后续研究新股票（如日股 <code>6857.T</code> 爱德万、<code>8035.T</code> 东京电子、台股 <code>3037.TW</code> 欣兴等）时，只需在 <code>data/portfolio.json</code> 追加对应标的及基准指数配置，即可自动生成多标的切换页面与统一对比口径。
  </div>

  <!-- 标题与核心结论 -->
  <div class="hero-strip">
    <div>
      <h1 class="hero-title">4062.T イビデン（Ibiden）· AI 先进封装基板核心龙头</h1>
      <p class="hero-sub">核心判断：日股唯一大市值纯正 ABF 载板龙头（新光电气已私有化退市），FY26 H1 创历史新高；关注巨额 Capex 折旧与高估值波动，宜跟踪回撤赔率而非盲目追高。</p>
    </div>
    <div>{source_badge}</div>
  </div>

  <!-- 5 个核心 KPI（简洁 & 详细共有） -->
  <div class="kpi-grid">
    <div class="kpi navy">
      <div class="kpi-label">最新 / 参考价（前复权）</div>
      <div class="kpi-val">¥{current_price:,.0f} {day_chg_html}</div>
      <div class="kpi-sub">52W: ¥{meta.get("low_52w_adj") or "—"} – ¥{meta.get("high_52w_adj") or "—"}</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">隐含总市值</div>
      <div class="kpi-val">¥{current_mcap_b/1000:.2f} 万亿</div>
      <div class="kpi-sub">推算股本约 {implied_shares_m:.1f}M 股</div>
    </div>
    <div class="kpi amber">
      <div class="kpi-label">FY2026E Forward PE</div>
      <div class="kpi-val">{forward_pe:.1f}x</div>
      <div class="kpi-sub">指引净利润 ¥{fy26_np*10:.0f} 亿</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">电子分部 H1 OPM</div>
      <div class="kpi-val">29.0%</div>
      <div class="kpi-sub">营收 +52.0% / 营利 +96.7%</div>
    </div>
    <div class="kpi amber">
      <div class="kpi-label">1Y 相对日经225 Alpha</div>
      <div class="kpi-val">{fmt_pct(m1.get("alpha_vs_n225_pct"))}</div>
      <div class="kpi-sub">4062: {fmt_pct(m1.get("return_1y_pct"))} vs N225: {fmt_pct(m1.get("n225_return_1y_pct"))}</div>
    </div>
  </div>

  <!-- 专业金融交互主图（简洁 & 详细共有） -->
  <div class="card">
    <div class="card-head">
      <h2 id="chartHeading">走势与基准指数对比（前复权）</h2>
      <div class="chart-toolbar">
        <div class="seg-group" id="chartModeGroup">
          <button type="button" class="seg-btn active" data-cmode="relative">vs 指数强弱 (%)</button>
          <button type="button" class="seg-btn" data-cmode="price">价格 & 均线</button>
        </div>
        <div class="seg-group" id="rangeGroup">
          <button type="button" class="seg-btn" data-range="63">3M</button>
          <button type="button" class="seg-btn" data-range="126">6M</button>
          <button type="button" class="seg-btn active" data-range="252">1Y</button>
          <button type="button" class="seg-btn" data-range="9999">2Y</button>
        </div>
        <div id="maControls" style="display:none; gap:8px; align-items:center;">
          <label class="ma-toggle"><input type="checkbox" id="chkMa20" checked><span class="swatch" style="background:#D97706;"></span>MA20</label>
          <label class="ma-toggle"><input type="checkbox" id="chkMa60" checked><span class="swatch" style="background:#0EA5E9;"></span>MA60</label>
          <label class="ma-toggle"><input type="checkbox" id="chkMa200" checked><span class="swatch" style="background:#7C3AED;"></span>MA200</label>
        </div>
      </div>
    </div>
    <div class="chart-wrap">
      <canvas id="marketChart"></canvas>
      <div class="chart-tooltip" id="chartTooltip"></div>
    </div>
    <div class="chart-legend-strip" id="chartLegend"></div>
  </div>

  <!-- 简洁模式引导条 -->
  <div class="simple-hint">
    <span>💡 当前为 <strong>简洁速览模式</strong>，已呈现核心指标、指数对比线与估值模拟器。点击右上角或右侧按钮可一键展开 <strong>专业量化风控指标、财务/分部全表、Capex 折旧矩阵与全球竞品分析</strong>。</span>
    <button type="button" class="btn-expand" id="quickExpandBtn">展开详细专业分析 →</button>
  </div>

  <!-- 量化风控指标条（仅详细模式） -->
  <div class="quant-grid detail-only">
    <div class="q-tile">
      <div class="q-label">1Y 累计收益（4062.T）</div>
      <div class="q-val">{fmt_pct(m1.get("return_1y_pct"))}</div>
      <div class="q-sub">近 {m1.get("window_days", 252)} 个交易日</div>
    </div>
    <div class="q-tile">
      <div class="q-label">日经 225 (^N225)</div>
      <div class="q-val">{fmt_pct(m1.get("n225_return_1y_pct"))}</div>
      <div class="q-sub">Alpha: {fmt_pct(m1.get("alpha_vs_n225_pct"))}</div>
    </div>
    <div class="q-tile">
      <div class="q-label">费城半导体 (^SOX)</div>
      <div class="q-val">{fmt_pct(m1.get("sox_return_1y_pct"))}</div>
      <div class="q-sub">Alpha: {fmt_pct(m1.get("alpha_vs_sox_pct"))}</div>
    </div>
    <div class="q-tile">
      <div class="q-label">Beta（vs 日经225）</div>
      <div class="q-val">{m1.get("beta_vs_n225") if m1.get("beta_vs_n225") is not None else "—"}</div>
      <div class="q-sub">与 SOX 相关: {m1.get("corr_vs_sox") if m1.get("corr_vs_sox") is not None else "—"}</div>
    </div>
    <div class="q-tile">
      <div class="q-label">1Y 最大回撤 (Max DD)</div>
      <div class="q-val" style="color:var(--red);">{fmt_pct(m1.get("max_drawdown_1y_pct"))}</div>
      <div class="q-sub">高波动高 Beta 属性</div>
    </div>
    <div class="q-tile">
      <div class="q-label">1Y 年化波动率</div>
      <div class="q-val">{fmt_pct(m1.get("volatility_1y_pct"), signed=False)}</div>
      <div class="q-sub">MA20: ¥{m1.get("latest_ma20") or "—"}</div>
    </div>
  </div>

  <!-- 拆股口径提示 -->
  <div class="alert">
    <strong>⚠️ 拆股口径避坑：</strong>公司在 <strong>2026 年 1 月（除权日 2025-12-29）</strong> 与 <strong>2026 年 10 月（除权日 2026-09-29）</strong> 实施 1 拆 2 股票分割。部分海外行情平台的 52 周高点与券商目标价存在未完全前复权问题，本看板走势图已基于前复权序列 <code>adjclose</code> 绘制，估值统一使用 <strong>总市值 ÷ 净利润</strong> 口径。
  </div>

  <!-- 交互式估值与折旧模拟器（简洁 & 详细共有） -->
  <div class="card">
    <div class="card-head"><h2>交互式估值与折旧敏感性模拟器</h2></div>
    <div class="sim-grid">
      <div>
        <div class="slider-row">
          <label><span>预期年净利润（亿日元）</span><span id="npDisplay">890 亿</span></label>
          <input id="npSlider" type="range" min="600" max="1800" step="10" value="890">
        </div>
        <div class="slider-row">
          <label><span>目标市盈率 PE（倍）</span><span id="peDisplay">35x</span></label>
          <input id="peSlider" type="range" min="20" max="50" step="1" value="35">
        </div>
        <div class="slider-row">
          <label><span>假设新增年折旧挤压（亿日元）</span><span id="deprDisplay">+0 亿</span></label>
          <input id="deprSlider" type="range" min="0" max="800" step="20" value="0">
        </div>
        <p style="font-size:11.5px; color:#64748B; margin:4px 0 0;">
          按 FY2026E 营收基数（¥{fy26_rev*10:.0f} 亿）及有效税率 30% 简算新增折旧对利润率与估值的弹性影响。
        </p>
      </div>
      <div class="result-grid">
        <div class="res-box"><div class="res-label">模拟合理总市值</div><div class="res-val" id="mcapOut">—</div></div>
        <div class="res-box"><div class="res-label">对应理论股价</div><div class="res-val" id="priceOut">—</div></div>
        <div class="res-box"><div class="res-label">相对当前市值涨跌幅</div><div class="res-val" id="chgOut">—</div></div>
        <div class="res-box"><div class="res-label">折旧调整后 OPM</div><div class="res-val" id="opmOut">—</div></div>
        <div class="advice-box" id="adviceBox"><span id="adviceText">—</span><span id="adviceBadge" class="badge badge-blue">—</span></div>
      </div>
    </div>
  </div>

  <!-- ========== 以下为详细专业模式专属内容 ========== -->

  <div class="card detail-only">
    <div class="card-head"><h2>一、合并财务实绩、FY2026E 指引与业务分部拆解</h2><span class="badge badge-blue">日本会计准则 · FY26 H1 创同期新高</span></div>
    <div class="table-wrap">
      <table class="fin-table">
        <thead><tr><th>期间</th><th class="num">合并营收</th><th class="num">YoY</th><th class="num">营业利润</th><th class="num">OPM</th><th class="num">归母净利润</th><th>核心备注</th></tr></thead>
        <tbody>{fin_rows_html}</tbody>
      </table>
    </div>
    <h3 style="font-size:13.5px; color:var(--navy); margin:14px 0 6px;">FY2026 H1 分部明细（电子事业贡献超 83% 合并营利 / 占电子+陶瓷 90.3%）</h3>
    <div class="table-wrap">
      <table class="fin-table">
        <thead><tr><th>业务分部</th><th class="num">H1 营收</th><th class="num">YoY</th><th class="num">H1 营业利润</th><th class="num">分部 OPM</th><th>经营现状与展望</th></tr></thead>
        <tbody>{''.join(seg_rows_html)}</tbody>
      </table>
    </div>
  </div>

  <div class="two-col detail-only">
    <div class="card">
      <div class="card-head"><h2>二、PE × 净利润 静态估值情景矩阵</h2></div>
      <div class="table-wrap">{pe_matrix_html}</div>
      <p style="font-size:11.5px; color:#64748B; margin:8px 0 0;">括号内为相对当前隐含总市值 ¥{current_mcap_b/1000:.2f} 万亿日元的涨跌幅。</p>
    </div>
    <div class="card">
      <div class="card-head"><h2>三、Capex 新增折旧 × 营收规模 OPM 热力矩阵</h2></div>
      <div class="table-wrap">{opm_matrix_html}</div>
      <p style="font-size:11.5px; color:#64748B; margin:8px 0 0;">绿色 ≥20%（健康），琥珀 16–20%（警戒），红色 &lt;16%（折旧明显侵蚀）。重点跟踪河间 Cell 6（¥2,200 亿）与大野 Cell 8（+¥1,715 亿）。</p>
    </div>
  </div>

  <div class="card detail-only">
    <div class="card-head"><h2>四、双轨客户生态与全球五大高端封装基板竞品对比</h2></div>
    <div class="table-wrap">
      <table class="fin-table">
        <thead><tr><th>企业 / 地区</th><th>上市状态</th><th>核心技术定位</th><th>核心客户生态</th><th>相对 4062 竞争态势</th></tr></thead>
        <tbody>
          <tr class="row-highlight"><td><strong>イビデン (Ibiden)</strong> · 日本</td><td>东证 4062.T（唯一纯正龙头）</td><td>超大尺寸高多层 ABF 载板良率标杆</td><td>NVIDIA、Intel、云 ASIC、AMD</td><td>日股二级市场稀缺性极强，绑定顶级 AI 客户预付款</td></tr>
          <tr><td><strong>新光电气 (Shinko)</strong> · 日本</td><td>已私有化退市（2025年中）</td><td>倒装封装基板、陶瓷静电吸盘</td><td>Intel、美/日系芯片巨头</td><td>退市后非股市对比标的，但产业层面仍为强敌</td></tr>
          <tr><td><strong>欣兴 (Unimicron)</strong> · 中国台湾</td><td>台股 3037.TW</td><td>产能规模全球前列，扩张 AI ABF</td><td>NVIDIA、Intel、AMD</td><td>与 TSMC 封测生态地缘协同极强，价格竞争活跃</td></tr>
          <tr><td><strong>三星电机 (SEMCO)</strong> · 韩国</td><td>韩股 009150.KS</td><td>FC-BGA 快速升级，主攻 AI 大板</td><td>AMD、云巨头、车载</td><td>2026–2028 年最需警惕的高端追赶者</td></tr>
          <tr><td><strong>奥特斯 (AT&S)</strong> · 奥地利</td><td>维也纳 ATX</td><td>欧洲/马来西亚多元供应链布局</td><td>Intel、AMD、车载工业</td><td>受资本开支与爬坡制约，顶级 AI GPU 暂落后</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <div class="two-col detail-only">
    <div class="card">
      <div class="card-head"><h2>五、风险监控红线与分档纪律</h2></div>
      <div class="table-wrap">
        <table class="fin-table">
          <thead><tr><th>风险维度</th><th class="ctr">等级</th><th>可量化监控红线</th></tr></thead>
          <tbody>
            <tr><td><strong>巨额 Capex 折旧反噬</strong></td><td class="ctr"><span class="badge badge-red">高</span></td><td>季度折旧/营收比、在建工程转固节奏、电子 OPM 守住 25%+</td></tr>
            <tr><td><strong>客户集中与 Intel 波动</strong></td><td class="ctr"><span class="badge badge-red">高</span></td><td>Intel/NVIDIA/云厂商 Capex 指引、公司预付款余额增减</td></tr>
            <tr><td><strong>高端基板竞争加剧</strong></td><td class="ctr"><span class="badge badge-amber">中高</span></td><td>三星电机/欣兴高端 ABF 良率与扩产、ASP 趋势</td></tr>
            <tr><td><strong>汇率 / 管制 / 高 Beta</strong></td><td class="ctr"><span class="badge badge-blue">中</span></td><td>USD/JPY 偏离度、美日出口政策、SOX 共振回撤</td></tr>
          </tbody>
        </table>
      </div>
    </div>
    <div class="card">
      <div class="card-head"><h2>六、季度财报与产业跟踪核对清单</h2></div>
      <ul class="checklist">
        <li><input type="checkbox"><span><strong>电子分部 OPM</strong>：能否稳守 25%–30% 高位，H2 是否逼近 30%。</span></li>
        <li><input type="checkbox"><span><strong>客户预付款（前受金）余额</strong>：经营现金流是否持续获大客户锁单支撑。</span></li>
        <li><input type="checkbox"><span><strong>河间 Cell 6 / 大野 Cell 8</strong>：设备搬入、转固折旧与初期稼动率。</span></li>
        <li><input type="checkbox"><span><strong>NVIDIA / 四大云厂商 Capex</strong>：AI 数据中心资本开支是否延续上修。</span></li>
        <li><input type="checkbox"><span><strong>分档估值触发</strong>：&lt;30x 左侧关注，30–39x 持有跟踪，42x+ 审慎止盈。</span></li>
      </ul>
    </div>
  </div>

  <footer>
    4062.T 交互式投研看板 · 数据源：{html.escape(str(meta.get("source")))}（最近更新：{html.escape(str(meta.get("fetched_at", meta.get("latest_date"))))}）· 每个交易日东京时间 16:00 自动刷新 · 仅供参考，不构成投资建议
  </footer>
</div>

<script>
const CHART_DATA = {embedded_series_json};
const CURRENT_MCAP_B = {current_mcap_b:.4f};
const IMPLIED_SHARES_M = {implied_shares_m:.4f};
const FY26_REV_100M = {fy26_rev * 10:.2f};
const FY26_OP_100M = {fy26_op * 10:.2f};

// ================= 简洁 / 详细 一键切换 =================
function setMode(mode) {{
  document.body.setAttribute("data-mode", mode);
  document.querySelectorAll(".mode-btn").forEach(btn => {{
    btn.classList.toggle("active", btn.dataset.setMode === mode);
  }});
  try {{ localStorage.setItem("ibiden_view_mode", mode); }} catch (e) {{}}
  // 切换后重新测量画布尺寸
  setTimeout(renderChart, 20);
}}
document.querySelectorAll(".mode-btn").forEach(btn => {{
  btn.addEventListener("click", () => setMode(btn.dataset.setMode));
}});
const quickExpandBtn = document.getElementById("quickExpandBtn");
if (quickExpandBtn) {{
  quickExpandBtn.addEventListener("click", () => {{
    setMode("detailed");
    window.scrollTo({{ top: 0, behavior: "smooth" }});
  }});
}}
try {{
  const saved = localStorage.getItem("ibiden_view_mode");
  if (saved === "detailed" || saved === "simple") setMode(saved);
}} catch (e) {{}}

// 多股票扩展抽屉
document.getElementById("addStockBtn").addEventListener("click", () => {{
  document.getElementById("addStockDrawer").classList.toggle("open");
}});

// ================= 专业金融交互主图（Canvas） =================
let chartMode = "relative"; // "relative" | "price"
let chartRange = 252;
let hoverIdx = -1;

const canvas = document.getElementById("marketChart");
const tooltip = document.getElementById("chartTooltip");
const legendEl = document.getElementById("chartLegend");
const maControls = document.getElementById("maControls");
const chartHeading = document.getElementById("chartHeading");

function getSlicedSeries() {{
  const all = CHART_DATA.series || [];
  if (!all.length) return [];
  if (chartRange >= all.length) return all;
  return all.slice(all.length - chartRange);
}}

function renderChart() {{
  const rows = getSlicedSeries();
  const rect = canvas.parentElement.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  const W = Math.max(300, Math.floor(rect.width));
  const H = Math.max(240, Math.floor(rect.height));
  canvas.width = W * dpr;
  canvas.height = H * dpr;
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, W, H);

  if (rows.length < 2) {{
    ctx.fillStyle = "#64748B";
    ctx.font = "13px Microsoft YaHei, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("暂无日线行情数据（离线参考模式）", W / 2, H / 2);
    legendEl.innerHTML = "<span>离线参考模式：联网运行 scripts/fetch_market_data.py 后自动显示 4062.T / 日经225 / 费城半导体 对比曲线。</span>";
    return;
  }}

  const padL = 62, padR = 18, padT = 20, padB = 26;
  const plotW = W - padL - padR;
  const volH = chartMode === "price" ? 56 : 0;
  const gap = chartMode === "price" ? 10 : 0;
  const plotH = H - padT - padB - volH - gap;

  const xOf = (i) => padL + (i / (rows.length - 1)) * plotW;

  // 绘制拆股竖线
  const splits = CHART_DATA.splits || [];
  splits.forEach(sp => {{
    const idx = rows.findIndex(r => r.d >= sp.date);
    if (idx > 0 && idx < rows.length - 1) {{
      const sx = xOf(idx);
      ctx.save();
      ctx.strokeStyle = "#F59E0B";
      ctx.lineWidth = 1;
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.moveTo(sx, padT);
      ctx.lineTo(sx, padT + plotH);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = "#B45309";
      ctx.font = "bold 10px Microsoft YaHei, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("拆股 " + sp.ratio, sx, padT - 6);
      ctx.restore();
    }}
  }});

  let yOf;
  if (chartMode === "relative") {{
    chartHeading.textContent = "相对强弱对比：4062.T vs 日经 225 (^N225) vs 费城半导体 (^SOX)（区间首日归零 %）";
    maControls.style.display = "none";

    const bStock = rows[0].c;
    const bN225 = rows.find(r => r.n225 != null)?.n225 ?? null;
    const bSox = rows.find(r => r.sox != null)?.sox ?? null;

    const sRel = rows.map(r => (r.c / bStock - 1) * 100);
    const nRel = rows.map(r => (bN225 && r.n225 != null) ? (r.n225 / bN225 - 1) * 100 : null);
    const xRel = rows.map(r => (bSox && r.sox != null) ? (r.sox / bSox - 1) * 100 : null);

    let vals = [...sRel];
    nRel.forEach(v => {{ if (v != null) vals.push(v); }});
    xRel.forEach(v => {{ if (v != null) vals.push(v); }});
    vals.push(0);
    let minV = Math.min(...vals), maxV = Math.max(...vals);
    const margin = Math.max((maxV - minV) * 0.08, 2);
    minV -= margin; maxV += margin;
    const span = maxV - minV;
    yOf = (v) => padT + (1 - (v - minV) / span) * plotH;

    // 网格
    ctx.font = "10.5px Microsoft YaHei, sans-serif";
    ctx.textAlign = "right";
    for (let k = 0; k <= 4; k++) {{
      const gv = minV + (span * k / 4);
      const gy = yOf(gv);
      ctx.strokeStyle = "#E2E8F0";
      ctx.lineWidth = 1;
      ctx.setLineDash([3, 3]);
      ctx.beginPath(); ctx.moveTo(padL, gy); ctx.lineTo(W - padR, gy); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = "#64748B";
      ctx.fillText((gv >= 0 ? "+" : "") + gv.toFixed(0) + "%", padL - 8, gy + 3.5);
    }}
    // 0% 基准实线
    const y0 = yOf(0);
    ctx.strokeStyle = "#94A3B8";
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(padL, y0); ctx.lineTo(W - padR, y0); ctx.stroke();

    const drawLine = (arr, color, width, dash=[]) => {{
      ctx.save();
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.setLineDash(dash);
      ctx.beginPath();
      let started = false;
      arr.forEach((v, i) => {{
        if (v == null) return;
        const x = xOf(i), y = yOf(v);
        if (!started) {{ ctx.moveTo(x, y); started = true; }} else ctx.lineTo(x, y);
      }});
      ctx.stroke();
      ctx.restore();
    }};

    drawLine(nRel, "#64748B", 1.7, [5, 3]);
    drawLine(xRel, "#D97706", 1.8);
    drawLine(sRel, "#0F2942", 2.3);

    const lastS = sRel[sRel.length - 1];
    const lastN = nRel.filter(v => v != null).slice(-1)[0];
    const lastX = xRel.filter(v => v != null).slice(-1)[0];
    const alphaN = lastN != null ? lastS - lastN : null;
    legendEl.innerHTML =
      `<span><span class="swatch" style="background:#0F2942;height:3.5px;"></span> <strong>4062.T</strong>: <strong>${{lastS>=0?'+':''}}${{lastS.toFixed(1)}}%</strong></span>` +
      (lastN != null ? `<span><span class="swatch" style="background:#64748B;"></span> 日经225 (^N225): <strong>${{lastN>=0?'+':''}}${{lastN.toFixed(1)}}%</strong></span>` : "") +
      (lastX != null ? `<span><span class="swatch" style="background:#D97706;"></span> 费城半导体 (^SOX): <strong>${{lastX>=0?'+':''}}${{lastX.toFixed(1)}}%</strong></span>` : "") +
      (alphaN != null ? `<span style="color:#0F2942;">区间相对日经超额 Alpha: <strong>${{alphaN>=0?'+':''}}${{alphaN.toFixed(1)}}%</strong></span>` : "");

    // 悬停十字线
    if (hoverIdx >= 0 && hoverIdx < rows.length) {{
      const hx = xOf(hoverIdx);
      const hy = yOf(sRel[hoverIdx]);
      ctx.strokeStyle = "rgba(15,41,66,0.45)";
      ctx.lineWidth = 1;
      ctx.setLineDash([3, 3]);
      ctx.beginPath(); ctx.moveTo(hx, padT); ctx.lineTo(hx, padT + plotH); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = "#0F2942";
      ctx.beginPath(); ctx.arc(hx, hy, 4, 0, Math.PI * 2); ctx.fill();

      const r = rows[hoverIdx];
      const vS = sRel[hoverIdx];
      const vN = nRel[hoverIdx];
      const vX = xRel[hoverIdx];
      tooltip.style.display = "block";
      tooltip.innerHTML =
        `<div class="tt-date">${{r.d}}</div>` +
        `<div class="tt-row"><span>4062.T 股价:</span><strong>¥${{r.c.toLocaleString()}} (${{r.chg>=0?'+':''}}${{r.chg.toFixed(2)}}%)</strong></div>` +
        `<div class="tt-row"><span>4062 区间累计:</span><strong style="color:#93C5FD;">${{vS>=0?'+':''}}${{vS.toFixed(1)}}%</strong></div>` +
        (vN != null ? `<div class="tt-row"><span>日经225 累计:</span><span>${{vN>=0?'+':''}}${{vN.toFixed(1)}}%</span></div>` : "") +
        (vX != null ? `<div class="tt-row"><span>SOX 累计:</span><span style="color:#FCD34D;">${{vX>=0?'+':''}}${{vX.toFixed(1)}}%</span></div>` : "") +
        (vN != null ? `<div class="tt-row"><span>vs 日经超额:</span><span>${{(vS-vN)>=0?'+':''}}${{(vS-vN).toFixed(1)}}%</span></div>` : "");
      const ttW = tooltip.offsetWidth || 205;
      tooltip.style.left = (hx + 14 + ttW > W ? Math.max(8, hx - ttW - 14) : hx + 14) + "px";
      tooltip.style.top = Math.max(10, hy - 35) + "px";
    }}
  }} else {{
    chartHeading.textContent = "4062.T 前复权股价、均线（MA20/60/200）与成交量副图";
    maControls.style.display = "inline-flex";

    const show20 = document.getElementById("chkMa20").checked;
    const show60 = document.getElementById("chkMa60").checked;
    const show200 = document.getElementById("chkMa200").checked;

    let vals = rows.map(r => r.c);
    if (show20) rows.forEach(r => {{ if (r.m20 != null) vals.push(r.m20); }});
    if (show60) rows.forEach(r => {{ if (r.m60 != null) vals.push(r.m60); }});
    if (show200) rows.forEach(r => {{ if (r.m200 != null) vals.push(r.m200); }});
    let minV = Math.min(...vals), maxV = Math.max(...vals);
    const margin = Math.max((maxV - minV) * 0.08, 10);
    minV -= margin; maxV += margin;
    const span = maxV - minV;
    yOf = (v) => padT + (1 - (v - minV) / span) * plotH;

    // 价格网格
    ctx.font = "10.5px Microsoft YaHei, sans-serif";
    ctx.textAlign = "right";
    for (let k = 0; k <= 4; k++) {{
      const gv = minV + (span * k / 4);
      const gy = yOf(gv);
      ctx.strokeStyle = "#E2E8F0";
      ctx.lineWidth = 1;
      ctx.setLineDash([3, 3]);
      ctx.beginPath(); ctx.moveTo(padL, gy); ctx.lineTo(W - padR, gy); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = "#64748B";
      ctx.fillText("¥" + Math.round(gv).toLocaleString(), padL - 8, gy + 3.5);
    }}

    // 价格面积图
    ctx.beginPath();
    ctx.moveTo(xOf(0), padT + plotH);
    rows.forEach((r, i) => ctx.lineTo(xOf(i), yOf(r.c)));
    ctx.lineTo(xOf(rows.length - 1), padT + plotH);
    ctx.closePath();
    const grad = ctx.createLinearGradient(0, padT, 0, padT + plotH);
    grad.addColorStop(0, "rgba(30, 96, 145, 0.22)");
    grad.addColorStop(1, "rgba(30, 96, 145, 0.01)");
    ctx.fillStyle = grad;
    ctx.fill();

    const drawMA = (key, color, width) => {{
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.beginPath();
      let started = false;
      rows.forEach((r, i) => {{
        const v = r[key];
        if (v == null) return;
        if (!started) {{ ctx.moveTo(xOf(i), yOf(v)); started = true; }} else ctx.lineTo(xOf(i), yOf(v));
      }});
      ctx.stroke();
    }};
    if (show200) drawMA("m200", "#7C3AED", 1.4);
    if (show60) drawMA("m60", "#0EA5E9", 1.4);
    if (show20) drawMA("m20", "#D97706", 1.4);
    drawMA("c", "#0F2942", 2.1);

    // 成交量副图
    const volTop = padT + plotH + gap;
    const maxVol = Math.max(...rows.map(r => r.v || 0), 1);
    const barW = Math.max(1.2, (plotW / rows.length) * 0.72);
    rows.forEach((r, i) => {{
      const bh = ((r.v || 0) / maxVol) * volH;
      ctx.fillStyle = r.chg >= 0 ? "rgba(5,150,105,0.45)" : "rgba(220,38,38,0.45)";
      ctx.fillRect(xOf(i) - barW / 2, volTop + volH - bh, barW, bh);
    }});

    const last = rows[rows.length - 1];
    legendEl.innerHTML =
      `<span><span class="swatch" style="background:#0F2942;"></span> 收盘: <strong>¥${{last.c.toLocaleString()}}</strong></span>` +
      (last.m20 ? `<span><span class="swatch" style="background:#D97706;"></span> MA20: ¥${{last.m20.toLocaleString()}}</span>` : "") +
      (last.m60 ? `<span><span class="swatch" style="background:#0EA5E9;"></span> MA60: ¥${{last.m60.toLocaleString()}}</span>` : "") +
      (last.m200 ? `<span><span class="swatch" style="background:#7C3AED;"></span> MA200: ¥${{last.m200.toLocaleString()}}</span>` : "") +
      `<span>成交量: ${{(last.v/1e6).toFixed(2)}}M 股</span>`;

    if (hoverIdx >= 0 && hoverIdx < rows.length) {{
      const hx = xOf(hoverIdx);
      const hy = yOf(rows[hoverIdx].c);
      ctx.strokeStyle = "rgba(15,41,66,0.45)";
      ctx.lineWidth = 1;
      ctx.setLineDash([3, 3]);
      ctx.beginPath(); ctx.moveTo(hx, padT); ctx.lineTo(hx, H - padB); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = "#D97706";
      ctx.beginPath(); ctx.arc(hx, hy, 4, 0, Math.PI * 2); ctx.fill();

      const r = rows[hoverIdx];
      tooltip.style.display = "block";
      tooltip.innerHTML =
        `<div class="tt-date">${{r.d}}</div>` +
        `<div class="tt-row"><span>前复权收盘:</span><strong>¥${{r.c.toLocaleString()}}</strong></div>` +
        `<div class="tt-row"><span>日涨跌幅:</span><span>${{r.chg>=0?'+':''}}${{r.chg.toFixed(2)}}%</span></div>` +
        (r.m20 ? `<div class="tt-row"><span>MA20 / MA60:</span><span>¥${{r.m20.toLocaleString()}} / ${{r.m60 ? '¥'+r.m60.toLocaleString() : '—'}}</span></div>` : "") +
        (r.m200 ? `<div class="tt-row"><span>MA200:</span><span>¥${{r.m200.toLocaleString()}}</span></div>` : "") +
        `<div class="tt-row"><span>成交量:</span><span>${{(r.v/1e6).toFixed(2)}}M 股</span></div>`;
      const ttW = tooltip.offsetWidth || 205;
      tooltip.style.left = (hx + 14 + ttW > W ? Math.max(8, hx - ttW - 14) : hx + 14) + "px";
      tooltip.style.top = Math.max(10, hy - 35) + "px";
    }}
  }}

  // X 轴日期标签
  ctx.fillStyle = "#64748B";
  ctx.font = "10.5px Microsoft YaHei, sans-serif";
  ctx.textAlign = "left";
  ctx.fillText(rows[0].d, padL, H - 8);
  ctx.textAlign = "center";
  ctx.fillText(rows[Math.floor(rows.length / 2)].d, padL + plotW / 2, H - 8);
  ctx.textAlign = "right";
  ctx.fillText(rows[rows.length - 1].d, W - padR, H - 8);
}}

canvas.addEventListener("mousemove", e => {{
  const rows = getSlicedSeries();
  if (rows.length < 2) return;
  const rect = canvas.getBoundingClientRect();
  const mx = e.clientX - rect.left;
  const padL = 62, padR = 18;
  const plotW = rect.width - padL - padR;
  const frac = Math.min(1, Math.max(0, (mx - padL) / plotW));
  hoverIdx = Math.round(frac * (rows.length - 1));
  renderChart();
}});
canvas.addEventListener("mouseleave", () => {{
  hoverIdx = -1;
  tooltip.style.display = "none";
  renderChart();
}});

document.querySelectorAll("#chartModeGroup .seg-btn").forEach(btn => {{
  btn.addEventListener("click", () => {{
    document.querySelectorAll("#chartModeGroup .seg-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    chartMode = btn.dataset.cmode;
    hoverIdx = -1; tooltip.style.display = "none";
    renderChart();
  }});
}});
document.querySelectorAll("#rangeGroup .seg-btn").forEach(btn => {{
  btn.addEventListener("click", () => {{
    document.querySelectorAll("#rangeGroup .seg-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    chartRange = parseInt(btn.dataset.range, 10);
    hoverIdx = -1; tooltip.style.display = "none";
    renderChart();
  }});
}});
["chkMa20", "chkMa60", "chkMa200"].forEach(id => {{
  document.getElementById(id).addEventListener("change", renderChart);
}});
window.addEventListener("resize", renderChart);
renderChart();

// ================= 估值与折旧模拟器 =================
const npSlider = document.getElementById("npSlider");
const peSlider = document.getElementById("peSlider");
const deprSlider = document.getElementById("deprSlider");

function updateSim() {{
  const baseNp100m = parseFloat(npSlider.value);
  const pe = parseFloat(peSlider.value);
  const depr100m = parseFloat(deprSlider.value);

  const adjNp100m = Math.max(100, baseNp100m - depr100m * 0.7);
  const mcapT = (adjNp100m / 10.0) * pe / 1000.0;
  const targetPrice = (mcapT * 1000000.0) / IMPLIED_SHARES_M;
  const chgPct = (mcapT * 1000.0 / CURRENT_MCAP_B - 1.0) * 100.0;
  const adjOpm = ((FY26_OP_100M - depr100m) / FY26_REV_100M) * 100.0;

  document.getElementById("npDisplay").textContent = baseNp100m.toFixed(0) + " 亿";
  document.getElementById("peDisplay").textContent = pe.toFixed(0) + "x";
  document.getElementById("deprDisplay").textContent = "+" + depr100m.toFixed(0) + " 亿";
  document.getElementById("mcapOut").textContent = "¥" + mcapT.toFixed(2) + " 万亿";
  document.getElementById("priceOut").textContent = "¥" + Math.round(targetPrice).toLocaleString();
  const chgEl = document.getElementById("chgOut");
  chgEl.textContent = (chgPct >= 0 ? "+" : "") + chgPct.toFixed(1) + "%";
  chgEl.style.color = chgPct >= 0 ? "#059669" : "#DC2626";
  const opmEl = document.getElementById("opmOut");
  opmEl.textContent = adjOpm.toFixed(1) + "%";
  opmEl.style.color = adjOpm < 16 ? "#DC2626" : (adjOpm < 20 ? "#B45309" : "#0F2942");

  const box = document.getElementById("adviceBox");
  const txt = document.getElementById("adviceText");
  const badge = document.getElementById("adviceBadge");
  if (pe < 30) {{
    box.style.background = "#DCFCE7";
    txt.textContent = "估值处于低防御区间（<30x），安全边际与赔率较高";
    badge.className = "badge badge-green";
    badge.textContent = "左侧关注";
  }} else if (pe <= 39) {{
    box.style.background = "#DBEAFE";
    txt.textContent = "估值处于中性成长区间（30x–39x），重点看业绩兑现";
    badge.className = "badge badge-blue";
    badge.textContent = "合理持有 / 跟踪";
  }} else {{
    box.style.background = "#FEF3C7";
    txt.textContent = "估值处于高情绪溢价区间（40x+），注意回撤与折旧风险";
    badge.className = "badge badge-amber";
    badge.textContent = "审慎止盈";
  }}
}}
npSlider.addEventListener("input", updateSim);
peSlider.addEventListener("input", updateSim);
deprSlider.addEventListener("input", updateSim);
updateSim();
</script>
</body>
</html>
"""
    DASHBOARD_PATH.write_text(page, encoding="utf-8")
    INDEX_HTML_PATH.write_text(page, encoding="utf-8")
    print(f"[OK] 已生成专业版交互式看板: {DASHBOARD_PATH} 与 {INDEX_HTML_PATH} ({len(page)} 字节)")


if __name__ == "__main__":
    main()
