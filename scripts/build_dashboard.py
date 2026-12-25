# -*- coding: utf-8 -*-
"""构建现代金融终端风格多市场投研看板（Robinhood / Bloomberg / OKX / Binance 融合）。

特性：
- 默认暗黑金融终端主题 + 一键切换浅色研报主题（localStorage 记忆）
- 顶部全球指数行情条（日经225 / 费城半导体 / 标普500 / 纳斯达克 / 恒生 / 恒生科技 / 上证 / 沪深300）
- 市场分类胶囊（全部 / 日股 / 美股 / 港股 / 大A）与零刷新多股票切换
- 「简洁速览 | 详细专业」一键分段开关（手机/桌面均置顶）
- 手机触屏滑动联动顶部大号实时报价头 + 高清 Canvas 主图（专属双基准指数对比 / 均线+成交量）
- 「+ 拓展股票」申请弹窗（手机端 Bottom Sheet）→ 预填 GitHub Issue 提交管理员审核
- 零外部 CDN，完全自包含，离线与 GitHub Pages 通用
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
STOCKS_DIR = DATA_DIR / "stocks"
OUTPUT_DIR = ROOT / "output"
PORTFOLIO_PATH = DATA_DIR / "portfolio.json"
FUNDAMENTALS_PATH = DATA_DIR / "fundamentals.json"
GLOBAL_INDICES_PATH = DATA_DIR / "global_indices.json"
DASHBOARD_PATH = OUTPUT_DIR / "4062_dashboard.html"
INDEX_HTML_PATH = ROOT / "index.html"

REPO_URL = "https://github.com/wolassaaa/stock-4062-ibiden"


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def build_4062_deep_html(fund: dict[str, Any], current_mcap_b: float) -> str:
    """生成 4062.T 的深度专业研报 HTML 片段（仅在选中 4062.T 且处于详细模式时展示）。"""
    fins = fund["financials"]
    fin_rows = [
        (fins["fy2025_actual"]["label"], "¥4,162 亿", "+12.7%", "¥620 亿", "14.9%", "—", "YoY +30.3%"),
        (fins["fy2026_h1_actual"]["label"], "¥2,625.5 亿", "+34.3%", "¥601.2 亿", "22.9%", "¥385.7 亿", "OCF ¥1,932 亿（含客户预付款）"),
        (fins["fy2026_guidance"]["label"], "¥5,650 亿", "+35.8%", "¥1,330 亿", "23.5%", "¥890 亿", "全年分红 ¥20（拆股后）"),
        (fins["fy2030_target"]["label"], "¥10,000 亿", "—", "¥3,000 亿", "30.0%", "—", "中期经营框架目标"),
    ]
    fin_rows_html = "".join(
        f'<tr class="{"row-highlight" if i == 2 else ""}">'
        f'<td><strong>{r[0]}</strong></td><td class="num">{r[1]}</td><td class="num">{r[2]}</td>'
        f'<td class="num">{r[3]}</td><td class="num">{r[4]}</td><td class="num">{r[5]}</td><td>{r[6]}</td></tr>'
        for i, r in enumerate(fin_rows)
    )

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

    # PE 矩阵
    scenarios = fund["valuation_scenarios"]["net_profit_scenarios_billion_jpy"]
    pes = fund["valuation_scenarios"]["pe_multiples"]
    pe_ths = "".join(f'<th class="ctr">{pe}x</th>' for pe in pes)
    pe_rows = []
    for r_idx, sc in enumerate(scenarios):
        tds = [f'<td><strong>{html.escape(sc["label"])}</strong><br><span class="cell-sub">¥{sc["value"]*10:,.0f}亿</span></td>']
        for c_idx, pe in enumerate(pes):
            mcap_t = sc["value"] * pe / 1000.0
            chg = (mcap_t * 1000.0 / current_mcap_b - 1.0) * 100.0
            cls = "cell-blue" if (r_idx == 1 and c_idx == 3) else ("cell-red" if chg <= -20 else ("cell-amber" if chg < 0 else ("cell-green" if chg >= 15 else "")))
            tds.append(f'<td class="ctr {cls}">¥{mcap_t:.2f}T<br><span class="cell-sub">{chg:+.1f}%</span></td>')
        pe_rows.append("<tr>" + "".join(tds) + "</tr>")

    # OPM 折旧矩阵
    deprs = fund["valuation_scenarios"]["depreciation_drag_scenarios_billion_jpy"]
    revs = fund["valuation_scenarios"]["revenue_scenarios_billion_jpy"]
    base_opm = fins["fy2026_guidance"]["operating_profit"] / fins["fy2026_guidance"]["revenue"]
    opm_ths = "".join(f'<th class="ctr">¥{r*10:,.0f}亿</th>' for r in revs)
    opm_rows = []
    for d in deprs:
        d_label = "基准(+0)" if d == 0 else f"+{d*10:,.0f}亿"
        tds = [f'<td><strong>{d_label}</strong></td>']
        for r in revs:
            adj_op = r * base_opm - d
            adj_opm = adj_op / r * 100.0
            cls = "cell-red" if adj_opm < 16 else ("cell-amber" if adj_opm < 20 else "cell-green")
            tds.append(f'<td class="ctr {cls}">{adj_opm:.1f}%<br><span class="cell-sub">¥{adj_op*10:,.0f}亿</span></td>')
        opm_rows.append("<tr>" + "".join(tds) + "</tr>")

    return f"""
    <div class="card">
      <div class="card-head">
        <h2>一、合并财务实绩、FY2026E 指引与分部拆解</h2>
        <span class="tag tag-accent">日本会计准则 · FY26 H1 创同期新高</span>
      </div>
      <div class="table-wrap">
        <table class="fin-table">
          <thead><tr><th>期间</th><th class="num">合并营收</th><th class="num">YoY</th><th class="num">营业利润</th><th class="num">OPM</th><th class="num">归母净利润</th><th>核心备注</th></tr></thead>
          <tbody>{fin_rows_html}</tbody>
        </table>
      </div>
      <h3 class="sub-h">FY2026 H1 分部明细（电子事业贡献超 83% 合并营利 / 占电子+陶瓷 90.3%）</h3>
      <div class="table-wrap">
        <table class="fin-table">
          <thead><tr><th>业务分部</th><th class="num">H1 营收</th><th class="num">YoY</th><th class="num">H1 营业利润</th><th class="num">分部 OPM</th><th>业务现状</th></tr></thead>
          <tbody>{''.join(seg_rows_html)}</tbody>
        </table>
      </div>
    </div>

    <div class="two-col">
      <div class="card">
        <div class="card-head"><h2>二、PE × 净利润 静态情景矩阵</h2></div>
        <div class="table-wrap"><table class="fin-table"><thead><tr><th>净利润情景</th>{pe_ths}</tr></thead><tbody>{''.join(pe_rows)}</tbody></table></div>
        <p class="card-note">相对当前隐含总市值 ¥{current_mcap_b/1000:.2f}T 涨跌幅。</p>
      </div>
      <div class="card">
        <div class="card-head"><h2>三、Capex 折旧 × 营收规模 OPM 热力图</h2></div>
        <div class="table-wrap"><table class="fin-table"><thead><tr><th>新增折旧 \\ 营收</th>{opm_ths}</tr></thead><tbody>{''.join(opm_rows)}</tbody></table></div>
        <p class="card-note">重点跟踪河间 Cell 6（约 ¥2,200 亿）与大野 Cell 8（追加 ¥1,715 亿）转固节奏。</p>
      </div>
    </div>

    <div class="card">
      <div class="card-head"><h2>四、双轨客户生态与全球五大载板竞品对比</h2></div>
      <div class="table-wrap">
        <table class="fin-table">
          <thead><tr><th>企业 / 地区</th><th>上市状态</th><th>核心定位</th><th>关键客户生态</th><th>相对 4062 态势</th></tr></thead>
          <tbody>
            <tr class="row-highlight"><td><strong>イビデン (Ibiden)</strong> · 日</td><td>4062.T（唯一纯正龙头）</td><td>超大尺寸高多层 ABF 载板</td><td>NVIDIA、Intel、云 ASIC、AMD</td><td>日股极度稀缺，绑定顶级客户预付款</td></tr>
            <tr><td><strong>新光电气 (Shinko)</strong> · 日</td><td>已私有化退市 (2025年中)</td><td>倒装基板、陶瓷静电吸盘</td><td>Intel、美/日系芯片巨头</td><td>产业层面仍为强敌</td></tr>
            <tr><td><strong>欣兴 (Unimicron)</strong> · 台</td><td>3037.TW</td><td>产能规模前列，扩张 AI ABF</td><td>NVIDIA、Intel、AMD</td><td>TSMC 生态地缘协同强</td></tr>
            <tr><td><strong>三星电机 (SEMCO)</strong> · 韩</td><td>009150.KS</td><td>FC-BGA 快速升级主攻 AI 大板</td><td>AMD、云巨头、车载</td><td>2026–2028 最需警惕追赶者</td></tr>
            <tr><td><strong>奥特斯 (AT&S)</strong> · 奥</td><td>ATX</td><td>欧洲/马来西亚多元布局</td><td>Intel、AMD、车载工业</td><td>顶级 AI GPU 暂落后日台韩头部</td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <div class="two-col">
      <div class="card">
        <div class="card-head"><h2>五、四大风险红线与监控指标</h2></div>
        <div class="table-wrap">
          <table class="fin-table">
            <thead><tr><th>风险维度</th><th class="ctr">等级</th><th>可量化红线</th></tr></thead>
            <tbody>
              <tr><td><strong>Capex 折旧反噬</strong></td><td class="ctr"><span class="tag tag-down">高</span></td><td>季度折旧/营收比、电子 OPM 守住 25%+</td></tr>
              <tr><td><strong>客户集中 / Intel</strong></td><td class="ctr"><span class="tag tag-down">高</span></td><td>大客户 Capex 指引、预付款余额增减</td></tr>
              <tr><td><strong>高端基板竞争</strong></td><td class="ctr"><span class="tag tag-amber">中高</span></td><td>三星电机/欣兴高端良率与 ASP</td></tr>
              <tr><td><strong>汇率 / 管制 / Beta</strong></td><td class="ctr"><span class="tag tag-accent">中</span></td><td>USD/JPY 偏离度、SOX 共振回撤</td></tr>
            </tbody>
          </table>
        </div>
      </div>
      <div class="card">
        <div class="card-head"><h2>六、季度跟踪核对清单</h2></div>
        <ul class="checklist">
          <li><input type="checkbox"><span><strong>电子分部 OPM</strong>：能否稳守 25%–30% 高位，H2 逼近 30%。</span></li>
          <li><input type="checkbox"><span><strong>客户预付款（前受金）</strong>：经营现金流是否持续获锁单支撑。</span></li>
          <li><input type="checkbox"><span><strong>河间 Cell 6 / 大野 Cell 8</strong>：设备搬入、转固与初期稼动率。</span></li>
          <li><input type="checkbox"><span><strong>NVIDIA / 云厂商 Capex</strong>：AI 算力资本开支是否延续上修。</span></li>
          <li><input type="checkbox"><span><strong>分档 PE 纪律</strong>：&lt;30x 左侧关注，30–39x 持有，42x+ 审慎止盈。</span></li>
        </ul>
      </div>
    </div>
    """


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    portfolio = load_json(PORTFOLIO_PATH)
    fund_4062 = load_json(FUNDAMENTALS_PATH)
    global_indices = (
        load_json(GLOBAL_INDICES_PATH)
        if GLOBAL_INDICES_PATH.exists()
        else {"fetched_at": "", "indices": []}
    )

    # 加载所有股票的序列数据
    stock_bundle: dict[str, Any] = {}
    first_4062_mcap_b = float(fund_4062["market_reference"]["market_cap_billion_jpy"])
    for st in portfolio.get("stocks", []):
        ticker = st["ticker"]
        series_path = ROOT / st["series_file"] if st.get("series_file") else STOCKS_DIR / f"{st.get('slug', ticker)}_series.json"
        if series_path.exists():
            sdata = load_json(series_path)
        else:
            sdata = {
                "ticker": ticker,
                "market": st.get("market", "JP"),
                "source": "fallback_reference",
                "latest_date": fund_4062.get("as_of_date", ""),
                "latest_adj_close": fund_4062["market_reference"]["reference_price_jpy"] if ticker == "4062.T" else 0,
                "high_52w_adj": None,
                "low_52w_adj": None,
                "splits": [],
                "benchmarks": portfolio["markets"].get(st.get("market", "JP"), {}).get("benchmarks", []),
                "metrics_1y": {},
                "series": [],
            }
        if ticker == "4062.T" and sdata.get("latest_adj_close"):
            first_4062_mcap_b = float(sdata["latest_adj_close"]) * float(fund_4062["market_reference"]["implied_shares_million"]) / 1000.0
        stock_bundle[ticker] = {
            "meta": st,
            "data": sdata,
        }

    deep_4062_html = build_4062_deep_html(fund_4062, first_4062_mcap_b)

    # 序列化数据注入（转义 </ 避免闭合 script）
    def safe_json(obj: Any) -> str:
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    embedded_portfolio = safe_json(portfolio)
    embedded_bundle = safe_json(stock_bundle)
    embedded_indices = safe_json(global_indices)
    embedded_4062_fund = safe_json({
        "implied_shares_m": fund_4062["market_reference"]["implied_shares_million"],
        "fy26_rev_100m": fund_4062["financials"]["fy2026_guidance"]["revenue"] * 10,
        "fy26_op_100m": fund_4062["financials"]["fy2026_guidance"]["operating_profit"] * 10,
        "fy26_np_b": fund_4062["financials"]["fy2026_guidance"]["net_profit"],
    })

    page = f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="dark">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<meta name="theme-color" content="#0B0E14">
<title>EQUITY DESK · 全球多市场投研终端（日股 / 美股 / 港股 / 大A）</title>
<style>
  /* ================= 现代金融终端主题变量（OKX / Binance / Robinhood / Bloomberg） ================= */
  :root, html[data-theme="dark"] {{
    --bg: #0B0E14;
    --bg-elev: #111622;
    --card: #131822;
    --card-2: #182030;
    --border: #1F2A3D;
    --border-strong: #2E3D57;
    --text: #E6EDF7;
    --text-muted: #8B9BB4;
    --text-dim: #5F708A;
    --up: #0ECB81;
    --up-soft: rgba(14, 203, 129, 0.14);
    --down: #F6465D;
    --down-soft: rgba(246, 70, 93, 0.14);
    --accent: #F0B90B;
    --accent-soft: rgba(240, 185, 11, 0.14);
    --blue: #3B82F6;
    --blue-soft: rgba(59, 130, 246, 0.14);
    --line-stock: #0ECB81;
    --line-b1: #94A3B8;
    --line-b2: #F0B90B;
    --grid: rgba(148, 163, 184, 0.12);
    --shadow: 0 8px 28px rgba(0, 0, 0, 0.45);
  }}
  html[data-theme="light"] {{
    --bg: #F3F6FA;
    --bg-elev: #FFFFFF;
    --card: #FFFFFF;
    --card-2: #F8FAFC;
    --border: #DCE3EE;
    --border-strong: #BFCBDD;
    --text: #0F2942;
    --text-muted: #55677D;
    --text-dim: #8294AA;
    --up: #059669;
    --up-soft: #DCFCE7;
    --down: #DC2626;
    --down-soft: #FEE2E2;
    --accent: #D97706;
    --accent-soft: #FEF3C7;
    --blue: #1E6091;
    --blue-soft: #DBEAFE;
    --line-stock: #0F2942;
    --line-b1: #64748B;
    --line-b2: #D97706;
    --grid: rgba(100, 116, 139, 0.18);
    --shadow: 0 4px 18px rgba(15, 41, 66, 0.08);
  }}

  * {{ box-sizing: border-box; -webkit-tap-highlight-color: transparent; }}
  html, body {{ margin: 0; padding: 0; overflow-x: hidden; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
    font-variant-numeric: tabular-nums;
  }}
  body[data-mode="simple"] .detail-only {{ display: none !important; }}
  body[data-mode="detailed"] .simple-hint {{ display: none !important; }}

  /* 隐藏横向滚动条但保留丝滑触控滚动 */
  .no-scroll {{ overflow-x: auto; -webkit-overflow-scrolling: touch; scrollbar-width: none; }}
  .no-scroll::-webkit-scrollbar {{ display: none; }}

  /* 顶部全球指数行情条 */
  .tape {{
    background: var(--bg-elev);
    border-bottom: 1px solid var(--border);
    font-size: 11.5px;
    padding: 6px 12px;
    white-space: nowrap;
  }}
  .tape-inner {{
    max-width: 1320px;
    margin: 0 auto;
    display: flex;
    align-items: center;
    gap: 16px;
  }}
  .tape-item {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    flex-shrink: 0;
  }}
  .tape-name {{ color: var(--text-muted); font-weight: 600; }}
  .tape-val {{ font-weight: 700; color: var(--text); }}
  .tape-chg {{ font-weight: 700; font-size: 11px; padding: 1px 5px; border-radius: 4px; }}
  .chg-up {{ color: var(--up); background: var(--up-soft); }}
  .chg-down {{ color: var(--down); background: var(--down-soft); }}

  /* 粘性主导航 */
  .topbar {{
    position: sticky;
    top: 0;
    z-index: 40;
    background: var(--bg-elev);
    backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--border);
    padding: 8px 14px;
  }}
  .topbar-inner {{
    max-width: 1320px;
    margin: 0 auto;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
  }}
  .brand {{
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font-weight: 800;
    font-size: 14px;
    letter-spacing: 0.4px;
    color: var(--text);
    white-space: nowrap;
  }}
  .brand-dot {{
    width: 9px; height: 9px; border-radius: 50%;
    background: var(--accent);
    box-shadow: 0 0 10px var(--accent);
  }}
  .controls-right {{
    display: flex;
    align-items: center;
    gap: 7px;
    flex-wrap: nowrap;
  }}
  /* 一键简洁 / 详细切换器 */
  .mode-switch {{
    display: inline-flex;
    background: var(--card-2);
    border: 1px solid var(--border-strong);
    border-radius: 999px;
    padding: 2px;
  }}
  .mode-btn {{
    border: none;
    background: transparent;
    color: var(--text-muted);
    font-size: 12px;
    font-weight: 700;
    padding: 5px 12px;
    border-radius: 999px;
    cursor: pointer;
    font-family: inherit;
    white-space: nowrap;
    min-height: 30px;
  }}
  .mode-btn.active {{
    background: var(--accent);
    color: #0B0E14;
  }}
  .icon-btn {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 4px;
    border: 1px solid var(--border-strong);
    background: var(--card-2);
    color: var(--text);
    border-radius: 8px;
    padding: 5px 10px;
    min-height: 34px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    text-decoration: none;
    font-family: inherit;
    white-space: nowrap;
  }}
  .icon-btn:hover {{ border-color: var(--accent); }}
  .btn-add-stock {{
    background: var(--accent-soft);
    border-color: var(--accent);
    color: var(--accent);
    font-weight: 700;
  }}

  /* 市场分类 + 股票栏 */
  .market-strip {{
    max-width: 1320px;
    margin: 12px auto 0;
    padding: 0 14px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}
  .pill-row {{
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  .market-pill {{
    flex-shrink: 0;
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 6px 13px;
    min-height: 36px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--card);
    color: var(--text-muted);
    font-size: 12.5px;
    font-weight: 700;
    cursor: pointer;
    font-family: inherit;
    transition: all 0.14s ease;
  }}
  .market-pill .cnt {{
    font-size: 10.5px;
    padding: 0 6px;
    border-radius: 999px;
    background: var(--card-2);
    color: var(--text-dim);
  }}
  .market-pill.active {{
    border-color: var(--accent);
    background: var(--accent-soft);
    color: var(--accent);
  }}
  .market-pill.active .cnt {{
    background: var(--accent);
    color: #0B0E14;
  }}
  .stock-pill {{
    flex-shrink: 0;
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 7px 13px;
    min-height: 38px;
    border-radius: 10px;
    border: 1px solid var(--border);
    background: var(--card);
    color: var(--text);
    font-size: 12.5px;
    cursor: pointer;
    font-family: inherit;
  }}
  .stock-pill.active {{
    border-color: var(--up);
    background: var(--up-soft);
    font-weight: 700;
  }}
  .stock-pill .stk-chg {{ font-size: 11px; font-weight: 700; }}

  /* 主容器 */
  .container {{
    max-width: 1320px;
    margin: 12px auto 36px;
    padding: 0 14px;
  }}

  /* 空市场引导卡片 */
  .empty-market {{
    display: none;
    background: var(--card);
    border: 1px dashed var(--border-strong);
    border-radius: 12px;
    padding: 28px 20px;
    text-align: center;
    margin-bottom: 14px;
  }}
  .empty-market.show {{ display: block; }}
  .empty-market h3 {{ margin: 0 0 6px; font-size: 16px; }}
  .empty-market p {{ margin: 0 0 14px; color: var(--text-muted); font-size: 13px; }}

  /* Robinhood / OKX 大号实时报价卡片 */
  .quote-card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 16px 18px 14px;
    margin-bottom: 12px;
  }}
  .quote-top {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 12px;
  }}
  .quote-symbol {{
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
    margin-bottom: 4px;
  }}
  .q-ticker {{ font-size: 18px; font-weight: 800; letter-spacing: 0.3px; }}
  .q-name {{ font-size: 14px; color: var(--text-muted); font-weight: 600; }}
  .q-price-row {{ display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }}
  .q-price {{
    font-size: 32px;
    font-weight: 800;
    letter-spacing: -0.6px;
    line-height: 1.1;
  }}
  .q-delta {{
    font-size: 13.5px;
    font-weight: 700;
    padding: 3px 9px;
    border-radius: 6px;
  }}
  .q-date-hint {{ font-size: 11.5px; color: var(--text-muted); margin-top: 3px; }}
  .quote-actions {{ display: flex; flex-wrap: wrap; gap: 7px; align-items: center; }}

  /* 52W 区间条 */
  .range-bar-wrap {{
    margin: 6px 0 12px;
    font-size: 11px;
    color: var(--text-muted);
    max-width: 340px;
  }}
  .range-labels {{ display: flex; justify-content: space-between; margin-bottom: 4px; }}
  .range-track {{ height: 5px; background: var(--card-2); border-radius: 99px; position: relative; }}
  .range-fill {{ position: absolute; left: 0; top: 0; bottom: 0; background: linear-gradient(90deg, var(--down), var(--accent), var(--up)); border-radius: 99px; opacity: 0.65; }}
  .range-dot {{ position: absolute; top: -3px; width: 11px; height: 11px; border-radius: 50%; background: #fff; border: 2px solid var(--accent); transform: translateX(-50%); }}

  /* 图表工具栏 */
  .chart-toolbar {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 8px;
  }}
  .seg-group {{
    display: inline-flex;
    background: var(--bg-elev);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 2px;
  }}
  .seg-btn {{
    border: none;
    background: transparent;
    color: var(--text-muted);
    font-size: 12px;
    font-weight: 700;
    padding: 5px 11px;
    border-radius: 6px;
    cursor: pointer;
    font-family: inherit;
    min-height: 30px;
  }}
  .seg-btn.active {{ background: var(--card-2); color: var(--text); border: 1px solid var(--border-strong); }}
  .ma-controls {{ display: none; gap: 10px; align-items: center; font-size: 11.5px; color: var(--text-muted); }}
  .ma-toggle {{ display: inline-flex; align-items: center; gap: 4px; cursor: pointer; font-weight: 600; }}
  .swatch {{ display: inline-block; width: 10px; height: 3px; border-radius: 2px; }}

  .chart-wrap {{
    position: relative;
    width: 100%;
    height: 320px;
    touch-action: pan-y;
  }}
  canvas#marketChart {{ width: 100%; height: 100%; display: block; cursor: crosshair; }}
  .chart-legend {{
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    font-size: 11.8px;
    color: var(--text-muted);
    margin-top: 8px;
    padding-top: 8px;
    border-top: 1px solid var(--border);
  }}
  .chart-tooltip {{
    position: absolute;
    pointer-events: none;
    display: none;
    background: rgba(11, 14, 20, 0.94);
    color: #F8FAFC;
    border: 1px solid var(--border-strong);
    border-radius: 8px;
    padding: 8px 11px;
    font-size: 11.5px;
    line-height: 1.5;
    box-shadow: var(--shadow);
    min-width: 195px;
    z-index: 20;
  }}
  .tt-row {{ display: flex; justify-content: space-between; gap: 12px; }}
  .tt-date {{ color: var(--accent); font-weight: 700; border-bottom: 1px solid rgba(255,255,255,0.12); margin-bottom: 3px; padding-bottom: 2px; }}

  /* KPI & 量化指标网格 */
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin-bottom: 12px;
  }}
  .quant-grid {{
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 9px;
    margin-bottom: 12px;
  }}
  .kpi, .q-tile {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 11px 13px;
  }}
  .kpi-label, .q-label {{ font-size: 11px; color: var(--text-muted); }}
  .kpi-val {{ font-size: 19px; font-weight: 800; margin-top: 3px; }}
  .q-val {{ font-size: 16px; font-weight: 800; margin-top: 2px; }}
  .kpi-sub, .q-sub {{ font-size: 10.8px; color: var(--text-dim); margin-top: 2px; }}

  /* 通用卡片与标签 */
  .card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 15px 16px;
    margin-bottom: 12px;
  }}
  .card-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 10px;
  }}
  .card h2 {{
    margin: 0;
    font-size: 14.5px;
    font-weight: 800;
    border-left: 3.5px solid var(--accent);
    padding-left: 9px;
  }}
  .sub-h {{ font-size: 12.8px; color: var(--text-muted); margin: 12px 0 6px; }}
  .card-note {{ font-size: 11.2px; color: var(--text-muted); margin: 7px 0 0; }}
  .tag {{
    display: inline-block;
    font-size: 11px;
    font-weight: 700;
    padding: 2px 8px;
    border-radius: 999px;
    white-space: nowrap;
  }}
  .tag-up {{ background: var(--up-soft); color: var(--up); }}
  .tag-down {{ background: var(--down-soft); color: var(--down); }}
  .tag-accent {{ background: var(--accent-soft); color: var(--accent); }}
  .tag-blue {{ background: var(--blue-soft); color: var(--blue); }}

  /* 简洁模式提示条 */
  .simple-hint {{
    background: var(--blue-soft);
    border: 1px solid rgba(59, 130, 246, 0.35);
    border-radius: 10px;
    padding: 11px 14px;
    margin-bottom: 12px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
    font-size: 12.5px;
  }}
  .btn-primary {{
    background: var(--accent);
    color: #0B0E14;
    border: none;
    border-radius: 8px;
    padding: 8px 14px;
    min-height: 36px;
    font-size: 12.5px;
    font-weight: 800;
    cursor: pointer;
    font-family: inherit;
  }}

  /* 警告提示 */
  .alert {{
    background: var(--down-soft);
    border: 1px solid rgba(246, 70, 93, 0.35);
    border-left: 4px solid var(--down);
    border-radius: 8px;
    padding: 9px 13px;
    font-size: 12px;
    margin-bottom: 12px;
  }}

  /* 模拟器 */
  .sim-grid {{ display: grid; grid-template-columns: 1.15fr 1fr; gap: 16px; align-items: start; }}
  .slider-row {{ margin-bottom: 12px; }}
  .slider-row label {{ display: flex; justify-content: space-between; font-size: 12.5px; font-weight: 700; margin-bottom: 4px; }}
  .slider-row input[type=range] {{ width: 100%; accent-color: var(--accent); height: 24px; cursor: pointer; }}
  .result-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 9px; }}
  .res-box {{ background: var(--card-2); border: 1px solid var(--border); border-radius: 8px; padding: 9px 11px; }}
  .res-label {{ font-size: 11px; color: var(--text-muted); }}
  .res-val {{ font-size: 17px; font-weight: 800; margin-top: 2px; }}
  .advice-box {{
    grid-column: 1 / -1;
    padding: 9px 12px;
    border-radius: 8px;
    font-size: 12.2px;
    font-weight: 700;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    border: 1px solid var(--border);
  }}

  /* 表格 */
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
  .table-wrap {{ overflow-x: auto; -webkit-overflow-scrolling: touch; }}
  table.fin-table {{ width: 100%; border-collapse: collapse; font-size: 12px; min-width: 520px; }}
  table.fin-table th {{
    background: var(--card-2);
    color: var(--text-muted);
    font-weight: 700;
    padding: 8px 8px;
    text-align: left;
    border-bottom: 1px solid var(--border-strong);
    white-space: nowrap;
  }}
  table.fin-table th.num, table.fin-table td.num {{ text-align: right; }}
  table.fin-table th.ctr, table.fin-table td.ctr {{ text-align: center; }}
  table.fin-table td {{ padding: 7px 8px; border-bottom: 1px solid var(--border); vertical-align: top; }}
  table.fin-table tbody tr.row-highlight {{ background: var(--blue-soft); }}
  .cell-sub {{ font-size: 10.2px; color: var(--text-muted); font-weight: 400; }}
  .cell-green {{ background: var(--up-soft); color: var(--up); font-weight: 700; }}
  .cell-amber {{ background: var(--accent-soft); color: var(--accent); font-weight: 700; }}
  .cell-red {{ background: var(--down-soft); color: var(--down); font-weight: 700; }}
  .cell-blue {{ background: var(--blue-soft); color: var(--blue); font-weight: 700; }}

  ul.checklist {{ list-style: none; padding: 0; margin: 0; font-size: 12.5px; }}
  ul.checklist li {{ padding: 7px 0; border-bottom: 1px dashed var(--border); display: flex; gap: 8px; }}
  ul.checklist input {{ margin-top: 3px; accent-color: var(--accent); width: 16px; height: 16px; }}

  /* 弹窗 Modal（桌面居中 / 手机 Bottom Sheet） */
  .modal-mask {{
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.65);
    backdrop-filter: blur(4px);
    display: none;
    align-items: center;
    justify-content: center;
    z-index: 100;
    padding: 16px;
  }}
  .modal-mask.open {{ display: flex; }}
  .modal {{
    background: var(--card);
    border: 1px solid var(--border-strong);
    border-radius: 14px;
    width: 100%;
    max-width: 460px;
    padding: 18px 20px 20px;
    box-shadow: var(--shadow);
  }}
  .modal-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }}
  .modal-head h3 {{ margin: 0; font-size: 16px; }}
  .modal-close {{ background: transparent; border: none; color: var(--text-muted); font-size: 22px; cursor: pointer; padding: 0 4px; }}
  .form-group {{ margin-bottom: 12px; }}
  .form-group label {{ display: block; font-size: 12px; font-weight: 700; color: var(--text-muted); margin-bottom: 4px; }}
  .form-group input, .form-group select, .form-group textarea {{
    width: 100%;
    background: var(--bg-elev);
    border: 1px solid var(--border-strong);
    border-radius: 8px;
    color: var(--text);
    padding: 9px 11px;
    font-size: 13.5px;
    font-family: inherit;
    min-height: 40px;
  }}
  .form-group textarea {{ min-height: 68px; resize: vertical; }}
  .form-hint {{ font-size: 11px; color: var(--text-dim); margin-top: 3px; }}
  .modal-steps {{
    background: var(--card-2);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 9px 11px;
    font-size: 11.5px;
    color: var(--text-muted);
    margin-bottom: 12px;
    line-height: 1.5;
  }}

  footer {{
    text-align: center;
    font-size: 11.2px;
    color: var(--text-dim);
    margin-top: 20px;
    padding: 0 10px;
  }}

  /* ================= 手机端深度适配 ================= */
  @media (max-width: 960px) {{
    .quant-grid {{ grid-template-columns: repeat(3, 1fr); }}
    .two-col, .sim-grid {{ grid-template-columns: 1fr; }}
  }}
  @media (max-width: 700px) {{
    .topbar {{ padding: 8px 10px; }}
    .brand {{ font-size: 13px; }}
    .hide-mobile {{ display: none !important; }}
    .kpi-grid {{ grid-template-columns: repeat(2, 1fr); gap: 8px; }}
    .quant-grid {{ grid-template-columns: repeat(2, 1fr); gap: 8px; }}
    .q-price {{ font-size: 26px; }}
    .chart-wrap {{ height: 260px; }}
    .quote-card {{ padding: 13px 12px 12px; }}
    .card {{ padding: 13px 12px; }}
    .mode-btn {{ padding: 5px 10px; font-size: 11.5px; }}
    .seg-btn {{ padding: 5px 9px; font-size: 11.5px; min-height: 34px; }}
    /* 手机端弹窗变为 Bottom Sheet */
    .modal-mask {{ align-items: flex-end; padding: 0; }}
    .modal {{ border-radius: 18px 18px 0 0; max-width: 100%; padding: 18px 16px 26px; }}
  }}
</style>
</head>
<body data-mode="simple">

<!-- 顶部全球指数行情条 -->
<div class="tape no-scroll">
  <div class="tape-inner" id="tickerTape"></div>
</div>

<!-- 顶部粘性控制栏 -->
<nav class="topbar">
  <div class="topbar-inner">
    <div class="brand">
      <span class="brand-dot"></span>
      <span>EQUITY DESK</span>
    </div>
    <div class="controls-right">
      <div class="mode-switch" role="group" aria-label="视图切换">
        <button type="button" class="mode-btn active" data-set-mode="simple">简洁速览</button>
        <button type="button" class="mode-btn" data-set-mode="detailed">详细专业</button>
      </div>
      <button type="button" class="icon-btn btn-add-stock" id="openAddModalBtn">+ 拓展股票</button>
      <button type="button" class="icon-btn" id="themeToggleBtn" title="切换暗黑/浅色主题">☀️</button>
    </div>
  </div>
</nav>

<!-- 市场分类 & 股票切换栏 -->
<div class="market-strip">
  <div class="pill-row no-scroll" id="marketTabs"></div>
  <div class="pill-row no-scroll" id="stockTabs"></div>
</div>

<div class="container">
  <!-- 空市场引导 -->
  <div class="empty-market" id="emptyMarketBox">
    <h3 id="emptyMarketTitle">该市场暂未收录个股</h3>
    <p id="emptyMarketDesc">对应基准指数数据源已配置就绪，点击下方按钮输入股票名称提交审核，通过后自动抓取行情并上线。</p>
    <button type="button" class="btn-primary" id="emptyAddBtn">+ 申请添加该市场股票</button>
  </div>

  <!-- 主内容区 -->
  <div id="stockContent">
    <!-- Robinhood / OKX 风格实时报价头 + 交互主图 -->
    <div class="quote-card">
      <div class="quote-top">
        <div>
          <div class="quote-symbol">
            <span class="q-ticker" id="qTicker">4062.T</span>
            <span class="q-name" id="qName">イビデン</span>
            <span class="tag tag-blue" id="qMarketTag">🇯🇵 日股 · TSE Prime</span>
            <span class="tag tag-accent" id="qSectorTag">AI 先进封装基板</span>
          </div>
          <div class="q-price-row">
            <span class="q-price" id="qPrice">—</span>
            <span class="q-delta chg-up" id="qDelta">—</span>
          </div>
          <div class="q-date-hint" id="qDateHint">前复权收盘价 · 手指在图上左右滑动或鼠标悬停可回看任意日期</div>
          <div class="range-bar-wrap">
            <div class="range-labels">
              <span id="rLow">52W 低 —</span>
              <span>52 周位置</span>
              <span id="rHigh">52W 高 —</span>
            </div>
            <div class="range-track">
              <div class="range-fill" style="width:100%;"></div>
              <div class="range-dot" id="rDot" style="left:50%;"></div>
            </div>
          </div>
        </div>
        <div class="quote-actions" id="quoteActions">
          <a class="icon-btn" id="btnPdf" href="./reports/4062_Ibiden_深度拆解报告_202612.pdf" target="_blank" rel="noopener">📄 PDF 报告</a>
          <a class="icon-btn" id="btnXlsx" href="./output/4062_valuation_model.xlsx" download>📊 Excel 模型</a>
          <a class="icon-btn hide-mobile" href="{REPO_URL}" target="_blank" rel="noopener">GitHub</a>
        </div>
      </div>

      <!-- 图表工具栏 -->
      <div class="chart-toolbar">
        <div class="seg-group" id="chartModeGroup">
          <button type="button" class="seg-btn active" data-cmode="relative">vs 指数强弱 (%)</button>
          <button type="button" class="seg-btn" data-cmode="price">价格 &amp; 均线</button>
        </div>
        <div class="seg-group" id="rangeGroup">
          <button type="button" class="seg-btn" data-range="63">3M</button>
          <button type="button" class="seg-btn" data-range="126">6M</button>
          <button type="button" class="seg-btn active" data-range="252">1Y</button>
          <button type="button" class="seg-btn" data-range="9999">2Y</button>
        </div>
        <div class="ma-controls" id="maControls">
          <label class="ma-toggle"><input type="checkbox" id="chkMa20" checked><span class="swatch" style="background:#F0B90B;"></span>MA20</label>
          <label class="ma-toggle"><input type="checkbox" id="chkMa60" checked><span class="swatch" style="background:#38BDF8;"></span>MA60</label>
          <label class="ma-toggle"><input type="checkbox" id="chkMa200" checked><span class="swatch" style="background:#A78BFA;"></span>MA200</label>
        </div>
      </div>

      <div class="chart-wrap">
        <canvas id="marketChart"></canvas>
        <div class="chart-tooltip" id="chartTooltip"></div>
      </div>
      <div class="chart-legend" id="chartLegend"></div>
    </div>

    <!-- 一句话结论 -->
    <div class="card" style="padding:12px 16px;">
      <span class="tag tag-accent" style="margin-right:6px;">核心逻辑</span>
      <span id="stockSummary" style="font-size:13px;">—</span>
    </div>

    <!-- 核心 KPI -->
    <div class="kpi-grid" id="kpiGrid"></div>

    <!-- 简洁模式引导条 -->
    <div class="simple-hint">
      <span>当前为 <strong>简洁速览</strong> 视图，点击可展开 <strong>量化风险指标、财务分部全表、估值/折旧热力矩阵与竞品分析</strong>。</span>
      <button type="button" class="btn-primary" id="quickExpandBtn">展开详细专业视图 →</button>
    </div>

    <!-- 量化风控指标条（详细模式） -->
    <div class="quant-grid detail-only" id="quantGrid"></div>

    <!-- 拆股口径提示 -->
    <div class="alert" id="splitAlert">
      <strong>⚠️ 数据复权提醒：</strong>4062.T 于 2026 年 1 月（除权日 2025-12-29）与 2026 年 10 月（除权日 2026-09-29）实施 1 拆 2。本看板行情统一采用 <code>adjclose</code> 前复权序列，估值建议优先用 <strong>总市值 ÷ 净利润</strong> 口径。
    </div>

    <!-- 交互式估值与折旧模拟器（4062.T 专属参数） -->
    <div class="card" id="simulatorCard">
      <div class="card-head">
        <h2>交互式估值与折旧敏感性模拟器</h2>
        <span class="tag tag-blue">4062.T 指引锚点</span>
      </div>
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
            <label><span>新增年折旧挤压（亿日元）</span><span id="deprDisplay">+0 亿</span></label>
            <input id="deprSlider" type="range" min="0" max="800" step="20" value="0">
          </div>
        </div>
        <div class="result-grid">
          <div class="res-box"><div class="res-label">模拟合理总市值</div><div class="res-val" id="mcapOut">—</div></div>
          <div class="res-box"><div class="res-label">对应理论股价</div><div class="res-val" id="priceOut">—</div></div>
          <div class="res-box"><div class="res-label">相对当前涨跌幅</div><div class="res-val" id="chgOut">—</div></div>
          <div class="res-box"><div class="res-label">调整后 OPM</div><div class="res-val" id="opmOut">—</div></div>
          <div class="advice-box" id="adviceBox"><span id="adviceText">—</span><span id="adviceBadge" class="tag tag-blue">—</span></div>
        </div>
      </div>
    </div>

    <!-- 详细专业研报区（仅详细模式且 4062.T 显示） -->
    <div class="detail-only" id="deepReport4062">
      {deep_4062_html}
    </div>

    <!-- 通用新股票详细说明区（详细模式且非 4062.T 显示） -->
    <div class="card detail-only" id="genericDetailCard" style="display:none;">
      <div class="card-head">
        <h2>深度研报扩展位</h2>
        <span class="tag tag-accent">基础行情与量化指标已上线</span>
      </div>
      <p style="font-size:13px; color:var(--text-muted); margin:0;">
        该标的已自动接入前复权日线、均线系统、成交量副图、市场专属双基准指数对比与 1Y 量化风控指标（Alpha / Beta / 相关性 / 最大回撤 / 波动率）。如需补充财务拆解表、PE 矩阵与 PDF 深度报告，只需告知即可生成。
      </p>
    </div>
  </div>

  <footer>
    EQUITY DESK · 日/美/港/大A 四大市场数据源已接入 · 每个交易日自动刷新 · 仅供投研参考，不构成投资建议
  </footer>
</div>

<!-- 「+ 拓展股票」审核申请弹窗 / 手机 Bottom Sheet -->
<div class="modal-mask" id="addModalMask">
  <div class="modal" role="dialog" aria-modal="true" aria-labelledby="addModalTitle">
    <div class="modal-head">
      <h3 id="addModalTitle">申请拓展新股票</h3>
      <button type="button" class="modal-close" id="closeAddModalBtn" aria-label="关闭">&times;</button>
    </div>
    <div class="modal-steps">
      <strong>审核上线流程：</strong>输入股票信息 → 点击提交跳转到 GitHub 申请单 → 管理员（<code>wolassaaa</code>）审核贴上 <code>approved</code> 标签或评论 <code>/approve</code> → 云端自动抓取行情、配置专属指数基准并上线网页。
    </div>
    <form id="addStockForm">
      <div class="form-group">
        <label for="reqMarket">所属市场</label>
        <select id="reqMarket">
          <option value="JP">🇯🇵 日股（基准：日经225 / 费城半导体）</option>
          <option value="US" selected>🇺🇸 美股（基准：标普500 / 纳斯达克）</option>
          <option value="HK">🇭🇰 港股（基准：恒生指数 / 恒生科技ETF）</option>
          <option value="CN">🇨🇳 大A（基准：上证指数 / 沪深300ETF）</option>
        </select>
      </div>
      <div class="form-group">
        <label for="reqName">股票名称 *</label>
        <input id="reqName" type="text" required placeholder="例如：英伟达 / 腾讯控股 / 贵州茅台 / 东京电子">
      </div>
      <div class="form-group">
        <label for="reqTicker">股票代码（选填，留空自动匹配）</label>
        <input id="reqTicker" type="text" placeholder="如 NVDA / 0700 / 600519 / 8035">
        <div class="form-hint" id="reqHint"></div>
      </div>
      <div class="form-group">
        <label for="reqNote">关注逻辑 / 备注（选填）</label>
        <textarea id="reqNote" placeholder="例如：AI 算力龙头、对标 4062 产业链等"></textarea>
      </div>
      <button type="submit" class="btn-primary" style="width:100%;">提交审核申请（前往 GitHub 确认）</button>
    </form>
  </div>
</div>

<script>
const REPO_URL = {json.dumps(REPO_URL)};
const PORTFOLIO = {embedded_portfolio};
const BUNDLE = {embedded_bundle};
const GLOBAL_INDICES = {embedded_indices};
const FUND_4062 = {embedded_4062_fund};

let activeMarket = "ALL";
let activeTicker = PORTFOLIO.default_ticker || (PORTFOLIO.stocks[0] && PORTFOLIO.stocks[0].ticker);
let chartMode = "relative"; // relative | price
let chartRange = 252;
let hoverIdx = -1;

// ============ 主题与简洁/详细模式 ============
function setTheme(theme) {{
  document.documentElement.setAttribute("data-theme", theme);
  document.getElementById("themeToggleBtn").textContent = theme === "dark" ? "☀️" : "🌙";
  const tc = document.querySelector('meta[name="theme-color"]');
  if (tc) tc.content = theme === "dark" ? "#0B0E14" : "#FFFFFF";
  try {{ localStorage.setItem("eq_theme", theme); }} catch (e) {{}}
  renderChart();
}}
document.getElementById("themeToggleBtn").addEventListener("click", () => {{
  const cur = document.documentElement.getAttribute("data-theme") || "dark";
  setTheme(cur === "dark" ? "light" : "dark");
}});

function setMode(mode) {{
  document.body.setAttribute("data-mode", mode);
  document.querySelectorAll(".mode-btn").forEach(b => b.classList.toggle("active", b.dataset.setMode === mode));
  try {{ localStorage.setItem("eq_mode", mode); }} catch (e) {{}}
  setTimeout(renderChart, 20);
}}
document.querySelectorAll(".mode-btn").forEach(b => b.addEventListener("click", () => setMode(b.dataset.setMode)));
document.getElementById("quickExpandBtn").addEventListener("click", () => {{
  setMode("detailed");
  window.scrollTo({{ top: 0, behavior: "smooth" }});
}});

// ============ 全球指数行情条 ============
function renderTickerTape() {{
  const tape = document.getElementById("tickerTape");
  const list = GLOBAL_INDICES.indices || [];
  if (!list.length) {{
    tape.innerHTML = '<span class="tape-name">全球指数数据源已就绪（日经225 / 费城半导体 / 标普500 / 纳斯达克 / 恒生 / 上证）</span>';
    return;
  }}
  tape.innerHTML = list.map(it => {{
    const up = (it.day_chg_pct || 0) >= 0;
    const cls = up ? "chg-up" : "chg-down";
    const pStr = it.price < 20 ? it.price.toFixed(3) : Number(it.price).toLocaleString(undefined, {{ maximumFractionDigits: 2 }});
    return `<span class="tape-item"><span class="tape-name">${{it.short_name}}</span><span class="tape-val">${{pStr}}</span><span class="tape-chg ${{cls}}">${{up?'+':''}}${{Number(it.day_chg_pct||0).toFixed(2)}}%</span></span>`;
  }}).join("");
}}

// ============ 市场分类与股票切换 ============
function getSymbol(marketKey) {{
  return (PORTFOLIO.markets[marketKey] && PORTFOLIO.markets[marketKey].symbol) || "";
}}
function fmtMoney(val, marketKey) {{
  if (val == null || isNaN(val)) return "—";
  const sym = getSymbol(marketKey);
  const digits = val < 20 ? 2 : (marketKey === "US" || marketKey === "HK" ? 2 : 0);
  return sym + Number(val).toLocaleString(undefined, {{ minimumFractionDigits: digits, maximumFractionDigits: digits }});
}}
function fmtPct(val, signed=true) {{
  if (val == null || isNaN(val)) return "—";
  return (signed && val >= 0 ? "+" : "") + Number(val).toFixed(1) + "%";
}}

function renderMarketTabs() {{
  const wrap = document.getElementById("marketTabs");
  const stocks = PORTFOLIO.stocks || [];
  const counts = {{ ALL: stocks.length }};
  Object.keys(PORTFOLIO.markets).forEach(k => counts[k] = 0);
  stocks.forEach(s => counts[s.market] = (counts[s.market] || 0) + 1);

  const items = [{{ key: "ALL", label: "全部市场", flag: "🌐" }}]
    .concat(Object.entries(PORTFOLIO.markets).map(([k, m]) => ({{ key: k, label: m.label, flag: m.flag }})));

  wrap.innerHTML = items.map(it =>
    `<button type="button" class="market-pill ${{activeMarket === it.key ? 'active' : ''}}" data-mk="${{it.key}}">${{it.flag}} ${{it.label}} <span class="cnt">${{counts[it.key] || 0}}</span></button>`
  ).join("");
  wrap.querySelectorAll(".market-pill").forEach(btn => {{
    btn.addEventListener("click", () => {{
      activeMarket = btn.dataset.mk;
      renderMarketTabs();
      renderStockTabs();
    }});
  }});
}}

function renderStockTabs() {{
  const wrap = document.getElementById("stockTabs");
  const filtered = (PORTFOLIO.stocks || []).filter(s => activeMarket === "ALL" || s.market === activeMarket);
  const emptyBox = document.getElementById("emptyMarketBox");
  const stockContent = document.getElementById("stockContent");

  if (!filtered.length) {{
    wrap.innerHTML = "";
    const mk = PORTFOLIO.markets[activeMarket];
    document.getElementById("emptyMarketTitle").textContent = `${{mk ? mk.flag + ' ' + mk.label : ''}} 市场暂未收录个股`;
    document.getElementById("emptyMarketDesc").textContent = `已配置专属基准指数（${{mk ? mk.benchmarks.map(b => b.short_name).join(' / ') : ''}}），点击下方按钮提交股票名称申请审核上线。`;
    emptyBox.classList.add("show");
    stockContent.style.display = "none";
    return;
  }}
  emptyBox.classList.remove("show");
  stockContent.style.display = "block";

  if (!filtered.some(s => s.ticker === activeTicker)) {{
    activeTicker = filtered[0].ticker;
  }}
  wrap.innerHTML = filtered.map(s => {{
    const d = (BUNDLE[s.ticker] && BUNDLE[s.ticker].data) || {{}};
    const chg = (d.metrics_1y && d.metrics_1y.latest_day_chg_pct) ?? 0;
    const chgCls = chg >= 0 ? "color:var(--up);" : "color:var(--down);";
    return `<button type="button" class="stock-pill ${{s.ticker === activeTicker ? 'active' : ''}}" data-tk="${{s.ticker}}">
      <strong>${{s.ticker}}</strong><span>${{s.short_name}}</span>
      <span class="stk-chg" style="${{chgCls}}">${{chg>=0?'+':''}}${{Number(chg).toFixed(2)}}%</span>
    </button>`;
  }}).join("");

  wrap.querySelectorAll(".stock-pill").forEach(btn => {{
    btn.addEventListener("click", () => {{
      activeTicker = btn.dataset.tk;
      hoverIdx = -1;
      renderStockTabs();
      renderActiveStock();
    }});
  }});
  renderActiveStock();
}}

function setQuoteHeader(st, d, overrideRow, overrideRelText) {{
  const mk = PORTFOLIO.markets[st.market] || PORTFOLIO.markets.JP;
  const price = overrideRow ? overrideRow.c : d.latest_adj_close;
  const chgPct = overrideRow ? overrideRow.chg : ((d.metrics_1y && d.metrics_1y.latest_day_chg_pct) ?? 0);
  const up = chgPct >= 0;

  document.getElementById("qPrice").textContent = fmtMoney(price, st.market);
  const qDelta = document.getElementById("qDelta");
  qDelta.className = "q-delta " + (up ? "chg-up" : "chg-down");
  if (overrideRow) {{
    qDelta.textContent = `${{overrideRow.d}} · ${{up?'+':''}}${{Number(chgPct).toFixed(2)}}%`;
    document.getElementById("qDateHint").textContent = overrideRelText || "松开手指或移开鼠标恢复最新报价";
  }} else {{
    const absChg = (d.metrics_1y && d.metrics_1y.latest_day_chg_abs);
    qDelta.textContent = (absChg != null ? `${{absChg>=0?'+':''}}${{absChg}} ` : "") + `(${{up?'+':''}}${{Number(chgPct).toFixed(2)}}%)`;
    document.getElementById("qDateHint").textContent = `${{d.latest_date || ''}} 前复权收盘 · 手机触屏滑动或鼠标悬停可回看历史`;
  }}
}}

function renderActiveStock() {{
  const item = BUNDLE[activeTicker];
  if (!item) return;
  const st = item.meta;
  const d = item.data || {{}};
  const m1 = d.metrics_1y || {{}};
  const mk = PORTFOLIO.markets[st.market] || PORTFOLIO.markets.JP;
  const b1 = (d.benchmarks && d.benchmarks[0]) || mk.benchmarks[0];
  const b2 = (d.benchmarks && d.benchmarks[1]) || mk.benchmarks[1];

  document.getElementById("qTicker").textContent = st.ticker;
  document.getElementById("qName").textContent = st.short_name;
  document.getElementById("qMarketTag").textContent = `${{mk.flag}} ${{mk.label}} · ${{st.exchange || d.exchange_name || ''}}`;
  document.getElementById("qSectorTag").textContent = st.sector || "";
  document.getElementById("stockSummary").textContent = st.summary || "";
  setQuoteHeader(st, d, null, null);

  // 52W 区间
  const low52 = d.low_52w_adj, high52 = d.high_52w_adj, cur = d.latest_adj_close;
  document.getElementById("rLow").textContent = "52W 低 " + fmtMoney(low52, st.market);
  document.getElementById("rHigh").textContent = "52W 高 " + fmtMoney(high52, st.market);
  const pos = (low52 != null && high52 != null && high52 > low52) ? Math.min(100, Math.max(0, (cur - low52) / (high52 - low52) * 100)) : 50;
  document.getElementById("rDot").style.left = pos.toFixed(1) + "%";

  // 专属报告按钮 & 模块显示
  const is4062 = st.ticker === "4062.T";
  document.getElementById("btnPdf").style.display = is4062 ? "inline-flex" : "none";
  document.getElementById("btnXlsx").style.display = is4062 ? "inline-flex" : "none";
  document.getElementById("splitAlert").style.display = is4062 ? "block" : "none";
  document.getElementById("simulatorCard").style.display = is4062 ? "block" : "none";
  document.getElementById("deepReport4062").style.display = is4062 ? "block" : "none";
  document.getElementById("genericDetailCard").style.display = is4062 ? "none" : "block";

  // KPI 网格
  const kpiGrid = document.getElementById("kpiGrid");
  if (is4062) {{
    const mcapB = (cur || 0) * FUND_4062.implied_shares_m / 1000.0;
    const fpe = mcapB / FUND_4062.fy26_np_b;
    kpiGrid.innerHTML = `
      <div class="kpi"><div class="kpi-label">隐含总市值</div><div class="kpi-val">¥${{(mcapB/1000).toFixed(2)}}T</div><div class="kpi-sub">推算股本 ${{FUND_4062.implied_shares_m.toFixed(1)}}M 股</div></div>
      <div class="kpi"><div class="kpi-label">FY26E Forward PE</div><div class="kpi-val" style="color:var(--accent);">${{fpe.toFixed(1)}}x</div><div class="kpi-sub">指引净利润 ¥890 亿</div></div>
      <div class="kpi"><div class="kpi-label">电子分部 H1 OPM</div><div class="kpi-val" style="color:var(--up);">29.0%</div><div class="kpi-sub">营收 +52% / 营利 +96.7%</div></div>
      <div class="kpi"><div class="kpi-label">1Y 相对 ${{b1.short_name}} Alpha</div><div class="kpi-val">${{fmtPct(m1.alpha_vs_b1_pct)}}</div><div class="kpi-sub">4062: ${{fmtPct(m1.return_1y_pct)}} vs ${{fmtPct(m1.b1_return_1y_pct)}}</div></div>
    `;
    updateSim(mcapB);
  }} else {{
    kpiGrid.innerHTML = `
      <div class="kpi"><div class="kpi-label">1Y 累计收益</div><div class="kpi-val">${{fmtPct(m1.return_1y_pct)}}</div><div class="kpi-sub">近 ${{m1.window_days || 252}} 交易日</div></div>
      <div class="kpi"><div class="kpi-label">1Y 相对 ${{b1.short_name}} Alpha</div><div class="kpi-val">${{fmtPct(m1.alpha_vs_b1_pct)}}</div><div class="kpi-sub">基准: ${{fmtPct(m1.b1_return_1y_pct)}}</div></div>
      <div class="kpi"><div class="kpi-label">Beta (vs ${{b1.short_name}})</div><div class="kpi-val">${{m1.beta_vs_b1 ?? '—'}}</div><div class="kpi-sub">与 ${{b2.short_name}} 相关: ${{m1.corr_vs_b2 ?? '—'}}</div></div>
      <div class="kpi"><div class="kpi-label">1Y 最大回撤</div><div class="kpi-val" style="color:var(--down);">${{fmtPct(m1.max_drawdown_1y_pct)}}</div><div class="kpi-sub">波动率: ${{fmtPct(m1.volatility_1y_pct, false)}}</div></div>
    `;
  }}

  // 量化风控指标条（详细模式）
  document.getElementById("quantGrid").innerHTML = `
    <div class="q-tile"><div class="q-label">1Y 累计收益</div><div class="q-val">${{fmtPct(m1.return_1y_pct)}}</div><div class="q-sub">${{st.ticker}}</div></div>
    <div class="q-tile"><div class="q-label">${{b1.short_name}} (1Y)</div><div class="q-val">${{fmtPct(m1.b1_return_1y_pct)}}</div><div class="q-sub">Alpha: ${{fmtPct(m1.alpha_vs_b1_pct)}}</div></div>
    <div class="q-tile"><div class="q-label">${{b2.short_name}} (1Y)</div><div class="q-val">${{fmtPct(m1.b2_return_1y_pct)}}</div><div class="q-sub">Alpha: ${{fmtPct(m1.alpha_vs_b2_pct)}}</div></div>
    <div class="q-tile"><div class="q-label">Beta (vs ${{b1.short_name}})</div><div class="q-val">${{m1.beta_vs_b1 ?? '—'}}</div><div class="q-sub">相关性: ${{m1.corr_vs_b2 ?? '—'}}</div></div>
    <div class="q-tile"><div class="q-label">1Y 最大回撤</div><div class="q-val" style="color:var(--down);">${{fmtPct(m1.max_drawdown_1y_pct)}}</div><div class="q-sub">Max Drawdown</div></div>
    <div class="q-tile"><div class="q-label">年化波动率</div><div class="q-val">${{fmtPct(m1.volatility_1y_pct, false)}}</div><div class="q-sub">MA20: ${{fmtMoney(m1.latest_ma20, st.market)}}</div></div>
  `;

  renderChart();
}}

// ============ 高清 Canvas 交互主图（支持桌面悬停 & 手机触屏滑动） ============
const canvas = document.getElementById("marketChart");
const tooltip = document.getElementById("chartTooltip");
const legendEl = document.getElementById("chartLegend");
const maControls = document.getElementById("maControls");

function getCSS(name) {{
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}}
function getActiveBundle() {{
  return BUNDLE[activeTicker] || null;
}}
function getSlicedSeries() {{
  const ab = getActiveBundle();
  const all = (ab && ab.data && ab.data.series) || [];
  if (!all.length) return [];
  return chartRange >= all.length ? all : all.slice(all.length - chartRange);
}}

function renderChart() {{
  const ab = getActiveBundle();
  if (!ab) return;
  const st = ab.meta;
  const d = ab.data || {{}};
  const rows = getSlicedSeries();
  const rect = canvas.parentElement.getBoundingClientRect();
  if (rect.width < 10) return;

  const dpr = window.devicePixelRatio || 1;
  const W = Math.floor(rect.width);
  const H = Math.floor(rect.height);
  canvas.width = W * dpr;
  canvas.height = H * dpr;
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, W, H);

  const cText = getCSS("--text-muted");
  const cGrid = getCSS("--grid");
  const cUp = getCSS("--up");
  const cDown = getCSS("--down");
  const cStock = getCSS("--line-stock");
  const cB1 = getCSS("--line-b1");
  const cB2 = getCSS("--line-b2");
  const cAccent = getCSS("--accent");

  if (rows.length < 2) {{
    ctx.fillStyle = cText;
    ctx.font = "13px sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("暂无日线数据（请联网运行数据抓取脚本）", W / 2, H / 2);
    return;
  }}

  const isMobile = W < 520;
  const padL = isMobile ? 48 : 58;
  const padR = 12, padT = 18, padB = 24;
  const plotW = W - padL - padR;
  const volH = chartMode === "price" ? (isMobile ? 42 : 54) : 0;
  const gap = chartMode === "price" ? 8 : 0;
  const plotH = H - padT - padB - volH - gap;
  const xOf = i => padL + (i / (rows.length - 1)) * plotW;

  const b1Name = ((d.benchmarks && d.benchmarks[0]) || {{ short_name: "基准1" }}).short_name;
  const b2Name = ((d.benchmarks && d.benchmarks[1]) || {{ short_name: "基准2" }}).short_name;

  // 拆股竖线
  (d.splits || []).forEach(sp => {{
    const idx = rows.findIndex(r => r.d >= sp.date);
    if (idx > 0 && idx < rows.length - 1) {{
      const sx = xOf(idx);
      ctx.save();
      ctx.strokeStyle = cAccent;
      ctx.setLineDash([3, 3]);
      ctx.beginPath(); ctx.moveTo(sx, padT); ctx.lineTo(sx, padT + plotH); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = cAccent;
      ctx.font = "bold 9.5px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("拆 " + sp.ratio, sx, padT - 5);
      ctx.restore();
    }}
  }});

  if (chartMode === "relative") {{
    maControls.style.display = "none";
    const bs = rows[0].c;
    const bb1 = rows.find(r => r.b1 != null)?.b1 ?? null;
    const bb2 = rows.find(r => r.b2 != null)?.b2 ?? null;
    const sRel = rows.map(r => (r.c / bs - 1) * 100);
    const b1Rel = rows.map(r => (bb1 && r.b1 != null) ? (r.b1 / bb1 - 1) * 100 : null);
    const b2Rel = rows.map(r => (bb2 && r.b2 != null) ? (r.b2 / bb2 - 1) * 100 : null);

    let vals = [...sRel, 0];
    b1Rel.forEach(v => {{ if (v != null) vals.push(v); }});
    b2Rel.forEach(v => {{ if (v != null) vals.push(v); }});
    let minV = Math.min(...vals), maxV = Math.max(...vals);
    const pad = Math.max((maxV - minV) * 0.08, 2);
    minV -= pad; maxV += pad;
    const yOf = v => padT + (1 - (v - minV) / (maxV - minV)) * plotH;

    ctx.font = "10px sans-serif";
    ctx.textAlign = "right";
    for (let k = 0; k <= 4; k++) {{
      const gv = minV + (maxV - minV) * k / 4;
      const gy = yOf(gv);
      ctx.strokeStyle = cGrid; ctx.setLineDash([3, 3]);
      ctx.beginPath(); ctx.moveTo(padL, gy); ctx.lineTo(W - padR, gy); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = cText;
      ctx.fillText((gv >= 0 ? "+" : "") + gv.toFixed(0) + "%", padL - 6, gy + 3.5);
    }}
    const y0 = yOf(0);
    ctx.strokeStyle = cB1; ctx.lineWidth = 0.8;
    ctx.beginPath(); ctx.moveTo(padL, y0); ctx.lineTo(W - padR, y0); ctx.stroke();

    const drawLine = (arr, color, width, dash=[]) => {{
      ctx.save(); ctx.strokeStyle = color; ctx.lineWidth = width; ctx.setLineDash(dash);
      ctx.beginPath(); let ok = false;
      arr.forEach((v, i) => {{ if (v == null) return; if (!ok) {{ ctx.moveTo(xOf(i), yOf(v)); ok = true; }} else ctx.lineTo(xOf(i), yOf(v)); }});
      ctx.stroke(); ctx.restore();
    }};
    drawLine(b1Rel, cB1, 1.5, [5, 3]);
    drawLine(b2Rel, cB2, 1.7);
    drawLine(sRel, cStock, 2.3);

    const ls = sRel[sRel.length - 1];
    const lb1 = b1Rel.filter(v => v != null).slice(-1)[0];
    const lb2 = b2Rel.filter(v => v != null).slice(-1)[0];
    legendEl.innerHTML =
      `<span><span class="swatch" style="background:${{cStock}};height:3.5px;"></span> <strong>${{st.ticker}}</strong>: <strong style="color:${{ls>=0?'var(--up)':'var(--down)'}};">${{ls>=0?'+':''}}${{ls.toFixed(1)}}%</strong></span>` +
      (lb1 != null ? `<span><span class="swatch" style="background:${{cB1}};"></span> ${{b1Name}}: <strong>${{lb1>=0?'+':''}}${{lb1.toFixed(1)}}%</strong></span>` : "") +
      (lb2 != null ? `<span><span class="swatch" style="background:${{cB2}};"></span> ${{b2Name}}: <strong>${{lb2>=0?'+':''}}${{lb2.toFixed(1)}}%</strong></span>` : "") +
      (lb1 != null ? `<span>区间 Alpha: <strong style="color:${{(ls-lb1)>=0?'var(--up)':'var(--down)'}};">${{(ls-lb1)>=0?'+':''}}${{(ls-lb1).toFixed(1)}}%</strong></span>` : "");

    if (hoverIdx >= 0 && hoverIdx < rows.length) {{
      const hx = xOf(hoverIdx), hy = yOf(sRel[hoverIdx]);
      const r = rows[hoverIdx];
      const vS = sRel[hoverIdx], v1 = b1Rel[hoverIdx], v2 = b2Rel[hoverIdx];
      ctx.strokeStyle = cText; ctx.setLineDash([3, 3]); ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(hx, padT); ctx.lineTo(hx, padT + plotH); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = cStock; ctx.beginPath(); ctx.arc(hx, hy, 4.5, 0, Math.PI * 2); ctx.fill();

      const relText = `区间 ${{vS>=0?'+':''}}${{vS.toFixed(1)}}%` + (v1 != null ? ` ｜ ${{b1Name}} ${{v1>=0?'+':''}}${{v1.toFixed(1)}}%` : "") + (v2 != null ? ` ｜ ${{b2Name}} ${{v2>=0?'+':''}}${{v2.toFixed(1)}}%` : "");
      setQuoteHeader(st, d, r, relText);

      if (!isMobile) {{
        tooltip.style.display = "block";
        tooltip.innerHTML =
          `<div class="tt-date">${{r.d}}</div>` +
          `<div class="tt-row"><span>${{st.ticker}}:</span><strong>${{fmtMoney(r.c, st.market)}} (${{r.chg>=0?'+':''}}${{r.chg.toFixed(2)}}%)</strong></div>` +
          `<div class="tt-row"><span>区间累计:</span><strong style="color:#0ECB81;">${{vS>=0?'+':''}}${{vS.toFixed(1)}}%</strong></div>` +
          (v1 != null ? `<div class="tt-row"><span>${{b1Name}}:</span><span>${{v1>=0?'+':''}}${{v1.toFixed(1)}}%</span></div>` : "") +
          (v2 != null ? `<div class="tt-row"><span>${{b2Name}}:</span><span style="color:#F0B90B;">${{v2>=0?'+':''}}${{v2.toFixed(1)}}%</span></div>` : "");
        const tw = tooltip.offsetWidth || 200;
        tooltip.style.left = (hx + 14 + tw > W ? Math.max(8, hx - tw - 14) : hx + 14) + "px";
        tooltip.style.top = Math.max(8, hy - 36) + "px";
      }} else {{
        tooltip.style.display = "none";
      }}
    }}
  }} else {{
    maControls.style.display = "inline-flex";
    const s20 = document.getElementById("chkMa20").checked;
    const s60 = document.getElementById("chkMa60").checked;
    const s200 = document.getElementById("chkMa200").checked;
    let vals = rows.map(r => r.c);
    if (s20) rows.forEach(r => {{ if (r.m20 != null) vals.push(r.m20); }});
    if (s60) rows.forEach(r => {{ if (r.m60 != null) vals.push(r.m60); }});
    if (s200) rows.forEach(r => {{ if (r.m200 != null) vals.push(r.m200); }});
    let minV = Math.min(...vals), maxV = Math.max(...vals);
    const pad = Math.max((maxV - minV) * 0.08, 1);
    minV -= pad; maxV += pad;
    const yOf = v => padT + (1 - (v - minV) / (maxV - minV)) * plotH;

    ctx.font = "10px sans-serif"; ctx.textAlign = "right";
    for (let k = 0; k <= 4; k++) {{
      const gv = minV + (maxV - minV) * k / 4;
      const gy = yOf(gv);
      ctx.strokeStyle = cGrid; ctx.setLineDash([3, 3]);
      ctx.beginPath(); ctx.moveTo(padL, gy); ctx.lineTo(W - padR, gy); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = cText;
      ctx.fillText(fmtMoney(gv, st.market), padL - 6, gy + 3.5);
    }}

    // 渐变填充
    ctx.beginPath(); ctx.moveTo(xOf(0), padT + plotH);
    rows.forEach((r, i) => ctx.lineTo(xOf(i), yOf(r.c)));
    ctx.lineTo(xOf(rows.length - 1), padT + plotH); ctx.closePath();
    const grad = ctx.createLinearGradient(0, padT, 0, padT + plotH);
    grad.addColorStop(0, getCSS("--up-soft"));
    grad.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = grad; ctx.fill();

    const drawMA = (key, color, w) => {{
      ctx.strokeStyle = color; ctx.lineWidth = w; ctx.beginPath(); let ok = false;
      rows.forEach((r, i) => {{ const v = r[key]; if (v == null) return; if (!ok) {{ ctx.moveTo(xOf(i), yOf(v)); ok = true; }} else ctx.lineTo(xOf(i), yOf(v)); }});
      ctx.stroke();
    }};
    if (s200) drawMA("m200", "#A78BFA", 1.3);
    if (s60) drawMA("m60", "#38BDF8", 1.3);
    if (s20) drawMA("m20", "#F0B90B", 1.3);
    drawMA("c", cStock, 2.2);

    // 成交量副图
    const volTop = padT + plotH + gap;
    const maxV2 = Math.max(...rows.map(r => r.v || 0), 1);
    const barW = Math.max(1.2, (plotW / rows.length) * 0.7);
    rows.forEach((r, i) => {{
      const bh = ((r.v || 0) / maxV2) * volH;
      ctx.fillStyle = r.chg >= 0 ? cUp : cDown;
      ctx.globalAlpha = 0.45;
      ctx.fillRect(xOf(i) - barW / 2, volTop + volH - bh, barW, bh);
    }});
    ctx.globalAlpha = 1;

    const last = rows[rows.length - 1];
    legendEl.innerHTML =
      `<span><span class="swatch" style="background:${{cStock}};"></span> 收盘: <strong>${{fmtMoney(last.c, st.market)}}</strong></span>` +
      (last.m20 ? `<span><span class="swatch" style="background:#F0B90B;"></span> MA20: ${{fmtMoney(last.m20, st.market)}}</span>` : "") +
      (last.m60 ? `<span><span class="swatch" style="background:#38BDF8;"></span> MA60: ${{fmtMoney(last.m60, st.market)}}</span>` : "") +
      (last.m200 ? `<span><span class="swatch" style="background:#A78BFA;"></span> MA200: ${{fmtMoney(last.m200, st.market)}}</span>` : "") +
      `<span>成交量: ${{(last.v/1e6).toFixed(2)}}M</span>`;

    if (hoverIdx >= 0 && hoverIdx < rows.length) {{
      const hx = xOf(hoverIdx), hy = yOf(rows[hoverIdx].c), r = rows[hoverIdx];
      ctx.strokeStyle = cText; ctx.setLineDash([3, 3]); ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(hx, padT); ctx.lineTo(hx, H - padB); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = cAccent; ctx.beginPath(); ctx.arc(hx, hy, 4.5, 0, Math.PI * 2); ctx.fill();
      setQuoteHeader(st, d, r, `成交量 ${{(r.v/1e6).toFixed(2)}}M 股` + (r.m20 ? ` ｜ MA20 ${{fmtMoney(r.m20, st.market)}}` : ""));

      if (!isMobile) {{
        tooltip.style.display = "block";
        tooltip.innerHTML =
          `<div class="tt-date">${{r.d}}</div>` +
          `<div class="tt-row"><span>前复权收盘:</span><strong>${{fmtMoney(r.c, st.market)}}</strong></div>` +
          `<div class="tt-row"><span>日涨跌幅:</span><span>${{r.chg>=0?'+':''}}${{r.chg.toFixed(2)}}%</span></div>` +
          (r.m20 ? `<div class="tt-row"><span>MA20 / MA60:</span><span>${{fmtMoney(r.m20, st.market)}} / ${{r.m60?fmtMoney(r.m60, st.market):'—'}}</span></div>` : "") +
          `<div class="tt-row"><span>成交量:</span><span>${{(r.v/1e6).toFixed(2)}}M 股</span></div>`;
        const tw = tooltip.offsetWidth || 200;
        tooltip.style.left = (hx + 14 + tw > W ? Math.max(8, hx - tw - 14) : hx + 14) + "px";
        tooltip.style.top = Math.max(8, hy - 36) + "px";
      }} else {{
        tooltip.style.display = "none";
      }}
    }}
  }}

  ctx.fillStyle = cText; ctx.font = "10px sans-serif";
  ctx.textAlign = "left"; ctx.fillText(rows[0].d, padL, H - 7);
  ctx.textAlign = "center"; ctx.fillText(rows[Math.floor(rows.length / 2)].d, padL + plotW / 2, H - 7);
  ctx.textAlign = "right"; ctx.fillText(rows[rows.length - 1].d, W - padR, H - 7);
}}

function handlePointer(clientX) {{
  const rows = getSlicedSeries();
  if (rows.length < 2) return;
  const rect = canvas.getBoundingClientRect();
  const isMobile = rect.width < 520;
  const padL = isMobile ? 48 : 58, padR = 12;
  const frac = Math.min(1, Math.max(0, (clientX - rect.left - padL) / (rect.width - padL - padR)));
  hoverIdx = Math.round(frac * (rows.length - 1));
  renderChart();
}}
function clearPointer() {{
  hoverIdx = -1;
  tooltip.style.display = "none";
  const ab = getActiveBundle();
  if (ab) setQuoteHeader(ab.meta, ab.data || {{}}, null, null);
  renderChart();
}}
canvas.addEventListener("mousemove", e => handlePointer(e.clientX));
canvas.addEventListener("mouseleave", clearPointer);
canvas.addEventListener("touchstart", e => {{ if (e.touches[0]) handlePointer(e.touches[0].clientX); }}, {{ passive: true }});
canvas.addEventListener("touchmove", e => {{ if (e.touches[0]) handlePointer(e.touches[0].clientX); }}, {{ passive: true }});
canvas.addEventListener("touchend", clearPointer);

document.querySelectorAll("#chartModeGroup .seg-btn").forEach(btn => btn.addEventListener("click", () => {{
  document.querySelectorAll("#chartModeGroup .seg-btn").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  chartMode = btn.dataset.cmode;
  clearPointer();
}}));
document.querySelectorAll("#rangeGroup .seg-btn").forEach(btn => btn.addEventListener("click", () => {{
  document.querySelectorAll("#rangeGroup .seg-btn").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  chartRange = parseInt(btn.dataset.range, 10);
  clearPointer();
}}));
["chkMa20", "chkMa60", "chkMa200"].forEach(id => document.getElementById(id).addEventListener("change", renderChart));
window.addEventListener("resize", renderChart);

// ============ 4062.T 模拟器 ============
const npSlider = document.getElementById("npSlider");
const peSlider = document.getElementById("peSlider");
const deprSlider = document.getElementById("deprSlider");
let last4062McapB = {first_4062_mcap_b:.4f};

function updateSim(mcapOverride) {{
  if (typeof mcapOverride === "number" && mcapOverride > 0) last4062McapB = mcapOverride;
  const baseNp = parseFloat(npSlider.value);
  const pe = parseFloat(peSlider.value);
  const depr = parseFloat(deprSlider.value);
  const adjNp = Math.max(100, baseNp - depr * 0.7);
  const mcapT = (adjNp / 10.0) * pe / 1000.0;
  const targetP = (mcapT * 1000000.0) / FUND_4062.implied_shares_m;
  const chg = (mcapT * 1000.0 / last4062McapB - 1.0) * 100.0;
  const adjOpm = ((FUND_4062.fy26_op_100m - depr) / FUND_4062.fy26_rev_100m) * 100.0;

  document.getElementById("npDisplay").textContent = baseNp.toFixed(0) + " 亿";
  document.getElementById("peDisplay").textContent = pe.toFixed(0) + "x";
  document.getElementById("deprDisplay").textContent = "+" + depr.toFixed(0) + " 亿";
  document.getElementById("mcapOut").textContent = "¥" + mcapT.toFixed(2) + "T";
  document.getElementById("priceOut").textContent = "¥" + Math.round(targetP).toLocaleString();
  const ce = document.getElementById("chgOut");
  ce.textContent = (chg >= 0 ? "+" : "") + chg.toFixed(1) + "%";
  ce.style.color = chg >= 0 ? "var(--up)" : "var(--down)";
  const oe = document.getElementById("opmOut");
  oe.textContent = adjOpm.toFixed(1) + "%";
  oe.style.color = adjOpm < 16 ? "var(--down)" : (adjOpm < 20 ? "var(--accent)" : "var(--up)");

  const ab = document.getElementById("adviceBox");
  const at = document.getElementById("adviceText");
  const bd = document.getElementById("adviceBadge");
  if (pe < 30) {{
    ab.style.background = "var(--up-soft)";
    at.textContent = "低估值防御区间（<30x），安全边际与赔率较高";
    bd.className = "tag tag-up"; bd.textContent = "左侧关注";
  }} else if (pe <= 39) {{
    ab.style.background = "var(--blue-soft)";
    at.textContent = "中性成长区间（30x–39x），关注季度业绩兑现";
    bd.className = "tag tag-blue"; bd.textContent = "合理跟踪";
  }} else {{
    ab.style.background = "var(--accent-soft)";
    at.textContent = "高情绪溢价区间（40x+），留意回撤与折旧压力";
    bd.className = "tag tag-accent"; bd.textContent = "审慎止盈";
  }}
}}
npSlider.addEventListener("input", () => updateSim());
peSlider.addEventListener("input", () => updateSim());
deprSlider.addEventListener("input", () => updateSim());

// ============ 「+ 拓展股票」审核申请弹窗 ============
const modalMask = document.getElementById("addModalMask");
const reqMarket = document.getElementById("reqMarket");
const reqHint = document.getElementById("reqHint");
function updateReqHint() {{
  const mk = PORTFOLIO.markets[reqMarket.value];
  reqHint.textContent = mk ? mk.suffix_hint : "";
}}
function openAddModal(presetMarket) {{
  if (presetMarket && PORTFOLIO.markets[presetMarket]) reqMarket.value = presetMarket;
  updateReqHint();
  modalMask.classList.add("open");
}}
document.getElementById("openAddModalBtn").addEventListener("click", () => openAddModal(activeMarket === "ALL" ? "US" : activeMarket));
document.getElementById("emptyAddBtn").addEventListener("click", () => openAddModal(activeMarket === "ALL" ? "US" : activeMarket));
document.getElementById("closeAddModalBtn").addEventListener("click", () => modalMask.classList.remove("open"));
modalMask.addEventListener("click", e => {{ if (e.target === modalMask) modalMask.classList.remove("open"); }});
reqMarket.addEventListener("change", updateReqHint);

document.getElementById("addStockForm").addEventListener("submit", e => {{
  e.preventDefault();
  const mk = reqMarket.value;
  const name = document.getElementById("reqName").value.trim();
  const ticker = document.getElementById("reqTicker").value.trim().toUpperCase();
  const note = document.getElementById("reqNote").value.trim();
  if (!name) return;

  const title = `[ADD-STOCK] ${{mk}} | ${{ticker || 'AUTO'}} | ${{name}}`;
  const body = [
    "### 新增股票跟踪申请",
    `- 市场: ${{mk}}`,
    `- 名称: ${{name}}`,
    `- 代码: ${{ticker || '自动匹配'}}`,
    note ? `- 备注: ${{note}}` : "- 备注: 无",
    "",
    "> 管理员（@wolassaaa）审核通过后：贴上 `approved` 标签或回复 `/approve`，系统将自动抓取行情并上线看板。"
  ].join("\\n");
  const url = `${{REPO_URL}}/issues/new?labels=stock-request&title=${{encodeURIComponent(title)}}&body=${{encodeURIComponent(body)}}`;
  window.open(url, "_blank", "noopener");
  modalMask.classList.remove("open");
}});

// ============ 初始化 ============
try {{
  const st = localStorage.getItem("eq_theme");
  if (st === "light" || st === "dark") setTheme(st);
  const sm = localStorage.getItem("eq_mode");
  if (sm === "detailed" || sm === "simple") setMode(sm);
}} catch (e) {{}}
renderTickerTape();
renderMarketTabs();
renderStockTabs();
updateReqHint();
</script>
</body>
</html>
"""
    DASHBOARD_PATH.write_text(page, encoding="utf-8")
    INDEX_HTML_PATH.write_text(page, encoding="utf-8")
    print(f"[OK] 已生成现代金融终端看板: {DASHBOARD_PATH} 与 {INDEX_HTML_PATH} ({len(page)} 字节)")


if __name__ == "__main__":
    main()
