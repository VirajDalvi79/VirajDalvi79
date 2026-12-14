"""Generate self-hosted animated SVG cards for VirajDalvi79's GitHub profile README."""

from __future__ import annotations

import base64
import html
import json
import math
import os
import re
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

USERNAME = "VirajDalvi79"
ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"

LANG_COLORS: dict[str, str] = {
    "Python": "#3572A5",
    "JavaScript": "#f1e05a",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "TypeScript": "#3178c6",
    "Shell": "#89e051",
    "Batchfile": "#C1F12E",
    "PowerShell": "#012456",
}

MOTTOS: list[tuple[str, str]] = [
    ("// Ship intelligence that works in production", "#38bdf8"),
    ("// Latency is a feature, not an afterthought", "#a78bfa"),
    ("// Clean APIs over brittle prompts", "#34d399"),
    ("// Measure, evaluate, iterate", "#fbbf24"),
    ("// Reliability beats hype, every time", "#f472b6"),
    ("// Turn models into systems users trust", "#22d3ee"),
    ("// Hybrid routing: fast-path first, LLM when needed", "#818cf8"),
    ("// Build end-to-end, from pipeline to UI", "#34d399"),
]


def _http_get(url: str, accept: str = "application/vnd.github+json") -> bytes:
    headers = {
        "User-Agent": f"{USERNAME}-profile-builder",
        "Accept": accept,
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read()


def _fetch_json(url: str) -> Any:
    return json.loads(_http_get(url).decode("utf-8"))


def _fetch_contributions(username: str) -> tuple[int, list[tuple[date, int]]]:
    raw_html = _http_get(
        f"https://github.com/users/{username}/contributions",
        accept="text/html",
    ).decode("utf-8", errors="replace")

    total_match = re.search(
        r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year",
        raw_html,
        re.IGNORECASE,
    )
    declared_total = int(total_match.group(1).replace(",", "")) if total_match else 0

    id_to_date: dict[str, date] = {}
    for m in re.finditer(
        r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="([^"]+)"|id="([^"]+)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"',
        raw_html,
    ):
        d_str = m.group(1) or m.group(4)
        cid = m.group(2) or m.group(3)
        if d_str and cid:
            id_to_date[cid] = date.fromisoformat(d_str)

    day_counts: dict[date, int] = {d: 0 for d in id_to_date.values()}
    for m in re.finditer(
        r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]+)</tool-tip>',
        raw_html,
    ):
        cid, text = m.group(1), m.group(2).strip()
        d = id_to_date.get(cid)
        if d is None:
            continue
        cnt_m = re.match(r"(\d+)\s+contribution", text, re.IGNORECASE)
        day_counts[d] = int(cnt_m.group(1)) if cnt_m else 0

    days_sorted = sorted(day_counts.items(), key=lambda x: x[0])
    sum_days = sum(c for _, c in days_sorted)
    return max(declared_total, sum_days), days_sorted


def _compute_streaks(days: list[tuple[date, int]]) -> dict[str, Any]:
    if not days:
        return {
            "current": 0,
            "current_range": "—",
            "longest": 0,
            "longest_range": "—",
            "active_days": 0,
        }

    active_days = sum(1 for _, c in days if c > 0)
    longest = 0
    longest_start = longest_end = days[0][0]
    run = 0
    run_start = days[0][0]

    for d, c in days:
        if c > 0:
            if run == 0:
                run_start = d
            run += 1
            if run >= longest:
                longest = run
                longest_start = run_start
                longest_end = d
        else:
            run = 0

    # Current streak: allow today to be 0 if yesterday had contributions
    idx = len(days) - 1
    if idx >= 0 and days[idx][1] == 0 and idx - 1 >= 0 and days[idx - 1][1] > 0:
        idx -= 1

    cur = 0
    cur_end = days[idx][0] if idx >= 0 else days[-1][0]
    cur_start = cur_end
    while idx >= 0 and days[idx][1] > 0:
        cur += 1
        cur_start = days[idx][0]
        idx -= 1

    def _fmt_range(s: date, e: date) -> str:
        if s == e:
            return s.strftime("%b %d")
        if s.year == e.year:
            return f"{s.strftime('%b %d')} – {e.strftime('%b %d')}"
        return f"{s.strftime('%b %d, %Y')} – {e.strftime('%b %d, %Y')}"

    return {
        "current": cur,
        "current_range": _fmt_range(cur_start, cur_end) if cur > 0 else "No active streak",
        "longest": longest,
        "longest_range": _fmt_range(longest_start, longest_end) if longest > 0 else "—",
        "active_days": active_days,
    }


def _monthly_series(days: list[tuple[date, int]]) -> list[tuple[str, int]]:
    if not days:
        return []
    buckets: dict[tuple[int, int], int] = {}
    for d, c in days:
        key = (d.year, d.month)
        buckets[key] = buckets.get(key, 0) + c
    ordered = sorted(buckets.items(), key=lambda x: x[0])[-12:]
    return [(date(y, m, 1).strftime("%b"), val) for (y, m), val in ordered]


def _human_joined(created_iso: str) -> str:
    try:
        dt = datetime.fromisoformat(created_iso.replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        months = max(1, (now.year - dt.year) * 12 + (now.month - dt.month))
        if months >= 12:
            yrs = months // 12
            return f"{yrs} year{'s' if yrs != 1 else ''} ago"
        return f"{months} month{'s' if months != 1 else ''} ago"
    except Exception:
        return "2026"


REPO_SUMMARIES: dict[str, tuple[str, str]] = {
    "FastAPI-chatbot": (
        "FastAPI + Pydantic local AI chatbot",
        "Lightweight local AI assistant API built with Ollama (`qwen2.5:3b`), Pydantic v2 intent routing, and FastAPI.",
    ),
    "Luna-AI": (
        "Hybrid ReAct + fast-path AI assistant",
        "Hybrid AI agent framework combining `<10ms` deterministic routing, ReAct tool execution, temporal memory, speech/vision tools, and streaming APIs.",
    ),
    "civic-ai-dashboard": (
        "Interactive civic AI web dashboard",
        "Frontend dashboard interface paired with civic AI workflows.",
    ),
    "civicai-edge": (
        "Edge AI inference pipeline in Python",
        "Edge AI processing component for civic AI workflows.",
    ),
    "CoachPro": (
        "Desktop management suite + license API",
        "Full-featured desktop management application for coaching institutes (attendance, fees, exams, report cards).",
    ),
    "CoachPro-License-Server": (
        "Companion licensing server in Python",
        "Companion licensing server built for the CoachPro desktop ecosystem.",
    ),
    "AeroTech": (
        "Applied engineering & tech project",
        "Applied technical exploration and system development project.",
    ),
}


def _truncate(text: str, limit: int) -> str:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if len(clean) <= limit:
        return clean
    return clean[: max(1, limit - 1)].rstrip() + "…"


def _repo_summary(repo: dict[str, Any]) -> tuple[str, str]:
    name = str(repo.get("name") or "")
    lang = str(repo.get("language") or "Software")
    desc = str(repo.get("description") or "").strip()
    if name in REPO_SUMMARIES:
        return REPO_SUMMARIES[name]
    if desc:
        return _truncate(desc, 38), _truncate(desc, 150)
    return f"{lang} project on GitHub", f"{lang} repository on GitHub."


def _fetch_profile_data() -> dict[str, Any]:
    user = _fetch_json(f"https://api.github.com/users/{USERNAME}")
    repos = _fetch_json(f"https://api.github.com/users/{USERNAME}/repos?per_page=100&sort=pushed")
    if not isinstance(repos, list):
        repos = []

    avatar_b64 = ""
    avatar_url = user.get("avatar_url")
    if avatar_url:
        try:
            raw_avatar = _http_get(f"{avatar_url}&s=240", accept="image/*")
            avatar_b64 = base64.b64encode(raw_avatar).decode("ascii")
        except Exception:
            avatar_b64 = ""

    total_stars = sum(int(r.get("stargazers_count") or 0) for r in repos)
    lang_bytes: dict[str, int] = {}
    for r in repos:
        if r.get("fork"):
            continue
        langs_url = r.get("languages_url")
        if langs_url:
            try:
                per_repo = _fetch_json(langs_url)
                if isinstance(per_repo, dict):
                    for lang, byte_count in per_repo.items():
                        lang_bytes[lang] = lang_bytes.get(lang, 0) + int(byte_count)
            except Exception:
                lang = r.get("language")
                if lang:
                    lang_bytes[lang] = lang_bytes.get(lang, 0) + 1000

    total_bytes = sum(lang_bytes.values()) or 1
    top_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)[:6]
    lang_breakdown = [
        (lang, round((cnt / total_bytes) * 100, 1), LANG_COLORS.get(lang, "#38bdf8"))
        for lang, cnt in top_langs
    ]

    total_contribs, days = _fetch_contributions(USERNAME)
    streaks = _compute_streaks(days)
    monthly = _monthly_series(days)

    project_repos = [
        r for r in repos
        if not r.get("fork") and str(r.get("name") or "").lower() != USERNAME.lower()
    ]
    project_repos.sort(key=lambda r: str(r.get("pushed_at") or r.get("updated_at") or ""), reverse=True)

    recent_repos: list[dict[str, str]] = []
    for r in project_repos:
        short_blurb, full_blurb = _repo_summary(r)
        recent_repos.append(
            {
                "name": str(r.get("name") or ""),
                "url": str(r.get("html_url") or f"https://github.com/{USERNAME}/{r.get('name', '')}"),
                "language": str(r.get("language") or "Engineering"),
                "short": short_blurb,
                "full": full_blurb,
            }
        )

    return {
        "name": user.get("name") or "Viraj Dalvi",
        "login": user.get("login") or USERNAME,
        "location": user.get("location") or "Mumbai",
        "email": user.get("email") or "virajdalvi209@gmail.com",
        "public_repos": int(user.get("public_repos") or len(repos)),
        "joined": _human_joined(str(user.get("created_at") or "")),
        "created_date": str(user.get("created_at") or "2026-02-25")[:10],
        "avatar_b64": avatar_b64,
        "total_stars": total_stars,
        "total_contribs": total_contribs,
        "streaks": streaks,
        "monthly": monthly,
        "languages": lang_breakdown,
        "recent_repos": recent_repos,
    }


def _esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


def build_section_header(num: str, title: str, subtitle: str, accent: str = "#38bdf8") -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 58" width="1400" height="58">
  <defs>
    <linearGradient id="lineGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="{accent}" stop-opacity="0.8"/>
      <stop offset="0.45" stop-color="#6366f1" stop-opacity="0.35"/>
      <stop offset="1" stop-color="#0d1117" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <rect x="0" y="0" width="1400" height="58" fill="none"/>
  <rect x="2" y="12" width="44" height="28" rx="7" fill="{accent}" fill-opacity="0.14" stroke="{accent}" stroke-opacity="0.45"/>
  <text x="24" y="31" text-anchor="middle" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',Menlo,Consolas,monospace" font-size="13.5" font-weight="700" fill="{accent}">{_esc(num)}</text>
  <text x="60" y="32" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif" font-size="22" font-weight="700" fill="#e6edf3">{_esc(title)}</text>
  <text x="1396" y="31" text-anchor="end" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',Menlo,Consolas,monospace" font-size="13" fill="#7d8590">{_esc(subtitle)}</text>
  <line x1="2" y1="50" x2="1398" y2="50" stroke="url(#lineGrad)" stroke-width="1.5"/>
</svg>"""


def build_about_hero_svg(data: dict[str, Any]) -> str:
    avatar_elem = (
        f'<image href="data:image/jpeg;base64,{data["avatar_b64"]}" x="88" y="34" width="184" height="184" clip-path="url(#avClip)" preserveAspectRatio="xMidYMid slice"/>'
        if data["avatar_b64"]
        else '<circle cx="180" cy="126" r="92" fill="#1e293b"/><text x="180" y="142" text-anchor="middle" font-family="system-ui,sans-serif" font-size="48" font-weight="700" fill="#38bdf8">VD</text>'
    )

    pills = [
        ("AI Agents", "#38bdf8", 412, 118),
        ("Multimodal AI", "#a78bfa", 542, 136),
        ("FastAPI &amp; APIs", "#34d399", 698, 146),
        ("Data Science", "#fbbf24", 864, 134),
        ("Edge &amp; Desktop", "#f472b6", 1018, 146),
    ]
    pills_svg = []
    for label, col, px, pw in pills:
        pills_svg.append(
            f'<rect x="{px}" y="138" width="{pw}" height="32" rx="16" fill="{col}" fill-opacity="0.1" stroke="{col}" stroke-opacity="0.4"/>'
            f'<circle cx="{px + 16}" cy="154" r="4" fill="{col}"/>'
            f'<text x="{px + 28}" y="159" font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',sans-serif" font-size="13.5" font-weight="600" fill="#e6edf3">{label}</text>'
        )

    kpis = [
        ("FOCUS", "Applied AI", "End-to-end systems", "#38bdf8", 380),
        ("PUBLIC REPOS", str(data["public_repos"]), "on GitHub", "#60a5fa", 638),
        ("CONTRIBUTIONS", f"{data['total_contribs']}+", "in the last year", "#a78bfa", 896),
        ("EDUCATION", "B.Sc. DS", "Data Science", "#34d399", 1154),
    ]
    kpis_svg = []
    for label, val, sub, col, kx in kpis:
        kpis_svg.append(
            f'<rect x="{kx}" y="206" width="244" height="122" rx="14" fill="#0d1117" stroke="#ffffff" stroke-opacity="0.09" stroke-width="1.2"/>'
            f'<path d="M {kx+14} 206.5 L {kx+230} 206.5" stroke="{col}" stroke-width="2.5" stroke-linecap="round"/>'
            f'<text x="{kx+20}" y="236" font-family="ui-monospace,SFMono-Regular,\'JetBrains Mono\',monospace" font-size="11.5" letter-spacing="1.2" fill="#8b949e">{label}</text>'
            f'<text x="{kx+20}" y="282" font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',sans-serif" font-size="34" font-weight="800" fill="{col}">{_esc(val)}</text>'
            f'<text x="{kx+20}" y="308" font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',sans-serif" font-size="13" fill="#7d8590">{_esc(sub)}</text>'
        )

    slots = [(400, 396), (894, 396), (400, 444), (894, 444)]
    recent = (data.get("recent_repos") or [])[:4]
    nb_svg = []
    for item, (bx, by) in zip(recent, slots):
        repo_name = _truncate(item["name"], 20)
        desc = _truncate(item["short"], 36)
        nb_svg.append(
            f'<rect x="{bx}" y="{by}" width="478" height="38" rx="9" fill="#161b22" stroke="#ffffff" stroke-opacity="0.07"/>'
            f'<text x="{bx+14}" y="{by+24}" font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',sans-serif" font-size="13.5" font-weight="700" fill="#e6edf3">{_esc(repo_name)}</text>'
            f'<text x="{bx+184}" y="{by+24}" font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',sans-serif" font-size="12.5" fill="#8b949e">{_esc(desc)}</text>'
            f'<circle cx="{bx+460}" cy="{by+19}" r="3.5" fill="#34d399"/>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 500" width="1400" height="500">
  <defs>
    <clipPath id="avClip"><circle cx="180" cy="126" r="92"/></clipPath>
    <linearGradient id="leftGlow" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#38bdf8" stop-opacity="0.16"/>
      <stop offset="0.45" stop-color="#312e81" stop-opacity="0.06"/>
      <stop offset="1" stop-color="#0d1117" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="ringGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#38bdf8"/>
      <stop offset="0.5" stop-color="#818cf8"/>
      <stop offset="1" stop-color="#06b6d4"/>
    </linearGradient>
    <style>
      .spin {{ transform-origin: 180px 126px; animation: rot 18s linear infinite; }}
      @keyframes rot {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
      .pulse {{ animation: pls 2.4s ease-in-out infinite; }}
      @keyframes pls {{ 0%,100% {{ opacity: 1; }} 50% {{ opacity: 0.45; }} }}
    </style>
  </defs>

  <!-- Left Identity Card -->
  <rect x="2" y="2" width="358" height="496" rx="16" fill="#0d1117" stroke="#ffffff" stroke-opacity="0.09" stroke-width="1.2"/>
  <rect x="2" y="2" width="358" height="496" rx="16" fill="url(#leftGlow)"/>
  <line x1="20" y1="2.5" x2="340" y2="2.5" stroke="#38bdf8" stroke-width="2" stroke-opacity="0.7"/>

  <circle class="spin" cx="180" cy="126" r="106" fill="none" stroke="url(#ringGrad)" stroke-width="2" stroke-dasharray="6 7" opacity="0.75"/>
  <circle cx="180" cy="126" r="97" fill="none" stroke="url(#ringGrad)" stroke-width="3.5"/>
  {avatar_elem}
  <circle cx="248" cy="194" r="13" fill="#0d1117"/>
  <circle class="pulse" cx="248" cy="194" r="8" fill="#34d399"/>

  <text x="180" y="270" text-anchor="middle" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="27" font-weight="800" fill="#f0f6fc">{_esc(data["name"])}</text>
  <text x="180" y="298" text-anchor="middle" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="16" font-weight="600" fill="#cbd5e1">Applied AI Engineer</text>
  <text x="180" y="324" text-anchor="middle" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',monospace" font-size="12.5" fill="#7d8590">AI Systems · Python · FastAPI · ML</text>

  <line x1="34" y1="354" x2="326" y2="354" stroke="#ffffff" stroke-opacity="0.08"/>
  <circle cx="88" cy="390" r="5" fill="#38bdf8"/>
  <text x="102" y="395" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="14" fill="#cbd5e1">{_esc(data["location"])}, India · B.Sc. Data Science</text>

  <rect x="34" y="424" width="292" height="44" rx="22" fill="#34d399" fill-opacity="0.1" stroke="#34d399" stroke-opacity="0.45"/>
  <circle class="pulse" cx="62" cy="446" r="5.5" fill="#34d399"/>
  <text x="188" y="451" text-anchor="middle" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="14" font-weight="600" fill="#34d399">Open to Applied AI &amp; Collab</text>

  <!-- Right Top Intro Card -->
  <rect x="380" y="2" width="1018" height="186" rx="16" fill="#0d1117" stroke="#ffffff" stroke-opacity="0.09" stroke-width="1.2"/>
  <line x1="400" y1="2.5" x2="1378" y2="2.5" stroke="url(#ringGrad)" stroke-width="2" stroke-opacity="0.75"/>
  <text x="412" y="36" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',monospace" font-size="12.5" font-weight="700" letter-spacing="1.4" fill="#38bdf8">// HELLO THERE</text>
  <text x="412" y="82" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="33" font-weight="800" fill="#f0f6fc">I'm Viraj, building Applied AI systems in Mumbai<tspan fill="#38bdf8">.</tspan></text>
  <text x="412" y="114" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="16" fill="#8b949e">Turning foundation models into fast, reliable software — from agentic workflows to real-time backends.</text>
  {"".join(pills_svg)}

  <!-- Right Middle 4 KPI Cards -->
  {"".join(kpis_svg)}

  <!-- Right Bottom Now Building Card -->
  <rect x="380" y="346" width="1018" height="152" rx="16" fill="#0d1117" stroke="#ffffff" stroke-opacity="0.09" stroke-width="1.2"/>
  <line x1="400" y1="346.5" x2="1378" y2="346.5" stroke="#34d399" stroke-width="2" stroke-opacity="0.65"/>
  <circle class="pulse" cx="408" cy="375" r="5" fill="#34d399"/>
  <text x="422" y="380" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="15.5" font-weight="700" fill="#f0f6fc">Now building</text>
  <text x="534" y="380" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',monospace" font-size="12.5" fill="#7d8590">active AI systems, edge pipelines &amp; desktop software</text>
  {"".join(nb_svg)}
</svg>"""


def build_about_code_svg() -> str:
    # Syntax-highlighted lines (line_num, spans: list of (color, text))
    kw, cls, str_c, attr, txt, num_c, cmt = (
        "#ff7b72",
        "#ffa657",
        "#a5d6ff",
        "#79c0ff",
        "#e6edf3",
        "#d2a8ff",
        "#8b949e",
    )
    lines: list[list[tuple[str, str]]] = [
        [(kw, "import "), (txt, "random")],
        [],
        [(kw, "class "), (cls, "VirajDalvi"), (txt, ":")],
        [(txt, "    "), (str_c, '"""Applied AI Engineer from Mumbai. Building fast, reliable AI systems."""')],
        [],
        [(txt, "    "), (attr, "role           "), (kw, "= "), (str_c, '"Applied AI Engineer"')],
        [(txt, "    "), (attr, "location       "), (kw, "= "), (str_c, '"Mumbai, India"')],
        [(txt, "    "), (attr, "education      "), (kw, "= "), (str_c, '"B.Sc. Data Science"')],
        [(txt, "    "), (attr, "languages      "), (kw, "= "), (txt, "["), (str_c, '"Python"'), (txt, ", "), (str_c, '"JavaScript"'), (txt, ", "), (str_c, '"SQL"'), (txt, ", "), (str_c, '"HTML/CSS"'), (txt, "]")],
        [(txt, "    "), (attr, "ai_systems     "), (kw, "= "), (txt, "["), (str_c, '"Agentic Workflows"'), (txt, ", "), (str_c, '"Tool Calling"'), (txt, ", "), (str_c, '"Memory &amp; RAG"'), (txt, "]")],
        [(txt, "    "), (attr, "multimodal     "), (kw, "= "), (txt, "["), (str_c, '"Speech (STT/TTS)"'), (txt, ", "), (str_c, '"Vision Models"'), (txt, ", "), (str_c, '"Hybrid Routing"'), (txt, "]")],
        [(txt, "    "), (attr, "backends       "), (kw, "= "), (txt, "["), (str_c, '"FastAPI"'), (txt, ", "), (str_c, '"WebSockets"'), (txt, ", "), (str_c, '"REST APIs"'), (txt, "]")],
        [(txt, "    "), (attr, "currently_into "), (kw, "= "), (txt, "["), (str_c, '"LLM Evaluation"'), (txt, ", "), (str_c, '"Edge AI"'), (txt, ", "), (str_c, '"Production Systems"'), (txt, "]")],
        [(txt, "    "), (attr, "available_for  "), (kw, "= "), (txt, "["), (str_c, '"Applied AI Roles"'), (txt, ", "), (str_c, '"AI Systems"'), (txt, ", "), (str_c, '"Open Source"'), (txt, "]")],
        [],
        [(txt, "    "), (kw, "def "), (num_c, "mission"), (txt, "("), (attr, "self"), (txt, ") -&gt; "), (cls, "str"), (txt, ":")],
        [(txt, "        "), (kw, "return "), (str_c, '"Turn AI models into reliable systems → measure → ship."')],
        [],
        [(txt, "    "), (kw, "def "), (num_c, "motto"), (txt, "("), (attr, "self"), (txt, ") -&gt; "), (cls, "str"), (txt, ":")],
        [(txt, "        "), (kw, "return "), (txt, "random.choice(MOTTOS)  "), (cmt, "# rotates every few seconds")],
        [],
        [(txt, "me "), (kw, "= "), (cls, "VirajDalvi"), (txt, "()")],
        [(num_c, "print"), (txt, "(me.mission())")],
        [(num_c, "print"), (txt, "(me.motto())")],
    ]

    code_rows = []
    for idx, spans in enumerate(lines, start=1):
        y = 94 + (idx - 1) * 29
        delay = f"{0.10 + (idx - 1) * 0.14:.2f}s"
        tspans = "".join(f'<tspan fill="{col}">{content}</tspan>' for col, content in spans)
        code_rows.append(
            f'<g class="ln" style="animation-delay:{delay}">'
            f'<text x="58" y="{y}" text-anchor="end" font-family="ui-monospace,SFMono-Regular,\'JetBrains Mono\',Menlo,Consolas,monospace" font-size="13.5" fill="#484f58">{idx}</text>'
            f'<text x="82" y="{y}" font-family="ui-monospace,SFMono-Regular,\'JetBrains Mono\',Menlo,Consolas,monospace" font-size="16" xml:space="preserve">{tspans}</text>'
            f"</g>"
        )

    n_m = len(MOTTOS)
    dur_total = n_m * 4.5
    motto_clips = []
    for i, (m_text, m_col) in enumerate(MOTTOS):
        t0 = i / n_m
        t1 = (i + 0.30) / n_m
        t2 = (i + 0.88) / n_m
        t3 = (i + 0.98) / n_m
        w_px = min(900, len(m_text) * 10 + 24)
        motto_clips.append(
            f'<clipPath id="mc{i}"><rect x="28" y="868" height="26" width="0">'
            f'<animate attributeName="width" values="0;0;{w_px};{w_px};0;0" '
            f'keyTimes="0;{t0:.4f};{t1:.4f};{t2:.4f};{t3:.4f};1" dur="{dur_total:.1f}s" repeatCount="indefinite"/>'
            f"</rect></clipPath>"
            f'<text x="30" y="886" font-family="ui-monospace,SFMono-Regular,\'JetBrains Mono\',Menlo,Consolas,monospace" font-size="15.5" fill="{m_col}" clip-path="url(#mc{i})">{_esc(m_text)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 940" width="1400" height="940">
  <style>
    .ln {{ opacity: 0; animation: a 14s infinite both; }}
    @keyframes a {{ 0%{{opacity:0}} 2%{{opacity:1}} 95%{{opacity:1}} 99%{{opacity:0}} }}
    .cur {{ animation: b 1s steps(1) infinite; }}
    @keyframes b {{ 50%{{opacity:0}} }}
  </style>
  <defs>
    <linearGradient id="ed" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#38bdf8" stop-opacity="0.12"/>
      <stop offset="0.3" stop-color="#3776ab" stop-opacity="0.02"/>
      <stop offset="1" stop-color="#0d1117" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <rect x="1" y="1" width="1398" height="938" rx="16" fill="#0d1117"/>
  <rect x="1" y="1" width="1398" height="938" rx="16" fill="url(#ed)" stroke="#ffffff" stroke-opacity="0.1" stroke-width="1.2"/>
  <path d="M1 17a16 16 0 0 1 16-16h1366a16 16 0 0 1 16 16v35H1z" fill="#ffffff" fill-opacity="0.03"/>
  <line x1="1" y1="52" x2="1399" y2="52" stroke="#ffffff" stroke-opacity="0.08"/>
  <circle cx="30" cy="27" r="6.5" fill="#ff5f57"/>
  <circle cx="52" cy="27" r="6.5" fill="#febc2e"/>
  <circle cx="74" cy="27" r="6.5" fill="#28c840"/>

  <!-- Active Tab -->
  <rect x="104" y="10" width="150" height="43" rx="8" fill="#0d1117" stroke="#ffffff" stroke-opacity="0.08"/>
  <rect x="104" y="48" width="150" height="6" fill="#0d1117"/>
  <line x1="112" y1="11" x2="246" y2="11" stroke="#38bdf8" stroke-width="2"/>
  <g transform="translate(118 21) scale(.16)">
    <path fill="#3776ab" d="M63.4 1.7C31.2 1.7 33.2 15.7 33.2 15.7l.1 14.5H64v4.3H21.1S.5 32.2.5 64.8c0 32.6 18 31.5 18 31.5h10.7V81.1s-.6-18 17.7-18h30.5s17.2.3 17.2-16.6V18.6S97.2 1.7 63.4 1.7zM46.4 11.5c3.1 0 5.5 2.5 5.5 5.5s-2.5 5.5-5.5 5.5-5.5-2.5-5.5-5.5 2.4-5.5 5.5-5.5z"/>
    <path fill="#ffd43b" d="M64.3 126.3c32.2 0 30.2-14 30.2-14l-.1-14.5H63.7v-4.3h42.9s20.6 2.3 20.6-30.3c0-32.6-18-31.5-18-31.5H98.5v15.1s.6 18-17.7 18H50.3s-17.2-.3-17.2 16.6v28S30.5 126.3 64.3 126.3zm17-9.7c-3.1 0-5.5-2.5-5.5-5.5s2.5-5.5 5.5-5.5 5.5 2.5 5.5 5.5-2.4 5.5-5.5 5.5z"/>
  </g>
  <text x="146" y="37" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',Menlo,Consolas,monospace" font-size="14" fill="#e6edf3">about.py</text>
  <text x="1372" y="33" text-anchor="end" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',Menlo,Consolas,monospace" font-size="12.5" fill="#6e7681">Python 3.12 · UTF-8</text>

  {"".join(code_rows)}

  <!-- Integrated Terminal Output -->
  <line x1="1" y1="796" x2="1399" y2="796" stroke="#ffffff" stroke-opacity="0.08"/>
  <text x="30" y="824" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',Menlo,Consolas,monospace" font-size="14" font-weight="700" fill="#34d399">$ python about.py</text>
  <text x="1372" y="824" text-anchor="end" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',Menlo,Consolas,monospace" font-size="11.5" fill="#6e7681">OUTPUT</text>
  <text x="30" y="854" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',Menlo,Consolas,monospace" font-size="15.5" fill="#34d399">Turn AI models into reliable systems → measure → ship.</text>
  {"".join(motto_clips)}
  <text x="30" y="918" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',Menlo,Consolas,monospace" font-size="15.5" fill="#38bdf8">$</text>
  <rect class="cur" x="46" y="904" width="9" height="18" fill="#38bdf8"/>
</svg>"""


def _smooth_spline(pts: list[tuple[float, float]]) -> tuple[str, str]:
    if len(pts) < 2:
        return "", ""
    line_parts = [f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"]
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        cx = (x0 + x1) / 2.0
        line_parts.append(f"C {cx:.1f} {y0:.1f}, {cx:.1f} {y1:.1f}, {x1:.1f} {y1:.1f}")
    line_d = " ".join(line_parts)
    area_d = f"{line_d} L {pts[-1][0]:.1f} 252.0 L {pts[0][0]:.1f} 252.0 Z"
    return line_d, area_d


def build_stats_section_svg(data: dict[str, Any]) -> str:
    monthly = data["monthly"] or [("Dec", 0)] * 12
    max_val = max((v for _, v in monthly), default=1)
    y_top_tick = max(10, int(math.ceil(max_val / 10.0) * 10))

    x_start, x_end = 735.0, 1345.0
    y_top, y_bot = 68.0, 252.0
    pts: list[tuple[float, float]] = []
    n = len(monthly)
    for i, (_lbl, val) in enumerate(monthly):
        x = x_start + (i / max(1, n - 1)) * (x_end - x_start)
        y = y_bot - (val / max(1, y_top_tick)) * (y_bot - y_top)
        pts.append((x, y))

    line_d, area_d = _smooth_spline(pts)
    peak_idx = max(range(len(monthly)), key=lambda i: monthly[i][1])
    peak_lbl, peak_val = monthly[peak_idx]
    px, py = pts[peak_idx]

    grid_lines = []
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        gy = y_bot - frac * (y_bot - y_top)
        gv = int(round(frac * y_top_tick))
        grid_lines.append(
            f'<line x1="{x_start}" y1="{gy:.1f}" x2="{x_end}" y2="{gy:.1f}" stroke="#ffffff" stroke-opacity="0.06"/>'
            f'<text x="{x_end + 10}" y="{gy + 4:.1f}" font-family="ui-monospace,SFMono-Regular,\'JetBrains Mono\',monospace" font-size="11.5" fill="#6e7681">{gv}</text>'
        )

    month_labels = []
    for i, (lbl, _v) in enumerate(monthly):
        if i % 2 == 0 or i == n - 1:
            mx = pts[i][0]
            month_labels.append(
                f'<text x="{mx:.1f}" y="274" text-anchor="middle" font-family="ui-monospace,SFMono-Regular,\'JetBrains Mono\',monospace" font-size="12" fill="#7d8590">{_esc(lbl)}</text>'
            )

    streaks = data["streaks"]
    glances = [
        (str(data["total_stars"]), "Stars earned", "across public repos"),
        (str(data["total_contribs"]), "Contributions", "last 12 months"),
        (str(data["public_repos"]), "Repositories", "public on GitHub"),
        (str(streaks["active_days"]), "Active days", "in the last year"),
        (str(len(data["languages"])), "Languages", "used across repos"),
    ]
    glance_svg = []
    col_w = 1340 / len(glances)
    for idx, (big, lbl, sub) in enumerate(glances):
        gx = 36 + idx * col_w
        if idx > 0:
            glance_svg.append(f'<line x1="{gx - 12:.1f}" y1="444" x2="{gx - 12:.1f}" y2="546" stroke="#ffffff" stroke-opacity="0.07"/>')
        glance_svg.append(
            f'<text x="{gx:.1f}" y="478" font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',sans-serif" font-size="44" font-weight="800" fill="#38bdf8">{_esc(big)}</text>'
            f'<text x="{gx:.1f}" y="514" font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',sans-serif" font-size="16" font-weight="600" fill="#e6edf3">{_esc(lbl)}</text>'
            f'<text x="{gx:.1f}" y="538" font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',sans-serif" font-size="13" fill="#7d8590">{_esc(sub)}</text>'
        )

    # Language stacked bar + legend + donut chart
    langs = data["languages"] or [("Python", 90.0, "#3572A5"), ("JavaScript", 10.0, "#f1e05a")]
    bar_x, bar_y, bar_w, bar_h = 740.0, 680.0, 610.0, 12.0
    bar_rects = []
    cur_x = bar_x
    for i, (_lname, pct, col) in enumerate(langs):
        seg_w = (pct / 100.0) * bar_w if i < len(langs) - 1 else (bar_x + bar_w - cur_x)
        seg_w = max(4.0, seg_w)
        bar_rects.append(f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" fill="{col}"/>')
        cur_x += seg_w

    legend_svg = []
    for idx, (lname, pct, col) in enumerate(langs[:6]):
        col_i = idx % 2
        row_i = idx // 2
        lx = 740 + col_i * 300
        ly = 724 + row_i * 34
        legend_svg.append(
            f'<circle cx="{lx + 7}" cy="{ly - 5}" r="6" fill="{col}"/>'
            f'<text x="{lx + 22}" y="{ly}" font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',sans-serif" font-size="15.5" font-weight="600" fill="#e6edf3">{_esc(lname)} <tspan fill="#38bdf8">{pct:.1f}%</tspan></text>'
        )

    # Donut chart via stroke-dasharray on r=34 (circumference ~ 213.63)
    radius = 34.0
    circ = 2.0 * math.pi * radius
    donut_segs = []
    offset = 0.0
    for _lname, pct, col in langs:
        dash = (pct / 100.0) * circ
        donut_segs.append(
            f'<circle cx="792" cy="856" r="{radius}" fill="none" stroke="{col}" stroke-width="13" '
            f'stroke-dasharray="{dash:.2f} {circ:.2f}" stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 792 856)"/>'
        )
        offset += dash

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 920" width="1400" height="920">
  <defs>
    <linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#38bdf8" stop-opacity="0.42"/>
      <stop offset="0.7" stop-color="#6366f1" stop-opacity="0.14"/>
      <stop offset="1" stop-color="#0d1117" stop-opacity="0.0"/>
    </linearGradient>
    <linearGradient id="streakGlow" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#38bdf8"/>
      <stop offset="1" stop-color="#818cf8"/>
    </linearGradient>
    <clipPath id="barClip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6"/></clipPath>
  </defs>

  <rect x="1" y="1" width="1398" height="918" rx="16" fill="#0d1117" stroke="#ffffff" stroke-opacity="0.1" stroke-width="1.2"/>

  <!-- Section 1: Profile + Contribution Spline -->
  <text x="36" y="42" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',monospace" font-size="12" font-weight="700" letter-spacing="1.4" fill="#34d399">// PROFILE</text>

  <circle cx="74" cy="96" r="34" fill="#0f172a" stroke="#38bdf8" stroke-width="2.5" stroke-opacity="0.8"/>
  <g transform="translate(52 74) scale(1.83)">
    <path fill="#e6edf3" d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0 0 24 12c0-6.63-5.37-12-12-12z"/>
  </g>
  <text x="128" y="92" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="30" font-weight="800" fill="#38bdf8">{_esc(data["login"])}</text>
  <text x="128" y="120" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="18" font-weight="500" fill="#cbd5e1">{_esc(data["name"])}</text>

  <line x1="36" y1="150" x2="660" y2="150" stroke="#ffffff" stroke-opacity="0.08"/>
  <text x="36" y="182" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="16" fill="#cbd5e1">Contributions in the last year</text>
  <text x="656" y="182" text-anchor="end" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',monospace" font-size="16" font-weight="700" fill="#38bdf8">{data["total_contribs"]}</text>

  <line x1="36" y1="198" x2="660" y2="198" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="36" y="226" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="16" fill="#cbd5e1">Public repositories</text>
  <text x="656" y="226" text-anchor="end" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',monospace" font-size="16" font-weight="700" fill="#38bdf8">{data["public_repos"]}</text>

  <line x1="36" y1="242" x2="660" y2="242" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="36" y="270" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="16" fill="#cbd5e1">Joined GitHub</text>
  <text x="656" y="270" text-anchor="end" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',monospace" font-size="16" font-weight="700" fill="#38bdf8">{_esc(data["joined"])}</text>

  <line x1="36" y1="286" x2="660" y2="286" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="36" y="314" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="16" fill="#cbd5e1">Email</text>
  <text x="656" y="314" text-anchor="end" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',monospace" font-size="15.5" font-weight="600" fill="#38bdf8">{_esc(data["email"])}</text>

  <!-- Contribution Area Spline Chart -->
  <text x="{x_end}" y="42" text-anchor="end" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',monospace" font-size="13" fill="#cbd5e1">contributions in the last year</text>
  {"".join(grid_lines)}
  <path d="{area_d}" fill="url(#areaGrad)"/>
  <path d="{line_d}" fill="none" stroke="#38bdf8" stroke-width="3" stroke-linecap="round"/>
  <circle cx="{px:.1f}" cy="{py:.1f}" r="5.5" fill="#0d1117" stroke="#38bdf8" stroke-width="2.5"/>
  <text x="{px - 10:.1f}" y="{max(64.0, py - 12):.1f}" text-anchor="end" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',monospace" font-size="13" font-weight="700" fill="#38bdf8">{peak_val} · {_esc(peak_lbl)}</text>
  {"".join(month_labels)}

  <!-- Section 2: At a Glance -->
  <line x1="36" y1="354" x2="1364" y2="354" stroke="#ffffff" stroke-opacity="0.08"/>
  <text x="36" y="388" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',monospace" font-size="12" font-weight="700" letter-spacing="1.4" fill="#34d399">// AT A GLANCE</text>
  <text x="36" y="422" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="28" font-weight="800" fill="#f0f6fc">The numbers<tspan fill="#38bdf8">.</tspan></text>
  {"".join(glance_svg)}

  <!-- Section 3: Streak + Languages -->
  <line x1="36" y1="578" x2="1364" y2="578" stroke="#ffffff" stroke-opacity="0.08"/>

  <!-- Left: Streak -->
  <text x="36" y="612" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',monospace" font-size="12" font-weight="700" letter-spacing="1.4" fill="#34d399">// STREAK</text>
  <text x="36" y="648" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="28" font-weight="800" fill="#f0f6fc">Every day counts<tspan fill="#38bdf8">.</tspan></text>

  <circle cx="114" cy="776" r="64" fill="#0f172a" stroke="#ffffff" stroke-opacity="0.08" stroke-width="6"/>
  <circle cx="114" cy="776" r="64" fill="none" stroke="url(#streakGlow)" stroke-width="6" stroke-linecap="round" stroke-dasharray="320 420" transform="rotate(-90 114 776)"/>
  <text x="114" y="776" text-anchor="middle" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="40" font-weight="800" fill="#38bdf8">{streaks["current"]}</text>
  <text x="114" y="804" text-anchor="middle" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',monospace" font-size="12" font-weight="700" letter-spacing="1.2" fill="#cbd5e1">{"DAY" if streaks["current"] == 1 else "DAYS"}</text>

  <text x="242" y="714" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="17" fill="#cbd5e1">Total</text>
  <text x="378" y="714" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="22" font-weight="800" fill="#38bdf8">{data["total_contribs"]} <tspan font-size="13.5" font-weight="500" fill="#7d8590">in last year</tspan></text>

  <line x1="242" y1="736" x2="656" y2="736" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="242" y="772" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="17" fill="#cbd5e1">Current</text>
  <text x="378" y="772" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="22" font-weight="800" fill="#38bdf8">{streaks["current"]} {"day" if streaks["current"] == 1 else "days"} <tspan font-size="13.5" font-weight="500" fill="#7d8590">{_esc(streaks["current_range"])}</tspan></text>

  <line x1="242" y1="794" x2="656" y2="794" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="242" y="830" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="17" fill="#cbd5e1">Longest</text>
  <text x="378" y="830" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="22" font-weight="800" fill="#38bdf8">{streaks["longest"]} {"day" if streaks["longest"] == 1 else "days"} <tspan font-size="13.5" font-weight="500" fill="#7d8590">{_esc(streaks["longest_range"])}</tspan></text>

  <!-- Right: Languages -->
  <line x1="698" y1="598" x2="698" y2="886" stroke="#ffffff" stroke-opacity="0.07"/>
  <text x="740" y="612" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',monospace" font-size="12" font-weight="700" letter-spacing="1.4" fill="#34d399">// LANGUAGES</text>
  <text x="740" y="648" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="28" font-weight="800" fill="#f0f6fc">What I write<tspan fill="#38bdf8">.</tspan></text>

  <g clip-path="url(#barClip)">{"".join(bar_rects)}</g>
  {"".join(legend_svg)}

  <circle cx="792" cy="856" r="34" fill="none" stroke="#1e293b" stroke-width="13"/>
  {"".join(donut_segs)}
  <text x="846" y="852" font-family="ui-monospace,SFMono-Regular,'JetBrains Mono',monospace" font-size="12" font-weight="700" letter-spacing="1.2" fill="#34d399">PRIMARY STACK</text>
  <text x="846" y="874" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="16" font-weight="600" fill="#cbd5e1">Python · FastAPI · JavaScript · Data Science</text>
</svg>"""


def _update_readme_projects(recent_repos: list[dict[str, str]]) -> None:
    readme_path = ROOT_DIR / "README.md"
    if not readme_path.exists():
        return
    content = readme_path.read_text(encoding="utf-8")
    start_tag = "<!-- PROJECTS:START -->"
    end_tag = "<!-- PROJECTS:END -->"
    if start_tag not in content or end_tag not in content:
        return

    rows = [
        "| Project | Stack | Overview |",
        "|---|---|---|",
    ]
    for item in recent_repos[:6]:
        rows.append(
            f"| **[{item['name']}]({item['url']})** | `{item['language']}` | {item['full']} |"
        )
    block = f"{start_tag}\n" + "\n".join(rows) + f"\n{end_tag}"
    updated = re.sub(
        rf"{re.escape(start_tag)}.*?{re.escape(end_tag)}",
        block,
        content,
        flags=re.DOTALL,
    )
    if updated != content:
        readme_path.write_text(updated, encoding="utf-8")


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    data = _fetch_profile_data()

    (ASSETS_DIR / "section-about.svg").write_text(
        build_section_header("01", "About Me", "Applied AI Engineer · Mumbai"),
        encoding="utf-8",
    )
    (ASSETS_DIR / "section-stats.svg").write_text(
        build_section_header("02", "GitHub Stats", "Updated automatically via GitHub Actions"),
        encoding="utf-8",
    )
    (ASSETS_DIR / "about-hero.svg").write_text(
        build_about_hero_svg(data),
        encoding="utf-8",
    )
    (ASSETS_DIR / "about-code.svg").write_text(
        build_about_code_svg(),
        encoding="utf-8",
    )
    (ASSETS_DIR / "stats-section.svg").write_text(
        build_stats_section_svg(data),
        encoding="utf-8",
    )
    _update_readme_projects(data["recent_repos"])
    print(
        f"Generated SVGs in {ASSETS_DIR} "
        f"(contribs={data['total_contribs']}, repos={data['public_repos']}, "
        f"stars={data['total_stars']}, streak={data['streaks']['current']}/{data['streaks']['longest']})"
    )


if __name__ == "__main__":
    main()
