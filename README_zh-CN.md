<div align="center">

# 中维圆方 CJK SC/TC/JP

**由 DOORS 中文维基维护的开源字体**

[English](README.md) | **简体中文**

[![License](https://img.shields.io/badge/License-SIL%20OFL%201.1-B96C00?style=flat-square)](OFL.txt)
[![Characters](https://img.shields.io/badge/Unicode-33%2C746%20chars-2F1B15?style=flat-square)](#支持范围)
[![Languages](https://img.shields.io/badge/CJK-SC%20%7C%20TC%20%7C%20JP-5C3A21?style=flat-square)](#支持范围)

[下载字体](#下载与安装) · [支持范围](#支持范围) · [从源码生成](#从源码生成) · [协议与致谢](#协议与致谢)

<br>

<img src="assets/specimen.png" alt="中维圆方 CJK SC/TC/JP 效果样张" width="100%" />

</div>

<br>

## 简介

**中维圆方（ZhongWeiYuanFang CJK SC/TC/JP）** 是由 [DOORS 中文维基](https://github.com/DOORS-Chinese-Wiki) 维护的开源字体，基于思源黑体（Source Han Sans / Noto Sans CJK）制作，并合入了 **DARKOVARD** 的 `DOORS (Revamped)` 英文与自定义 Emoji。可用于维基、字幕、海报、游戏模组及各类个人或商业设计项目。

## 支持范围

共收录 **33,746** 个 Unicode 字符，目前专注简中、繁中与日文：

| 语种 | 状态 | 收录内容 |
| :--- | :---: | :--- |
| **SC 简体中文** | ✅ | CJK 基本区（20,992）+ 扩展 A（6,592）+ 扩展 B+（2,369）+ 中文标点 |
| **TC 繁体中文** | ✅ | Big5 / CJK 常用与生僻繁体字 |
| **JP 日文** | ✅ | 平假名、片假名与常用日文汉字 |
| **KO_KR 韩文** | 🕒 | 暂未收录韩文谚文，**如有需要请开 Issue，有人用我们再做** |
| **Latin & Emoji** | ✅ | 英文、数字、符号与 65 个 DOORS 自定义 Emoji（如 `🚪` `👁` `💀` `🔦` `🔒` `🛗` `🪙` `🪷`） |

## 下载与安装

在 [`fonts/`](fonts/) 目录中任选一种格式下载安装：

- **[`中维圆方_CJK_SC_TC_JP.ttf`](fonts/中维圆方_CJK_SC_TC_JP.ttf)** — 兼容性最广，适合 Windows / Office / 剪映 / 游戏引擎
- **[`中维圆方_CJK_SC_TC_JP.otf`](fonts/中维圆方_CJK_SC_TC_JP.otf)** — 体积更小，适合 Adobe / Affinity 等排版与设计软件
- **[`ZhongWeiYuanFangCJK-Regular.woff2`](fonts/ZhongWeiYuanFangCJK-Regular.woff2)** — 网页专用 WOFF2 格式，体积最小，适合网站与 Web 应用

> [!TIP]
> `.ttf` 与 `.otf` 二选一安装即可，避免软件内出现重名冲突。安装后在字体列表中搜索 **「中维圆方 CJK SC/TC/JP」**。`.woff2` 不会安装到系统中，请通过网页的 `@font-face` 加载。

### 以 @font-face 方式安装 WOFF2 网页字体

浏览器通过 CSS 的 `@font-face` 加载 WOFF2 文件，而不是系统字体安装器。在样式表中加入：

```css
@font-face {
  font-family: 'doorsfont';
  src: url('https://cdn.jsdelivr.net/gh/doorswiki/ZhongWeiYuanFang@main/fonts/ZhongWeiYuanFangCJK-Regular.woff2') format('woff2');
  font-weight: normal;
  font-style: normal;
  font-display: swap;
}
```

之后即可在 CSS 中任意引用该字体族：

```css
body {
  font-family: 'doorsfont', sans-serif;
}
```

> [!NOTE]
> 若自行托管字体文件，可将 `src` 指向自己的副本，例如 `url('/fonts/ZhongWeiYuanFangCJK-Regular.woff2')`。建议保留 `format('woff2')` 提示与 `font-display: swap`，让文字在字体加载期间保持可见。

## 从源码生成

仓库提供了生成脚本 [`src/doors_font_maker.py`](src/doors_font_maker.py)，可在本地自行重新构建或二次修改：

```bash
pip install -r requirements.txt

python3 src/doors_font_maker.py \
  SourceHanSansSC-Heavy.otf \
  output/ZhongWeiYuanFang.ttf \
  --name "中维圆方 CJK SC/TC/JP" \
  --merge-latin "DOORS (Revamped).otf"
```

<details>
<summary>展开查看常用参数与目录结构</summary>

### 常用参数

| 参数 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `--chars` | 全部 | 仅处理指定字符，用于快速测试 |
| `--seed` | `42` | 随机种子 |
| `--merge-latin` | 无 | 合并英文与 Emoji 字体文件 |
| `--workers` | 自动 | 并行进程数 |

### 目录结构

```text
ZhongWeiYuanFang/
├── assets/
│   └── specimen.png               # 效果样张
├── fonts/
│   ├── 中维圆方_CJK_SC_TC_JP.ttf   # TrueType 成品
│   ├── 中维圆方_CJK_SC_TC_JP.otf   # OpenType CFF 成品
│   └── ZhongWeiYuanFangCJK-Regular.woff2  # WOFF2 网页字体
├── src/
│   └── doors_font_maker.py        # 字体生成脚本
├── OFL.txt                        # SIL OFL 1.1 协议
├── requirements.txt               # Python 依赖
├── README.md                      # 英文说明文档
└── README_zh-CN.md                # 简体中文说明文档
```

</details>

## 协议与致谢

- **开源协议**：本字体依据 **[SIL Open Font License 1.1](OFL.txt)** 开源。个人、维基、视频、游戏模组和商用设计均可免费使用，也可自由修改与分发（需保留 `OFL.txt` 与原版权声明，不得单独售卖字体文件本身）。
- **CJK 底字**：衍生自 Adobe / Google 开源的 [Source Han Sans / Noto Sans CJK](https://github.com/adobe-fonts/source-han-sans)（SIL OFL 1.1）。
- **独立性说明与英文/Emoji 来源**：**中维圆方 CJK SC/TC/JP（ZhongWeiYuanFang CJK SC/TC/JP）** 是由 [DOORS 中文维基](https://zh.doorsgame.wiki) 维护的独立开源 CJK 字体，以 **Source Han Sans / Noto Sans CJK** 为底字，并合入了 **DARKOVARD** 制作的 `DOORS (Revamped)`（SIL OFL 1.1，已获原作者授权）拉丁字形与自定义 Emoji 以保持视觉一致，并非 `DOORS (Revamped)` 的直接修改版或多语言分支。
