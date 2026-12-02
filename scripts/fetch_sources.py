#!/usr/bin/env python3
"""
Fetch recent public AI / LLM / Agent articles, papers, releases, trending repos, and HN discussions.
100% Python standard library (no pip install required).
"""

from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "sources.json"
STATE_PATH = ROOT / "state" / "seen.json"
TMP_DIR = ROOT / "tmp"

USER_AGENT = "AI-Agent-Daily-Bot/1.1 (+https://github.com)"
TIMEOUT = 15


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def beijing_today_str() -> str:
    tz = dt.timezone(dt.timedelta(hours=8))
    return dt.datetime.now(tz).strftime("%Y-%m-%d")


def http_get(url: str, timeout: int = TIMEOUT, extra_headers: dict | None = None) -> bytes:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json, application/atom+xml, application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    }
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def clean_html(raw: str, max_len: int = 420) -> str:
    if not raw:
        return ""
    text = re.sub(r"<script.*?</script>", " ", raw, flags=re.S | re.I)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        text = text[: max_len - 1].rstrip() + "…"
    return text


def parse_date(raw: str) -> dt.datetime | None:
    if not raw:
        return None
    raw = raw.strip()
    try:
        d = email.utils.parsedate_to_datetime(raw)
        if d.tzinfo is None:
            d = d.replace(tzinfo=dt.timezone.utc)
        return d.astimezone(dt.timezone.utc)
    except Exception:
        pass
    try:
        iso = raw.replace("Z", "+00:00")
        d = dt.datetime.fromisoformat(iso)
        if d.tzinfo is None:
            d = d.replace(tzinfo=dt.timezone.utc)
        return d.astimezone(dt.timezone.utc)
    except Exception:
        pass
    return None


def norm_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    parts = urllib.parse.urlsplit(url)
    query_pairs = [
        (k, v)
        for k, v in urllib.parse.parse_qsl(parts.query)
        if not k.lower().startswith("utm_") and k.lower() not in {"ref", "source"}
    ]
    clean_q = urllib.parse.urlencode(query_pairs)
    path = parts.path.rstrip("/") or "/"
    return urllib.parse.urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, clean_q, ""))


def matches_keywords(text: str, keywords: list[str]) -> bool:
    low = (text or "").lower()
    return any(kw.lower() in low for kw in keywords)


def is_blacklisted(text: str, blacklist: list[str]) -> bool:
    low = (text or "").lower()
    return any(b.lower() in low for b in blacklist)


def fetch_hf_papers(cfg: dict, cutoff: dt.datetime) -> list[dict]:
    hf_cfg = cfg.get("huggingface_papers", {})
    if not hf_cfg.get("enabled"):
        return []
    url = hf_cfg.get("url", "https://huggingface.co/api/daily_papers")
    max_items = int(hf_cfg.get("max_items", 10))
    items = []
    try:
        data = json.loads(http_get(url).decode("utf-8", errors="replace"))
        for entry in data[: max_items * 2]:
            paper = entry.get("paper") or {}
            pid = paper.get("id") or entry.get("id")
            title = (paper.get("title") or entry.get("title") or "").strip()
            summary = clean_html(paper.get("summary") or entry.get("summary") or "", 500)
            upvotes = int(paper.get("upvotes") or entry.get("numComments") or 0)
            pub_raw = entry.get("publishedAt") or paper.get("publishedAt") or ""
            pub_dt = parse_date(pub_raw)
            if pub_dt and pub_dt < cutoff - dt.timedelta(hours=36):
                continue
            if not pid or not title:
                continue
            items.append(
                {
                    "source": "Hugging Face Daily Papers",
                    "category": "paper",
                    "title": title,
                    "url": f"https://huggingface.co/papers/{pid}",
                    "arxiv_url": f"https://arxiv.org/abs/{pid}",
                    "published_at": pub_dt.isoformat() if pub_dt else "",
                    "score": upvotes,
                    "summary": summary,
                }
            )
        items.sort(key=lambda x: x.get("score", 0), reverse=True)
        return items[:max_items]
    except Exception as exc:
        print(f"[WARN] Hugging Face Daily Papers failed: {exc}", file=sys.stderr)
        return []


def fetch_arxiv(cfg: dict, cutoff: dt.datetime) -> list[dict]:
    ax_cfg = cfg.get("arxiv", {})
    if not ax_cfg.get("enabled"):
        return []
    max_per = int(ax_cfg.get("max_per_query", 5))
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    results = []
    for query in ax_cfg.get("queries", []):
        qs = urllib.parse.urlencode(
            {
                "search_query": query,
                "sortBy": "submittedDate",
                "sortOrder": "descending",
                "max_results": max_per,
            }
        )
        url = f"https://export.arxiv.org/api/query?{qs}"
        try:
            xml_bytes = http_get(url, timeout=20)
            root = ET.fromstring(xml_bytes)
            for entry in root.findall("atom:entry", ns):
                title = clean_html(entry.findtext("atom:title", "", ns), 220)
                link = (entry.findtext("atom:id", "", ns) or "").strip()
                summary = clean_html(entry.findtext("atom:summary", "", ns), 450)
                pub_dt = parse_date(entry.findtext("atom:published", "", ns))
                if pub_dt and pub_dt < cutoff - dt.timedelta(days=3):
                    continue
                if title and link:
                    results.append(
                        {
                            "source": "arXiv",
                            "category": "paper",
                            "title": title,
                            "url": link.replace("http://", "https://"),
                            "published_at": pub_dt.isoformat() if pub_dt else "",
                            "score": 0,
                            "summary": summary,
                        }
                    )
        except Exception as exc:
            print(f"[WARN] arXiv query failed ({query}): {exc}", file=sys.stderr)
    return results


def fetch_hacker_news(cfg: dict, cutoff: dt.datetime) -> list[dict]:
    hn_cfg = cfg.get("hacker_news", {})
    if not hn_cfg.get("enabled"):
        return []
    min_points = int(hn_cfg.get("min_points", 60))
    max_items = int(hn_cfg.get("max_items", 10))
    cutoff_ts = int(cutoff.timestamp())
    seen_ids = set()
    items = []
    for q in hn_cfg.get("queries", ["agent", "LLM"]):
        qs = urllib.parse.urlencode(
            {
                "query": q,
                "tags": "story",
                "numericFilters": f"created_at_i>{cutoff_ts},points>{min_points}",
                "hitsPerPage": 10,
            }
        )
        url = f"https://hn.algolia.com/api/v1/search_by_date?{qs}"
        try:
            data = json.loads(http_get(url).decode("utf-8", errors="replace"))
            for hit in data.get("hits", []):
                oid = hit.get("objectID")
                if not oid or oid in seen_ids:
                    continue
                seen_ids.add(oid)
                title = (hit.get("title") or "").strip()
                story_url = hit.get("url") or f"https://news.ycombinator.com/item?id={oid}"
                hn_url = f"https://news.ycombinator.com/item?id={oid}"
                points = int(hit.get("points") or 0)
                comments = int(hit.get("num_comments") or 0)
                pub_dt = parse_date(hit.get("created_at") or "")
                items.append(
                    {
                        "source": "Hacker News",
                        "category": "community",
                        "title": title,
                        "url": story_url,
                        "discussion_url": hn_url,
                        "published_at": pub_dt.isoformat() if pub_dt else "",
                        "score": points,
                        "summary": f"HN 热议：{points} points / {comments} comments。讨论地址：{hn_url}",
                    }
                )
        except Exception as exc:
            print(f"[WARN] HN query failed ({q}): {exc}", file=sys.stderr)
    items.sort(key=lambda x: x.get("score", 0), reverse=True)
    return items[:max_items]


def fetch_github_trending_repos(cfg: dict, now: dt.datetime) -> list[dict]:
    gh_cfg = cfg.get("github_trending_repos", {})
    if not gh_cfg.get("enabled"):
        return []
    days = int(gh_cfg.get("created_within_days", 14))
    min_stars = int(gh_cfg.get("min_stars", 80))
    max_items = int(gh_cfg.get("max_items", 8))
    since_date = (now - dt.timedelta(days=days)).strftime("%Y-%m-%d")

    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    seen_repos = set()
    items = []
    for q in gh_cfg.get("queries", ["ai agent"]):
        full_q = f"{q} created:>{since_date} stars:>={min_stars}"
        qs = urllib.parse.urlencode({"q": full_q, "sort": "stars", "order": "desc", "per_page": 6})
        url = f"https://api.github.com/search/repositories?{qs}"
        try:
            data = json.loads(http_get(url, extra_headers=headers).decode("utf-8", errors="replace"))
            for repo in data.get("items", []):
                full_name = repo.get("full_name")
                if not full_name or full_name in seen_repos:
                    continue
                seen_repos.add(full_name)
                stars = int(repo.get("stargazers_count") or 0)
                lang = repo.get("language") or "Unknown"
                desc = clean_html(repo.get("description") or "", 320)
                topics = ", ".join((repo.get("topics") or [])[:5])
                items.append(
                    {
                        "source": "GitHub Trending AI",
                        "category": "open_source_repo",
                        "title": f"{full_name} ({stars}★, {lang})",
                        "url": repo.get("html_url") or "",
                        "published_at": repo.get("created_at") or "",
                        "score": stars,
                        "summary": f"{desc}" + (f" [Topics: {topics}]" if topics else ""),
                    }
                )
        except Exception as exc:
            print(f"[WARN] GitHub trending search failed ({q}): {exc}", file=sys.stderr)
    items.sort(key=lambda x: x.get("score", 0), reverse=True)
    return items[:max_items]


def parse_feed_xml(xml_bytes: bytes, source_name: str, category: str, cutoff: dt.datetime, max_items: int) -> list[dict]:
    items = []
    root = ET.fromstring(xml_bytes)
    tag_low = root.tag.lower()

    if tag_low.endswith("feed"):
        ns = {"a": "http://www.w3.org/2005/Atom"}
        entries = root.findall("a:entry", ns) or root.findall("entry")
        for entry in entries[: max_items * 2]:
            title = clean_html(entry.findtext("a:title", "", ns) or entry.findtext("title", ""), 220)
            link = ""
            for lk in entry.findall("a:link", ns) + entry.findall("link"):
                rel = lk.attrib.get("rel", "alternate")
                href = lk.attrib.get("href", "")
                if href and rel in ("alternate", ""):
                    link = href
                    break
            if not link:
                lk = entry.find("a:link", ns) or entry.find("link")
                if lk is not None:
                    link = lk.attrib.get("href", "") or (lk.text or "")
            raw_dt = (
                entry.findtext("a:updated", "", ns)
                or entry.findtext("a:published", "", ns)
                or entry.findtext("updated", "")
                or entry.findtext("published", "")
            )
            pub_dt = parse_date(raw_dt)
            if pub_dt and pub_dt < cutoff:
                continue
            summary = clean_html(
                entry.findtext("a:summary", "", ns)
                or entry.findtext("a:content", "", ns)
                or entry.findtext("summary", "")
                or entry.findtext("content", ""),
                450,
            )
            if title and link:
                items.append(
                    {
                        "source": source_name,
                        "category": category,
                        "title": title,
                        "url": link.strip(),
                        "published_at": pub_dt.isoformat() if pub_dt else "",
                        "score": 0,
                        "summary": summary,
                    }
                )
    else:
        channel = root.find("channel")
        rss_items = channel.findall("item") if channel is not None else root.findall(".//item")
        for it in rss_items[: max_items * 2]:
            title = clean_html(it.findtext("title", ""), 220)
            link = (it.findtext("link", "") or "").strip()
            raw_dt = it.findtext("pubDate", "") or it.findtext("{http://purl.org/dc/elements/1.1/}date", "")
            pub_dt = parse_date(raw_dt)
            if pub_dt and pub_dt < cutoff:
                continue
            desc = (
                it.findtext("description", "")
                or it.findtext("{http://purl.org/rss/1.0/modules/content/}encoded", "")
            )
            summary = clean_html(desc, 450)
            if title and link:
                items.append(
                    {
                        "source": source_name,
                        "category": category,
                        "title": title,
                        "url": link,
                        "published_at": pub_dt.isoformat() if pub_dt else "",
                        "score": 0,
                        "summary": summary,
                    }
                )
    return items[:max_items]


def fetch_feeds(feeds: list[dict], cutoff: dt.datetime, max_per: int, keywords: list[str], filter_kw: bool) -> list[dict]:
    results = []
    for feed in feeds:
        name = feed["name"]
        url = feed["url"]
        cat = feed.get("category", "blog")
        try:
            raw = http_get(url)
            parsed = parse_feed_xml(raw, name, cat, cutoff, max_per)
            if filter_kw:
                parsed = [
                    x for x in parsed
                    if matches_keywords(f"{x['title']} {x['summary']}", keywords)
                ]
            results.extend(parsed)
        except Exception as exc:
            print(f"[WARN] Feed failed ({name} - {url}): {exc}", file=sys.stderr)
    return results


def load_seen() -> set[str]:
    if not STATE_PATH.exists():
        return set()
    try:
        data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        return {norm_url(u) for u in data.get("seen_urls", []) if u}
    except Exception:
        return set()


def main():
    parser = argparse.ArgumentParser(description="Fetch public AI/LLM/Agent candidate items.")
    parser.add_argument("--date", default=beijing_today_str(), help="Target date (YYYY-MM-DD, CST)")
    parser.add_argument("--lookback-hours", type=int, default=None, help="Override lookback window in hours")
    args = parser.parse_args()

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    lookback_h = args.lookback_hours or int(cfg.get("lookback_hours", 36))
    keywords = cfg.get("keywords", [])
    blacklist = cfg.get("blacklist_patterns", [])

    now = utc_now()
    cutoff = now - dt.timedelta(hours=lookback_h)
    blog_cutoff = now - dt.timedelta(hours=max(lookback_h, 72))

    raw_items = []
    raw_items.extend(fetch_hf_papers(cfg, cutoff))
    raw_items.extend(fetch_arxiv(cfg, cutoff))
    raw_items.extend(fetch_hacker_news(cfg, cutoff))
    raw_items.extend(fetch_github_trending_repos(cfg, now))
    raw_items.extend(fetch_feeds(cfg.get("github_releases", []), blog_cutoff, 3, keywords, filter_kw=False))
    raw_items.extend(fetch_feeds(cfg.get("rss_feeds", []), blog_cutoff, 4, keywords, filter_kw=True))

    seen = load_seen()
    deduped = []
    local_seen = set()
    for item in raw_items:
        nu = norm_url(item.get("url", ""))
        if not nu or nu in seen or nu in local_seen:
            continue
        blob = f"{item.get('title', '')} {item.get('summary', '')}"
        if is_blacklisted(blob, blacklist):
            continue
        local_seen.add(nu)
        deduped.append(item)

    TMP_DIR.mkdir(parents=True, exist_ok=True)
    out_path = TMP_DIR / f"candidates-{args.date}.json"
    payload = {
        "date": args.date,
        "fetched_at_utc": now.isoformat(),
        "lookback_hours": lookback_h,
        "count": len(deduped),
        "items": deduped,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Fetched {len(deduped)} fresh candidate items -> {out_path}")


if __name__ == "__main__":
    main()
