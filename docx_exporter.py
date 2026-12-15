"""
Pure-Python OOXML (.docx) exporter & comprehensive math-symbol normalizer for Exampoint AI.

Generates an authentic two-part Microsoft Word (.docx) document with zero
third-party dependencies:
  Part 1: Official Board Question Paper Booklet (header, instructions,
          chapter/unit weightage summary, sections, numbered questions with
          [Marks] and OR internal choices)
  Part 2: Official Marking Scheme & Solutions (starts on a new page)
"""

import io
import re
from xml.sax.saxutils import escape as xml_escape
import zipfile


CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>
"""

RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
"""

DOCUMENT_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>
"""

STYLES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults>
    <w:rPrDefault>
      <w:rPr>
        <w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/>
        <w:sz w:val="22"/>
        <w:szCs w:val="22"/>
      </w:rPr>
    </w:rPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
    <w:pPr><w:spacing w:after="100" w:line="260" w:lineRule="auto"/></w:pPr>
  </w:style>
</w:styles>
"""

_SUPERSCRIPTS = str.maketrans("0123456789+-n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ")
_SUBSCRIPTS = str.maketrans("0123456789+-", "₀₁₂₃₄₅₆₇₈₉₊₋")

_LATEX_SYMBOL_MAP = [
    (r"\\times\b", "×"),
    (r"\\div\b", "÷"),
    (r"\\cdot\b", "·"),
    (r"\\pm\b", "±"),
    (r"\\mp\b", "∓"),
    (r"\\leq\b|\\le\b", "≤"),
    (r"\\geq\b|\\ge\b", "≥"),
    (r"\\neq\b|\\ne\b", "≠"),
    (r"\\approx\b", "≈"),
    (r"\\equiv\b", "≡"),
    (r"\\propto\b", "∝"),
    (r"\\infty\b", "∞"),
    (r"\\rightarrow\b|\\to\b", "→"),
    (r"\\leftarrow\b", "←"),
    (r"\\leftrightarrow\b", "↔"),
    (r"\\Rightarrow\b|\\implies\b", "⇒"),
    (r"\\Leftrightarrow\b|\\iff\b", "⇔"),
    (r"\\degree\b|\^\\circ\b|\\circ\b", "°"),
    (r"\\therefore\b", "∴"),
    (r"\\because\b", "∵"),
    (r"\\forall\b", "∀"),
    (r"\\exists\b", "∃"),
    (r"\\notin\b", "∉"),
    (r"\\in\b", "∈"),
    (r"\\subseteq\b", "⊆"),
    (r"\\subset\b", "⊂"),
    (r"\\cup\b", "∪"),
    (r"\\cap\b", "∩"),
    (r"\\emptyset\b|\\varnothing\b", "∅"),
    (r"\\triangle\b", "△"),
    (r"\\angle\b", "∠"),
    (r"\\perp\b", "⊥"),
    (r"\\parallel\b", "∥"),
    (r"\\cong\b", "≅"),
    (r"\\sim\b", "∼"),
    (r"\\pi\b", "π"),
    (r"\\theta\b", "θ"),
    (r"\\alpha\b", "α"),
    (r"\\beta\b", "β"),
    (r"\\gamma\b", "γ"),
    (r"\\delta\b", "δ"),
    (r"\\Delta\b", "Δ"),
    (r"\\lambda\b", "λ"),
    (r"\\mu\b", "μ"),
    (r"\\nu\b", "ν"),
    (r"\\rho\b", "ρ"),
    (r"\\sigma\b", "σ"),
    (r"\\phi\b|\\varphi\b", "φ"),
    (r"\\omega\b", "ω"),
    (r"\\Omega\b", "Ω"),
    (r"\\epsilon\b|\\varepsilon\b", "ε"),
    (r"\\tau\b", "τ"),
    (r"\\nabla\b", "∇"),
    (r"\\int\b", "∫"),
    (r"\\sum\b", "∑"),
    (r"\\partial\b", "∂"),
    (r"\\(sin|cos|tan|cot|sec|csc|log|ln|lim|max|min)\b", r"\1"),
    (r"\\left\b|\\right\b", ""),
    (r"\\(?:quad|qquad)\b", "  "),
    (r"\\[,;:!]", " "),
    (r"\\%", "%"),
    (r"\\&", "&"),
]


def repair_json_latex_escapes(raw_text: str) -> str:
    """Escape raw LaTeX backslashes inside JSON text before json.loads()."""
    raw_text = re.sub(
        r'(?<!\\)\\('
        r'times|theta|tau|tan|to|triangle|textbf|textit|text|therefore|top|tilde|'
        r'frac|forall|flat|fbox|'
        r'beta|binom|bar|big|Big|bullet|boxed|because|begin|bot|'
        r'rho|right|rightarrow|Rightarrow|rangle|rceil|rfloor|rm|'
        r'neq|ne|nu|nabla|notin|ni|natural|newline|nmid'
        r')\b',
        r'\\\\\1',
        raw_text,
    )
    raw_text = re.sub(r'(?<!\\)\\(?!(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))', r'\\\\', raw_text)
    return raw_text


def normalize_math_text(text: str) -> str:
    """Convert raw/corrupted LaTeX or caret notation into clean, readable arithmetic & Unicode math."""
    if text is None:
        return ""
    s = str(text)

    # Recover control characters accidentally produced by unescaped JSON \t, \f, \b, \r, \n in LaTeX
    tab_map = {
        "imes": "×", "heta": "θ", "au": "τ", "an": "tan", "o": "→",
        "riangle": "△", "herefore": "∴", "ext": "", "extbf": "", "extit": "",
    }
    s = re.sub(
        r"\x09(imes|heta|au|an\b|o\b|riangle|herefore|extbf|extit|ext)",
        lambda m: tab_map.get(m.group(1), m.group(1)),
        s,
    )
    s = re.sub(r"\x0c(rac)\b", lambda _: r"\frac", s)
    s = re.sub(r"\x0c(orall)\b", "∀", s)
    s = re.sub(r"\x08(eta)\b", "β", s)
    s = re.sub(r"\x08(ecause)\b", "∵", s)
    s = re.sub(r"\x08(inom)\b", lambda _: r"\binom", s)
    s = re.sub(
        r"\x0d(ho|ightarrow|ight)",
        lambda m: {"ho": "ρ", "ightarrow": "→", "ight": ""}[m.group(1)],
        s,
    )
    s = re.sub(r"\x0a(otin|eq|abla|u)\b", lambda m: {"otin": "∉", "eq": "≠", "abla": "∇", "u": "ν"}[m.group(1)], s)

    # Strip $...$ or $$...$$ delimiters
    s = re.sub(r"\$\$([^$]+)\$\$", r"\1", s)
    s = re.sub(r"\$([^$\n]+)\$", r"\1", s)

    # Convert \binom{n}{r} -> C(n, r)
    s = re.sub(r"\\binom\s*\{([^{}]+)\}\s*\{([^{}]+)\}", r"C(\1, \2)", s)

    # Convert \frac{a}{b} (handles nested braces up to 3 levels)
    for _ in range(3):
        s = re.sub(
            r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}",
            lambda m: f"{m.group(1)}/{m.group(2)}"
            if re.fullmatch(r"[A-Za-z0-9.π]+", m.group(1).strip()) and re.fullmatch(r"[A-Za-z0-9.π]+", m.group(2).strip())
            else f"({m.group(1)})/({m.group(2)})",
            s,
        )

    # Convert \sqrt[n]{x} and \sqrt{x}
    s = re.sub(r"\\sqrt\s*\[([^\]]+)\]\s*\{([^{}]+)\}", r"(\2)^(1/\1)", s)
    s = re.sub(
        r"\\sqrt\s*\{([^{}]+)\}",
        lambda m: f"√{m.group(1)}" if re.fullmatch(r"[A-Za-z0-9]+", m.group(1).strip()) else f"√({m.group(1)})",
        s,
    )

    # Convert \vec{E}, \hat{i}, \bar{x}, \overline{AB}, \text{...}
    s = re.sub(r"\\(?:text|mathrm|mathbf|mathit|textbf|textit|operatorname)\s*\{([^{}]+)\}", r"\1", s)
    s = re.sub(r"\\vec\s*\{([^{}]+)\}", r"\1⃗", s)
    s = re.sub(r"\\hat\s*\{([^{}]+)\}", r"\1̂", s)
    s = re.sub(r"\\(?:bar|overline)\s*\{([^{}]+)\}", r"\1̄", s)
    s = re.sub(r"\\(?:boxed)\s*\{([^{}]+)\}", r"\1", s)

    # Replace LaTeX commands with crisp Unicode math operators/symbols
    for pattern, repl in _LATEX_SYMBOL_MAP:
        s = re.sub(pattern, repl, s)

    # Convert ^{exp} and ^2, ^-1, etc. into Unicode superscripts
    s = re.sub(r"\^\{([0-9+\-n]+)\}", lambda m: m.group(1).translate(_SUPERSCRIPTS), s)
    s = re.sub(r"\^\{([^{}]+)\}", r"^(\1)", s)
    s = re.sub(r"\^(-?[0-9])(?![0-9])", lambda m: m.group(1).translate(_SUPERSCRIPTS), s)

    # Convert _{sub} into clean subscripts or plain label without braces
    s = re.sub(r"_\{([0-9+\-]+)\}", lambda m: m.group(1).translate(_SUBSCRIPTS), s)
    s = re.sub(r"_\{([A-Za-z0-9,]+)\}", r"_\1", s)

    # Remove any leftover stray LaTeX backslash commands like \displaystyle, \limits
    s = re.sub(r"\\(?:displaystyle|textstyle|limits|nolimits|hspace\*?\{[^{}]*\})\b", "", s)
    s = re.sub(r"\\([A-Za-z]+)", r"\1", s)

    # Clean redundant spaces while preserving newlines
    s = re.sub(r"[ \t]{2,}", " ", s)
    return s.strip()


def normalize_paper_math(paper: dict) -> dict:
    """Recursively normalize math symbols across all text fields of a sample paper."""
    if not isinstance(paper, dict):
        return paper
    for key in ("paperTitle", "difficulty", "paperMode"):
        if key in paper and isinstance(paper[key], str):
            paper[key] = normalize_math_text(paper[key])
    if isinstance(paper.get("generalInstructions"), list):
        paper["generalInstructions"] = [normalize_math_text(x) for x in paper["generalInstructions"]]

    for sec in paper.get("sections") or []:
        if not isinstance(sec, dict):
            continue
        if isinstance(sec.get("sectionName"), str):
            sec["sectionName"] = normalize_math_text(sec["sectionName"])
        if isinstance(sec.get("description"), str):
            sec["description"] = normalize_math_text(sec["description"])
        for q in sec.get("questions") or []:
            if not isinstance(q, dict):
                continue
            for field in ("questionText", "correctAnswer", "stepByStepSolution", "pyqReference", "chapter", "unit"):
                if isinstance(q.get(field), str):
                    q[field] = normalize_math_text(q[field])
            if isinstance(q.get("options"), list):
                q["options"] = [normalize_math_text(o) for o in q["options"]]
            if isinstance(q.get("orQuestion"), dict):
                for field in ("questionText", "correctAnswer", "stepByStepSolution"):
                    if isinstance(q["orQuestion"].get(field), str):
                        q["orQuestion"][field] = normalize_math_text(q["orQuestion"][field])
    return paper


def _p(
    text: str,
    *,
    bold: bool = False,
    italic: bool = False,
    align: str = "left",
    size_half_pts: int = 22,
    space_before: int = 0,
    space_after: int = 100,
    border_bottom: bool = False,
    page_break_before: bool = False,
) -> str:
    """Build a single OOXML paragraph (<w:p>) safely handling multi-line text."""
    ppr_parts = [f'<w:spacing w:before="{space_before}" w:after="{space_after}" w:line="260" w:lineRule="auto"/>']
    if align in ("center", "right", "both"):
        ppr_parts.append(f'<w:jc w:val="{align}"/>')
    if border_bottom:
        ppr_parts.append('<w:pBdr><w:bottom w:val="single" w:sz="8" w:space="4" w:color="334155"/></w:pBdr>')
    if page_break_before:
        ppr_parts.append("<w:pageBreakBefore/>")

    rpr_parts = [f'<w:sz w:val="{size_half_pts}"/><w:szCs w:val="{size_half_pts}"/>']
    if bold:
        rpr_parts.append("<w:b/>")
    if italic:
        rpr_parts.append("<w:i/>")

    rpr_xml = f"<w:rPr>{''.join(rpr_parts)}</w:rPr>"
    lines = str(text or "").splitlines() or [""]
    runs = []
    for idx, line in enumerate(lines):
        if idx > 0:
            runs.append("<w:r><w:br/></w:r>")
        runs.append(f'<w:r>{rpr_xml}<w:t xml:space="preserve">{xml_escape(line)}</w:t></w:r>')

    return f"<w:p><w:pPr>{''.join(ppr_parts)}</w:pPr>{''.join(runs)}</w:p>"


def _render_paper_paragraphs(paper: dict, include_solutions: bool = True) -> list[str]:
    """Convert one sample paper dictionary into OOXML paragraphs."""
    paper = normalize_paper_math(dict(paper))
    paras: list[str] = []

    exam = paper.get("exam") or "Board Examination"
    subject = paper.get("subject") or ""
    appearing = paper.get("appearingYear") or ""
    set_code = paper.get("qpCode") or paper.get("setLabel") or "SET-A"
    duration = paper.get("durationMinutes") or 180
    max_marks = paper.get("maxMarks") or 70
    title = paper.get("paperTitle") or f"{exam} Sample Question Paper — {subject}"

    # Official Exam Header
    paras.append(_p(f"SAMPLE QUESTION PAPER ({appearing})".strip(), bold=True, align="center", size_half_pts=26, space_after=40))
    paras.append(_p(f"{exam.upper()} — {subject.upper()}", bold=True, align="center", size_half_pts=28, space_after=40))
    paras.append(_p(title, italic=True, align="center", size_half_pts=20, space_after=80))
    paras.append(
        _p(
            f"Roll No.: _____________________          QP / Set Code: {set_code}",
            bold=True,
            align="center",
            size_half_pts=20,
            space_after=60,
        )
    )
    paras.append(
        _p(
            f"Time Allowed: {duration} Minutes ({round(float(duration) / 60, 1):g} Hours)          Maximum Marks: {max_marks}",
            bold=True,
            align="center",
            size_half_pts=22,
            space_after=140,
            border_bottom=True,
        )
    )

    # General Instructions
    instructions = paper.get("generalInstructions") or []
    if instructions:
        paras.append(_p("General Instructions:", bold=True, size_half_pts=22, space_before=80, space_after=60))
        for idx, inst in enumerate(instructions, 1):
            paras.append(_p(f"{idx}. {inst}", size_half_pts=20, space_after=60))

    # Question Sections (Question Paper Only — clean board format)
    for sec in paper.get("sections") or []:
        sec_name = sec.get("sectionName") or "Section"
        sec_desc = sec.get("description") or ""
        paras.append(_p(sec_name.upper(), bold=True, align="center", size_half_pts=24, space_before=180, space_after=40, border_bottom=True))
        if sec_desc:
            paras.append(_p(sec_desc, italic=True, align="center", size_half_pts=20, space_after=100))

        for q in sec.get("questions") or []:
            q_num = q.get("number")
            q_marks = q.get("marks")
            q_text = q.get("questionText") or ""
            marks_tag = f"  [{q_marks} Mark{'s' if str(q_marks) != '1' else ''}]" if q_marks is not None else ""
            paras.append(_p(f"Q{q_num}. {q_text}{marks_tag}", bold=False, size_half_pts=22, space_before=80, space_after=60))

            options = q.get("options") or []
            for opt_idx, opt in enumerate(options):
                letter = chr(65 + opt_idx)
                paras.append(_p(f"    ({letter}) {opt}", size_half_pts=21, space_after=40))

            or_q = q.get("orQuestion")
            if isinstance(or_q, dict) and or_q.get("questionText"):
                paras.append(_p("OR", bold=True, align="center", size_half_pts=20, space_before=40, space_after=40))
                paras.append(_p(f"    {or_q['questionText']}{marks_tag}", size_half_pts=22, space_after=80))

    # Separate Marking Scheme & Solutions on a new page
    if include_solutions:
        paras.append(
            _p(
                f"OFFICIAL MARKING SCHEME & SOLUTIONS — {set_code}",
                bold=True,
                align="center",
                size_half_pts=26,
                space_after=80,
                border_bottom=True,
                page_break_before=True,
            )
        )
        for sec in paper.get("sections") or []:
            paras.append(_p(sec.get("sectionName") or "Section", bold=True, size_half_pts=22, space_before=120, space_after=60))
            for q in sec.get("questions") or []:
                q_num = q.get("number")
                ans = q.get("correctAnswer") or ""
                sol = q.get("stepByStepSolution") or ""
                paras.append(_p(f"Q{q_num}. Answer: {ans}", bold=True, size_half_pts=21, space_before=60, space_after=30))
                if sol:
                    paras.append(_p(f"Marking Scheme / Steps: {sol}", size_half_pts=20, space_after=70))
                or_q = q.get("orQuestion")
                if isinstance(or_q, dict) and (or_q.get("correctAnswer") or or_q.get("stepByStepSolution")):
                    paras.append(_p(f"Q{q_num} (OR) Answer: {or_q.get('correctAnswer', '')}", bold=True, size_half_pts=21, space_after=30))
                    if or_q.get("stepByStepSolution"):
                        paras.append(_p(f"Marking Scheme / Steps: {or_q['stepByStepSolution']}", size_half_pts=20, space_after=70))

    return paras


def build_papers_docx_bytes(papers: list[dict], include_solutions: bool = True) -> bytes:
    """Build a valid .docx binary containing 1 or more board-formatted sample papers."""
    all_paragraphs: list[str] = []
    for idx, paper in enumerate(papers):
        if idx > 0:
            all_paragraphs.append(_p("", page_break_before=True, space_after=0))
        all_paragraphs.extend(_render_paper_paragraphs(paper, include_solutions=include_solutions))

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body>"
        + "".join(all_paragraphs)
        + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080"/></w:sectPr>'
        "</w:body></w:document>"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML.strip())
        zf.writestr("_rels/.rels", RELS_XML.strip())
        zf.writestr("word/_rels/document.xml.rels", DOCUMENT_RELS_XML.strip())
        zf.writestr("word/styles.xml", STYLES_XML.strip())
        zf.writestr("word/document.xml", document_xml)
    return buf.getvalue()
