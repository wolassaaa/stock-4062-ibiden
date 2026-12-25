# -*- coding: utf-8 -*-
"""构建 4062.T（イビデン）离线自包含交互式 HTML 投研看板（零外部 CDN）。"""

from __future__ import annotations

import csv
import html
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "output"
FUNDAMENTALS_PATH = DATA_DIR / "fundamentals.json"
META_JSON_PATH = DATA_DIR / "market_meta.json"
HISTORY_CSV_PATH = DATA_DIR / "market_history.csv"
DASHBOARD_PATH = OUTPUT_DIR / "4062_dashboard.html"
INDEX_HTML_PATH = ROOT / "index.html"


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_history() -> list[dict[str, Any]]:
    if not HISTORY_CSV_PATH.exists():
        return []
    rows = []
    with HISTORY_CSV_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            try:
                rows.append(
                    {
                        "date": row["date"],
                        "adj_close": float(row["adj_close"]),
                        "volume": int(float(row.get("volume") or 0)),
                    }
                )
            except (KeyError, ValueError):
                continue
    return rows


def build_price_svg(history: list[dict[str, Any]], meta: dict[str, Any]) -> tuple[str, str]:
    """若存在真实前复权日线，绘制走势 SVG；否则绘制业绩与 Capex 柱状 SVG。"""
    if len(history) >= 10:
        w, h = 760, 230
        pad_l, pad_r, pad_t, pad_b = 58, 20, 22, 30
        vals = [r["adj_close"] for r in history]
        min_v, max_v = min(vals), max(vals)
        span = max(max_v - min_v, 1.0)
        plot_w = w - pad_l - pad_r
        plot_h = h - pad_t - pad_b

        def x_of(i: int) -> float:
            return pad_l + (i / (len(history) - 1)) * plot_w

        def y_of(v: float) -> float:
            return pad_t + (1.0 - (v - min_v) / span) * plot_h

        pts = " ".join(f"{x_of(i):.1f},{y_of(v):.1f}" for i, v in enumerate(vals))
        area_pts = f"{pad_l:.1f},{pad_t + plot_h:.1f} " + pts + f" {pad_l + plot_w:.1f},{pad_t + plot_h:.1f}"

        # 拆股竖线标记
        split_markers = []
        date_to_idx = {r["date"]: i for i, r in enumerate(history)}
        for sp in meta.get("splits") or []:
            sp_date = sp.get("date", "")
            # 找最接近但不早于的交易日
            match_i = next((i for i, r in enumerate(history) if r["date"] >= sp_date), None)
            if match_i is not None:
                sx = x_of(match_i)
                split_markers.append(
                    f'<line x1="{sx:.1f}" y1="{pad_t}" x2="{sx:.1f}" y2="{pad_t + plot_h}" stroke="#D97706" stroke-width="1.2" stroke-dasharray="4,3"/>'
                    f'<text x="{sx:.1f}" y="{pad_t - 6}" font-size="9.5" font-weight="700" fill="#B45309" text-anchor="middle">拆股 {html.escape(str(sp.get("ratio","")))}</text>'
                )

        # Y 轴 4 条网格
        grids = []
        for k in range(5):
            gv = min_v + (span * k / 4.0)
            gy = y_of(gv)
            grids.append(
                f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{w - pad_r}" y2="{gy:.1f}" stroke="#E2E8F0" stroke-dasharray="3,3"/>'
                f'<text x="{pad_l - 8}" y="{gy + 3.5:.1f}" font-size="10" fill="#64748B" text-anchor="end">¥{gv:,.0f}</text>'
            )

        first_d = history[0]["date"]
        mid_d = history[len(history) // 2]["date"]
        last_d = history[-1]["date"]

        svg = f"""
        <svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="display:block;">
          <defs>
            <linearGradient id="priceGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#1E6091" stop-opacity="0.28"/>
              <stop offset="100%" stop-color="#1E6091" stop-opacity="0.02"/>
            </linearGradient>
          </defs>
          {''.join(grids)}
          {''.join(split_markers)}
          <polygon points="{area_pts}" fill="url(#priceGrad)"/>
          <polyline fill="none" stroke="#0F2942" stroke-width="2" points="{pts}"/>
          <circle cx="{x_of(len(vals)-1):.1f}" cy="{y_of(vals[-1]):.1f}" r="4" fill="#D97706" stroke="#FFFFFF" stroke-width="1.5"/>
          <line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{w - pad_r}" y2="{pad_t + plot_h}" stroke="#64748B" stroke-width="1"/>
          <text x="{pad_l}" y="{h - 8}" font-size="10" fill="#64748B">{first_d}</text>
          <text x="{pad_l + plot_w/2:.1f}" y="{h - 8}" font-size="10" fill="#64748B" text-anchor="middle">{mid_d}</text>
          <text x="{w - pad_r}" y="{h - 8}" font-size="10" fill="#64748B" text-anchor="end">{last_d}</text>
        </svg>
        """
        title = f"4062.T 近两年每日走势（前复权 adj_close，共 {len(history)} 个交易日）"
        return title, svg

    # 离线回退：绘制 FY2025 → FY2030 业绩与 Capex 对比图
    svg = """
    <svg viewBox="0 0 760 225" width="100%" xmlns="http://www.w3.org/2000/svg" style="display:block;">
      <g stroke="#E2E8F0" stroke-dasharray="3,3">
        <line x1="65" y1="30" x2="725" y2="30"/>
        <line x1="65" y1="68" x2="725" y2="68"/>
        <line x1="65" y1="106" x2="725" y2="106"/>
        <line x1="65" y1="144" x2="725" y2="144"/>
      </g>
      <line x1="65" y1="182" x2="725" y2="182" stroke="#64748B" stroke-width="1.2"/>
      <g font-size="10" fill="#64748B" text-anchor="end">
        <text x="58" y="34">1,000</text><text x="58" y="72">750</text>
        <text x="58" y="110">500</text><text x="58" y="148">250</text><text x="58" y="186">0</text>
      </g>
      <g font-size="10" fill="#334155">
        <rect x="440" y="6" width="11" height="10" rx="2" fill="#0F2942"/><text x="456" y="15">营收(十亿日元)</text>
        <rect x="550" y="6" width="11" height="10" rx="2" fill="#D97706"/><text x="566" y="15">营业利润</text>
        <rect x="630" y="6" width="11" height="10" rx="2" fill="#0EA5E9"/><text x="646" y="15">Capex</text>
      </g>
      <!-- FY2025 -->
      <rect x="120" y="118.7" width="38" height="63.3" fill="#0F2942" rx="2"/>
      <rect x="162" y="172.6" width="38" height="9.4" fill="#D97706" rx="2"/>
      <text x="139" y="113" font-size="9.5" font-weight="700" fill="#0F2942" text-anchor="middle">416.2</text>
      <text x="181" y="167" font-size="9.5" font-weight="700" fill="#B45309" text-anchor="middle">62.0</text>
      <text x="160" y="200" font-size="10.5" font-weight="700" fill="#1E293B" text-anchor="middle">FY2025 实绩</text>
      <!-- FY2026 H1 -->
      <rect x="275" y="142.1" width="38" height="39.9" fill="#1E6091" rx="2"/>
      <rect x="317" y="172.9" width="38" height="9.1" fill="#F59E0B" rx="2"/>
      <text x="294" y="136" font-size="9.5" font-weight="700" fill="#1E6091" text-anchor="middle">262.5</text>
      <text x="336" y="167" font-size="9.5" font-weight="700" fill="#B45309" text-anchor="middle">60.1</text>
      <text x="315" y="200" font-size="10.5" font-weight="700" fill="#1E293B" text-anchor="middle">FY2026 H1</text>
      <!-- FY2026E -->
      <rect x="425" y="96.1" width="34" height="85.9" fill="#0F2942" rx="2"/>
      <rect x="463" y="161.8" width="34" height="20.2" fill="#D97706" rx="2"/>
      <rect x="501" y="150.1" width="34" height="31.9" fill="#0EA5E9" rx="2"/>
      <text x="442" y="90" font-size="9.5" font-weight="700" fill="#0F2942" text-anchor="middle">565</text>
      <text x="480" y="156" font-size="9.5" font-weight="700" fill="#B45309" text-anchor="middle">133</text>
      <text x="518" y="144" font-size="9.5" font-weight="700" fill="#0369A1" text-anchor="middle">210</text>
      <text x="480" y="200" font-size="10.5" font-weight="700" fill="#1E293B" text-anchor="middle">FY2026E 指引</text>
      <!-- FY2030 目标 -->
      <rect x="605" y="30" width="38" height="152" fill="#0F2942" fill-opacity="0.28" stroke="#0F2942" stroke-dasharray="4,3" rx="2"/>
      <rect x="647" y="136.4" width="38" height="45.6" fill="#D97706" fill-opacity="0.32" stroke="#D97706" stroke-dasharray="4,3" rx="2"/>
      <text x="624" y="24" font-size="9.5" font-weight="700" fill="#0F2942" text-anchor="middle">1,000</text>
      <text x="666" y="130" font-size="9.5" font-weight="700" fill="#B45309" text-anchor="middle">300</text>
      <text x="645" y="200" font-size="10.5" font-weight="700" fill="#1E293B" text-anchor="middle">FY2030 目标</text>
    </svg>
    """
    return "营收、营业利润与 Capex 跃升对比（离线参考模式 · 十亿日元）", svg


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    fund = load_json(FUNDAMENTALS_PATH)
    meta = load_json(META_JSON_PATH) if META_JSON_PATH.exists() else {
        "source": "fallback_reference",
        "latest_date": fund["as_of_date"],
        "latest_adj_close": fund["market_reference"]["reference_price_jpy"],
        "splits": fund.get("stock_splits", []),
    }
    history = load_history()

    ref = fund["market_reference"]
    current_price = float(meta.get("latest_adj_close") or ref["reference_price_jpy"])
    implied_shares_m = float(ref["implied_shares_million"])
    current_mcap_b = current_price * implied_shares_m / 1000.0
    fy26_rev = float(fund["financials"]["fy2026_guidance"]["revenue"])
    fy26_op = float(fund["financials"]["fy2026_guidance"]["operating_profit"])
    fy26_np = float(fund["financials"]["fy2026_guidance"]["net_profit"])
    forward_pe = current_mcap_b / fy26_np

    is_live = meta.get("source") == "yahoo_finance_v8"
    source_badge = (
        f'<span class="badge badge-green">实时前复权行情 · {html.escape(str(meta.get("latest_date")))}</span>'
        if is_live
        else f'<span class="badge badge-amber">离线参考价模式 · {html.escape(str(meta.get("latest_date")))}</span>'
    )

    chart_title, chart_svg = build_price_svg(history, meta)

    page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>4062.T イビデン 交互式投研看板</title>
<style>
  :root {{
    --navy: #0F2942;
    --blue: #1E6091;
    --amber: #D97706;
    --bg: #F1F5F9;
    --card: #FFFFFF;
    --border: #CBD5E1;
    --text: #1E293B;
    --muted: #64748B;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: "Microsoft YaHei", "PingFang SC", "Segoe UI", sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
    font-variant-numeric: tabular-nums;
  }}
  header {{
    background: linear-gradient(135deg, #091B2D 0%, #0F2942 60%, #1E6091 100%);
    color: #fff;
    padding: 20px 28px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
  }}
  header h1 {{ margin: 0; font-size: 20px; }}
  header p {{ margin: 4px 0 0 0; font-size: 12.5px; color: #CBD5E1; }}
  .badge {{
    display: inline-block;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
  }}
  .badge-green {{ background: #DCFCE7; color: #166534; }}
  .badge-amber {{ background: #FEF3C7; color: #92400E; }}
  .badge-red {{ background: #FEE2E2; color: #991B1B; }}
  .badge-blue {{ background: #DBEAFE; color: #1E40AF; }}
  .header-right {{
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 8px;
  }}
  .nav-actions {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    justify-content: flex-end;
  }}
  .nav-btn {{
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 5px 11px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: 600;
    text-decoration: none;
    color: #F8FAFC;
    background: rgba(255, 255, 255, 0.14);
    border: 1px solid rgba(255, 255, 255, 0.28);
    transition: background 0.15s ease, border-color 0.15s ease;
  }}
  .nav-btn:hover {{
    background: rgba(255, 255, 255, 0.24);
    border-color: rgba(255, 255, 255, 0.5);
  }}
  .nav-btn-amber {{
    background: rgba(217, 119, 6, 0.9);
    border-color: #F59E0B;
    color: #FFFFFF;
  }}
  .nav-btn-amber:hover {{
    background: #B45309;
  }}
  .container {{ max-width: 1180px; margin: 18px auto 32px; padding: 0 18px; }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(5, minmax(150px, 1fr));
    gap: 12px;
    margin-bottom: 16px;
  }}
  @media (max-width: 900px) {{ .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }} }}
  .kpi {{
    background: var(--card);
    border: 1px solid var(--border);
    border-top: 3px solid var(--blue);
    border-radius: 8px;
    padding: 12px 14px;
  }}
  .kpi.amber {{ border-top-color: var(--amber); }}
  .kpi.navy {{ border-top-color: var(--navy); }}
  .kpi-label {{ font-size: 11.5px; color: var(--muted); }}
  .kpi-val {{ font-size: 20px; font-weight: 800; color: var(--navy); margin-top: 3px; }}
  .kpi-sub {{ font-size: 11px; color: var(--muted); margin-top: 2px; }}
  .card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 16px 18px;
    margin-bottom: 16px;
  }}
  .card h2 {{
    margin: 0 0 10px 0;
    font-size: 15px;
    color: var(--navy);
    border-left: 4px solid var(--amber);
    padding-left: 9px;
  }}
  .sim-grid {{
    display: grid;
    grid-template-columns: 1.15fr 1fr;
    gap: 18px;
    align-items: start;
  }}
  @media (max-width: 850px) {{ .sim-grid {{ grid-template-columns: 1fr; }} }}
  .slider-row {{ margin-bottom: 14px; }}
  .slider-row label {{
    display: flex;
    justify-content: space-between;
    font-size: 13px;
    font-weight: 700;
    margin-bottom: 4px;
  }}
  .slider-row input[type=range] {{ width: 100%; accent-color: var(--blue); cursor: pointer; }}
  .result-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }}
  .res-box {{
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
    padding: 10px 12px;
  }}
  .res-label {{ font-size: 11px; color: var(--muted); }}
  .res-val {{ font-size: 19px; font-weight: 800; color: var(--navy); margin-top: 2px; }}
  .advice-box {{
    grid-column: 1 / -1;
    padding: 10px 14px;
    border-radius: 6px;
    font-size: 13px;
    font-weight: 700;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .alert {{
    background: #FEF2F2;
    border: 1px solid #FECACA;
    border-left: 4px solid #DC2626;
    border-radius: 6px;
    padding: 10px 14px;
    font-size: 12.5px;
    color: #7F1D1D;
    margin-bottom: 16px;
  }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
  @media (max-width: 850px) {{ .two-col {{ grid-template-columns: 1fr; }} }}
  ul.checklist {{ list-style: none; padding: 0; margin: 0; font-size: 13px; }}
  ul.checklist li {{
    padding: 6px 0;
    border-bottom: 1px dashed #E2E8F0;
    display: flex;
    align-items: flex-start;
    gap: 8px;
  }}
  ul.checklist input {{ margin-top: 4px; accent-color: var(--navy); }}
  footer {{ text-align: center; font-size: 11.5px; color: var(--muted); margin-top: 18px; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>4062.T · イビデン（Ibiden）交互式投研看板</h1>
    <p>东证 Prime ｜ AI 先进封装基板（ABF 载板）核心龙头 ｜ 离线自包含版（零外部 CDN）</p>
  </div>
  <div class="header-right">
    <div>{source_badge}</div>
    <div class="nav-actions">
      <a class="nav-btn nav-btn-amber" href="./reports/4062_Ibiden_深度拆解报告_202612.pdf" target="_blank" rel="noopener">📄 查看/下载 PDF 深度报告</a>
      <a class="nav-btn" href="./output/4062_valuation_model.xlsx" download>📊 下载 Excel 估值模型</a>
      <a class="nav-btn" href="https://github.com/wolassaaa/stock-4062-ibiden" target="_blank" rel="noopener">📁 GitHub 投研文档库</a>
    </div>
  </div>
</header>

<div class="container">
  <div class="alert">
    <strong>⚠️ 拆股口径提醒：</strong>公司在 <strong>2026 年 1 月</strong> 与 <strong>2026 年 10 月</strong> 实施 1 拆 2 股票分割。跨平台对比 52 周高点与券商目标价前，务必确认是否已完成前复权；建议以“总市值 ÷ 净利润”作为第一估值锚点。
  </div>

  <div class="kpi-grid">
    <div class="kpi navy">
      <div class="kpi-label">最新 / 参考股价</div>
      <div class="kpi-val">¥{current_price:,.0f}</div>
      <div class="kpi-sub">日期：{html.escape(str(meta.get("latest_date")))}</div>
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
      <div class="kpi-sub">营收 +52% / 营利 +96.7%</div>
    </div>
    <div class="kpi amber">
      <div class="kpi-label">FY26–27 Capex 预算</div>
      <div class="kpi-val">¥5,600 亿</div>
      <div class="kpi-sub">FY26 ¥2,100亿 + FY27 ¥3,500亿</div>
    </div>
  </div>

  <div class="card">
    <h2>{html.escape(chart_title)}</h2>
    {chart_svg}
  </div>

  <div class="card">
    <h2>交互式估值与折旧敏感性模拟器</h2>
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
          说明：拖动“新增年折旧挤压”将同步测算对 FY2026E 营收基数（¥{fy26_rev*10:.0f} 亿）下营业利润率 OPM 的压缩效果（税率按参考 30% 简算折旧对净利润的弹性影响）。
        </p>
      </div>
      <div class="result-grid">
        <div class="res-box">
          <div class="res-label">模拟合理总市值</div>
          <div class="res-val" id="mcapOut">—</div>
        </div>
        <div class="res-box">
          <div class="res-label">对应理论股价</div>
          <div class="res-val" id="priceOut">—</div>
        </div>
        <div class="res-box">
          <div class="res-label">相对当前市值涨跌幅</div>
          <div class="res-val" id="chgOut">—</div>
        </div>
        <div class="res-box">
          <div class="res-label">折旧调整后 OPM（参考）</div>
          <div class="res-val" id="opmOut">—</div>
        </div>
        <div class="advice-box" id="adviceBox">
          <span id="adviceText">评估区间：—</span>
          <span id="adviceBadge" class="badge badge-blue">—</span>
        </div>
      </div>
    </div>
  </div>

  <div class="two-col">
    <div class="card">
      <h2>季度财报与产业跟踪核对清单</h2>
      <ul class="checklist">
        <li><input type="checkbox"><span><strong>电子分部 OPM</strong>：能否稳守 25%–30% 高位，H2 是否逼近 30%。</span></li>
        <li><input type="checkbox"><span><strong>客户预付款（前受金）余额</strong>：经营现金流是否持续获大客户锁单支撑。</span></li>
        <li><input type="checkbox"><span><strong>河间 Cell 6 / 大野 Cell 8</strong>：设备搬入、转固折旧节奏与初期稼动率。</span></li>
        <li><input type="checkbox"><span><strong>NVIDIA / 四大云厂商 Capex</strong>：AI 数据中心资本开支是否延续上修。</span></li>
        <li><input type="checkbox"><span><strong>Intel 与同业动态</strong>：Intel 财报扰动、三星电机/欣兴高端 ABF 追赶进度。</span></li>
      </ul>
    </div>
    <div class="card">
      <h2>数据快照与口径说明</h2>
      <ul class="checklist" style="font-size:12.5px;">
        <li><span><strong>数据源：</strong>{html.escape(str(meta.get("source_note", meta.get("source"))))}</span></li>
        <li><span><strong>最近拉取时间：</strong>{html.escape(str(meta.get("fetched_at", meta.get("latest_date"))))}</span></li>
        <li><span><strong>52 周前复权区间：</strong>¥{meta.get("low_52w_adj") or "—"} – ¥{meta.get("high_52w_adj") or "—"}</span></li>
        <li><span><strong>已记录拆股事件：</strong>{len(meta.get("splits") or [])} 条（可在 data/market_meta.json 核查）</span></li>
        <li><span><strong>配套 Excel 模型：</strong>output/4062_valuation_model.xlsx</span></li>
      </ul>
    </div>
  </div>

  <footer>本看板由 scripts/build_dashboard.py 自动生成，仅供投研跟踪参考，不构成任何投资建议。</footer>
</div>

<script>
  const CURRENT_MCAP_B = {current_mcap_b:.4f};
  const IMPLIED_SHARES_M = {implied_shares_m:.4f};
  const FY26_REV_100M = {fy26_rev * 10:.2f};
  const FY26_OP_100M = {fy26_op * 10:.2f};

  const npSlider = document.getElementById("npSlider");
  const peSlider = document.getElementById("peSlider");
  const deprSlider = document.getElementById("deprSlider");

  function updateSim() {{
    const baseNp100m = parseFloat(npSlider.value);
    const pe = parseFloat(peSlider.value);
    const depr100m = parseFloat(deprSlider.value);

    // 简算：新增折旧对净利润的税后影响（假设有效税率 30%）
    const adjNp100m = Math.max(100, baseNp100m - depr100m * 0.7);
    const mcapT = (adjNp100m / 10.0) * pe / 1000.0; // 万亿日元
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
      txt.textContent = "当前倍数处于低估值防御区间（<30x），赔率较高";
      badge.className = "badge badge-green";
      badge.textContent = "左侧关注";
    }} else if (pe <= 39) {{
      box.style.background = "#DBEAFE";
      txt.textContent = "当前倍数处于中性成长区间（30x–39x），重点看业绩兑现";
      badge.className = "badge badge-blue";
      badge.textContent = "合理持有 / 跟踪";
    }} else {{
      box.style.background = "#FEF3C7";
      txt.textContent = "当前倍数处于高情绪溢价区间（40x+），注意回撤波动";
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
    print(f"[OK] 已生成离线交互式看板: {DASHBOARD_PATH} 与 {INDEX_HTML_PATH} ({len(page)} 字节)")


if __name__ == "__main__":
    main()
