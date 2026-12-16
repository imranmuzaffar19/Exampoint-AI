"""
Verified Historical PYQ Question Bank, Document/OCR Ingestion & Repetition Intelligence Engine.

Uses Python stdlib sqlite3 + pypdf (optional Gemini Vision fallback for scanned/image PDFs)
to store authentic past-paper questions with strict source traceability, structural & semantic
deduplication, repetition classification, and evidence-backed frequency calculation.
"""

from __future__ import annotations

import base64
from difflib import SequenceMatcher
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3
import time
from typing import Any, Callable

try:
    from pypdf import PdfReader  # type: ignore
except ImportError:  # pragma: no cover
    PdfReader = None


DEFAULT_DB_PATH = Path(__file__).resolve().parent / "exampoint_pyq.db"

REPETITION_CLASSES = (
    "Exact Repeated",
    "Modified Wording",
    "Repeated Archetype",
    "Repeated Concept",
    "Formula Application",
    "New AI Practice",
)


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
    seq = SequenceMatcher(None, sa[:500], sb[:500]).ratio()
    jac = jaccard_similarity(sa, sb)
    return max(seq, jac)


def classify_repetition(candidate_text: str, candidate_chapter: str, candidate_topic: str, existing_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare a question against verified historical questions using text & mathematical structure."""
    c_fp = compute_fingerprint(candidate_text)
    best: dict[str, Any] | None = None
    best_score = 0.0
    best_kind = "New AI Practice"

    for row in existing_rows:
        r_text = str(row.get("questionText") or row.get("question_text") or "")
        if not r_text:
            continue
        if c_fp == (row.get("fingerprint") or compute_fingerprint(r_text)):
            return {
                "classification": "Exact Repeated",
                "similarity": 1.0,
                "matchedId": row.get("id"),
                "matchedClusterId": row.get("clusterId") or row.get("cluster_id"),
                "matchedYear": row.get("examYear") or row.get("exam_year"),
                "matchedSet": row.get("paperSetCode") or row.get("paper_set_code") or "",
                "matchedSource": row.get("sourcePdf") or row.get("source_pdf") or "",
            }
        tok_sim = jaccard_similarity(candidate_text, r_text)
        str_sim = structural_similarity(candidate_text, r_text)
        score = max(tok_sim, 0.92 * str_sim)
        if score > best_score:
            best_score = score
            best = row
            if tok_sim >= 0.78:
                best_kind = "Modified Wording"
            elif str_sim >= 0.72:
                best_kind = "Repeated Archetype"
            elif candidate_chapter and str(row.get("chapter") or "").lower() == candidate_chapter.lower():
                if candidate_topic and str(row.get("topic") or "").lower() == candidate_topic.lower():
                    best_kind = "Repeated Concept"
                elif re.search(r"formula|law|ohm|bayes|gauss|integral|derivative|determinant|matrix", r_text, re.I):
                    best_kind = "Formula Application"

    if best and best_score >= 0.62:
        return {
            "classification": best_kind,
            "similarity": round(best_score, 3),
            "matchedId": best.get("id"),
            "matchedClusterId": best.get("clusterId") or best.get("cluster_id"),
            "matchedYear": best.get("examYear") or best.get("exam_year"),
            "matchedSet": best.get("paperSetCode") or best.get("paper_set_code") or "",
            "matchedSource": best.get("sourcePdf") or best.get("source_pdf") or "",
        }
    return {
        "classification": "New AI Practice",
        "similarity": round(best_score, 3),
        "matchedId": None,
        "matchedClusterId": None,
        "matchedYear": None,
        "matchedSet": "",
        "matchedSource": "",
    }


class PyqBank:
    """Centralized SQLite-backed Verified Historical Question Bank."""

    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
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
                    paper_set_code TEXT DEFAULT '',
                    question_text TEXT NOT NULL,
                    marks REAL DEFAULT 1,
                    question_type TEXT DEFAULT 'Subjective',
                    difficulty TEXT DEFAULT 'Medium',
                    source_pdf TEXT DEFAULT '',
                    page_ref TEXT DEFAULT '',
                    verified_answer TEXT DEFAULT '',
                    solution_text TEXT DEFAULT '',
                    options_json TEXT DEFAULT '[]',
                    fingerprint TEXT NOT NULL,
                    archetype_sig TEXT NOT NULL,
                    cluster_id TEXT NOT NULL,
                    repetition_kind TEXT DEFAULT 'Exact',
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
                    total_pages INTEGER DEFAULT 1,
                    extracted_count INTEGER DEFAULT 0,
                    ocr_used INTEGER DEFAULT 0,
                    created_at REAL NOT NULL
                );
                """
            )

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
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
            "paperSetCode": row["paper_set_code"],
            "questionText": row["question_text"],
            "marks": row["marks"],
            "questionType": row["question_type"],
            "difficulty": row["difficulty"],
            "sourcePdf": row["source_pdf"],
            "pageRef": row["page_ref"],
            "verifiedAnswer": row["verified_answer"],
            "solutionText": row["solution_text"],
            "options": json.loads(row["options_json"] or "[]"),
            "fingerprint": row["fingerprint"],
            "archetypeSig": row["archetype_sig"],
            "clusterId": row["cluster_id"],
            "repetitionKind": row["repetition_kind"],
            "sourceKind": row["source_kind"],
            "createdAt": row["created_at"],
        }

    def list_questions(
        self,
        *,
        exam_name: str = "",
        subject: str = "",
        chapter: str = "",
        source_kind: str = "",
        limit: int = 200,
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
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM questions {where_sql} ORDER BY COALESCE(exam_year, 0) DESC, id DESC LIMIT ?"
        params.append(max(1, min(int(limit), 1000)))
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def add_questions(
        self,
        items: list[dict[str, Any]],
        *,
        default_board: str = "",
        default_exam: str = "",
        default_level: str = "",
        default_subject: str = "",
        default_source_pdf: str = "",
        source_kind: str = "verified_pyq",
    ) -> dict[str, Any]:
        """Insert structured questions into the bank with deduplication & variation clustering."""
        existing = self.list_questions(exam_name=default_exam, subject=default_subject, source_kind="verified_pyq", limit=500)
        inserted = 0
        duplicates_linked = 0
        added_ids: list[int] = []
        now = time.time()

        with self._connect() as conn:
            for item in items:
                q_text = str(item.get("questionText") or item.get("question_text") or "").strip()
                if len(q_text) < 8:
                    continue
                fp = compute_fingerprint(q_text)
                sig = compute_structural_signature(q_text)
                chapter = str(item.get("chapter") or "").strip()
                topic = str(item.get("topic") or "").strip()
                subtopic = str(item.get("subtopic") or "").strip()
                exam_year = item.get("examYear") or item.get("exam_year")
                try:
                    exam_year = int(exam_year) if exam_year not in (None, "", 0) else None
                except (TypeError, ValueError):
                    exam_year = None
                set_code = str(item.get("paperSetCode") or item.get("paper_set_code") or "").strip()
                src_pdf = str(item.get("sourcePdf") or item.get("source_pdf") or default_source_pdf).strip()
                page_ref = str(item.get("pageRef") or item.get("page_ref") or "").strip()

                # Skip exact duplicate from same year & set
                dup_row = conn.execute(
                    "SELECT id FROM questions WHERE fingerprint = ? AND COALESCE(exam_year, -1) = ? AND COALESCE(paper_set_code, '') = ?",
                    (fp, exam_year if exam_year is not None else -1, set_code),
                ).fetchone()
                if dup_row:
                    duplicates_linked += 1
                    continue

                match = classify_repetition(q_text, chapter, topic, existing)
                cluster_id = match.get("matchedClusterId") or f"clu_{fp[:12]}"
                rep_kind = match["classification"] if match.get("matchedClusterId") else (
                    "Exact" if source_kind == "verified_pyq" else "New AI Practice"
                )
                if match.get("matchedClusterId"):
                    duplicates_linked += 1

                cur = conn.execute(
                    """
                    INSERT INTO questions (
                        board, exam_name, level_class, subject, chapter, topic, subtopic,
                        exam_year, paper_set_code, question_text, marks, question_type, difficulty,
                        source_pdf, page_ref, verified_answer, solution_text, options_json,
                        fingerprint, archetype_sig, cluster_id, repetition_kind, source_kind, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        set_code,
                        q_text,
                        float(item.get("marks") or 1),
                        str(item.get("questionType") or item.get("type") or "Subjective").strip(),
                        str(item.get("difficulty") or "Medium").strip(),
                        src_pdf,
                        page_ref,
                        str(item.get("verifiedAnswer") or item.get("correctAnswer") or "").strip(),
                        str(item.get("solutionText") or item.get("stepByStepSolution") or "").strip(),
                        json.dumps(item.get("options") or [], ensure_ascii=False),
                        fp,
                        sig,
                        cluster_id,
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
                        "questionText": q_text,
                        "chapter": chapter,
                        "topic": topic,
                        "examYear": exam_year,
                        "paperSetCode": set_code,
                        "sourcePdf": src_pdf,
                    }
                )

        return {
            "inserted": inserted,
            "duplicatesOrVariationsLinked": duplicates_linked,
            "insertedIds": added_ids,
        }

    def analyze_evidence(self, *, exam_name: str, subject: str) -> dict[str, Any]:
        """Compute strictly verified frequencies and appearances; never invent statistics."""
        rows = self.list_questions(exam_name=exam_name, subject=subject, source_kind="verified_pyq", limit=1000)
        distinct_papers = {
            (r["examYear"], r["paperSetCode"] or r["sourcePdf"] or "default")
            for r in rows
            if r.get("examYear")
        }
        paper_count = len(distinct_papers)

        if len(rows) < 3 or paper_count < 2:
            return {
                "sufficientData": False,
                "status": "Insufficient historical data",
                "verifiedQuestionCount": len(rows),
                "verifiedPaperCount": paper_count,
                "calculationMethod": (
                    "Frequency % = (Distinct verified historical papers featuring the concept / Total ingested historical papers). "
                    f"Currently {len(rows)} verified question(s) across {paper_count} year/paper(s) exist in the Question Bank — upload PDFs/images or structured PYQs to enable verified frequency metrics."
                ),
                "conceptFrequencies": [],
                "chapterDistribution": [],
                "variationClusters": [],
            }

        # Group by topic/concept and by cluster
        concept_years: dict[str, dict[int, set[str]]] = {}
        chapter_counts: dict[str, dict[str, Any]] = {}
        clusters: dict[str, list[dict[str, Any]]] = {}

        for r in rows:
            concept_key = r["topic"] or r["chapter"] or "Uncategorized"
            yr = r.get("examYear")
            if yr:
                concept_years.setdefault(concept_key, {}).setdefault(int(yr), set()).add(r.get("paperSetCode") or r.get("sourcePdf") or "Main")
            ch_key = r["chapter"] or "General"
            c_rec = chapter_counts.setdefault(ch_key, {"chapter": ch_key, "questions": 0, "totalMarks": 0.0, "years": set()})
            c_rec["questions"] += 1
            c_rec["totalMarks"] += float(r.get("marks") or 0)
            if yr:
                c_rec["years"].add(int(yr))
            clusters.setdefault(r["clusterId"], []).append(r)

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
                    "calculationNote": f"{total_app} verified appearance year(s) across {paper_count} documented papers",
                }
            )
        freq_list.sort(key=lambda x: (-x["totalVerifiedAppearances"], x["concept"]))

        ch_list = [
            {
                "chapter": c["chapter"],
                "questionCount": c["questions"],
                "totalMarks": round(c["totalMarks"], 1),
                "yearsSeen": sorted(c["years"]),
            }
            for c in sorted(chapter_counts.values(), key=lambda x: (-x["totalMarks"], -x["questions"]))
        ]

        var_clusters = []
        for cid, members in clusters.items():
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
                                "pageRef": m["pageRef"],
                                "kind": m["repetitionKind"],
                                "text": m["questionText"],
                            }
                            for m in members
                        ],
                    }
                )

        return {
            "sufficientData": True,
            "status": "Evidence Verified",
            "verifiedQuestionCount": len(rows),
            "verifiedPaperCount": paper_count,
            "calculationMethod": (
                "Frequency % = (Verified distinct appearance years or sets / Total documented papers in the Verified Historical Question Bank) × 100. "
                "No estimated or invented percentages are shown."
            ),
            "conceptFrequencies": freq_list[:20],
            "chapterDistribution": ch_list,
            "variationClusters": var_clusters[:20],
        }

    def select_diverse_candidates(self, *, exam_name: str, subject: str, deleted_patterns: list[str] = None, limit: int = 25) -> list[dict[str, Any]]:
        """Select non-redundant verified historical PYQs prioritized by appearance count and chapter diversity."""
        rows = self.list_questions(exam_name=exam_name, subject=subject, source_kind="verified_pyq", limit=500)
        if not rows:
            return []
        del_res = [re.compile(p, re.IGNORECASE) for p in (deleted_patterns or [])]
        cluster_counts: dict[str, int] = {}
        for r in rows:
            cluster_counts[r["clusterId"]] = cluster_counts.get(r["clusterId"], 0) + 1

        ranked = sorted(
            rows,
            key=lambda r: (-cluster_counts.get(r["clusterId"], 1), -(r.get("examYear") or 0)),
        )
        selected: list[dict[str, Any]] = []
        seen_clusters: set[str] = set()
        seen_concept_pairs: set[tuple[str, str]] = set()
        for r in ranked:
            q_text = r["questionText"]
            if any(dre.search(q_text) for dre in del_res):
                continue
            cid = r["clusterId"]
            if cid in seen_clusters:
                continue
            pair = (r["chapter"].lower(), r["topic"].lower()) if r["topic"] else (r["chapter"].lower(), r["archetypeSig"][:40])
            if pair in seen_concept_pairs:
                continue
            seen_clusters.add(cid)
            seen_concept_pairs.add(pair)
            selected.append(r)
            if len(selected) >= limit:
                break
        return selected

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
        paper_set_code: str = "",
        llm_extract_text_fn: Callable[[str, str], list[dict[str, Any]]] | None = None,
        llm_ocr_fn: Callable[[bytes, str, str], list[dict[str, Any]]] | None = None,
    ) -> dict[str, Any]:
        """
        Extract structured historical questions from a PDF (via pypdf + OCR fallback),
        image (via multimodal OCR), or plain pasted paper text, then store in SQLite.
        """
        extracted_items: list[dict[str, Any]] = []
        total_pages = 1
        ocr_used = False
        fname_low = str(filename or "").lower()

        if plain_text.strip() and llm_extract_text_fn:
            extracted_items = llm_extract_text_fn(plain_text.strip(), "Pasted/Text Input")
        elif raw_bytes:
            is_pdf = fname_low.endswith(".pdf") or mime_type == "application/pdf"
            if is_pdf and PdfReader is not None:
                reader = PdfReader(io.BytesIO(raw_bytes))
                total_pages = len(reader.pages)
                sparse_pages = 0
                page_texts: list[tuple[int, str]] = []
                for idx, page in enumerate(reader.pages, 1):
                    txt = (page.extract_text() or "").strip()
                    if len(txt) < 80:
                        sparse_pages += 1
                    else:
                        page_texts.append((idx, txt))

                if page_texts and llm_extract_text_fn:
                    for p_num, p_txt in page_texts:
                        qs = llm_extract_text_fn(p_txt, f"Page {p_num}")
                        for q in qs:
                            q.setdefault("pageRef", f"Page {p_num}")
                        extracted_items.extend(qs)

                if (sparse_pages == total_pages or len(extracted_items) == 0) and llm_ocr_fn:
                    ocr_used = True
                    qs = llm_ocr_fn(raw_bytes, "application/pdf", f"PDF 1-{total_pages}")
                    extracted_items.extend(qs)
            elif is_pdf and llm_ocr_fn:
                ocr_used = True
                extracted_items = llm_ocr_fn(raw_bytes, "application/pdf", "PDF")
            elif llm_ocr_fn:
                ocr_used = True
                mtype = mime_type or ("image/png" if fname_low.endswith(".png") else "image/jpeg")
                extracted_items = llm_ocr_fn(raw_bytes, mtype, "Image 1")

        # Fallback regex splitter if plain text given without LLM callback
        if not extracted_items and plain_text.strip():
            chunks = re.split(r"(?:^|\n)\s*(?:Q\.?\s*\d+[.)]|\d+[.)])\s+", plain_text.strip())
            for chunk in chunks:
                c = chunk.strip()
                if len(c) >= 12:
                    extracted_items.append(
                        {
                            "questionText": c,
                            "pageRef": "Text Input",
                            "examYear": exam_year,
                            "paperSetCode": paper_set_code,
                        }
                    )

        for item in extracted_items:
            if exam_year and not item.get("examYear"):
                item["examYear"] = exam_year
            if paper_set_code and not item.get("paperSetCode"):
                item["paperSetCode"] = paper_set_code
            item.setdefault("sourcePdf", filename or "Uploaded Document")

        store_res = self.add_questions(
            extracted_items,
            default_board=board,
            default_exam=exam_name,
            default_level=level_class,
            default_subject=subject,
            default_source_pdf=filename or "Uploaded Document",
            source_kind="verified_pyq",
        )

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO ingest_jobs (source_pdf, board, exam_name, subject, exam_year, paper_set_code, total_pages, extracted_count, ocr_used, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    filename or "Text/Upload",
                    board,
                    exam_name,
                    subject,
                    exam_year,
                    paper_set_code,
                    total_pages,
                    store_res["inserted"],
                    1 if ocr_used else 0,
                    time.time(),
                ),
            )

        return {
            "sourcePdf": filename or "Text/Upload",
            "totalPages": total_pages,
            "ocrUsed": ocr_used,
            "extractedCount": len(extracted_items),
            **store_res,
        }


def decode_base64_payload(data_url_or_b64: str) -> tuple[bytes, str]:
    s = str(data_url_or_b64 or "").strip()
    mime = ""
    if s.startswith("data:") and ";base64," in s:
        header, b64_part = s.split(";base64,", 1)
        mime = header[5:]
        s = b64_part
    return base64.b64decode(s), mime
