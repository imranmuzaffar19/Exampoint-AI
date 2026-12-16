#!/usr/bin/env python3
"""
Exampoint AI - Local Web Server & Google Gemini Search Grounding Proxy.

Zero third-party dependencies: runs using Python 3.9+ standard library.
Serves the frontend from ./public and exposes JSON API endpoints for
10-year PYQ analysis and AI-predicted sample paper generation powered by
Google Gemini API + Google Search Grounding.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import docx_exporter

BASE_DIR = Path(__file__).resolve().parent
PUBLIC_DIR = BASE_DIR
ENV_PATH = BASE_DIR / ".env"
ALLOWED_STATIC_FILES = {
    "index.html",
    "styles.css",
    "app.js",
    "demo_data.js",
    "gemini_client.js",
}

DEFAULT_MODEL = "gemini-3.5-flash"
FALLBACK_MODEL = "gemini-3.1-flash-lite"

AVAILABLE_MODELS = [
    {
        "id": "gemini-3.5-flash",
        "label": "Gemini 3.5 Flash (Recommended — High Accuracy)",
        "description": "Strong mathematical & scientific reasoning for mistake-free sample papers",
    },
    {
        "id": "gemini-3.1-flash-lite",
        "label": "Gemini 3.1 Flash-Lite (Fast Fallback)",
        "description": "Ultra-fast lightweight model",
    },
    {
        "id": "gemini-3.8-flash",
        "label": "Gemini 3.8 Flash",
        "description": "High-efficiency reasoning model (may require higher quota tier)",
    },
    {
        "id": "gemini-3.1-pro-preview",
        "label": "Gemini 3.1 Pro Preview",
        "description": "Deep reasoning for complex JEE Advanced & multi-step derivations",
    },
    {
        "id": "gemini-flash-latest",
        "label": "Gemini Flash Latest",
        "description": "Rolling latest Gemini Flash alias",
    },
]

EXAM_CATALOG = [
    {
        "id": "jee-main",
        "name": "JEE Main",
        "category": "National Competitive Exams",
        "conductingBody": "National Testing Agency (NTA)",
        "defaultMarks": 300,
        "durationMinutes": 180,
        "markingScheme": "+4 correct, -1 incorrect (MCQs & Numerical)",
        "subjects": [
            "All Subjects (PCM Combined)",
            "Physics",
            "Chemistry",
            "Mathematics",
        ],
        "notes": "Covers Paper 1 (B.E./B.Tech) multi-shift trends across Jan & April sessions.",
    },
    {
        "id": "jee-advanced",
        "name": "JEE Advanced",
        "category": "National Competitive Exams",
        "conductingBody": "IITs (Rotational)",
        "defaultMarks": 360,
        "durationMinutes": 180,
        "markingScheme": "Variable: Single/Multi-correct, Numerical, Matrix Match (partial & negative marking)",
        "subjects": [
            "All Subjects (PCM Combined)",
            "Physics",
            "Chemistry",
            "Mathematics",
        ],
        "notes": "Analyzes Paper 1 & Paper 2 multi-concept questions and difficulty spikes.",
    },
    {
        "id": "neet-ug",
        "name": "NEET UG",
        "category": "National Competitive Exams",
        "conductingBody": "National Testing Agency (NTA)",
        "defaultMarks": 720,
        "durationMinutes": 180,
        "markingScheme": "+4 correct, -1 incorrect (180 compulsory questions)",
        "subjects": [
            "All Subjects (PCB Combined)",
            "Biology (Botany & Zoology)",
            "Physics",
            "Chemistry",
        ],
        "notes": "Tracks NCERT line-by-line weightage, assertion-reason, and statement-based trends.",
    },
    {
        "id": "12th-cbse",
        "name": "12th CBSE",
        "category": "Class 12th Board Exams",
        "conductingBody": "Central Board of Secondary Education (CBSE)",
        "defaultMarks": 70,
        "durationMinutes": 180,
        "markingScheme": "No negative marking; MCQs, Assertion-Reason, Short, Case-Study & Long Answer",
        "subjects": [
            "Physics",
            "Chemistry",
            "Mathematics",
            "Biology",
            "English Core",
            "Computer Science",
            "Accountancy",
            "Economics",
            "Business Studies",
        ],
        "notes": "Includes CBSE rationalized NCERT syllabus & competency-based case study shift.",
    },
    {
        "id": "12th-jkbose",
        "name": "12th JKBOSE",
        "category": "Class 12th Board Exams",
        "conductingBody": "J&K Board of School Education (JKBOSE)",
        "defaultMarks": 70,
        "durationMinutes": 180,
        "markingScheme": "No negative marking; Objective/MCQs, Very Short, Short, and Long Answer (with internal choice)",
        "subjects": [
            "Physics",
            "Chemistry",
            "Mathematics",
            "Biology",
            "English",
            "Computer Science",
            "Economics",
            "Accountancy",
        ],
        "notes": "Covers Soft Zone & Hard Zone papers, JKBOSE blueprint & NCERT alignment.",
    },
    {
        "id": "12th-isc",
        "name": "12th ISC",
        "category": "Class 12th Board Exams",
        "conductingBody": "CISCE",
        "defaultMarks": 70,
        "durationMinutes": 180,
        "markingScheme": "Section A (Objective/Short) + Section B/C (Analytical & Descriptive)",
        "subjects": [
            "Physics",
            "Chemistry",
            "Mathematics",
            "Biology",
            "English Literature",
            "Computer Science",
            "Commerce",
            "Economics",
        ],
        "notes": "Tracks CISCE specimen and previous year paper distributions.",
    },
    {
        "id": "10th-cbse",
        "name": "10th CBSE",
        "category": "Class 10th Board Exams",
        "conductingBody": "Central Board of Secondary Education (CBSE)",
        "defaultMarks": 80,
        "durationMinutes": 180,
        "markingScheme": "50% Competency-focused, MCQs, Short Answer, Long Answer & Case Studies",
        "subjects": [
            "Mathematics (Standard)",
            "Mathematics (Basic)",
            "Science",
            "Social Science",
            "English Language & Literature",
        ],
        "notes": "Covers CBSE 10th Standard/Basic and competency question evolution.",
    },
    {
        "id": "10th-jkbose",
        "name": "10th JKBOSE",
        "category": "Class 10th Board Exams",
        "conductingBody": "J&K Board of School Education (JKBOSE)",
        "defaultMarks": 80,
        "durationMinutes": 180,
        "markingScheme": "No negative marking; Objective, Short & Long Answer with JKBOSE unit-wise marks",
        "subjects": [
            "Mathematics",
            "Science (Physics, Chemistry, Bio)",
            "Social Science",
            "English",
        ],
        "notes": "Covers JKBOSE Class 10 Soft & Hard Zone previous year sets.",
    },
    {
        "id": "cuet-ug",
        "name": "CUET UG",
        "category": "National Competitive Exams",
        "conductingBody": "National Testing Agency (NTA)",
        "defaultMarks": 250,
        "durationMinutes": 60,
        "markingScheme": "+5 correct, -1 incorrect (NCERT Class 12 Domain MCQs)",
        "subjects": [
            "Physics",
            "Chemistry",
            "Mathematics",
            "Biology",
            "Accountancy",
            "Economics",
            "General Test",
            "English",
        ],
        "notes": "Tracks NCERT Class 12 domain-specific high-frequency MCQs.",
    },
    {
        "id": "gate",
        "name": "GATE",
        "category": "National Competitive Exams",
        "conductingBody": "IISc / IITs",
        "defaultMarks": 100,
        "durationMinutes": 180,
        "markingScheme": "+1/+2 marks; -1/3 or -2/3 negative for MCQs, 0 negative for MSQ/NAT",
        "subjects": [
            "Computer Science & IT (CS)",
            "Data Science & AI (DA)",
            "Electronics & Comm. (EC)",
            "Mechanical Engineering (ME)",
            "Electrical Engineering (EE)",
        ],
        "notes": "Analyzes 10-year IIT/IISc GATE paper topic distribution & NAT/MSQ ratios.",
    },
    {
        "id": "custom",
        "name": "Custom Exam (Specify Any Exam)",
        "category": "Custom",
        "conductingBody": "User Specified",
        "defaultMarks": 100,
        "durationMinutes": 180,
        "markingScheme": "Auto-detected via Google Search Grounding",
        "subjects": ["General / Full Syllabus"],
        "notes": "Enter any board, state, university, or competitive exam name.",
    },
]


def load_dotenv(path: Path, override: bool = False) -> None:
    """Load simple KEY=VALUE pairs from .env into os.environ."""
    if not path.is_file():
        return
    try:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and value and (override or key not in os.environ):
                os.environ[key] = value
    except OSError:
        pass


def get_api_key(payload: dict) -> str:
    """Resolve Gemini API key from request payload or live .env environment."""
    user_key = str(payload.get("apiKey") or "").strip()
    if user_key:
        return user_key
    load_dotenv(ENV_PATH, override=True)
    return os.environ.get("GEMINI_API_KEY", "").strip()


def validate_model_name(model: str) -> str:
    """Ensure model name contains only safe identifier characters."""
    cleaned = (model or DEFAULT_MODEL).strip()
    if not re.fullmatch(r"[a-zA-Z0-9._-]+", cleaned):
        raise ValueError("Invalid Gemini model identifier.")
    return cleaned


def extract_json_from_text(text: str) -> dict:
    """Parse JSON from Gemini response text, tolerating markdown fences and LaTeX escapes."""
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Gemini returned an empty response.")

    def _try_parse(candidate: str):
        repaired = docx_exporter.repair_json_latex_escapes(candidate)
        try:
            return json.loads(repaired)
        except json.JSONDecodeError:
            return json.loads(candidate)

    try:
        return _try_parse(cleaned)
    except json.JSONDecodeError:
        pass

    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fenced:
        candidate = fenced.group(1).strip()
        try:
            return _try_parse(candidate)
        except json.JSONDecodeError:
            pass

    first_brace = cleaned.find("{")
    last_brace = cleaned.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        candidate = cleaned[first_brace : last_brace + 1]
        try:
            return _try_parse(candidate)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Could not parse structured JSON from model output: {exc}") from exc

    raise ValueError("Model response did not contain a valid JSON object.")


def extract_grounding_sources(response_json: dict) -> dict:
    """Extract search queries and clickable web sources from Gemini groundingMetadata."""
    candidates = response_json.get("candidates") or []
    if not candidates:
        return {"searchQueries": [], "webSources": []}

    metadata = candidates[0].get("groundingMetadata") or {}
    queries = metadata.get("webSearchQueries") or []
    chunks = metadata.get("groundingChunks") or []

    seen_urls = set()
    sources = []
    for chunk in chunks:
        web = chunk.get("web") or {}
        url = (web.get("uri") or "").strip()
        title = (web.get("title") or "").strip() or url
        if url and url not in seen_urls:
            seen_urls.add(url)
            sources.append({"title": title, "url": url})

    return {
        "searchQueries": queries,
        "webSources": sources,
    }


_PACE_LOCK = threading.Lock()
_LAST_DISPATCH_TS = 0.0
_ADAPTIVE_GAP = 0.35
_MODEL_COOLDOWN: dict[str, float] = {}
_SEARCH_COOLDOWN_UNTIL = 0.0
_SYLLABUS_CACHE: dict[tuple[str, str, str], tuple[float, dict, dict]] = {}
_JOB_PROGRESS: dict[str, dict] = {}


def _set_job_progress(job_id: str, stage: str, detail: str) -> None:
    if not job_id:
        return
    with _PACE_LOCK:
        _JOB_PROGRESS[job_id] = {
            "stage": stage,
            "detail": detail,
            "updatedAt": time.monotonic(),
        }
        if len(_JOB_PROGRESS) > 64:
            oldest = sorted(_JOB_PROGRESS.items(), key=lambda kv: kv[1].get("updatedAt", 0))[:16]
            for k, _ in oldest:
                _JOB_PROGRESS.pop(k, None)


def _pace_gemini_dispatch() -> None:
    """Space outgoing Gemini API calls smoothly; slows slightly after 429 to stay inside 15 RPM."""
    global _LAST_DISPATCH_TS
    with _PACE_LOCK:
        now = time.monotonic()
        wait_s = (_LAST_DISPATCH_TS + _ADAPTIVE_GAP) - now
        if wait_s > 0:
            time.sleep(wait_s)
        _LAST_DISPATCH_TS = time.monotonic()


def _post_generate_content(
    api_key: str,
    model: str,
    prompt: str,
    system_instruction: str,
    temperature: float,
    use_search: bool,
    timeout: int,
) -> dict:
    """Execute a single Gemini generateContent HTTP request."""
    _pace_gemini_dispatch()
    safe_model = validate_model_name(model)
    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{urllib.parse.quote(safe_model, safe='')}:generateContent"
    )

    gen_config = {
        "temperature": temperature,
        "maxOutputTokens": 32768,
    }
    if not use_search:
        gen_config["responseMimeType"] = "application/json"

    body = {
        "system_instruction": {"parts": [{"text": system_instruction}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": gen_config,
    }
    if use_search:
        body["tools"] = [{"google_search": {}}]

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )

    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        err_body = err.read().decode("utf-8", errors="replace")
        try:
            err_json = json.loads(err_body)
            message = err_json.get("error", {}).get("message") or err_body
        except json.JSONDecodeError:
            message = err_body or str(err)
        raise RuntimeError(f"Gemini API HTTP {err.code}: {message}") from err
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        raise RuntimeError(f"Network/timeout error contacting Gemini API ({safe_model}): {err}") from err


def call_gemini_with_search(
    api_key: str,
    model: str,
    prompt: str,
    system_instruction: str,
    temperature: float = 0.25,
    timeout: int = 140,
    use_search: bool = True,
) -> tuple[dict, dict]:
    """Call Gemini generateContent with optional Google Search grounding and rate-limit retry/fallback."""
    safe_model = validate_model_name(model)
    fallback_note = ""
    effective_model = safe_model
    response_json = None

    global _SEARCH_COOLDOWN_UNTIL
    attempts = []
    search_cooled = time.monotonic() < _SEARCH_COOLDOWN_UNTIL
    if use_search and not search_cooled:
        attempts.append((safe_model, True, min(timeout, 25)))
    attempts.append((safe_model, False, timeout))
    if safe_model != DEFAULT_MODEL:
        attempts.append((DEFAULT_MODEL, False, timeout))
    if safe_model != FALLBACK_MODEL and DEFAULT_MODEL != FALLBACK_MODEL:
        attempts.append((FALLBACK_MODEL, False, timeout))
    if "gemini-3.5-flash-lite" not in (safe_model, DEFAULT_MODEL, FALLBACK_MODEL):
        attempts.append(("gemini-3.5-flash-lite", False, timeout))

    last_error = None
    for idx, (cand_model, cand_search, cand_timeout) in enumerate(attempts):
        with _PACE_LOCK:
            cooled_until = _MODEL_COOLDOWN.get(cand_model, 0.0)
        has_alt = any(
            m != cand_model and time.monotonic() >= _MODEL_COOLDOWN.get(m, 0.0)
            for (m, _, _) in attempts[idx + 1 :]
        )
        if time.monotonic() < cooled_until and has_alt:
            continue

        for rate_try in range(2):
            try:
                response_json = _post_generate_content(
                    api_key=api_key,
                    model=cand_model,
                    prompt=prompt,
                    system_instruction=system_instruction,
                    temperature=temperature,
                    use_search=cand_search,
                    timeout=cand_timeout,
                )
                effective_model = cand_model
                if not cand_search and use_search and (last_error is not None or search_cooled):
                    reason = last_error or "search quota cooldown active"
                    fallback_note = (
                        f"Google Search Grounding unavailable on this API key/tier ({reason}); "
                        f"generated directly using {effective_model}."
                    )
                break
            except RuntimeError as exc:
                last_error = str(exc)
                if "API_KEY_INVALID" in last_error or "API key not valid" in last_error or "HTTP 401" in last_error:
                    raise
                is_rate_limit = "HTTP 429" in last_error or "RESOURCE_EXHAUSTED" in last_error
                is_transient = "HTTP 503" in last_error or "UNAVAILABLE" in last_error or "high demand" in last_error.lower() or "timed out" in last_error.lower()
                err_low = last_error.lower()
                is_daily_exhausted = is_rate_limit and any(
                    tok in err_low for tok in ("free_tier_requests", "perday", "per_day", "requests per day", "limit: 0")
                )
                if cand_search and (is_rate_limit or "search" in err_low or "google_search" in err_low):
                    _SEARCH_COOLDOWN_UNTIL = time.monotonic() + 600.0
                if is_rate_limit:
                    with _PACE_LOCK:
                        _MODEL_COOLDOWN[cand_model] = time.monotonic() + (600.0 if is_daily_exhausted else 180.0)
                    if is_daily_exhausted or has_alt:
                        break
                    global _ADAPTIVE_GAP
                    with _PACE_LOCK:
                        _ADAPTIVE_GAP = min(1.2, _ADAPTIVE_GAP + 0.4)
                if (is_rate_limit or is_transient) and not cand_search and rate_try == 0 and not has_alt:
                    m_delay = re.search(r"retry in (\d+(?:\.\d+)?)s", last_error, re.IGNORECASE)
                    wait_s = min(float(m_delay.group(1)) + 1.0, 12.0) if (is_rate_limit and m_delay) else (8.0 if is_rate_limit else 3.0)
                    time.sleep(wait_s)
                    continue
                break
        if response_json is not None:
            break
        if idx == len(attempts) - 1:
            raise RuntimeError(last_error or "Gemini API failed.")

    if response_json is None:
        raise RuntimeError(last_error or "Gemini API failed.")

    candidates = response_json.get("candidates") or []
    if not candidates:
        block_reason = response_json.get("promptFeedback", {}).get("blockReason")
        raise RuntimeError(
            f"Gemini returned no candidates{f' (blocked: {block_reason})' if block_reason else ''}."
        )

    parts = candidates[0].get("content", {}).get("parts") or []
    text_chunks = [p.get("text", "") for p in parts if "text" in p]
    full_text = "\n".join(text_chunks).strip()

    parsed = extract_json_from_text(full_text)
    grounding = extract_grounding_sources(response_json)
    grounding["effectiveModel"] = effective_model
    if fallback_note:
        grounding["fallbackNote"] = fallback_note
    return parsed, grounding


def build_syllabus_prompt(payload: dict) -> tuple[str, str]:
    """Construct prompt to fetch the official syllabus for a specific appearing academic year."""
    exam = str(payload.get("exam") or "12th CBSE").strip()
    subject = str(payload.get("subject") or "Physics").strip()
    years = int(payload.get("years") or 15)
    years = max(3, min(years, 20))
    start_year = 2026 - years + 1
    appearing_year = str(payload.get("appearingYear") or "2026-27 (Appearing 2027)").strip()

    system_instruction = (
        "You are Exampoint AI, an official curriculum & exam syllabus specialist. "
        "Use Google Search when available to verify the exact official prescribed syllabus, "
        "rationalized/deleted topics, and chapter-wise marks blueprint for the requested academic year. "
        "Respond ONLY with valid JSON."
    )

    prompt = f"""Fetch and structure the exact official syllabus for the student's appearing exam year:
- Exam: {exam}
- Subject / Stream: {subject}
- Appearing Academic Year: {appearing_year}

Account specifically for that academic year's official curriculum (e.g., CBSE rationalized NCERT syllabus, JKBOSE Soft/Hard Zone syllabus, NTA JEE/NEET syllabus updates for {appearing_year}).

Return ONLY a single valid JSON object matching this schema:
{{
  "exam": "{exam}",
  "subject": "{subject}",
  "appearingYear": "{appearing_year}",
  "syllabusTitle": "Official {exam} {subject} Syllabus ({appearing_year})",
  "effectiveBoardNotice": "1-2 sentence summary of official syllabus status / rationalization for {appearing_year}",
  "paperFormatSummary": "Official marks, duration, and subjective/objective structure for {appearing_year}",
  "includedUnits": [
    {{
      "unit": "Unit Name",
      "marksWeightage": "e.g. 16 marks or 15%",
      "chapters": [
        {{
          "chapter": "Chapter Name",
          "includedTopics": ["Topic 1", "Topic 2", "Topic 3"]
        }}
      ]
    }}
  ],
  "deletedOrExcludedTopics": [
    "Explicitly deleted/excluded topic or chapter for {appearing_year} (so sample papers NEVER ask it)"
  ]
}}

Rules:
- List ALL active units and chapters prescribed for {appearing_year}.
- Be explicit in `deletedOrExcludedTopics` (if nothing was deleted for this exam/year, return `[]`).
"""
    return system_instruction, prompt


def fetch_syllabus(api_key: str, model: str, payload: dict) -> tuple[dict, dict]:
    """Fetch official syllabus for the requested exam, subject, and appearing year (cached 1h)."""
    exam = str(payload.get("exam") or "12th CBSE").strip()
    subject = str(payload.get("subject") or "Physics").strip()
    appearing_year = str(payload.get("appearingYear") or "2026-27 (Appearing 2027)").strip()
    cache_key = (exam.lower(), subject.lower(), appearing_year.lower())
    cached = _SYLLABUS_CACHE.get(cache_key)
    if cached and (time.monotonic() - cached[0]) < 3600.0:
        return json.loads(json.dumps(cached[1])), dict(cached[2])
    sys_inst, prompt = build_syllabus_prompt(payload)
    syl, grounding = call_gemini_with_search(
        api_key=api_key,
        model=model,
        prompt=prompt,
        system_instruction=sys_inst,
        temperature=0.15,
        timeout=60,
    )
    if isinstance(syl, dict) and syl.get("includedUnits"):
        _SYLLABUS_CACHE[cache_key] = (time.monotonic(), json.loads(json.dumps(syl)), dict(grounding))
    return syl, grounding


def format_syllabus_constraints(syllabus_ctx: dict, appearing_year: str) -> str:
    """Format fetched syllabus JSON into strict prompt instructions."""
    if not isinstance(syllabus_ctx, dict) or not syllabus_ctx:
        return f"- Strictly follow the official {appearing_year} syllabus (including rationalized/updated deletions)."

    lines = [f"- Appearing Exam Year: {syllabus_ctx.get('appearingYear') or appearing_year}"]
    if syllabus_ctx.get("effectiveBoardNotice"):
        lines.append(f"- Official Syllabus Rule: {syllabus_ctx['effectiveBoardNotice']}")

    included_chapters = []
    for unit in syllabus_ctx.get("includedUnits") or []:
        if not isinstance(unit, dict):
            continue
        for ch in unit.get("chapters") or []:
            if isinstance(ch, dict) and ch.get("chapter"):
                topics = ", ".join((ch.get("includedTopics") or [])[:5])
                included_chapters.append(f"{ch['chapter']}{f' ({topics})' if topics else ''}")
    if included_chapters:
        lines.append(f"- ONLY USE THESE PRESCRIBED CHAPTERS/TOPICS: {'; '.join(included_chapters)}")

    deleted = [str(d) for d in (syllabus_ctx.get("deletedOrExcludedTopics") or []) if d]
    if deleted:
        lines.append(f"- STRICTLY FORBIDDEN (DELETED/EXCLUDED IN {appearing_year}): {'; '.join(deleted)}")

    return "\n".join(lines)


def build_analysis_prompt(payload: dict) -> tuple[str, str]:
    """Construct system instruction and user prompt for 15-year authentic PYQ analysis."""
    exam = str(payload.get("exam") or "JEE Main").strip()
    subject = str(payload.get("subject") or "Physics").strip()
    years = int(payload.get("years") or 15)
    years = max(3, min(years, 20))
    appearing_year = str(payload.get("appearingYear") or "2026-27 (Appearing 2027)").strip()
    custom_focus = str(payload.get("customFocus") or "").strip()
    syllabus_ctx = payload.get("syllabusContext") or {}

    end_year = 2026
    start_year = end_year - years + 1

    system_instruction = (
        "You are Exampoint AI, an expert Indian & international exam psychometrician and PYQ analyst. "
        "You MUST use the Google Search tool when available to fetch authentic previous year question papers "
        "(official CBSE/JKBOSE/NTA/IIT/CISCE past papers, marking schemes, and question archives), "
        "official syllabus rationalizations, and real chapter-wise question frequencies across the requested "
        "15-year span. Respond ONLY with valid JSON matching the exact schema requested—no markdown prose outside JSON."
    )

    syllabus_block = format_syllabus_constraints(syllabus_ctx, appearing_year)

    prompt = f"""Perform a deep, authentic {years}-year previous year question paper (PYQ) analysis using official past papers for:
- Exam: {exam}
- Subject / Stream: {subject}
- Authentic PYQ Archive Window: {start_year} to {end_year} (Last {years} Years)
- Student Appearing Exam Year: {appearing_year}
{syllabus_block}
{f"- Additional User Focus: {custom_focus}" if custom_focus else ""}

Fetch and synthesize data from authentic {exam} {subject} official question papers ({start_year}–{end_year}, including CBSE All-India/Delhi sets, JKBOSE Soft/Hard Zone sets, or NTA multi-shift papers as applicable):
1. Official {exam} pattern, total marks, duration, marking scheme, and prescribed syllabus for {appearing_year}.
2. Real chapter-wise / unit-wise weightage percentages and average number of questions asked across authentic {start_year}–{end_year} papers (filtering predictions strictly to {appearing_year}'s active syllabus).
3. Year-by-year difficulty shifts for EVERY year from {start_year} to {end_year}, noting actual paper trends (e.g., 2012–2016 descriptive shifts, 2019–2020 objective intro, 2021–2022 COVID/term changes, 2023–2026 competency & NCERT rationalization).
4. Most frequently repeated authentic PYQ concepts/derivations over the last {years} years and high-probability focus topics for {appearing_year}.

Return ONLY a single valid JSON object with this exact structure:
{{
  "exam": "{exam}",
  "subject": "{subject}",
  "yearRange": "{start_year}-{end_year}",
  "examSummary": {{
    "conductingBody": "string",
    "totalMarks": 100,
    "durationMinutes": 180,
    "markingScheme": "string",
    "paperPatternOverview": "2-3 sentence summary of latest official pattern and how it evolved over {start_year}-{end_year}",
    "keyTakeaway": "1 crisp actionable strategic takeaway for students"
  }},
  "chapterWeightage": [
    {{
      "chapter": "Chapter or Topic Name",
      "unit": "Broader Unit Name",
      "avgQuestionsPerYear": 2.4,
      "weightagePercent": 12.5,
      "trend": "rising | stable | declining",
      "difficultyMix": {{ "easy": 30, "medium": 50, "hard": 20 }},
      "highYieldSubtopics": ["Subtopic 1", "Subtopic 2", "Subtopic 3"]
    }}
  ],
  "yearByYearTrend": [
    {{
      "year": {start_year},
      "difficultyScore": 6.5,
      "dominantChapters": ["Chapter A", "Chapter B"],
      "notableShift": "Brief factual note on that year's paper trend"
    }}
  ],
  "questionTypeBreakdown": [
    {{
      "type": "e.g. Conceptual / Numerical / Case-Study / NCERT Direct",
      "percentage": 40,
      "marksPerQuestion": "e.g. +4/-1 or 1-5 marks"
    }}
  ],
  "mostRepeatedConcepts": [
    {{
      "concept": "Specific recurring theorem, reaction, derivation, or problem archetype",
      "chapter": "Chapter Name",
      "frequencyCount": 8,
      "totalYearsAnalyzed": {years},
      "lastAskedYear": {end_year},
      "tip": "Concise exam-hall tip"
    }}
  ],
  "predictedFocusNextExam": [
    {{
      "topic": "Topic name",
      "confidencePercent": 92,
      "reason": "Why it is strongly expected based on cyclical gap and recent trend"
    }}
  ]
}}

Rules:
- Provide 8 to 12 realistic, well-ordered entries in `chapterWeightage` (sorted descending by `weightagePercent`, summing reasonably to ~80-100% of the paper).
- Provide an entry for EVERY year from {start_year} to {end_year} in `yearByYearTrend` (difficultyScore on a 1.0 to 10.0 scale).
- Provide 4 to 6 entries in `questionTypeBreakdown` summing to 100.
- Provide 6 to 8 entries in `mostRepeatedConcepts`.
- Provide 5 to 6 entries in `predictedFocusNextExam`.
- Ensure all strings are valid JSON (escape quotes and use plain text or simple Unicode symbols like Δ, ∫, →, ± instead of unescaped LaTeX backslashes).
"""
    return system_instruction, prompt


PAPER_SET_BLUEPRINTS = [
    {
        "setLabel": "Paper 1 (Set A)",
        "focusTitle": "High-Yield Core Mock",
        "directive": "Prioritize the top 5 highest-weightage chapters from the 10-year analysis with balanced official difficulty.",
    },
    {
        "setLabel": "Paper 2 (Set B)",
        "focusTitle": "Most Repeated PYQ Archetypes",
        "directive": "Model questions after concepts asked in 7+ out of the last 10 years, using fresh numerical values and scenarios.",
    },
    {
        "setLabel": "Paper 3 (Set C)",
        "focusTitle": "Conceptual & Competency Focus",
        "directive": "Emphasize Assertion-Reason, Statement-I/II, graph interpretation, and real-world/case-study reasoning.",
    },
    {
        "setLabel": "Paper 4 (Set D)",
        "focusTitle": "Numerical & Multi-Step Application",
        "directive": "Emphasize multi-step calculations, formula combinations, and unit/sign-convention precision.",
    },
    {
        "setLabel": "Paper 5 (Set E)",
        "focusTitle": "Rank-Booster Challenge Mock",
        "directive": "Include higher-discrimination twist questions, boundary cases, and predicted next-exam sleeper topics.",
    },
]


OFFICIAL_CBSE_WEIGHTAGES = {
    ("12th cbse", "physics"): [
        {"unit": "Unit I & II: Electrostatics + Current Electricity", "chapters": ["Electric Charges and Fields", "Electrostatic Potential and Capacitance", "Current Electricity"], "marks": 16, "allocation": "3×1M + 1×2M + 2×3M + 1×5M"},
        {"unit": "Unit III & IV: Magnetic Effects of Current & Magnetism + EMI & AC", "chapters": ["Moving Charges and Magnetism", "Magnetism and Matter", "Electromagnetic Induction", "Alternating Current"], "marks": 17, "allocation": "4×1M + 1×2M + 2×3M + 1×5M"},
        {"unit": "Unit V & VI: Electromagnetic Waves + Optics", "chapters": ["Electromagnetic Waves", "Ray Optics and Optical Instruments", "Wave Optics"], "marks": 18, "allocation": "4×1M + 1×2M + 1×3M + 1×4M + 1×5M"},
        {"unit": "Unit VII & VIII: Dual Nature of Radiation & Matter + Atoms & Nuclei", "chapters": ["Dual Nature of Radiation and Matter", "Atoms", "Nuclei"], "marks": 12, "allocation": "3×1M + 1×2M + 1×3M + 1×4M"},
        {"unit": "Unit IX: Electronic Devices", "chapters": ["Semiconductor Electronics: Materials, Devices and Simple Circuits"], "marks": 7, "allocation": "2×1M + 1×2M + 1×3M"},
    ],
    ("12th cbse", "chemistry"): [
        {"unit": "Solutions", "chapters": ["Solutions"], "marks": 7, "allocation": "2×1M + 1×2M + 1×3M"},
        {"unit": "Electrochemistry", "chapters": ["Electrochemistry"], "marks": 9, "allocation": "1×1M + 1×3M + 1×5M"},
        {"unit": "Chemical Kinetics", "chapters": ["Chemical Kinetics"], "marks": 7, "allocation": "2×1M + 1×5M"},
        {"unit": "d- and f-Block Elements", "chapters": ["d- and f-Block Elements"], "marks": 7, "allocation": "2×1M + 1×2M + 1×3M"},
        {"unit": "Coordination Compounds", "chapters": ["Coordination Compounds"], "marks": 7, "allocation": "1×1M + 1×2M + 1×4M"},
        {"unit": "Haloalkanes and Haloarenes", "chapters": ["Haloalkanes and Haloarenes"], "marks": 6, "allocation": "1×1M + 1×2M + 1×3M"},
        {"unit": "Alcohols, Phenols and Ethers", "chapters": ["Alcohols, Phenols and Ethers"], "marks": 6, "allocation": "3×1M + 1×3M"},
        {"unit": "Aldehydes, Ketones and Carboxylic Acids", "chapters": ["Aldehydes, Ketones and Carboxylic Acids"], "marks": 8, "allocation": "1×3M + 1×5M"},
        {"unit": "Amines", "chapters": ["Amines"], "marks": 6, "allocation": "1×1M + 1×2M + 1×3M"},
        {"unit": "Biomolecules", "chapters": ["Biomolecules"], "marks": 7, "allocation": "3×1M + 1×4M"},
    ],
    ("12th cbse", "mathematics"): [
        {"unit": "Unit I: Relations and Functions", "chapters": ["Relations and Functions", "Inverse Trigonometric Functions"], "marks": 8, "allocation": "3×1M + 1×2M + 1×3M"},
        {"unit": "Unit II: Algebra", "chapters": ["Matrices", "Determinants"], "marks": 10, "allocation": "3×1M + 1×2M + 1×5M"},
        {"unit": "Unit III: Calculus", "chapters": ["Continuity and Differentiability", "Applications of Derivatives", "Integrals", "Applications of Integrals", "Differential Equations"], "marks": 35, "allocation": "8×1M + 2×2M + 3×3M + 2×5M + 1×4M"},
        {"unit": "Unit IV: Vectors and Three-Dimensional Geometry", "chapters": ["Vectors", "Three-Dimensional Geometry"], "marks": 14, "allocation": "3×1M + 1×2M + 1×5M + 1×4M"},
        {"unit": "Unit V: Linear Programming", "chapters": ["Linear Programming"], "marks": 5, "allocation": "2×1M + 1×3M"},
        {"unit": "Unit VI: Probability", "chapters": ["Probability"], "marks": 8, "allocation": "1×1M + 1×3M + 1×4M"},
    ],
    ("12th cbse", "biology"): [
        {"unit": "Unit VI: Reproduction", "chapters": ["Sexual Reproduction in Flowering Plants", "Human Reproduction", "Reproductive Health"], "marks": 16, "allocation": "4×1M + 1×2M + 2×3M + 1×4M"},
        {"unit": "Unit VII: Genetics and Evolution", "chapters": ["Principles of Inheritance and Variation", "Molecular Basis of Inheritance", "Evolution"], "marks": 20, "allocation": "3×1M + 1×2M + 2×3M + 1×4M + 1×5M"},
        {"unit": "Unit VIII: Biology and Human Welfare", "chapters": ["Human Health and Diseases", "Microbes in Human Welfare"], "marks": 12, "allocation": "3×1M + 2×2M + 1×5M"},
        {"unit": "Unit IX: Biotechnology and its Applications", "chapters": ["Biotechnology - Principles and Processes", "Biotechnology and its Applications"], "marks": 12, "allocation": "2×1M + 1×2M + 1×3M + 1×5M"},
        {"unit": "Unit X: Ecology and Environment", "chapters": ["Organisms and Populations", "Ecosystem", "Biodiversity and Conservation"], "marks": 10, "allocation": "4×1M + 2×3M"},
    ],
    ("12th cbse", "computer science"): [
        {"unit": "Unit 1: Computational Thinking and Programming - 2 (Python)", "chapters": ["Functions, File Handling, Stack (Data Structures)"], "marks": 40},
        {"unit": "Unit 2: Computer Networks", "chapters": ["Computer Networks"], "marks": 10},
        {"unit": "Unit 3: Database Management", "chapters": ["SQL & Python-MySQL Connectivity"], "marks": 20},
    ],
    ("12th cbse", "accountancy"): [
        {"unit": "Part A Unit 1: Accounting for Partnership Firms", "chapters": ["Partnership Fundamentals, Goodwill, Admission, Retirement, Death, Dissolution"], "marks": 36},
        {"unit": "Part A Unit 2: Accounting for Companies", "chapters": ["Share Capital, Debentures"], "marks": 24},
        {"unit": "Part B Unit 3: Analysis of Financial Statements", "chapters": ["Financial Statements & Ratio Analysis"], "marks": 12},
        {"unit": "Part B Unit 4: Cash Flow Statement", "chapters": ["Cash Flow Statement"], "marks": 8},
    ],
    ("12th cbse", "economics"): [
        {"unit": "Part A: National Income and Related Aggregates", "chapters": ["National Income"], "marks": 10},
        {"unit": "Part A: Money and Banking", "chapters": ["Money and Banking"], "marks": 6},
        {"unit": "Part A: Determination of Income and Employment", "chapters": ["Aggregate Demand & Multiplier"], "marks": 12},
        {"unit": "Part A: Government Budget and the Economy", "chapters": ["Government Budget"], "marks": 6},
        {"unit": "Part A: Balance of Payments", "chapters": ["Balance of Payments & Foreign Exchange"], "marks": 6},
        {"unit": "Part B: Development Experience (1947-90) & Reforms since 1991", "chapters": ["Indian Economy 1947-1991 & LPG Reforms"], "marks": 12},
        {"unit": "Part B: Current Challenges Facing Indian Economy", "chapters": ["Human Capital, Rural Dev, Employment, Sustainable Dev"], "marks": 20},
        {"unit": "Part B: Development Experience - Comparison with Neighbours", "chapters": ["India, China, Pakistan Comparison"], "marks": 8},
    ],
    ("12th cbse", "business studies"): [
        {"unit": "Part A: Nature, Principles & Business Environment", "chapters": ["Management, Principles, Business Environment"], "marks": 16},
        {"unit": "Part A: Planning & Organising", "chapters": ["Planning", "Organising"], "marks": 14},
        {"unit": "Part A: Staffing, Directing & Controlling", "chapters": ["Staffing", "Directing", "Controlling"], "marks": 20},
        {"unit": "Part B: Financial Management & Financial Markets", "chapters": ["Financial Management", "Financial Markets"], "marks": 15},
        {"unit": "Part B: Marketing Management & Consumer Protection", "chapters": ["Marketing Management", "Consumer Protection"], "marks": 15},
    ],
    ("10th cbse", "science"): [
        {"unit": "Unit I: Chemical Substances - Nature and Behaviour", "chapters": ["Chemical Reactions, Acids/Bases, Metals/Non-metals, Carbon Compounds"], "marks": 25},
        {"unit": "Unit II: World of Living", "chapters": ["Life Processes, Control & Coordination, Reproduction, Heredity"], "marks": 25},
        {"unit": "Unit III: Effects of Current", "chapters": ["Electricity", "Magnetic Effects of Electric Current"], "marks": 13},
        {"unit": "Unit IV: Natural Phenomena", "chapters": ["Light - Reflection and Refraction", "Human Eye and Colourful World"], "marks": 12},
        {"unit": "Unit V: Natural Resources", "chapters": ["Our Environment"], "marks": 5},
    ],
    ("10th cbse", "mathematics"): [
        {"unit": "Unit I: Number Systems", "chapters": ["Real Numbers"], "marks": 6},
        {"unit": "Unit II: Algebra", "chapters": ["Polynomials, Linear Equations, Quadratic Equations, Arithmetic Progressions"], "marks": 20},
        {"unit": "Unit III: Coordinate Geometry", "chapters": ["Coordinate Geometry"], "marks": 6},
        {"unit": "Unit IV: Geometry", "chapters": ["Triangles", "Circles"], "marks": 15},
        {"unit": "Unit V: Trigonometry", "chapters": ["Intro to Trigonometry, Identities, Heights & Distances"], "marks": 12},
        {"unit": "Unit VI: Mensuration", "chapters": ["Areas Related to Circles, Surface Areas and Volumes"], "marks": 10},
        {"unit": "Unit VII: Statistics and Probability", "chapters": ["Statistics", "Probability"], "marks": 11},
    ],
}


def resolve_official_cbse_weightage(exam: str, subject: str) -> list[dict]:
    """Return official CBSE chapter/unit marks distribution if available."""
    ex = exam.lower()
    sub = subject.lower()
    if "cbse" not in ex:
        return []
    board_key = "12th cbse" if "12th" in ex else "10th cbse" if "10th" in ex else ""
    if not board_key:
        return []
    for (b_key, s_key), table in OFFICIAL_CBSE_WEIGHTAGES.items():
        if b_key == board_key and (s_key in sub or (s_key == "mathematics" and "math" in sub)):
            return table
    return []


DELETED_CBSE_TOPICS = {
    ("12th cbse", "physics"): {
        "labels": [
            "Cyclotron", "Van de Graaff generator", "Potentiometer", "Metre bridge",
            "Carbon resistor colour code", "Earth's magnetism (angle of dip/declination)",
            "Davisson-Germer experiment", "Radioactivity / α-β-γ decay law / half-life / mean life",
            "Transistors (amplifier/oscillator/switch)", "Zener diode as voltage regulator", "Logic gates",
        ],
        "patterns": [
            r"\bcyclotron\b", r"\bvan de graaff\b", r"\bpotentiometer\b",
            r"\bmet(?:re|er)\s+bridge\b", r"\bdavisson[\s\-]+germer\b",
            r"\b(?:alpha|beta|gamma)\s+decay\b|\bhalf[\s\-]+life\b|\bdecay\s+constant\b|\bradioactive\s+decay\s+law\b",
            r"\b(?:angle\s+of\s+dip|magnetic\s+declination|earth(?:'s)?\s+magnetism)\b",
            r"\bzener\s+diode\b|\bvoltage\s+regulator\b|\btransistor\b|\blogic\s+gates?\b|\b(?:and|or|nand|nor|not)\s+gate\b",
        ],
    },
    ("12th cbse", "mathematics"): {
        "labels": [
            "Equations of Planes / angle between planes / distance of point from plane",
            "Rolle's Theorem & Lagrange's Mean Value Theorem",
            "Tangents and Normals", "Approximations using differentials",
            "Binary Operations", "Elementary row/column transformations for matrix inverse",
            "Scalar Triple Product", "Bernoulli Trials & Binomial Distribution",
        ],
        "patterns": [
            r"\b(?:equation\s+of\s+(?:a|the|two)\s+planes?|normal\s+vector\s+of\s+plane|angle\s+between\s+(?:two\s+)?planes?|coplanarity\s+of\s+(?:two\s+)?lines|distance\s+of\s+a\s+point\s+from\s+a\s+plane)\b",
            r"\brolle(?:'s)?\s+theorem\b|\blagrange(?:'s)?\s+mean\s+value\b|\bmean\s+value\s+theorem\b",
            r"\bequation\s+of\s+(?:the\s+)?tangent\b|\bequation\s+of\s+(?:the\s+)?normal\b|\btangents?\s+and\s+normals?\b",
            r"\bbinary\s+operation\b",
            r"\belementary\s+(?:row|column)\s+(?:transformation|operation)s?\b",
            r"\bbernoulli\s+trials\b|\bbinomial\s+distribution\b",
            r"\bscalar\s+triple\s+product\b",
        ],
    },
    ("12th cbse", "chemistry"): {
        "labels": [
            "Solid State", "Surface Chemistry", "Metallurgy / Extraction of Metals",
            "p-Block Elements (Groups 15-18)", "Polymers", "Chemistry in Everyday Life",
        ],
        "patterns": [
            r"\bbragg(?:'s)?\s+equation\b|\bschottky\s+defect\b|\bfrenkel\s+defect\b|\bsolid\s+state\b",
            r"\bellingham\s+diagram\b|\bzone\s+refining\b|\bfroth\s+floatation\b",
            r"\bfreundlich\b|\bsurface\s+chemistry\b|\btyndall\s+effect\b",
            r"\b(?:bakelite|nylon[\s\-]?6|buna[\s\-]?s|teflon|polymeri[sz]ation)\b",
            r"\b(?:haber(?:'s)?\s+process|contact\s+process|ostwald\s+process|interhalogen|xenon\s+fluoride)\b",
        ],
    },
    ("10th cbse", "science"): {
        "labels": [
            "Periodic Classification of Elements", "Sources of Energy",
            "Management of Natural Resources", "Electric Motor & Electric Generator (EMI)",
        ],
        "patterns": [
            r"\bdobereiner\b|\bnewland(?:'s)?\s+octaves\b|\bmendeleev\b",
            r"\belectric\s+motor\b|\belectric\s+generator\b|\bfleming(?:'s)?\s+right[\s\-]+hand\b",
        ],
    },
    ("10th cbse", "mathematics"): {
        "labels": [
            "Euclid's Division Lemma", "Cross-Multiplication Method",
            "Frustum of a Cone", "Ogive / Cumulative Frequency Graph", "Geometrical Constructions",
        ],
        "patterns": [
            r"\beuclid(?:'s)?\s+division\s+lemma\b|\bfrustum\s+of\s+a\s+cone\b|\bcross[\s\-]+multiplication\s+method\b|\bogive\b",
        ],
    },
}


def resolve_deleted_cbse_topics(exam: str, subject: str) -> dict:
    ex = str(exam or "").lower()
    sub = str(subject or "").lower()
    if "cbse" not in ex:
        return {"labels": [], "patterns": []}
    board_key = "12th cbse" if "12th" in ex else "10th cbse" if "10th" in ex else ""
    if not board_key:
        return {"labels": [], "patterns": []}
    for (b_key, s_key), data in DELETED_CBSE_TOPICS.items():
        if b_key == board_key and (s_key in sub or (s_key == "mathematics" and "math" in sub)):
            return data
    return {"labels": [], "patterns": []}


def format_deleted_topics_constraint(exam: str, subject: str, appearing_year: str) -> str:
    data = resolve_deleted_cbse_topics(exam, subject)
    if not data["labels"]:
        return ""
    return (
        f"- STRICTLY FORBIDDEN DELETED {exam.upper()} {subject.upper()} TOPICS FOR {appearing_year} "
        f"(NEVER ask ANY question on these rationalised/deleted chapters/topics): "
        + ", ".join(data["labels"])
        + "."
    )


def build_question_slot_schedule(weightage_table: list[dict], subject: str = "") -> list[str]:
    """Build exact Q-number -> unit slot lines when allocations sum to a complete board paper."""
    if not weightage_table or not all(u.get("allocation") for u in weightage_table):
        return []
    tiers: dict[int, list[tuple[str, int]]] = {}
    for u in weightage_table:
        for cnt_str, m_str in re.findall(r"(\d+)\s*[×x]\s*(\d+)\s*M", str(u.get("allocation") or "")):
            tiers.setdefault(int(m_str), []).append((u["unit"], int(cnt_str)))
    if not tiers:
        return []
    sub_lower = subject.lower()
    order = [1, 2, 3, 5, 4] if "math" in sub_lower else [1, 2, 3, 4, 5]
    ordered_marks = [m for m in order if m in tiers] + sorted(m for m in tiers if m not in order)
    q_num = 1
    lines: list[str] = []
    for m in ordered_marks:
        slots = []
        sec_start = q_num
        for unit_name, cnt in tiers[m]:
            q_end = q_num + cnt - 1
            q_range = f"Q{q_num}" if q_num == q_end else f"Q{q_num}-Q{q_end}"
            slots.append(f'{q_range}: "{unit_name}"')
            q_num = q_end + 1
        sec_end = q_num - 1
        lines.append(f"  * {m}-Mark Questions (Q{sec_start}-Q{sec_end}): " + "; ".join(slots))
    return lines


def format_weightage_constraints(weightage_table: list[dict], subject: str = "") -> str:
    """Format official CBSE unit/chapter marks table as mandatory allocation constraints."""
    if not weightage_table:
        return ""
    total = sum(int(u.get("marks") or 0) for u in weightage_table)
    lines = [f"- MANDATORY OFFICIAL CBSE UNIT/CHAPTER MARKS WEIGHTAGE (Total = {total} Marks — copy the exact `unit` string below onto each question and match every unit's exact marks):"]
    for u in weightage_table:
        chs = ", ".join(u.get("chapters") or [])
        alloc = f" | Recommended Split: {u['allocation']}" if u.get("allocation") else ""
        lines.append(f"  * \"{u['unit']}\" [{chs}]: EXACTLY {u['marks']} marks{alloc}")
    schedule_lines = build_question_slot_schedule(weightage_table, subject)
    if schedule_lines:
        lines.append("- EXACT QUESTION-NUMBER -> UNIT ASSIGNMENT SCHEDULE (assign every question number to the exact unit below so unit marks sum with ZERO error):")
        lines.extend(schedule_lines)
    return "\n".join(lines)


def resolve_board_blueprint(exam: str, subject: str, syllabus_ctx: dict = None) -> dict:
    """Return official board blueprint (exact question count, marks, sections, internal choices)."""
    ex = exam.lower()
    sub = subject.lower()

    if "12th cbse" in ex:
        if any(k in sub for k in ("math", "account", "econom", "business", "english")):
            return {
                "totalQuestions": 38 if "math" in sub else 34,
                "maxMarks": 80,
                "durationMinutes": 180,
                "officialMcqs": 20 if "math" in sub else 20,
                "strictExactCount": True,
                "sectionsGuide": (
                    "Exact CBSE 80-Mark 5-Section Pattern (38 questions for Maths: Section A = 18 MCQs + 2 Assertion-Reason of 1 mark each; "
                    "Section B = 5 Very Short Answer of 2 marks each; Section C = 6 Short Answer of 3 marks each; "
                    "Section D = 4 Long Answer of 5 marks each; Section E = 3 Case-Study questions of 4 marks each; "
                    "or for Commerce/English: 34 questions across 80 marks). Include internal OR choice (`orQuestion`) in select Sections B, C, and D questions."
                ),
            }
        return {
            "totalQuestions": 33,
            "maxMarks": 70,
            "durationMinutes": 180,
            "officialMcqs": 16,
            "strictExactCount": True,
            "sectionsGuide": (
                "Exact CBSE 70-Mark 5-Section Pattern (33 questions total): "
                "Section A = 16 questions of 1 mark each (12 MCQs + 4 Assertion-Reason MCQs); "
                "Section B = 5 Very Short Answer subjective questions of 2 marks each (1 with OR internal choice); "
                "Section C = 7 Short Answer subjective questions of 3 marks each (1 with OR internal choice); "
                "Section D = 2 Case-Study / Source-Based questions of 4 marks each (subjective sub-parts); "
                "Section E = 3 Long Answer subjective questions of 5 marks each (all 3 with OR internal choice via `orQuestion`)."
            ),
        }

    if "12th jkbose" in ex:
        if any(k in sub for k in ("physics", "chem", "bio")):
            return {
                "totalQuestions": 31,
                "maxMarks": 70,
                "durationMinutes": 180,
                "officialMcqs": 10,
                "strictExactCount": True,
                "sectionsGuide": (
                    "Exact JKBOSE Class 12 70-Mark 4-Section Pattern (31 questions total): "
                    "Section A = 10 Objective/MCQ questions of 1 mark each (10 marks); "
                    "Section B = 9 Very Short Answer subjective questions of 2 marks each (18 marks); "
                    "Section C = 9 Short Answer subjective questions of 3 marks each (27 marks); "
                    "Section D = 3 Long Answer subjective questions of 5 marks each (15 marks), EACH with an internal OR choice (`orQuestion`) from the same unit."
                ),
            }
        return {
            "totalQuestions": 28,
            "maxMarks": 80,
            "durationMinutes": 180,
            "officialMcqs": 10,
            "strictExactCount": False,
            "sectionsGuide": (
                "Official JKBOSE Class 12 80-Mark 4-Section Pattern (Section A Objective/MCQ 1M, Section B VSA 2M, "
                "Section C SA 3M/4M, Section D Long Answer 5M/6M with internal OR choices via `orQuestion`)."
            ),
        }

    if "10th cbse" in ex:
        total = 39 if "science" in sub else 38 if "math" in sub else 37
        return {
            "totalQuestions": total,
            "maxMarks": 80,
            "durationMinutes": 180,
            "officialMcqs": 20,
            "strictExactCount": True,
            "sectionsGuide": (
                f"Exact CBSE Class 10 80-Mark 5-Section Pattern ({total} questions total): "
                "Section A = 20 Objective/MCQ/Assertion-Reason of 1 mark each; "
                "Section B = 6 VSA of 2 marks each; Section C = 7 SA of 3 marks each; "
                "Section D = 3 LA of 5 marks each (with OR internal choices); Section E = 3 Case-Study of 4 marks each."
            ),
        }

    if "10th jkbose" in ex:
        return {
            "totalQuestions": 28,
            "maxMarks": 80,
            "durationMinutes": 180,
            "officialMcqs": 10,
            "strictExactCount": False,
            "sectionsGuide": (
                "Official JKBOSE Class 10 80-Mark 4-Section Pattern: Section A Objective/MCQ (1M), "
                "Section B VSA (2M), Section C SA (3M/4M), Section D Long Answer (5M with OR internal choices via `orQuestion`)."
            ),
        }

    if "jee main" in ex:
        is_all = "all" in sub or "pcm" in sub
        total = 75 if is_all else 25
        return {
            "totalQuestions": total,
            "maxMarks": total * 4,
            "durationMinutes": 180 if is_all else 60,
            "officialMcqs": 60 if is_all else 20,
            "strictExactCount": True,
            "sectionsGuide": (
                f"Official NTA JEE Main Pattern ({total} questions: {20 if not is_all else 60} Single-Choice MCQs + "
                f"{5 if not is_all else 15} Compulsory Numerical Value questions with +4/-1 marking)."
            ),
        }

    if "neet" in ex:
        is_all = "all" in sub or "pcb" in sub
        total = 90 if "bio" in sub else 45 if not is_all else 90
        return {
            "totalQuestions": total,
            "maxMarks": total * 4,
            "durationMinutes": 90 if total == 90 else 45,
            "officialMcqs": total,
            "strictExactCount": True,
            "sectionsGuide": f"Official NTA NEET UG NCERT-based MCQ Pattern ({total} compulsory MCQs, +4/-1 marking).",
        }

    syl_format = (syllabus_ctx or {}).get("paperFormatSummary") or ""
    return {
        "totalQuestions": 25,
        "maxMarks": 100,
        "durationMinutes": 180,
        "officialMcqs": 10,
        "strictExactCount": False,
        "sectionsGuide": syl_format or "Follow the official latest exam blueprint, marks distribution, and internal choice rules.",
    }


def build_paper_prompt(
    payload: dict,
    set_index: int = 0,
    total_papers: int = 1,
    syllabus_ctx: dict = None,
    correction_note: str = "",
) -> tuple[str, str]:
    """Construct system instruction and user prompt for official-standard AI sample paper generation."""
    exam = str(payload.get("exam") or "12th CBSE").strip()
    subject = str(payload.get("subject") or "Physics").strip()
    years = int(payload.get("years") or 15)
    years = max(3, min(years, 20))
    start_year = 2026 - years + 1
    appearing_year = str(payload.get("appearingYear") or "2026-27 (Appearing 2027)").strip()
    difficulty = str(payload.get("difficulty") or "Balanced PYQ Match").strip()
    paper_mode = str(payload.get("paperMode") or "High-Yield Predicted Mock").strip()
    analysis_context = payload.get("analysisContext") or {}
    active_syllabus = syllabus_ctx or payload.get("syllabusContext") or {}

    board_bp = resolve_board_blueprint(exam, subject, active_syllabus)
    cbse_weightage = resolve_official_cbse_weightage(exam, subject)
    weightage_block = format_weightage_constraints(cbse_weightage, subject)
    raw_q_count = payload.get("questionCount")
    if raw_q_count in (None, "", "board-standard"):
        question_count = board_bp["totalQuestions"]
        is_board_standard = True
    else:
        question_count = max(5, min(int(raw_q_count), 90))
        is_board_standard = False

    raw_max_mcqs = payload.get("maxMcqs")
    if raw_max_mcqs in (None, "", "board-standard"):
        max_mcqs = board_bp["officialMcqs"] if is_board_standard else min(board_bp["officialMcqs"], question_count)
        mcq_mode_label = f"Official Board Blueprint (approx {max_mcqs} MCQs/Assertion-Reason, rest subjective)"
    else:
        max_mcqs = max(0, min(int(raw_max_mcqs), question_count))
        mcq_mode_label = (
            f"ALL {question_count} questions MUST be subjective (0 MCQs; every question must have \"options\": [])"
            if max_mcqs == 0
            else f"AT MOST {max_mcqs} MCQs (with 4 choices in \"options\") AND at least {question_count - max_mcqs} SUBJECTIVE questions (with \"options\": [])."
        )

    blueprint = PAPER_SET_BLUEPRINTS[set_index % len(PAPER_SET_BLUEPRINTS)]
    set_label = blueprint["setLabel"]
    set_letter = chr(65 + (set_index % 26))
    qp_code = f"{'55' if 'physics' in subject.lower() else '56' if 'chem' in subject.lower() else '65'}/1/{set_letter}"
    focus_title = blueprint["focusTitle"]

    high_yield_chapters = []
    if isinstance(analysis_context, dict):
        for ch in (analysis_context.get("chapterWeightage") or [])[:8]:
            if isinstance(ch, dict) and ch.get("chapter"):
                high_yield_chapters.append(
                    f"{ch['chapter']} ({ch.get('weightagePercent', '?')}%)"
                )

    system_instruction = (
        "You are Exampoint AI, an official national/state board examination paper setter. "
        "Match the exact standard, rigor, section structure, marks distribution, internal OR choices, "
        "question count, and prescribed syllabus of official sample question papers released by the board. "
        "Respond ONLY with a single valid JSON object."
    )

    context_line = (
        f"- Ground in these top {years}-year ({start_year}–2026) authentic PYQ high-weightage chapters (active in {appearing_year} syllabus): {', '.join(high_yield_chapters)}"
        if high_yield_chapters
        else f"- Ground in the highest-weightage chapters from authentic {exam} papers of the last {years} years ({start_year}–2026) within the {appearing_year} syllabus."
    )
    syllabus_block = format_syllabus_constraints(active_syllabus, appearing_year)
    deleted_topics_block = format_deleted_topics_constraint(exam, subject, appearing_year)

    title_prefix = f"{set_label}: {focus_title} — {exam} ({subject}, {appearing_year})"

    blueprint_guide = board_bp["sectionsGuide"] if is_board_standard else (
        f"Organize {question_count} questions into official-style sections matching {exam} ({mcq_mode_label})."
    )
    avoid_questions = [str(x).strip() for x in (payload.get("avoidQuestions") or []) if str(x).strip()][:25]
    avoid_block = (
        "- ORIGINALITY RULE — DO NOT REPEAT ANY OF THESE QUESTIONS FROM PREVIOUS SETS IN THIS SERIES:\n  * "
        + "\n  * ".join(avoid_questions)
        if avoid_questions
        else ""
    )

    prompt = f"""Generate an authentic, official board-standard sample question paper + separate official marking scheme grounded in authentic PYQs from the last {years} years ({start_year}–2026):
- Exam: {exam}
- Subject: {subject}
- Authentic PYQ Archive Basis: Last {years} Years ({start_year}–2026 official board/exam papers)
- Appearing Exam Year: {appearing_year}
- Paper Set / QP Code: {set_label} (QP Code: {qp_code}, {focus_title})
- Set Variation Directive: {blueprint["directive"]} (Ensure completely original questions distinct from other sets)
- Paper Mode: {paper_mode}
- Target Difficulty: {difficulty}
- Official Blueprint: Max Marks = {board_bp["maxMarks"]}, Duration = {board_bp["durationMinutes"]} minutes
- EXACT Total Questions Required: {question_count}
- Section & Question Structure: {blueprint_guide}
- Question Type Mix Rule: {mcq_mode_label}
{weightage_block}
{deleted_topics_block}
{syllabus_block}
{context_line}
{avoid_block}
{f"CRITICAL CORRECTION FROM PREVIOUS ATTEMPT: {correction_note}" if correction_note else ""}

Return ONLY a single valid JSON object with this exact schema:
{{
  "paperTitle": "{title_prefix}",
  "setLabel": "{set_label}",
  "qpCode": "{qp_code}",
  "focusTitle": "{focus_title}",
  "exam": "{exam}",
  "subject": "{subject}",
  "appearingYear": "{appearing_year}",
  "difficulty": "{difficulty}",
  "paperMode": "{paper_mode}",
  "durationMinutes": {board_bp["durationMinutes"]},
  "maxMarks": {board_bp["maxMarks"]},
  "generalInstructions": [
    "All questions are compulsory. However, internal choices are provided in select questions.",
    "This question paper strictly follows the {exam} {subject} syllabus for {appearing_year}.",
    "Total Questions: {question_count} | Maximum Marks: {board_bp["maxMarks"]} | Time Allowed: {round(board_bp["durationMinutes"] / 60, 1):g} Hours."
  ],
  "sections": [
    {{
      "sectionName": "Section A",
      "description": "16 questions of 1 mark each (12 MCQs + 4 Assertion-Reason)",
      "questions": [
        {{
          "number": 1,
          "type": "MCQ | Assertion-Reason | Very Short Answer | Short Answer | Case Study | Long Answer | Numerical",
          "marks": 1,
          "negativeMarks": 0,
          "chapter": "Prescribed Chapter Name",
          "unit": "Official Unit Name (from CBSE marks weightage table)",
          "difficulty": "Easy | Medium | Hard",
          "probabilityTag": "e.g. 93% High-Yield Match",
          "pyqReference": "e.g. Pattern seen in 2019, 2022, 2024",
          "questionText": "Full self-contained question text with ALL numerical values, physical constants (e.g. g = 9.8 m/s², π = 22/7), and complete geometric/circuit descriptions (for Assertion-Reason, include both Assertion (A) and Reason (R); for Case Study, include the brief passage and sub-parts (i), (ii), (iii)). NEVER refer to missing/undrawn figures.",
          "stepByStepSolution": "Work out EVERY arithmetic step explicitly from given numbers to final result BEFORE filling options/answer, with mark split e.g. Formula [1/2] -> Substitution -> Final Value [1/2].",
          "correctAnswer": "Exact final value or verbatim matching MCQ option text",
          "options": ["Option A", "Option B", "Option C", "Option D"],
          "orQuestion": null
        }}
      ]
    }}
  ]
}}

STRICT RULES (DO NOT VIOLATE):
1. Number questions sequentially from 1 to {question_count}. Total questions across all sections MUST equal EXACTLY {question_count}.
2. Match the official board section structure, marks per question (so total marks across compulsory questions = {board_bp["maxMarks"]}), and standard rigor.
3. For subjective questions (Very Short Answer, Short Answer, Case Study, Long Answer, Numerical), set `"options": []`.
4. Include internal choice (`"orQuestion": {{"questionText": "...", "stepByStepSolution": "...", "correctAnswer": "..."}}` with ALL 3 non-empty fields) in Long Answer (Section D/E) and select Short Answer questions — NEVER put `(OR)` inline inside `questionText`; otherwise set `"orQuestion": null`.
5. Count of MCQ / Assertion-Reason questions with non-empty `"options"` MUST BE <= {max_mcqs}.
6. SOLVABILITY & ARITHMETIC ACCURACY (CRITICAL): Design numbers backward from clean exact results so every calculation works cleanly. Every required constant, value, condition, and replacement rule ("with replacement" or "without replacement" for probability draws) MUST appear in `questionText`. NEVER reference unseen diagrams ("shown in figure below" without full coordinates/values). Double-check every `+`, `-`, `×`, `÷`, power, root, derivative/integral, matrix/system back-substitution, and unit conversion. For every MCQ, `correctAnswer` MUST match ONE of the 4 `options` verbatim and all 4 options must be distinct.
7. ONLY include topics present in the {appearing_year} syllabus; NEVER ask deleted/excluded topics (including ALL topics listed in the Strictly Forbidden Deleted Topics block above).
8. Write clean NCERT/CBSE textbook Marking Scheme text in `stepByStepSolution` (2-4 lines with mark-breakup like [1] + [1]) — NEVER write self-talk/notes to yourself. For multi-part / Case Study questions with `(i)`, `(ii)`, etc., `correctAnswer` MUST state EVERY sub-part's answer `(i) ...; (ii) ...` (NEVER write placeholders like `"See stepByStepSolution"` or `"Derivation steps shown"` — state the final derived equation/expression!).
9. Write math in plain readable Unicode (`×`, `÷`, `√`, `π`, `Δ`, `θ`, `Ω`, `→`, `≤`, `≥`, `±`, `²`, `³`, `⁻¹`) — do NOT use raw `$...$` or LaTeX backslash commands, and do NOT put `(A)`/`A.` prefixes inside `options` strings if plain option text is sufficient.
10. CHAPTER MARKS ALLOCATION: Distribute compulsory question marks strictly according to the Official CBSE Unit/Chapter Marks Weightage table above (and total marks across all compulsory questions = {board_bp["maxMarks"]}).
"""
    return system_instruction, prompt


def count_paper_questions(paper: dict) -> tuple[int, int, int]:
    """Return (total_questions, mcq_count, subjective_count) for a generated paper."""
    total = 0
    mcqs = 0
    for sec in paper.get("sections") or []:
        for q in sec.get("questions") or []:
            total += 1
            opts = q.get("options") or []
            qtype = str(q.get("type") or "").lower()
            if (isinstance(opts, list) and len(opts) > 0) or ("mcq" in qtype and "non-mcq" not in qtype):
                mcqs += 1
    return total, mcqs, max(0, total - mcqs)


def enforce_mcq_consistency(paper: dict) -> dict:
    """Normalize math symbols, deduplicate options if needed, and align MCQ correctAnswer."""
    paper = docx_exporter.normalize_paper_math(paper)
    for sec in paper.get("sections") or []:
        for q in sec.get("questions") or []:
            opts = q.get("options") or []
            if not opts:
                continue
            ans = str(q.get("correctAnswer") or "").strip()
            m = re.fullmatch(r"(?:option\s*)?\(?([A-Da-d])\)?\.?", ans)
            if m:
                idx = ord(m.group(1).upper()) - 65
                if 0 <= idx < len(opts):
                    q["correctAnswer"] = opts[idx]
                    continue
            m2 = re.match(r"^\(?([A-Da-d])[).:]\s*(.+)$", ans)
            if m2:
                idx = ord(m2.group(1).upper()) - 65
                if 0 <= idx < len(opts):
                    q["correctAnswer"] = opts[idx]
                    continue
            # Case-insensitive or whitespace match to exact option string
            ans_norm = re.sub(r"\s+", " ", ans).lower()
            for opt in opts:
                if re.sub(r"\s+", " ", str(opt)).strip().lower() == ans_norm:
                    q["correctAnswer"] = opt
                    break
    return paper


def _audit_question_batch(
    api_key: str,
    audit_model: str,
    exam: str,
    subject: str,
    appearing_year: str,
    batch: list[dict],
) -> list[dict]:
    """Independently re-solve a batch of questions at T=0 with internal scratchpad + back-substitution."""
    deleted_block = format_deleted_topics_constraint(exam, subject, appearing_year)
    sys_inst = (
        "You are a senior CBSE/Board Exam Chief Moderator and Mathematician. "
        "Independently re-solve and adversarially check EVERY question before emitting the answer key. Respond ONLY with valid JSON."
    )
    prompt = f"""Perform a strict zero-error moderation audit on EVERY question below for {exam} {subject} ({appearing_year}).
{deleted_block}

For EACH question (and its `orQuestion` if present):
1. WRITE `auditorCheck` FIRST (private verification notes — NOT shown in student PDF):
   - Check CBSE {appearing_year} syllabus compliance (if it asks a deleted topic like Cyclotron, Potentiometer, Metre Bridge, Planes, Rolle's/MVT, Tangents & Normals, Binomial Distribution, Solid State, etc., mark it FLAWED and replace it cleanly inside the SAME `unit` & `chapter`!).
   - Check solvability & clarity: Are ALL numerical constants, conditions, "with/without replacement" rules, and data explicitly stated? Is there ANY typo/underdetermined equation (like `[x+y, 2] = [5, 2]` instead of `[x+y, y] = [5, 2]`) or grammatical error? If flawed, fix the question completely via `fixedQuestionText` — NEVER excuse a broken question inside the solution!
   - Re-solve independently from scratch AND BACK-SUBSTITUTE / CROSS-CHECK your answer (plug `(x, y, z)` back into all 3 equations, differentiate antiderivatives, verify sign conventions and units).
2. `fixedQuestionText`: Clean corrected question text if flawed/ambiguous/deleted-topic/grammatically broken, else `null`.
3. `fixedOptions`: For MCQs, 4 distinct mathematically sound options (for Assertion-Reason, check Assertion truth, Reason truth, and explanation validity cleanly), else `null`.
4. `verifiedSolution`: Write ONLY crisp CBSE Marking Scheme textbook steps (zero meta-chatter! NEVER write "Wait,", "Note:", "Original answer was wrong", "assuming typo", or "The original solution was correct"). Cover every `(i)`, `(ii)`, `(iii)` sub-part clearly.
5. `verifiedCorrectAnswer` (WRITTEN LAST — MUST MATCH `verifiedSolution`'s EXACT FINAL RESULT):
   - Never contradict `verifiedSolution`!
   - For MCQs, MUST copy the exact string from `fixedOptions` (or original `options`).
   - For multi-part / Case Studies with `(i), (ii)...`, list EVERY sub-part's final answer `(i) ...; (ii) ...` (NEVER write `"See stepByStepSolution"`).
6. `fixedOrQuestion`: If `orQuestion` exists, audit it with the exact same rigor (syllabus, solvability, back-substitution, clean textbook steps, consistent answer) and return `{{"questionText": "...", "stepByStepSolution": "...", "correctAnswer": "..."}}` with all 3 fields non-empty whenever any field is missing, flawed, or imprecise; else `null`.

Questions batch:
{json.dumps(batch, ensure_ascii=False)}

Return ONLY valid JSON:
{{
  "results": [
    {{
      "number": 1,
      "auditorCheck": "scratchpad: solved step-by-step + back-substitution/syllabus check",
      "fixedQuestionText": null,
      "fixedOptions": null,
      "verifiedSolution": "clean CBSE textbook Marking Scheme steps (NO meta-chatter)",
      "verifiedCorrectAnswer": "exact final answer matching verifiedSolution and verbatim MCQ option",
      "fixedOrQuestion": null
    }}
  ]
}}
Rules:
- Return one entry in `results` for EVERY question number in the batch.
- CRITICAL: If any item includes a non-empty `detectedIssues` field, you MUST NOT leave the faulty field as `null` — explicitly fix EVERY listed issue (e.g., for "Duplicate MCQ options", provide 4 strictly unique values in `fixedOptions` and copy the right one into `verifiedCorrectAnswer`; for deleted syllabus/missing replacement/sub-part, rewrite completely).
- Write all math in crisp plain Unicode (×, ÷, √, π, ±, ≤, ≥, ≠, ∈, △, ∠, ², ³, ⁻¹) — NO `$` or LaTeX backslashes."""

    res, _ = call_gemini_with_search(
        api_key=api_key,
        model=audit_model,
        prompt=prompt,
        system_instruction=sys_inst,
        temperature=0.0,
        timeout=120,
        use_search=False,
    )
    return res.get("results") or []


def critic_verify_paper(api_key: str, model: str, paper: dict, appearing_year: str) -> tuple[dict, list[dict]]:
    """Final whole-paper adversarial critic pass inspecting Q+Options+Ans+Sol together before export."""
    audit_model = DEFAULT_MODEL if "lite" in str(model).lower() else model
    exam = str(paper.get("exam") or "")
    subject = str(paper.get("subject") or "")
    deleted_block = format_deleted_topics_constraint(exam, subject, appearing_year)
    flagged = {r["number"]: "; ".join(r["reasons"]) for r in find_integrity_issues(paper)}
    compact = []
    for sec in paper.get("sections") or []:
        for q in sec.get("questions") or []:
            compact.append(
                {
                    "number": q.get("number"),
                    "unit": q.get("unit"),
                    "chapter": q.get("chapter"),
                    "type": q.get("type"),
                    "marks": q.get("marks"),
                    "flaggedWarnings": flagged.get(q.get("number"), ""),
                    "questionText": q.get("questionText"),
                    "options": q.get("options") or [],
                    "correctAnswer": q.get("correctAnswer"),
                    "stepByStepSolution": q.get("stepByStepSolution"),
                    "orQuestion": q.get("orQuestion"),
                }
            )
    if not compact:
        return paper, []

    sys_inst = (
        "You are an independent adversarial board-exam reviewer checking a finished sample paper PDF for ZERO defects. "
        "Catch EVERY mistake in questions, calculations, answer keys, writing/grammar, ambiguity, or deleted CBSE syllabus topics. Respond ONLY with JSON."
    )
    prompt = f"""Inspect this complete {exam} {subject} ({appearing_year}) sample paper & marking scheme as a strict external critic.
{deleted_block}

Find ANY remaining defect in ANY question or OR-question:
A) WRONG ANSWER / CONTRADICTION: Does `correctAnswer` contradict `stepByStepSolution` or MCQ `options`? Does plugging `(x, y, z)` / values / derivatives back into the question FAIL? Is an Assertion-Reason answer wrong?
B) BROKEN / UNSOLVABLE / AMBIGUOUS QUESTION: Missing constants/values? Underdetermined equation? Probability draw missing "with/without replacement"? Unseen diagram reference? Deleted CBSE syllabus topic? Any grammar/writing typo? (If flawed or deleted topic, replace `fixedQuestionText` cleanly inside the SAME `unit` and `chapter`!)
C) INCOMPLETE OR UNPROFESSIONAL WRITING: Does `stepByStepSolution` contain AI meta-notes ("Wait", "Note:", "Original answer...", "The original solution was correct")? Is `correctAnswer` `"See stepByStepSolution"` or missing `(i)`/`(ii)` sub-part answers? Clean it completely!

Complete paper questions:
{json.dumps(compact, ensure_ascii=False)}

CRITICAL INSTRUCTION:
1. First, in `"checked"`, examine EVERY question Q1..QN one-by-one in order: extract the exact final value/option stated at the end of `stepByStepSolution` into `"solFinal"`, compare it against `correctAnswer` (`"ans"`), and mark `"ok": false` if there is ANY mismatch (e.g., solution ends with `= C` while `correctAnswer` is `'2C'`), missing sub-part, deleted topic, ambiguity, or bad writing!
2. Second, in `"fixes"`, output a complete corrected object for EVERY question where `"ok": false` (or `"fixes": []` ONLY if ALL questions in `"checked"` have `"ok": true`).

Return ONLY valid JSON:
{{
  "checked": [
    {{"n": 1, "solFinal": "final result from solution", "ans": "current correctAnswer", "ok": true}}
  ],
  "fixes": [
    {{
      "number": 1,
      "auditorCheck": "exact defect found and verified correction",
      "fixedQuestionText": "only if questionText needed fixing, else null",
      "fixedOptions": ["..."] or null,
      "verifiedSolution": "clean CBSE textbook solution (NO meta-chatter)",
      "verifiedCorrectAnswer": "exact final answer matching verifiedSolution and all sub-parts / verbatim MCQ option",
      "fixedOrQuestion": null
    }}
  ]
}}"""

    res, _ = call_gemini_with_search(
        api_key=api_key,
        model=audit_model,
        prompt=prompt,
        system_instruction=sys_inst,
        temperature=0.0,
        timeout=120,
        use_search=False,
    )
    fixes = res.get("fixes") or []
    fix_map = {it["number"]: it for it in fixes if isinstance(it, dict) and it.get("number") is not None}
    if fix_map:
        _apply_audit_items(paper, fix_map)
        paper = enforce_mcq_consistency(paper)
    return paper, fixes


UNSOLVABLE_FIGURE_RE = re.compile(
    r"\b(?:shown in (?:the )?(?:figure|diagram|graph)|(?:given|adjacent|following|above|below) (?:figure|diagram|graph)|figure (?:below|above|given)|refer to (?:the )?(?:figure|diagram|graph))\b",
    re.IGNORECASE,
)
RAW_LATEX_OR_CTRL_RE = re.compile(r"[\x08\x09\x0c\x0d]|\\[A-Za-z]+|\$")
CHATTER_RE = re.compile(
    r"\b(?:wait,|the original (?:solution|answer|question)|original (?:answer|solution|question) .{0,45}(?:incorrect|wrong|correct)|assuming .{0,45}was intended|underdetermined|typo in the|cannot be solved|note:\s*original|see stepbystepsolution|refer to solution|derivation steps shown|given in solution)\b",
    re.IGNORECASE,
)
AMBIGUOUS_PROB_RE = re.compile(
    r"\b(?:balls|cards|marbles|items)\s+(?:are|is)\s+drawn\b",
    re.IGNORECASE,
)


def find_integrity_issues(paper: dict) -> list[dict]:
    """Deterministically detect unsolvable, deleted-topic, chatter, incomplete, or MCQ-mismatched questions."""
    issues: list[dict] = []
    deleted_data = resolve_deleted_cbse_topics(paper.get("exam") or "", paper.get("subject") or "")
    deleted_res = [re.compile(p, re.IGNORECASE) for p in deleted_data.get("patterns") or []]

    for sec in paper.get("sections") or []:
        for q in sec.get("questions") or []:
            num = q.get("number")
            q_reasons: list[str] = []
            q_text = str(q.get("questionText") or "").strip()
            ans = str(q.get("correctAnswer") or "").strip()
            sol = str(q.get("stepByStepSolution") or "").strip()
            opts = q.get("options") or []

            if not q_text or not ans or not sol:
                q_reasons.append("Missing questionText, correctAnswer, or stepByStepSolution")
            if UNSOLVABLE_FIGURE_RE.search(q_text):
                q_reasons.append("References unseen diagram/figure/graph")
            if CHATTER_RE.search(q_text) or CHATTER_RE.search(ans) or CHATTER_RE.search(sol):
                q_reasons.append("Contains meta-commentary or placeholder answer instead of clean CBSE textbook text")
            if AMBIGUOUS_PROB_RE.search(q_text) and not re.search(
                r"\b(?:with replacement|without replacement|simultaneously|one by one without|successively without)\b",
                q_text,
                re.IGNORECASE,
            ):
                q_reasons.append("Probability draw missing explicit 'with replacement' or 'without replacement' condition")
            if re.search(r"\(i\).*\(ii\)", q_text, re.DOTALL | re.IGNORECASE) and ans:
                if not re.search(r"\(i\)|;", ans, re.IGNORECASE):
                    q_reasons.append("Multi-part answer must cover every sub-part (i), (ii), etc.")
            for dre in deleted_res:
                if dre.search(q_text):
                    q_reasons.append("References a deleted/rationalised CBSE syllabus topic")
                    break

            if opts:
                norm_opts = [re.sub(r"\s+", " ", str(o)).strip().lower() for o in opts]
                if len(set(norm_opts)) < len(opts):
                    q_reasons.append("Duplicate MCQ options")
                if ans not in opts:
                    q_reasons.append("MCQ correctAnswer does not match any option verbatim")
            or_q = q.get("orQuestion")
            if isinstance(or_q, dict) and or_q.get("questionText"):
                oq_text = str(or_q.get("questionText") or "")
                oq_ans = str(or_q.get("correctAnswer") or "").strip()
                oq_sol = str(or_q.get("stepByStepSolution") or "").strip()
                if UNSOLVABLE_FIGURE_RE.search(oq_text):
                    q_reasons.append("OR question references unseen diagram/figure/graph")
                if not oq_ans or not oq_sol:
                    q_reasons.append("OR question missing answer or solution")
                if CHATTER_RE.search(oq_text) or CHATTER_RE.search(oq_ans) or CHATTER_RE.search(oq_sol):
                    q_reasons.append("OR question contains meta-commentary or placeholder")
                for dre in deleted_res:
                    if dre.search(oq_text):
                        q_reasons.append("OR question references a deleted/rationalised CBSE syllabus topic")
                        break
                for ofv in (oq_text, oq_ans, oq_sol):
                    if RAW_LATEX_OR_CTRL_RE.search(ofv):
                        q_reasons.append("OR question contains unnormalized LaTeX or control characters")
                        break

            for field_val in [q_text, ans, sol] + list(opts):
                if RAW_LATEX_OR_CTRL_RE.search(str(field_val)):
                    q_reasons.append("Contains unnormalized LaTeX or control characters")
                    break

            if q_reasons:
                issues.append({"number": num, "reasons": q_reasons})
    return issues


def _apply_audit_items(paper: dict, verified_by_num: dict) -> int:
    """Apply audited fields onto matching question numbers and return count of modified questions."""
    patched_count = 0
    for sec in paper.get("sections") or []:
        for q in sec.get("questions") or []:
            item = verified_by_num.get(q.get("number"))
            if not item:
                continue
            changed = False
            if item.get("fixedQuestionText"):
                q["questionText"] = item["fixedQuestionText"]
                changed = True
            if isinstance(item.get("fixedOptions"), list) and len(item["fixedOptions"]) >= 2:
                q["options"] = item["fixedOptions"]
                changed = True
            new_ans = item.get("verifiedCorrectAnswer")
            if new_ans is not None and str(new_ans).strip():
                if str(new_ans).strip() != str(q.get("correctAnswer") or "").strip():
                    changed = True
                q["correctAnswer"] = new_ans
            new_sol = item.get("verifiedSolution")
            if new_sol and str(new_sol).strip():
                q["stepByStepSolution"] = new_sol
            if isinstance(item.get("fixedOrQuestion"), dict) and item["fixedOrQuestion"]:
                existing_or = dict(q.get("orQuestion") or {}) if isinstance(q.get("orQuestion"), dict) else {}
                for k, v in item["fixedOrQuestion"].items():
                    if v is not None and str(v).strip():
                        existing_or[k] = v
                if existing_or.get("questionText"):
                    q["orQuestion"] = existing_or
                    changed = True
            if changed:
                patched_count += 1
    docx_exporter.normalize_paper_math(paper)
    return patched_count


def audit_and_repair_paper(api_key: str, model: str, paper: dict, appearing_year: str, job_id: str = "") -> dict:
    """Independently re-solve every question in parallel batches at T=0, then run integrity repair."""
    paper = enforce_mcq_consistency(paper)
    audit_model = DEFAULT_MODEL if "lite" in str(model).lower() else model
    compact_questions = []
    for sec in paper.get("sections") or []:
        for q in sec.get("questions") or []:
            compact_questions.append(
                {
                    "number": q.get("number"),
                    "unit": q.get("unit"),
                    "chapter": q.get("chapter"),
                    "type": q.get("type"),
                    "marks": q.get("marks"),
                    "questionText": q.get("questionText"),
                    "options": q.get("options") or [],
                    "correctAnswer": q.get("correctAnswer"),
                    "stepByStepSolution": q.get("stepByStepSolution"),
                    "orQuestion": q.get("orQuestion"),
                }
            )

    if not compact_questions:
        return paper

    batches = [compact_questions[i : i + 17] for i in range(0, len(compact_questions), 17)]
    _set_job_progress(
        job_id,
        "Stage 3/4 · Auditing Math & Keys",
        f"Independently re-solving {len(compact_questions)} questions across {len(batches)} parallel T=0 batch(es)...",
    )
    verified_by_num: dict = {}
    batches_ok = 0

    def _audit_with_retry(b: list[dict]) -> list[dict]:
        for r_try in range(2):
            try:
                return _audit_question_batch(
                    api_key,
                    audit_model,
                    paper.get("exam") or "",
                    paper.get("subject") or "",
                    appearing_year,
                    b,
                )
            except Exception:
                if r_try == 1:
                    raise
                time.sleep(0.8)
        return []

    with ThreadPoolExecutor(max_workers=min(3, len(batches))) as pool:
        futs = [pool.submit(_audit_with_retry, b) for b in batches]
        for fut in as_completed(futs):
            try:
                items = fut.result()
                batches_ok += 1
                for item in items:
                    if isinstance(item, dict) and item.get("number") is not None:
                        verified_by_num[item["number"]] = item
            except Exception:
                pass

    patched_count = _apply_audit_items(paper, verified_by_num)
    paper = enforce_mcq_consistency(paper)

    # Final adversarial whole-paper critic pass with 1 retry on transient failure
    _set_job_progress(
        job_id,
        "Stage 4/4 · Final Critic Verification",
        f"Running whole-paper adversarial critic & consistency check on {len(compact_questions)} questions...",
    )
    critic_ok = False
    for _ in range(2):
        try:
            paper, critic_fixes = critic_verify_paper(api_key, audit_model, paper, appearing_year)
            patched_count += len(critic_fixes)
            critic_ok = True
            break
        except Exception:
            pass

    # Targeted final repair loop (up to 2 rounds) ONLY for any question still flagged deterministically
    remaining = find_integrity_issues(paper)
    for _ in range(2):
        if not remaining:
            break
        flagged_nums = {r["number"] for r in remaining}
        reasons_by_num = {r["number"]: "; ".join(r["reasons"]) for r in remaining}
        flagged_batch = []
        for sec in paper.get("sections") or []:
            for q in sec.get("questions") or []:
                if q.get("number") in flagged_nums:
                    flagged_batch.append(
                        {
                            "number": q.get("number"),
                            "unit": q.get("unit"),
                            "chapter": q.get("chapter"),
                            "type": q.get("type"),
                            "marks": q.get("marks"),
                            "detectedIssues": reasons_by_num.get(q.get("number"), ""),
                            "questionText": q.get("questionText"),
                            "options": q.get("options") or [],
                            "correctAnswer": q.get("correctAnswer"),
                            "stepByStepSolution": q.get("stepByStepSolution"),
                            "orQuestion": q.get("orQuestion"),
                        }
                    )
        try:
            fix_items = _audit_question_batch(
                api_key,
                audit_model,
                paper.get("exam") or "",
                paper.get("subject") or "",
                appearing_year,
                flagged_batch,
            )
            fix_map = {it["number"]: it for it in fix_items if isinstance(it, dict) and it.get("number") is not None}
            patched_count += _apply_audit_items(paper, fix_map)
            paper = enforce_mcq_consistency(paper)
            remaining = find_integrity_issues(paper)
        except Exception:
            break

    paper["auditMeta"] = {
        "verified": batches_ok == len(batches) and critic_ok and len(remaining) == 0,
        "criticVerified": critic_ok,
        "auditedBatches": batches_ok,
        "totalBatches": len(batches),
        "patchedCount": patched_count,
        "remainingIssues": remaining,
    }
    return paper


def rebalance_cbse_unit_weightage(
    api_key: str,
    model: str,
    paper: dict,
    cbse_weightage: list[dict],
    appearing_year: str,
    mismatch_reason: str,
    subject: str = "",
) -> dict:
    """Replace only over/under-allocated unit questions so official CBSE unit marks match exactly."""
    roster = []
    for sec in paper.get("sections") or []:
        sec_name = sec.get("sectionName") or sec.get("name") or ""
        for q in sec.get("questions") or []:
            roster.append(
                {
                    "number": q.get("number"),
                    "section": sec_name,
                    "marks": q.get("marks"),
                    "type": q.get("type"),
                    "unit": q.get("unit"),
                    "chapter": q.get("chapter"),
                }
            )
    weightage_block = format_weightage_constraints(cbse_weightage, subject or str(paper.get("subject") or ""))
    prompt = f"""Fix the unit weightage distribution in this generated {paper.get('exam', '12th CBSE')} {paper.get('subject', '')} ({appearing_year}) sample paper.

Detected unit marks error:
{mismatch_reason}

{weightage_block}

Current question roster:
{json.dumps(roster, ensure_ascii=False)}

TASK:
1. Keep the EXACT same question numbers, section placements, marks per question number, and question types (e.g., if replacing a 1-mark MCQ, output a 1-mark MCQ with 4 distinct options; if replacing a 3-mark subjective question, output a 3-mark subjective question with options: []).
2. Replace ONLY the minimum set of questions needed from over-allocated units with brand-new, self-contained, 100% solvable CBSE board questions from the under-allocated units so that EVERY official unit matches its EXACT required marks AND the exact `unit` string from the table above.
3. For every replacement question, solve it step-by-step FIRST before finalizing options and correctAnswer (and copy the exact matching option string into correctAnswer for MCQs).
4. Include any existing question whose `unit` label merely needs normalization (if its content already belongs to the target unit) or write a completely new question belonging to the target unit.

Return ONLY valid JSON:
{{
  "replacements": [
    {{
      "number": 1,
      "unit": "exact unit string from table",
      "chapter": "chapter name",
      "type": "MCQ | Assertion-Reason | Very Short Answer | Short Answer | Case Study | Long Answer | Numerical",
      "marks": 1,
      "questionText": "clean Unicode math text (NO LaTeX backslashes or $ signs, NO unseen figures)",
      "options": ["(A) ...", "(B) ...", "(C) ...", "(D) ..."] or [],
      "stepByStepSolution": "complete verified calculation/derivation",
      "correctAnswer": "for MCQ exact string from options; for subjective final answer",
      "orQuestion": null
    }}
  ]
}}"""
    repaired, _ = call_gemini_with_search(
        api_key=api_key,
        model=model,
        prompt=prompt,
        system_instruction=(
            "You are a CBSE Board Paper Moderation Specialist. Fix unit marks mismatches by supplying "
            "mathematically verified replacement questions matching exact marks and units. Respond ONLY with JSON."
        ),
        temperature=0.1,
        timeout=90,
        use_search=False,
    )
    norm_rep = docx_exporter.normalize_paper_math(
        {"sections": [{"questions": [q for q in (repaired.get("replacements") or []) if isinstance(q, dict)]}]}
    )
    by_num = {
        int(q["number"]): q
        for q in norm_rep["sections"][0]["questions"]
        if q.get("number") is not None
    }
    if not by_num:
        return paper
    for sec in paper.get("sections") or []:
        new_qs = []
        for q in sec.get("questions") or []:
            try:
                num = int(q.get("number"))
            except (TypeError, ValueError):
                new_qs.append(q)
                continue
            if num in by_num:
                rep = dict(by_num[num])
                rep["number"] = q.get("number")
                rep["marks"] = q.get("marks")
                rep["type"] = rep.get("type") or q.get("type")
                new_qs.append(rep)
            else:
                new_qs.append(q)
        sec["questions"] = new_qs
    return enforce_mcq_consistency(paper)


def verify_papers_bundle(api_key: str, model: str, papers: list[dict], appearing_year: str, force: bool = False) -> list[dict]:
    """Audit and repair any unverified or flagged papers across a 1..5 paper bundle before export."""
    verified_papers = list(papers)
    to_verify = []
    for idx, p in enumerate(verified_papers):
        p = enforce_mcq_consistency(p)
        issues = find_integrity_issues(p)
        already_ok = bool((p.get("auditMeta") or {}).get("verified")) and len(issues) == 0
        if force or not already_ok:
            to_verify.append((idx, p))
        else:
            verified_papers[idx] = p

    if to_verify:
        with ThreadPoolExecutor(max_workers=min(2, len(to_verify))) as pool:
            futs = {
                pool.submit(audit_and_repair_paper, api_key, model, p, p.get("appearingYear") or appearing_year): idx
                for idx, p in to_verify
            }
            for fut in as_completed(futs):
                idx = futs[fut]
                verified_papers[idx] = fut.result()

    return verified_papers


def validate_and_annotate_paper(
    paper: dict,
    expected_questions: int,
    max_mcqs: int,
    appearing_year: str,
    allow_tolerance: bool = False,
    cbse_weightage: list[dict] = None,
) -> dict:
    """Ensure paper obeys question count, max MCQ cap, and official CBSE unit marks."""
    total, mcqs, subjective = count_paper_questions(paper)
    if allow_tolerance:
        if abs(total - expected_questions) > 3:
            raise ValueError(
                f"Generated paper had {total} questions instead of ~{expected_questions}."
            )
    elif total != expected_questions:
        raise ValueError(
            f"Generated paper had {total} questions instead of {expected_questions}."
        )
    if mcqs > max_mcqs:
        raise ValueError(
            f"Generated paper had {mcqs} MCQs, exceeding maximum allowed {max_mcqs}."
        )

    total_marks = 0
    unit_marks: dict[str, int] = {}
    for sec in paper.get("sections") or []:
        for q in sec.get("questions") or []:
            m = int(q.get("marks") or 0)
            total_marks += m
            u_key = str(q.get("unit") or q.get("chapter") or "General").strip()
            unit_marks[u_key] = unit_marks.get(u_key, 0) + m

    if cbse_weightage:
        expected_total_marks = sum(int(u["marks"]) for u in cbse_weightage)
        if total_marks != expected_total_marks:
            raise ValueError(
                f"Total marks across questions was {total_marks} instead of official {expected_total_marks}."
            )
        mismatches = []
        for u in cbse_weightage:
            target_unit = u["unit"]
            target_prefix = target_unit.split(":")[0].strip().lower()
            actual = unit_marks.get(target_unit)
            if actual is None:
                actual = sum(
                    val for k, val in unit_marks.items()
                    if target_unit.lower() in k.lower() or k.lower() in target_unit.lower() or k.lower().startswith(target_prefix)
                )
            if actual != int(u["marks"]):
                mismatches.append(f"{target_unit}: got {actual}M, required {u['marks']}M")
        if mismatches:
            raise ValueError(
                "Official CBSE unit marks mismatch (" + "; ".join(mismatches) + "). Adjust question units/splits to match EXACTLY."
            )

    paper["appearingYear"] = paper.get("appearingYear") or appearing_year
    paper["unitWeightageSummary"] = unit_marks
    paper["compositionStats"] = {
        "totalQuestions": total,
        "mcqCount": mcqs,
        "subjectiveCount": subjective,
        "totalMarks": total_marks,
        "appearingYear": appearing_year,
    }
    return paper


def merge_grounding(grounding_list: list[dict]) -> dict:
    """Merge searchQueries, fallback notes, and deduplicate webSources across multiple calls."""
    seen_queries = set()
    queries = []
    seen_urls = set()
    sources = []
    fallback_note = ""
    effective_model = ""

    for g in grounding_list:
        if not isinstance(g, dict):
            continue
        if g.get("fallbackNote") and not fallback_note:
            fallback_note = g["fallbackNote"]
        if g.get("effectiveModel") and not effective_model:
            effective_model = g["effectiveModel"]
        for q in g.get("searchQueries") or []:
            if q and q not in seen_queries:
                seen_queries.add(q)
                queries.append(q)
        for s in g.get("webSources") or []:
            url = (s or {}).get("url") or ""
            if url and url not in seen_urls:
                seen_urls.add(url)
                sources.append(s)

    merged = {"searchQueries": queries, "webSources": sources}
    if effective_model:
        merged["effectiveModel"] = effective_model
    if fallback_note:
        merged["fallbackNote"] = fallback_note
    return merged


def generate_multiple_papers(api_key: str, model: str, payload: dict) -> tuple[list[dict], dict, dict]:
    """Fetch appearing-year syllabus if absent, then generate 1 to 5 official-standard papers in parallel."""
    exam = str(payload.get("exam") or "12th CBSE").strip()
    subject = str(payload.get("subject") or "Physics").strip()
    paper_count = int(payload.get("paperCount") or 5)
    paper_count = max(1, min(paper_count, 5))
    appearing_year = str(payload.get("appearingYear") or "2026-27 (Appearing 2027)").strip()

    job_id = str(payload.get("jobId") or "").strip()
    syllabus_ctx = payload.get("syllabusContext")
    groundings: list[dict] = []
    if not isinstance(syllabus_ctx, dict) or not syllabus_ctx.get("includedUnits"):
        _set_job_progress(job_id, "Stage 1/4 · Syncing Syllabus", f"Fetching {appearing_year} official {exam} {subject} syllabus...")
        syllabus_ctx, syl_grounding = fetch_syllabus(api_key, model, payload)
        groundings.append(syl_grounding)

    board_bp = resolve_board_blueprint(exam, subject, syllabus_ctx)
    cbse_weightage = resolve_official_cbse_weightage(exam, subject)
    raw_q_count = payload.get("questionCount")
    if raw_q_count in (None, "", "board-standard"):
        question_count = board_bp["totalQuestions"]
        allow_tolerance = not board_bp["strictExactCount"]
        is_board_standard = True
    else:
        question_count = max(5, min(int(raw_q_count), 90))
        allow_tolerance = False
        is_board_standard = False

    raw_max_mcqs = payload.get("maxMcqs")
    if raw_max_mcqs in (None, "", "board-standard"):
        max_mcqs = board_bp["officialMcqs"] if is_board_standard else min(board_bp["officialMcqs"], question_count)
    else:
        max_mcqs = max(0, min(int(raw_max_mcqs), question_count))

    base_set_index = max(0, int(payload.get("setIndex") or 0))
    total_papers_ctx = max(paper_count, int(payload.get("totalPapers") or paper_count))

    def _generate_one(idx: int) -> tuple[int, dict, dict]:
        effective_set_idx = base_set_index + idx
        last_exc = None
        correction = ""
        for attempt in range(3):
            set_letter = chr(65 + (effective_set_idx % 26))
            _set_job_progress(
                job_id,
                f"Stage 2/4 · Drafting Set {set_letter}",
                f"Generating {question_count} {exam} {subject} questions matching official blueprint (attempt {attempt + 1})...",
            )
            sys_inst, prompt = build_paper_prompt(
                payload,
                set_index=effective_set_idx,
                total_papers=total_papers_ctx,
                syllabus_ctx=syllabus_ctx,
                correction_note=correction,
            )
            try:
                paper, grounding = call_gemini_with_search(
                    api_key=api_key,
                    model=model,
                    prompt=prompt,
                    system_instruction=sys_inst,
                    temperature=0.32 + (effective_set_idx * 0.04),
                    timeout=140,
                    use_search=False,
                )
                try:
                    validate_and_annotate_paper(
                        paper,
                        question_count,
                        max_mcqs,
                        appearing_year,
                        allow_tolerance=allow_tolerance,
                        cbse_weightage=cbse_weightage if is_board_standard else None,
                    )
                except ValueError as exc:
                    if is_board_standard and cbse_weightage and "Official CBSE unit marks mismatch" in str(exc):
                        _set_job_progress(
                            job_id,
                            "Stage 2/4 · Balancing Unit Marks",
                            "Adjusting unit chapter distribution to match official CBSE marks weightage...",
                        )
                        paper = rebalance_cbse_unit_weightage(
                            api_key=api_key,
                            model=model,
                            paper=paper,
                            cbse_weightage=cbse_weightage,
                            appearing_year=appearing_year,
                            mismatch_reason=str(exc),
                            subject=subject,
                        )
                        validate_and_annotate_paper(
                            paper,
                            question_count,
                            max_mcqs,
                            appearing_year,
                            allow_tolerance=allow_tolerance,
                            cbse_weightage=cbse_weightage,
                        )
                    else:
                        raise
                paper = audit_and_repair_paper(api_key, model, paper, appearing_year, job_id=job_id)
                _set_job_progress(job_id, "Complete", "Sample paper verified and ready!")
                return idx, paper, grounding
            except ValueError as exc:
                last_exc = exc
                correction = str(exc)
                if attempt < 2:
                    continue
                raise
            except RuntimeError as exc:
                last_exc = exc
                if attempt < 2 and "HTTP 401" not in str(exc) and "API_KEY_INVALID" not in str(exc):
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise
        raise last_exc  # pragma: no cover

    results: dict[int, dict] = {}

    with ThreadPoolExecutor(max_workers=min(2, paper_count)) as pool:
        futures = [pool.submit(_generate_one, i) for i in range(paper_count)]
        for fut in as_completed(futures):
            idx, paper, grounding = fut.result()
            results[idx] = paper
            groundings.append(grounding)

    ordered_papers = [results[i] for i in range(paper_count)]
    return ordered_papers, syllabus_ctx, merge_grounding(groundings)


class ExampointHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving static UI and Gemini API endpoints."""

    server_version = "ExampointAI/1.0"

    def log_message(self, format: str, *args) -> None:
        # Clean concise server logs
        sys.stderr.write(f"[Exampoint] {self.address_string()} - {format % args}\n")

    def _send_json(self, status_code: int, data: dict) -> None:
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def _read_json_body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("Invalid Content-Length header.")
        if length <= 0 or length > 2_000_000:
            raise ValueError("Request body is empty or exceeds 2MB limit.")
        raw = self.rfile.read(length).decode("utf-8")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON payload: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            self._send_json(
                200,
                {
                    "ok": True,
                    "serverKeyConfigured": bool(os.environ.get("GEMINI_API_KEY", "").strip()),
                    "defaultModel": DEFAULT_MODEL,
                    "models": AVAILABLE_MODELS,
                },
            )
            return

        if path == "/api/exams":
            self._send_json(200, {"exams": EXAM_CATALOG})
            return

        if path == "/api/progress":
            qs = urllib.parse.parse_qs(parsed.query or "")
            job_id = (qs.get("id") or [""])[0].strip()
            with _PACE_LOCK:
                prog = dict(_JOB_PROGRESS.get(job_id) or {})
            self._send_json(200, prog or {"stage": "", "detail": ""})
            return

        self._serve_static(path)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path not in ("/api/analyze", "/api/syllabus", "/api/generate-paper", "/api/generate-papers", "/api/verify-papers", "/api/export-docx"):
            self._send_json(404, {"error": f"Unknown API route: {path}"})
            return

        try:
            payload = self._read_json_body()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return

        if path == "/api/export-docx":
            papers = payload.get("papers") or ([] if not payload.get("paper") else [payload["paper"]])
            if not isinstance(papers, list) or not papers:
                self._send_json(400, {"error": "No sample paper data provided for DOCX export."})
                return
            include_solutions = bool(payload.get("includeSolutions", True))
            try:
                docx_bytes = docx_exporter.build_papers_docx_bytes(papers, include_solutions=include_solutions)
            except Exception as exc:
                self._send_json(500, {"error": f"Failed to build DOCX: {exc}"})
                return
            first = papers[0]
            slug = re.sub(r"[^a-z0-9]+", "_", f"{first.get('exam', 'exam')}_{first.get('subject', 'paper')}".lower()).strip("_")
            filename = f"{slug}_{len(papers)}_board_sample_paper{'s' if len(papers) > 1 else ''}.docx"
            self.send_response(200)
            self.send_header(
                "Content-Type",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Content-Length", str(len(docx_bytes)))
            self.end_headers()
            self.wfile.write(docx_bytes)
            return

        api_key = get_api_key(payload)
        if not api_key:
            self._send_json(
                401,
                {
                    "error": (
                        "No Gemini API key provided. Enter your Google Gemini API key in "
                        "API Settings or set GEMINI_API_KEY in .env."
                    )
                },
            )
            return

        model = str(payload.get("model") or DEFAULT_MODEL)

        try:
            if path == "/api/syllabus":
                syllabus, grounding = fetch_syllabus(
                    api_key=api_key,
                    model=model,
                    payload=payload,
                )
                self._send_json(
                    200,
                    {
                        "mode": "live-gemini-search",
                        "model": validate_model_name(model),
                        "syllabus": syllabus,
                        "grounding": grounding,
                    },
                )
            elif path == "/api/analyze":
                sys_inst, prompt = build_analysis_prompt(payload)
                result, grounding = call_gemini_with_search(
                    api_key=api_key,
                    model=model,
                    prompt=prompt,
                    system_instruction=sys_inst,
                    temperature=0.2,
                )
                self._send_json(
                    200,
                    {
                        "mode": "live-gemini-search",
                        "model": validate_model_name(model),
                        "analysis": result,
                        "grounding": grounding,
                    },
                )
            elif path == "/api/generate-papers":
                papers, syllabus, grounding = generate_multiple_papers(
                    api_key=api_key,
                    model=model,
                    payload=payload,
                )
                self._send_json(
                    200,
                    {
                        "mode": "live-gemini-search",
                        "model": validate_model_name(model),
                        "papers": papers,
                        "syllabus": syllabus,
                        "grounding": grounding,
                    },
                )
            elif path == "/api/verify-papers":
                papers_in = payload.get("papers") or []
                if not isinstance(papers_in, list) or not papers_in:
                    raise ValueError("No sample papers provided for verification.")
                appearing_year = str(payload.get("appearingYear") or "2026-27 (Appearing 2027)").strip()
                force = bool(payload.get("force", False))
                verified = verify_papers_bundle(api_key, model, papers_in, appearing_year, force=force)
                self._send_json(
                    200,
                    {
                        "mode": "live-gemini-search",
                        "model": validate_model_name(model),
                        "papers": verified,
                    },
                )
            else:
                single_payload = dict(payload)
                single_payload["paperCount"] = 1
                papers, syllabus, grounding = generate_multiple_papers(
                    api_key=api_key,
                    model=model,
                    payload=single_payload,
                )
                self._send_json(
                    200,
                    {
                        "mode": "live-gemini-search",
                        "model": validate_model_name(model),
                        "paper": papers[0],
                        "syllabus": syllabus,
                        "grounding": grounding,
                    },
                )
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
        except RuntimeError as exc:
            err_msg = str(exc)
            if "API_KEY_INVALID" in err_msg or "API key not valid" in err_msg:
                src = (
                    "Browser API Settings key (open API Settings to update or clear it so .env is used)"
                    if str(payload.get("apiKey") or "").strip()
                    else ".env file (GEMINI_API_KEY)"
                )
                err_msg = f"{err_msg} [Key source checked: {src}]"
            self._send_json(502, {"error": err_msg})
        except Exception as exc:  # pragma: no cover - defensive fallback
            self._send_json(500, {"error": f"Unexpected server error: {exc}"})

    def _serve_static(self, raw_path: str) -> None:
        rel_path = raw_path.lstrip("/") or "index.html"
        if rel_path not in ALLOWED_STATIC_FILES:
            self.send_error(403 if ".." in rel_path or rel_path.startswith(".") else 404, "Not found")
            return

        target = (PUBLIC_DIR / rel_path).resolve()

        # Prevent path traversal outside PUBLIC_DIR
        try:
            target.relative_to(PUBLIC_DIR.resolve())
        except ValueError:
            self.send_error(403, "Forbidden")
            return

        if not target.is_file():
            self.send_error(404, "File not found")
            return

        mime_type, _ = mimetypes.guess_type(str(target))
        mime_type = mime_type or "application/octet-stream"
        if mime_type.startswith("text/") or mime_type in ("application/javascript", "application/json"):
            mime_type = f"{mime_type}; charset=utf-8"

        try:
            content = target.read_bytes()
        except OSError:
            self.send_error(500, "Failed to read file")
            return

        self.send_response(200)
        self.send_header("Content-Type", mime_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.end_headers()
        self.wfile.write(content)


def main() -> None:
    load_dotenv(ENV_PATH)
    port = int(os.environ.get("PORT", "8765"))
    host = os.environ.get("HOST", "127.0.0.1")
    server = ThreadingHTTPServer((host, port), ExampointHandler)
    print(f"Exampoint AI running at http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Exampoint AI server.", flush=True)
        server.server_close()


if __name__ == "__main__":
    main()
