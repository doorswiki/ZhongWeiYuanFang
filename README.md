# 中维圆方 CJK SC/TC/JP（ZhongWeiYuanFang CJK SC/TC/JP）

[![License: OFL 1.1](https://img.shields.io/badge/License-SIL%20OFL%201.1-blue.svg)](OFL.txt)
[![Glyphs](https://img.shields.io/badge/Unicode%20Chars-33%2C746-orange.svg)](#语种与字符覆盖)
[![CJK](https://img.shields.io/badge/CJK-SC%20%2F%20TC%20%2F%20JP-brightgreen.svg)](#语种与字符覆盖)

一套专注 **CJK 语系（简体中文 / 繁体中文 / 日文）** 的开源 *DOORS* 风格刚性切面字体，由 [DOORS 中文维基](https://github.com/DOORS-Chinese-Wiki) 维护，面向维基标志、视频字幕、海报标题、同人创作与游戏界面打造。

![中维圆方 CJK SC/TC/JP 字体样张](assets/specimen.png)

---

## 语种与字符覆盖

当前版本共收录 **33,746 个 Unicode 字符**（涵盖基本平面与辅助平面 Emoji / 扩展汉字）：

| 地区 / 语系 | 支持状态 | 覆盖详情 |
| :--- | :--- | :--- |
| **SC（简体中文）** | ✅ 已完整支持 | CJK 基本区（20,992 字）、扩展 A（6,592 字）、扩展 B+（2,369 字），以及 33 个独立加粗优化的中文标点与无缝破折号 |
| **TC（繁体中文）** | ✅ 已完整支持 | Big5 / CJK 完整常用与生僻繁体汉字 |
| **JP（日文）** | ✅ 已完整支持 | 完整平假名、片假名（独立精细切面调优，保留连笔圆环与浊/半浊点清晰度）及常用日文汉字 |
| **KO_KR（韩文）** | 🕒 按需制作 | 当前版本暂未内置韩文谚文（Hangul）；**如有实际使用需求，欢迎提交 Issue 反馈，收到需求后再行制作发布** |
| **Latin & Emoji** | ✅ 已完整支持 | 完整英文、数字、符号及 65 个 *DOORS* 专属自定义 Emoji 图标 |

---

## 设计与技术特点

* **纯直边刚性切面（Rigid-Cut）**：全程保持横、竖、撇、捺笔直挺拔，杜绝中段弯折畸变；对外凸拐角与 `口 / 日 / 国` 等外框施加不对称大斜切，端头平口微倾并带梯形张力，整体呈现 4.0° 清爽右上扬动势。
* **高笔画复杂字光学减重**：针对 7,983 个高笔画复杂汉字自动应用同源 Bold 光学减重与精细切面参数，避免密闭结构粘连发糊，大小字号均保持高辨识度。
* **日文假名专项优化**：平假名收紧切角与容差以保留圆环及浊/半浊点辨识度（如 `ぬ め る ぱ`），片假名强化干脆利落的几何斜切（如 `ドアーズ ホテル`）。
* **定制维基标志字与标点排版**：内嵌等高对齐的「中、文、维、維、基」五个专属字形；省略号 `……` 垂直居中对齐，破折号 `——` 100% 无缝衔接，跨平台垂直度量（`OS/2` 与 `hhea`）统一对齐。
* **内置 65 个 DOORS 专属图标**：可直接输入 `🚪`、`👁`、`💀`、`🔦`、`🔒`、`🛗`、`🛒`、`🩹`、`🪙`、`🏃`、`⭐`、`✨`、`🪷` 等专属矢量图标。

---

## 下载与安装

直接下载 `fonts/` 目录中的成品字体文件即可（**`.ttf` 与 `.otf` 二选一安装**，避免系统重名冲突）：

| 文件路径 | 格式 | 推荐场景 |
| :--- | :--- | :--- |
| [`fonts/中维圆方_CJK_SC_TC_JP.ttf`](fonts/中维圆方_CJK_SC_TC_JP.ttf) | TrueType (`.ttf`) | 兼容性最广，推荐 Windows / Office / 剪映 / 网页 / 游戏引擎使用 |
| [`fonts/中维圆方_CJK_SC_TC_JP.otf`](fonts/中维圆方_CJK_SC_TC_JP.otf) | OpenType CFF (`.otf`) | 体积更小，推荐 Adobe / Affinity / 专业平面排版软件使用 |

安装完成后，在软件字体列表中搜索 **「中维圆方 CJK SC/TC/JP」** 或 **`ZhongWeiYuanFang CJK SC/TC/JP`** 即可选用。

---

## 从源码生成（开发与二创）

仓库内置矢量字形风格化引擎 [`src/doors_font_maker.py`](src/doors_font_maker.py)，可将任意开源无衬线黑体批量转换为 *DOORS* 刚性切面风格。

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 运行示例

```bash
python3 src/doors_font_maker.py \
  SourceHanSansSC-Heavy.otf \
  output/ZhongWeiYuanFang.ttf \
  --name "中维圆方 CJK SC/TC/JP" \
  --merge-latin "DOORS (Revamped).otf"
```

常用参数说明：

* `--chars "示例文本"`：仅处理指定字符，用于快速预览参数效果。
* `--poly-tol`：曲线多边形化容差（默认 `0.024`）。
* `--chamfer-max`：外折角最大斜切比例（默认 `0.085`）。
* `--slant-max`：笔画端头最大斜切角度（默认 `16.0`）。
* `--upward-slant`：整体横画右上扬倾角（默认 `4.0`）。
* `--merge-latin`：无损合并英文与 Emoji 字体文件。

---

## 仓库目录结构

```text
ZhongWeiYuanFang/
├── assets/
│   └── specimen.png                  # 字体展示样张
├── fonts/
│   ├── 中维圆方_CJK_SC_TC_JP.ttf      # TrueType 成品字体
│   └── 中维圆方_CJK_SC_TC_JP.otf      # OpenType CFF 成品字体
├── src/
│   └── doors_font_maker.py           # 自动化刚性切面风格化生成脚本
├── OFL.txt                           # SIL Open Font License 1.1 协议全文
├── requirements.txt                  # Python 依赖清单
└── README.md
```

---

## 开源协议与致谢

* **开源协议**：本项目字体文件依据 **[SIL Open Font License 1.1（OFL-1.1）](OFL.txt)** 开源发布。你可以免费用于个人、维基、视频、游戏模组及商业设计作品，也可自由修改与二次分发（须保留 `OFL.txt` 与上游版权声明，且不得单独售卖字体文件本身）。
* **CJK 底层字形**：衍生自开源字体 [Source Han Sans / Noto Sans CJK](https://github.com/adobe-fonts/source-han-sans)（Copyright Adobe / Google，SIL OFL 1.1）。
* **英文字形与 DOORS 自定义 Emoji**：移植自 **DARKOVARD** 制作的 `DOORS (Revamped)`，已获原作者明确授权纳入本字体。
