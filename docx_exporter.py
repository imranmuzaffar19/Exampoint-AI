"""
Pure-Python OOXML (.docx) exporter for Exampoint AI Board Sample Papers.

Generates an authentic two-part Microsoft Word (.docx) document with zero
third-party dependencies:
  Part 1: Official Board Question Paper Booklet (header, instructions,
          sections, numbered questions with [Marks] and OR internal choices)
  Part 2: Official Marking Scheme & Solutions (starts on a new page)
"""

import io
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
        <w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>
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
            all_paragraphs.append(
                _p("", page_break_before=True, space_after=0)
            )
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
