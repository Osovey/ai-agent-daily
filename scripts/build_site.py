#!/usr/bin/env python3
"""
Build root README.md, static zero-CDN GitHub Pages website (docs/), and RSS feed (docs/feed.xml).
Supports daily digests (Mon-Fri), weekly Top-5 rollups (Sun), evergreen guides,
instant client-side search, dark/light theme, and one-click shareable summary copy.
100% Python standard library.
"""

from __future__ import annotations

import datetime as dt
import email.utils
import html
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DAILY_DIR = ROOT / "daily"
WEEKLY_DIR = ROOT / "weekly"
GUIDES_DIR = ROOT / "guides"
DOCS_DIR = ROOT / "docs"

SITE_TITLE = "AI & Agent Daily"
SITE_SUBTITLE = "工作日 08:00 精选 60% Agent 实战技巧与开源工具 + 40% LLM/Agent 前沿研究，周日汇总本周 Top 5 周报"


def parse_markdown_doc(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8")
    meta = {}
    body = raw
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, flags=re.S)
    if m:
        fm_text, body = m.group(1), m.group(2).strip()
        for line in fm_text.splitlines():
            if ":" not in line:
                continue
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip()
            if v.startswith("[") and v.endswith("]"):
                meta[k] = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
            else:
                meta[k] = v.strip("'\"")

    if "title" not in meta:
        h1 = re.search(r"^#\s+(.+)$", body, flags=re.M)
        meta["title"] = h1.group(1).strip() if h1 else path.stem
    if "date" not in meta:
        meta["date"] = path.stem
    if "summary" not in meta:
        first_p = re.sub(r"[#>*`\[\]]", "", body).strip().splitlines()
        meta["summary"] = next((l.strip() for l in first_p if len(l.strip()) > 12), meta["title"])[:110]
    if "tags" not in meta or not isinstance(meta["tags"], list):
        meta["tags"] = []

    # Extract top quick-read bullets under "## ⚡ ..." for one-click share summary
    quick_bullets = []
    qm = re.search(r"^##\s+⚡[^\n]*\n(.*?)(?:\n##\s+|\Z)", body, flags=re.M | re.S)
    if qm:
        for bl in qm.group(1).splitlines():
            bl_s = bl.strip()
            if re.match(r"^[-*+]\s+", bl_s):
                clean_b = re.sub(r"^[-*+]\s+", "", bl_s)
                clean_b = re.sub(r"\*\*([^*]+)\*\*", r"\1", clean_b)
                clean_b = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", clean_b)
                quick_bullets.append(clean_b)

    return {
        "path": path,
        "rel_path": path.relative_to(ROOT).as_posix(),
        "slug": path.stem,
        "date": str(meta["date"]),
        "week": str(meta.get("week", path.stem)),
        "title": str(meta["title"]),
        "summary": str(meta["summary"]),
        "tags": meta["tags"],
        "quick_bullets": quick_bullets,
        "body": body,
    }


def render_inline(text: str) -> str:
    text = html.escape(text)
    code_slots = []

    def _stash_code(match):
        code_slots.append(f"<code>{match.group(1)}</code>")
        return f"\x00CODE{len(code_slots) - 1}\x00"

    text = re.sub(r"`([^`]+)`", _stash_code, text)
    text = re.sub(
        r"\[([^\]]+)\]\((https?://[^\)]+|/[^\)]+|\.{1,2}/[^\)]+)\)",
        r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>',
        text,
    )
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", text)
    for idx, snippet in enumerate(code_slots):
        text = text.replace(f"\x00CODE{idx}\x00", snippet)
    return text


def md_to_html(md: str) -> str:
    lines = md.splitlines()
    out = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            code_lines = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            code_escaped = html.escape("\n".join(code_lines))
            lang_badge = f'<span class="code-lang">{html.escape(lang)}</span>' if lang else ""
            out.append(
                f'<div class="code-wrap">{lang_badge}'
                f'<button class="copy-btn" onclick="copyCode(this)">复制</button>'
                f"<pre><code>{code_escaped}</code></pre></div>"
            )
            continue

        if re.match(r"^[-*_]{3,}$", stripped):
            out.append("<hr />")
            i += 1
            continue

        hm = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if hm:
            lvl = len(hm.group(1))
            out.append(f"<h{lvl}>{render_inline(hm.group(2).strip())}</h{lvl}>")
            i += 1
            continue

        if "|" in stripped and i + 1 < n and re.match(r"^\|?[\s:\-|]+\|?$", lines[i + 1].strip()):
            header_cells = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            body_rows = []
            while i < n and "|" in lines[i] and lines[i].strip():
                body_rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            ths = "".join(f"<th>{render_inline(c)}</th>" for c in header_cells)
            trs = "".join(
                "<tr>" + "".join(f"<td>{render_inline(c)}</td>" for c in row) + "</tr>"
                for row in body_rows
            )
            out.append(f'<div class="table-wrap"><table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table></div>')
            continue

        if stripped.startswith(">"):
            bq_lines = []
            while i < n and lines[i].strip().startswith(">"):
                bq_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            inner = "<br />".join(render_inline(x) for x in bq_lines if x)
            out.append(f"<blockquote>{inner}</blockquote>")
            continue

        if re.match(r"^[-*+]\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*[-*+]\s+", lines[i]):
                item_text = re.sub(r"^\s*[-*+]\s+", "", lines[i])
                items.append(f"<li>{render_inline(item_text)}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue

        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                item_text = re.sub(r"^\s*\d+\.\s+", "", lines[i])
                items.append(f"<li>{render_inline(item_text)}</li>")
                i += 1
            out.append("<ol>" + "".join(items) + "</ol>")
            continue

        p_lines = []
        while i < n and lines[i].strip() and not re.match(r"^(#{1,4}\s|```|>|[-*+]\s|\d+\.\s|[-*_]{3,}$)", lines[i].strip()):
            p_lines.append(lines[i].strip())
            i += 1
        out.append(f"<p>{render_inline(' '.join(p_lines))}</p>")

    return "\n".join(out)


CSS = """
:root {
  --bg: #f8fafc;
  --surface: #ffffff;
  --surface-2: #f1f5f9;
  --border: #e2e8f0;
  --text: #0f172a;
  --muted: #475569;
  --faint: #64748b;
  --accent: #2563eb;
  --accent-bg: #eff6ff;
  --weekly: #7c3aed;
  --weekly-bg: #f5f3ff;
  --code-bg: #0f172a;
  --code-fg: #e2e8f0;
}
[data-theme="dark"] {
  --bg: #0b1120;
  --surface: #111827;
  --surface-2: #1e293b;
  --border: #28354e;
  --text: #f1f5f9;
  --muted: #cbd5e1;
  --faint: #94a3b8;
  --accent: #60a5fa;
  --accent-bg: #172554;
  --weekly: #c4b5fd;
  --weekly-bg: #2e1065;
  --code-bg: #020617;
  --code-fg: #e2e8f0;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Segoe UI", sans-serif;
  line-height: 1.72;
  -webkit-font-smoothing: antialiased;
}
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.nav {
  position: sticky; top: 0; z-index: 20;
  background: var(--surface); border-bottom: 1px solid var(--border);
  backdrop-filter: blur(8px);
}
.nav-inner {
  max-width: 920px; margin: 0 auto; padding: 12px 20px;
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
}
.brand { font-weight: 700; font-size: 16px; color: var(--text); display: flex; align-items: center; gap: 8px; }
.brand-dot { width: 10px; height: 10px; border-radius: 999px; background: var(--accent); display: inline-block; }
.nav-links { display: flex; align-items: center; gap: 14px; font-size: 14px; }
.theme-btn, .share-btn {
  border: 1px solid var(--border); background: var(--surface-2); color: var(--text);
  border-radius: 8px; padding: 5px 11px; font-size: 13px; cursor: pointer; font-weight: 500;
}
.share-btn { background: var(--accent-bg); color: var(--accent); border-color: transparent; }
.share-btn:hover { opacity: 0.9; }
.container { max-width: 920px; margin: 0 auto; padding: 28px 20px 64px; }
.hero {
  background: var(--surface); border: 1px solid var(--border); border-radius: 16px;
  padding: 28px; margin-bottom: 24px;
}
.hero h1 { margin: 0 0 8px; font-size: 28px; line-height: 1.25; }
.hero p { margin: 0 0 18px; color: var(--muted); font-size: 15px; }
.search-box {
  width: 100%; padding: 11px 14px; border-radius: 10px;
  border: 1px solid var(--border); background: var(--bg); color: var(--text);
  font-size: 14px; outline: none;
}
.search-box:focus { border-color: var(--accent); }
.section-title {
  font-size: 13px; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase;
  color: var(--faint); margin: 28px 0 12px;
}
.card {
  background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
  padding: 20px 22px; margin-bottom: 14px; transition: border-color 0.15s;
}
.card:hover { border-color: var(--accent); }
.card-meta { font-size: 12.5px; color: var(--faint); display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 6px; }
.top-bar { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }
.tag {
  background: var(--accent-bg); color: var(--accent); font-size: 11.5px;
  padding: 2px 8px; border-radius: 999px; font-weight: 600;
}
.tag-weekly { background: var(--weekly-bg); color: var(--weekly); }
.card h2, .card h3 { margin: 0 0 8px; font-size: 18px; line-height: 1.4; }
.card p { margin: 0; color: var(--muted); font-size: 14.5px; }
.article {
  background: var(--surface); border: 1px solid var(--border); border-radius: 16px;
  padding: 30px 32px;
}
.article h1 { font-size: 26px; margin: 0 0 16px; line-height: 1.35; }
.article h2 { font-size: 19px; margin: 28px 0 12px; padding-bottom: 6px; border-bottom: 1px solid var(--border); }
.article h3 { font-size: 16px; margin: 20px 0 8px; }
.article p { margin: 0 0 14px; color: var(--text); font-size: 15px; }
.article ul, .article ol { margin: 0 0 16px; padding-left: 22px; }
.article li { margin-bottom: 8px; font-size: 15px; }
.article blockquote {
  margin: 16px 0; padding: 12px 16px; border-left: 4px solid var(--accent);
  background: var(--surface-2); border-radius: 0 10px 10px 0; color: var(--muted); font-size: 14.5px;
}
.article code {
  background: var(--surface-2); padding: 2px 6px; border-radius: 5px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.9em;
}
.code-wrap { position: relative; margin: 16px 0; }
.code-wrap pre {
  background: var(--code-bg); color: var(--code-fg); padding: 16px; border-radius: 10px;
  overflow-x: auto; margin: 0; font-size: 13.5px; line-height: 1.6;
}
.code-wrap pre code { background: transparent; padding: 0; color: inherit; }
.copy-btn {
  position: absolute; top: 8px; right: 10px; font-size: 12px;
  background: #334155; color: #f8fafc; border: none; border-radius: 6px;
  padding: 4px 9px; cursor: pointer;
}
.code-lang {
  position: absolute; top: 10px; left: 14px; font-size: 11px; color: #94a3b8;
  font-family: ui-monospace, monospace; text-transform: uppercase;
}
.code-lang ~ pre { padding-top: 34px; }
.table-wrap { overflow-x: auto; margin: 16px 0; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th, td { border: 1px solid var(--border); padding: 9px 12px; text-align: left; }
th { background: var(--surface-2); font-weight: 600; }
.pager { display: flex; justify-content: space-between; gap: 12px; margin-top: 22px; flex-wrap: wrap; }
.btn {
  display: inline-block; padding: 8px 14px; border-radius: 9px;
  border: 1px solid var(--border); background: var(--surface); color: var(--text); font-size: 14px;
}
.btn:hover { border-color: var(--accent); text-decoration: none; }
.footer { text-align: center; color: var(--faint); font-size: 13px; margin-top: 36px; }
@media (max-width: 640px) {
  .article { padding: 20px 18px; }
  .hero { padding: 20px 18px; }
  .hero h1 { font-size: 22px; }
  .article h1 { font-size: 21px; }
}
"""

JS = """
(function() {
  const saved = localStorage.getItem('theme');
  if (saved) document.documentElement.setAttribute('data-theme', saved);
})();
function toggleTheme() {
  const cur = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', cur);
  localStorage.setItem('theme', cur);
}
function copyCode(btn) {
  const code = btn.parentElement.querySelector('pre code').innerText;
  navigator.clipboard.writeText(code).then(() => {
    const old = btn.innerText;
    btn.innerText = '已复制';
    setTimeout(() => btn.innerText = old, 1400);
  });
}
function copyDigestSummary(btn) {
  const raw = document.getElementById('share-summary-data');
  if (!raw) return;
  const payload = JSON.parse(raw.textContent);
  const lines = [payload.header, ''];
  if (payload.bullets && payload.bullets.length) {
    payload.bullets.forEach((b, idx) => lines.push((idx + 1) + '. ' + b));
  } else if (payload.summary) {
    lines.push(payload.summary);
  }
  lines.push('', '完整阅读：' + window.location.href);
  navigator.clipboard.writeText(lines.join('\\n')).then(() => {
    const old = btn.innerText;
    btn.innerText = '已复制摘要';
    setTimeout(() => btn.innerText = old, 1600);
  });
}
"""


def render_page(title: str, body_html: str, root_rel: str, repo_url: str, extra_js: str = "") -> str:
    gh_link = f'<a href="{repo_url}" target="_blank" rel="noopener">GitHub</a>' if repo_url else ""
    issues_link = f'<a href="{repo_url}/issues" target="_blank" rel="noopener">讨论区</a>' if repo_url else ""
    safe_site = html.escape(SITE_TITLE)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)} · {safe_site}</title>
  <link rel="alternate" type="application/rss+xml" title="{safe_site} RSS" href="{root_rel}feed.xml" />
  <style>{CSS}</style>
</head>
<body>
  <header class="nav">
    <div class="nav-inner">
      <a class="brand" href="{root_rel}index.html"><span class="brand-dot"></span>{safe_site}</a>
      <nav class="nav-links">
        <a href="{root_rel}index.html">首页</a>
        <a href="{root_rel}feed.xml">RSS</a>
        {issues_link}
        {gh_link}
        <button class="theme-btn" onclick="toggleTheme()">深/浅色</button>
      </nav>
    </div>
  </header>
  <main class="container">
    {body_html}
    <footer class="footer">
      {safe_site} · 100% 公开外网信源 · 工作日日报 + 周日 Top 5 周报
    </footer>
  </main>
  <script>{JS}\n{extra_js}</script>
</body>
</html>
"""


def build_rss(digests: list[dict], weeklies: list[dict], pages_url: str) -> str:
    base = pages_url.rstrip("/") if pages_url else "https://example.github.io/ai-agent-daily"
    combined = [("daily", d) for d in digests] + [("weekly", w) for w in weeklies]
    combined.sort(key=lambda pair: pair[1]["date"], reverse=True)

    items_xml = []
    for kind, item in combined[:25]:
        if kind == "weekly":
            link = f"{base}/weekly/{item['slug']}.html"
            rss_title = f"[周报 {item['week']}] {item['title']}"
        else:
            link = f"{base}/daily/{item['date']}.html"
            rss_title = f"{item['date']}｜{item['title']}"
        try:
            pub_dt = dt.datetime.strptime(item["date"], "%Y-%m-%d").replace(
                hour=8, tzinfo=dt.timezone(dt.timedelta(hours=8))
            )
            pub_rfc = email.utils.format_datetime(pub_dt)
        except Exception:
            pub_rfc = email.utils.format_datetime(dt.datetime.now(dt.timezone.utc))
        items_xml.append(
            f"""    <item>
      <title>{html.escape(rss_title)}</title>
      <link>{html.escape(link)}</link>
      <guid>{html.escape(link)}</guid>
      <pubDate>{pub_rfc}</pubDate>
      <description>{html.escape(item['summary'])}</description>
    </item>"""
        )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>{html.escape(SITE_TITLE)}</title>
    <link>{html.escape(base)}/</link>
    <description>{html.escape(SITE_SUBTITLE)}</description>
    <language>zh-CN</language>
{chr(10).join(items_xml)}
  </channel>
</rss>
"""


def build_readme(digests: list[dict], weeklies: list[dict], guides: list[dict], repo_slug: str, pages_url: str) -> str:
    lines = [
        f"# {SITE_TITLE} — AI / LLM / Agent 实战与研究雷达",
        "",
        f"> {SITE_SUBTITLE}。严格过滤融资八卦、纯情绪水文与套壳推广，100% 公开外网一手信源，宁缺毋滥。",
        "",
    ]

    if pages_url:
        lines.append(
            f"**在线阅读站（手机友好 + 一键复制摘要）**：{pages_url}  |  **RSS 订阅**：{pages_url.rstrip('/')}/feed.xml  |  **更新提醒**：点击右上角 `Watch -> Custom -> Issues`"
        )
        lines.append("")
    else:
        lines.append(
            "**3 分钟上线说明**：查看 [SETUP.md](SETUP.md)（推送至个人公开仓库 + 配 1 个模型 API Secret + 开启 GitHub Pages，自动启用工作日日报与周日周报）。"
        )
        lines.append("")

    if guides:
        lines.append("## 🧭 置顶常青实战指南")
        lines.append("")
        for g in guides:
            lines.append(f"- **[{g['title']}]({g['rel_path']})** — {g['summary']}")
        lines.append("")

    if digests:
        latest = digests[0]
        lines.append(f"## 🔥 最新一期日报（{latest['date']}）")
        lines.append("")
        lines.append(f"> 完整归档文件：[{latest['rel_path']}]({latest['rel_path']})")
        lines.append("")
        preview = re.sub(r"^(#{1,4})\s+", lambda m: "#" * (len(m.group(1)) + 1) + " ", latest["body"], flags=re.M)
        lines.append(preview)
        lines.append("")

    if weeklies:
        lines.append("## 🏆 每周 Top 5 必看周报（周日 08:00 自动汇总）")
        lines.append("")
        lines.append("| 周次 | 发布日期 | 本周主题 | 阅读 |")
        lines.append("| :--- | :--- | :--- | :--- |")
        for w in weeklies:
            web_link = f" / [网页版]({pages_url.rstrip('/')}/weekly/{w['slug']}.html)" if pages_url else ""
            lines.append(f"| `{w['week']}` | `{w['date']}` | {w['title'].replace('|', '｜')} | [Markdown]({w['rel_path']}){web_link} |")
        lines.append("")

    lines.append("## 📅 工作日日报归档（周一至周五 08:00）")
    lines.append("")
    if digests:
        lines.append("| 日期 | 本期主题 | 核心看点 | 阅读 |")
        lines.append("| :--- | :--- | :--- | :--- |")
        for d in digests:
            web_link = f" / [网页版]({pages_url.rstrip('/')}/daily/{d['date']}.html)" if pages_url else ""
            lines.append(f"| `{d['date']}` | {d['title'].replace('|', '｜')} | {d['summary'].replace('|', '｜')} | [Markdown]({d['rel_path']}){web_link} |")
    else:
        lines.append("_暂无日报，运行首次工作流后将自动生成。_")

    lines.extend(
        [
            "",
            "---",
            "",
            "## ⚙️ 发刊节奏与参与方式",
            "- **周一至周五 08:00（北京时间）**：聚焦 **60% Agent 实用技巧与热门开源工具**（痛点 + 原理 + 可抄命令/Prompt + 避坑）+ **40% LLM/Agent 前沿研究**（工程直觉 + 速览/精读评级）。",
            "- **周六休刊不凑水**；**周日 08:00**：自动提炼「本周 Top 5 必看精华周报」。",
            "- **邮件订阅 & 互动打卡**：点击仓库右上角 **Watch → Custom → Issues** 即可在每期发布时收到提醒，欢迎在对应 Issue 底下交流讨论。",
            "- **自定义信源与过滤词**：直接编辑 [`config/sources.json`](config/sources.json)。",
            "",
        ]
    )
    return "\n".join(lines)


def share_script_block(header: str, summary: str, bullets: list[str]) -> str:
    safe_json = json.dumps(
        {"header": header, "summary": summary, "bullets": bullets},
        ensure_ascii=False,
    ).replace("</", "<\\/")
    return f'<script id="share-summary-data" type="application/json">{safe_json}</script>'


def main():
    repo_slug = os.environ.get("GITHUB_REPOSITORY", "").strip()
    pages_url = ""
    if repo_slug and "/" in repo_slug:
        owner, repo = repo_slug.split("/", 1)
        pages_url = f"https://{owner}.github.io/{repo}/"
    repo_url = f"https://github.com/{repo_slug}" if repo_slug else ""

    digests = []
    if DAILY_DIR.exists():
        for md_file in sorted(DAILY_DIR.rglob("*.md"), reverse=True):
            digests.append(parse_markdown_doc(md_file))
    digests.sort(key=lambda d: d["date"], reverse=True)

    weeklies = []
    if WEEKLY_DIR.exists():
        for md_file in sorted(WEEKLY_DIR.glob("*.md"), reverse=True):
            weeklies.append(parse_markdown_doc(md_file))
    weeklies.sort(key=lambda w: w["date"], reverse=True)

    guides = []
    if GUIDES_DIR.exists():
        for md_file in sorted(GUIDES_DIR.glob("*.md")):
            guides.append(parse_markdown_doc(md_file))

    (ROOT / "README.md").write_text(build_readme(digests, weeklies, guides, repo_slug, pages_url), encoding="utf-8")

    (DOCS_DIR / "daily").mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / "weekly").mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / "guides").mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")

    # Daily pages
    for idx, d in enumerate(digests):
        prev_btn = (
            f'<a class="btn" href="{digests[idx + 1]["date"]}.html">← 上一期（{digests[idx + 1]["date"]}）</a>'
            if idx + 1 < len(digests)
            else "<span></span>"
        )
        next_btn = (
            f'<a class="btn" href="{digests[idx - 1]["date"]}.html">下一期（{digests[idx - 1]["date"]}）→</a>'
            if idx > 0
            else "<span></span>"
        )
        tags_html = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in d["tags"])
        body_html = f"""
        <div class="top-bar">
          <div class="card-meta" style="margin-bottom:0;">
            <a href="../index.html">← 返回首页</a>
            <span>·</span>
            <span>{html.escape(d['date'])}</span>
            {tags_html}
          </div>
          <button class="share-btn" onclick="copyDigestSummary(this)">一键复制分享摘要</button>
        </div>
        {share_script_block(f"{d['date']}｜{d['title']}", d['summary'], d['quick_bullets'])}
        <article class="article">
          {md_to_html(d['body'])}
        </article>
        <div class="pager">{prev_btn}{next_btn}</div>
        """
        (DOCS_DIR / "daily" / f"{d['date']}.html").write_text(
            render_page(f"{d['date']} {d['title']}", body_html, "../", repo_url), encoding="utf-8"
        )

    # Weekly pages
    for idx, w in enumerate(weeklies):
        prev_btn = (
            f'<a class="btn" href="{weeklies[idx + 1]["slug"]}.html">← 上一周（{weeklies[idx + 1]["week"]}）</a>'
            if idx + 1 < len(weeklies)
            else "<span></span>"
        )
        next_btn = (
            f'<a class="btn" href="{weeklies[idx - 1]["slug"]}.html">下一周（{weeklies[idx - 1]["week"]}）→</a>'
            if idx > 0
            else "<span></span>"
        )
        tags_html = "".join(f'<span class="tag tag-weekly">{html.escape(t)}</span>' for t in w["tags"])
        body_html = f"""
        <div class="top-bar">
          <div class="card-meta" style="margin-bottom:0;">
            <a href="../index.html">← 返回首页</a>
            <span>·</span>
            <span>{html.escape(w['week'])} ({html.escape(w['date'])})</span>
            {tags_html}
          </div>
          <button class="share-btn" onclick="copyDigestSummary(this)">一键复制周报摘要</button>
        </div>
        {share_script_block(f"[{w['week']} 周报] {w['title']}", w['summary'], w['quick_bullets'])}
        <article class="article">
          {md_to_html(w['body'])}
        </article>
        <div class="pager">{prev_btn}{next_btn}</div>
        """
        (DOCS_DIR / "weekly" / f"{w['slug']}.html").write_text(
            render_page(f"{w['week']} {w['title']}", body_html, "../", repo_url), encoding="utf-8"
        )

    # Guide pages
    for g in guides:
        tags_html = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in g["tags"])
        body_html = f"""
        <div class="card-meta" style="margin-bottom:14px;">
          <a href="../index.html">← 返回首页</a>
          {tags_html}
        </div>
        <article class="article">
          {md_to_html(g['body'])}
        </article>
        """
        (DOCS_DIR / "guides" / f"{g['slug']}.html").write_text(
            render_page(g["title"], body_html, "../", repo_url), encoding="utf-8"
        )

    # Index page
    guide_cards = []
    for g in guides:
        tags_html = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in g["tags"])
        guide_cards.append(
            f"""<a href="guides/{g['slug']}.html" style="text-decoration:none;color:inherit;display:block;">
              <div class="card">
                <div class="card-meta"><span class="tag">置顶常青指南</span>{tags_html}</div>
                <h3>{html.escape(g['title'])}</h3>
                <p>{html.escape(g['summary'])}</p>
              </div>
            </a>"""
        )

    weekly_cards = []
    for w in weeklies:
        tags_html = "".join(f'<span class="tag tag-weekly">{html.escape(t)}</span>' for t in w["tags"])
        search_blob = html.escape(f"{w['week']} {w['date']} {w['title']} {w['summary']} {' '.join(w['tags'])} {w['body'][:800]}".lower())
        weekly_cards.append(
            f"""<a class="digest-item" data-search="{search_blob}" href="weekly/{w['slug']}.html" style="text-decoration:none;color:inherit;display:block;">
              <div class="card">
                <div class="card-meta"><span class="tag tag-weekly">每周 Top 5</span><span>{html.escape(w['week'])} · {html.escape(w['date'])}</span>{tags_html}</div>
                <h3>{html.escape(w['title'])}</h3>
                <p>{html.escape(w['summary'])}</p>
              </div>
            </a>"""
        )

    digest_cards = []
    for i, d in enumerate(digests):
        tags_html = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in d["tags"])
        latest_badge = '<span class="tag">最新一期</span>' if i == 0 else ""
        search_blob = html.escape(f"{d['date']} {d['title']} {d['summary']} {' '.join(d['tags'])} {d['body'][:800]}".lower())
        digest_cards.append(
            f"""<a class="digest-item" data-search="{search_blob}" href="daily/{d['date']}.html" style="text-decoration:none;color:inherit;display:block;">
              <div class="card">
                <div class="card-meta"><span>{html.escape(d['date'])}</span>{latest_badge}{tags_html}</div>
                <h3>{html.escape(d['title'])}</h3>
                <p>{html.escape(d['summary'])}</p>
              </div>
            </a>"""
        )

    guides_block = f'<div class="section-title">置顶常青指南</div>{"".join(guide_cards)}' if guide_cards else ""
    weeklies_block = (
        f'<div class="section-title">每周 Top 5 必看周报（共 {len(weeklies)} 期）</div>{"".join(weekly_cards)}'
        if weekly_cards
        else ""
    )

    index_body = f"""
    <section class="hero">
      <h1>{html.escape(SITE_TITLE)}</h1>
      <p>{html.escape(SITE_SUBTITLE)}。</p>
      <input id="search" class="search-box" type="search" placeholder="搜索历史日报/周报关键词（如 /grill-me、MCP、Context、开源工具、论文名…）" oninput="filterDigests(this.value)" />
    </section>
    {guides_block}
    {weeklies_block}
    <div class="section-title">工作日日报归档（共 {len(digests)} 期）</div>
    <div id="digest-list">
      {"".join(digest_cards) if digest_cards else '<div class="card"><p>暂无日报，请运行首次工作流生成。</p></div>'}
    </div>
    """
    search_js = """
    function filterDigests(q) {
      const term = (q || '').trim().toLowerCase();
      document.querySelectorAll('.digest-item').forEach(el => {
        const hay = el.getAttribute('data-search') || '';
        el.style.display = !term || hay.includes(term) ? 'block' : 'none';
      });
    }
    """
    (DOCS_DIR / "index.html").write_text(
        render_page("首页", index_body, "", repo_url, extra_js=search_js), encoding="utf-8"
    )
    (DOCS_DIR / "feed.xml").write_text(build_rss(digests, weeklies, pages_url), encoding="utf-8")
    print(f"Built README.md + {len(digests)} daily + {len(weeklies)} weekly + {len(guides)} guides + feed.xml")


if __name__ == "__main__":
    main()
