#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI 日报站点构建脚本（v2 设计系统）
--------------------------------------------------
从上级工作区目录读取 AI日报_YYYY-MM-DD.md / .html，
拷贝进 public/ 与 md/，并重建 v2 设计语言的索引首页 public/index.html。

样式真源：本文件的 CSS 常量为全站唯一样式来源。所有单期 .html 在拷贝进
public/ 时，其 <style>...</style> 会被统一替换为该 CSS（单期不写内联覆盖）。

用法：
    python scripts/build.py              # 从默认源目录（仓库上一级）构建
    python scripts/build.py --src <dir>  # 指定日报源目录
"""
import argparse
import datetime
import html
import json
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC = os.path.join(ROOT, "public")
MDDIR = os.path.join(ROOT, "md")

WD = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

# ---------------------------------------------------------------- 元信息提取

TITLE_PATTERNS = [
    re.compile(r"^###\s+(\d{1,2})\.\s+(.+?)\s*$"),          # ### 1. xxx
    re.compile(r"^\*\*(\d{1,2})\.\s+(.+?)\*\*"),              # **1. xxx**（允许同行尾随状态标签）
    re.compile(r"^\*\*([CE]\d{1,2})\.\s+(.+?)\*\*"),          # **C1. xxx** / **E1. xxx**（允许同行尾随状态标签）
]

CLEAN = [
    (re.compile(r"\*\*(.+?)\*\*"), r"\1"),
    (re.compile(r"`(.+?)`"), r"\1"),
    (re.compile(r"\[(.+?)\]\(.+?\)"), r"\1"),
    (re.compile(r"【本版最重要新增】|【最重要】"), ""),
]


def clean_text(s):
    for pat, rep in CLEAN:
        s = pat.sub(rep, s)
    return s.strip(" 　—-·")


def extract_meta(md_path):
    """从日报 markdown 中提取索引所需的元信息。"""
    with open(md_path, encoding="utf-8") as fh:
        text = fh.read()

    meta = {"deepseek": None, "highlights": [], "counts": {}}

    # DeepSeek 有无：优先认「今日有 D」，其次「今日无D」
    if re.search(r"今日有\s?D", text):
        meta["deepseek"] = True
    elif re.search(r"今日无\s?D", text):
        meta["deepseek"] = False

    # 精选条目标题（取前 3 条）
    seen = set()
    for line in text.splitlines():
        for pat in TITLE_PATTERNS:
            m = pat.match(line.strip())
            if not m:
                continue
            idx, title = m.group(1), clean_text(m.group(2))
            if idx in seen or not title:
                continue
            seen.add(idx)
            meta["highlights"].append(title)
            break
        if len(meta["highlights"]) >= 3:
            break

    # 规模统计
    meta["counts"]["chars"] = len(text)
    meta["counts"]["items"] = len(re.findall(r"^(?:###\s+\d{1,2}\.|\*\*(?:[A-Z])?\d{1,2}\.\s)", text, re.M))
    meta["counts"]["tables"] = text.count("\n|---") + text.count("\n|--:") + text.count("\n|:--")
    meta["has_community"] = bool(re.search(r"社区(?:信源|快讯)", text))
    meta["has_pvp"] = "Price vs Performance" in text
    meta["has_github"] = bool(re.search(r"GitHub\s*(?:热门|趋势)", text))
    return meta


def collect(src):
    """扫描源目录，返回按日期倒序的日报列表。"""
    days = {}
    for name in os.listdir(src):
        m = re.match(r"^AI日报_(\d{4}-\d{2}-\d{2})\.(md|html)$", name)
        if not m:
            continue
        date, ext = m.group(1), m.group(2)
        days.setdefault(date, {})[ext] = os.path.join(src, name)

    out = []
    for date in sorted(days, reverse=True):
        pair = days[date]
        if "html" not in pair:
            print("  ! 跳过 %s：缺少 html" % date)
            continue
        rec = {"date": date, "html": pair["html"], "md": pair.get("md")}
        d = datetime.date.fromisoformat(date)
        rec["weekday"] = WD[d.weekday()]
        rec["meta"] = extract_meta(pair["md"]) if pair.get("md") else {
            "deepseek": None, "highlights": [], "counts": {}}
        rec["size_kb"] = round(os.path.getsize(pair["html"]) / 1024, 1)
        out.append(rec)
    return out


def inject_canonical_css(html_text):
    """把单期日报的 <style> 统一替换为 CSS 真源（不做其他结构改动）。"""
    if "<style>" in html_text and "</style>" in html_text:
        return re.sub(r"<style>.*?</style>", "<style>" + CSS + "</style>",
                      html_text, count=1, flags=re.S)
    # 无 style 块：在 </head> 前插入
    return html_text.replace("</head>", "<style>" + CSS + "</style>\n</head>", 1)


# ---------------------------------------------------------------- v2 设计系统（唯一样式真源）

CSS = r"""
/* === 设计令牌：四级表面 + 极细描边 + 五级文字 + 双信号色 === */
:root{
  --bg-canvas:#090b10; --bg-surface:#11151e; --bg-elevated:#171c28; --bg-hover:#1d2332;
  --border-subtle:rgba(255,255,255,.06); --border-default:rgba(255,255,255,.10);
  --border-strong:rgba(255,255,255,.18);
  --text-primary:#eef2f6; --text-body:#c9d1dc; --text-secondary:#8b95a5;
  --text-muted:#5c6676; --text-footnote:#4a5363;
  --accent:#60a5fa; --cyan:#22d3ee;
  --ok:#3fb950; --warn:#d29922; --danger:#f85149;
  --r-sm:8px; --r-md:12px; --r-lg:16px;
  --s-1:8px; --s-2:16px; --s-3:24px; --s-4:36px; --s-5:48px; --s-section:64px;
  --font-display:"Space Grotesk","Segoe UI","Microsoft YaHei",sans-serif;
  --font-body:-apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",sans-serif;
  --ease:cubic-bezier(.2,0,0,1);
  --shadow-1:0 1px 2px rgba(0,0,0,.4);
  --shadow-2:0 10px 30px rgba(0,0,0,.45);
}
*{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth}
body{background:var(--bg-canvas);color:var(--text-body);font-family:var(--font-body);
  font-size:15.5px;line-height:1.75;-webkit-font-smoothing:antialiased;
  text-rendering:optimizeLegibility}
a{color:var(--accent);text-decoration:none;transition:color .16s var(--ease)}
a:hover{color:var(--cyan);text-decoration:underline}
strong{color:var(--text-primary);font-weight:650}
.tabular{font-variant-numeric:tabular-nums;font-feature-settings:"tnum"}

/* === 导航壳层：56px 磨砂吸顶 === */
.site-header{position:sticky;top:0;z-index:100;height:56px;
  background:rgba(9,11,16,.78);backdrop-filter:blur(14px) saturate(1.4);
  -webkit-backdrop-filter:blur(14px) saturate(1.4);
  border-bottom:1px solid var(--border-subtle)}
.site-header__inner{max-width:1280px;height:100%;margin:0 auto;padding:0 var(--s-3);
  display:flex;align-items:center;justify-content:space-between;gap:var(--s-2)}
.site-brand{display:inline-flex;align-items:center;gap:10px;color:var(--text-primary);
  font-family:var(--font-display);font-size:15px;font-weight:700;letter-spacing:.3px}
.site-brand:hover{text-decoration:none;color:var(--text-primary)}
.site-brand__dot{width:8px;height:8px;border-radius:50%;background:var(--accent);
  box-shadow:0 0 0 3px rgba(96,165,250,.14)}
.site-header__actions{display:flex;gap:var(--s-1)}
.header-btn{display:inline-flex;align-items:center;font-size:12.5px;color:var(--text-secondary);
  padding:6px 12px;border:1px solid var(--border-subtle);border-radius:var(--r-sm);
  transition:color .16s var(--ease),border-color .16s var(--ease),transform .16s var(--ease)}
.header-btn:hover{color:var(--text-primary);border-color:var(--border-default);
  text-decoration:none;transform:translateY(-2px)}

/* === 双轨宽度：正文 820 / 宽表 1120 + 详情页 1280 双栏 === */
.page-view{padding:var(--s-5) var(--s-3) var(--s-section)}
.reading-col{max-width:820px;margin:0 auto}
.wide-bleed{max-width:1120px;margin:0 auto}
.issue-layout{max-width:1280px;margin:0 auto;display:grid;
  grid-template-columns:224px minmax(0,1fr);gap:48px;align-items:start}
.issue-main{min-width:0}
#top,section[id],footer[id]{scroll-margin-top:80px}
.fade-up{animation:fadeUp .5s var(--ease) both}
@keyframes fadeUp{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}

/* === 桌面端左侧常驻吸顶目录（ScrollSpy） === */
.toc-rail{position:sticky;top:80px;padding:var(--s-2) 0;
  border-right:1px solid var(--border-subtle)}
.toc-rail__title{font-family:var(--font-display);font-size:11.5px;font-weight:700;
  letter-spacing:1px;color:var(--text-muted);padding:0 12px;margin-bottom:var(--s-2)}
.toc-rail__list{list-style:none;margin:0;padding:0}
.toc-rail__link{display:flex;align-items:baseline;gap:10px;padding:8px 12px;
  font-size:12.5px;line-height:1.45;color:var(--text-secondary);
  border-left:2px solid transparent;border-radius:0 var(--r-sm) var(--r-sm) 0;
  transition:color .16s var(--ease),background .16s var(--ease),border-color .16s var(--ease)}
.toc-rail__link:hover{color:var(--text-primary);background:var(--bg-hover);text-decoration:none}
.toc-rail__link.is-active{color:var(--accent);background:rgba(96,165,250,.10);
  border-left-color:var(--accent);font-weight:600}
.toc-rail__num{flex:0 0 20px;font-size:11px;color:var(--text-muted)}
.toc-rail__link.is-active .toc-rail__num{color:var(--accent)}

/* === 首屏聚焦区 === */
.issue-hero{margin-bottom:var(--s-4)}
.issue-hero__kicker{font-size:12.5px;color:var(--text-muted);letter-spacing:.4px}
.issue-hero__title{font-family:var(--font-display);font-size:clamp(26px,3.4vw,36px);
  line-height:1.28;color:var(--text-primary);margin:var(--s-2) 0;letter-spacing:.2px}
.issue-hero__subtitle{font-size:15px;color:var(--text-secondary);max-width:720px}

/* === TL;DR 高亮卡 === */
.tldr-card{border:1px solid rgba(96,165,250,.28);border-radius:var(--r-lg);
  background:linear-gradient(135deg,rgba(96,165,250,.09),rgba(34,211,238,.025));
  padding:var(--s-3) var(--s-3);margin:var(--s-4) 0;box-shadow:var(--shadow-1)}
.tldr-card__label{font-family:var(--font-display);font-size:12px;font-weight:700;
  letter-spacing:1px;color:var(--accent);margin-bottom:var(--s-2)}
.tldr-card__list{list-style:none;margin:0}
.tldr-card__item{display:flex;gap:14px;align-items:baseline;margin:11px 0;
  font-size:14px;line-height:1.65;color:var(--text-body)}
.tldr-card__num{font-family:var(--font-display);font-weight:700;color:var(--cyan);
  flex:0 0 26px;font-size:13px}

/* === 紧凑横向胶囊目录条（窄屏显示） === */
.toc-bar{display:none;flex-wrap:wrap;align-items:center;gap:6px;
  padding:12px 0;margin-bottom:var(--s-4);
  border-top:1px solid var(--border-subtle);border-bottom:1px solid var(--border-subtle)}
.toc-bar__label{font-size:11.5px;color:var(--text-muted);margin-right:6px;letter-spacing:.5px}
.toc-bar__link{font-size:12.5px;color:var(--text-secondary);padding:5px 11px;
  border:1px solid var(--border-subtle);border-radius:999px;white-space:nowrap;
  transition:color .16s var(--ease),border-color .16s var(--ease),transform .16s var(--ease)}
.toc-bar__link:hover{color:var(--accent);border-color:var(--border-default);
  text-decoration:none;transform:translateY(-2px)}

/* === 章节标题 === */
.section-block{margin:var(--s-section) 0}
.section-block:first-of-type{margin-top:var(--s-4)}
.section-heading{display:flex;align-items:baseline;justify-content:space-between;
  gap:var(--s-2);padding-bottom:var(--s-2);margin-bottom:var(--s-3);
  border-bottom:1px solid var(--border-subtle)}
.section-heading__title{font-family:var(--font-display);font-size:clamp(19px,2.4vw,24px);
  color:var(--text-primary);scroll-margin-top:80px;letter-spacing:.2px}
.section-heading__meta{font-size:11.5px;color:var(--text-muted);white-space:nowrap}

/* === 正文排版元素 === */
p{font-size:15px;margin:var(--s-2) 0}
h3{font-family:var(--font-display);font-size:16px;color:var(--text-primary);
  margin:var(--s-4) 0 var(--s-2)}
h4{font-size:14px;color:var(--text-secondary);margin:var(--s-3) 0 var(--s-1)}
ul,ol{margin:var(--s-1) 0 var(--s-2) 22px;font-size:14px}
li{margin:6px 0;line-height:1.7}
hr{border:0;border-top:1px solid var(--border-subtle);margin:var(--s-4) 0}
blockquote{background:var(--bg-surface);border:1px solid var(--border-subtle);
  border-left:2px solid var(--accent);border-radius:0 var(--r-sm) var(--r-sm) 0;
  padding:12px 18px;margin:var(--s-2) 0;color:var(--text-secondary);font-size:13.5px}
blockquote p{margin:4px 0;font-size:13.5px}
code,.inline-code{font-family:"SFMono-Regular",Consolas,"Liberation Mono",monospace;
  background:var(--bg-elevated);border:1px solid var(--border-subtle);
  padding:1px 6px;border-radius:var(--r-sm);font-size:12.5px;color:var(--cyan)}

/* === 状态药丸：12% 底 + 25% 描边 + 亮字 === */
.pill{display:inline-block;font-size:11px;line-height:1.1;font-weight:650;
  padding:5px 10px;border-radius:999px;white-space:nowrap;vertical-align:middle}
.pill--confirmed{background:rgba(63,185,80,.12);border:1px solid rgba(63,185,80,.25);color:#7ee787}
.pill--likely{background:rgba(227,153,49,.12);border:1px solid rgba(227,153,49,.25);color:#e8b862}
.pill--pending{background:rgba(248,81,73,.12);border:1px solid rgba(248,81,73,.25);color:#ff8a82}
.pill--muted{background:rgba(139,149,165,.12);border:1px solid rgba(139,149,165,.25);color:#9aa5b4}

/* === 精选三级权重卡片 === */
.news-list{display:flex;flex-direction:column;gap:var(--s-2)}
.news-card{background:var(--bg-surface);border:1px solid var(--border-subtle);
  border-radius:var(--r-md);padding:var(--s-3);
  transition:border-color .16s var(--ease),transform .16s var(--ease),box-shadow .16s var(--ease)}
.news-card:hover{border-color:var(--border-default);transform:translateY(-2px);box-shadow:var(--shadow-1)}
.news-card__head{display:flex;align-items:baseline;justify-content:space-between;gap:var(--s-2);margin-bottom:var(--s-2)}
.news-card__title{font-family:var(--font-display);font-size:15.5px;color:var(--text-primary);
  line-height:1.5;font-weight:650}
.news-card__idx{font-family:var(--font-display);color:var(--accent);font-weight:700;margin-right:8px}
.news-card__body{font-size:14px;color:var(--text-body);line-height:1.72}
.news-card__why{margin-top:var(--s-2);font-size:13.5px;color:var(--text-secondary);
  background:var(--bg-elevated);border:1px solid var(--border-subtle);
  border-radius:var(--r-sm);padding:10px 14px}
.news-card__why-label{color:var(--cyan);font-weight:650;margin-right:8px}
.news-card__meta{display:flex;flex-wrap:wrap;gap:6px 18px;margin-top:var(--s-2);
  padding-top:var(--s-2);border-top:1px solid var(--border-subtle);
  font-size:11.5px;color:var(--text-muted)}

/* === 表格：防灾难（左对齐 / 无纵向嵌套滚动 / 短列防折行） === */
.table-wrap{overflow-x:auto;border:1px solid var(--border-subtle);
  border-radius:var(--r-md);background:var(--bg-surface);margin:var(--s-2) 0}
.data-table{width:100%;border-collapse:collapse;font-size:12.8px;text-align:left}
.data-table th,.data-table td{padding:9px 12px;text-align:left;vertical-align:top;
  border-bottom:1px solid var(--border-subtle)}
.data-table th{background:var(--bg-elevated);color:var(--text-secondary);
  font-weight:650;position:sticky;top:0;white-space:nowrap;z-index:1}
.data-table tbody tr:nth-child(even){background:rgba(255,255,255,.018)}
.data-table tbody tr:hover{background:rgba(96,165,250,.055)}
.data-table td:nth-child(2){color:var(--text-body)}
.col-nowrap{white-space:nowrap}
.col-id{font-family:var(--font-display);font-weight:650;color:var(--accent)}
.cell-list{list-style:none;margin:0;padding:0}
.cell-list li{position:relative;padding-left:14px;margin:3px 0;line-height:1.55}
.cell-list li:before{content:"";position:absolute;left:0;top:.62em;width:4px;height:4px;
  border-radius:50%;background:var(--accent)}
.cell-muted{display:block;margin-top:5px;font-size:11.5px;color:var(--text-muted)}

/* === raw HTML 视觉块（生成器原样透传，仅在此统一着色） === */
.has-banner{background:linear-gradient(90deg,rgba(63,185,80,.13),rgba(63,185,80,.02));
  border:1px solid rgba(63,185,80,.28);border-radius:var(--r-md);
  padding:var(--s-3);margin:var(--s-3) 0;font-size:14px;line-height:1.7}
.nod-banner{background:linear-gradient(90deg,rgba(139,149,165,.13),rgba(139,149,165,.02));
  border:1px solid var(--border-default);border-radius:var(--r-md);
  padding:var(--s-3);margin:var(--s-3) 0;font-size:14px;line-height:1.7}
.pvp{background:var(--bg-surface);border:1px solid var(--border-subtle);
  border-radius:var(--r-md);padding:var(--s-3);margin:var(--s-3) 0}
.pvp h3{margin:0 0 var(--s-2)}
.bar-row{display:flex;align-items:center;gap:10px;margin:7px 0;font-size:12px}
.bar-name{flex:0 0 190px;color:var(--text-secondary);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bar-track{flex:1 1 auto;height:8px;border-radius:999px;background:var(--bg-elevated);overflow:hidden}
.bar-fill{display:block;height:100%;border-radius:999px;
  background:linear-gradient(90deg,var(--accent),var(--cyan))}
.bar-val{flex:0 0 58px;text-align:right;color:var(--text-primary);font-family:var(--font-display)}
details{background:var(--bg-surface);border:1px solid var(--border-subtle);
  border-radius:var(--r-md);padding:12px 16px;margin:var(--s-2) 0}
summary{cursor:pointer;color:var(--accent);font-size:13.5px;font-weight:600;outline:none}
summary:hover{color:var(--cyan)}
details[open] summary{margin-bottom:var(--s-2);padding-bottom:var(--s-1);border-bottom:1px solid var(--border-subtle)}

/* === 页面最底端：Colophon 声明（降权脚注化） === */
.site-footer{border-top:1px solid var(--border-subtle);margin-top:var(--s-section);
  background:var(--bg-surface)}
.site-footer__inner{max-width:1120px;margin:0 auto;padding:var(--s-4) var(--s-3) var(--s-3);
  color:var(--text-footnote);font-size:11.5px;line-height:1.7}
.site-colophon__meta{display:flex;flex-wrap:wrap;gap:4px 20px;margin-bottom:var(--s-2)}
.site-colophon__label{color:var(--text-muted)}
.site-colophon__disclaimer{margin:var(--s-2) 0;color:var(--text-footnote)}
.site-colophon__details{margin:var(--s-2) 0;background:transparent;border:0;padding:6px 0}
.site-colophon__summary{color:var(--text-muted);font-size:11.5px;font-weight:400}
.site-colophon__log{color:var(--text-footnote);font-size:11.5px;line-height:1.75;padding-top:6px}
.site-colophon__log div{margin:3px 0}
.site-footer__bar{display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px;
  margin-top:var(--s-3);padding-top:var(--s-2);border-top:1px solid var(--border-subtle);
  color:var(--text-footnote);font-size:11px}

/* === 首页专用 === */
.home-hero{margin-bottom:var(--s-4)}
.home-hero__title{font-family:var(--font-display);font-size:clamp(30px,4vw,42px);
  color:var(--text-primary);letter-spacing:.4px}
.home-hero__desc{color:var(--text-secondary);font-size:15px;margin-top:var(--s-1);max-width:760px}
.stats-strip{display:flex;gap:var(--s-2);flex-wrap:wrap;margin:var(--s-3) 0}
.stat-card{background:var(--bg-surface);border:1px solid var(--border-subtle);
  border-radius:var(--r-md);padding:14px 18px;min-width:104px;flex:1 1 auto}
.stat-card__val{font-family:var(--font-display);font-size:24px;font-weight:700;
  color:var(--accent);line-height:1.2}
.stat-card__label{font-size:11.5px;color:var(--text-muted);margin-top:2px}
.hero-card{display:flex;align-items:flex-end;justify-content:space-between;gap:var(--s-3);
  border:1px solid rgba(96,165,250,.30);border-radius:var(--r-lg);
  background:linear-gradient(135deg,rgba(96,165,250,.085),rgba(34,211,238,.02));
  padding:var(--s-4);box-shadow:0 8px 34px rgba(96,165,250,.10)}
.hero-card__content{min-width:0}
.hero-card__eyebrow{font-size:12px;color:var(--cyan);letter-spacing:.5px;
  display:flex;align-items:center;gap:8px}
.hero-card__pulse{width:6px;height:6px;border-radius:50%;background:var(--cyan);
  box-shadow:0 0 0 4px rgba(34,211,238,.12);animation:pulse 2.4s var(--ease) infinite}
@keyframes pulse{0%,100%{box-shadow:0 0 0 4px rgba(34,211,238,.12)}50%{box-shadow:0 0 0 7px rgba(34,211,238,.04)}}
.hero-card__title{font-family:var(--font-display);font-size:clamp(20px,2.6vw,27px);
  color:var(--text-primary);margin:var(--s-2) 0;line-height:1.35}
.hero-card__summary{font-size:13.5px;color:var(--text-secondary);max-width:720px}
.hero-card__meta{display:flex;flex-wrap:wrap;gap:8px;margin-top:var(--s-2);
  font-size:11.5px;color:var(--text-muted)}
.btn-primary{flex:0 0 auto;display:inline-flex;align-items:center;gap:8px;
  padding:12px 24px;font-size:14px;font-weight:650;color:#04121f;text-decoration:none;
  border-radius:var(--r-md);background:linear-gradient(135deg,#60a5fa,#22d3ee);
  transition:transform .16s var(--ease),filter .16s var(--ease)}
.btn-primary:hover{color:#04121f;text-decoration:none;transform:translateY(-2px);filter:brightness(1.08)}
.archive-toolbar{margin:var(--s-3) 0 var(--s-2)}
.search-box{width:100%;max-width:360px;background:var(--bg-surface);
  border:1px solid var(--border-subtle);border-radius:var(--r-sm);
  padding:9px 14px;color:var(--text-body);font-size:13px;outline:none}
.search-box:focus{border-color:var(--accent)}
.search-box::placeholder{color:var(--text-muted)}
.month-group{border:1px solid var(--border-subtle);border-radius:var(--r-md);
  background:var(--bg-surface);margin-bottom:var(--s-2);overflow:hidden}
.month-group__summary{display:flex;align-items:center;justify-content:space-between;
  cursor:pointer;padding:14px 18px;color:var(--text-primary);font-weight:600;font-size:14px}
.month-group__summary::-webkit-details-marker{color:var(--accent)}
.month-group__count{font-size:11.5px;color:var(--text-muted);font-weight:400}
.archive-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));
  gap:var(--s-2);padding:0 18px 18px}
.archive-card{display:flex;flex-direction:column;background:var(--bg-elevated);
  border:1px solid var(--border-subtle);border-radius:var(--r-md);padding:var(--s-2) var(--s-3);
  text-decoration:none;transition:border-color .16s var(--ease),transform .16s var(--ease)}
.archive-card:hover{border-color:var(--accent);text-decoration:none;transform:translateY(-2px)}
.archive-card__date{font-size:11.5px;color:var(--text-muted)}
.archive-card__title{font-family:var(--font-display);font-size:15px;color:var(--text-primary);
  margin:6px 0;line-height:1.45}
.archive-card__excerpt{font-size:12.5px;color:var(--text-secondary);line-height:1.55;
  display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.archive-card__footer{display:flex;align-items:center;justify-content:space-between;
  gap:8px;margin-top:auto;padding-top:var(--s-2);font-size:11px;color:var(--text-muted)}
.archive-card__cta{color:var(--accent)}
.archive-dot{display:inline-block;width:6px;height:6px;border-radius:50%;
  background:var(--cyan);margin-right:6px;vertical-align:middle}
.site-section-label{font-family:var(--font-display);font-size:clamp(19px,2.4vw,23px);
  color:var(--text-primary);margin:var(--s-4) 0 var(--s-2)}

@media(prefers-reduced-motion:reduce){
  *{animation:none !important;transition:none !important;scroll-behavior:auto !important}}
@media(max-width:1080px){
  .issue-layout{display:block;max-width:1120px}
  .toc-rail{display:none}
  .toc-bar{display:flex}
}
@media(max-width:640px){
  .page-view{padding:var(--s-4) var(--s-2) var(--s-section)}
  .site-header__inner{padding:0 var(--s-2)}
  .hero-card{flex-direction:column;align-items:flex-start}
  .archive-grid{grid-template-columns:1fr;padding:0 12px 12px}
  .bar-name{flex-basis:120px}
  .toc-bar{gap:5px}
}
"""


def ds_dot(flag):
    """常态状态（今日有 D）用极简 6px 色点，不用高亮大徽章。"""
    if flag is True:
        return '<span class="archive-dot" title="今日有 D"></span>'
    return ""


def render_hl(meta, limit=3):
    hl = (meta.get("highlights") or [])[:limit]
    if not hl:
        return ""
    return "".join("<li>%s</li>" % html.escape(t) for t in hl)


def build_index(days, out_path):
    total_items = sum(d["meta"]["counts"].get("items", 0) for d in days)
    latest = days[0] if days else None
    span = "%s ~ %s" % (days[-1]["date"], days[0]["date"]) if days else "—"
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    p = []
    p.append('<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="UTF-8">')
    p.append('<meta name="viewport" content="width=device-width,initial-scale=1.0">')
    p.append('<title>AI 日报 · 每日 AI Coding 与具身智能动态</title>')
    p.append('<meta name="description" content="每日追踪 AI Coding 与具身智能领域动态，'
             '含社区一手信源验证、DeepSeek 专项、三口径模型能力评分与价格表。">')
    p.append("<style>%s</style>\n</head>\n<body>" % CSS)

    # 顶栏
    p.append('<header class="site-header"><div class="site-header__inner">')
    p.append('<a class="site-brand" href="/"><span class="site-brand__dot"></span>AI 日报</a>')
    p.append('<div class="site-header__actions">')
    p.append('<a class="header-btn" href="#latest">最新一期</a>')
    p.append('<a class="header-btn" href="#archive">往期归档</a>')
    p.append('</div></div></header>')

    p.append('<main class="page-view"><div class="wide-bleed fade-up">')

    # 首页 Hero
    p.append('<section class="home-hero" id="top">')
    p.append('<h1 class="home-hero__title">AI 日报</h1>')
    p.append('<p class="home-hero__desc">每日一手核验的 AI 模型、编码工具链与具身智能动态简报。</p>')
    p.append('<div class="stats-strip tabular">')
    p.append('<div class="stat-card"><div class="stat-card__val">%d</div><div class="stat-card__label">已发期数</div></div>' % len(days))
    p.append('<div class="stat-card"><div class="stat-card__val">%d</div><div class="stat-card__label">累计条目</div></div>' % total_items)
    p.append('<div class="stat-card"><div class="stat-card__val">%s</div><div class="stat-card__label">最新一期</div></div>'
             % (latest["date"][5:] if latest else "—"))
    p.append('<div class="stat-card"><div class="stat-card__val">3</div><div class="stat-card__label">评分数据源</div></div>')
    p.append('</div>')

    if latest:
        hl = latest["meta"]["highlights"] or []
        title = hl[0] if hl else "最新一期 AI 日报"
        summary = " · ".join(hl[:3]) if hl else "AI Coding、具身智能与一手多源核验"
        p.append('<article class="hero-card" id="latest"><div class="hero-card__content">')
        p.append('<div class="hero-card__eyebrow tabular"><span class="hero-card__pulse"></span>最新一期 · %s</div>'
                 % latest["date"])
        p.append('<h2 class="hero-card__title">%s</h2>' % html.escape(title))
        p.append('<p class="hero-card__summary">%s</p>' % html.escape(summary))
        n = latest["meta"]["counts"].get("items", 0)
        mins = max(6, round(n * 0.8))
        p.append('<div class="hero-card__meta tabular"><span>第 %d 期</span><span>·</span>'
                 '<span>%d 条核验</span><span>·</span><span>约 %d 分钟阅读</span>%s</div>'
                 % (len(days), n, mins, ds_dot(latest["meta"]["deepseek"])))
        p.append('</div><a class="btn-primary" href="/%s">阅读今日日报 →</a></article>' % latest["date"])
    p.append('</section>')

    # 往期归档：按年-月分组折叠，默认展开近 2 个月
    if days:
        p.append('<section id="archive">')
        p.append('<h2 class="site-section-label">往期归档</h2>')
        p.append('<div class="archive-toolbar"><input id="archive-search" class="search-box" '
                 'type="search" placeholder="搜索日期 / 标题 / 期号…" aria-label="搜索往期"></div>')
        groups = {}
        for rec in days:
            groups.setdefault(rec["date"][:7], []).append(rec)
        for gi, (ym, recs) in enumerate(sorted(groups.items(), reverse=True)):
            open_attr = " open" if gi < 2 else ""
            y, m = ym.split("-")
            p.append('<details class="month-group"%s><summary class="month-group__summary">'
                     '<span>%s 年 %s 月</span><span class="month-group__count tabular">%d 期</span>'
                     '</summary>' % (open_attr, y, m, len(recs)))
            p.append('<div class="archive-grid">')
            for rec in recs:
                hls = rec["meta"]["highlights"] or []
                ctitle = hls[0] if hls else ("AI 日报 · " + rec["date"])
                excerpt = " · ".join(hls[:2]) if hls else "AI Coding、具身智能与一手多源核验"
                n = rec["meta"]["counts"].get("items", 0)
                mins = max(6, round(n * 0.8))
                issue_no = len(days) - days.index(rec)
                p.append('<a class="archive-card" href="/%s">' % rec["date"])
                p.append('<div class="archive-card__date tabular"><span>%s · 第 %d 期</span>%s</div>'
                         % (rec["date"], issue_no, ds_dot(rec["meta"]["deepseek"])))
                p.append('<div class="archive-card__title">%s</div>' % html.escape(ctitle))
                p.append('<p class="archive-card__excerpt">%s</p>' % html.escape(excerpt))
                p.append('<div class="archive-card__footer tabular"><span>%d 条 · %d 分钟</span>'
                         '<span class="archive-card__cta">阅读全文 →</span></div>' % (n, mins))
                p.append('</a>')
            p.append('</div></details>')
        p.append('</section>')

    p.append('</div></main>')

    # 页面最底端 Colophon（非正文、不入目录）
    p.append('<footer id="site-colophon" class="site-footer"><div class="site-footer__inner tabular">')
    p.append('<div class="site-colophon__meta">')
    p.append('<span class="site-colophon__item"><span class="site-colophon__label">生成时间：</span>%s (UTC+8)</span>' % now)
    p.append('<span class="site-colophon__item"><span class="site-colophon__label">覆盖窗口：</span>每日 05:30 — 次日 05:30 CST（严格 24h）</span>')
    p.append('<span class="site-colophon__item"><span class="site-colophon__label">本期侧重：</span>AI Coding、具身智能与一手多源核验</span>')
    p.append('</div>')
    p.append('<p class="site-colophon__disclaimer">免责条款：本期内容由自动化流程结合公开一手资料汇总核验生成，'
             '仅供信息参考与技术交流，不构成任何投资、商业或技术选型承诺；字幕由平台自动生成并已按上下文校正同音错字；'
             '标灰项为窗口内已剔除的旧闻或口径偏差条目，具体细节请以各官方发布页为准。</p>')
    p.append('<details class="site-colophon__details"><summary class="site-colophon__summary">展开数据源与技术核验明细 ▾</summary>')
    p.append('<div class="site-colophon__log">')
    p.append('<div>实时数据源：llm-stats.com / livebench.ai / artificialanalysis.ai / GitHub Trends / B 站 UP 主字幕（按当期视频数与字幕行数计）等。</div>')
    p.append('<div>核验方法论：一手官方源日期强核验 + 社区 ≥2 独立源交叉印证 + 矛盾自检；官网横幅 / 版权年份 / 无日期摘要不作发布依据。</div>')
    p.append('<div>覆盖区间：%s　|　构建于 %s　|　全站样式由 scripts/build.py 的 CSS 常量统一提供。</div>' % (span, now))
    p.append('</div></details>')
    p.append('<div class="site-footer__bar"><span>AI 日报 · 自动化生成并部署于 Cloudflare Pages · 每日更新</span>'
             '<span>构建版本 %s</span></div>' % datetime.date.today().isoformat())
    p.append('</div></footer>')

    # 搜索脚本（纯前端过滤，不干扰折叠）
    p.append('<script>document.getElementById("archive-search").addEventListener("input",function(e){'
             'var q=e.target.value.trim().toLowerCase();'
             'document.querySelectorAll(".archive-card").forEach(function(c){'
             'c.style.display=c.textContent.toLowerCase().indexOf(q)>-1?"":"none";});'
             'document.querySelectorAll(".month-group").forEach(function(g){'
             'var v=0;g.querySelectorAll(".archive-card").forEach(function(c){'
             'if(c.style.display!=="none")v++;});g.style.display=v?"":"none";});});</script>')
    p.append('</body>\n</html>')

    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(p))


def build_latest_redirect(latest_date, out_path):
    doc = ('<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="UTF-8">\n'
           '<meta http-equiv="refresh" content="0;url=./%s.html">\n'
           '<title>跳转至最新一期</title>\n</head>\n<body>\n'
           '<p>正在跳转至最新一期：<a href="./%s.html">%s</a></p>\n</body>\n</html>\n'
           % (latest_date, latest_date, latest_date))
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(doc)


# ---------------------------------------------------------------- 主流程

def git_commit_push():
    """提交 public/ 与 md/ 的变更并推送到 origin/main。失败不致命，仅告警。"""
    import subprocess
    try:
        subprocess.run(["git", "add", "-A"], cwd=ROOT, check=True,
                       capture_output=True)
        st = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT,
                            capture_output=True, text=True)
        if not st.stdout.strip():
            print("  · 无内容变更，跳过 git 提交")
            return True
        subprocess.run(["git", "commit", "-q", "-m",
                        "v2 设计系统重构：首页与全站日报样式统一由 build.py CSS 真源提供"], cwd=ROOT,
                       check=True, capture_output=True)
        push = subprocess.run(["git", "push", "origin", "main"], cwd=ROOT,
                              capture_output=True, text=True, timeout=120)
        if push.returncode == 0:
            print("  ✓ 已推送到 GitHub（Cloudflare Pages 将自动重新部署）")
            return True
        else:
            print("  ! git push 失败（可能需交互凭据或网络问题）：")
            print("    " + (push.stderr or push.stdout).strip().splitlines()[-1])
            return False
    except Exception as e:  # noqa
        print("  ! git 操作异常：%s" % e)
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.dirname(ROOT),
                    help="日报源目录（默认为仓库上一级目录）")
    ap.add_argument("--push", action="store_true",
                    help="构建完成后自动 git 提交并推送到 GitHub（触发 Pages 自动部署）")
    args = ap.parse_args()
    src = os.path.abspath(args.src)

    os.makedirs(PUBLIC, exist_ok=True)
    os.makedirs(MDDIR, exist_ok=True)

    print("源目录：%s" % src)
    days = collect(src)
    if not days:
        print("未找到任何 AI日报_YYYY-MM-DD.html，终止。")
        return 1

    for rec in days:
        with open(rec["html"], encoding="utf-8") as fh:
            body = fh.read()
        out_html = os.path.join(PUBLIC, rec["date"] + ".html")
        with open(out_html, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(inject_canonical_css(body))
        if rec["md"]:
            shutil.copyfile(rec["md"], os.path.join(MDDIR, rec["date"] + ".md"))
        d = rec["meta"]["deepseek"]
        print("  + %s %s  条目 %-3s  D:%s" % (
            rec["date"], rec["weekday"], rec["meta"]["counts"].get("items", "?"),
            "有" if d else ("无" if d is False else "?")))

    build_index(days, os.path.join(PUBLIC, "index.html"))
    build_latest_redirect(days[0]["date"], os.path.join(PUBLIC, "latest.html"))

    with open(os.path.join(ROOT, "archive.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump([{"date": r["date"], "weekday": r["weekday"],
                    "deepseek": r["meta"]["deepseek"],
                    "items": r["meta"]["counts"].get("items"),
                    "highlights": r["meta"]["highlights"]} for r in days],
                  fh, ensure_ascii=False, indent=2)

    print("\n完成：%d 期，索引 public/index.html（v2 设计系统）" % len(days))

    if args.push:
        print("— 自动发布到 GitHub —")
        git_commit_push()

    return 0


if __name__ == "__main__":
    sys.exit(main())
