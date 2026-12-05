<div align="center">

# ZhongWeiYuanFang CJK SC/TC/JP

**An open-source CJK font maintained by DOORS Chinese Wiki**

**English** | [简体中文](README_zh-CN.md)

[![License](https://img.shields.io/badge/License-SIL%20OFL%201.1-B96C00?style=flat-square)](OFL.txt)
[![Characters](https://img.shields.io/badge/Unicode-33%2C746%20chars-2F1B15?style=flat-square)](#language-coverage)
[![Languages](https://img.shields.io/badge/CJK-SC%20%7C%20TC%20%7C%20JP-5C3A21?style=flat-square)](#language-coverage)

[Download](#download--install) · [Language Coverage](#language-coverage) · [Build from Source](#build-from-source) · [License & Credits](#license--credits)

<br>

<img src="assets/specimen.png" alt="ZhongWeiYuanFang CJK SC/TC/JP Specimen" width="100%" />

</div>

<br>

## Overview

**ZhongWeiYuanFang CJK SC/TC/JP（中维圆方 CJK SC/TC/JP）** is an open-source font maintained by [DOORS Chinese Wiki](https://github.com/DOORS-Chinese-Wiki). It is derived from Source Han Sans / Noto Sans CJK and merges the Latin glyphs and custom emojis from **DARKOVARD**'s `DOORS (Revamped)`. It can be used freely for wikis, subtitles, posters, game mods, and personal or commercial design projects.

## Language Coverage

Covers **33,746** Unicode characters, focusing on Simplified Chinese, Traditional Chinese, and Japanese:

| Language / Script | Status | Coverage |
| :--- | :---: | :--- |
| **SC (Simplified Chinese)** | ✅ | CJK Unified Ideographs (20,992) + Ext-A (6,592) + Ext-B+ (2,369) + Chinese punctuation |
| **TC (Traditional Chinese)** | ✅ | Common and extended Big5 / CJK Traditional Chinese characters |
| **JP (Japanese)** | ✅ | Hiragana, Katakana, and common Japanese Kanji |
| **KO_KR (Korean)** | 🕒 | Hangul is not included yet; **please open an Issue if you need it—we will build it on demand** |
| **Latin & Emoji** | ✅ | Latin letters, digits, symbols, and 65 custom DOORS emojis (`🚪` `👁` `💀` `🔦` `🔒` `🛗` `🪙` `🪷`, etc.) |

## Download & Install

Download any format from the [`fonts/`](fonts/) directory:

- **[`中维圆方_CJK_SC_TC_JP.ttf`](fonts/中维圆方_CJK_SC_TC_JP.ttf)** — Widest compatibility; recommended for Windows, Office, video editors, and game engines
- **[`中维圆方_CJK_SC_TC_JP.otf`](fonts/中维圆方_CJK_SC_TC_JP.otf)** — Smaller file size; works well in Adobe, Affinity, and desktop publishing tools
- **[`ZhongWeiYuanFangCJK-Regular.woff2`](fonts/ZhongWeiYuanFangCJK-Regular.woff2)** — Web-optimized WOFF2; smallest file size for websites and web apps

> [!TIP]
> Install either `.ttf` or `.otf`—not both—to avoid duplicate font name conflicts. Once installed, look for **ZhongWeiYuanFang CJK SC/TC/JP** (or **中维圆方 CJK SC/TC/JP**) in your font picker. The `.woff2` file is not installed system-wide; load it in a web page with `@font-face` instead.

### Install WOFF2 as a Web Font

Browsers load the WOFF2 file through CSS `@font-face` rather than the system font installer. Add this to your stylesheet:

```css
@font-face {
  font-family: 'doorsfont';
  src: url('https://cdn.jsdelivr.net/gh/doorswiki/ZhongWeiYuanFang@main/fonts/ZhongWeiYuanFangCJK-Regular.woff2') format('woff2');
  font-weight: normal;
  font-style: normal;
  font-display: swap;
}
```

Then reference the family anywhere in your CSS:

```css
body {
  font-family: 'doorsfont', sans-serif;
}
```

> [!NOTE]
> If you host the file yourself, point `src` at your own copy, e.g. `url('/fonts/ZhongWeiYuanFangCJK-Regular.woff2')`. Keep the `format('woff2')` hint and `font-display: swap` so text stays visible while the font loads.

## Build from Source

The generator script [`src/doors_font_maker.py`](src/doors_font_maker.py) is included if you want to rebuild or customize the font locally:

```bash
pip install -r requirements.txt

python3 src/doors_font_maker.py \
  SourceHanSansSC-Heavy.otf \
  output/ZhongWeiYuanFang.ttf \
  --name "中维圆方 CJK SC/TC/JP" \
  --merge-latin "DOORS (Revamped).otf"
```

<details>
<summary>CLI options & repository structure</summary>

### Common Options

| Option | Default | Description |
| :--- | :--- | :--- |
| `--chars` | All | Process only the specified characters for quick testing |
| `--seed` | `42` | Random seed |
| `--merge-latin` | None | Merge Latin and emoji glyphs from another font file |
| `--workers` | Auto | Number of parallel worker processes |

### Repository Structure

```text
ZhongWeiYuanFang/
├── assets/
│   └── specimen.png               # Font specimen preview
├── fonts/
│   ├── 中维圆方_CJK_SC_TC_JP.ttf   # TrueType font
│   ├── 中维圆方_CJK_SC_TC_JP.otf   # OpenType CFF font
│   └── ZhongWeiYuanFangCJK-Regular.woff2  # WOFF2 web font
├── src/
│   └── doors_font_maker.py        # Font generation script
├── OFL.txt                        # SIL Open Font License 1.1
├── requirements.txt               # Python dependencies
├── README.md                      # English documentation
└── README_zh-CN.md                # Simplified Chinese documentation
```

</details>

## License & Credits

- **License**: Released under the **[SIL Open Font License 1.1](OFL.txt)**. Free for personal, wiki, video, game mod, and commercial use, as well as modification and redistribution (keep `OFL.txt` and copyright notices intact; font files may not be sold by themselves).
- **CJK Base**: Derived from [Source Han Sans / Noto Sans CJK](https://github.com/adobe-fonts/source-han-sans) by Adobe / Google (SIL OFL 1.1).
- **ZhongWeiYuanFang CJK SC/TC/JP（中维圆方 CJK SC/TC/JP）** is an independent open-source CJK font maintained by [DOORS Chinese Wiki](https://zh.doorsgame.wiki). It is built on **Source Han Sans / Noto Sans CJK** as its base typeface and merges the Latin glyphs and custom emojis from **DARKOVARD**'s `DOORS (Revamped)` (SIL OFL 1.1, with permission) for visual consistency—it is not a direct modification or multilingual fork of `DOORS (Revamped)`.
