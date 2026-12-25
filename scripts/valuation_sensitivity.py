# -*- coding: utf-8 -*-
"""生成 4062.T（イビデン）Excel 估值与 Capex 折旧敏感性模型（含真实动态公式）。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "output"
FUNDAMENTALS_PATH = DATA_DIR / "fundamentals.json"
META_JSON_PATH = DATA_DIR / "market_meta.json"
XLSX_PATH = OUTPUT_DIR / "4062_valuation_model.xlsx"

# 配色风格（与 PDF 报告一致：深海蓝 + 科技蓝 + 琥珀金）
NAVY = "0F2942"
BLUE = "1E6091"
LIGHT_BG = "F8FAFC"
HIGHLIGHT_BLUE = "EFF6FF"
AMBER_BG = "FFFBEB"
GREEN_BG = "DCFCE7"
RED_BG = "FEE2E2"
BORDER_COLOR = "CBD5E1"

THIN_SIDE = Side(style="thin", color=BORDER_COLOR)
BORDER_ALL = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)

FONT_FAMILY = "Microsoft YaHei"


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def style_header_row(ws, row_idx: int, col_count: int, bg_color: str = NAVY) -> None:
    fill = PatternFill("solid", fgColor=bg_color)
    font = Font(name=FONT_FAMILY, size=10, bold=True, color="FFFFFF")
    align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row_idx].height = 24
    for col in range(1, col_count + 1):
        cell = ws.cell(row=row_idx, column=col)
        cell.fill = fill
        cell.font = font
        cell.alignment = align
        cell.border = BORDER_ALL


def style_title(ws, row_idx: int, text: str, end_col: int) -> None:
    ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=end_col)
    cell = ws.cell(row=row_idx, column=1, value=text)
    cell.font = Font(name=FONT_FAMILY, size=13, bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor=NAVY)
    cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[row_idx].height = 28


def style_section(ws, row_idx: int, text: str, end_col: int) -> None:
    ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=end_col)
    cell = ws.cell(row=row_idx, column=1, value=text)
    cell.font = Font(name=FONT_FAMILY, size=10.5, bold=True, color=NAVY)
    cell.fill = PatternFill("solid", fgColor="E2E8F0")
    cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[row_idx].height = 21


def build_overview_sheet(wb: Workbook, fund: dict[str, Any], meta: dict[str, Any]) -> None:
    ws = wb.active
    ws.title = "核心财务与指引"
    ws.views.sheetView[0].showGridLines = True

    style_title(ws, 1, "4062.T イビデン (Ibiden) · 核心财务、分部与 Capex 计划台账", 6)
    ws.merge_cells("A2:F2")
    note = ws.cell(
        row=2,
        column=1,
        value=(
            f"数据来源：{meta.get('source')} | 最新日期：{meta.get('latest_date')} | "
            f"参考/最新价：¥{meta.get('latest_adj_close')} | 财报单位：十亿日元（JPY Billion）"
        ),
    )
    note.font = Font(name=FONT_FAMILY, size=9, italic=True, color="475569")
    note.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 19

    # 1. 市场参数基准
    style_section(ws, 4, "一、市场参数与拆股提示", 6)
    headers_m = ["参数项", "数值", "单位", "说明 / 口径来源", "", ""]
    ws.append(headers_m)
    ws.merge_cells("D5:F5")
    style_header_row(ws, 5, 6, bg_color=BLUE)

    ref = fund["market_reference"]
    current_price = float(meta.get("latest_adj_close") or ref["reference_price_jpy"])
    implied_shares_m = float(ref["implied_shares_million"])
    current_mcap_b = round(current_price * implied_shares_m / 1000.0, 2)

    market_rows = [
        ("最新/参考股价", current_price, "JPY", f"来源: {meta.get('source')} ({meta.get('latest_date')})"),
        ("推算总股本", implied_shares_m, "百万股", ref["shares_note"]),
        ("隐含总市值", "=B6*B7/1000", "十亿日元", "公式自动计算：股价 × 推算总股本 ÷ 1000"),
        ("FY2026E 净利润指引", fund["financials"]["fy2026_guidance"]["net_profit"], "十亿日元", "上调后全年指引"),
        ("FY2026E 动态 PE", "=B8/B9", "倍 (x)", "公式自动计算：隐含总市值 ÷ FY2026E 净利润指引"),
    ]
    for idx, (k, v, u, desc) in enumerate(market_rows, start=6):
        ws.cell(row=idx, column=1, value=k).font = Font(name=FONT_FAMILY, size=9.5, bold=True)
        c_val = ws.cell(row=idx, column=2, value=v)
        c_val.font = Font(name=FONT_FAMILY, size=9.5, bold=(idx in (8, 10)), color=NAVY)
        c_val.alignment = Alignment(horizontal="right", vertical="center")
        if idx in (6, 8, 9):
            c_val.number_format = "#,##0.0"
        elif idx == 7:
            c_val.number_format = "#,##0.000"
        elif idx == 10:
            c_val.number_format = "0.0\"x\""
        ws.cell(row=idx, column=3, value=u).alignment = Alignment(horizontal="center", vertical="center")
        ws.merge_cells(start_row=idx, start_column=4, end_row=idx, end_column=6)
        c_desc = ws.cell(row=idx, column=4, value=desc)
        c_desc.font = Font(name=FONT_FAMILY, size=8.8, color="475569")
        for c in range(1, 7):
            ws.cell(row=idx, column=c).border = BORDER_ALL
            if idx % 2 == 1:
                ws.cell(row=idx, column=c).fill = PatternFill("solid", fgColor=LIGHT_BG)
        ws.row_dimensions[idx].height = 19

    # 2. 合并财务与指引
    style_section(ws, 12, "二、合并财务实绩、FY2026E 指引与 FY2030 目标（十亿日元）", 6)
    headers_f = ["期间", "合并营收", "营业利润", "OPM", "归母净利润", "核心备注"]
    for col, h in enumerate(headers_f, start=1):
        ws.cell(row=13, column=col, value=h)
    style_header_row(ws, 13, 6, bg_color=NAVY)

    fins = fund["financials"]
    fin_rows = [
        (fins["fy2025_actual"]["label"], fins["fy2025_actual"]["revenue"], fins["fy2025_actual"]["operating_profit"], None, "YoY 营收 +12.7% / 营利 +30.3%"),
        (fins["fy2026_h1_actual"]["label"], fins["fy2026_h1_actual"]["revenue"], fins["fy2026_h1_actual"]["operating_profit"], fins["fy2026_h1_actual"]["net_profit"], "OCF ¥193.2B（含客户预付款）"),
        (fins["fy2026_guidance"]["label"], fins["fy2026_guidance"]["revenue"], fins["fy2026_guidance"]["operating_profit"], fins["fy2026_guidance"]["net_profit"], "全年分红预测 ¥20（拆股后）"),
        (fins["fy2030_target"]["label"], fins["fy2030_target"]["revenue"], fins["fy2030_target"]["operating_profit"], None, "中期经营框架目标"),
    ]
    for i, (lbl, rev, op, np_val, remark) in enumerate(fin_rows, start=14):
        ws.cell(row=i, column=1, value=lbl).font = Font(name=FONT_FAMILY, size=9.2, bold=True)
        c_rev = ws.cell(row=i, column=2, value=rev)
        c_op = ws.cell(row=i, column=3, value=op)
        c_opm = ws.cell(row=i, column=4, value=f"=C{i}/B{i}")
        c_np = ws.cell(row=i, column=5, value=np_val if np_val is not None else "—")
        c_rmk = ws.cell(row=i, column=6, value=remark)
        c_rev.number_format = "#,##0.0"
        c_op.number_format = "#,##0.0"
        c_opm.number_format = "0.0%"
        if isinstance(np_val, (int, float)):
            c_np.number_format = "#,##0.0"
        else:
            c_np.alignment = Alignment(horizontal="center")
        c_rmk.font = Font(name=FONT_FAMILY, size=8.6, color="475569")
        for c in range(1, 7):
            cell = ws.cell(row=i, column=c)
            cell.border = BORDER_ALL
            if i == 16:
                cell.fill = PatternFill("solid", fgColor=HIGHLIGHT_BLUE)
            elif i % 2 == 1:
                cell.fill = PatternFill("solid", fgColor=LIGHT_BG)
        ws.row_dimensions[i].height = 20

    # 3. FY2026 H1 业务分部
    style_section(ws, 19, "三、FY2026 H1 业务分部结构（十亿日元）", 6)
    headers_s = ["业务分部", "H1 营收", "营收占比", "H1 营业利润", "分部 OPM", "业务说明"]
    for col, h in enumerate(headers_s, start=1):
        ws.cell(row=20, column=col, value=h)
    style_header_row(ws, 20, 6, bg_color=BLUE)

    for i, seg in enumerate(fund["segments_fy2026_h1"], start=21):
        ws.cell(row=i, column=1, value=seg["name"]).font = Font(name=FONT_FAMILY, size=9.2, bold=True)
        c_rev = ws.cell(row=i, column=2, value=seg["revenue"])
        c_rev.number_format = "#,##0.0"
        c_share = ws.cell(row=i, column=3, value=f"=B{i}/$B$15")
        c_share.number_format = "0.0%"
        op_val = seg["operating_profit"]
        c_op = ws.cell(row=i, column=4, value=op_val if op_val is not None else "—")
        if op_val is not None:
            c_op.number_format = "#,##0.0"
            c_opm = ws.cell(row=i, column=5, value=f"=D{i}/B{i}")
            c_opm.number_format = "0.0%"
        else:
            c_op.alignment = Alignment(horizontal="center")
            c_opm = ws.cell(row=i, column=5, value="—")
            c_opm.alignment = Alignment(horizontal="center")
        c_note = ws.cell(row=i, column=6, value=seg["note"])
        c_note.font = Font(name=FONT_FAMILY, size=8.5, color="475569")
        for c in range(1, 7):
            ws.cell(row=i, column=c).border = BORDER_ALL
            if i == 21:
                ws.cell(row=i, column=c).fill = PatternFill("solid", fgColor=AMBER_BG)
        ws.row_dimensions[i].height = 20

    # 4. Capex 规划
    style_section(ws, 25, "四、资本开支（Capex）规划（十亿日元）", 6)
    headers_c = ["期间", "计划投资额", "口径", "核心里程碑", "", ""]
    for col, h in enumerate(headers_c, start=1):
        ws.cell(row=26, column=col, value=h)
    ws.merge_cells("D26:F26")
    style_header_row(ws, 26, 6, bg_color=NAVY)

    for i, cx in enumerate(fund["capex_plan"], start=27):
        ws.cell(row=i, column=1, value=cx["period"]).font = Font(name=FONT_FAMILY, size=9.2, bold=True)
        c_amt = ws.cell(row=i, column=2, value=cx["amount"])
        c_amt.number_format = "#,##0.0"
        ws.cell(row=i, column=3, value=cx["scope"]).alignment = Alignment(horizontal="center")
        ws.merge_cells(start_row=i, start_column=4, end_row=i, end_column=6)
        ws.cell(row=i, column=4, value=cx["milestone"]).font = Font(name=FONT_FAMILY, size=8.8, color="334155")
        for c in range(1, 7):
            ws.cell(row=i, column=c).border = BORDER_ALL
            if i % 2 == 0:
                ws.cell(row=i, column=c).fill = PatternFill("solid", fgColor=LIGHT_BG)
        ws.row_dimensions[i].height = 20

    widths = [26, 15, 13, 15, 15, 42]
    for col_i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col_i)].width = w

    return current_mcap_b


def build_pe_sheet(wb: Workbook, fund: dict[str, Any]) -> None:
    ws = wb.create_sheet(title="PE估值敏感性矩阵")
    ws.views.sheetView[0].showGridLines = True
    scenarios = fund["valuation_scenarios"]["net_profit_scenarios_billion_jpy"]
    pe_list = fund["valuation_scenarios"]["pe_multiples"]

    style_title(ws, 1, "4062.T 估值敏感性矩阵（全部采用动态 Excel 公式，引用「核心财务与指引」）", 6)
    ws.merge_cells("A2:F2")
    ws.cell(
        row=2,
        column=1,
        value="当前总市值引用 '核心财务与指引'!B8，推算总股本引用 '核心财务与指引'!B7；修改首页股价或股本即可全表自动重算。",
    ).font = Font(name=FONT_FAMILY, size=9, italic=True, color="475569")
    ws.row_dimensions[2].height = 19

    # 表 1：合理总市值（万亿日元）
    style_section(ws, 4, "一、合理总市值敏感性矩阵（单位：万亿日元 = 净利润(十亿) × PE ÷ 1000）", 6)
    ws.cell(row=5, column=1, value="净利润情景（十亿日元） \\ PE")
    for idx, pe in enumerate(pe_list, start=2):
        ws.cell(row=5, column=idx, value=pe).number_format = "0\"x\""
    style_header_row(ws, 5, 6, bg_color=NAVY)

    for r_offset, sc in enumerate(scenarios):
        r = 6 + r_offset
        c_lbl = ws.cell(row=r, column=1, value=sc["label"])
        c_lbl.font = Font(name=FONT_FAMILY, size=9.2, bold=True)
        # 在 G 列隐蔽存放或直接写数值供公式引用 -> 放 A 列标签旁 B 列前不方便，改为写在 H 列基准数据区
        base_col = 8
        ws.cell(row=r, column=base_col, value=sc["value"]).number_format = "#,##0.0"
        for idx in range(len(pe_list)):
            col = 2 + idx
            col_l = get_column_letter(col)
            cell = ws.cell(row=r, column=col, value=f"=($H{r}*{col_l}$5)/1000")
            cell.number_format = "0.00"
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.font = Font(name=FONT_FAMILY, size=9.5, bold=(r_offset == 1 and idx == 3))
            cell.border = BORDER_ALL
            if r_offset == 1 and idx == 3:
                cell.fill = PatternFill("solid", fgColor="DBEAFE")
            elif r_offset >= 2 and idx >= 2:
                cell.fill = PatternFill("solid", fgColor=GREEN_BG)
            elif r_offset == 0 and idx <= 1:
                cell.fill = PatternFill("solid", fgColor=RED_BG)
        c_lbl.border = BORDER_ALL
        ws.row_dimensions[r].height = 20

    ws.cell(row=5, column=8, value="基准净利润(十亿)").font = Font(name=FONT_FAMILY, size=8.5, bold=True, color="475569")
    ws.cell(row=5, column=8).alignment = Alignment(horizontal="center")

    # 表 2：对应目标股价（日元）
    style_section(ws, 12, "二、对应目标股价（日元 = 目标市值 × 1000 ÷ 推算总股本(百万股)）", 6)
    ws.cell(row=13, column=1, value="净利润情景 \\ PE")
    for idx, pe in enumerate(pe_list, start=2):
        ws.cell(row=13, column=idx, value=f"={get_column_letter(idx)}5").number_format = "0\"x\""
    style_header_row(ws, 13, 6, bg_color=BLUE)

    for r_offset, sc in enumerate(scenarios):
        r_src = 6 + r_offset
        r = 14 + r_offset
        ws.cell(row=r, column=1, value=sc["label"]).font = Font(name=FONT_FAMILY, size=9.2, bold=True)
        ws.cell(row=r, column=1).border = BORDER_ALL
        for idx in range(len(pe_list)):
            col = 2 + idx
            col_l = get_column_letter(col)
            cell = ws.cell(row=r, column=col, value=f"=({col_l}{r_src}*1000)/'核心财务与指引'!$B$7")
            cell.number_format = "¥#,##0"
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.font = Font(name=FONT_FAMILY, size=9.5)
            cell.border = BORDER_ALL
            if r_offset == 1 and idx == 3:
                cell.fill = PatternFill("solid", fgColor="DBEAFE")
        ws.row_dimensions[r].height = 20

    # 表 3：相对当前总市值涨跌幅
    style_section(ws, 20, "三、相对当前隐含总市值涨跌幅（%）", 6)
    ws.cell(row=21, column=1, value="净利润情景 \\ PE")
    for idx, pe in enumerate(pe_list, start=2):
        ws.cell(row=21, column=idx, value=f"={get_column_letter(idx)}5").number_format = "0\"x\""
    style_header_row(ws, 21, 6, bg_color=NAVY)

    for r_offset, sc in enumerate(scenarios):
        r_src = 6 + r_offset
        r = 22 + r_offset
        ws.cell(row=r, column=1, value=sc["label"]).font = Font(name=FONT_FAMILY, size=9.2, bold=True)
        ws.cell(row=r, column=1).border = BORDER_ALL
        for idx in range(len(pe_list)):
            col = 2 + idx
            col_l = get_column_letter(col)
            cell = ws.cell(
                row=r,
                column=col,
                value=f"=({col_l}{r_src}*1000)/'核心财务与指引'!$B$8-1",
            )
            cell.number_format = "+0.0%;-0.0%;0.0%"
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.font = Font(name=FONT_FAMILY, size=9.5)
            cell.border = BORDER_ALL
            if r_offset == 0 or idx == 0:
                cell.fill = PatternFill("solid", fgColor=AMBER_BG)
            if r_offset >= 2 and idx >= 2:
                cell.fill = PatternFill("solid", fgColor=GREEN_BG)
        ws.row_dimensions[r].height = 20

    widths = [29, 14, 14, 14, 14, 14, 4, 15]
    for col_i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col_i)].width = w


def build_capex_sheet(wb: Workbook, fund: dict[str, Any]) -> None:
    ws = wb.create_sheet(title="Capex折旧敏感性")
    ws.views.sheetView[0].showGridLines = True
    deprs = fund["valuation_scenarios"]["depreciation_drag_scenarios_billion_jpy"]
    revs = fund["valuation_scenarios"]["revenue_scenarios_billion_jpy"]

    style_title(ws, 1, "4062.T Capex 新增折旧对营业利润与 OPM 的敏感性测算", 6)
    ws.merge_cells("A2:F2")
    ws.cell(
        row=2,
        column=1,
        value="基准假设：假设不考虑新增折旧前，边际规模扩张下的基准营业利润率取 FY2026E 指引 OPM（可于 B4 单元格自由调整）。",
    ).font = Font(name=FONT_FAMILY, size=9, italic=True, color="475569")
    ws.row_dimensions[2].height = 19

    ws.cell(row=4, column=1, value="基准营业利润率（折旧前假设）").font = Font(name=FONT_FAMILY, size=9.5, bold=True)
    base_opm_cell = ws.cell(row=4, column=2, value="='核心财务与指引'!D16")
    base_opm_cell.number_format = "0.0%"
    base_opm_cell.fill = PatternFill("solid", fgColor=AMBER_BG)
    base_opm_cell.border = BORDER_ALL
    base_opm_cell.alignment = Alignment(horizontal="center")
    ws.cell(row=4, column=1).border = BORDER_ALL
    ws.row_dimensions[4].height = 20

    # 表 1：调整后营业利润（十亿日元）
    style_section(ws, 6, "一、调整后营业利润（十亿日元 = 营收 × 基准OPM − 新增年折旧）", 6)
    ws.cell(row=7, column=1, value="新增年折旧(十亿) \\ 营收规模(十亿)")
    for idx, rev in enumerate(revs, start=2):
        ws.cell(row=7, column=idx, value=rev).number_format = "#,##0"
    style_header_row(ws, 7, 6, bg_color=NAVY)

    for r_off, d in enumerate(deprs):
        r = 8 + r_off
        c_d = ws.cell(row=r, column=1, value=d)
        c_d.number_format = "\"+\"#,##0.0\" 十亿\";0.0"
        c_d.font = Font(name=FONT_FAMILY, size=9.5, bold=True)
        c_d.alignment = Alignment(horizontal="center")
        c_d.border = BORDER_ALL
        for idx in range(len(revs)):
            col = 2 + idx
            col_l = get_column_letter(col)
            cell = ws.cell(row=r, column=col, value=f"={col_l}$7*$B$4-$A{r}")
            cell.number_format = "#,##0.0"
            cell.alignment = Alignment(horizontal="center")
            cell.font = Font(name=FONT_FAMILY, size=9.5)
            cell.border = BORDER_ALL
            if r_off == 0 and idx == 1:
                cell.fill = PatternFill("solid", fgColor="DBEAFE")
        ws.row_dimensions[r].height = 20

    # 表 2：调整后营业利润率 OPM（%）
    style_section(ws, 14, "二、对应调整后营业利润率 OPM（%）—— 监控红线：20%–25%", 6)
    ws.cell(row=15, column=1, value="新增年折旧(十亿) \\ 营收规模(十亿)")
    for idx, rev in enumerate(revs, start=2):
        ws.cell(row=15, column=idx, value=f"={get_column_letter(idx)}7").number_format = "#,##0"
    style_header_row(ws, 15, 6, bg_color=BLUE)

    for r_off, d in enumerate(deprs):
        r_src = 8 + r_off
        r = 16 + r_off
        c_d = ws.cell(row=r, column=1, value=f"=A{r_src}")
        c_d.number_format = "\"+\"#,##0.0\" 十亿\";0.0"
        c_d.font = Font(name=FONT_FAMILY, size=9.5, bold=True)
        c_d.alignment = Alignment(horizontal="center")
        c_d.border = BORDER_ALL
        for idx in range(len(revs)):
            col = 2 + idx
            col_l = get_column_letter(col)
            cell = ws.cell(row=r, column=col, value=f"={col_l}{r_src}/{col_l}$15")
            cell.number_format = "0.0%"
            cell.alignment = Alignment(horizontal="center")
            cell.font = Font(name=FONT_FAMILY, size=9.5)
            cell.border = BORDER_ALL
            # 简单静态色阶提示
            est_opm = (revs[idx] * (fund["financials"]["fy2026_guidance"]["operating_profit"] / fund["financials"]["fy2026_guidance"]["revenue"]) - d) / revs[idx]
            if est_opm < 0.16:
                cell.fill = PatternFill("solid", fgColor=RED_BG)
            elif est_opm < 0.20:
                cell.fill = PatternFill("solid", fgColor=AMBER_BG)
            else:
                cell.fill = PatternFill("solid", fgColor=GREEN_BG)
        ws.row_dimensions[r].height = 20

    widths = [30, 15, 15, 15, 15, 15]
    for col_i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col_i)].width = w


def print_summary(fund: dict[str, Any], meta: dict[str, Any], current_mcap_b: float) -> None:
    scenarios = fund["valuation_scenarios"]["net_profit_scenarios_billion_jpy"]
    pe_list = fund["valuation_scenarios"]["pe_multiples"]
    print("\n### 4062.T 估值敏感性摘要（单位：万亿日元 / 相对当前市值涨跌幅）")
    print(f"- 最新/参考价: ¥{meta.get('latest_adj_close')} ({meta.get('source')}, {meta.get('latest_date')})")
    print(f"- 隐含总市值: ¥{current_mcap_b/1000:.2f} 万亿日元\n")
    header = "| 净利润情景 | " + " | ".join(f"{pe}x" for pe in pe_list) + " |"
    sep = "| --- | " + " | ".join("---:" for _ in pe_list) + " |"
    print(header)
    print(sep)
    for sc in scenarios:
        vals = []
        for pe in pe_list:
            mcap_t = sc["value"] * pe / 1000.0
            chg = (mcap_t * 1000.0 / current_mcap_b - 1.0) * 100.0
            vals.append(f"{mcap_t:.2f} ({chg:+.1f}%)")
        print(f"| {sc['label']} | " + " | ".join(vals) + " |")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    fund = load_json(FUNDAMENTALS_PATH)
    meta = load_json(META_JSON_PATH) if META_JSON_PATH.exists() else {
        "source": "fallback_reference",
        "latest_date": fund["as_of_date"],
        "latest_adj_close": fund["market_reference"]["reference_price_jpy"],
    }

    wb = Workbook()
    current_mcap_b = build_overview_sheet(wb, fund, meta)
    build_pe_sheet(wb, fund)
    build_capex_sheet(wb, fund)
    wb.save(XLSX_PATH)

    print(f"[OK] 已生成 Excel 估值模型: {XLSX_PATH} (3 个工作表，含动态公式)")
    print_summary(fund, meta, current_mcap_b)


if __name__ == "__main__":
    main()
