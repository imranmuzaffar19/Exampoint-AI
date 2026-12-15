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

DEFAULT_MODEL = "gemini-3.1-flash-lite"

AVAILABLE_MODELS = [
    {
        "id": "gemini-3.1-flash-lite",
        "label": "Gemini 3.1 Flash-Lite (Recommended — Fast & Reliable)",
        "description": "Low-latency, high-reliability model for 10-year analysis & 5-paper generation",
    },
    {
        "id": "gemini-3.5-flash",
        "label": "Gemini 3.5 Flash",
        "description": "Balanced Gemini 3.5 Flash model",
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


def load_dotenv(path: Path) -> None:
    """Load simple KEY=VALUE pairs from .env into os.environ if not already set."""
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
            if key and key not in os.environ and value:
                os.environ[key] = value
    except OSError:
        pass


def get_api_key(payload: dict) -> str:
    """Resolve Gemini API key from request payload or server environment."""
    user_key = str(payload.get("apiKey") or "").strip()
    if user_key:
        return user_key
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
) -> tuple[dict, dict]:
    """Call Gemini generateContent with Google Search grounding and automatic fallback."""
    safe_model = validate_model_name(model)
    fallback_note = ""
    effective_model = safe_model
    response_json = None

    attempts = [
        (safe_model, True, min(timeout, 30)),
        (safe_model, False, timeout),
    ]
    if safe_model != DEFAULT_MODEL:
        attempts.append((DEFAULT_MODEL, False, timeout))

    last_error = None
    for idx, (cand_model, use_search, cand_timeout) in enumerate(attempts):
        try:
            response_json = _post_generate_content(
                api_key=api_key,
                model=cand_model,
                prompt=prompt,
                system_instruction=system_instruction,
                temperature=temperature,
                use_search=use_search,
                timeout=cand_timeout,
            )
            effective_model = cand_model
            if not use_search and last_error is not None:
                fallback_note = (
                    f"Google Search Grounding unavailable on this API key/tier ({last_error}); "
                    f"generated directly using {effective_model}."
                )
            break
        except RuntimeError as exc:
            last_error = str(exc)
            # Do not retry bad/invalid API key auth failures
            if "API_KEY_INVALID" in last_error or "HTTP 401" in last_error:
                raise
            # Only continue to fallback on quota/model/timeout issues
            if idx == len(attempts) - 1:
                raise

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
    """Fetch official syllabus for the requested exam, subject, and appearing year."""
    sys_inst, prompt = build_syllabus_prompt(payload)
    return call_gemini_with_search(
        api_key=api_key,
        model=model,
        prompt=prompt,
        system_instruction=sys_inst,
        temperature=0.15,
        timeout=60,
    )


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
    set_label = blueprint["setLabel"] if total_papers > 1 else "Sample Paper"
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

    title_prefix = (
        f"{set_label}: {focus_title} — {exam} ({subject}, {appearing_year})"
        if total_papers > 1
        else f"Official Standard Sample Paper — {exam} ({subject}, {appearing_year})"
    )

    blueprint_guide = board_bp["sectionsGuide"] if is_board_standard else (
        f"Organize {question_count} questions into official-style sections matching {exam} ({mcq_mode_label})."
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
{syllabus_block}
{context_line}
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
4. Include internal choice (`"orQuestion": {{"questionText": "...", "correctAnswer": "...", "stepByStepSolution": "..."}}`) in Long Answer (Section D/E) and select Short Answer questions exactly where the board provides OR choices; otherwise set `"orQuestion": null`.
5. Count of MCQ / Assertion-Reason questions with non-empty `"options"` MUST BE <= {max_mcqs}.
6. SOLVABILITY & ARITHMETIC ACCURACY (CRITICAL): Design numbers backward from clean exact results so every calculation works cleanly. Every required constant, value, and condition MUST appear in `questionText`. NEVER reference unseen diagrams ("shown in figure below" without full coordinates/values). Double-check every `+`, `-`, `×`, `÷`, power, root, and unit conversion. For every MCQ, `correctAnswer` MUST match ONE of the 4 `options` verbatim and all 4 options must be distinct.
7. ONLY include topics present in the {appearing_year} syllabus; NEVER ask deleted/excluded topics.
8. Keep each `stepByStepSolution` concise and mathematically complete (2-4 lines with mark-breakup like [1] + [1]) so all {question_count} questions fit cleanly without truncation.
9. Write math in plain readable Unicode (`×`, `÷`, `√`, `π`, `Δ`, `θ`, `Ω`, `→`, `≤`, `≥`, `±`, `²`, `³`, `⁻¹`) — do NOT use raw `$...$` or LaTeX backslash commands.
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
    """Normalize math symbols and align MCQ correctAnswer strings with option text."""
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
    return paper


def audit_and_repair_paper(api_key: str, model: str, paper: dict, appearing_year: str) -> dict:
    """Independently re-solve every question in paper at T=0 and patch arithmetic/solvability errors."""
    paper = enforce_mcq_consistency(paper)
    compact_questions = []
    for sec in paper.get("sections") or []:
        for q in sec.get("questions") or []:
            compact_questions.append(
                {
                    "number": q.get("number"),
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

    sys_inst = (
        "You are an unforgiving Mathematics, Physics, Chemistry, and Exam Quality Auditor. "
        "Independently re-solve EVERY question from scratch. Respond ONLY with valid JSON."
    )
    prompt = f"""Audit every question below for {paper.get('exam')} {paper.get('subject')} ({appearing_year}).

For EACH question (and its `orQuestion` if non-null), verify:
1. SOLVABILITY: Are all numerical values, constants, units, and conditions explicitly given so the question is 100% solvable without missing figures/data? If any value is missing or contradictory, rewrite `questionText` minimally so it is completely solvable.
2. ARITHMETIC ACCURACY: Independently recompute every `+`, `-`, `×`, `÷`, fraction, exponent, root, sign, and unit conversion. Fix any wrong calculation in `stepByStepSolution` and `correctAnswer`.
3. MCQ ALIGNMENT: If `options` is non-empty, ensure `correctAnswer` equals ONE option verbatim, all 4 options are distinct, and no two options are both correct.

Questions to audit:
{json.dumps(compact_questions, ensure_ascii=False)}

Return ONLY JSON in this exact schema (include ONLY questions that had an error, missing given, or mismatch; return `"patches": []` if all are 100% accurate):
{{
  "patches": [
    {{
      "number": 1,
      "questionText": "optional corrected questionText if question was unsolvable/ambiguous",
      "options": ["optional corrected 4 options if MCQ options needed fixing"],
      "correctAnswer": "verified final answer",
      "stepByStepSolution": "verified step-by-step arithmetic solution",
      "orQuestion": null
    }}
  ]
}}
Use plain Unicode math symbols (×, ÷, √, π, ±, ², ³) — no LaTeX backslashes."""

    patched_count = 0
    try:
        audit_res, _ = call_gemini_with_search(
            api_key=api_key,
            model=model,
            prompt=prompt,
            system_instruction=sys_inst,
            temperature=0.0,
            timeout=90,
        )
        patches = audit_res.get("patches") or []
        by_num = {p.get("number"): p for p in patches if isinstance(p, dict) and p.get("number") is not None}
        for sec in paper.get("sections") or []:
            for q in sec.get("questions") or []:
                patch = by_num.get(q.get("number"))
                if not patch:
                    continue
                if patch.get("questionText"):
                    q["questionText"] = patch["questionText"]
                if isinstance(patch.get("options"), list) and patch["options"]:
                    q["options"] = patch["options"]
                if patch.get("correctAnswer") is not None:
                    q["correctAnswer"] = patch["correctAnswer"]
                if patch.get("stepByStepSolution"):
                    q["stepByStepSolution"] = patch["stepByStepSolution"]
                if isinstance(patch.get("orQuestion"), dict) and patch["orQuestion"].get("questionText"):
                    q["orQuestion"] = patch["orQuestion"]
                patched_count += 1
        paper = enforce_mcq_consistency(paper)
        paper["auditMeta"] = {"verified": True, "patchedCount": patched_count}
    except Exception:
        paper = enforce_mcq_consistency(paper)
        paper["auditMeta"] = {"verified": False, "patchedCount": 0}
    return paper


def validate_and_annotate_paper(
    paper: dict,
    expected_questions: int,
    max_mcqs: int,
    appearing_year: str,
    allow_tolerance: bool = False,
) -> dict:
    """Ensure paper obeys question count and max MCQ cap, and attach compositionStats."""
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
    paper["appearingYear"] = paper.get("appearingYear") or appearing_year
    paper["compositionStats"] = {
        "totalQuestions": total,
        "mcqCount": mcqs,
        "subjectiveCount": subjective,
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

    syllabus_ctx = payload.get("syllabusContext")
    groundings: list[dict] = []
    if not isinstance(syllabus_ctx, dict) or not syllabus_ctx.get("includedUnits"):
        syllabus_ctx, syl_grounding = fetch_syllabus(api_key, model, payload)
        groundings.append(syl_grounding)

    board_bp = resolve_board_blueprint(exam, subject, syllabus_ctx)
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

    def _generate_one(idx: int) -> tuple[int, dict, dict]:
        last_exc = None
        correction = ""
        for attempt in range(3):
            sys_inst, prompt = build_paper_prompt(
                payload,
                set_index=idx,
                total_papers=paper_count,
                syllabus_ctx=syllabus_ctx,
                correction_note=correction,
            )
            try:
                paper, grounding = call_gemini_with_search(
                    api_key=api_key,
                    model=model,
                    prompt=prompt,
                    system_instruction=sys_inst,
                    temperature=0.32 + (idx * 0.04),
                    timeout=140,
                )
                validate_and_annotate_paper(
                    paper,
                    question_count,
                    max_mcqs,
                    appearing_year,
                    allow_tolerance=allow_tolerance,
                )
                paper = audit_and_repair_paper(api_key, model, paper, appearing_year)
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

    with ThreadPoolExecutor(max_workers=min(3, paper_count)) as pool:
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

        self._serve_static(path)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path not in ("/api/analyze", "/api/syllabus", "/api/generate-paper", "/api/generate-papers", "/api/export-docx"):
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
            else:
                exam = str(payload.get("exam") or "12th CBSE").strip()
                subject = str(payload.get("subject") or "Physics").strip()
                board_bp = resolve_board_blueprint(exam, subject, payload.get("syllabusContext"))
                raw_q_count = payload.get("questionCount")
                is_board_standard = raw_q_count in (None, "", "board-standard")
                question_count = board_bp["totalQuestions"] if is_board_standard else int(raw_q_count)
                raw_max_mcqs = payload.get("maxMcqs")
                max_mcqs = (
                    board_bp["officialMcqs"]
                    if raw_max_mcqs in (None, "", "board-standard")
                    else max(0, min(int(raw_max_mcqs), question_count))
                )
                appearing_year = str(payload.get("appearingYear") or "2026-27 (Appearing 2027)").strip()
                sys_inst, prompt = build_paper_prompt(payload, set_index=0, total_papers=1)
                result, grounding = call_gemini_with_search(
                    api_key=api_key,
                    model=model,
                    prompt=prompt,
                    system_instruction=sys_inst,
                    temperature=0.35,
                    timeout=140,
                )
                validate_and_annotate_paper(
                    result,
                    question_count,
                    max_mcqs,
                    appearing_year,
                    allow_tolerance=is_board_standard and not board_bp["strictExactCount"],
                )
                result = audit_and_repair_paper(api_key, model, result, appearing_year)
                self._send_json(
                    200,
                    {
                        "mode": "live-gemini-search",
                        "model": validate_model_name(model),
                        "paper": result,
                        "grounding": grounding,
                    },
                )
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
        except RuntimeError as exc:
            self._send_json(502, {"error": str(exc)})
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
