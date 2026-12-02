#!/usr/bin/env python3
"""
Generate the weekday AI & Agent digest Markdown from fetched public candidates.
Aligned Editorial Spec:
  - 60% Agent practical tips, workflows & trending open-source tools
  - 40% LLM / Agent research progress & engineering insights
  - 5-min layered structure: 1-min 3-bullet TL;DR + 4-min deep-dive (4-6 items)
  - Practical items follow the 4-part kit: pain point + mechanism + copyable snippet + pitfall
  - Research items follow engineering intuition + Skim/Deep-Read rating + longevity check
  - Strict noise blacklist + silent skip (SKIP_TODAY) if 0 qualified items exist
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
TMP_DIR = ROOT / "tmp"
DAILY_DIR = ROOT / "daily"
STATE_PATH = ROOT / "state" / "seen.json"


def beijing_today_str() -> str:
    tz = dt.timezone(dt.timedelta(hours=8))
    return dt.datetime.now(tz).strftime("%Y-%m-%d")


SYSTEM_PROMPT = """你是一名资深 AI / LLM / Agent 系统工程师与技术主编，负责撰写面向公开技术社区的工作日《AI & Agent 实战与研究日报》。

严格遵守以下主编铁律：
1. 【绝对零幻觉】只能引用候选池中明确提供的标题、事实与原始 URL；严禁编造论文、星标数、命令参数或不存在的链接。
2. 【硬性降噪黑名单】坚决剔除以下低信噪比内容：
   - 融资、估值、IPO、人事变动、诉讼八卦等商业花边；
   - “AI 颠覆世界/程序员失业”类纯情绪预测或无代码/无实验的空谈观点文；
   - 套壳付费推广、营销新闻通稿、Web3/加密货币蹭热度项目；
   - 过于底层偏硬件驱动/纯 GPU 算子调优且与日常 Agent/LLM 工程脱节的条目。
3. 【60/40 黄金配比与 5 分钟阅读节奏】
   - 全篇精选 **4~6 条**（约 60% 聚焦 Coding/本地 Agent 实战技巧、工作流、Skills/MCP、热门拿来即用开源项目；约 40% 聚焦 Reasoning/后训练/长上下文/Agent 范式与高价值论文）。
   - 如果今日候选池经严格筛选后 **只有 1~2 条** 真正达标，就写**精简微刊**（省略空板块，绝不凑数）。
   - 如果今日候选池经严格筛选后 **0 条达标**，请直接只输出一行纯文本：`SKIP_TODAY`（不要输出任何其他字符）。
4. 【风格要求】保持 100% 纯粹、克制、有工程感的公开技术风，不限定特定读者身份，不夹杂任何营销口吻或企业内部信息。
5. 【严格输出结构】必须以如下 YAML Frontmatter 开头（不要用 ```markdown 包裹整篇）：

---
date: YYYY-MM-DD
title: 18~30 字精炼主标题，直指当天最硬核的 1~2 个亮点
summary: 50~90 字一句话总览，用于首页卡片和 RSS 订阅预览
tags: [Agent实战, 开源工具, LLM研究]
---

# YYYY-MM-DD｜{同上方 title}

## ⚡ 今日速览（1 分钟抓重点）
- **看点 1**：一句话高密度金句，点出今天最值得立刻上手的技巧或工具
- **看点 2**：一句话高密度金句，点出今天最硬核的论文或研究趋势
- **看点 3**：一句话高密度金句，点出值得留意的工程范式或热门开源项目

## 🛠️ Agent 实用技巧与热门开源工具
（精选 2~4 条，每条必须严格遵循「实操四件套」：）
### N. 条目标题（[原文 / 仓库](URL)）
- **解决痛点**：一句话说清它治什么病。
- **核心原理**：2~3 句讲透底层机制或为什么比旧做法强。
- **立刻上手**：给出可直接复制运行的命令、Prompt 模板或配置片段（代码块格式；若原文未给具体命令，则给出基于原文机制的最小复现步骤）。
- **避坑提醒**：1 句指出适用边界、常见踩坑点或注意前提。

## 🔬 LLM / Agent 前沿研究与工程洞察
（精选 1~2 篇，每篇严格遵循「工程直觉流」：）
### N. 论文或深度博客标题（[原文链接](URL)）
- **解决什么痛点**：现有方法卡在哪里。
- **核心思路直觉**：不用晦涩公式，用工程大白话讲清它的破局设计。
- **工程启发**：对日常使用或构建 Agent / LLM 应用有什么直接借鉴价值。
- **阅读评级**：`速览` 或 `建议精读` ｜ **长期价值**：简评“如果半年后底层模型变强一倍，这个思路是否依然成立”。

## 🧪 今日 15 分钟小实验
结合今天最有实操价值的 1 条内容，给出一个 15 分钟内就能在本地 Agent 或个人项目里亲手验证的小任务。
"""


def call_openai_compatible(api_key: str, base_url: str, model: str, user_prompt: str) -> str:
    endpoint = base_url.rstrip("/") + "/chat/completions"
    body = {
        "model": model,
        "temperature": 0.3,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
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
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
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


def build_fallback_digest(target_date: str, items: list[dict]) -> str:
    tools = [x for x in items if x.get("category") in ("tool_release", "open_source_repo")][:4]
    papers = [x for x in items if x.get("category") == "paper"][:3]
    others = [x for x in items if x not in papers and x not in tools][:3]

    lines = [
        "---",
        f"date: {target_date}",
        "title: AI & Agent 公开精选动态汇总（结构化候选版）",
        f"summary: 自动采集自 Hugging Face、arXiv、Hacker News、GitHub 热门项目与公开技术博客，精选 {len(tools) + len(papers) + len(others)} 条高信噪比动态。",
        "tags: [Agent实战, 开源工具, LLM研究]",
        "---",
        "",
        f"# {target_date}｜AI & Agent 公开精选动态汇总",
        "",
        "> 提示：本期未检测到 `LLM_API_KEY`，以结构化原始精选模式输出。配置 `LLM_API_KEY` 后将自动启用 60/40 深度实操四件套与工程直觉流拆解。",
        "",
        "## 🛠️ Agent 工具发版与热门开源项目",
    ]
    if tools:
        for t in tools:
            lines.append(f"- **[{t['source']}] [{t['title']}]({t['url']})**：{t.get('summary') or '查看详情'}")
    else:
        lines.append("- 今日暂无新增核心工具发版或热门仓库。")

    lines.append("\n## 🔬 LLM / Agent 前沿研究与工程博客")
    for p in papers + others:
        sc = f"（Score: {p['score']}）" if p.get("score") else ""
        lines.append(f"- **[{p['source']}] [{p['title']}]({p['url']})**{sc}：{p.get('summary') or ''}")

    return "\n".join(lines).strip() + "\n"


def update_seen_urls(used_urls: list[str]) -> None:
    existing = []
    if STATE_PATH.exists():
        try:
            existing = json.loads(STATE_PATH.read_text(encoding="utf-8")).get("seen_urls", [])
        except Exception:
            existing = []
    merged = existing + [u for u in used_urls if u and u not in existing]
    merged = merged[-800:]
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps({"seen_urls": merged}, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Generate weekday AI & Agent digest Markdown.")
    parser.add_argument("--date", default=beijing_today_str(), help="Target date (YYYY-MM-DD, CST)")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite if today's file already exists")
    parser.add_argument("--fallback-raw", action="store_true", help="Allow raw list fallback if LLM_API_KEY is missing")
    args = parser.parse_args()

    target_date = args.date
    ym = target_date[:7]
    out_file = DAILY_DIR / ym / f"{target_date}.md"
    if out_file.exists() and not args.overwrite:
        print(f"Digest already exists: {out_file} (pass --overwrite to regenerate)")
        return

    cand_path = TMP_DIR / f"candidates-{target_date}.json"
    if not cand_path.exists():
        print(f"[ERROR] Candidate file not found: {cand_path}. Run fetch_sources.py first.", file=sys.stderr)
        sys.exit(1)

    payload = json.loads(cand_path.read_text(encoding="utf-8"))
    items = payload.get("items", [])
    if not items:
        print("[INFO] 0 fresh candidate items today; silently skipping publication.")
        return

    selected_pool = items[:35]
    user_prompt = (
        f"目标日期：{target_date}\n"
        f"以下是从纯公开外网采集并经过初步去重/黑名单过滤后的 {len(selected_pool)} 条候选条目（JSON 格式）。"
        f"请严格按 60% 实战技巧与开源工具 + 40% 前沿研究配比优中选优，撰写今日 5 分钟分层日报；若无达标条目请只输出 SKIP_TODAY：\n\n"
        + json.dumps(selected_pool, ensure_ascii=False, indent=2)
    )

    api_key = os.environ.get("LLM_API_KEY", "").strip()
    provider = os.environ.get("LLM_PROVIDER", "auto").strip().lower()
    base_url = os.environ.get("LLM_BASE_URL", "").strip()
    model = os.environ.get("LLM_MODEL", "").strip()

    if not api_key:
        if args.fallback_raw:
            content = build_fallback_digest(target_date, selected_pool)
        else:
            print("[ERROR] LLM_API_KEY is not set. Add it in GitHub Repository Secrets.", file=sys.stderr)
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
                print(f"Calling Google Gemini native API ({chosen_model})...")
                content = call_gemini_native(api_key, chosen_model, user_prompt)
            else:
                chosen_base = base_url or "https://api.deepseek.com/v1"
                chosen_model = model or "deepseek-chat"
                print(f"Calling OpenAI-compatible API ({chosen_base} / {chosen_model})...")
                content = call_openai_compatible(api_key, chosen_base, chosen_model, user_prompt)
            content = strip_outer_fence(content)
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:500]
            print(f"[ERROR] LLM HTTP {exc.code}: {err_body}", file=sys.stderr)
            sys.exit(1)

    if content.strip() == "SKIP_TODAY":
        print("[INFO] Editor quality gate returned SKIP_TODAY (0 qualified items). Skipping silently.")
        return

    content = content.strip() + "\n"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(content, encoding="utf-8")
    print(f"Wrote daily digest -> {out_file}")

    cited = re.findall(r"https?://[^\s\)\]>\"']+", content)
    update_seen_urls(cited)


if __name__ == "__main__":
    main()
