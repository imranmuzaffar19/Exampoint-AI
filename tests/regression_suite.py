#!/usr/bin/env python3
"""
Permanent Automated Regression Testing Suite for Exampoint AI.

Covers:
1. Initial CBSE Class 12 Mathematics Regression Paper (all 8 documented defects).
2. Clean compliant CBSE Class 12 Mathematics (38Q/80M) & Physics (33Q/70M) scoring & validation.
3. Independent SymPy Mathematical & Physics Scientific Verification checks.
4. Cross-Exam Blueprint Isolation (10th CBSE, 11th/12th JKBOSE, NCERT 6-12, JEE Main, JEE Adv, NEET).
5. SQLite Verified PYQ Bank ingestion, deduplication, and non-fabrication guards.
6. DOCX answer-key labeling & PDF/print pagination CSS guarantees.
"""

from __future__ import annotations

import io
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import docx_exporter
import exam_configs
import pyq_engine
import research_report
import verifiers


def _make_clean_cbse_12_math_paper() -> dict:
    """Construct a compliant 38Q / 80M CBSE Class 12 Mathematics paper covering all 13 chapters."""
    unit_targets = [
        ("Unit I: Relations and Functions", "Relations and Functions", 1),
        ("Unit I: Relations and Functions", "Inverse Trigonometric Functions", 1),
        ("Unit II: Algebra", "Matrices", 1),
        ("Unit II: Algebra", "Determinants", 1),
        ("Unit III: Calculus", "Continuity and Differentiability", 1),
        ("Unit III: Calculus", "Continuity and Differentiability", 1),
        ("Unit III: Calculus", "Applications of Derivatives", 1),
        ("Unit III: Calculus", "Applications of Derivatives", 1),
        ("Unit III: Calculus", "Integrals", 1),
        ("Unit III: Calculus", "Integrals", 1),
        ("Unit III: Calculus", "Applications of Integrals", 1),
        ("Unit III: Calculus", "Differential Equations", 1),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Vector Algebra", 1),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Three-Dimensional Geometry", 1),
        ("Unit V: Linear Programming", "Linear Programming", 1),
        ("Unit V: Linear Programming", "Linear Programming", 1),
        ("Unit VI: Probability", "Probability", 1),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Vector Algebra", 1),
    ]
    # Note: Let's allocate exact CBSE Math unit marks summing cleanly to:
    # Unit I = 8, Unit II = 10, Unit III = 35, Unit IV = 14, Unit V = 5, Unit VI = 8 (Total = 80)
    schedule = [
        # Sec A (Q1..Q20, 1M each): I:3, II:3, III:8, IV:3, V:2, VI:1
        ("Unit I: Relations and Functions", "Relations and Functions", 1, "MCQ"),
        ("Unit I: Relations and Functions", "Inverse Trigonometric Functions", 1, "MCQ"),
        ("Unit I: Relations and Functions", "Inverse Trigonometric Functions", 1, "MCQ"),
        ("Unit II: Algebra", "Matrices", 1, "MCQ"),
        ("Unit II: Algebra", "Matrices", 1, "MCQ"),
        ("Unit II: Algebra", "Determinants", 1, "MCQ"),
        ("Unit III: Calculus", "Continuity and Differentiability", 1, "MCQ"),
        ("Unit III: Calculus", "Continuity and Differentiability", 1, "MCQ"),
        ("Unit III: Calculus", "Applications of Derivatives", 1, "MCQ"),
        ("Unit III: Calculus", "Integrals", 1, "MCQ"),
        ("Unit III: Calculus", "Integrals", 1, "MCQ"),
        ("Unit III: Calculus", "Applications of Integrals", 1, "MCQ"),
        ("Unit III: Calculus", "Differential Equations", 1, "MCQ"),
        ("Unit III: Calculus", "Differential Equations", 1, "MCQ"),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Vector Algebra", 1, "MCQ"),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Vector Algebra", 1, "MCQ"),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Three-Dimensional Geometry", 1, "MCQ"),
        ("Unit V: Linear Programming", "Linear Programming", 1, "MCQ"),
        ("Unit V: Linear Programming", "Linear Programming", 1, "Assertion-Reason"),
        ("Unit VI: Probability", "Probability", 1, "Assertion-Reason"),
        # Sec B (Q21..Q25, 2M each, min 2 OR): I:1(2M), II:1(2M), III:2(4M), IV:1(2M)
        ("Unit I: Relations and Functions", "Inverse Trigonometric Functions", 2, "Very Short Answer"),
        ("Unit II: Algebra", "Determinants", 2, "Very Short Answer"),
        ("Unit III: Calculus", "Continuity and Differentiability", 2, "Very Short Answer"),
        ("Unit III: Calculus", "Applications of Derivatives", 2, "Very Short Answer"),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Vector Algebra", 2, "Very Short Answer"),
        # Sec C (Q26..Q31, 3M each, min 3 OR): I:1(3M), III:3(9M), V:1(3M), VI:1(3M)
        ("Unit I: Relations and Functions", "Relations and Functions", 3, "Short Answer"),
        ("Unit III: Calculus", "Integrals", 3, "Short Answer"),
        ("Unit III: Calculus", "Applications of Integrals", 3, "Short Answer"),
        ("Unit III: Calculus", "Differential Equations", 3, "Short Answer"),
        ("Unit V: Linear Programming", "Linear Programming", 3, "Short Answer"),
        ("Unit VI: Probability", "Probability", 3, "Short Answer"),
        # Sec D (Q32..Q35, 5M each, min 2 OR): II:1(5M), III:2(10M), IV:1(5M)
        ("Unit II: Algebra", "Determinants", 5, "Long Answer"),
        ("Unit III: Calculus", "Integrals", 5, "Long Answer"),
        ("Unit III: Calculus", "Differential Equations", 5, "Long Answer"),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Three-Dimensional Geometry", 5, "Long Answer"),
        # Sec E (Q36..Q38, 4M each, min 2 OR): III:1(4M), IV:1(4M), VI:1(4M)
        ("Unit III: Calculus", "Applications of Derivatives", 4, "Case Study"),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Three-Dimensional Geometry", 4, "Case Study"),
        ("Unit VI: Probability", "Probability", 4, "Case Study"),
    ]
    assert len(schedule) == 38

    or_slots = {21, 23, 26, 28, 30, 32, 34, 36, 37}
    sec_buckets = {
        "Section A": [],
        "Section B": [],
        "Section C": [],
        "Section D": [],
        "Section E": [],
    }

    for idx, (unit, ch, marks, qtype) in enumerate(schedule, 1):
        sec_name = (
            "Section A" if idx <= 20 else
            "Section B" if idx <= 25 else
            "Section C" if idx <= 31 else
            "Section D" if idx <= 35 else
            "Section E"
        )
        if qtype == "Assertion-Reason":
            q_text = f"Question {idx} ({ch}): Assertion (A): For two independent events E and F with nonzero probability, P(E|F) = P(E). Reason (R): Conditional probability formula is P(E ∩ F)/P(F) and independence implies P(E ∩ F) = P(E)·P(F)." if idx == 20 else f"Question {idx} ({ch}): Assertion (A): In Linear Programming, the optimal value of Z = ax + by occurs at a corner point of a bounded feasible region. Reason (R): The feasible region of a system of linear inequalities is a convex polygon."
            opts = list(exam_configs.STANDARD_AR_OPTIONS)
            ans = opts[0]
            sol = f"Assertion (A) is true and Reason (R) correctly explains Assertion (A) by theorem in {ch}."
        elif marks == 1:
            coeff = idx + 1
            topics_vocab = ["reflexive closure", "cotangent branch", "symmetric matrix", "cofactor trace", "tangent slope", "critical interval", "antiderivative shift", "parabolic bound", "linear integrating factor", "parallelogram area", "skew distance", "feasible corner", "conditional ratio", "skew transpose", "direction cosine", "scalar projection", "corner maxima", "simplex intercept"]
            kw = topics_vocab[(idx - 1) % len(topics_vocab)]
            q_text = f"Question {idx} ({ch} — {kw}): Evaluate d/dx(x² + {coeff}x + {idx}) = 2x + {coeff}; state value at x = 1." if idx % 2 == 0 else f"Question {idx} ({ch} — {kw}): Compute parameter {kw} value k = {coeff} + {idx}."
            ans_val = str(2 + coeff if idx % 2 == 0 else coeff + idx)
            opts = [ans_val, str(int(ans_val) + 1), str(int(ans_val) + 2), str(int(ans_val) - 3)]
            ans = ans_val
            sol = f"Step 1: Apply rule from {ch} ({kw}).\nResult = {ans_val}"
        elif marks == 4:
            cs_scenarios = {
                36: "Case Study Calculus Applications: An open rectangular tank with square base x and height h holds volume 32 cubic units. (i) Express surface area S(x) cleanly; (ii) Minimize metal sheet area using second derivative test.",
                37: "Case Study Three-Dimensional Rockets: Two drone flight trajectories follow lines r₁ = (î + 2ĵ + 3k̂) + λ(2î - ĵ + k̂) and r₂ = (3î - ĵ + k̂) + μ(î + ĵ - 2k̂). (i) Find direction ratios; (ii) Compute shortest skew clearance.",
                38: "Case Study Medical Diagnostics Probability: A screening assay tests samples drawn sequentially without replacement from a batch where 4% carry marker M, with sensitivity 0.95 and false positive 0.02. (i) Formulate prior likelihood; (ii) Apply Bayes theorem for posterior P(M|Positive).",
            }
            q_text = cs_scenarios.get(idx, f"Case Study {idx - 35} ({ch}).")
            opts = []
            ans = f"(i) Expression formulated for Q{idx}; (ii) Verified numeric result {idx * 2}"
            sol = f"(i) Formulate Q{idx} relation [2]\n(ii) Compute verified numerical solution => {idx * 2} [2]"
        else:
            distinct_verbs = {
                21: "inverse trigonometric principal branch tan⁻¹(√3) - sec⁻¹(-2)",
                22: "adjoint and inverse existence determinant condition",
                23: "piecewise continuity jump parameter λ",
                24: "strictly increasing cubic interval",
                25: "scalar projection along vector direction",
                26: "equivalence class partition of integers modulo 3",
                27: "definite integral property ∫₀^π x sin x / (1 + cos²x) dx",
                28: "area bounded between parabola y² = 4x and line y = x",
                29: "homogeneous differential equation dy/dx = (x+y)/x",
                30: "graphical corner-point maximization Z = 5x + 3y",
                31: "Bayes theorem medical diagnostic test conditional likelihood without replacement",
                32: "3×3 linear system matrix inversion AX = B",
                33: "partial fraction decomposition integral ∫ dx / ((x+1)(x²+4))",
                34: "linear differential equation integrating factor dy/dx + y tan x = sec x",
                35: "shortest distance between two skew lines in Cartesian form",
            }
            tag_desc = distinct_verbs.get(idx, f"topic {idx} in {ch}")
            is_prob = "probability" in ch.lower()
            ans_s = "3/8" if is_prob else f"{idx * 3}"
            q_text = (
                "Verify homogeneous differential equation dy/dx = (x² + y²)/(xy) passes through point (1, 1) and obtain particular family curve."
                if idx == 29
                else f"Problem {idx} ({ch}): Analyze {tag_desc} with constants α = {idx} and β = {idx + 5}."
            )
            opts = []
            ans = ans_s
            sol = f"Step 1: Formulate {tag_desc} [{marks - 1}]\nFinal Value = {ans_s} [1]"

        or_q = None
        if idx in or_slots:
            or_q = {
                "questionText": f"Alternative problem ({ch}) for Q{idx}: Compute the distinct complementary quantity γ = {idx + 11} under {ch}.",
                "stepByStepSolution": f"Apply alternate theorem in {ch} [{marks - 1}]\nResult = {idx + 11} [1]",
                "correctAnswer": f"{idx + 11}",
            }

        sec_buckets[sec_name].append(
            {
                "number": idx,
                "type": qtype,
                "marks": marks,
                "chapter": ch,
                "unit": unit,
                "difficulty": "Medium",
                "probabilityTag": "AI Practice",
                "pyqReference": "Synthesized Blueprint Pattern",
                "questionText": q_text,
                "options": opts,
                "correctAnswer": ans,
                "stepByStepSolution": sol,
                "orQuestion": or_q,
            }
        )

    return {
        "paperTitle": "Paper 1 (Set A): 12th CBSE Mathematics (2026-27)",
        "setLabel": "Paper 1 (Set A)",
        "qpCode": "65/1/A",
        "exam": "12th CBSE",
        "subject": "Mathematics",
        "appearingYear": "2026-27 (Appearing 2027)",
        "durationMinutes": 180,
        "maxMarks": 80,
        "answerKeyTitle": "SUGGESTED ANSWER KEY & DETAILED SOLUTIONS (65/1/A)",
        "sections": [{"sectionName": k, "questions": v} for k, v in sec_buckets.items()],
    }


def _make_clean_cbse_12_physics_paper() -> dict:
    """Construct a compliant 33Q / 70M CBSE Class 12 Physics paper."""
    # Exact unit marks: I&II=16, III&IV=17, V&VI=18, VII&VIII=12, IX=7 => Total = 70
    u12 = "Unit I & II: Electrostatics + Current Electricity"
    u34 = "Unit III & IV: Magnetic Effects of Current & Magnetism + EMI & AC"
    u56 = "Unit V & VI: Electromagnetic Waves + Optics"
    u78 = "Unit VII & VIII: Dual Nature of Radiation & Matter + Atoms & Nuclei"
    u9 = "Unit IX: Electronic Devices"

    schedule = [
        # Sec A: 16x1M (Q1..12 MCQ, Q13..16 A-R) -> 3 from I&II, 4 from III&IV, 4 from V&VI, 3 from VII&VIII, 2 from IX
        (u12, "Electric Charges and Fields", 1, "MCQ"),
        (u12, "Electrostatic Potential and Capacitance", 1, "MCQ"),
        (u12, "Current Electricity", 1, "MCQ"),
        (u34, "Moving Charges and Magnetism", 1, "MCQ"),
        (u34, "Magnetism and Matter", 1, "MCQ"),
        (u34, "Electromagnetic Induction", 1, "MCQ"),
        (u34, "Alternating Current", 1, "MCQ"),
        (u56, "Electromagnetic Waves", 1, "MCQ"),
        (u56, "Ray Optics and Optical Instruments", 1, "MCQ"),
        (u56, "Wave Optics", 1, "MCQ"),
        (u56, "Wave Optics", 1, "MCQ"),
        (u78, "Dual Nature of Radiation and Matter", 1, "MCQ"),
        (u78, "Atoms", 1, "Assertion-Reason"),
        (u78, "Nuclei", 1, "Assertion-Reason"),
        (u9, "Semiconductor Electronics: Materials, Devices and Simple Circuits", 1, "Assertion-Reason"),
        (u9, "Semiconductor Electronics: Materials, Devices and Simple Circuits", 1, "Assertion-Reason"),
        # Sec B: 5x2M (Q17..21, >=1 OR) -> 1 each unit
        (u12, "Current Electricity", 2, "Very Short Answer"),
        (u34, "Alternating Current", 2, "Very Short Answer"),
        (u56, "Ray Optics and Optical Instruments", 2, "Very Short Answer"),
        (u78, "Dual Nature of Radiation and Matter", 2, "Very Short Answer"),
        (u9, "Semiconductor Electronics: Materials, Devices and Simple Circuits", 2, "Very Short Answer"),
        # Sec C: 7x3M (Q22..28, >=1 OR) -> 2 I&II, 2 III&IV, 1 V&VI, 1 VII&VIII, 1 IX
        (u12, "Electric Charges and Fields", 3, "Short Answer"),
        (u12, "Electrostatic Potential and Capacitance", 3, "Short Answer"),
        (u34, "Moving Charges and Magnetism", 3, "Short Answer"),
        (u34, "Electromagnetic Induction", 3, "Short Answer"),
        (u56, "Ray Optics and Optical Instruments", 3, "Short Answer"),
        (u78, "Atoms", 3, "Short Answer"),
        (u9, "Semiconductor Electronics: Materials, Devices and Simple Circuits", 3, "Short Answer"),
        # Sec D: 2x4M Case Study (Q29..30, >=1 OR) -> 1 V&VI, 1 VII&VIII
        (u56, "Wave Optics", 4, "Case Study"),
        (u78, "Nuclei", 4, "Case Study"),
        # Sec E: 3x5M LA (Q31..33, all 3 OR) -> 1 I&II, 1 III&IV, 1 V&VI
        (u12, "Current Electricity", 5, "Long Answer"),
        (u34, "Alternating Current", 5, "Long Answer"),
        (u56, "Ray Optics and Optical Instruments", 5, "Long Answer"),
    ]
    assert len(schedule) == 33
    or_slots = {17, 22, 29, 31, 32, 33}
    secs = {"Section A": [], "Section B": [], "Section C": [], "Section D": [], "Section E": []}
    for idx, (unit, ch, marks, qtype) in enumerate(schedule, 1):
        sec_name = (
            "Section A" if idx <= 16 else
            "Section B" if idx <= 21 else
            "Section C" if idx <= 28 else
            "Section D" if idx <= 30 else
            "Section E"
        )
        tag_desc_p = [
            "Gauss flux enclosed sphere", "dielectric parallel plate", "Wheatstone null deflection",
            "Biot-Savart circular loop", "susceptibility paramagnetic rod", "Faraday rotating rod emf",
            "AC phasor impedance", "displacement current condenser", "prism minimum deviation",
            "YDSE fringe shift", "single-slit central maxima", "photoelectric stopping slope",
            "Bohr quantization orbit", "nuclear binding curve", "intrinsic carrier mobility",
            "full-wave ripple rectifier", "Ohmic drift velocity", "transformer core eddy loss",
            "magnifying power telescope", "de Broglie accelerating voltage", "p-n depletion barrier",
            "electric dipole axial torque", "equipotential concentric shells", "galvanometer shunt conversion",
            "mutual inductance coaxial solenoid", "total internal reflection fiber", "Rutherford closest approach",
            "diode forward I-V knee", "Huygens wavefront refraction", "mass defect fusion yield",
            "Kirchhoff multi-loop junction", "LCR series resonance bandwidth", "lensmaker convex focal length",
        ][idx - 1]
        if qtype == "Assertion-Reason":
            ar_stems = {
                13: ("Bohr stationary orbits do not radiate energy continuously.", "Angular momentum of orbiting electron is quantized in integral multiples of h/(2π)."),
                14: ("Nuclear density is nearly independent of mass number A.", "Nuclear volume scales directly proportional to mass number A because radius R = R₀ A^(1/3)."),
                15: ("Silicon doped with pentavalent phosphorus forms an n-type semiconductor.", "Each donor atom contributes an extra conduction electron without creating a hole."),
                16: ("A p-n junction diode conducts strongly only under forward bias.", "Forward bias narrows the depletion layer thickness and lowers potential barrier height."),
            }
            a_st, r_st = ar_stems.get(idx, (f"{tag_desc_p} obeys conservation.", f"Isolated {ch} preserves total energy."))
            q_text = f"Question {idx} ({ch}): Assertion (A): {a_st} Reason (R): {r_st}"
            opts = list(exam_configs.STANDARD_AR_OPTIONS)
            ans = opts[0]
            sol = f"Both Assertion (A) and Reason (R) hold for {tag_desc_p}.\nFinal: {ans}"
        elif marks == 1:
            q_text = (
                f"MCQ Diffraction ({ch}): For single-slit width a = 0.2 mm and λ = 500 nm, determine central maxima angular width λ/a."
                if idx == 11
                else f"Question {idx} ({ch} — {tag_desc_p}): Calculate circuit resistance when V = {idx * 4} V produces steady current I = 2 A."
            )
            ans = "2.5 mrad" if idx == 11 else f"{idx * 2} Ω"
            opts = ["2.5 mrad", "5.0 mrad", "1.2 mrad", "0.5 mrad"] if idx == 11 else [f"{idx * 2} Ω", f"{idx * 2 + 2} Ω", f"{idx * 2 + 4} Ω", f"{idx * 2 + 6} Ω"]
            sol = f"Evaluate single-slit angle θ = λ/a = 500 nm / 0.2 mm = 2.5 mrad\nR = 2.5 mrad" if idx == 11 else f"Using Ohm's law R = V/I = {idx * 4}/2\nR = {idx * 2} Ω"
        elif marks == 4:
            q_text = f"Case Study ({ch} — {tag_desc_p}): An apparatus uses wavelength λ = 600 nm. (i) State the principle of {tag_desc_p}. (ii) Compute scale factor for ratio {idx}."
            opts = []
            ans = f"(i) Governing principle of {tag_desc_p}; (ii) {idx} mm"
            sol = f"(i) State principle [2]\n(ii) Substitute parameters => {idx} mm [2]"
        else:
            q_text = (
                "Explain total internal reflection critical angle condition sin(i_c) = 1/n₂₁ for optical core cladding fiber and find V when R = 26 Ω, I = 3 A."
                if idx == 26
                else "Draw the labeled V-I forward and reverse diode characteristic curve and calculate potential across 28 Ω carrying 3 A."
                if idx == 28
                else f"Question {idx} ({ch} — {tag_desc_p}): Derive the expression for {tag_desc_p} and find V when R = {idx} Ω carries current I = 3 A."
            )
            opts = []
            ans = f"{idx * 3} V"
            sol = f"Derive relation for {tag_desc_p} using V = I × R => V = 3 × {idx}\nFinal potential V = {idx * 3} V"
        or_q = (
            {
                "questionText": f"Alternative Physics problem ({ch}): Calculate current when V = {(idx + 2) * 5} V across R = 5 Ω.",
                "stepByStepSolution": f"Using I = V/R = {(idx + 2) * 5}/5\nI = {idx + 2} A",
                "correctAnswer": f"{idx + 2} A",
            }
            if idx in or_slots
            else None
        )
        secs[sec_name].append(
            {
                "number": idx,
                "type": qtype,
                "marks": marks,
                "chapter": ch,
                "unit": unit,
                "difficulty": "Medium",
                "probabilityTag": "AI Practice",
                "questionText": q_text,
                "options": opts,
                "correctAnswer": ans,
                "stepByStepSolution": sol,
                "orQuestion": or_q,
            }
        )
    return {
        "paperTitle": "Paper 1 (Set A): 12th CBSE Physics (2026-27)",
        "setLabel": "Paper 1 (Set A)",
        "qpCode": "55/1/A",
        "exam": "12th CBSE",
        "subject": "Physics",
        "appearingYear": "2026-27 (Appearing 2027)",
        "durationMinutes": 180,
        "maxMarks": 70,
        "answerKeyTitle": "SUGGESTED ANSWER KEY & DETAILED SOLUTIONS (55/1/A)",
        "sections": [{"sectionName": k, "questions": v} for k, v in secs.items()],
    }


class ExampointRegressionSuite(unittest.TestCase):
    def test_01_section16_cbse_12_math_all_8_regressions_detected(self) -> None:
        """Initial regression test encoding ALL 8 defects from the user's CBSE 12th Maths PDF."""
        paper = _make_clean_cbse_12_math_paper()

        # Defect #1: Q19 and Q20 are ordinary MCQs despite Assertion-Reason heading
        q19 = paper["sections"][0]["questions"][18]
        q20 = paper["sections"][0]["questions"][19]
        q19["questionText"] = "If A = [[1, 2], [3, 4]], find det(A)."
        q19["options"] = ["-2", "2", "10", "0"]
        q19["correctAnswer"] = "-2"
        q20["questionText"] = "If cos⁻¹(x) = y, what is the domain of y?"
        q20["options"] = ["[-1, 1]", "[0, π]", "[-π/2, π/2]", "R"]
        q20["correctAnswer"] = "[-1, 1]"

        # Defect #2: Remove internal choices
        for sec in paper["sections"]:
            for q in sec["questions"]:
                q["orQuestion"] = None

        # Defect #3: Q1 & Q21 use the exact same relation example
        paper["sections"][0]["questions"][0]["questionText"] = (
            "Let R be a relation on set A = {1, 2, 3} given by R = {(1, 1), (2, 2), (1, 2), (2, 3)}. Check if R is reflexive, symmetric and transitive."
        )
        paper["sections"][1]["questions"][0]["questionText"] = (
            "Show that relation R on set A = {1, 2, 3} defined by R = {(1, 1), (2, 2), (1, 2), (2, 3)} is neither symmetric nor transitive."
        )

        # Defect #4: Q25 omits 'scalar' in projection
        paper["sections"][1]["questions"][4]["questionText"] = "Find the projection of vector 2î + 3ĵ + k̂ on î + 2ĵ + k̂."

        # Defect #5: Q38 ambiguous probability wording (missing with/without replacement)
        paper["sections"][4]["questions"][2]["questionText"] = (
            "Case Study 3: From a bag containing 4 red and 6 black balls, two balls are drawn successively. Find the probability both are red."
        )

        # Defect #6: Answer key mislabeled as 'Official Marking Scheme'
        paper["answerKeyTitle"] = "OFFICIAL MARKING SCHEME & SOLUTIONS (65/1/A)"

        # Defect #8: Fake unsupported percentage tag
        paper["sections"][0]["questions"][2]["probabilityTag"] = "93% High-Yield Match"

        qa = verifiers.audit_and_score_paper_quality(paper)
        errs = "\n".join(qa["criticalErrors"])

        self.assertFalse(qa["ready"], "Broken regression paper MUST be blocked from Ready status")
        self.assertIn("Q19", errs)
        self.assertIn("Q20", errs)
        self.assertIn("internal OR", errs)
        self.assertTrue(qa["redundancies"], "Q1 vs Q21 duplicate relation example must be caught")
        self.assertIn("Q25", errs)
        self.assertIn("scalar projection", errs)
        self.assertIn("Q38", errs)
        self.assertIn("Official Marking Scheme", errs)
        self.assertEqual(
            paper["sections"][0]["questions"][2]["probabilityTag"],
            "AI Practice (No Local PYQ Archive)",
            "Unsupported 93% claim must be stripped when local PYQ bank is empty",
        )

    def test_02_defect7_pdf_css_pagination_and_transparent_body(self) -> None:
        css = (ROOT_DIR / "styles.css").read_text(encoding="utf-8")
        # Defect #7: tall question cards must flow so Q38 doesn't leave an almost-empty trailing page
        self.assertIn("break-inside: auto;", css)
        self.assertIn(".q-head-keep, .options-grid, .or-block", css)
        self.assertIn("isolation: isolate;", css)

    def test_03_clean_cbse_12_math_and_physics_score_high_and_pass(self) -> None:
        math_paper = _make_clean_cbse_12_math_paper()
        math_qa = verifiers.audit_and_score_paper_quality(math_paper)
        self.assertTrue(math_qa["ready"], f"Clean 12 Math paper had errors: {math_qa['criticalErrors']}")
        # Without local uploaded PYQ archive, pyqAuthenticity caps at 10/20 => 85+/90 achievable is 9.4/10 normalized
        self.assertGreaterEqual(math_qa["score"], 85.0)

        phy_paper = _make_clean_cbse_12_physics_paper()
        phy_qa = verifiers.audit_and_score_paper_quality(phy_paper)
        self.assertTrue(phy_qa["ready"], f"Clean 12 Physics paper had errors: {phy_qa['criticalErrors']}")
        self.assertGreaterEqual(phy_qa["score"], 85.0)

    def test_04_independent_sympy_and_physics_verifiers_catch_errors(self) -> None:
        # Wrong SymPy derivative
        bad_math = {
            "number": 7,
            "chapter": "Continuity and Differentiability",
            "questionText": "Evaluate d/dx(x**3 + sin(x))",
            "options": [],
            "correctAnswer": "3*x**2 - cos(x)",
            "stepByStepSolution": "d/dx(x**3 + sin(x)) = 3*x**2 - cos(x)\n3*x**2 - cos(x)",
        }
        mres = verifiers.verify_math_question_independently(bad_math)
        self.assertEqual(mres["status"], "failed")

        # Duplicate symbolic MCQ options (0.5 vs 1/2)
        dup_mcq = {
            "number": 3,
            "chapter": "Probability",
            "questionText": "Find the probability of getting a head.",
            "options": ["1/2", "0.5", "1/3", "1/4"],
            "correctAnswer": "1/2",
            "stepByStepSolution": "P = 1/2",
        }
        dres = verifiers.verify_math_question_independently(dup_mcq)
        self.assertEqual(dres["status"], "failed")

        # Physics impossible refractive index + deleted cyclotron
        bad_phy = {
            "number": 9,
            "chapter": "Moving Charges and Magnetism",
            "questionText": "Explain the principle of a Cyclotron and find refractive index: 9.5.",
            "options": [],
            "correctAnswer": "refractive index: 9.5",
            "stepByStepSolution": "Cyclotron accelerates ions.\n2 * 3 = 10",
        }
        pres = verifiers.verify_physics_question_independently(bad_phy)
        self.assertEqual(pres["status"], "failed")
        crit, _ = verifiers.check_question_lints_and_equivalence(
            bad_phy, exam_configs.resolve_deleted_topics("12th CBSE", "Physics")["patterns"]
        )
        self.assertTrue(any("deleted" in c.lower() for c in crit))

    def test_05_multi_exam_blueprint_isolation(self) -> None:
        cbse10 = exam_configs.resolve_exam_blueprint("10th CBSE", "Mathematics (Standard)")
        jkbose11 = exam_configs.resolve_exam_blueprint("11th JKBOSE", "Physics")
        ncert = exam_configs.resolve_exam_blueprint("NCERT (Class 6–12)", "Class 10 Mathematics")
        jee_m = exam_configs.resolve_exam_blueprint("JEE Main", "Physics")
        jee_a = exam_configs.resolve_exam_blueprint("JEE Advanced", "Mathematics")
        neet = exam_configs.resolve_exam_blueprint("NEET UG", "Biology (Botany & Zoology)")

        self.assertEqual((cbse10["totalQuestions"], cbse10["maxMarks"]), (38, 80))
        self.assertEqual((jkbose11["totalQuestions"], jkbose11["maxMarks"]), (31, 70))
        self.assertEqual((ncert["authority"], ncert["totalQuestions"]), ("NCERT", 20))
        self.assertEqual((jee_m["totalQuestions"], jee_m["negativeMarking"]), (25, True))
        self.assertEqual((jee_a["authority"], jee_a["minTotalOrChoices"]), ("IIT JEE Advanced", 0))
        self.assertEqual((neet["totalQuestions"], neet["negativeMarking"]), (90, True))

        # Competitive exam must reject CBSE-style OR choice
        bad_jee = {
            "exam": "JEE Main",
            "subject": "Physics",
            "sections": [
                {
                    "sectionName": "Section A",
                    "questions": [
                        {
                            "number": 1,
                            "type": "MCQ",
                            "marks": 4,
                            "questionText": "Q1",
                            "options": ["1", "2", "3", "4"],
                            "correctAnswer": "1",
                            "stepByStepSolution": "1",
                            "orQuestion": {"questionText": "OR Q1", "correctAnswer": "2", "stepByStepSolution": "2"},
                        }
                    ],
                }
            ],
        }
        jee_val = exam_configs.validate_pattern_compliance(bad_jee, is_board_standard=True)
        self.assertFalse(jee_val["valid"])
        self.assertTrue(any("competitive exam" in e.lower() for e in jee_val["errors"]))

    def test_06_verified_pyq_bank_evidence_and_no_fabrication(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            bank = pyq_engine.PyqBank(Path(tmpdir) / "test_pyq.db")
            empty_ev = bank.analyze_evidence(exam_name="12th CBSE", subject="Mathematics")
            self.assertFalse(empty_ev["sufficientData"])
            self.assertEqual(empty_ev["status"], "Insufficient historical data")

            res = bank.ingest_document(
                filename="CBSE_Math_2018.txt",
                plain_text=(
                    "1. Check if relation R = {(a, b): a <= b^2} on R is reflexive, symmetric or transitive.\n"
                    "2. Evaluate integral of 1 / (x^2 + 4) dx.\n"
                    "3. Solve linear programming maximize Z = 3x + 4y."
                ),
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2018,
                paper_set_code="65/1/1",
            )
            self.assertEqual(res["inserted"], 3)

            res2 = bank.ingest_document(
                filename="CBSE_Math_2023.txt",
                plain_text="1. Show whether relation R = {(a, b): a <= b^2} on real numbers is reflexive, symmetric, and transitive.",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2023,
                paper_set_code="65/2/1",
            )
            self.assertEqual(res2["duplicatesOrVariationsLinked"], 1)

            ev = bank.analyze_evidence(exam_name="12th CBSE", subject="Mathematics")
            self.assertTrue(ev["sufficientData"])
            self.assertEqual(ev["verifiedPaperCount"], 2)
            self.assertGreaterEqual(len(ev["variationClusters"]), 1)

    def test_07_docx_export_uses_suggested_answer_key_title(self) -> None:
        paper = _make_clean_cbse_12_math_paper()
        docx_bytes = docx_exporter.build_papers_docx_bytes([paper], include_solutions=True)
        with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
            xml = zf.read("word/document.xml").decode("utf-8")
        self.assertIn("SUGGESTED ANSWER KEY AND DETAILED SOLUTIONS", xml)
        self.assertIn("PRACTICE SAMPLE PAPER", xml)
        self.assertNotIn("OFFICIAL MARKING SCHEME", xml)

    def test_08_sympy_integrals_matrices_physics_transformer_and_recompute(self) -> None:
        bad_int = {
            "number": 27,
            "chapter": "Integrals",
            "questionText": "Evaluate ∫ 3*x**2 dx",
            "options": [],
            "correctAnswer": "x**2 + C",
            "stepByStepSolution": "∫ 3*x**2 dx = x**2 + C",
        }
        self.assertEqual(verifiers.verify_math_question_independently(bad_int)["status"], "failed")

        bad_det = {
            "number": 4,
            "chapter": "Determinants",
            "questionText": "Evaluate det([[2, 3], [1, 4]])",
            "options": [],
            "correctAnswer": "11",
            "stepByStepSolution": "det([[2, 3], [1, 4]]) = 11",
        }
        self.assertEqual(verifiers.verify_math_question_independently(bad_det)["status"], "failed")

        recalc = verifiers.recompute_question_answer({"questionText": "Find d/dx(x**4 + 2*x) at x = 2"}, "Mathematics")
        self.assertTrue(recalc["verified"])
        self.assertEqual(recalc["recomputedAnswer"], "34")

        bad_tr = {
            "number": 18,
            "chapter": "Alternating Current",
            "questionText": "An ideal step-up transformer has primary turns Np = 100, secondary turns Ns = 500 and primary voltage Vp = 220 V. Find secondary voltage.",
            "options": [],
            "correctAnswer": "44 V",
            "stepByStepSolution": "Vs = Vp * Ns / Np\nVs = 44 V",
        }
        self.assertEqual(verifiers.verify_physics_question_independently(bad_tr)["status"], "failed")

    def test_09_separate_report_print_layouts_in_css(self) -> None:
        css = (ROOT_DIR / "styles.css").read_text(encoding="utf-8")
        for cls in ("body.printing-analysis", "body.printing-pyq", "body.printing-research", "body.print-questions-only", "body.print-key-only", "body.print-solutions-only"):
            self.assertIn(cls, css)

    def test_10_bilingual_hindi_english_preview_approval_and_dedup(self) -> None:
        bilingual_excerpt = """
1. यदि आव्यूह A = [[2, 3], [1, 4]] है, तो |A| का मान ज्ञात कीजिए।
1. Find the value of determinant det([[2, 3], [1, 4]]). [1 Mark]
(A) 5
(B) 11
(C) -5
(D) 2

2. सिद्ध कीजिए कि फलन f(x) = x² एकैकी नहीं है।
2. Show that the function f(x) = x² from R to R is neither one-one nor onto. [2 Marks]

3. केवल हिंदी प्रश्न जिसका अंग्रेजी पाठ पृष्ठ से कटा हुआ है। [2 Marks]
"""
        with tempfile.TemporaryDirectory() as tmp:
            bank = pyq_engine.PyqBank(Path(tmp) / "bilingual.db")
            preview = bank.preview_document_extraction(
                filename="CBSE_12_Math_2022_Bilingual.txt",
                plain_text=bilingual_excerpt,
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2022,
                academic_session="2021-22",
                paper_set_code="65/1/1",
            )
            # Side-by-side preview must preserve original excerpt while isolating English-only questions
            self.assertEqual(preview["testedPageCount"], 1)
            self.assertGreaterEqual(preview["hindiSegmentsExcluded"], 2)
            # No questions silently committed before approval
            self.assertEqual(len(bank.list_questions(exam_name="12th CBSE", subject="Mathematics")), 0)

            qs = preview["questions"]
            self.assertEqual(len(qs), 3)
            # Q1 & Q2 are clean English-only with options and no Devanagari
            self.assertEqual(qs[0]["originalQNo"], "Q1")
            self.assertFalse(pyq_engine.contains_hindi_text(qs[0]["questionText"]))
            self.assertEqual(len(qs[0]["options"]), 4)
            self.assertFalse(qs[0]["needsManualReview"])

            self.assertEqual(qs[1]["originalQNo"], "Q2")
            self.assertIn("neither one-one nor onto", qs[1]["questionText"])
            self.assertFalse(qs[1]["needsManualReview"])

            # Q3 has only Hindi -> must be flagged for manual review (never translated!)
            self.assertTrue(qs[2]["needsManualReview"])
            self.assertEqual(qs[2]["verificationStatus"], "flagged_uncertain")

            # Commit previewed questions and confirm same year+set re-upload deduplicates
            c1 = bank.commit_reviewed_questions(
                questions=qs,
                filename="CBSE_12_Math_2022_Bilingual.txt",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2022,
                academic_session="2021-22",
                paper_set_code="65/1/1",
                approve_clean=True,
            )
            self.assertEqual(c1["inserted"], 3)
            self.assertEqual(c1["flaggedForReview"], 1)

            c2 = bank.commit_reviewed_questions(
                questions=qs,
                filename="CBSE_12_Math_2022_Bilingual_COPY.txt",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2022,
                academic_session="2021-22",
                paper_set_code="65/1/1",
            )
            self.assertEqual(c2["inserted"], 0)
            self.assertGreaterEqual(c2["duplicatesOrVariationsLinked"], 3)

    def test_11_five_distinct_modes_and_17_section_research_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bank = pyq_engine.PyqBank(Path(tmp) / "research.db")
            seed = [
                # Repeated question across 2018, 2020, 2023, 2025
                {"examYear": 2018, "paperSetCode": "65/1/1", "originalQNo": "Q12", "chapter": "Vector Algebra", "topic": "Scalar Projection", "questionType": "Numerical", "difficulty": "Medium", "marks": 2, "questionText": "Find the scalar projection of vector a = 2i + 3j + 2k on vector b = i + 2j + k."},
                {"examYear": 2020, "paperSetCode": "65/2/1", "originalQNo": "Q14", "chapter": "Vector Algebra", "topic": "Scalar Projection", "questionType": "Numerical", "difficulty": "Medium", "marks": 2, "questionText": "Find scalar projection of vector a = 2i + 3j + 2k along vector b = i + 2j + k."},
                {"examYear": 2023, "paperSetCode": "65/3/1", "originalQNo": "Q25", "chapter": "Vector Algebra", "topic": "Scalar Projection", "questionType": "Numerical", "difficulty": "Medium", "marks": 2, "questionText": "Find the scalar projection of vector 2i + 3j + 2k on vector i + 2j + k."},
                {"examYear": 2025, "paperSetCode": "65/1/2", "originalQNo": "Q21", "chapter": "Vector Algebra", "topic": "Scalar Projection", "questionType": "Numerical", "difficulty": "Medium", "marks": 2, "questionText": "Compute scalar projection of 2i + 3j + 2k on i + 2j + k."},
                # Deleted old topic (Planes) -> must be excluded by selector
                {"examYear": 2017, "paperSetCode": "65/1/1", "originalQNo": "Q26", "chapter": "Three-Dimensional Geometry", "topic": "Planes", "questionType": "Long Answer", "difficulty": "Medium", "marks": 5, "questionText": "Find the Cartesian equation of a plane passing through three non-collinear points (1,2,3), (2,3,1), (3,1,2)."},
                # Competency Case Study / Assertion-Reason
                {"examYear": 2024, "paperSetCode": "65/1/1", "originalQNo": "Q36", "chapter": "Applications of Derivatives", "topic": "Real-World Optimization", "questionType": "Case Study", "difficulty": "Medium", "marks": 4, "questionText": "Case Study Application: Explain why maximum volume of an open box cut from a square tin sheet occurs at x = a/6 and deduce stationarity justification."},
                # Rank Booster Hard multi-concept
                {"examYear": 2024, "paperSetCode": "65/1/1", "originalQNo": "Q33", "chapter": "Integrals", "topic": "King Property Definite Integrals", "questionType": "Long Answer", "difficulty": "Hard", "marks": 5, "questionText": "Prove and evaluate the hard multi-concept integral I = ∫_[0]^π (x tan x)/(sec x + tan x) dx using boundary symmetry."},
            ]
            res = bank.add_questions(
                seed,
                default_board="CBSE",
                default_exam="12th CBSE",
                default_subject="Mathematics",
                default_source_pdf="CBSE_Archive.pdf",
                auto_verify_clean=True,
            )
            self.assertEqual(res["inserted"], len(seed))

            del_pats = exam_configs.resolve_deleted_topics("12th CBSE", "Mathematics")["patterns"]
            rep_sel = bank.select_research_candidates(mode="MOST REPEATED QUESTIONS", exam_name="12th CBSE", subject="Mathematics", deleted_patterns=del_pats)
            comp_sel = bank.select_research_candidates(mode="COMPETENCY-BASED", exam_name="12th CBSE", subject="Mathematics", deleted_patterns=del_pats)
            rank_sel = bank.select_research_candidates(mode="RANK BOOSTER CHALLENGE", exam_name="12th CBSE", subject="Mathematics", deleted_patterns=del_pats)

            self.assertEqual(rep_sel["omittedDeletedCount"], 1)  # Deleted Plane question excluded
            self.assertEqual(rep_sel["candidates"][0]["topic"], "Scalar Projection")
            self.assertGreaterEqual(rep_sel["candidates"][0]["historicalAppearances"], 4)
            self.assertEqual(comp_sel["candidates"][0]["questionType"], "Case Study")
            self.assertEqual(rank_sel["candidates"][0]["difficulty"], "Hard")

            paper = _make_clean_cbse_12_math_paper()
            report = research_report.generate_academic_research_report(
                exam_name="12th CBSE",
                subject="Mathematics",
                appearing_year="2026-27 (Appearing 2027)",
                pyq_bank=bank,
                papers=[paper],
            )
            self.assertEqual(len(report["sections"]), 17)
            self.assertTrue(report["evidenceSummary"]["sufficientData"])
            self.assertEqual(report["qaSummary"]["paperCount"], 1)

    def test_12_extended_sympy_physics_and_devanagari_blocker(self) -> None:
        # Definite integral check
        good_def = {
            "number": 1,
            "chapter": "Integrals",
            "questionText": "Evaluate ∫_[0]^1 (3*x**2) dx",
            "options": [],
            "correctAnswer": "1",
            "stepByStepSolution": "∫_[0]^1 (3*x**2) dx = 1",
        }
        self.assertEqual(verifiers.verify_math_question_independently(good_def)["status"], "verified")

        bad_lim = {
            "number": 2,
            "chapter": "Continuity and Differentiability",
            "questionText": "Evaluate lim(x->0)(sin(x)/x)",
            "options": [],
            "correctAnswer": "0",
            "stepByStepSolution": "lim(x->0)(sin(x)/x) = 0",
        }
        self.assertEqual(verifiers.verify_math_question_independently(bad_lim)["status"], "failed")

        # Physics capacitor energy unit conversion check (μF + V -> J)
        bad_cap = {
            "number": 3,
            "chapter": "Electrostatic Potential and Capacitance",
            "questionText": "Calculate electrostatic energy stored in a capacitor C = 4 μF charged to potential V = 100 V.",
            "options": [],
            "correctAnswer": "50 mJ",
            "stepByStepSolution": "U = 0.5 * C * V^2\nU = 50 mJ",
        }
        self.assertEqual(verifiers.verify_physics_question_independently(bad_cap)["status"], "failed")

        # Devanagari Hindi leak inside sample paper must block export!
        paper = _make_clean_cbse_12_math_paper()
        paper["sections"][0]["questions"][0]["questionText"] += " (हिंदी परीक्षण)"
        qa = verifiers.audit_and_score_paper_quality(paper)
        self.assertFalse(qa["ready"])
        self.assertTrue(any("Devanagari Hindi" in e for e in qa["criticalErrors"]))

    def test_13_structured_sympy_check_diagram_guard_and_hybrid_routing(self) -> None:
        # Structured SymPy verificationExpr pass & fail cases (Maths & Physics)
        good_struct_math = {
            "number": 5,
            "chapter": "Integrals",
            "questionText": "Evaluate definite integral of sin(x) from 0 to pi.",
            "options": [],
            "correctAnswer": "2",
            "stepByStepSolution": "Result = 2",
            "verificationExpr": {"kind": "definite_integrate", "expr": "sin(x)", "var": "x", "bounds": [0, "pi"], "expected": "2"},
        }
        res_m = verifiers.verify_math_question_independently(good_struct_math)
        self.assertEqual(res_m["status"], "verified")
        self.assertIn("SymPy Structured Definite Integral", res_m["checksRun"])

        bad_struct_phy = {
            "number": 6,
            "chapter": "Current Electricity",
            "questionText": "Find current for V = 12 V and R = 4 Ω.",
            "options": [],
            "correctAnswer": "5 A",
            "stepByStepSolution": "I = 5 A",
            "verificationExpr": {"kind": "physics_formula", "expr": "V / R", "vars": {"V": 12, "R": 4}, "expected": "5"},
        }
        res_p = verifiers.verify_physics_question_independently(bad_struct_phy)
        self.assertEqual(res_p["status"], "failed")

        # Diagram guard: mentioning 'shown in the figure' WITHOUT diagramSpec fails; WITH diagramSpec passes
        crit_no_diag, _ = verifiers.check_question_lints_and_equivalence(
            {"number": 10, "questionText": "Find net resistance shown in the figure.", "correctAnswer": "2 Ω", "stepByStepSolution": "R=2 Ω"}, []
        )
        self.assertTrue(any("diagram" in c.lower() for c in crit_no_diag))

        crit_with_diag, _ = verifiers.check_question_lints_and_equivalence(
            {
                "number": 10,
                "questionText": "Find net resistance of the Wheatstone bridge shown in the figure.",
                "correctAnswer": "2 Ω",
                "stepByStepSolution": "Balanced bridge R=2 Ω",
                "diagramSpec": {"type": "wheatstone_bridge", "labels": {"R1": "2 Ω", "R2": "4 Ω", "R3": "3 Ω", "R4": "6 Ω"}},
            },
            [],
        )
        self.assertEqual(crit_with_diag, [])

        # Smart-hybrid routing verification
        import server as srv
        self.assertEqual(srv.resolve_stage_model("smart-hybrid", "ocr"), srv.FAST_LITE_MODEL)
        self.assertEqual(srv.resolve_stage_model("smart-hybrid", "draft"), srv.CORE_FLASH_MODEL)
        self.assertEqual(srv.resolve_stage_model("smart-hybrid", "audit"), srv.AUDIT_REASONING_MODEL)
        self.assertEqual(srv.resolve_stage_model("gemini-3.1-pro-preview", "draft"), "gemini-3.1-pro-preview")

    def test_14_pdf_high_dpi_diagram_cropping_svg_and_docx_images(self) -> None:
        import base64
        import io
        import struct
        import tempfile
        import zipfile
        import zlib
        import docx_exporter
        import server as srv
        from pypdf import PdfWriter

        # 1. Build a real 1-page blank A4 PDF cleanly via pypdf and verify native 240 DPI PNG rendering
        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        pdf_buf = io.BytesIO()
        writer.write(pdf_buf)
        pdf_bytes = pdf_buf.getvalue()
        rendered_png = pyq_engine.render_pdf_page_png(pdf_bytes, 1, dpi=240)
        self.assertIsNotNone(rendered_png)
        assert rendered_png is not None
        self.assertEqual(rendered_png[:8], b"\x89PNG\r\n\x1a\n")
        w_px, h_px = struct.unpack(">II", rendered_png[16:24])
        self.assertGreaterEqual(w_px, 1800)
        self.assertGreaterEqual(h_px, 2400)

        # 2. Verify normalized bounding-box diagram crop produces valid PNG
        cropped_png = pyq_engine.crop_png_normalized(rendered_png, [120, 150, 420, 750])
        self.assertIsNotNone(cropped_png)
        assert cropped_png is not None
        self.assertEqual(cropped_png[:8], b"\x89PNG\r\n\x1a\n")
        cw, ch = struct.unpack(">II", cropped_png[16:24])
        self.assertGreater(cw, 900)
        self.assertGreater(ch, 500)

        # 3. Verify PyqBank preview_document_extraction attaches pageImagePreview + diagramImage & persists in SQLite
        with tempfile.TemporaryDirectory() as tmpd:
            bank = pyq_engine.PyqBank(Path(tmpd) / "test_diag.db")
            preview = bank.preview_document_extraction(
                filename="physics_circuit_2025.pdf",
                raw_bytes=pdf_bytes,
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2025,
                llm_page_fn=lambda txt, img, mtype, pref: [
                    {
                        "originalQNo": "Q14",
                        "questionText": "Find the current through the galvanometer in the given figure.",
                        "chapter": "Current Electricity",
                        "topic": "Wheatstone Bridge",
                        "marks": 3,
                        "questionType": "Short Answer",
                        "hasDiagramOrTable": True,
                        "diagramBBox": [120, 150, 420, 750],
                        "diagramDescription": "Wheatstone bridge circuit with 2Ω, 4Ω, 3Ω, 6Ω",
                        "extractionConfidence": 0.96,
                    }
                ],
            )
            self.assertTrue(preview["previewPages"][0]["pageImagePreview"].startswith("data:image/png;base64,"))
            q_prev = preview["questions"][0]
            self.assertTrue(q_prev["diagramImage"].startswith("data:image/png;base64,"))

            bank.commit_reviewed_questions(
                questions=preview["questions"],
                filename="physics_circuit_2025.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2025,
            )
            saved = bank.list_questions(exam_name="12th CBSE", subject="Physics")[0]
            self.assertTrue(saved["diagramImage"].startswith("data:image/png;base64,"))
            self.assertTrue(saved["hasDiagramOrTable"])

        # 4. Verify SVG primitive validation & find_integrity_issues pass when svgDiagram exists (and fail when empty <svg>)
        good_svg_q = {
            "number": 12,
            "questionText": "Find the area of the shaded region shown in the figure.",
            "correctAnswer": "8/3 sq units",
            "stepByStepSolution": "Area = ∫ 2√x dx from 0 to 1 = 4/3; double = 8/3",
            "svgDiagram": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 140"><path d="M20 120 Q90 30 200 20" stroke="#0f172a" fill="none"/></svg>',
        }
        empty_svg_q = {**good_svg_q, "svgDiagram": "<svg></svg>"}
        self.assertTrue(verifiers._question_has_rendered_diagram(good_svg_q))
        self.assertFalse(verifiers._question_has_rendered_diagram(empty_svg_q))
        paper_diag = {
            "exam": "12th CBSE",
            "subject": "Mathematics",
            "sections": [{"sectionName": "Section B", "questions": [good_svg_q]}],
        }
        self.assertEqual(srv.find_integrity_issues(paper_diag), [])

        # 5. Verify DOCX exporter embeds word/media/image1.png when diagramImage / diagramPng is present
        tiny_png = (
            b"\x89PNG\r\n\x1a\n"
            + b"\x00\x00\x00\x0dIHDR"
            + struct.pack(">IIBBBBB", 40, 20, 8, 6, 0, 0, 0)
            + struct.pack(">I", zlib.crc32(b"IHDR" + struct.pack(">IIBBBBB", 40, 20, 8, 6, 0, 0, 0)) & 0xFFFFFFFF)
            + b"\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        paper_diag["sections"][0]["questions"][0]["diagramPng"] = f"data:image/png;base64,{base64.b64encode(tiny_png).decode('ascii')}"
        docx_bytes = docx_exporter.build_papers_docx_bytes([paper_diag], include_solutions=True)
        with zipfile.ZipFile(io.BytesIO(docx_bytes), "r") as zf:
            names = zf.namelist()
            self.assertIn("word/media/image1.png", names)
            self.assertIn("rIdImg1", zf.read("word/_rels/document.xml.rels").decode("utf-8"))
            self.assertIn("rIdImg1", zf.read("word/document.xml").decode("utf-8"))

    def test_15_pyq_bank_delete_questions_and_traceability(self) -> None:
        import sqlite3
        import tempfile

        with tempfile.TemporaryDirectory() as tmpd:
            bank = pyq_engine.PyqBank(Path(tmpd) / "test_delete.db")
            bank.commit_reviewed_questions(
                questions=[
                    {"originalQNo": "Q1", "questionText": "Evaluate determinant of [[2, 3], [1, 4]].", "chapter": "Determinants", "marks": 1, "examYear": 2024, "paperSetCode": "65/1/1"},
                    {"originalQNo": "Q2", "questionText": "Find derivative of sin(x^2) with respect to x.", "chapter": "Continuity and Differentiability", "marks": 2, "examYear": 2024, "paperSetCode": "65/1/1"},
                ],
                filename="cbse_2024_set1.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2024,
                paper_set_code="65/1/1",
            )
            bank.commit_reviewed_questions(
                questions=[
                    {"originalQNo": "Q5", "questionText": "Solve differential equation dy/dx = y/x.", "chapter": "Differential Equations", "marks": 3, "examYear": 2025, "paperSetCode": "65/2/1"},
                ],
                filename="cbse_2025_set2.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2025,
                paper_set_code="65/2/1",
            )

            qs = bank.list_questions(exam_name="12th CBSE", subject="Mathematics")
            self.assertEqual(len(qs), 3)
            ev0 = bank.analyze_evidence(exam_name="12th CBSE", subject="Mathematics")
            self.assertEqual(sorted(ev0["sourceDocuments"]), ["cbse_2024_set1.pdf", "cbse_2025_set2.pdf"])

            # Delete the sole question from cbse_2025_set2.pdf -> should prune both question and its ingest_job traceability
            q_2025 = next(q for q in qs if q["sourcePdf"] == "cbse_2025_set2.pdf")
            removed = bank.delete_question(q_2025["id"])
            self.assertIsNotNone(removed)
            ev1 = bank.analyze_evidence(exam_name="12th CBSE", subject="Mathematics")
            self.assertEqual(ev1["verifiedQuestionCount"], 2)
            self.assertEqual(ev1["sourceDocuments"], ["cbse_2024_set1.pdf"])
            with sqlite3.connect(bank.db_path) as conn:
                jobs = [r[0] for r in conn.execute("SELECT source_pdf FROM ingest_jobs").fetchall()]
            self.assertEqual(jobs, ["cbse_2024_set1.pdf"])

            # Delete entire remaining source document + traceability
            del_bulk = bank.delete_by_filter(exam_name="12th CBSE", subject="Mathematics", source_pdf="cbse_2024_set1.pdf")
            self.assertEqual(del_bulk["deletedQuestions"], 2)
            self.assertEqual(del_bulk["deletedJobs"], 1)
            ev2 = bank.analyze_evidence(exam_name="12th CBSE", subject="Mathematics")
            self.assertEqual(ev2["verifiedQuestionCount"], 0)
            self.assertEqual(ev2["sourceDocuments"], [])

    def test_16_authentic_15yr_pyq_engine_categories_window_and_qa_report(self) -> None:
        import tempfile

        # 1. Verify sample papers, compartment papers & coaching material auto-exclude from main_board
        self.assertEqual(pyq_engine.detect_paper_category("CBSE_Physics_2024_55_1_1.pdf"), "main_board")
        self.assertEqual(pyq_engine.detect_paper_category("CBSE_Physics_SQP_2025.pdf"), "sample_paper")
        self.assertEqual(pyq_engine.detect_paper_category("Physics_Compartment_2023.pdf"), "compartment")
        self.assertEqual(pyq_engine.detect_paper_category("Physics_Supplementary_2022.pdf"), "supplementary")
        self.assertEqual(pyq_engine.detect_paper_category("Allen_Physics_Mock.pdf"), "unofficial_coaching")

        with tempfile.TemporaryDirectory() as tmpd:
            bank = pyq_engine.PyqBank(Path(tmpd) / "test_15yr.db")
            # Commit 2024 & 2022 main-board papers featuring exact Gauss Law + conceptually varied Gauss Law + Numerical
            bank.commit_reviewed_questions(
                questions=[
                    {"originalQNo": "Q12", "questionText": "State Gauss's law in electrostatics and use it to derive electric field due to an infinitely long straight uniformly charged wire.", "chapter": "Electric Charges and Fields", "topic": "Gauss Law", "marks": 3, "examYear": 2024, "paperSetCode": "55/1/1"},
                    {"originalQNo": "Q18", "questionText": "Obtain expression for equivalent capacitance of two capacitors connected in series.", "chapter": "Electrostatic Potential and Capacitance", "topic": "Capacitor Grouping", "marks": 2, "examYear": 2024, "paperSetCode": "55/1/1"},
                ],
                filename="CBSE_Physics_2024_Main.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2024,
                paper_set_code="55/1/1",
                raw_bytes=b"%PDF-1.4\n%fake-archive-bytes-2024\n%%EOF",
            )
            bank.commit_reviewed_questions(
                questions=[
                    {"originalQNo": "Q9", "questionText": "State Gauss's law in electrostatics and use it to derive electric field due to an infinitely long straight uniformly charged wire.", "chapter": "Electric Charges and Fields", "topic": "Gauss Law", "marks": 3, "examYear": 2022, "paperSetCode": "55/2/1"},
                    {"originalQNo": "Q15", "questionText": "Apply Gauss theorem to calculate outward electric flux through a closed cube enclosing dipole charges.", "chapter": "Electric Charges and Fields", "topic": "Gauss Law", "marks": 3, "examYear": 2020, "paperSetCode": "55/3/1"},
                ],
                filename="CBSE_Physics_2022_Main.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2022,
                paper_set_code="55/2/1",
            )
            # Ingest an official CBSE Sample Paper (SQP) and an older 2005 paper (outside 15-yr window 2012..2026)
            sqp_res = bank.commit_reviewed_questions(
                questions=[
                    {"originalQNo": "Q1", "questionText": "SQP question on dipole torque in uniform electric field.", "chapter": "Electric Charges and Fields", "topic": "Dipole", "marks": 1, "examYear": 2025, "paperSetCode": "SQP"},
                ],
                filename="CBSE_Physics_SQP_2025.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2025,
                paper_set_code="SQP",
            )
            self.assertEqual(sqp_res["paperCategory"], "sample_paper")
            self.assertTrue(sqp_res["excludedFromMainFrequency"])

            ev = bank.analyze_evidence(exam_name="12th CBSE", subject="Physics", window_years=15, end_year=2026)
            self.assertTrue(ev["sufficientData"])
            # SQP excluded from main frequency counts
            self.assertEqual(ev["verifiedQuestionCount"], 4)
            self.assertEqual(ev["windowInfo"]["excludedNonBoardCount"], 1)
            self.assertIn(2025, ev["windowInfo"]["missingYears"])
            self.assertGreater(len(ev["exactDuplicateClusters"]), 0)
            self.assertGreater(len(ev["conceptualClusters"]), 0)

            # Separate exact vs conceptual counts in repetition index (2 exact Gauss Law + 1 conceptual Gauss theorem)
            gauss_rec = next(r for r in ev["questionRepetitionIndex"] if "Gauss's law" in r["questionText"])
            self.assertEqual(gauss_rec["exactRepetitionCount"], 2)
            self.assertEqual(gauss_rec["conceptualRepetitionCount"], 1)
            self.assertEqual(gauss_rec["distinctYearsCount"], 3)

            # Original PDF archive preserved on disk
            saved_rows = bank.list_questions(exam_name="12th CBSE", subject="Physics")
            archived = [r for r in saved_rows if r["archivePdfPath"]]
            self.assertTrue(archived)
            self.assertTrue((Path(tmpd) / archived[0]["archivePdfPath"]).exists())

            # Candidate selection attaches historicalRecord cleanly
            cand_res = bank.select_research_candidates(mode="MOST REPEATED QUESTIONS", exam_name="12th CBSE", subject="Physics", window_years=15)
            top_cand = cand_res["candidates"][0]
            self.assertIn("historicalRecord", top_cand)
            self.assertEqual(top_cand["historicalRecord"]["exactRepetitionCount"], 2)
            self.assertEqual(top_cand["historicalRecord"]["conceptualRepetitionCount"], 1)

            # QA Report on sample paper populates internalVerificationReport and catches fabricated AI year claim
            ai_paper = {
                "exam": "12th CBSE",
                "subject": "Physics",
                "sections": [
                    {
                        "sectionName": "Section A",
                        "questions": [
                            {
                                "number": 1,
                                "type": "MCQ",
                                "marks": 1,
                                "chapter": "Current Electricity",
                                "questionText": "Find current when V = 6 V across R = 12 Ω.",
                                "options": ["0.5 A", "1/2 A", "2 A", "4 A"],
                                "correctAnswer": "0.5 A",
                                "stepByStepSolution": "I = 6 / 12 = 0.5 A",
                                "pyqReference": "Appeared in CBSE 2019",
                            }
                        ],
                    }
                ],
            }
            qa = verifiers.audit_and_score_paper_quality(ai_paper, pyq_bank=bank, is_board_standard=False)
            self.assertFalse(qa["ready"])
            # Physics verifier catches equivalent options '0.5 A' vs '1/2 A'
            self.assertTrue(any("equivalent mcq options" in e.lower() for e in qa["criticalErrors"]))
            self.assertIn("internalVerificationReport", qa)
            self.assertEqual(qa["internalVerificationReport"]["excludedNonBoardRecords"], 1)

    def test_17_dynamic_30_50_100_page_pdf_batch_truncation_resume_and_coverage(self) -> None:
        import io
        import tempfile
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

        def _make_pdf_bytes(num_pages: int, *, blank_pages: set[int] | None = None, scanned_pages: set[int] | None = None) -> bytes:
            writer = PdfWriter()
            font_dict = DictionaryObject(
                {NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")}
            )
            font_ref = writer._add_object(font_dict)
            for p_idx in range(1, num_pages + 1):
                pg = writer.add_blank_page(width=595, height=842)
                pg[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})})
                stream = DecodedStreamObject()
                if blank_pages and p_idx in blank_pages:
                    stream.set_data(b"")
                elif scanned_pages and p_idx in scanned_pages:
                    # Pure vector/scanned graphics (< 80 text chars) -> triggers isScanned=True
                    stream.set_data(b"2 w 80 600 220 100 re S")
                else:
                    line = (
                        f"BT /F1 12 Tf 50 740 Td (Q{p_idx}. State and apply Gauss theorem / Ohm's law for case {p_idx} [3 Marks]. "
                        f"Derive expression for electric field at distance r={p_idx} cm from charged wire.) Tj ET"
                    ).encode("latin1")
                    stream.set_data(line)
                pg[NameObject("/Contents")] = writer._add_object(stream)
            buf = io.BytesIO()
            writer.write(buf)
            return buf.getvalue()

        with tempfile.TemporaryDirectory() as tmpd:
            bank = pyq_engine.PyqBank(Path(tmpd) / "test_dynamic_pages.db")

            # Case A: 30-page PDF with deterministic extraction -> verify ALL 30 pages processed dynamically
            pdf_30 = _make_pdf_bytes(30, blank_pages={1, 30})
            job30 = bank.start_or_resume_extraction_job(
                filename="CBSE_Physics_30p_Compendium.pdf",
                raw_bytes=pdf_30,
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2024,
                paper_set_code="55/1/1",
                batch_size=5,
            )
            self.assertEqual(job30["coverage"]["totalPages"], 30)
            self.assertEqual([p for b in job30["batches"] for p in b], list(range(1, 31)))
            for idx_b, b_pages in enumerate(job30["batches"]):
                st30 = bank.process_extraction_batch(job_id=job30["job"]["jobId"], page_numbers=b_pages, batch_id=f"30b_{idx_b}")
            self.assertEqual(st30["coverage"]["completedPages"], 30)
            self.assertEqual(st30["coverage"]["missingPages"], [])
            self.assertTrue(st30["coverage"]["allPagesClean"])
            self.assertEqual(st30["coverage"]["coveragePercent"], 100.0)
            # Final content page (Q29) must be saved with accurate Page 29 reference
            saved30 = bank.list_questions(exam_name="12th CBSE", subject="Physics", limit=200)
            self.assertTrue(any(q["pageRef"] == "Page 29" for q in saved30))

            # Case B: 50-page mixed text+scanned PDF with simulated MAX_TOKENS truncation + Page 17 failure -> split + resume without duplicates!
            pdf_50 = _make_pdf_bytes(50, blank_pages={1}, scanned_pages={10, 11, 17, 49, 50})
            job50 = bank.start_or_resume_extraction_job(
                filename="CBSE_Math_50p_Mixed.pdf",
                raw_bytes=pdf_50,
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2023,
                paper_set_code="65/1/1",
                batch_size=4,
            )
            self.assertEqual(job50["coverage"]["totalPages"], 50)
            page17_attempts = {"count": 0}

            def _truncating_batch_llm(page_inputs: list[dict]) -> dict:
                # Simulate output token truncation whenever batch > 2 pages -> forces recursive binary split!
                if len(page_inputs) > 2:
                    return {"truncated": True, "pages": []}
                return {
                    "truncated": False,
                    "pages": [
                        {
                            "pageNumber": pi["pageNumber"],
                            "noQuestionsReason": "Cover page" if pi["pageNumber"] == 1 else "",
                            "questions": [] if pi["pageNumber"] == 1 else [
                                {
                                    "originalQNo": f"Q{pi['pageNumber']}",
                                    "questionText": f"Evaluate integral of x^{pi['pageNumber']} * exp(x) dx on domain R (Page {pi['pageNumber']}).",
                                    "chapter": "Integrals",
                                    "topic": "Integration by Parts",
                                    "marks": 3,
                                    "extractionConfidence": 0.94,
                                }
                            ],
                        }
                        for pi in page_inputs
                    ],
                }

            def _flaky_single_page_ocr(txt: str, img: bytes | None, mtype: str, pref: str, pnum: int) -> dict:
                if pnum == 1:
                    return {"truncated": False, "pages": [{"pageNumber": 1, "noQuestionsReason": "Cover page", "questions": []}]}
                if pnum == 17:
                    page17_attempts["count"] += 1
                    if page17_attempts["count"] <= 2:
                        raise RuntimeError("Simulated temporary Gemini 503 outage on Page 17")
                return {
                    "truncated": False,
                    "pages": [
                        {
                            "pageNumber": pnum,
                            "questions": [
                                {
                                    "originalQNo": f"Q{pnum}",
                                    "questionText": f"OCR extracted scanned problem number {pnum} for matrices determinant det([[1,{pnum}],[0,2]]).",
                                    "chapter": "Determinants",
                                    "topic": "Properties of Determinants",
                                    "marks": 2,
                                    "extractionConfidence": 0.9,
                                }
                            ],
                        }
                    ],
                }

            for idx_b, b_pages in enumerate(job50["batches"]):
                st50 = bank.process_extraction_batch(
                    job_id=job50["job"]["jobId"],
                    page_numbers=b_pages,
                    batch_id=f"50b_{idx_b}",
                    llm_batch_fn=_truncating_batch_llm,
                    llm_page_fn=_flaky_single_page_ocr,
                )

            # Page 17 failed twice on first run -> must NOT report 100% coverage!
            self.assertEqual(st50["coverage"]["totalPages"], 50)
            self.assertEqual(st50["failedPageNumbers"], [17])
            self.assertEqual(st50["coverage"]["failedPages"], 1)
            self.assertEqual(st50["coverage"]["completedPages"], 49)
            self.assertLess(st50["coverage"]["coveragePercent"], 100.0)
            self.assertFalse(st50["coverage"]["allPagesClean"])

            # Resume interrupted job -> should queue ONLY failed Page 17 and duplicate ZERO existing questions!
            resumed50 = bank.start_or_resume_extraction_job(
                filename="CBSE_Math_50p_Mixed.pdf",
                raw_bytes=pdf_50,
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2023,
                paper_set_code="65/1/1",
                batch_size=4,
                resume=True,
            )
            self.assertTrue(resumed50["resumed"])
            self.assertEqual([p for b in resumed50["batches"] for p in b], [17])
            res_retry = bank.process_extraction_batch(
                job_id=resumed50["job"]["jobId"],
                page_numbers=[17],
                batch_id="50_retry_17",
                llm_batch_fn=_truncating_batch_llm,
                llm_page_fn=_flaky_single_page_ocr,
            )
            self.assertEqual(res_retry["coverage"]["completedPages"], 50)
            self.assertEqual(res_retry["coverage"]["failedPages"], 0)
            self.assertTrue(res_retry["coverage"]["allPagesClean"])
            self.assertEqual(res_retry["coverage"]["coveragePercent"], 100.0)
            saved50 = bank.list_questions(exam_name="12th CBSE", subject="Mathematics", limit=200)
            self.assertEqual(len(saved50), 49)  # Page 1 cover had 0 Qs + Pages 2..50 had 49 unique Qs (zero duplicates!)

            # Case C: 100-page PDF -> dynamically processes all 100 pages including final Page 100!
            pdf_100 = _make_pdf_bytes(100)
            job100 = bank.start_or_resume_extraction_job(
                filename="CBSE_100p_Mega_Archive.pdf",
                raw_bytes=pdf_100,
                board="CBSE",
                exam_name="10th CBSE",
                subject="Science",
                exam_year=2022,
                paper_set_code="31/1/1",
                batch_size=5,
            )
            self.assertEqual(job100["coverage"]["totalPages"], 100)
            self.assertEqual(len(job100["batches"]), 20)
            for idx_b, b_pages in enumerate(job100["batches"]):
                st100 = bank.process_extraction_batch(job_id=job100["job"]["jobId"], page_numbers=b_pages, batch_id=f"100b_{idx_b}")
            self.assertEqual(st100["coverage"]["completedPages"], 100)
            self.assertEqual(st100["coverage"]["missingPages"], [])
            self.assertTrue(st100["coverage"]["allPagesClean"])
            saved100 = bank.list_questions(exam_name="10th CBSE", subject="Science", limit=250)
            self.assertEqual(len(saved100), 100)
            self.assertTrue(any(q["pageRef"] == "Page 100" for q in saved100))

    def test_18_single_button_ui_no_sameCluster_and_binary_pdf_upload(self):
        import json
        import urllib.parse
        from email.message import Message
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
        import server as srv

        html = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="pyqBatchExtractBtn"', html)
        self.assertIn('id="pyqDropzone"', html)
        self.assertIn('id="pyqFileInput" type="file" multiple', html)
        self.assertIn('id="pyqSkipDuplicatesToggle"', html)
        self.assertIn('id="pyqVerifyAllBtn"', html)
        self.assertIn('id="pyqFileSelectionList"', html)
        self.assertIn("Extract &amp; Create PDF Database(s)", html)
        self.assertNotIn('id="pyqIngestBtn"', html)
        self.assertIn('class="advanced-drawer"', html)

        gc_js = (ROOT_DIR / "gemini_client.js").read_text(encoding="utf-8")
        self.assertNotIn("sameCluster", gc_js)
        self.assertIn("!plainText && !b64Data && !renderedPages.length", gc_js)
        self.assertEqual(srv.CORE_FLASH_MODEL, "gemini-3-flash-preview")
        self.assertEqual(srv.FAST_LITE_MODEL, "gemini-3.1-flash-lite")
        self.assertEqual(srv.resolve_stage_model("smart-hybrid", "audit"), "gemini-3-flash-preview")
        self.assertEqual(srv.resolve_stage_model("smart-hybrid", "ocr"), "gemini-3.1-flash-lite")
        self.assertEqual(srv.resolve_stage_model("gemini-2.5-flash", "draft"), "gemini-3-flash-preview")
        self.assertEqual(srv.resolve_stage_model("gemini-2.5-flash-lite", "ocr"), "gemini-3.1-flash-lite")

        writer = PdfWriter()
        font_dict = DictionaryObject(
            {NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")}
        )
        font_ref = writer._add_object(font_dict)
        for pno in range(1, 10):
            pg = writer.add_blank_page(width=595, height=842)
            pg[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})})
            stream = DecodedStreamObject()
            line = (
                f"BT /F1 12 Tf 50 740 Td (Q{pno}. State Gauss theorem in electrostatics and compute electric flux case {pno} [3 Marks].) Tj ET"
            ).encode("latin1")
            stream.set_data(line)
            pg[NameObject("/Contents")] = writer._add_object(stream)
        buf = io.BytesIO()
        writer.write(buf)
        pdf_bytes = buf.getvalue()

        def _invoke_post(req_path: str, body_bytes: bytes, hdrs: dict[str, str]) -> dict:
            h = srv.ExampointHandler.__new__(srv.ExampointHandler)
            h.path = req_path
            h.rfile = io.BytesIO(body_bytes)
            h.wfile = io.BytesIO()
            msg = Message()
            for k, v in hdrs.items():
                msg[k] = v
            msg["Content-Length"] = str(len(body_bytes))
            h.headers = msg
            captured = {}

            def _cap_json(status_code: int, payload_obj: dict) -> None:
                captured["status"] = status_code
                captured["body"] = payload_obj

            h._send_json = _cap_json
            h.do_POST()
            self.assertEqual(captured.get("status"), 200, f"Unexpected status on {req_path}: {captured}")
            return captured["body"]

        with tempfile.TemporaryDirectory() as tmpdir:
            temp_bank = pyq_engine.PyqBank(Path(tmpdir) / "binary_upload_test.db")
            orig_bank = srv.PYQ_BANK
            srv.PYQ_BANK = temp_bank
            try:
                meta = urllib.parse.quote(json.dumps({
                    "filename": "CBSE_Physics_9p_Binary.pdf",
                    "board": "CBSE",
                    "examName": "12th CBSE",
                    "subject": "Physics",
                    "examYear": 2024,
                    "paperSetCode": "55/1/1",
                    "paperCategory": "main_board",
                    "batchSize": 4,
                    "resume": True,
                }))
                start_res = _invoke_post(
                    "/api/pyq/job/start",
                    pdf_bytes,
                    {"Content-Type": "application/pdf", "X-Exampoint-Meta": meta},
                )
                self.assertEqual(start_res["coverage"]["totalPages"], 9)
                job_id = start_res["job"]["jobId"]
                last_res = start_res
                for idx, batch_pages in enumerate(start_res["batches"]):
                    last_res = _invoke_post(
                        "/api/pyq/job/process-batch",
                        json.dumps({
                            "jobId": job_id,
                            "pageNumbers": batch_pages,
                            "batchId": f"bin_b_{idx}",
                            "deterministicOnly": True,
                        }).encode("utf-8"),
                        {"Content-Type": "application/json"},
                    )
                self.assertEqual(last_res["coverage"]["completedPages"], 9)
                self.assertEqual(last_res["coverage"]["coveragePercent"], 100.0)
                self.assertTrue(last_res["coverage"]["allPagesClean"])

                # Duplicate upload with skipDuplicates=True skips immediately with alreadyCompleted=True
                dup_meta = urllib.parse.quote(json.dumps({
                    "filename": "CBSE_Physics_9p_Binary.pdf",
                    "board": "CBSE",
                    "examName": "12th CBSE",
                    "subject": "Physics",
                    "skipDuplicates": True,
                }))
                dup_res = _invoke_post(
                    "/api/pyq/job/start",
                    pdf_bytes,
                    {"Content-Type": "application/pdf", "X-Exampoint-Meta": dup_meta},
                )
                self.assertTrue(dup_res.get("alreadyCompleted"))
                self.assertEqual(dup_res.get("batches"), [])

                # Batch promote all clean pending PYQs to verified
                ver_res = _invoke_post(
                    "/api/pyq/verify-all",
                    json.dumps({"examName": "12th CBSE", "subject": "Physics"}).encode("utf-8"),
                    {"Content-Type": "application/json"},
                )
                self.assertGreaterEqual(ver_res.get("verifiedCount", 0), 9)
            finally:
                srv.PYQ_BANK = orig_bank

    def test_19_anti_redundancy_28_questions_not_78_and_side_by_side_api(self):
        import urllib.parse
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
        import server as srv

        html = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="pyqSideBySideModal"', html)
        self.assertIn('id="sbsPdfPageContainer"', html)
        self.assertIn('id="sbsQuestionsContainer"', html)

        # Construct 78 noisy extracted items originating from a 28-question paper:
        # 28 real questions + 15 split sub-parts + 10 split OR alternatives + 15 bilingual/batch duplicates + 10 instruction lines = 78 items
        noisy_78 = []
        for qn in range(1, 29):
            noisy_78.append({
                "originalQNo": f"Q{qn}",
                "questionText": f"State and solve physics board problem number {qn} with constant k={qn * 3}.",
                "chapter": "Electrostatics",
                "marks": 2 if qn <= 18 else 3,
                "sourcePdf": "CBSE_28Q_Board.pdf",
                "pageRef": f"Page {min(12, (qn + 2) // 3)}",
            })
        for qn in range(1, 16):
            noisy_78.append({
                "originalQNo": f"Q{qn}(b)",
                "questionText": f"Hence calculate potential difference for subpart (b) of problem {qn}.",
                "chapter": "Electrostatics",
                "marks": 1,
                "sourcePdf": "CBSE_28Q_Board.pdf",
                "pageRef": f"Page {min(12, (qn + 2) // 3)}",
            })
        for qn in range(16, 26):
            noisy_78.append({
                "originalQNo": f"Q{qn} OR",
                "questionText": f"Derive alternate expression for field intensity in choice {qn}.",
                "chapter": "Electrostatics",
                "marks": 3,
                "sourcePdf": "CBSE_28Q_Board.pdf",
                "pageRef": f"Page {min(12, (qn + 2) // 3)}",
            })
        for qn in range(1, 16):
            noisy_78.append({
                "originalQNo": f"Q.{qn}",
                "questionText": f"State and solve physics board problem number {qn} with constant k={qn * 3}.",
                "chapter": "Electrostatics",
                "marks": 2,
                "sourcePdf": "CBSE_28Q_Board.pdf",
                "pageRef": f"Page {min(12, (qn + 2) // 3 + 1)}",
            })
        for b_idx in range(10):
            noisy_78.append({
                "originalQNo": "",
                "questionText": f"General Instructions: Section {'ABCDE'[b_idx % 5]} - All questions are compulsory.",
                "marks": 1,
                "sourcePdf": "CBSE_28Q_Board.pdf",
                "pageRef": "Page 1",
            })
        self.assertEqual(len(noisy_78), 78)

        deduped = pyq_engine._deduplicate_paper_items(noisy_78)
        self.assertEqual(len(deduped), 28)
        q20 = next(q for q in deduped if q["originalQNo"] == "Q20")
        self.assertIn("[OR]", q20["questionText"])

        with tempfile.TemporaryDirectory() as tmpdir:
            bank = pyq_engine.PyqBank(Path(tmpdir) / "dedup28.db")
            add_res = bank.add_questions(
                noisy_78,
                default_board="CBSE",
                default_exam="12th CBSE",
                default_subject="Physics",
                default_source_pdf="CBSE_28Q_Board.pdf",
            )
            self.assertEqual(add_res["inserted"], 28)
            stored = bank.list_questions(exam_name="12th CBSE", subject="Physics", limit=100)
            self.assertEqual(len(stored), 28)

            # Verify archived PDF page image rendering helper returns PNG bytes
            w = PdfWriter()
            pg = w.add_blank_page(width=595, height=842)
            font_ref = w._add_object(DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")}))
            pg[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})})
            st = DecodedStreamObject()
            st.set_data(b"BT /F1 12 Tf 50 740 Td (Q1. Test archived PDF render) Tj ET")
            pg[NameObject("/Contents")] = w._add_object(st)
            pdf_buf = io.BytesIO()
            w.write(pdf_buf)
            job = bank.start_or_resume_extraction_job(
                filename="CBSE_28Q_Board.pdf",
                raw_bytes=pdf_buf.getvalue(),
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
            )
            self.assertTrue(job["job"]["archivePdfPath"])
            png_bytes = bank.get_archived_pdf_page_image(source_pdf="CBSE_28Q_Board.pdf", page_num=1)
            self.assertIsNotNone(png_bytes)
            self.assertTrue(png_bytes.startswith(b"\x89PNG"))

    def test_20_flagged_diagram_repair_and_one_stop_verify_all(self):
        import json
        from email.message import Message
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
        import server as srv

        html = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="pyqFixFlaggedBtn"', html)
        self.assertIn('id="sbsFixFlaggedBtn"', html)
        self.assertIn('id="pyqPdfVaultsContainer"', html)
        self.assertIn('id="pyqAdvancedAnalyticsDrawer"', html)
        self.assertIn("One-Stop Verify All PDF Qs", html)

        w = PdfWriter()
        pg = w.add_blank_page(width=595, height=842)
        font_ref = w._add_object(DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")}))
        pg[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})})
        st = DecodedStreamObject()
        st.set_data(b"2 w 80 500 220 140 re S BT /F1 12 Tf 50 720 Td (Q14. Find equivalent resistance across A and B. [3 Marks]) Tj ET")
        pg[NameObject("/Contents")] = w._add_object(st)
        pdf_buf = io.BytesIO()
        w.write(pdf_buf)

        with tempfile.TemporaryDirectory() as tmpdir:
            bank = pyq_engine.PyqBank(Path(tmpdir) / "repair_test.db")
            bank.start_or_resume_extraction_job(
                filename="CBSE_Circuit_Test.pdf",
                raw_bytes=pdf_buf.getvalue(),
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2024,
                paper_set_code="55/1/1",
            )
            add = bank.add_questions(
                [
                    {"originalQNo": "Q1", "questionText": "State Gauss law in electrostatics cleanly.", "marks": 2, "pageRef": "Page 1", "examYear": 2024, "paperSetCode": "55/1/1"},
                    {"originalQNo": "Q14", "questionText": "Find equivalent resistance across A and B.", "marks": 3, "pageRef": "Page 1", "examYear": 2024, "paperSetCode": "55/1/1"},
                    {"originalQNo": "Q19", "questionText": "Draw labelled Wheatstone bridge balanced circuit diagram.", "marks": 3, "pageRef": "Page 1", "examYear": 2024, "paperSetCode": "55/1/1"},
                ],
                default_board="CBSE",
                default_exam="12th CBSE",
                default_subject="Physics",
                default_source_pdf="CBSE_Circuit_Test.pdf",
            )
            q_ids = add["insertedIds"]
            self.assertEqual(len(q_ids), 3)
            # User flags Q14 and Q19 because their diagrams were missing/wrong
            bank.update_question_review(q_ids[1], verification_status="flagged_uncertain", review_reason="Diagram missing")
            bank.update_question_review(q_ids[2], verification_status="flagged_uncertain", review_reason="Diagram incorrect")

            def _mock_repair_llm(rec, page_png, note):
                self.assertIsNotNone(page_png)
                return {
                    "questionText": rec["questionText"] + " (diagram verified)",
                    "diagramBBox": [200, 120, 480, 560],
                    "diagramDescription": f"Repaired circuit diagram for {rec['originalQNo']}",
                    "svgDiagram": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 240 120'><rect x='20' y='20' width='200' height='80' fill='none' stroke='#222'/></svg>",
                    "hasDiagramOrTable": True,
                }

            rep = bank.repair_flagged_questions(
                exam_name="12th CBSE",
                subject="Physics",
                source_pdf="CBSE_Circuit_Test.pdf",
                auto_verify=True,
                llm_repair_fn=_mock_repair_llm,
            )
            self.assertEqual(rep["repairedCount"], 2)
            for r in rep["repaired"]:
                self.assertEqual(r["verificationStatus"], "verified")
                self.assertTrue(r["hasDiagramOrTable"])
                self.assertIn("<svg", r["svgDiagram"])

            # Verify remaining clean pending Q1 promotes in one stop
            ver = bank.verify_all_pending(exam_name="12th CBSE", subject="Physics", source_pdf="CBSE_Circuit_Test.pdf")
            self.assertEqual(ver["verifiedCount"], 1)
            all_qs = bank.list_questions(exam_name="12th CBSE", subject="Physics")
            self.assertTrue(all(q["verificationStatus"] == "verified" for q in all_qs))

            # Also verify POST /api/pyq/repair-flagged endpoint handler works cleanly
            orig_bank = srv.PYQ_BANK
            srv.PYQ_BANK = bank
            try:
                bank.update_question_review(q_ids[1], verification_status="flagged_uncertain")
                h = srv.ExampointHandler.__new__(srv.ExampointHandler)
                h.path = "/api/pyq/repair-flagged"
                body_b = json.dumps({"questionIds": [q_ids[1]], "deterministicOnly": True, "autoVerify": True}).encode("utf-8")
                h.rfile = io.BytesIO(body_b)
                h.wfile = io.BytesIO()
                msg = Message()
                msg["Content-Type"] = "application/json"
                msg["Content-Length"] = str(len(body_b))
                h.headers = msg
                cap = {}
                h._send_json = lambda sc, po: cap.update({"status": sc, "body": po})
                h.do_POST()
                self.assertEqual(cap["status"], 200)
                self.assertEqual(cap["body"]["repairedCount"], 1)
                self.assertEqual(cap["body"]["repaired"][0]["verificationStatus"], "verified")
            finally:
                srv.PYQ_BANK = orig_bank


if __name__ == "__main__":
    unittest.main(verbosity=2)
