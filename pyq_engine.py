"""
Verified Historical PYQ Question Bank, Bilingual English-Only Extractor,
Document/OCR Ingestion & Research Selection Engine for Exampoint AI.

Features:
- SQLite-backed centralized historical question bank with automatic schema migration.
- Bilingual Hindi+English -> STRICT English-Only extraction & side-by-side preview/approval
  staging workflow (never translates Hindi into English; flags missing/corrupt English).
- Source traceability: examination, level, session, year, paper/set code, original Q#, PDF page,
  extraction confidence, verification status, and official vs AI-generated distinction.
- Evidence-based research analytics (never fabricates frequencies or years) and mode-specific
  candidate selection across HIGH MOCK, MOST REPEATED QUESTIONS, COMPETENCY-BASED,
  NUMERICAL AND MULTI-STEP, and RANK BOOSTER CHALLENGE.
"""

from __future__ import annotations

import base64
from difflib import SequenceMatcher
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile
import time
from typing import Any, Callable

try:
    from pypdf import PdfReader  # type: ignore
except ImportError:  # pragma: no cover
    PdfReader = None


DEFAULT_DB_PATH = Path(__file__).resolve().parent / "exampoint_pyq.db"

REPETITION_CLASSES = (
    "Exact repeated",
    "Conceptually repeated",
    "Question pattern repetition",
    "Exact historical PYQ",
    "Modified historical PYQ",
    "Recurring question archetype",
    "Recurring concept",
    "Newly AI-generated question",
)

# Backwards-compatible alias map for any legacy records
_LEGACY_CLASS_MAP = {
    "Exact Repeated": "Exact repeated",
    "Exact": "Exact repeated",
    "Modified Wording": "Conceptually repeated",
    "Repeated Archetype": "Question pattern repetition",
    "Repeated Concept": "Conceptually repeated",
    "Formula Application": "Question pattern repetition",
    "New AI Practice": "Newly AI-generated question",
}

ALLOWED_MAIN_PAPER_CATEGORIES = ("main_board",)
NON_MAIN_PAPER_CATEGORIES = (
    "sample_paper",
    "compartment",
    "supplementary",
    "unofficial_coaching",
)


def detect_paper_category(filename: str = "", header_text: str = "", explicit_category: str = "") -> str:
    """
    Classify uploaded document strictly so sample papers, compartment papers,
    supplementary papers, and coaching material are EXCLUDED from main PYQ frequency counts.
    """
    exp = str(explicit_category or "").strip().lower()
    if exp in ("main_board", "sample_paper", "compartment", "supplementary", "unofficial_coaching"):
        return exp
    blob = f" {filename} {header_text[:1200]} ".lower()
    if re.search(r"(?:^|[\s_\-.])(?:sample[\s_\-]*question[\s_\-]*paper|sample[\s_\-]*paper|sqp|model[\s_\-]*paper|pre[\s_\-]*board|mock[\s_\-]*test)(?:$|[\s_\-.])", blob):
        return "sample_paper"
    if re.search(r"(?:^|[\s_\-.])(?:compartment|comptt)(?:$|[\s_\-.])", blob):
        return "compartment"
    if re.search(r"(?:^|[\s_\-.])(?:supplementary|suppl)(?:$|[\s_\-.])", blob):
        return "supplementary"
    if re.search(r"(?:^|[\s_\-.])(?:allen|aakash|akash|pw|physics[\s_\-]*wallah|resonance|fiitjee|byju|vedantu|coaching|tuition|practice[\s_\-]*sheet)(?:$|[\s_\-.])", blob):
        return "unofficial_coaching"
    return "main_board"


def derive_question_pattern_tag(question_text: str, question_type: str = "", has_diagram: bool = False) -> str:
    """Classify a question into Category C (Question Pattern Repetition) deterministically."""
    t = f"{question_type} {question_text}".lower()
    if "assertion" in t or ("assertion (a)" in t and "reason (r)" in t):
        return "Assertion-Reason"
    if "case study" in t or "case-based" in t or re.search(r"\(i\)[\s\S]*\(ii\)", t):
        return "Case-Based"
    if has_diagram or re.search(r"\b(?:figure|circuit diagram|ray diagram|graph shown|wheatstone|lcr)\b", t):
        return "Diagram / Circuit / Graph"
    if re.search(r"\b(?:derive|obtain an expression|deduce the formula|state and prove|gauss.?s law|biot.?savart|lens maker)\b", t):
        return "Derivation / Theorem"
    if re.search(r"\b(?:calculate|find the value|evaluate|determine the magnitude|how much|compute|numeric)\b", t) and re.search(r"\d", t):
        return "Numerical Application"
    return "Conceptual Reasoning"

DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
DEVANAGARI_WORD_RE = re.compile(r"[\u0900-\u097F]+")
LATIN_LETTER_RE = re.compile(r"[A-Za-z]")


def contains_hindi_text(text: str) -> bool:
    """Return True if text contains Devanagari Unicode script."""
    return bool(DEVANAGARI_RE.search(str(text or "")))


def _normalize_text(text: str) -> str:
    s = str(text or "").lower().strip()
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"[\"'`“”’]", "", s)
    return s


def compute_structural_signature(text: str) -> str:
    """Mask concrete numbers and single-letter identifiers to reveal mathematical/physical structure."""
    s = _normalize_text(text)
    s = re.sub(r"-?\d+(?:\.\d+)?", " # ", s)
    s = re.sub(r"\b[a-z]\b", " VAR ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def compute_fingerprint(text: str) -> str:
    norm = re.sub(r"[^a-z0-9]+", "", _normalize_text(text))
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:24]


def _token_set(text: str) -> set[str]:
    stop = {
        "the", "is", "are", "was", "were", "a", "an", "of", "in", "to", "for",
        "and", "or", "find", "show", "that", "if", "then", "let", "be", "given",
        "two", "one", "all", "such", "from", "with", "on", "at", "by", "as",
        "value", "evaluate", "prove", "determine", "calculate", "following",
    }
    toks = {t for t in re.findall(r"[a-z0-9]+", _normalize_text(text)) if len(t) > 1 and t not in stop}
    return toks


def jaccard_similarity(a: str, b: str) -> float:
    ta = _token_set(a)
    tb = _token_set(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(1, len(ta | tb))


def structural_similarity(a: str, b: str) -> float:
    sa = compute_structural_signature(a)
    sb = compute_structural_signature(b)
    if not sa or not sb:
        return 0.0
    return SequenceMatcher(None, sa[:500], sb[:500]).ratio()


def classify_repetition(
    candidate_text: str,
    candidate_chapter: str,
    candidate_topic: str,
    existing_rows: list[dict[str, Any]],
    *,
    is_historical_extract: bool = False,
) -> dict[str, Any]:
    """
    Compare a question against verified historical questions separating:
      A) Exact Repeated Questions (identical or nearly identical wording, tok_sim >= 0.88 / fingerprint)
      B) Conceptually Repeated Questions (same underlying concept/structure with different wording/numbers)
      C) Question Pattern Repetition (pattern tag match when neither exact nor same concept)
    Never merges Exact Repetition and Conceptual Repetition into one combined similarity!
    """
    c_fp = compute_fingerprint(candidate_text)
    c_sig = compute_structural_signature(candidate_text)
    c_pat = derive_question_pattern_tag(candidate_text)

    best_exact: dict[str, Any] | None = None
    best_exact_sim = 0.0
    best_concept: dict[str, Any] | None = None
    best_concept_sim = 0.0

    for row in existing_rows:
        r_text = str(row.get("questionText") or row.get("question_text") or "")
        if not r_text:
            continue
        r_fp = row.get("fingerprint") or compute_fingerprint(r_text)
        tok_sim = jaccard_similarity(candidate_text, r_text)
        str_sim = structural_similarity(candidate_text, r_text)

        # Tier A: Exact / nearly identical wording
        if c_fp == r_fp or tok_sim >= 0.88:
            sim_val = 1.0 if c_fp == r_fp else tok_sim
            if sim_val > best_exact_sim:
                best_exact_sim = sim_val
                best_exact = row
            continue

        # Tier B: Conceptual repetition (different wording/numbers, same concept/topic/structure)
        same_ch = bool(candidate_chapter and str(row.get("chapter") or "").lower() == candidate_chapter.lower())
        same_tp = bool(candidate_topic and str(row.get("topic") or "").lower() == candidate_topic.lower())
        concept_score = max(tok_sim, str_sim)
        if same_ch and same_tp:
            concept_score = max(concept_score, 0.72)
        if (str_sim >= 0.62 or tok_sim >= 0.56 or (same_ch and same_tp)) and concept_score > best_concept_sim:
            best_concept_sim = concept_score
            best_concept = row

    if best_exact is not None:
        return {
            "classification": "Exact repeated",
            "category": "exact_repeated",
            "similarity": round(best_exact_sim, 3),
            "exactClusterId": best_exact.get("exactClusterId") or best_exact.get("clusterId") or best_exact.get("cluster_id"),
            "conceptualClusterId": best_exact.get("conceptualClusterId") or best_exact.get("clusterId") or best_exact.get("cluster_id"),
            "patternTag": c_pat,
            "matchedId": best_exact.get("id"),
            "matchedClusterId": best_exact.get("exactClusterId") or best_exact.get("clusterId") or best_exact.get("cluster_id"),
            "matchedYear": best_exact.get("examYear") or best_exact.get("exam_year"),
            "matchedSet": best_exact.get("paperSetCode") or best_exact.get("paper_set_code") or "",
            "matchedSource": best_exact.get("sourcePdf") or best_exact.get("source_pdf") or "",
            "matchedQNo": best_exact.get("originalQNo") or best_exact.get("original_q_no") or "",
        }

    if best_concept is not None and best_concept_sim >= 0.56:
        return {
            "classification": "Conceptually repeated",
            "category": "conceptually_repeated",
            "similarity": round(best_concept_sim, 3),
            "exactClusterId": None,
            "conceptualClusterId": best_concept.get("conceptualClusterId") or best_concept.get("clusterId") or best_concept.get("cluster_id"),
            "patternTag": c_pat,
            "matchedId": best_concept.get("id"),
            "matchedClusterId": best_concept.get("conceptualClusterId") or best_concept.get("clusterId") or best_concept.get("cluster_id"),
            "matchedYear": best_concept.get("examYear") or best_concept.get("exam_year"),
            "matchedSet": best_concept.get("paperSetCode") or best_concept.get("paper_set_code") or "",
            "matchedSource": best_concept.get("sourcePdf") or best_concept.get("source_pdf") or "",
            "matchedQNo": best_concept.get("originalQNo") or best_concept.get("original_q_no") or "",
        }

    return {
        "classification": "Exact historical PYQ" if is_historical_extract else "Newly AI-generated question",
        "category": "pattern_repetition" if is_historical_extract else "ai_generated",
        "similarity": round(max(best_exact_sim, best_concept_sim), 3),
        "exactClusterId": None,
        "conceptualClusterId": f"con_{hashlib.sha256((candidate_chapter + ':' + candidate_topic + ':' + c_sig[:80]).lower().encode('utf-8')).hexdigest()[:12]}" if (candidate_chapter or candidate_topic) else None,
        "patternTag": c_pat,
        "matchedId": None,
        "matchedClusterId": None,
        "matchedYear": None,
        "matchedSet": "",
        "matchedSource": "",
        "matchedQNo": "",
    }


def _strip_isolated_devanagari_lines(text: str) -> tuple[str, int]:
    """
    Remove lines that are purely Devanagari Hindi lines while preserving all English,
    equations, option markers, and subparts untouched. Never translates Hindi!
    """
    lines = str(text or "").splitlines()
    kept: list[str] = []
    stripped_count = 0
    for ln in lines:
        s = ln.strip()
        if DEVANAGARI_RE.search(s) and not LATIN_LETTER_RE.search(s):
            stripped_count += 1
            continue
        kept.append(ln)
    return "\n".join(kept).strip(), stripped_count


def audit_bilingual_english_only(item: dict[str, Any]) -> dict[str, Any]:
    """
    Enforce the English-Only requirement on an extracted historical question without
    ever translating or guessing missing text:
    - Removes pure isolated Hindi lines only when English wording is intact.
    - Flags `needsManualReview=True` and `verificationStatus='flagged_uncertain'` if any
      inline Devanagari remains, if English text is missing/unreadable, or if confidence < 0.72.
    """
    q_raw = str(item.get("questionText") or item.get("question_text") or "").strip()
    opts_raw = item.get("options") or []
    ans_raw = str(item.get("verifiedAnswer") or item.get("correctAnswer") or "").strip()
    sol_raw = str(item.get("solutionText") or item.get("stepByStepSolution") or "").strip()

    stripped_lines = 0
    q_clean, c1 = _strip_isolated_devanagari_lines(q_raw)
    stripped_lines += c1

    clean_opts: list[str] = []
    for o in opts_raw:
        oc, co = _strip_isolated_devanagari_lines(str(o))
        stripped_lines += co
        if oc:
            clean_opts.append(oc)

    ans_clean, ca = _strip_isolated_devanagari_lines(ans_raw)
    sol_clean, cs = _strip_isolated_devanagari_lines(sol_raw)
    stripped_lines += ca + cs

    reasons: list[str] = []
    if item.get("englishMissingOrUnreadable"):
        reasons.append("Original English text flagged missing or unreadable by extractor — manual review required.")

    mixed_hindi_fields = []
    if contains_hindi_text(q_clean):
        mixed_hindi_fields.append("questionText")
    if any(contains_hindi_text(o) for o in clean_opts):
        mixed_hindi_fields.append("options")
    if contains_hindi_text(ans_clean) or contains_hindi_text(sol_clean):
        mixed_hindi_fields.append("answer/solution")
    if mixed_hindi_fields:
        reasons.append(
            f"Devanagari Hindi characters remain inline inside {', '.join(mixed_hindi_fields)} — never guessed/translated; requires manual cleanup."
        )

    ascii_letters = len(LATIN_LETTER_RE.findall(q_clean))
    if ascii_letters < 8:
        reasons.append("Insufficient readable English text extracted (<8 Latin letters) — flagged for manual review.")

    try:
        conf = float(item.get("extractionConfidence") if item.get("extractionConfidence") is not None else 0.9)
    except (TypeError, ValueError):
        conf = 0.65
    conf = max(0.0, min(1.0, conf))
    if conf < 0.72:
        reasons.append(f"Low extraction confidence ({conf:.2f}) — flagged for manual verification.")

    if item.get("flagReason"):
        reasons.append(str(item["flagReason"]).strip())

    needs_review = bool(reasons)
    status = "flagged_uncertain" if needs_review else str(item.get("verificationStatus") or "pending_review")
    if status not in ("pending_review", "verified", "flagged_uncertain", "rejected"):
        status = "flagged_uncertain" if needs_review else "pending_review"

    enriched = dict(item)
    enriched["questionText"] = q_clean
    enriched["options"] = clean_opts
    enriched["verifiedAnswer"] = ans_clean
    enriched["solutionText"] = sol_clean
    enriched["extractionConfidence"] = round(conf, 3)
    enriched["hindiLinesStripped"] = stripped_lines + int(item.get("hindiCounterpartsExcluded") or 0)
    enriched["containsRemainingHindi"] = bool(mixed_hindi_fields)
    enriched["needsManualReview"] = needs_review
    enriched["verificationStatus"] = status
    enriched["reviewReason"] = " | ".join(dict.fromkeys(reasons))
    return enriched


def _is_predominantly_hindi_line(s: str) -> bool:
    """True when line contains Devanagari script and no real English multi-letter prose (only single-letter math symbols allowed)."""
    dev_chars = len(DEVANAGARI_RE.findall(s))
    if dev_chars == 0:
        return False
    eng_words = [w for w in re.findall(r"[A-Za-z]{2,}", s) if w.lower() not in ("sin", "cos", "tan", "sec", "csc", "cot", "log", "det", "lim", "cm", "mm", "kg")]
    return dev_chars >= 2 and len(eng_words) == 0


def fallback_extract_bilingual_page_text(page_text: str, page_ref: str) -> list[dict[str, Any]]:
    """
    Deterministic regex fallback when an LLM extraction callback is not passed (e.g. offline/unit tests).
    Detects Hindi vs English lines cleanly regardless of order, retains original English question blocks verbatim,
    and flags items where English is missing/unreadable or mixed inline with Devanagari.
    """
    raw_lines = [ln.rstrip() for ln in str(page_text or "").splitlines()]
    items: list[dict[str, Any]] = []
    q_start_re = re.compile(r"^\s*(?:Q\.?\s*(\d+)\.?|(\d+)\.)\s+(.*)$", re.IGNORECASE)

    current_q: dict[str, Any] | None = None
    hindi_skipped = 0
    pending_hindi_qnos: dict[str, int] = {}
    emitted_qnos: set[str] = set()

    def _flush():
        nonlocal current_q
        if current_q is not None:
            txt = "\n".join(current_q["lines"]).strip()
            if txt:
                qno_lbl = current_q["qno"]
                emitted_qnos.add(qno_lbl)
                h_cnt = current_q["hindi_count"] + pending_hindi_qnos.pop(qno_lbl, 0)
                missing_eng = not bool(LATIN_LETTER_RE.search(txt))
                raw_item = {
                    "originalQNo": qno_lbl,
                    "questionText": txt if txt else "[ENGLISH TEXT MISSING — ONLY HINDI DETECTED ON PAGE]",
                    "marks": current_q["marks"],
                    "questionType": "MCQ" if current_q["options"] or re.search(r"\([A-Da-d]\)|\b[a-d]\)", txt) else "Subjective",
                    "options": current_q["options"],
                    "pageRef": page_ref,
                    "extractionConfidence": 0.35 if missing_eng else 0.92,
                    "englishMissingOrUnreadable": missing_eng,
                    "hindiCounterpartsExcluded": h_cnt,
                }
                items.append(audit_bilingual_english_only(raw_item))
            current_q = None

    for ln in raw_lines:
        s = ln.strip()
        if not s:
            continue
        has_dev = contains_hindi_text(s)
        is_hindi = _is_predominantly_hindi_line(s)
        m = q_start_re.match(s)

        if is_hindi:
            _flush()
            hindi_skipped += 1
            if m:
                qno_lbl = f"Q{m.group(1) or m.group(2) or '?'}"
                pending_hindi_qnos[qno_lbl] = pending_hindi_qnos.get(qno_lbl, 0) + 1
            elif items:
                items[-1]["hindiLinesStripped"] = int(items[-1].get("hindiLinesStripped") or 0) + 1
            continue

        if m:
            _flush()
            qno = m.group(1) or m.group(2) or ""
            body = m.group(3).strip()
            m_marks = re.search(r"\[(\d+)\s*(?:M|Marks?)?\]|\((\d+)\s*Marks?\)", s, re.IGNORECASE)
            marks_val = float(m_marks.group(1) or m_marks.group(2)) if m_marks else 1.0
            current_q = {
                "qno": f"Q{qno}",
                "lines": [body],
                "options": [],
                "marks": marks_val,
                "hindi_count": 0,
            }
        elif current_q is not None:
            m_opt = re.match(r"^\(?([A-Da-d])\)\s+(.+)$", s)
            if m_opt:
                current_q["options"].append(f"({m_opt.group(1).upper()}) {m_opt.group(2).strip()}")
            else:
                current_q["lines"].append(s)
        elif has_dev:
            # Mixed Hindi+English line outside a clean English Q header -> flag cleanly
            current_q = {
                "qno": "",
                "lines": [s],
                "options": [],
                "marks": 1.0,
                "hindi_count": 1,
            }

    _flush()

    # Emit flagged manual-review stubs for any Hindi Q# whose English version was missing from the page
    for orphan_qno, h_cnt in pending_hindi_qnos.items():
        if orphan_qno not in emitted_qnos:
            items.append(
                audit_bilingual_english_only(
                    {
                        "originalQNo": orphan_qno,
                        "questionText": "[ENGLISH TEXT MISSING — HINDI VERSION DETECTED ON PAGE]",
                        "pageRef": page_ref,
                        "extractionConfidence": 0.15,
                        "englishMissingOrUnreadable": True,
                        "hindiCounterpartsExcluded": h_cnt,
                    }
                )
            )
        else:
            for it in items:
                if it.get("originalQNo") == orphan_qno:
                    it["hindiLinesStripped"] = int(it.get("hindiLinesStripped") or 0) + h_cnt

    if not items and hindi_skipped > 0:
        items.append(
            audit_bilingual_english_only(
                {
                    "originalQNo": "?",
                    "questionText": "[NO ENGLISH VERSION FOUND ON THIS PAGE]",
                    "pageRef": page_ref,
                    "extractionConfidence": 0.1,
                    "englishMissingOrUnreadable": True,
                    "hindiCounterpartsExcluded": hindi_skipped,
                }
            )
        )
    return items


class PyqBank:
    """Centralized SQLite-backed Verified Historical Question Bank with schema migration."""

    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 30000")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    board TEXT NOT NULL,
                    exam_name TEXT NOT NULL,
                    level_class TEXT DEFAULT '',
                    subject TEXT NOT NULL,
                    chapter TEXT DEFAULT '',
                    topic TEXT DEFAULT '',
                    subtopic TEXT DEFAULT '',
                    exam_year INTEGER,
                    academic_session TEXT DEFAULT '',
                    paper_set_code TEXT DEFAULT '',
                    original_q_no TEXT DEFAULT '',
                    question_text TEXT NOT NULL,
                    marks REAL DEFAULT 1,
                    question_type TEXT DEFAULT 'Subjective',
                    difficulty TEXT DEFAULT 'Medium',
                    source_pdf TEXT DEFAULT '',
                    page_ref TEXT DEFAULT '',
                    verified_answer TEXT DEFAULT '',
                    solution_text TEXT DEFAULT '',
                    options_json TEXT DEFAULT '[]',
                    extraction_confidence REAL DEFAULT 1.0,
                    verification_status TEXT DEFAULT 'pending_review',
                    needs_manual_review INTEGER DEFAULT 0,
                    review_reason TEXT DEFAULT '',
                    has_diagram_or_table INTEGER DEFAULT 0,
                    diagram_image TEXT DEFAULT '',
                    svg_diagram TEXT DEFAULT '',
                    diagram_spec_json TEXT DEFAULT '',
                    diagram_description TEXT DEFAULT '',
                    language_audit TEXT DEFAULT 'english_only',
                    fingerprint TEXT NOT NULL,
                    archetype_sig TEXT NOT NULL,
                    cluster_id TEXT NOT NULL,
                    exact_cluster_id TEXT DEFAULT '',
                    conceptual_cluster_id TEXT DEFAULT '',
                    pattern_tag TEXT DEFAULT '',
                    paper_category TEXT DEFAULT 'main_board',
                    archive_pdf_path TEXT DEFAULT '',
                    file_sha256 TEXT DEFAULT '',
                    repetition_kind TEXT DEFAULT 'Exact historical PYQ',
                    source_kind TEXT NOT NULL DEFAULT 'verified_pyq',
                    created_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_pyq_exam_sub ON questions(exam_name, subject);
                CREATE INDEX IF NOT EXISTS idx_pyq_year ON questions(exam_year);
                CREATE INDEX IF NOT EXISTS idx_pyq_cluster ON questions(cluster_id);
                CREATE INDEX IF NOT EXISTS idx_pyq_fp ON questions(fingerprint);

                CREATE TABLE IF NOT EXISTS ingest_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_pdf TEXT NOT NULL,
                    board TEXT DEFAULT '',
                    exam_name TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    exam_year INTEGER,
                    paper_set_code TEXT DEFAULT '',
                    paper_category TEXT DEFAULT 'main_board',
                    archive_pdf_path TEXT DEFAULT '',
                    file_sha256 TEXT DEFAULT '',
                    total_pages INTEGER DEFAULT 1,
                    extracted_count INTEGER DEFAULT 0,
                    ocr_used INTEGER DEFAULT 0,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS extraction_jobs (
                    job_id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    file_sha256 TEXT NOT NULL,
                    archive_pdf_path TEXT DEFAULT '',
                    board TEXT DEFAULT '',
                    exam_name TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    exam_year INTEGER,
                    academic_session TEXT DEFAULT '',
                    paper_set_code TEXT DEFAULT '',
                    paper_category TEXT DEFAULT 'main_board',
                    total_pages INTEGER NOT NULL,
                    batch_size INTEGER DEFAULT 4,
                    batches_completed INTEGER DEFAULT 0,
                    total_batches INTEGER DEFAULT 1,
                    status TEXT DEFAULT 'running',
                    last_error TEXT DEFAULT '',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS extraction_pages (
                    job_id TEXT NOT NULL,
                    page_number INTEGER NOT NULL,
                    status TEXT DEFAULT 'pending',
                    is_scanned INTEGER DEFAULT 0,
                    char_count INTEGER DEFAULT 0,
                    extracted_count INTEGER DEFAULT 0,
                    ocr_confidence REAL DEFAULT 0.0,
                    reason TEXT DEFAULT '',
                    error_message TEXT DEFAULT '',
                    batch_id TEXT DEFAULT '',
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (job_id, page_number)
                );
                CREATE INDEX IF NOT EXISTS idx_ext_pages_status ON extraction_pages(job_id, status);
                """
            )
            # Safe non-destructive migration for pre-existing DBs
            existing_cols = {
                row["name"] for row in conn.execute("PRAGMA table_info(questions)").fetchall()
            }
            migrations = [
                ("academic_session", "TEXT DEFAULT ''"),
                ("original_q_no", "TEXT DEFAULT ''"),
                ("extraction_confidence", "REAL DEFAULT 1.0"),
                ("verification_status", "TEXT DEFAULT 'pending_review'"),
                ("needs_manual_review", "INTEGER DEFAULT 0"),
                ("review_reason", "TEXT DEFAULT ''"),
                ("has_diagram_or_table", "INTEGER DEFAULT 0"),
                ("diagram_image", "TEXT DEFAULT ''"),
                ("svg_diagram", "TEXT DEFAULT ''"),
                ("diagram_spec_json", "TEXT DEFAULT ''"),
                ("diagram_description", "TEXT DEFAULT ''"),
                ("language_audit", "TEXT DEFAULT 'english_only'"),
                ("exact_cluster_id", "TEXT DEFAULT ''"),
                ("conceptual_cluster_id", "TEXT DEFAULT ''"),
                ("pattern_tag", "TEXT DEFAULT ''"),
                ("paper_category", "TEXT DEFAULT 'main_board'"),
                ("archive_pdf_path", "TEXT DEFAULT ''"),
                ("file_sha256", "TEXT DEFAULT ''"),
            ]
            for col_name, col_def in migrations:
                if col_name not in existing_cols:
                    conn.execute(f"ALTER TABLE questions ADD COLUMN {col_name} {col_def}")
            job_cols = {
                row["name"] for row in conn.execute("PRAGMA table_info(ingest_jobs)").fetchall()
            }
            for col_name, col_def in (
                ("paper_category", "TEXT DEFAULT 'main_board'"),
                ("archive_pdf_path", "TEXT DEFAULT ''"),
                ("file_sha256", "TEXT DEFAULT ''"),
            ):
                if col_name not in job_cols:
                    conn.execute(f"ALTER TABLE ingest_jobs ADD COLUMN {col_name} {col_def}")

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        rep_raw = row["repetition_kind"] or "Exact historical PYQ"
        rep_norm = _LEGACY_CLASS_MAP.get(rep_raw, rep_raw)
        return {
            "id": row["id"],
            "board": row["board"],
            "examName": row["exam_name"],
            "levelClass": row["level_class"],
            "subject": row["subject"],
            "chapter": row["chapter"],
            "topic": row["topic"],
            "subtopic": row["subtopic"],
            "examYear": row["exam_year"],
            "academicSession": row["academic_session"] or "",
            "paperSetCode": row["paper_set_code"],
            "originalQNo": row["original_q_no"] or "",
            "questionText": row["question_text"],
            "marks": row["marks"],
            "questionType": row["question_type"],
            "difficulty": row["difficulty"],
            "sourcePdf": row["source_pdf"],
            "pageRef": row["page_ref"],
            "verifiedAnswer": row["verified_answer"],
            "solutionText": row["solution_text"],
            "options": json.loads(row["options_json"] or "[]"),
            "extractionConfidence": row["extraction_confidence"] if row["extraction_confidence"] is not None else 1.0,
            "verificationStatus": row["verification_status"] or "pending_review",
            "needsManualReview": bool(row["needs_manual_review"]),
            "reviewReason": row["review_reason"] or "",
            "hasDiagramOrTable": bool(row["has_diagram_or_table"]),
            "diagramImage": row["diagram_image"] or "",
            "svgDiagram": row["svg_diagram"] or "",
            "diagramSpec": json.loads(row["diagram_spec_json"]) if row["diagram_spec_json"] else None,
            "diagramDescription": row["diagram_description"] or "",
            "languageAudit": row["language_audit"] or "english_only",
            "fingerprint": row["fingerprint"],
            "archetypeSig": row["archetype_sig"],
            "clusterId": row["cluster_id"],
            "exactClusterId": row["exact_cluster_id"] or row["cluster_id"],
            "conceptualClusterId": row["conceptual_cluster_id"] or row["cluster_id"],
            "patternTag": row["pattern_tag"] or derive_question_pattern_tag(row["question_text"], row["question_type"], bool(row["has_diagram_or_table"])),
            "paperCategory": row["paper_category"] or "main_board",
            "archivePdfPath": row["archive_pdf_path"] or "",
            "fileSha256": row["file_sha256"] or "",
            "repetitionKind": rep_norm,
            "sourceKind": row["source_kind"],
            "createdAt": row["created_at"],
        }

    def inspect_pdf_pages(self, raw_bytes: bytes) -> dict[str, Any]:
        """Dynamically inspect every PDF page (zero hardcoded page limit) for exact count and text/scanned type."""
        if not raw_bytes:
            return {"totalPages": 0, "pages": [], "readerMode": "empty"}
        pages_meta: list[dict[str, Any]] = []
        if PdfReader is not None:
            try:
                reader = PdfReader(io.BytesIO(raw_bytes))
                total = len(reader.pages)
                for idx in range(total):
                    try:
                        txt = (reader.pages[idx].extract_text() or "").strip()
                    except Exception:
                        txt = ""
                    char_cnt = len(txt)
                    pages_meta.append(
                        {
                            "pageNumber": idx + 1,
                            "charCount": char_cnt,
                            "isScanned": char_cnt < 80,
                            "text": txt,
                        }
                    )
                return {"totalPages": total, "pages": pages_meta, "readerMode": "pypdf"}
            except Exception:
                pass
        # Fallback to native macOS PDFKit helper when pypdf cannot parse corrupted xref trailers
        n_native = count_pdf_pages_native(raw_bytes)
        if n_native > 0:
            for p_num in range(1, n_native + 1):
                pages_meta.append({"pageNumber": p_num, "charCount": 0, "isScanned": True, "text": ""})
            return {"totalPages": n_native, "pages": pages_meta, "readerMode": "native_pdfkit"}
        return {"totalPages": 0, "pages": [], "readerMode": "unreadable"}

    @staticmethod
    def build_adaptive_batches(page_metas: list[dict[str, Any]], batch_size: int = 4) -> list[list[int]]:
        """Group pending/failed pages into adaptive batches (3-5 text pages, smaller 2-3 chunks for scanned/OCR pages)."""
        base_bs = max(1, min(int(batch_size or 4), 8))
        batches: list[list[int]] = []
        current: list[int] = []
        current_limit = base_bs
        for meta in page_metas:
            p_num = int(meta["pageNumber"])
            is_scan = bool(meta.get("isScanned"))
            page_limit = min(base_bs, 3) if is_scan else base_bs
            if not current:
                current = [p_num]
                current_limit = page_limit
            elif len(current) >= min(current_limit, page_limit) or (bool(meta.get("isScanned")) != bool(page_metas[0].get("isScanned")) and len(current) >= page_limit):
                batches.append(current)
                current = [p_num]
                current_limit = page_limit
            else:
                current.append(p_num)
        if current:
            batches.append(current)
        return batches

    def start_or_resume_extraction_job(
        self,
        *,
        filename: str,
        raw_bytes: bytes | None = None,
        plain_text: str = "",
        mime_type: str = "",
        board: str,
        exam_name: str,
        subject: str,
        exam_year: int | None = None,
        academic_session: str = "",
        paper_set_code: str = "",
        paper_category: str = "",
        batch_size: int = 4,
        resume: bool = True,
        client_total_pages: int | None = None,
        skip_if_completed: bool = False,
    ) -> dict[str, Any]:
        """Create or resume a checkpointed SQLite extraction job covering every page dynamically."""
        now = time.time()
        eff_cat = detect_paper_category(filename, plain_text, paper_category)
        raw_for_hash = raw_bytes if raw_bytes else plain_text.encode("utf-8", errors="ignore")
        sha_full = hashlib.sha256(raw_for_hash).hexdigest()

        if skip_if_completed:
            with self._connect() as conn:
                done_job = conn.execute(
                    """
                    SELECT job_id, filename FROM extraction_jobs
                    WHERE file_sha256 = ? AND LOWER(exam_name) = ? AND LOWER(subject) = ? AND status = 'completed'
                    ORDER BY updated_at DESC LIMIT 1
                    """,
                    (sha_full, exam_name.lower(), subject.lower()),
                ).fetchone()
                if done_job:
                    q_cnt = conn.execute(
                        "SELECT COUNT(*) AS cnt FROM questions WHERE (file_sha256 = ? OR source_pdf = ?) AND LOWER(exam_name) = ? AND LOWER(subject) = ?",
                        (sha_full, str(done_job["filename"] or filename), exam_name.lower(), subject.lower()),
                    ).fetchone()
                    if q_cnt and int(q_cnt["cnt"]) > 0:
                        done_status = self.get_extraction_job_status(done_job["job_id"])
                        return {**done_status, "resumed": True, "alreadyCompleted": True, "batches": [], "pageMetadata": []}

        arch_path, _ = self.archive_source_document(filename, raw_bytes)

        insp = self.inspect_pdf_pages(raw_bytes) if (raw_bytes and (filename.lower().endswith(".pdf") or mime_type == "application/pdf")) else {"totalPages": 0, "pages": []}
        total_pages = int(insp["totalPages"] or client_total_pages or 1)
        pages_meta = insp["pages"] or [
            {"pageNumber": p, "charCount": len(plain_text) if p == 1 and plain_text else 0, "isScanned": not bool(plain_text and p == 1)}
            for p in range(1, total_pages + 1)
        ]

        with self._connect() as conn:
            existing_job = None
            if resume:
                existing_job = conn.execute(
                    """
                    SELECT * FROM extraction_jobs
                    WHERE file_sha256 = ? AND LOWER(exam_name) = ? AND LOWER(subject) = ? AND status != 'completed'
                    ORDER BY updated_at DESC LIMIT 1
                    """,
                    (sha_full, exam_name.lower(), subject.lower()),
                ).fetchone()

            if existing_job:
                job_id = existing_job["job_id"]
                conn.execute(
                    "UPDATE extraction_jobs SET status = 'running', updated_at = ?, archive_pdf_path = COALESCE(NULLIF(archive_pdf_path, ''), ?) WHERE job_id = ?",
                    (now, arch_path, job_id),
                )
                # Recover any crashed 'processing' pages back to 'pending' so resume never leaves stuck pages
                conn.execute(
                    "UPDATE extraction_pages SET status = 'pending', updated_at = ? WHERE job_id = ? AND status = 'processing'",
                    (now, job_id),
                )
            else:
                job_id = f"job_{sha_full[:10]}_{int(now * 1000)}"
                tmp_batches = self.build_adaptive_batches(pages_meta, batch_size=batch_size)
                conn.execute(
                    """
                    INSERT INTO extraction_jobs (
                        job_id, filename, file_sha256, archive_pdf_path, board, exam_name, subject,
                        exam_year, academic_session, paper_set_code, paper_category,
                        total_pages, batch_size, batches_completed, total_batches, status, last_error, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 'running', '', ?, ?)
                    """,
                    (
                        job_id,
                        filename or "Uploaded_PYQ.pdf",
                        sha_full,
                        arch_path,
                        board,
                        exam_name,
                        subject,
                        exam_year,
                        academic_session,
                        paper_set_code,
                        eff_cat,
                        total_pages,
                        max(1, min(int(batch_size or 4), 8)),
                        len(tmp_batches),
                        now,
                        now,
                    ),
                )
                for pm in pages_meta:
                    conn.execute(
                        """
                        INSERT INTO extraction_pages (job_id, page_number, status, is_scanned, char_count, extracted_count, ocr_confidence, reason, error_message, batch_id, updated_at)
                        VALUES (?, ?, 'pending', ?, ?, 0, 0.0, '', '', '', ?)
                        """,
                        (job_id, int(pm["pageNumber"]), 1 if pm.get("isScanned") else 0, int(pm.get("charCount") or 0), now),
                    )

        status_info = self.get_extraction_job_status(job_id)
        remaining_nums = set(status_info["pendingPageNumbers"] + status_info["failedPageNumbers"])
        rem_metas = [pm for pm in pages_meta if int(pm["pageNumber"]) in remaining_nums]
        batches = self.build_adaptive_batches(rem_metas, batch_size=batch_size)
        return {
            **status_info,
            "resumed": bool(existing_job),
            "batches": batches,
            "pageMetadata": [{"pageNumber": pm["pageNumber"], "charCount": pm["charCount"], "isScanned": pm["isScanned"]} for pm in pages_meta],
        }

    def get_extraction_job_status(self, job_id: str) -> dict[str, Any]:
        """Compute exact verified page-level coverage; never reports 100% if any page is failed/pending/needs_review."""
        with self._connect() as conn:
            job = conn.execute("SELECT * FROM extraction_jobs WHERE job_id = ?", (job_id,)).fetchone()
            if not job:
                raise ValueError(f"Extraction job '{job_id}' not found.")
            rows = conn.execute(
                "SELECT * FROM extraction_pages WHERE job_id = ? ORDER BY page_number ASC",
                (job_id,),
            ).fetchall()

        total_pages = int(job["total_pages"] or len(rows))
        page_map = {int(r["page_number"]): r for r in rows}
        completed_pages = 0
        pending_pages: list[int] = []
        failed_pages: list[int] = []
        needs_review_pages: list[int] = []
        processing_pages: list[int] = []
        missing_pages: list[int] = []
        total_q = 0
        page_statuses: list[dict[str, Any]] = []

        for p_num in range(1, total_pages + 1):
            r = page_map.get(p_num)
            if r is None:
                missing_pages.append(p_num)
                pending_pages.append(p_num)
                page_statuses.append({"pageNumber": p_num, "status": "pending", "reason": "Missing page record"})
                continue
            st = str(r["status"] or "pending")
            total_q += int(r["extracted_count"] or 0)
            if st == "completed":
                completed_pages += 1
            elif st == "failed":
                failed_pages.append(p_num)
            elif st == "needs_review":
                needs_review_pages.append(p_num)
            elif st == "processing":
                processing_pages.append(p_num)
            else:
                pending_pages.append(p_num)
            page_statuses.append(
                {
                    "pageNumber": p_num,
                    "status": st,
                    "isScanned": bool(r["is_scanned"]),
                    "charCount": int(r["char_count"] or 0),
                    "extractedCount": int(r["extracted_count"] or 0),
                    "ocrConfidence": float(r["ocr_confidence"] or 0.0),
                    "reason": r["reason"] or "",
                    "errorMessage": r["error_message"] or "",
                    "batchId": r["batch_id"] or "",
                }
            )

        incomplete_total = len(pending_pages) + len(failed_pages) + len(needs_review_pages) + len(processing_pages)
        raw_pct = round((completed_pages / max(1, total_pages)) * 100.0, 1)
        # Never report 100% clean coverage if any page is failed, pending, processing, or needs_review
        if incomplete_total > 0 and raw_pct >= 100.0:
            raw_pct = 99.9

        processed_accounted = completed_pages + len(needs_review_pages) + len(failed_pages)
        return {
            "job": {
                "jobId": job["job_id"],
                "filename": job["filename"],
                "examName": job["exam_name"],
                "subject": job["subject"],
                "examYear": job["exam_year"],
                "paperSetCode": job["paper_set_code"],
                "paperCategory": job["paper_category"],
                "archivePdfPath": job["archive_pdf_path"],
                "totalPages": total_pages,
                "batchSize": int(job["batch_size"] or 4),
                "batchesCompleted": int(job["batches_completed"] or 0),
                "totalBatches": int(job["total_batches"] or 1),
                "status": job["status"],
                "lastError": job["last_error"] or "",
            },
            "coverage": {
                "totalPages": total_pages,
                "completedPages": completed_pages,
                "pendingPages": len(pending_pages),
                "failedPages": len(failed_pages),
                "needsReviewPages": len(needs_review_pages),
                "processingPages": len(processing_pages),
                "missingPages": missing_pages,
                "questionsExtracted": total_q,
                "coveragePercent": raw_pct,
                "processedAccountedPercent": round((processed_accounted / max(1, total_pages)) * 100.0, 1),
                "allPagesClean": incomplete_total == 0 and len(missing_pages) == 0,
            },
            "pendingPageNumbers": pending_pages,
            "failedPageNumbers": failed_pages,
            "needsReviewPageNumbers": needs_review_pages,
            "pageStatuses": page_statuses,
        }

    def list_extraction_jobs(self, *, exam_name: str = "", subject: str = "", limit: int = 12) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if exam_name:
            clauses.append("LOWER(exam_name) LIKE ?")
            params.append(f"%{exam_name.lower()}%")
        if subject:
            clauses.append("LOWER(subject) LIKE ?")
            params.append(f"%{subject.lower()}%")
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT job_id FROM extraction_jobs {where_sql} ORDER BY updated_at DESC LIMIT ?",
                [*params, max(1, min(limit, 50))],
            ).fetchall()
        out = []
        for r in rows:
            try:
                out.append(self.get_extraction_job_status(r["job_id"]))
            except Exception:
                pass
        return out

    def process_extraction_batch(
        self,
        *,
        job_id: str,
        page_numbers: list[int],
        batch_id: str = "",
        rendered_pages: dict[int, bytes] | None = None,
        plain_text: str = "",
        approve_clean: bool = False,
        llm_batch_fn: Callable[[list[dict[str, Any]]], dict[str, Any]] | None = None,
        llm_page_fn: Callable[[str, bytes | None, str, str, int], dict[str, Any] | list[dict[str, Any]]] | None = None,
    ) -> dict[str, Any]:
        """
        Process one page batch reliably with:
        - text vs scanned OCR dispatch
        - response completeness + truncation checking
        - recursive binary batch-splitting when truncated/incomplete
        - immediate SQLite checkpoint + duplicate-safe question commits.
        """
        status_snapshot = self.get_extraction_job_status(job_id)
        job = status_snapshot["job"]
        total_pages = int(job["totalPages"])
        req_pages = sorted({int(p) for p in page_numbers if 1 <= int(p) <= total_pages})
        if not req_pages:
            return status_snapshot

        bid = batch_id or f"b_{req_pages[0]}_{req_pages[-1]}"
        rendered_pages = dict(rendered_pages or {})

        raw_bytes: bytes | None = None
        if job.get("archivePdfPath"):
            arch_file = self.db_path.parent / str(job["archivePdfPath"])
            if arch_file.exists():
                raw_bytes = arch_file.read_bytes()

        reader = None
        if raw_bytes and PdfReader is not None:
            try:
                reader = PdfReader(io.BytesIO(raw_bytes))
            except Exception:
                reader = None

        now = time.time()
        with self._connect() as conn:
            for p_num in req_pages:
                conn.execute(
                    "UPDATE extraction_pages SET status = 'processing', batch_id = ?, updated_at = ? WHERE job_id = ? AND page_number = ?",
                    (bid, now, job_id, p_num),
                )

        def _read_page_text(p_num: int) -> str:
            if plain_text and p_num == 1:
                return plain_text.strip()
            if reader is not None and 1 <= p_num <= len(reader.pages):
                try:
                    return (reader.pages[p_num - 1].extract_text() or "").strip()
                except Exception:
                    return ""
            return ""

        def _attach_page_crops(items_list: list[dict[str, Any]], p_img_bytes: bytes | None) -> list[dict[str, Any]]:
            if not p_img_bytes:
                return items_list
            for it in items_list:
                bbox = it.get("diagramBBox")
                if bbox and not it.get("diagramImage"):
                    cropped = crop_png_normalized(p_img_bytes, bbox)
                    if cropped:
                        it["diagramImage"] = f"data:image/png;base64,{base64.b64encode(cropped).decode('ascii')}"
                        it["hasDiagramOrTable"] = True
            return items_list

        def _normalize_batch_result(res_obj: Any, expected_pages: list[int]) -> tuple[dict[int, list[dict[str, Any]]], dict[int, str], bool]:
            """Validate response completeness; return (questions_by_page, status_reasons_by_page, is_complete)."""
            if isinstance(res_obj, list):
                res_obj = {"questions": res_obj, "pageStatuses": [], "truncated": False}
            if not isinstance(res_obj, dict) or res_obj.get("truncated"):
                return {}, {}, False

            q_by_page: dict[int, list[dict[str, Any]]] = {p: [] for p in expected_pages}
            reason_by_page: dict[int, str] = {}

            raw_ps = res_obj.get("pageStatuses")
            if isinstance(raw_ps, list):
                for ps in raw_ps:
                    if isinstance(ps, dict) and ps.get("pageNumber") is not None:
                        try:
                            pn = int(ps["pageNumber"])
                            if pn in q_by_page and ps.get("reason"):
                                reason_by_page[pn] = str(ps["reason"]).strip()
                        except (TypeError, ValueError):
                            pass

            pages_arr = res_obj.get("pages")
            if isinstance(pages_arr, list) and pages_arr:
                for pg in pages_arr:
                    if not isinstance(pg, dict) or pg.get("pageNumber") is None:
                        continue
                    try:
                        pn = int(pg["pageNumber"])
                    except (TypeError, ValueError):
                        continue
                    if pn not in q_by_page:
                        continue
                    if pg.get("noQuestionsReason"):
                        reason_by_page[pn] = str(pg["noQuestionsReason"]).strip()
                    for q in (pg.get("questions") or []):
                        if isinstance(q, dict):
                            q_by_page[pn].append({**q, "pageNumber": pn, "pageRef": q.get("pageRef") or f"Page {pn}"})
                    if not q_by_page[pn] and pn not in reason_by_page:
                        reason_by_page[pn] = "Processed page (0 questions detected)"

            raw_qs = res_obj.get("questions")
            if isinstance(raw_qs, list):
                for q in raw_qs:
                    if not isinstance(q, dict):
                        continue
                    pn = q.get("pageNumber")
                    if pn is None and q.get("pageRef"):
                        m_p = re.search(r"(\d+)", str(q["pageRef"]))
                        if m_p:
                            pn = int(m_p.group(1))
                    if pn is None and len(expected_pages) == 1:
                        pn = expected_pages[0]
                    try:
                        pn_int = int(pn) if pn is not None else None
                    except (TypeError, ValueError):
                        pn_int = None
                    if pn_int in q_by_page:
                        q_by_page[pn_int].append({**q, "pageNumber": pn_int, "pageRef": q.get("pageRef") or f"Page {pn_int}"})

            # Strict completeness: if multi-page batch omitted a page (neither questions nor explicit pageStatus reason), reject batch as incomplete so it splits!
            if len(expected_pages) > 1:
                for p in expected_pages:
                    if not q_by_page[p] and p not in reason_by_page:
                        return q_by_page, reason_by_page, False
            return q_by_page, reason_by_page, True

        batch_questions: list[dict[str, Any]] = []
        page_outcomes: dict[int, dict[str, Any]] = {}

        def _execute_subbatch(sub_pages: list[int]) -> None:
            page_inputs = []
            has_scanned_in_sub = False
            for p_num in sub_pages:
                txt = _read_page_text(p_num)
                png = rendered_pages.get(p_num) or (render_pdf_page_png(raw_bytes, p_num, dpi=220) if raw_bytes else None)
                is_scan = len(txt) < 80
                if is_scan:
                    has_scanned_in_sub = True
                page_inputs.append({"pageNumber": p_num, "pageRef": f"Page {p_num}", "text": txt, "imageBytes": png, "isScanned": is_scan})

            last_err = ""
            parsed_q_map: dict[int, list[dict[str, Any]]] | None = None
            parsed_reasons: dict[int, str] = {}

            # Single-page vision mode OR multi-page batch call with bounded retries + split on truncation
            max_tries = 2
            for attempt in range(max_tries):
                try:
                    if len(sub_pages) == 1 and llm_page_fn is not None and (page_inputs[0]["isScanned"] or page_inputs[0]["imageBytes"] is not None):
                        p0 = page_inputs[0]
                        raw_res = llm_page_fn(p0["text"], p0["imageBytes"], "image/png", p0["pageRef"], p0["pageNumber"])
                    elif llm_batch_fn is not None:
                        raw_res = llm_batch_fn(page_inputs)
                    elif llm_page_fn is not None:
                        p0 = page_inputs[0]
                        raw_res = llm_page_fn(p0["text"], p0["imageBytes"], "image/png", p0["pageRef"], p0["pageNumber"])
                    else:
                        # Deterministic fallback (no LLM key / offline test)
                        det_pages = []
                        for pi in page_inputs:
                            exs = fallback_extract_bilingual_page_text(pi["text"], pi["pageRef"])
                            det_pages.append(
                                {
                                    "pageNumber": pi["pageNumber"],
                                    "questions": exs,
                                    "noQuestionsReason": "" if exs else ("Blank / no text detected" if pi["isScanned"] else "No numbered questions detected on page"),
                                }
                            )
                        raw_res = {"pages": det_pages, "truncated": False}

                    q_map, r_map, is_complete = _normalize_batch_result(raw_res, sub_pages)
                    if not is_complete:
                        raise RuntimeError("Truncated or incomplete page batch response from extractor.")
                    parsed_q_map = q_map
                    parsed_reasons = r_map
                    break
                except Exception as exc:
                    last_err = str(exc)
                    is_trunc_or_timeout = any(
                        kw in last_err.lower() for kw in ("truncat", "max_tokens", "incomplete", "json", "timed out", "timeout")
                    )
                    if is_trunc_or_timeout and len(sub_pages) > 1:
                        break  # Immediately split batch in half instead of retrying oversized payload!
                    if attempt < max_tries - 1:
                        time.sleep(1.2 * (attempt + 1))

            if parsed_q_map is None:
                if len(sub_pages) > 1:
                    mid = max(1, len(sub_pages) // 2)
                    _execute_subbatch(sub_pages[:mid])
                    _execute_subbatch(sub_pages[mid:])
                    return
                p_only = sub_pages[0]
                page_outcomes[p_only] = {
                    "status": "failed",
                    "extractedCount": 0,
                    "ocrConfidence": 0.0,
                    "reason": "Extraction failed after retry",
                    "errorMessage": last_err[:400] or "Unknown batch extraction error",
                }
                return

            png_by_p = {pi["pageNumber"]: pi["imageBytes"] for pi in page_inputs}
            for p_num in sub_pages:
                raw_qs_for_p = parsed_q_map.get(p_num) or []
                _attach_page_crops(raw_qs_for_p, png_by_p.get(p_num))
                audited = [
                    audit_bilingual_english_only(
                        {
                            **it,
                            "pageRef": it.get("pageRef") or f"Page {p_num}",
                            "pageNumber": p_num,
                            "examName": job["examName"],
                            "subject": job["subject"],
                            "examYear": it.get("examYear") or job["examYear"],
                            "academicSession": it.get("academicSession") or "",
                            "paperSetCode": it.get("paperSetCode") or job["paperSetCode"],
                            "paperCategory": job["paperCategory"],
                            "sourcePdf": job["filename"],
                            "archivePdfPath": job["archivePdfPath"],
                        }
                    )
                    for it in raw_qs_for_p
                ]
                batch_questions.extend(audited)
                if not audited:
                    r_msg = parsed_reasons.get(p_num) or "No questions on page (instructions / cover / blank page)"
                    page_outcomes[p_num] = {
                        "status": "completed",
                        "extractedCount": 0,
                        "ocrConfidence": 1.0,
                        "reason": r_msg[:300],
                        "errorMessage": "",
                    }
                else:
                    any_rev = any(q.get("needsManualReview") for q in audited)
                    avg_c = round(sum(float(q.get("extractionConfidence") or 0.9) for q in audited) / len(audited), 3)
                    page_outcomes[p_num] = {
                        "status": "needs_review" if any_rev else "completed",
                        "extractedCount": len(audited),
                        "ocrConfidence": avg_c,
                        "reason": "Flagged for manual review (uncertain/mixed text)" if any_rev else f"Extracted {len(audited)} question(s)",
                        "errorMessage": "",
                    }

        _execute_subbatch(req_pages)

        deduped_batch = _deduplicate_paper_items(batch_questions)
        store_res = {"inserted": 0, "duplicatesOrVariationsLinked": 0, "flaggedForReview": 0}
        if deduped_batch:
            store_res = self.add_questions(
                deduped_batch,
                default_board=job.get("board") or job["examName"],
                default_exam=job["examName"],
                default_subject=job["subject"],
                default_source_pdf=job["filename"],
                default_paper_category=job.get("paperCategory") or "main_board",
                archive_pdf_path=job.get("archivePdfPath") or "",
                source_kind="verified_pyq",
                auto_verify_clean=approve_clean,
            )

        t_done = time.time()
        with self._connect() as conn:
            for p_num, out in page_outcomes.items():
                conn.execute(
                    """
                    UPDATE extraction_pages
                    SET status = ?, extracted_count = ?, ocr_confidence = ?, reason = ?, error_message = ?, batch_id = ?, updated_at = ?
                    WHERE job_id = ? AND page_number = ?
                    """,
                    (
                        out["status"],
                        int(out["extractedCount"]),
                        float(out["ocrConfidence"]),
                        out["reason"],
                        out["errorMessage"],
                        bid,
                        t_done,
                        job_id,
                        p_num,
                    ),
                )
            counts_row = conn.execute(
                """
                SELECT
                    SUM(CASE WHEN status = 'pending' OR status = 'processing' THEN 1 ELSE 0 END) AS rem_cnt,
                    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS fail_cnt,
                    SUM(CASE WHEN status = 'needs_review' THEN 1 ELSE 0 END) AS rev_cnt
                FROM extraction_pages WHERE job_id = ?
                """,
                (job_id,),
            ).fetchone()
            rem_cnt = int(counts_row["rem_cnt"] or 0)
            fail_cnt = int(counts_row["fail_cnt"] or 0)
            rev_cnt = int(counts_row["rev_cnt"] or 0)
            if rem_cnt > 0:
                next_job_status = "running"
            elif fail_cnt > 0:
                next_job_status = "partial_failed"
            elif rev_cnt > 0:
                next_job_status = "completed_needs_review"
            else:
                next_job_status = "completed"

            last_err_msg = next((o["errorMessage"] for o in page_outcomes.values() if o["errorMessage"]), "")
            conn.execute(
                """
                UPDATE extraction_jobs
                SET batches_completed = batches_completed + 1, status = ?, last_error = CASE WHEN ? != '' THEN ? ELSE last_error END, updated_at = ?
                WHERE job_id = ?
                """,
                (next_job_status, last_err_msg, last_err_msg, t_done, job_id),
            )

        updated_status = self.get_extraction_job_status(job_id)
        return {
            **updated_status,
            "batchResult": {
                "batchId": bid,
                "pagesProcessed": req_pages,
                "questionsExtractedInBatch": len(batch_questions),
                **store_res,
            },
        }

    def archive_source_document(self, filename: str, raw_bytes: bytes | None) -> tuple[str, str]:
        """Preserve original uploaded PDF/image bytes in a dedicated archive directory without overwriting."""
        if not raw_bytes:
            return "", ""
        sha = hashlib.sha256(raw_bytes).hexdigest()
        arch_dir = self.db_path.parent / "source_archives"
        arch_dir.mkdir(parents=True, exist_ok=True)
        safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename or "upload.pdf").name)[:80] or "upload.pdf"
        dest = arch_dir / f"{sha[:12]}_{safe_name}"
        if not dest.exists():
            dest.write_bytes(raw_bytes)
        return str(dest.relative_to(self.db_path.parent)), sha

    def list_questions(
        self,
        *,
        exam_name: str = "",
        subject: str = "",
        chapter: str = "",
        source_kind: str = "",
        verification_status: str = "",
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if exam_name:
            clauses.append("LOWER(exam_name) LIKE ?")
            params.append(f"%{exam_name.lower()}%")
        if subject:
            clauses.append("LOWER(subject) LIKE ?")
            params.append(f"%{subject.lower()}%")
        if chapter:
            clauses.append("LOWER(chapter) LIKE ?")
            params.append(f"%{chapter.lower()}%")
        if source_kind:
            clauses.append("source_kind = ?")
            params.append(source_kind)
        if verification_status:
            clauses.append("verification_status = ?")
            params.append(verification_status)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM questions {where_sql} ORDER BY COALESCE(exam_year, 0) DESC, id DESC LIMIT ?"
        params.append(max(1, min(int(limit), 2000)))
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def update_question_review(
        self,
        question_id: int,
        *,
        verification_status: str | None = None,
        question_text: str | None = None,
        verified_answer: str | None = None,
        solution_text: str | None = None,
        chapter: str | None = None,
        topic: str | None = None,
        marks: float | None = None,
        exam_year: int | None = None,
        paper_set_code: str | None = None,
        original_q_no: str | None = None,
        review_reason: str | None = None,
        options: list[str] | None = None,
        diagram_image: str | None = None,
        svg_diagram: str | None = None,
        diagram_description: str | None = None,
        has_diagram_or_table: bool | None = None,
        needs_manual_review: bool | None = None,
    ) -> dict[str, Any] | None:
        """Manually review, edit, approve, or flag an extracted historical question."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM questions WHERE id = ?", (int(question_id),)).fetchone()
            if not row:
                return None

            new_q_text = row["question_text"] if question_text is None else str(question_text).strip()
            new_ans = row["verified_answer"] if verified_answer is None else str(verified_answer).strip()
            new_sol = row["solution_text"] if solution_text is None else str(solution_text).strip()

            # Block silent approval if Hindi still remains inside edited question/answer text!
            if verification_status == "verified" and (
                contains_hindi_text(new_q_text) or contains_hindi_text(new_ans) or contains_hindi_text(new_sol)
            ):
                verification_status = "flagged_uncertain"
                review_reason = (review_reason or "") + " Cannot mark verified while Devanagari Hindi text remains."

            new_status = verification_status or row["verification_status"] or "pending_review"
            if needs_manual_review is not None:
                needs_rev = 1 if needs_manual_review else 0
            else:
                needs_rev = 1 if new_status == "flagged_uncertain" else (0 if new_status == "verified" else row["needs_manual_review"])
            fp = compute_fingerprint(new_q_text)
            sig = compute_structural_signature(new_q_text)
            new_opts_json = row["options_json"] if options is None else json.dumps(options, ensure_ascii=False)
            new_diag_img = row["diagram_image"] if diagram_image is None else str(diagram_image)[:450000]
            new_svg = row["svg_diagram"] if svg_diagram is None else str(svg_diagram)[:30000]
            new_diag_desc = row["diagram_description"] if diagram_description is None else str(diagram_description)[:600]
            new_has_diag = row["has_diagram_or_table"] if has_diagram_or_table is None else (1 if has_diagram_or_table else 0)

            conn.execute(
                """
                UPDATE questions SET
                    question_text = ?, verified_answer = ?, solution_text = ?,
                    chapter = ?, topic = ?, marks = ?, exam_year = ?,
                    paper_set_code = ?, original_q_no = ?, verification_status = ?,
                    needs_manual_review = ?, review_reason = ?,
                    options_json = ?, diagram_image = ?, svg_diagram = ?,
                    diagram_description = ?, has_diagram_or_table = ?,
                    fingerprint = ?, archetype_sig = ?,
                    language_audit = ?
                WHERE id = ?
                """,
                (
                    new_q_text,
                    new_ans,
                    new_sol,
                    row["chapter"] if chapter is None else chapter.strip(),
                    row["topic"] if topic is None else topic.strip(),
                    row["marks"] if marks is None else float(marks),
                    row["exam_year"] if exam_year is None else int(exam_year),
                    row["paper_set_code"] if paper_set_code is None else paper_set_code.strip(),
                    row["original_q_no"] if original_q_no is None else original_q_no.strip(),
                    new_status,
                    needs_rev,
                    row["review_reason"] if review_reason is None else review_reason.strip(),
                    new_opts_json,
                    new_diag_img,
                    new_svg,
                    new_diag_desc,
                    new_has_diag,
                    fp,
                    sig,
                    "flagged_hindi_mixed" if contains_hindi_text(new_q_text) else "english_only",
                    int(question_id),
                ),
            )
            updated = conn.execute("SELECT * FROM questions WHERE id = ?", (int(question_id),)).fetchone()
        return self._row_to_dict(updated) if updated else None

    def repair_flagged_questions(
        self,
        *,
        question_ids: list[int] | None = None,
        exam_name: str = "",
        subject: str = "",
        source_pdf: str = "",
        repair_note: str = "",
        auto_verify: bool = False,
        llm_repair_fn: Any = None,
    ) -> dict[str, Any]:
        """Re-extract and repair flagged questions (re-cropping diagrams from archived PDF page PNGs & cleaning text)."""
        targets: list[dict[str, Any]] = []
        with self._connect() as conn:
            if question_ids:
                placeholders = ",".join("?" for _ in question_ids)
                rows = conn.execute(f"SELECT * FROM questions WHERE id IN ({placeholders})", tuple(int(x) for x in question_ids)).fetchall()
            else:
                clauses = ["verification_status = 'flagged_uncertain'"]
                params: list[Any] = []
                if exam_name:
                    clauses.append("LOWER(exam_name) = ?")
                    params.append(exam_name.lower())
                if subject:
                    clauses.append("LOWER(subject) = ?")
                    params.append(subject.lower())
                if source_pdf:
                    clauses.append("source_pdf = ?")
                    params.append(source_pdf)
                rows = conn.execute(f"SELECT * FROM questions WHERE {' AND '.join(clauses)} ORDER BY id ASC", tuple(params)).fetchall()
            targets = [self._row_to_dict(r) for r in rows]

        repaired_items: list[dict[str, Any]] = []
        skipped_ids: list[int] = []
        for rec in targets:
            m_pg = re.search(r"\d+", str(rec.get("pageRef") or ""))
            pno = int(m_pg.group(0)) if m_pg else 1
            page_png = self.get_archived_pdf_page_image(
                source_pdf=rec.get("sourcePdf") or "",
                page_num=pno,
                exam_name=rec.get("examName") or "",
                subject=rec.get("subject") or "",
                dpi=240,
            )
            repaired_raw: dict[str, Any] = {}
            if callable(llm_repair_fn):
                repaired_raw = llm_repair_fn(rec, page_png, repair_note) or {}
            merged = {**rec, **repaired_raw}
            clean = audit_bilingual_english_only(merged)

            new_diag_img = rec.get("diagramImage") or ""
            bbox = repaired_raw.get("diagramBBox") or repaired_raw.get("diagram_bbox")
            if page_png and isinstance(bbox, (list, tuple)) and len(bbox) == 4:
                cropped = crop_png_normalized(page_png, bbox)
                if cropped:
                    new_diag_img = f"data:image/png;base64,{base64.b64encode(cropped).decode('ascii')}"
            elif isinstance(repaired_raw.get("diagramImage"), str) and repaired_raw["diagramImage"].startswith("data:image/"):
                new_diag_img = repaired_raw["diagramImage"]

            svg_raw = str(repaired_raw.get("svgDiagram") if repaired_raw.get("svgDiagram") is not None else (rec.get("svgDiagram") or "")).strip()
            diag_desc = str(repaired_raw.get("diagramDescription") if repaired_raw.get("diagramDescription") is not None else (rec.get("diagramDescription") or "")).strip()
            has_diag = bool(new_diag_img or (svg_raw and "<svg" in svg_raw.lower()) or merged.get("hasDiagramOrTable"))
            still_flagged = bool(clean.get("needsManualReview"))
            next_status = "flagged_uncertain" if still_flagged else ("verified" if auto_verify else "pending_review")

            upd = self.update_question_review(
                int(rec["id"]),
                verification_status=next_status,
                question_text=clean.get("questionText"),
                verified_answer=clean.get("verifiedAnswer"),
                solution_text=clean.get("solutionText"),
                chapter=clean.get("chapter"),
                topic=clean.get("topic"),
                marks=clean.get("marks"),
                options=clean.get("options"),
                diagram_image=new_diag_img,
                svg_diagram=svg_raw,
                diagram_description=diag_desc,
                has_diagram_or_table=has_diag,
                needs_manual_review=still_flagged,
                review_reason="" if not still_flagged else (clean.get("reviewReason") or "Needs manual check after repair"),
            )
            if upd:
                repaired_items.append(upd)
            else:
                skipped_ids.append(int(rec["id"]))

        return {
            "repairedCount": len(repaired_items),
            "skippedCount": len(skipped_ids),
            "repaired": repaired_items,
            "skippedIds": skipped_ids,
        }

    def verify_all_pending(
        self,
        *,
        exam_name: str = "",
        subject: str = "",
        source_pdf: str = "",
    ) -> dict[str, int]:
        """Promote all clean pending_review records (zero Devanagari, zero manual-review flag) to verified."""
        clauses = ["verification_status = 'pending_review'", "COALESCE(needs_manual_review, 0) = 0", "COALESCE(language_audit, 'english_only') != 'flagged_hindi_mixed'"]
        params: list[Any] = []
        if exam_name:
            clauses.append("LOWER(exam_name) = ?")
            params.append(exam_name.lower())
        if subject:
            clauses.append("LOWER(subject) = ?")
            params.append(subject.lower())
        if source_pdf:
            clauses.append("source_pdf = ?")
            params.append(source_pdf)
        with self._connect() as conn:
            cur = conn.execute(
                f"UPDATE questions SET verification_status = 'verified' WHERE {' AND '.join(clauses)}",
                tuple(params),
            )
            verified_count = int(cur.rowcount or 0)
        return {"verifiedCount": verified_count}

    def get_archived_pdf_page_image(
        self,
        *,
        source_pdf: str,
        page_num: int = 1,
        exam_name: str = "",
        subject: str = "",
        dpi: int = 180,
    ) -> bytes | None:
        """Render the requested page of an archived PDF on disk as PNG bytes for side-by-side review."""
        if not source_pdf or page_num < 1:
            return None
        arch_path = ""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT archive_pdf_path FROM extraction_jobs WHERE filename = ? AND archive_pdf_path != '' ORDER BY updated_at DESC LIMIT 1",
                (source_pdf,),
            ).fetchone()
            if row and row["archive_pdf_path"]:
                arch_path = str(row["archive_pdf_path"])
            if not arch_path:
                qrow = conn.execute(
                    "SELECT archive_pdf_path FROM questions WHERE source_pdf = ? AND archive_pdf_path != '' ORDER BY id DESC LIMIT 1",
                    (source_pdf,),
                ).fetchone()
                if qrow and qrow["archive_pdf_path"]:
                    arch_path = str(qrow["archive_pdf_path"])
        if not arch_path:
            return None
        arch_full = Path(arch_path) if Path(arch_path).is_absolute() else (self.db_path.parent / arch_path)
        if not arch_full.exists():
            return None
        try:
            pdf_bytes = arch_full.read_bytes()
        except OSError:
            return None
        return render_pdf_page_png(pdf_bytes, page_num, dpi=dpi)

    def delete_question(self, question_id: int) -> dict[str, Any] | None:
        """Delete one stored PYQ record and prune its ingest_jobs traceability if no questions remain for that source."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM questions WHERE id = ?", (int(question_id),)).fetchone()
            if not row:
                return None
            info = self._row_to_dict(row)
            conn.execute("DELETE FROM questions WHERE id = ?", (int(question_id),))
            src = str(row["source_pdf"] or "").strip()
            ex = str(row["exam_name"] or "").strip()
            sub = str(row["subject"] or "").strip()
            if src:
                rem = conn.execute(
                    "SELECT COUNT(*) AS cnt FROM questions WHERE source_pdf = ? AND LOWER(exam_name) = ? AND LOWER(subject) = ?",
                    (src, ex.lower(), sub.lower()),
                ).fetchone()
                if not rem or int(rem["cnt"]) == 0:
                    conn.execute(
                        "DELETE FROM ingest_jobs WHERE source_pdf = ? AND LOWER(exam_name) = ? AND LOWER(subject) = ?",
                        (src, ex.lower(), sub.lower()),
                    )
        return info

    def delete_by_filter(
        self,
        *,
        exam_name: str = "",
        subject: str = "",
        source_pdf: str = "",
        verification_status: str = "",
        delete_all: bool = False,
    ) -> dict[str, int]:
        """Delete stored historical questions & ingest traceability matching filters (or entire bank when delete_all=True)."""
        with self._connect() as conn:
            if delete_all:
                cur_q = conn.execute("DELETE FROM questions")
                cur_j = conn.execute("DELETE FROM ingest_jobs")
                return {"deletedQuestions": int(cur_q.rowcount or 0), "deletedJobs": int(cur_j.rowcount or 0)}

            clauses: list[str] = []
            params: list[Any] = []
            if exam_name:
                clauses.append("LOWER(exam_name) LIKE ?")
                params.append(f"%{exam_name.lower()}%")
            if subject:
                clauses.append("LOWER(subject) LIKE ?")
                params.append(f"%{subject.lower()}%")
            if source_pdf:
                clauses.append("source_pdf = ?")
                params.append(source_pdf)
            if verification_status:
                clauses.append("verification_status = ?")
                params.append(verification_status)
            if not clauses:
                return {"deletedQuestions": 0, "deletedJobs": 0}

            where_sql = f"WHERE {' AND '.join(clauses)}"
            cur_q = conn.execute(f"DELETE FROM questions {where_sql}", params)

            deleted_jobs = 0
            if not verification_status:
                j_clauses: list[str] = []
                j_params: list[Any] = []
                if exam_name:
                    j_clauses.append("LOWER(exam_name) LIKE ?")
                    j_params.append(f"%{exam_name.lower()}%")
                if subject:
                    j_clauses.append("LOWER(subject) LIKE ?")
                    j_params.append(f"%{subject.lower()}%")
                if source_pdf:
                    j_clauses.append("source_pdf = ?")
                    j_params.append(source_pdf)
                if j_clauses:
                    cur_j = conn.execute(f"DELETE FROM ingest_jobs WHERE {' AND '.join(j_clauses)}", j_params)
                    deleted_jobs = int(cur_j.rowcount or 0)
            else:
                # Prune any ingest_jobs whose source_pdf now has 0 remaining questions
                orphans = conn.execute(
                    """
                    SELECT j.id FROM ingest_jobs j
                    WHERE NOT EXISTS (
                        SELECT 1 FROM questions q
                        WHERE q.source_pdf = j.source_pdf
                          AND LOWER(q.exam_name) = LOWER(j.exam_name)
                          AND LOWER(q.subject) = LOWER(j.subject)
                    )
                    """
                ).fetchall()
                for orp in orphans:
                    conn.execute("DELETE FROM ingest_jobs WHERE id = ?", (orp["id"],))
                    deleted_jobs += 1

        return {"deletedQuestions": int(cur_q.rowcount or 0), "deletedJobs": deleted_jobs}

    def add_questions(
        self,
        items: list[dict[str, Any]],
        *,
        default_board: str = "",
        default_exam: str = "",
        default_level: str = "",
        default_subject: str = "",
        default_session: str = "",
        default_source_pdf: str = "",
        default_paper_category: str = "main_board",
        archive_pdf_path: str = "",
        file_sha256: str = "",
        source_kind: str = "verified_pyq",
        auto_verify_clean: bool = False,
    ) -> dict[str, Any]:
        """Insert structured questions into the bank with bilingual English-only enforcement, 3-tier repetition linking & deduplication."""
        existing = self.list_questions(exam_name=default_exam, subject=default_subject, source_kind="verified_pyq", limit=1200)
        inserted = 0
        duplicates_linked = 0
        flagged_count = 0
        added_ids: list[int] = []
        now = time.time()

        with self._connect() as conn:
            for raw_item in items:
                item = audit_bilingual_english_only(raw_item)
                q_text = item["questionText"]
                if len(q_text) < 4:
                    continue

                fp = compute_fingerprint(q_text)
                sig = compute_structural_signature(q_text)
                chapter = str(item.get("chapter") or "").strip()
                topic = str(item.get("topic") or "").strip()
                subtopic = str(item.get("subtopic") or "").strip()
                orig_qno = str(item.get("originalQNo") or item.get("original_q_no") or "").strip()
                acad_session = str(item.get("academicSession") or item.get("academic_session") or default_session).strip()

                exam_year = item.get("examYear") or item.get("exam_year")
                try:
                    exam_year = int(exam_year) if exam_year not in (None, "", 0) else None
                except (TypeError, ValueError):
                    exam_year = None
                set_code = str(item.get("paperSetCode") or item.get("paper_set_code") or "").strip()
                src_pdf = str(item.get("sourcePdf") or item.get("source_pdf") or default_source_pdf).strip()
                page_ref = str(item.get("pageRef") or item.get("page_ref") or "").strip()
                paper_cat = detect_paper_category(
                    src_pdf,
                    q_text,
                    str(item.get("paperCategory") or default_paper_category or ""),
                )
                has_diag = bool(item.get("hasDiagramOrTable") or item.get("diagramImage") or item.get("svgDiagram") or item.get("diagramSpec"))
                pat_tag = str(item.get("patternTag") or derive_question_pattern_tag(q_text, str(item.get("questionType") or item.get("type") or ""), has_diag)).strip()
                arch_path = str(item.get("archivePdfPath") or archive_pdf_path or "").strip()
                sha_val = str(item.get("fileSha256") or file_sha256 or "").strip()

                # Never invent missing metadata; flag missing critical provenance fields clearly for reviewer inspection
                missing_meta = []
                if source_kind == "verified_pyq":
                    if not exam_year:
                        missing_meta.append("examYear missing")
                    if not set_code:
                        missing_meta.append("paperSetCode missing")
                    if not orig_qno:
                        missing_meta.append("originalQNo missing")

                # Strict deduplication: never count duplicate document uploads OR redundant same-QNo/near-identical variants in the same PDF
                if not item["needsManualReview"] and _is_boilerplate_non_question(q_text, orig_qno):
                    continue
                dup_row = conn.execute(
                    "SELECT id FROM questions WHERE fingerprint = ? AND COALESCE(exam_year, -1) = ? AND COALESCE(paper_set_code, '') = ?",
                    (fp, exam_year if exam_year is not None else -1, set_code),
                ).fetchone()
                if not dup_row and src_pdf:
                    base_qn, _, _ = _canonical_qno_parts(orig_qno)
                    for ex_same in existing:
                        if str(ex_same.get("sourcePdf") or "").strip() != src_pdf:
                            continue
                        ex_base, _, _ = _canonical_qno_parts(ex_same.get("originalQNo") or "")
                        if base_qn and ex_base and base_qn == ex_base:
                            dup_row = {"id": ex_same.get("id")}
                            break
                        if not base_qn or not ex_base:
                            jc, ct = _similarity_scores(q_text, ex_same.get("questionText") or "")
                            if jc >= 0.70 or (ct >= 0.85 and len(q_text) >= 20):
                                dup_row = {"id": ex_same.get("id")}
                                break
                if dup_row:
                    duplicates_linked += 1
                    continue

                match = classify_repetition(
                    q_text,
                    chapter,
                    topic,
                    [e for e in existing if (e.get("paperCategory") or "main_board") == "main_board"],
                    is_historical_extract=(source_kind == "verified_pyq"),
                )
                exact_cid = match.get("exactClusterId") or f"ex_{fp[:12]}"
                con_cid = match.get("conceptualClusterId") or (
                    f"con_{hashlib.sha256((chapter + ':' + topic + ':' + sig[:80]).lower().encode('utf-8')).hexdigest()[:12]}"
                    if (chapter or topic)
                    else f"con_{fp[:12]}"
                )
                cluster_id = match.get("matchedClusterId") or exact_cid
                rep_kind = match["classification"]
                if match.get("matchedClusterId"):
                    duplicates_linked += 1

                if item["needsManualReview"]:
                    ver_status = "flagged_uncertain"
                    flagged_count += 1
                elif auto_verify_clean:
                    ver_status = "verified"
                else:
                    ver_status = item["verificationStatus"]

                rev_reason = item["reviewReason"]
                if missing_meta:
                    meta_note = f"Incomplete metadata ({', '.join(missing_meta)})."
                    rev_reason = f"{rev_reason} | {meta_note}".strip(" |")

                lang_audit = "flagged_hindi_mixed" if item["containsRemainingHindi"] else "english_only"

                cur = conn.execute(
                    """
                    INSERT INTO questions (
                        board, exam_name, level_class, subject, chapter, topic, subtopic,
                        exam_year, academic_session, paper_set_code, original_q_no,
                        question_text, marks, question_type, difficulty,
                        source_pdf, page_ref, verified_answer, solution_text, options_json,
                        extraction_confidence, verification_status, needs_manual_review,
                        review_reason, has_diagram_or_table, diagram_image, svg_diagram, diagram_spec_json, diagram_description, language_audit,
                        fingerprint, archetype_sig, cluster_id, exact_cluster_id, conceptual_cluster_id, pattern_tag,
                        paper_category, archive_pdf_path, file_sha256, repetition_kind, source_kind, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(item.get("board") or default_board).strip() or default_exam,
                        str(item.get("examName") or item.get("exam") or default_exam).strip(),
                        str(item.get("levelClass") or default_level).strip(),
                        str(item.get("subject") or default_subject).strip(),
                        chapter,
                        topic,
                        subtopic,
                        exam_year,
                        acad_session,
                        set_code,
                        orig_qno,
                        q_text,
                        float(item.get("marks") or 1),
                        str(item.get("questionType") or item.get("type") or "Subjective").strip(),
                        str(item.get("difficulty") or "Medium").strip(),
                        src_pdf,
                        page_ref,
                        item["verifiedAnswer"],
                        item["solutionText"],
                        json.dumps(item["options"], ensure_ascii=False),
                        float(item["extractionConfidence"]),
                        ver_status,
                        1 if item["needsManualReview"] else 0,
                        rev_reason,
                        1 if has_diag else 0,
                        str(item.get("diagramImage") or "")[:450000],
                        str(item.get("svgDiagram") or "")[:30000],
                        json.dumps(item["diagramSpec"], ensure_ascii=False) if isinstance(item.get("diagramSpec"), dict) else "",
                        str(item.get("diagramDescription") or "")[:600],
                        lang_audit,
                        fp,
                        sig,
                        cluster_id,
                        exact_cid,
                        con_cid,
                        pat_tag,
                        paper_cat,
                        arch_path,
                        sha_val,
                        rep_kind,
                        source_kind,
                        now,
                    ),
                )
                new_id = int(cur.lastrowid)
                added_ids.append(new_id)
                inserted += 1
                existing.append(
                    {
                        "id": new_id,
                        "fingerprint": fp,
                        "clusterId": cluster_id,
                        "exactClusterId": exact_cid,
                        "conceptualClusterId": con_cid,
                        "patternTag": pat_tag,
                        "paperCategory": paper_cat,
                        "questionText": q_text,
                        "chapter": chapter,
                        "topic": topic,
                        "examYear": exam_year,
                        "paperSetCode": set_code,
                        "sourcePdf": src_pdf,
                        "originalQNo": orig_qno,
                    }
                )

        return {
            "inserted": inserted,
            "duplicatesOrVariationsLinked": duplicates_linked,
            "flaggedForReview": flagged_count,
            "insertedIds": added_ids,
        }

    def analyze_evidence(
        self,
        *,
        exam_name: str,
        subject: str,
        window_years: int = 15,
        end_year: int = 2026,
    ) -> dict[str, Any]:
        """
        Compute strictly verified historical evidence from MAIN BOARD papers only within [end_year - window_years + 1 .. end_year].
        Separates Category A (Exact Repeated), Category B (Conceptually Repeated), and Category C (Question Pattern Repetition).
        Never fabricates years, frequency percentages, or sources.
        """
        win_yrs = max(3, min(int(window_years or 15), 25))
        win_end = int(end_year or 2026)
        win_start = win_end - win_yrs + 1

        all_rows = self.list_questions(exam_name=exam_name, subject=subject, source_kind="verified_pyq", limit=2000)
        active_rows = [r for r in all_rows if r.get("verificationStatus") != "rejected"]
        excluded_non_board = [r for r in active_rows if (r.get("paperCategory") or "main_board") != "main_board"]
        excluded_non_board_docs = sorted({str(r["sourcePdf"]) for r in excluded_non_board if r.get("sourcePdf")})

        main_rows_all = [r for r in active_rows if (r.get("paperCategory") or "main_board") == "main_board"]
        out_of_window_rows = [r for r in main_rows_all if r.get("examYear") and (int(r["examYear"]) < win_start or int(r["examYear"]) > win_end)]
        missing_year_rows = [r for r in main_rows_all if not r.get("examYear")]
        rows = [
            r for r in main_rows_all
            if not r.get("examYear") or (win_start <= int(r["examYear"]) <= win_end)
        ]

        flagged_rows = [r for r in rows if r.get("needsManualReview") or r.get("verificationStatus") == "flagged_uncertain"]
        verified_clean_rows = [r for r in rows if r.get("verificationStatus") == "verified"]
        confs = [float(r.get("extractionConfidence") or 1.0) for r in rows]
        avg_ocr_conf = round(sum(confs) / len(confs), 3) if confs else 0.0
        incomplete_meta_cnt = sum(
            1 for r in rows if not r.get("examYear") or not r.get("paperSetCode") or not r.get("originalQNo")
        )

        distinct_papers = {
            (r["examYear"], r["paperSetCode"] or r["sourcePdf"] or "default")
            for r in rows
            if r.get("examYear")
        }
        distinct_years = sorted({int(r["examYear"]) for r in rows if r.get("examYear")})
        missing_years = [y for y in range(win_start, win_end + 1) if y not in distinct_years]
        source_docs = sorted({str(r["sourcePdf"]) for r in rows if r.get("sourcePdf")})
        paper_count = len(distinct_papers)

        window_info = {
            "windowYears": win_yrs,
            "startYear": win_start,
            "endYear": win_end,
            "missingYears": missing_years,
            "outOfWindowCount": len(out_of_window_rows),
            "missingYearQuestionCount": len(missing_year_rows),
            "excludedNonBoardCount": len(excluded_non_board),
            "excludedNonBoardDocuments": excluded_non_board_docs,
        }
        ocr_summary = {
            "averageOcrConfidence": avg_ocr_conf,
            "verifiedSourceCount": sum(1 for r in rows if r.get("sourcePdf") and r.get("examYear")),
            "unverifiedCount": len(rows) - len(verified_clean_rows),
            "incompleteMetadataCount": incomplete_meta_cnt,
        }

        if len(rows) < 3 or paper_count < 2:
            return {
                "sufficientData": False,
                "status": "Insufficient historical data",
                "verifiedQuestionCount": len(rows),
                "approvedVerifiedCount": len(verified_clean_rows),
                "flaggedReviewCount": len(flagged_rows),
                "verifiedPaperCount": paper_count,
                "distinctYears": distinct_years,
                "sourceDocuments": source_docs,
                "windowInfo": window_info,
                "ocrSummary": ocr_summary,
                "calculationMethod": (
                    f"Only verified MAIN BOARD papers inside the {win_yrs}-year window ({win_start}–{win_end}) are counted; "
                    f"sample/compartment/coaching uploads are excluded ({len(excluded_non_board)} excluded). "
                    f"Currently {len(rows)} extracted question(s) across {paper_count} year/paper(s) exist."
                ),
                "conceptFrequencies": [],
                "chapterDistribution": [],
                "topicDistribution": [],
                "questionTypeDistribution": [],
                "variationClusters": [],
                "exactDuplicateClusters": [],
                "conceptualClusters": [],
                "patternRepetitionSummary": [],
                "questionRepetitionIndex": [],
            }

        concept_years: dict[str, dict[int, set[str]]] = {}
        chapter_counts: dict[str, dict[str, Any]] = {}
        topic_counts: dict[str, dict[str, Any]] = {}
        qtype_counts: dict[str, int] = {}
        pattern_counts: dict[str, dict[str, Any]] = {}
        exact_clusters: dict[str, list[dict[str, Any]]] = {}
        concept_clusters: dict[str, list[dict[str, Any]]] = {}

        for r in rows:
            concept_key = r["topic"] or r["chapter"] or "Uncategorized"
            yr = r.get("examYear")
            if yr:
                concept_years.setdefault(concept_key, {}).setdefault(int(yr), set()).add(
                    r.get("paperSetCode") or r.get("sourcePdf") or "Main"
                )
            ch_key = r["chapter"] or "General"
            c_rec = chapter_counts.setdefault(ch_key, {"chapter": ch_key, "questions": 0, "totalMarks": 0.0, "years": set()})
            c_rec["questions"] += 1
            c_rec["totalMarks"] += float(r.get("marks") or 0)
            if yr:
                c_rec["years"].add(int(yr))

            tp_key = f"{ch_key} :: {r['topic'] or 'Core Concept'}"
            t_rec = topic_counts.setdefault(tp_key, {"chapter": ch_key, "topic": r["topic"] or "Core Concept", "questions": 0, "years": set()})
            t_rec["questions"] += 1
            if yr:
                t_rec["years"].add(int(yr))

            qt = r.get("questionType") or "Subjective"
            qtype_counts[qt] = qtype_counts.get(qt, 0) + 1

            pat_tag = r.get("patternTag") or derive_question_pattern_tag(r.get("questionText") or "", qt, bool(r.get("hasDiagramOrTable")))
            p_rec = pattern_counts.setdefault(pat_tag, {"pattern": pat_tag, "count": 0, "years": set()})
            p_rec["count"] += 1
            if yr:
                p_rec["years"].add(int(yr))

            exact_clusters.setdefault(r.get("exactClusterId") or r["clusterId"], []).append(r)
            concept_clusters.setdefault(r.get("conceptualClusterId") or r["clusterId"], []).append(r)

        def _build_source_refs(members: list[dict[str, Any]], kind_label: str) -> list[dict[str, Any]]:
            refs = []
            for m in sorted(members, key=lambda x: (-(x.get("examYear") or 0), x.get("paperSetCode") or "")):
                refs.append(
                    {
                        "id": m["id"],
                        "year": m.get("examYear"),
                        "paperCode": m.get("paperSetCode") or "Code N/A",
                        "qNo": m.get("originalQNo") or "Q?",
                        "sourcePdf": m.get("sourcePdf") or "Upload",
                        "pageRef": m.get("pageRef") or "",
                        "kind": kind_label,
                        "label": f"{m.get('examYear') or 'Year N/A'} - {m.get('paperSetCode') or m.get('sourcePdf') or 'Set N/A'} ({m.get('originalQNo') or 'Q?'})",
                    }
                )
            return refs

        exact_dup_list: list[dict[str, Any]] = []
        for ecid, members in exact_clusters.items():
            if len(members) > 1:
                yrs = sorted({int(m["examYear"]) for m in members if m.get("examYear")})
                exact_dup_list.append(
                    {
                        "clusterId": ecid,
                        "category": "Exact repeated",
                        "canonicalQuestion": members[0]["questionText"][:200],
                        "chapter": members[0]["chapter"],
                        "topic": members[0]["topic"],
                        "exactRepetitionCount": len(members),
                        "distinctYearsCount": len(yrs),
                        "years": yrs,
                        "sourceReferences": _build_source_refs(members, "exact"),
                    }
                )
        exact_dup_list.sort(key=lambda x: (-x["exactRepetitionCount"], -x["distinctYearsCount"]))

        conceptual_list: list[dict[str, Any]] = []
        for ccid, members in concept_clusters.items():
            # Distinct phrasing members inside conceptual cluster
            distinct_fps = {m.get("exactClusterId") or m["fingerprint"] for m in members}
            if len(members) > 1 and len(distinct_fps) > 1:
                yrs = sorted({int(m["examYear"]) for m in members if m.get("examYear")})
                conceptual_list.append(
                    {
                        "clusterId": ccid,
                        "category": "Conceptually repeated",
                        "concept": members[0]["topic"] or members[0]["chapter"],
                        "chapter": members[0]["chapter"],
                        "canonicalQuestion": members[0]["questionText"][:200],
                        "conceptualRepetitionCount": len(members),
                        "distinctYearsCount": len(yrs),
                        "years": yrs,
                        "sourceReferences": _build_source_refs(members, "conceptual"),
                    }
                )
        conceptual_list.sort(key=lambda x: (-x["conceptualRepetitionCount"], -x["distinctYearsCount"]))

        # Per-question full 3-category repetition index (Exact vs Conceptual strictly separated)
        q_rep_index: list[dict[str, Any]] = []
        seen_ecids: set[str] = set()
        for r in rows:
            ecid = r.get("exactClusterId") or r["clusterId"]
            if ecid in seen_ecids:
                continue
            seen_ecids.add(ecid)
            ccid = r.get("conceptualClusterId") or ecid
            ex_members = exact_clusters.get(ecid, [r])
            con_members = [m for m in concept_clusters.get(ccid, [r]) if (m.get("exactClusterId") or m["clusterId"]) != ecid]
            combined_members = ex_members + con_members
            ex_years = sorted({int(m["examYear"]) for m in ex_members if m.get("examYear")})
            all_years = sorted({int(m["examYear"]) for m in combined_members if m.get("examYear")})
            src_refs = _build_source_refs(ex_members, "exact") + _build_source_refs(con_members, "conceptual")
            q_rep_index.append(
                {
                    "id": r["id"],
                    "questionText": r["questionText"],
                    "chapter": r["chapter"],
                    "topic": r["topic"],
                    "marks": r["marks"],
                    "patternTag": r.get("patternTag") or derive_question_pattern_tag(r["questionText"], r.get("questionType") or ""),
                    "totalAppearancesAcrossSets": len(combined_members),
                    "distinctYearsCount": len(all_years),
                    "exactRepetitionCount": len(ex_members),
                    "conceptualRepetitionCount": len(con_members),
                    "exactYears": ex_years,
                    "appearedYears": all_years,
                    "originalQNos": [m.get("originalQNo") or "Q?" for m in combined_members],
                    "paperSetCodes": [m.get("paperSetCode") or "Set N/A" for m in combined_members],
                    "sourceReferences": src_refs,
                }
            )
        q_rep_index.sort(key=lambda x: (-x["exactRepetitionCount"], -x["distinctYearsCount"], -x["conceptualRepetitionCount"]))

        freq_list: list[dict[str, Any]] = []
        for concept, yr_map in concept_years.items():
            ordered_years = sorted(yr_map.keys())
            total_app = len(ordered_years)
            pct = round((total_app / max(1, paper_count)) * 100.0, 1)
            freq_list.append(
                {
                    "concept": concept,
                    "appearances": [{"year": y, "sets": sorted(yr_map[y])} for y in ordered_years],
                    "yearsList": ordered_years,
                    "totalVerifiedAppearances": total_app,
                    "frequencyPercent": min(100.0, pct),
                    "calculationNote": f"{total_app} verified appearance year(s) across {paper_count} main-board papers ({win_start}–{win_end})",
                }
            )
        freq_list.sort(key=lambda x: (-x["totalVerifiedAppearances"], x["concept"]))

        ch_list = [
            {
                "chapter": c["chapter"],
                "questionCount": c["questions"],
                "totalMarks": round(c["totalMarks"], 1),
                "yearsSeen": sorted(c["years"]),
                "sharePercent": round((c["questions"] / max(1, len(rows))) * 100.0, 1),
            }
            for c in sorted(chapter_counts.values(), key=lambda x: (-x["totalMarks"], -x["questions"]))
        ]

        topic_list = [
            {
                "chapter": t["chapter"],
                "topic": t["topic"],
                "questionCount": t["questions"],
                "yearsSeen": sorted(t["years"]),
            }
            for t in sorted(topic_counts.values(), key=lambda x: (-x["questions"], x["chapter"]))
        ]

        qtype_list = [
            {"questionType": k, "count": v, "sharePercent": round((v / max(1, len(rows))) * 100.0, 1)}
            for k, v in sorted(qtype_counts.items(), key=lambda kv: -kv[1])
        ]

        pattern_summary = [
            {
                "pattern": p["pattern"],
                "count": p["count"],
                "sharePercent": round((p["count"] / max(1, len(rows))) * 100.0, 1),
                "yearsSeen": sorted(p["years"]),
            }
            for p in sorted(pattern_counts.values(), key=lambda x: -x["count"])
        ]

        var_clusters = []
        combined_clusters: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            cid_key = r.get("conceptualClusterId") or r["clusterId"]
            combined_clusters.setdefault(cid_key, []).append(r)
        for cid, members in combined_clusters.items():
            if len(members) > 1:
                var_clusters.append(
                    {
                        "clusterId": cid,
                        "canonicalQuestion": members[0]["questionText"][:180],
                        "chapter": members[0]["chapter"],
                        "appearances": len(members),
                        "years": sorted({m["examYear"] for m in members if m.get("examYear")}),
                        "variations": [
                            {
                                "id": m["id"],
                                "year": m["examYear"],
                                "set": m["paperSetCode"],
                                "qNo": m["originalQNo"],
                                "pageRef": m["pageRef"],
                                "kind": m["repetitionKind"],
                                "text": m["questionText"],
                            }
                            for m in members
                        ],
                    }
                )
        var_clusters.sort(key=lambda x: -x["appearances"])

        return {
            "sufficientData": True,
            "status": "Evidence Verified",
            "verifiedQuestionCount": len(rows),
            "approvedVerifiedCount": len(verified_clean_rows),
            "flaggedReviewCount": len(flagged_rows),
            "verifiedPaperCount": paper_count,
            "distinctYears": distinct_years,
            "sourceDocuments": source_docs,
            "windowInfo": window_info,
            "ocrSummary": ocr_summary,
            "calculationMethod": (
                f"Frequency % = (Verified distinct appearance years inside {win_start}–{win_end} / Total documented MAIN BOARD papers) × 100. "
                "Sample/compartment/coaching uploads are excluded; Exact Repetition and Conceptual Repetition are tracked strictly separately."
            ),
            "conceptFrequencies": freq_list[:25],
            "chapterDistribution": ch_list,
            "topicDistribution": topic_list[:40],
            "questionTypeDistribution": qtype_list,
            "patternRepetitionSummary": pattern_summary,
            "exactDuplicateClusters": exact_dup_list[:25],
            "conceptualClusters": conceptual_list[:25],
            "questionRepetitionIndex": q_rep_index[:50],
            "variationClusters": var_clusters[:25],
        }

    def select_research_candidates(
        self,
        *,
        mode: str = "HIGH MOCK",
        exam_name: str,
        subject: str,
        deleted_patterns: list[str] | None = None,
        window_years: int = 15,
        end_year: int = 2026,
        limit: int = 18,
    ) -> dict[str, Any]:
        """
        Evidence-based candidate selector supporting ALL sample-paper modes strictly from MAIN BOARD PYQs.
        Attaches full separated Exact vs Conceptual historical appearance records on each candidate.
        """
        win_yrs = max(3, min(int(window_years or 15), 25))
        win_end = int(end_year or 2026)
        win_start = win_end - win_yrs + 1

        all_rows = self.list_questions(exam_name=exam_name, subject=subject, source_kind="verified_pyq", limit=1500)
        rows = [
            r for r in all_rows
            if r.get("verificationStatus") != "rejected"
            and (r.get("paperCategory") or "main_board") == "main_board"
            and (not r.get("examYear") or (win_start <= int(r["examYear"]) <= win_end))
            and not r.get("needsManualReview")
            and not contains_hindi_text(r.get("questionText") or "")
        ]
        if not rows:
            return {"candidates": [], "omittedDeletedCount": 0, "mode": mode}

        del_res = [re.compile(p, re.IGNORECASE) for p in (deleted_patterns or [])]
        ex_groups: dict[str, list[dict[str, Any]]] = {}
        con_groups: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            ex_groups.setdefault(r.get("exactClusterId") or r["clusterId"], []).append(r)
            con_groups.setdefault(r.get("conceptualClusterId") or r["clusterId"], []).append(r)

        mode_up = str(mode or "HIGH MOCK").upper()

        def _score_row(r: dict[str, Any]) -> tuple[float, int]:
            txt = (r.get("questionText") or "").lower()
            qtype = (r.get("questionType") or "").lower()
            diff = (r.get("difficulty") or "Medium").lower()
            ecid = r.get("exactClusterId") or r["clusterId"]
            ccid = r.get("conceptualClusterId") or ecid
            ex_cnt = len(ex_groups.get(ecid, []))
            con_cnt = len([m for m in con_groups.get(ccid, []) if (m.get("exactClusterId") or m["clusterId"]) != ecid])
            ex_yrs = len({m["examYear"] for m in ex_groups.get(ecid, []) if m.get("examYear")})
            con_yrs = len({m["examYear"] for m in con_groups.get(ccid, []) if m.get("examYear")})
            ver_bonus = 2.0 if r.get("verificationStatus") == "verified" else 0.0

            if "REPEATED" in mode_up:
                return (ex_yrs * 14.0 + ex_cnt * 6.0 + con_yrs * 4.0 + ver_bonus, r.get("examYear") or 0)
            if "CONCEPTUAL" in mode_up:
                return (con_yrs * 10.0 + con_cnt * 5.0 + (4.0 if any(k in txt for k in ("explain", "why", "state", "derive", "interpret")) else 0.0) + ver_bonus, r.get("examYear") or 0)
            if "PREDICTED" in mode_up:
                recency = 4.0 if (r.get("examYear") or 0) >= (win_end - 3) else 1.0
                return ((ex_yrs + con_yrs) * 6.0 + recency + ver_bonus, r.get("examYear") or 0)
            if "COMPETENCY" in mode_up:
                comp_hits = sum(1 for kw in ("assertion", "reason", "case", "explain", "why", "justify", "deduce", "graph", "application", "real") if kw in txt or kw in qtype)
                return (comp_hits * 5.0 + ver_bonus + ex_yrs + con_yrs, r.get("examYear") or 0)
            if "NUMERICAL" in mode_up or "MULTI-STEP" in mode_up:
                num_hits = sum(1 for kw in ("calculate", "evaluate", "find", "determine", "solve", "integrate", "differentiate", "derive", "compute") if kw in txt)
                digit_bonus = 3.0 if re.search(r"\d", txt) else 0.0
                return (num_hits * 4.0 + digit_bonus + ver_bonus + float(r.get("marks") or 1), r.get("examYear") or 0)
            if "RANK" in mode_up or "BOOSTER" in mode_up:
                diff_bonus = 8.0 if "hard" in diff else (3.0 if float(r.get("marks") or 1) >= 4 else 0.0)
                return (diff_bonus + ver_bonus + float(r.get("marks") or 1), r.get("examYear") or 0)
            bal_bonus = 4.0 if "medium" in diff else 2.0
            return (bal_bonus + (ex_yrs + con_yrs) * 1.5 + ver_bonus, r.get("examYear") or 0)

        ranked = sorted(rows, key=_score_row, reverse=True)
        selected: list[dict[str, Any]] = []
        seen_clusters: set[str] = set()
        seen_concept_pairs: set[tuple[str, str]] = set()
        omitted_deleted = 0

        for r in ranked:
            q_text = r["questionText"]
            if any(dre.search(q_text) for dre in del_res):
                omitted_deleted += 1
                continue
            ecid = r.get("exactClusterId") or r["clusterId"]
            if ecid in seen_clusters:
                continue
            pair = (r["chapter"].lower(), r["topic"].lower()) if r["topic"] else (r["chapter"].lower(), r["archetypeSig"][:40])
            if "REPEATED" not in mode_up and pair in seen_concept_pairs:
                continue
            seen_clusters.add(ecid)
            seen_concept_pairs.add(pair)

            ccid = r.get("conceptualClusterId") or ecid
            ex_members = ex_groups.get(ecid, [r])
            con_members = [m for m in con_groups.get(ccid, []) if (m.get("exactClusterId") or m["clusterId"]) != ecid]
            combined = ex_members + con_members
            yrs_sorted = sorted({int(m["examYear"]) for m in combined if m.get("examYear")}, reverse=True)
            refs = [
                {
                    "year": m.get("examYear"),
                    "paperCode": m.get("paperSetCode") or "Code N/A",
                    "qNo": m.get("originalQNo") or "Q?",
                    "sourcePdf": m.get("sourcePdf") or "Upload",
                    "label": f"{m.get('examYear') or 'Year N/A'} - {m.get('paperSetCode') or m.get('sourcePdf') or 'Set N/A'} ({m.get('originalQNo') or 'Q?'})",
                }
                for m in sorted(combined, key=lambda x: (-(x.get("examYear") or 0), x.get("paperSetCode") or ""))
            ]
            enriched = dict(r)
            enriched["historicalAppearances"] = len(combined)
            enriched["historicalYears"] = yrs_sorted
            enriched["historicalRecord"] = {
                "appearedYears": yrs_sorted,
                "totalDistinctYears": len(yrs_sorted),
                "totalPaperAppearances": len(combined),
                "exactRepetitionCount": len(ex_members),
                "conceptualRepetitionCount": len(con_members),
                "patternTag": r.get("patternTag") or derive_question_pattern_tag(q_text, r.get("questionType") or ""),
                "sourceReferences": refs,
            }
            selected.append(enriched)
            if len(selected) >= limit:
                break

        return {"candidates": selected, "omittedDeletedCount": omitted_deleted, "mode": mode}

    def select_diverse_candidates(self, *, exam_name: str, subject: str, deleted_patterns: list[str] = None, limit: int = 25) -> list[dict[str, Any]]:
        """Backwards-compatible wrapper returning diverse candidate list."""
        res = self.select_research_candidates(
            mode="HIGH MOCK",
            exam_name=exam_name,
            subject=subject,
            deleted_patterns=deleted_patterns,
            limit=limit,
        )
        return res["candidates"]

    def preview_document_extraction(
        self,
        *,
        filename: str,
        raw_bytes: bytes | None = None,
        plain_text: str = "",
        mime_type: str = "",
        exam_name: str,
        subject: str,
        exam_year: int | None = None,
        academic_session: str = "",
        paper_set_code: str = "",
        paper_category: str = "",
        page_numbers: list[int] | None = None,
        rendered_pages: dict[int, bytes] | None = None,
        llm_extract_text_fn: Callable[[str, str], list[dict[str, Any]]] | None = None,
        llm_ocr_fn: Callable[[bytes, str, str], list[dict[str, Any]]] | None = None,
        llm_page_fn: Callable[[str, bytes | None, str, str], list[dict[str, Any]]] | None = None,
    ) -> dict[str, Any]:
        """
        Stage 1 (Non-destructive Preview): Extract English-Only questions AND high-DPI diagram crops
        from bilingual Hindi+English PDF/image/text WITHOUT committing to SQLite yet.
        Returns side-by-side high-resolution page previews + cropped diagram PNGs + audit flags.
        """
        fname_low = str(filename or "").lower()
        preview_pages: list[dict[str, Any]] = []
        total_pages = 1
        ocr_used = False
        rendered_pages = dict(rendered_pages or {})

        def _attach_page_crops(items_list: list[dict[str, Any]], page_img_bytes: bytes | None) -> list[dict[str, Any]]:
            if not page_img_bytes:
                return items_list
            for it in items_list:
                bbox = it.get("diagramBBox")
                if bbox and not it.get("diagramImage"):
                    cropped = crop_png_normalized(page_img_bytes, bbox)
                    if cropped:
                        it["diagramImage"] = f"data:image/png;base64,{base64.b64encode(cropped).decode('ascii')}"
                        it["hasDiagramOrTable"] = True
            return items_list

        if plain_text.strip():
            raw_items = (
                llm_extract_text_fn(plain_text.strip(), "Text Input")
                if llm_extract_text_fn
                else fallback_extract_bilingual_page_text(plain_text.strip(), "Text Input")
            )
            audited = [audit_bilingual_english_only({**it, "pageRef": it.get("pageRef") or "Text Input"}) for it in raw_items]
            preview_pages.append(
                {
                    "pageNumber": 1,
                    "pageRef": "Text Input",
                    "originalExcerpt": plain_text.strip()[:3500],
                    "pageImagePreview": "",
                    "hasDevanagariOnOriginalPage": contains_hindi_text(plain_text),
                    "extractedQuestions": audited,
                }
            )
        elif raw_bytes or rendered_pages:
            is_pdf = fname_low.endswith(".pdf") or mime_type == "application/pdf"
            if is_pdf and PdfReader is not None and raw_bytes:
                reader = PdfReader(io.BytesIO(raw_bytes))
                total_pages = len(reader.pages)
                target_pages = (
                    [p for p in page_numbers if 1 <= p <= total_pages]
                    if page_numbers
                    else list(range(1, total_pages + 1))
                )
                sparse_pages: list[int] = []
                for p_num in target_pages:
                    p_txt = (reader.pages[p_num - 1].extract_text() or "").strip()
                    p_ref = f"Page {p_num}"
                    page_png = rendered_pages.get(p_num) or render_pdf_page_png(raw_bytes, p_num, dpi=240)
                    page_preview_url = (
                        f"data:image/png;base64,{base64.b64encode(page_png).decode('ascii')}"
                        if page_png
                        else ""
                    )

                    if llm_page_fn and page_png:
                        ocr_used = ocr_used or len(p_txt) < 60
                        raw_items = llm_page_fn(p_txt, page_png, "image/png", p_ref)
                        _attach_page_crops(raw_items, page_png)
                        audited = [audit_bilingual_english_only({**it, "pageRef": it.get("pageRef") or p_ref}) for it in raw_items]
                        preview_pages.append(
                            {
                                "pageNumber": p_num,
                                "pageRef": p_ref,
                                "originalExcerpt": p_txt[:3500] or f"[High-DPI rendered {p_ref}]",
                                "pageImagePreview": page_preview_url,
                                "hasDevanagariOnOriginalPage": contains_hindi_text(p_txt) or len(p_txt) < 60,
                                "extractedQuestions": audited,
                            }
                        )
                    elif len(p_txt) < 60:
                        sparse_pages.append(p_num)
                        if llm_ocr_fn and not page_png:
                            continue  # handled by full-PDF OCR below
                        preview_pages.append(
                            {
                                "pageNumber": p_num,
                                "pageRef": p_ref,
                                "originalExcerpt": p_txt or "[Scanned / image-based page with minimal embedded text]",
                                "pageImagePreview": page_preview_url,
                                "hasDevanagariOnOriginalPage": contains_hindi_text(p_txt),
                                "extractedQuestions": [
                                    audit_bilingual_english_only(
                                        {
                                            "originalQNo": "?",
                                            "questionText": "[SCANNED PAGE — RUN WITH GEMINI API KEY FOR MULTIMODAL OCR]",
                                            "pageRef": p_ref,
                                            "extractionConfidence": 0.1,
                                            "englishMissingOrUnreadable": True,
                                        }
                                    )
                                ],
                            }
                        )
                    else:
                        raw_items = (
                            llm_extract_text_fn(p_txt, p_ref)
                            if llm_extract_text_fn
                            else fallback_extract_bilingual_page_text(p_txt, p_ref)
                        )
                        _attach_page_crops(raw_items, page_png)
                        audited = [audit_bilingual_english_only({**it, "pageRef": it.get("pageRef") or p_ref}) for it in raw_items]
                        preview_pages.append(
                            {
                                "pageNumber": p_num,
                                "pageRef": p_ref,
                                "originalExcerpt": p_txt[:3500],
                                "pageImagePreview": page_preview_url,
                                "hasDevanagariOnOriginalPage": contains_hindi_text(p_txt),
                                "extractedQuestions": audited,
                            }
                        )

                if sparse_pages and llm_ocr_fn:
                    ocr_used = True
                    for idx_s in range(0, len(sparse_pages), 3):
                        chunk_sp = sparse_pages[idx_s : idx_s + 3]
                        p_label = f"Pages {','.join(str(x) for x in chunk_sp)}"
                        ocr_items = llm_ocr_fn(raw_bytes, "application/pdf", p_label)
                        audited = [audit_bilingual_english_only(it) for it in ocr_items]
                        preview_pages.append(
                            {
                                "pageNumber": chunk_sp[0],
                                "pageRef": p_label,
                                "originalExcerpt": f"[Multimodal OCR processed scanned {p_label} of {filename}]",
                                "pageImagePreview": "",
                                "hasDevanagariOnOriginalPage": True,
                                "extractedQuestions": audited,
                            }
                        )
            elif rendered_pages and llm_page_fn:
                ocr_used = True
                total_pages = max(rendered_pages.keys())
                for p_num in sorted(rendered_pages.keys()):
                    p_ref = f"Page {p_num}"
                    page_png = rendered_pages[p_num]
                    raw_items = llm_page_fn("", page_png, "image/png", p_ref)
                    _attach_page_crops(raw_items, page_png)
                    audited = [audit_bilingual_english_only({**it, "pageRef": it.get("pageRef") or p_ref}) for it in raw_items]
                    preview_pages.append(
                        {
                            "pageNumber": p_num,
                            "pageRef": p_ref,
                            "originalExcerpt": f"[High-DPI rendered {p_ref} of {filename}]",
                            "pageImagePreview": f"data:image/png;base64,{base64.b64encode(page_png).decode('ascii')}",
                            "hasDevanagariOnOriginalPage": True,
                            "extractedQuestions": audited,
                        }
                    )
            elif raw_bytes and llm_ocr_fn:
                ocr_used = True
                mtype = mime_type or ("application/pdf" if is_pdf else "image/png" if fname_low.endswith(".png") else "image/jpeg")
                ocr_items = llm_ocr_fn(raw_bytes, mtype, "Scanned Document")
                _attach_page_crops(ocr_items, raw_bytes if mtype.startswith("image/") else None)
                audited = [audit_bilingual_english_only(it) for it in ocr_items]
                img_prev = (
                    f"data:{mtype};base64,{base64.b64encode(raw_bytes).decode('ascii')}"
                    if mtype.startswith("image/")
                    else ""
                )
                preview_pages.append(
                    {
                        "pageNumber": 1,
                        "pageRef": "Scanned Document",
                        "originalExcerpt": f"[Multimodal OCR processed {filename}]",
                        "pageImagePreview": img_prev,
                        "hasDevanagariOnOriginalPage": True,
                        "extractedQuestions": audited,
                    }
                )

        all_extracted: list[dict[str, Any]] = []
        dev_remaining = 0
        flagged_cnt = 0
        hindi_excluded_lines = 0
        for pg in preview_pages:
            for q in pg["extractedQuestions"]:
                q["examName"] = exam_name
                q["subject"] = subject
                q["examYear"] = q.get("examYear") or exam_year
                q["academicSession"] = q.get("academicSession") or academic_session
                q["paperSetCode"] = q.get("paperSetCode") or paper_set_code
                q["sourcePdf"] = filename or "Uploaded Document"
                if q.get("containsRemainingHindi"):
                    dev_remaining += 1
                if q.get("needsManualReview"):
                    flagged_cnt += 1
                hindi_excluded_lines += int(q.get("hindiLinesStripped") or 0)
                all_extracted.append(q)

        eff_cat = detect_paper_category(filename, plain_text, paper_category)
        completed_preview = sum(1 for pg in preview_pages if pg.get("extractedQuestions"))
        failed_preview = sum(1 for pg in preview_pages if pg.get("failed"))
        needs_rev_preview = sum(1 for pg in preview_pages if any(q.get("needsManualReview") for q in (pg.get("extractedQuestions") or [])))
        cov_pct = round(((len(preview_pages) - failed_preview - needs_rev_preview) / max(1, total_pages)) * 100.0, 1)
        if (total_pages > len(preview_pages) or failed_preview or needs_rev_preview) and cov_pct >= 100.0:
            cov_pct = 99.9
        return {
            "sourcePdf": filename or "Uploaded Document",
            "paperCategory": eff_cat,
            "excludedFromMainFrequency": eff_cat != "main_board",
            "totalPages": total_pages,
            "testedPageCount": len(preview_pages),
            "ocrUsed": ocr_used,
            "extractedCount": len(all_extracted),
            "flaggedCount": flagged_cnt,
            "devanagariRemainingCount": dev_remaining,
            "hindiSegmentsExcluded": hindi_excluded_lines,
            "coverageSummary": {
                "totalPages": total_pages,
                "completedPages": max(0, len(preview_pages) - failed_preview - needs_rev_preview),
                "pendingPages": max(0, total_pages - len(preview_pages)),
                "failedPages": failed_preview,
                "needsReviewPages": needs_rev_preview,
                "coveragePercent": cov_pct,
            },
            "previewPages": preview_pages,
            "questions": all_extracted,
        }

    def commit_reviewed_questions(
        self,
        *,
        questions: list[dict[str, Any]],
        filename: str,
        board: str,
        exam_name: str,
        level_class: str = "",
        subject: str,
        exam_year: int | None = None,
        academic_session: str = "",
        paper_set_code: str = "",
        paper_category: str = "",
        raw_bytes: bytes | None = None,
        total_pages: int = 1,
        ocr_used: bool = False,
        approve_clean: bool = True,
    ) -> dict[str, Any]:
        """Stage 2: Archive original source file and commit user-approved English-only questions into SQLite PYQ Bank."""
        eff_cat = detect_paper_category(filename, "", paper_category)
        arch_path, sha_val = self.archive_source_document(filename, raw_bytes)
        store_res = self.add_questions(
            questions,
            default_board=board,
            default_exam=exam_name,
            default_level=level_class,
            default_subject=subject,
            default_session=academic_session,
            default_source_pdf=filename or "Approved Document",
            default_paper_category=eff_cat,
            archive_pdf_path=arch_path,
            file_sha256=sha_val,
            source_kind="verified_pyq",
            auto_verify_clean=approve_clean,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO ingest_jobs (
                    source_pdf, board, exam_name, subject, exam_year, paper_set_code,
                    paper_category, archive_pdf_path, file_sha256, total_pages, extracted_count, ocr_used, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    filename or "Text/Upload",
                    board,
                    exam_name,
                    subject,
                    exam_year,
                    paper_set_code,
                    eff_cat,
                    arch_path,
                    sha_val,
                    total_pages,
                    store_res["inserted"],
                    1 if ocr_used else 0,
                    time.time(),
                ),
            )
        return {
            "sourcePdf": filename or "Approved Document",
            "paperCategory": eff_cat,
            "excludedFromMainFrequency": eff_cat != "main_board",
            "archivePdfPath": arch_path,
            "totalPages": total_pages,
            "ocrUsed": ocr_used,
            "extractedCount": len(questions),
            **store_res,
        }

    def ingest_document(
        self,
        *,
        filename: str,
        raw_bytes: bytes | None = None,
        plain_text: str = "",
        mime_type: str = "",
        board: str,
        exam_name: str,
        level_class: str = "",
        subject: str,
        exam_year: int | None = None,
        academic_session: str = "",
        paper_set_code: str = "",
        paper_category: str = "",
        rendered_pages: dict[int, bytes] | None = None,
        llm_extract_text_fn: Callable[[str, str], list[dict[str, Any]]] | None = None,
        llm_ocr_fn: Callable[[bytes, str, str], list[dict[str, Any]]] | None = None,
        llm_page_fn: Callable[[str, bytes | None, str, str], list[dict[str, Any]]] | None = None,
    ) -> dict[str, Any]:
        """Direct extraction + bilingual validation + original PDF archiving + storage."""
        preview = self.preview_document_extraction(
            filename=filename,
            raw_bytes=raw_bytes,
            plain_text=plain_text,
            mime_type=mime_type,
            exam_name=exam_name,
            subject=subject,
            exam_year=exam_year,
            academic_session=academic_session,
            paper_set_code=paper_set_code,
            rendered_pages=rendered_pages,
            llm_extract_text_fn=llm_extract_text_fn,
            llm_ocr_fn=llm_ocr_fn,
            llm_page_fn=llm_page_fn,
        )
        eff_cat = detect_paper_category(filename, plain_text, paper_category)
        commit_res = self.commit_reviewed_questions(
            questions=preview["questions"],
            filename=filename,
            board=board,
            exam_name=exam_name,
            level_class=level_class,
            subject=subject,
            exam_year=exam_year,
            academic_session=academic_session,
            paper_set_code=paper_set_code,
            paper_category=eff_cat,
            raw_bytes=raw_bytes,
            total_pages=preview["totalPages"],
            ocr_used=preview["ocrUsed"],
            approve_clean=False,  # direct ingest puts clean rows into pending_review until verified
        )
        return {
            **commit_res,
            "previewPages": preview["previewPages"],
            "hindiSegmentsExcluded": preview["hindiSegmentsExcluded"],
            "devanagariRemainingCount": preview["devanagariRemainingCount"],
        }


_PDF_TOOL_BIN: str | None = None
_PDF_TOOL_TRIED = False

_OBJC_PDF_TOOL_SRC = r'''#import <Foundation/Foundation.h>
#import <PDFKit/PDFKit.h>
#import <AppKit/AppKit.h>

static NSData *pngDataFromBitmap(NSBitmapImageRep *rep) {
    return [rep representationUsingType:NSBitmapImageFileTypePNG properties:@{}];
}

int main(int argc, const char * argv[]) {
    @autoreleasepool {
        if (argc < 2) return 2;
        NSString *cmd = [NSString stringWithUTF8String:argv[1]];
        if ([cmd isEqualToString:@"pages"] && argc >= 3) {
            NSString *pdfPath = [NSString stringWithUTF8String:argv[2]];
            PDFDocument *doc = [[PDFDocument alloc] initWithURL:[NSURL fileURLWithPath:pdfPath]];
            if (!doc) return 3;
            printf("%lu\n", (unsigned long)[doc pageCount]);
            return 0;
        } else if ([cmd isEqualToString:@"render"] && argc >= 5) {
            NSString *pdfPath = [NSString stringWithUTF8String:argv[2]];
            int pageIdx = atoi(argv[3]) - 1;
            NSString *outPath = [NSString stringWithUTF8String:argv[4]];
            double dpi = (argc >= 6) ? atof(argv[5]) : 240.0;
            if (dpi < 72.0) dpi = 240.0;
            NSURL *url = [NSURL fileURLWithPath:pdfPath];
            PDFDocument *doc = [[PDFDocument alloc] initWithURL:url];
            if (!doc || pageIdx < 0 || pageIdx >= (int)[doc pageCount]) return 3;
            PDFPage *page = [doc pageAtIndex:(NSUInteger)pageIdx];
            NSRect box = [page boundsForBox:kPDFDisplayBoxCropBox];
            if (NSIsEmptyRect(box)) box = [page boundsForBox:kPDFDisplayBoxMediaBox];
            double scale = dpi / 72.0;
            NSInteger pxW = MAX(100, (NSInteger)llround(box.size.width * scale));
            NSInteger pxH = MAX(100, (NSInteger)llround(box.size.height * scale));
            NSBitmapImageRep *rep = [[NSBitmapImageRep alloc]
                initWithBitmapDataPlanes:NULL
                              pixelsWide:pxW
                              pixelsHigh:pxH
                           bitsPerSample:8
                         samplesPerPixel:4
                                hasAlpha:YES
                                isPlanar:NO
                          colorSpaceName:NSCalibratedRGBColorSpace
                             bytesPerRow:0
                            bitsPerPixel:0];
            if (!rep) return 4;
            NSGraphicsContext *ctx = [NSGraphicsContext graphicsContextWithBitmapImageRep:rep];
            [NSGraphicsContext saveGraphicsState];
            [NSGraphicsContext setCurrentContext:ctx];
            CGContextRef cg = [ctx CGContext];
            CGContextSetRGBFillColor(cg, 1.0, 1.0, 1.0, 1.0);
            CGContextFillRect(cg, CGRectMake(0, 0, pxW, pxH));
            CGContextSetInterpolationQuality(cg, kCGInterpolationHigh);
            CGContextScaleCTM(cg, scale, scale);
            [page drawWithBox:kPDFDisplayBoxCropBox toContext:cg];
            [NSGraphicsContext restoreGraphicsState];
            NSData *png = pngDataFromBitmap(rep);
            return [png writeToFile:outPath atomically:YES] ? 0 : 5;
        } else if ([cmd isEqualToString:@"crop"] && argc >= 8) {
            NSString *srcPath = [NSString stringWithUTF8String:argv[2]];
            double ymin = atof(argv[3]) / 1000.0;
            double xmin = atof(argv[4]) / 1000.0;
            double ymax = atof(argv[5]) / 1000.0;
            double xmax = atof(argv[6]) / 1000.0;
            NSString *outPath = [NSString stringWithUTF8String:argv[7]];
            NSImage *img = [[NSImage alloc] initWithContentsOfFile:srcPath];
            if (!img) return 6;
            NSBitmapImageRep *srcRep = nil;
            for (NSImageRep *r in [img representations]) {
                if ([r isKindOfClass:[NSBitmapImageRep class]]) { srcRep = (NSBitmapImageRep *)r; break; }
            }
            if (!srcRep) {
                NSData *tiff = [img TIFFRepresentation];
                srcRep = [NSBitmapImageRep imageRepWithData:tiff];
            }
            if (!srcRep) return 7;
            NSInteger W = [srcRep pixelsWide];
            NSInteger H = [srcRep pixelsHigh];
            double pad = 0.015;
            xmin = MAX(0.0, xmin - pad); ymin = MAX(0.0, ymin - pad);
            xmax = MIN(1.0, xmax + pad); ymax = MIN(1.0, ymax + pad);
            if (xmax <= xmin + 0.01 || ymax <= ymin + 0.01) return 8;
            NSInteger cx = (NSInteger)llround(xmin * W);
            NSInteger cy = (NSInteger)llround(ymin * H);
            NSInteger cw = MAX(24, (NSInteger)llround((xmax - xmin) * W));
            NSInteger ch = MAX(24, (NSInteger)llround((ymax - ymin) * H));
            if (cx + cw > W) cw = W - cx;
            if (cy + ch > H) ch = H - cy;
            CGImageRef sub = CGImageCreateWithImageInRect([srcRep CGImage], CGRectMake(cx, cy, cw, ch));
            if (!sub) return 9;
            NSBitmapImageRep *outRep = [[NSBitmapImageRep alloc] initWithCGImage:sub];
            CGImageRelease(sub);
            NSData *png = pngDataFromBitmap(outRep);
            return [png writeToFile:outPath atomically:YES] ? 0 : 10;
        }
        return 2;
    }
}
'''


def _is_boilerplate_non_question(q_text: str, orig_qno: str = "") -> bool:
    s = re.sub(r"\s+", " ", str(q_text or "")).strip()
    if not s:
        return True
    alnum = re.sub(r"[^a-zA-Z0-9]", "", s)
    has_math = any(sym in s for sym in ("=", "∫", "\\frac", "√", "²", "³", "^"))
    if len(alnum) < (6 if has_math else 10):
        return True
    if len(s) < 220 and not has_math and "?" not in s:
        low = s.lower()
        if re.match(
            r"^(?:general\s+instructions?|time\s+allowed|maximum\s+marks|this\s+question\s+paper\s+contains|"
            r"section\s*[a-e]\b|p\.t\.o\.|all\s+questions\s+are\s+compulsory|use\s+of\s+calculators|"
            r"read\s+the\s+following\s+instructions|note\s*:|for\s+visually\s+impaired)",
            low,
        ):
            return True
    return False


def _canonical_qno_parts(orig_qno: str) -> tuple[str, str, bool]:
    s = re.sub(r"\s+", " ", str(orig_qno or "")).strip()
    if not s:
        return "", "", False
    is_or = bool(re.search(r"\bOR\b", s, re.IGNORECASE))
    m_base = re.search(r"(?:Q\.?\s*|Question\s*)?(\d{1,3})\b", s, re.IGNORECASE)
    base = m_base.group(1) if m_base else ""
    m_sub = re.search(r"(?:\(([a-d]|[ivx]{1,4})\)|\.([a-d]))\s*$", s, re.IGNORECASE)
    sub = (m_sub.group(1) or m_sub.group(2) or "").lower() if m_sub else ""
    return base, sub, is_or


def _similarity_scores(t1: str, t2: str) -> tuple[float, float]:
    stop = {"the", "is", "of", "in", "and", "to", "for", "a", "an", "find", "what", "which", "on", "at", "by", "with"}
    w1 = {w for w in re.findall(r"[a-z0-9]{2,}", str(t1 or "").lower()) if w not in stop}
    w2 = {w for w in re.findall(r"[a-z0-9]{2,}", str(t2 or "").lower()) if w not in stop}
    if not w1 or not w2:
        return 0.0, 0.0
    inter = len(w1 & w2)
    jacc = inter / max(1, len(w1 | w2))
    contain = inter / max(1, min(len(w1), len(w2)))
    return jacc, contain


def _deduplicate_paper_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse same-question-number duplicates, split subparts/OR choices, and instruction noise within an extraction batch."""
    cleaned_out: list[dict[str, Any]] = []
    by_base_q: dict[str, dict[str, Any]] = {}
    for raw in items:
        q_txt = str(raw.get("questionText") or "").strip()
        oq = str(raw.get("originalQNo") or "").strip()
        if not raw.get("needsManualReview") and not contains_hindi_text(q_txt) and _is_boilerplate_non_question(q_txt, oq):
            continue
        fp = compute_fingerprint(q_txt)
        base, sub, is_or = _canonical_qno_parts(oq)
        src = str(raw.get("sourcePdf") or "").strip()
        key_base = f"{src}::{base}" if base else ""

        matched = None
        # Check exact fingerprint first
        for ex in cleaned_out:
            if ex.get("_fp") == fp:
                matched = ex
                break
        # Check same canonical Q-number within same source PDF
        if matched is None and key_base and key_base in by_base_q:
            matched = by_base_q[key_base]
        # Check unnumbered high-overlap duplicate
        if matched is None and not base:
            for ex in cleaned_out:
                if str(ex.get("sourcePdf") or "").strip() != src:
                    continue
                jacc, contain = _similarity_scores(q_txt, ex.get("questionText") or "")
                if jacc >= 0.70 or (contain >= 0.85 and min(len(q_txt), len(ex.get("questionText") or "")) >= 20):
                    matched = ex
                    break

        if matched is not None:
            ex_txt = str(matched.get("questionText") or "").strip()
            jacc, contain = _similarity_scores(q_txt, ex_txt)
            if fp == matched.get("_fp") or jacc >= 0.55 or contain >= 0.80:
                if len(q_txt) > len(ex_txt) + 15:
                    matched["questionText"] = q_txt
                    matched["_fp"] = fp
                if not matched.get("options") and raw.get("options"):
                    matched["options"] = raw.get("options")
                if not matched.get("diagramImage") and raw.get("diagramImage"):
                    matched["diagramImage"] = raw.get("diagramImage")
                    matched["hasDiagramOrTable"] = True
            elif is_or or re.match(r"^\s*OR\b", q_txt, re.IGNORECASE):
                if "[OR]" not in ex_txt and q_txt[:40].lower() not in ex_txt.lower():
                    matched["questionText"] = f"{ex_txt}\n[OR]\n{q_txt}"
            elif sub or len(ex_txt) < 800:
                tag = f"({sub}) " if sub and not q_txt.lstrip().startswith("(") else ""
                if q_txt[:40].lower() not in ex_txt.lower():
                    matched["questionText"] = f"{ex_txt}\n{tag}{q_txt}"
            continue

        entry = {**raw, "_fp": fp}
        cleaned_out.append(entry)
        if key_base:
            by_base_q[key_base] = entry

    for e in cleaned_out:
        e.pop("_fp", None)
    return cleaned_out


def _get_native_pdf_tool() -> str | None:
    """Compile and cache a tiny macOS PDFKit/CoreGraphics high-DPI renderer + cropper if clang is present."""
    global _PDF_TOOL_BIN, _PDF_TOOL_TRIED
    if _PDF_TOOL_TRIED:
        return _PDF_TOOL_BIN if (_PDF_TOOL_BIN and os.path.exists(_PDF_TOOL_BIN)) else None
    _PDF_TOOL_TRIED = True
    tmp_dir = Path(tempfile.gettempdir()) / "exampoint_pdf_tool_cache"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    bin_path = tmp_dir / "exampoint_pdf_tool_v2"
    if bin_path.exists() and os.access(bin_path, os.X_OK):
        _PDF_TOOL_BIN = str(bin_path)
        return _PDF_TOOL_BIN
    src_path = tmp_dir / "exampoint_pdf_tool_v2.m"
    src_path.write_text(_OBJC_PDF_TOOL_SRC, encoding="utf-8")
    try:
        res = subprocess.run(
            [
                "clang",
                "-O2",
                "-fobjc-arc",
                f"-fmodules-cache-path={tmp_dir}",
                "-framework",
                "Foundation",
                "-framework",
                "PDFKit",
                "-framework",
                "AppKit",
                str(src_path),
                "-o",
                str(bin_path),
            ],
            capture_output=True,
            text=True,
            timeout=25,
        )
        if res.returncode == 0 and bin_path.exists():
            _PDF_TOOL_BIN = str(bin_path)
            return _PDF_TOOL_BIN
    except Exception:
        pass
    return None


def count_pdf_pages_native(pdf_bytes: bytes) -> int:
    """Dynamically determine total PDF page count via native macOS PDFKit when pypdf cannot."""
    tool = _get_native_pdf_tool()
    if not tool or not pdf_bytes:
        return 0
    try:
        with tempfile.TemporaryDirectory() as d:
            pdf_p = os.path.join(d, "doc.pdf")
            Path(pdf_p).write_bytes(pdf_bytes)
            r = subprocess.run([tool, "pages", pdf_p], capture_output=True, text=True, timeout=15)
            if r.returncode == 0 and r.stdout.strip().isdigit():
                return int(r.stdout.strip())
    except Exception:
        pass
    return 0


def render_pdf_page_png(pdf_bytes: bytes, page_num: int, dpi: int = 240) -> bytes | None:
    """Render a 1-based PDF page cleanly onto crisp white PNG bytes at high DPI."""
    tool = _get_native_pdf_tool()
    if not tool or not pdf_bytes or page_num < 1:
        return None
    try:
        with tempfile.TemporaryDirectory() as d:
            pdf_p = os.path.join(d, "doc.pdf")
            png_p = os.path.join(d, f"p{page_num}.png")
            Path(pdf_p).write_bytes(pdf_bytes)
            r = subprocess.run(
                [tool, "render", pdf_p, str(page_num), png_p, str(dpi)],
                capture_output=True,
                timeout=20,
            )
            if r.returncode == 0 and os.path.exists(png_p):
                return Path(png_p).read_bytes()
    except Exception:
        return None
    return None


def crop_png_normalized(img_bytes: bytes, bbox: list[Any] | tuple[Any, ...]) -> bytes | None:
    """Crop normalized [ymin, xmin, ymax, xmax] (0..1000) out of PNG/JPEG bytes cleanly."""
    tool = _get_native_pdf_tool()
    if not tool or not img_bytes or not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        return None
    try:
        ymin, xmin, ymax, xmax = [float(x) for x in bbox]
        if ymax <= ymin + 10 or xmax <= xmin + 10:
            return None
        with tempfile.TemporaryDirectory() as d:
            src_p = os.path.join(d, "src.img")
            out_p = os.path.join(d, "crop.png")
            Path(src_p).write_bytes(img_bytes)
            r = subprocess.run(
                [tool, "crop", src_p, str(ymin), str(xmin), str(ymax), str(xmax), out_p],
                capture_output=True,
                timeout=15,
            )
            if r.returncode == 0 and os.path.exists(out_p):
                return Path(out_p).read_bytes()
    except Exception:
        return None
    return None


def decode_base64_payload(data_url_or_b64: str) -> tuple[bytes, str]:
    s = str(data_url_or_b64 or "").strip()
    mime = ""
    if s.startswith("data:") and ";base64," in s:
        header, b64_part = s.split(";base64,", 1)
        mime = header[5:]
        s = b64_part
    return base64.b64decode(s), mime
