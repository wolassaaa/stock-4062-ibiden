# 4062.T（イビデン / Ibiden）深度投研与数据跟踪项目

本项目采用 **“标准化投研文档 + Python 自动化数据与估值分析工具”** 双轨结构，用于系统化跟踪日本东证 **4062.T（イビデン株式会社 / Ibiden Co., Ltd.）** 的基本面演进、扩产进度、客户生态变化与估值赔率。

## 立项核心结论

- **定位**：日本股市唯一的大市值纯正高端 IC 封装基板（ABF 载板）龙头（新光电气已于 2025 年中私有化退市）。
- **结论**：**建议正式立项深度跟踪**。基本面处于历史最强兑现期，但连续数年数千亿日元 Capex 扩产、Intel 传统基本盘波动及高估值高 Beta 属性，决定了其更适合通过系统化跟踪等待“业绩高确定性 + 情绪错杀低估值”的共振窗口。
- **报告基准日期**：2026 年 12 月 24 日（项目初始化：2026 年 12 月 25 日）。

## 目录结构

```text
4062_ibiden/
├── README.md                          # 项目总览与运行说明
├── docs/                              # 标准化投研文档
│   ├── 01_company_profile.md          # 公司定位、ABF 护城河与稀缺性
│   ├── 02_earnings_and_capex_tracker.md  # 财务台账、分部拆解与扩产追踪表
│   ├── 03_customers_and_competitors.md   # NVIDIA/ASIC/Intel 与全球竞品对比
│   └── 04_valuation_and_discipline.md    # 拆股口径避坑、PE 锚点与买卖纪律
├── data/                              # 数据层（基础财务 + 行情快照）
│   ├── fundamentals.json              # 结构化基础财务、指引与情景参数
│   ├── market_history.csv             # 自动拉取的 2 年前复权日线行情（运行后生成）
│   └── market_meta.json               # 行情元数据、52 周区间与拆股事件（运行后生成）
├── scripts/                           # Python 自动化脚本
│   ├── fetch_market_data.py           # 拉取 Yahoo Finance v8 前复权行情与拆股记录
│   ├── valuation_sensitivity.py       # 生成带 Excel 公式的估值与折旧敏感性模型
│   └── build_dashboard.py             # 生成离线交互式 HTML 可视化看板
├── output/                            # 自动生成产物
│   ├── 4062_valuation_model.xlsx      # Excel 估值与折旧敏感性模型（含真实公式）
│   └── 4062_dashboard.html            # 离线交互式 HTML 投研看板
└── reports/                           # 正式导出报告归档
    └── 4062_Ibiden_深度拆解报告_202612.pdf
```

## 一键更新与运行命令

本项目显式使用本机 `C:\Python314\python.exe`（仅依赖标准库及已安装的 `requests`、`numpy`、`matplotlib`、`openpyxl`）。在 PowerShell 中执行：

```powershell
# 1. 拉取最新 4062.T 前复权日线行情与拆股记录（离线时自动回退至参考价）
C:\Python314\python.exe d:\股票\4062_ibiden\scripts\fetch_market_data.py

# 2. 生成 Excel 估值与 Capex 折旧敏感性模型（含动态公式）
C:\Python314\python.exe d:\股票\4062_ibiden\scripts\valuation_sensitivity.py

# 3. 生成离线交互式 HTML 投研看板（浏览器直接双击打开）
C:\Python314\python.exe d:\股票\4062_ibiden\scripts\build_dashboard.py
```

或一次性串联运行：

```powershell
C:\Python314\python.exe d:\股票\4062_ibiden\scripts\fetch_market_data.py; if ($?) { C:\Python314\python.exe d:\股票\4062_ibiden\scripts\valuation_sensitivity.py }; if ($?) { C:\Python314\python.exe d:\股票\4062_ibiden\scripts\build_dashboard.py }
```

## 季度维护节奏

1. **每季财报披露后（TDnet / IR）**：先更新 `data/fundamentals.json` 中的最新实绩、全年指引、分部 OPM、经营现金流与预付款余额，再同步填入 `docs/02_earnings_and_capex_tracker.md`。
2. **重跑 3 个脚本**：自动刷新 `output/4062_valuation_model.xlsx` 与 `output/4062_dashboard.html`。
3. **关键事件复核**：跟踪 NVIDIA/四大云厂商季度 Capex、Intel 财报、河间 Cell 6 投产与大野用地进度。

> **免责声明**：本项目所有资料与模型仅供个人投研跟踪与学习使用，不构成任何证券买卖建议。
