#!/usr/bin/env python3
"""
Generate the Sunday Weekly Rollup ("本周 Top 5 必看精华周报") by synthesizing
the past 7 days of daily digests into weekly/YYYY-Www.md.
100% Python standard library.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DAILY_DIR = ROOT / "daily"
WEEKLY_DIR = ROOT / "weekly"


def beijing_today() -> dt.date:
    tz = dt.timezone(dt.timedelta(hours=8))
    return dt.datetime.now(tz).date()


WEEKLY_SYSTEM_PROMPT = """你是一名资深 AI / LLM / Agent 技术主编，负责在每周日早上将过去一周的工作日日报提炼成一篇高质量《本周 Top 5 必看精华周报》。

严格遵守以下原则：
1. 【绝对零幻觉】只能综合提炼输入中提供的本周日报内容与原始 URL，严禁编造链接或未出现过的论文/工具。
2. 【去重升维】不要把五篇日报机械拼接！要从全局视角挑出本周含金量最高、最经得起时间检验的 **Top 5**（建议 3 条实用技巧/开源工具 + 2 条高半衰期研究/工程洞察），并提炼 1~2 条跨文章的宏观技术风向。
3. 【纯粹技术风 + 极佳传播性】语言精炼有力，顶部“⚡ 本周速览”提炼 3 条极具洞见的金句；每条 Top 5 保留直达原文链接与核心可执行收获。
4. 【严格输出格式】以如下 YAML Frontmatter 开头（不要用 ```markdown 包裹整篇）：

---
date: YYYY-MM-DD
week: YYYY-Www
title: 18~30 字周报主标题（概括本周最核心的演进主线）
summary: 60~95 字本周精华总览（用于首页卡片、周报归档与 RSS）
tags: [每周Top5, Agent实战, LLM研究]
---

# {YYYY-Www} 周报｜{同上方 title}

## ⚡ 本周速览（3 条核心风向）
- **风向 1**：一句话概括本周实战工具/工作流最值得关注的变化
- **风向 2**：一句话概括本周研究论文/模型进展最关键的共识或突破
- **风向 3**：一句话给出本周最值得记住的反共识工程提醒

## 🏆 本周 Top 5 必看精选
（严格 5 条，按推荐优先级排序；每条包含：标题 + [原文链接](URL) + **入选理由** + **核心收获/直接用法**）

## 🧭 本周趋势观察
用 1~2 段简短文字串联本周多条动态背后的共同主线（例如上下文治理、验证闭环、开源工具演进等），帮读者把零散信息连成知识地图。

## 🛠️ 下周最值得动手练的 1 件事（30 分钟）
结合本周 Top 5，给出 1 个最划算、做完立刻提升日常效率的实操小任务（含清晰验收标准）。
"""


def call_openai_compatible(api_key: str, base_url: str, model: str, user_prompt: str) -> str:
    endpoint = base_url.rstrip("/") + "/chat/completions"
    body = {
        "model": model,
        "temperature": 0.3,
        "messages": [
            {"role": "system", "content": WEEKLY_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"].strip()


def call_gemini_native(api_key: str, model: str, user_prompt: str) -> str:
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    body = {
        "system_instruction": {"parts": [{"text": WEEKLY_SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 0.3},
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    parts = data["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts).strip()


def strip_outer_fence(md: str) -> str:
    md = md.strip()
    m = re.match(r"^```(?:markdown|md)?\s*\n(.*?)\n```$", md, flags=re.S)
    return m.group(1).strip() if m else md


def collect_week_digests(end_date: dt.date, days: int = 7) -> list[tuple[str, str]]:
    start_date = end_date - dt.timedelta(days=days - 1)
    found = []
    if not DAILY_DIR.exists():
        return found
    for md_file in sorted(DAILY_DIR.rglob("*.md")):
        try:
            d = dt.date.fromisoformat(md_file.stem)
        except ValueError:
            continue
        if start_date <= d <= end_date:
            found.append((md_file.stem, md_file.read_text(encoding="utf-8")))
    return found


def build_fallback_weekly(end_str: str, week_id: str, docs: list[tuple[str, str]]) -> str:
    bullets = []
    for d_str, raw in docs:
        t_m = re.search(r"^title:\s*(.+)$", raw, flags=re.M)
        s_m = re.search(r"^summary:\s*(.+)$", raw, flags=re.M)
        title = t_m.group(1).strip().strip("'\"") if t_m else d_str
        summary = s_m.group(1).strip().strip("'\"") if s_m else ""
        bullets.append(f"- **`{d_str}`｜[{title}](../daily/{d_str[:7]}/{d_str}.md)**：{summary}")

    return (
        "---\n"
        f"date: {end_str}\n"
        f"week: {week_id}\n"
        f"title: {week_id} AI & Agent 每周精华索引（共 {len(docs)} 期）\n"
        f"summary: 自动汇整本周 {len(docs)} 期工作日日报的核心主题与快速回看入口。\n"
        "tags: [每周Top5, Agent实战, LLM研究]\n"
        "---\n\n"
        f"# {week_id} 周报｜本周 AI & Agent 精华回看\n\n"
        "> 提示：本期未配置 `LLM_API_KEY`，以索引模式汇总本周日报。配置 `LLM_API_KEY` 后每周日将自动提炼 Top 5 深度复盘。\n\n"
        "## 🏆 本周日报速览\n"
        + "\n".join(bullets)
        + "\n"
    )


def main():
    parser = argparse.ArgumentParser(description="Generate Sunday Weekly Top-5 Rollup Markdown.")
    parser.add_argument("--date", default=beijing_today().isoformat(), help="Sunday date (YYYY-MM-DD, CST)")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite if this week's rollup exists")
    parser.add_argument("--fallback-raw", action="store_true", help="Fallback to index rollup if LLM_API_KEY missing")
    args = parser.parse_args()

    end_date = dt.date.fromisoformat(args.date)
    iso_year, iso_week, _ = end_date.isocalendar()
    week_id = f"{iso_year}-W{iso_week:02d}"
    out_file = WEEKLY_DIR / f"{week_id}.md"

    if out_file.exists() and not args.overwrite:
        print(f"Weekly rollup already exists: {out_file} (pass --overwrite to regenerate)")
        return

    docs = collect_week_digests(end_date, days=7)
    if not docs:
        print(f"[INFO] No daily digests found in the past 7 days ending {args.date}; skipping weekly rollup.")
        return

    combined = "\n\n====================\n\n".join(
        f"【日报日期：{d_str}】\n{text}" for d_str, text in docs
    )
    user_prompt = (
        f"周报编号：{week_id}（发布日期：{args.date}）\n"
        f"以下是本周共 {len(docs)} 期工作日日报原文，请提炼《本周 Top 5 必看精华周报》：\n\n"
        + combined
    )

    api_key = os.environ.get("LLM_API_KEY", "").strip()
    provider = os.environ.get("LLM_PROVIDER", "auto").strip().lower()
    base_url = os.environ.get("LLM_BASE_URL", "").strip()
    model = os.environ.get("LLM_MODEL", "").strip()

    if not api_key:
        if args.fallback_raw:
            content = build_fallback_weekly(args.date, week_id, docs)
        else:
            print("[ERROR] LLM_API_KEY is not set.", file=sys.stderr)
            sys.exit(1)
    else:
        use_gemini = (
            provider == "gemini"
            or ("generativelanguage.googleapis.com" in base_url)
            or (provider == "auto" and not base_url and model.startswith("gemini"))
        )
        try:
            if use_gemini:
                chosen_model = model or "gemini-2.5-flash"
                print(f"Calling Google Gemini native API ({chosen_model}) for weekly rollup...")
                content = call_gemini_native(api_key, chosen_model, user_prompt)
            else:
                chosen_base = base_url or "https://api.deepseek.com/v1"
                chosen_model = model or "deepseek-chat"
                print(f"Calling OpenAI-compatible API ({chosen_base} / {chosen_model}) for weekly rollup...")
                content = call_openai_compatible(api_key, chosen_base, chosen_model, user_prompt)
            content = strip_outer_fence(content).strip() + "\n"
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:500]
            print(f"[ERROR] LLM HTTP {exc.code}: {err_body}", file=sys.stderr)
            sys.exit(1)

    WEEKLY_DIR.mkdir(parents=True, exist_ok=True)
    out_file.write_text(content, encoding="utf-8")
    print(f"Wrote weekly rollup -> {out_file}")


if __name__ == "__main__":
    main()
