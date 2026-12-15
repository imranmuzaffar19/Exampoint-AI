/**
 * Pure-browser Gemini REST API + Board DOCX exporter for static hosting (GitHub Pages).
 * Automatically used when the optional Python backend (/api/*) is not running.
 */
(() => {
  "use strict";

  const DEFAULT_MODEL = "gemini-3.1-flash-lite";

  const PAPER_SET_BLUEPRINTS = [
    {
      setLabel: "Paper 1 (Set A)",
      focusTitle: "High-Yield Core Mock",
      directive: "Prioritize the top 5 highest-weightage chapters from the 15-year analysis with balanced official difficulty.",
    },
    {
      setLabel: "Paper 2 (Set B)",
      focusTitle: "Most Repeated PYQ Archetypes",
      directive: "Model questions after concepts asked across the last 15 years, using fresh numerical values and scenarios.",
    },
    {
      setLabel: "Paper 3 (Set C)",
      focusTitle: "Conceptual & Competency Focus",
      directive: "Emphasize Assertion-Reason, Statement-I/II, graph interpretation, and real-world/case-study reasoning.",
    },
    {
      setLabel: "Paper 4 (Set D)",
      focusTitle: "Numerical & Multi-Step Application",
      directive: "Emphasize multi-step calculations, formula combinations, and unit/sign-convention precision.",
    },
    {
      setLabel: "Paper 5 (Set E)",
      focusTitle: "Rank-Booster Challenge Mock",
      directive: "Include higher-discrimination twist questions, boundary cases, and predicted next-exam sleeper topics.",
    },
  ];

  function validateModelName(model) {
    const cleaned = String(model || DEFAULT_MODEL).trim();
    if (!/^[a-zA-Z0-9._-]+$/.test(cleaned)) {
      throw new Error("Invalid Gemini model identifier.");
    }
    return cleaned;
  }

  const SUPERSCRIPTS = {
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
    "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
    "+": "⁺", "-": "⁻",
  };

  function toSuperscript(str) {
    return String(str).replace(/[0-9+\-]/g, (c) => SUPERSCRIPTS[c] || c);
  }

  function repairJsonLatexEscapes(rawText) {
    let out = String(rawText || "");
    out = out.replace(
      /(?<!\\)\\(times|theta|tau|tan|to|frac|forall|beta|binom|rho|right|rightarrow|neq|nu|nabla)\b/g,
      "\\\\$1"
    );
    out = out.replace(/(?<!\\)\\(?!(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))/g, "\\\\");
    return out;
  }

  function normalizeMathText(text) {
    if (text === null || text === undefined) return "";
    let s = String(text);

    // Recover control characters produced by unescaped JSON \t, \f, \b, \r in LaTeX
    s = s.replace(/\x09(imes|heta|au|an\b|o\b)/g, (_, k) => ({ imes: "×", heta: "θ", au: "τ", an: "tan", o: "→" }[k]));
    s = s.replace(/\x0c(rac)\b/g, "\\frac");
    s = s.replace(/\x08(eta)\b/g, "β");
    s = s.replace(/\x0d(ho|ightarrow|ight)\b/g, (_, k) => ({ ho: "ρ", ightarrow: "→", ight: "" }[k]));

    // Strip $...$ or $$...$$ delimiters
    s = s.replace(/\$\$([^$]+)\$\$/g, "$1");
    s = s.replace(/\$([^$\n]+)\$/g, "$1");

    // Convert \frac{a}{b}
    for (let i = 0; i < 3; i += 1) {
      s = s.replace(/\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}/g, (_, a, b) => {
        const simple = /^[A-Za-z0-9.π]+$/.test(a.trim()) && /^[A-Za-z0-9.π]+$/.test(b.trim());
        return simple ? `${a}/${b}` : `(${a})/(${b})`;
      });
    }

    // Convert \sqrt{x}
    s = s.replace(/\\sqrt\s*\{([^{}]+)\}/g, (_, x) =>
      /^[A-Za-z0-9]+$/.test(x.trim()) ? `√${x}` : `√(${x})`
    );

    const replacements = [
      [/\\times\b/g, "×"],
      [/\\div\b/g, "÷"],
      [/\\cdot\b/g, "·"],
      [/\\pm\b/g, "±"],
      [/\\mp\b/g, "∓"],
      [/\\leq?\b/g, "≤"],
      [/\\geq?\b/g, "≥"],
      [/\\neq?\b/g, "≠"],
      [/\\approx\b/g, "≈"],
      [/\\equiv\b/g, "≡"],
      [/\\propto\b/g, "∝"],
      [/\\infty\b/g, "∞"],
      [/\\rightarrow\b|\\to\b/g, "→"],
      [/\\leftarrow\b/g, "←"],
      [/\\leftrightarrow\b/g, "↔"],
      [/\\Rightarrow\b/g, "⇒"],
      [/\\degree\b|\^\\circ\b|\\circ\b/g, "°"],
      [/\\pi\b/g, "π"],
      [/\\theta\b/g, "θ"],
      [/\\alpha\b/g, "α"],
      [/\\beta\b/g, "β"],
      [/\\gamma\b/g, "γ"],
      [/\\delta\b/g, "δ"],
      [/\\Delta\b/g, "Δ"],
      [/\\lambda\b/g, "λ"],
      [/\\mu\b/g, "μ"],
      [/\\nu\b/g, "ν"],
      [/\\rho\b/g, "ρ"],
      [/\\sigma\b/g, "σ"],
      [/\\varphi\b|\\phi\b/g, "φ"],
      [/\\omega\b/g, "ω"],
      [/\\Omega\b/g, "Ω"],
      [/\\varepsilon\b|\\epsilon\b/g, "ε"],
      [/\\tau\b/g, "τ"],
      [/\\int\b/g, "∫"],
      [/\\sum\b/g, "∑"],
      [/\\partial\b/g, "∂"],
      [/\\(sin|cos|tan|log|ln)\b/g, "$1"],
      [/\\left\b|\\right\b/g, ""],
      [/\\(?:text|mathrm|mathbf|mathit)\s*\{([^{}]+)\}/g, "$1"],
    ];
    for (const [pat, rep] of replacements) {
      s = s.replace(pat, rep);
    }

    s = s.replace(/\^\{([0-9+\-]+)\}/g, (_, exp) => toSuperscript(exp));
    s = s.replace(/\^(-?[0-9])(?![0-9])/g, (_, exp) => toSuperscript(exp));
    s = s.replace(/[ \t]{2,}/g, " ");
    return s.trim();
  }

  function normalizePaperMath(paper) {
    if (!paper || typeof paper !== "object") return paper;
    for (const k of ["paperTitle", "difficulty", "paperMode"]) {
      if (typeof paper[k] === "string") paper[k] = normalizeMathText(paper[k]);
    }
    if (Array.isArray(paper.generalInstructions)) {
      paper.generalInstructions = paper.generalInstructions.map((x) => normalizeMathText(x));
    }
    for (const sec of paper.sections || []) {
      if (!sec) continue;
      if (typeof sec.sectionName === "string") sec.sectionName = normalizeMathText(sec.sectionName);
      if (typeof sec.description === "string") sec.description = normalizeMathText(sec.description);
      for (const q of sec.questions || []) {
        if (!q) continue;
        for (const f of ["questionText", "correctAnswer", "stepByStepSolution", "pyqReference", "chapter"]) {
          if (typeof q[f] === "string") q[f] = normalizeMathText(q[f]);
        }
        if (Array.isArray(q.options)) {
          q.options = q.options.map((o) => normalizeMathText(o));
        }
        if (q.orQuestion && typeof q.orQuestion === "object") {
          for (const f of ["questionText", "correctAnswer", "stepByStepSolution"]) {
            if (typeof q.orQuestion[f] === "string") q.orQuestion[f] = normalizeMathText(q.orQuestion[f]);
          }
        }
      }
    }
    return paper;
  }

  function enforceMcqConsistency(paper) {
    normalizePaperMath(paper);
    for (const sec of paper?.sections || []) {
      for (const q of sec?.questions || []) {
        const opts = q?.options || [];
        if (!opts.length) continue;
        const ans = String(q.correctAnswer || "").trim();
        const m1 = ans.match(/^(?:option\s*)?\(?([A-Da-d])\)?\.?$/i);
        if (m1) {
          const idx = m1[1].toUpperCase().charCodeAt(0) - 65;
          if (idx >= 0 && idx < opts.length) {
            q.correctAnswer = opts[idx];
            continue;
          }
        }
        const m2 = ans.match(/^\(?([A-Da-d])[).:]\s*(.+)$/i);
        if (m2) {
          const idx = m2[1].toUpperCase().charCodeAt(0) - 65;
          if (idx >= 0 && idx < opts.length) q.correctAnswer = opts[idx];
        }
      }
    }
    return paper;
  }

  function extractJsonFromText(text) {
    const cleaned = String(text || "").trim();
    if (!cleaned) throw new Error("Gemini returned an empty response.");

    const tryParse = (cand) => {
      const repaired = repairJsonLatexEscapes(cand);
      try {
        return JSON.parse(repaired);
      } catch (_) {
        return JSON.parse(cand);
      }
    };

    try {
      return tryParse(cleaned);
    } catch (_) {}

    const fenced = cleaned.match(/```(?:json)?\s*([\s\S]*?)```/i);
    if (fenced) {
      try {
        return tryParse(fenced[1].trim());
      } catch (_) {}
    }

    const first = cleaned.indexOf("{");
    const last = cleaned.lastIndexOf("}");
    if (first !== -1 && last > first) {
      return tryParse(cleaned.slice(first, last + 1));
    }
    throw new Error("Model response did not contain a valid JSON object.");
  }

  function extractGroundingSources(responseJson) {
    const candidates = responseJson?.candidates || [];
    if (!candidates.length) return { searchQueries: [], webSources: [] };
    const metadata = candidates[0].groundingMetadata || {};
    const queries = metadata.webSearchQueries || [];
    const chunks = metadata.groundingChunks || [];
    const seen = new Set();
    const sources = [];
    for (const chunk of chunks) {
      const web = chunk?.web || {};
      const url = String(web.uri || "").trim();
      const title = String(web.title || "").trim() || url;
      if (url && !seen.has(url)) {
        seen.add(url);
        sources.push({ title, url });
      }
    }
    return { searchQueries: queries, webSources: sources };
  }

  async function postGenerateContent({ apiKey, model, prompt, systemInstruction, temperature, useSearch, timeoutMs }) {
    const safeModel = validateModelName(model);
    const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(safeModel)}:generateContent`;

    const generationConfig = {
      temperature,
      maxOutputTokens: 32768,
    };
    if (!useSearch) {
      generationConfig.responseMimeType = "application/json";
    }

    const body = {
      system_instruction: { parts: [{ text: systemInstruction }] },
      contents: [{ role: "user", parts: [{ text: prompt }] }],
      generationConfig,
    };
    if (useSearch) {
      body.tools = [{ google_search: {} }];
    }

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const resp = await fetch(endpoint, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "x-goog-api-key": apiKey,
        },
        body: JSON.stringify(body),
        signal: controller.signal,
      });
      const json = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        const msg = json?.error?.message || `HTTP ${resp.status}`;
        throw new Error(`Gemini API HTTP ${resp.status}: ${msg}`);
      }
      return json;
    } catch (err) {
      if (err.name === "AbortError") {
        throw new Error(`Request timed out contacting Gemini API (${safeModel}).`);
      }
      throw err;
    } finally {
      clearTimeout(timer);
    }
  }

  async function callGeminiWithSearch({ apiKey, model, prompt, systemInstruction, temperature = 0.25, timeoutMs = 120000 }) {
    const safeModel = validateModelName(model);
    const attempts = [
      [safeModel, true, Math.min(timeoutMs, 30000)],
      [safeModel, false, timeoutMs],
    ];
    if (safeModel !== DEFAULT_MODEL) {
      attempts.push([DEFAULT_MODEL, false, timeoutMs]);
    }

    let responseJson = null;
    let lastError = null;
    let effectiveModel = safeModel;
    let fallbackNote = "";

    for (let i = 0; i < attempts.length; i += 1) {
      const [candModel, useSearch, candTimeout] = attempts[i];
      try {
        responseJson = await postGenerateContent({
          apiKey,
          model: candModel,
          prompt,
          systemInstruction,
          temperature,
          useSearch,
          timeoutMs: candTimeout,
        });
        effectiveModel = candModel;
        if (!useSearch && lastError) {
          fallbackNote = `Google Search Grounding unavailable on this API key/tier (${lastError}); generated directly using ${effectiveModel}.`;
        }
        break;
      } catch (err) {
        lastError = err.message || String(err);
        if (lastError.includes("API_KEY_INVALID") || lastError.includes("HTTP 401")) {
          throw err;
        }
        if (i === attempts.length - 1) throw err;
      }
    }

    const candidates = responseJson?.candidates || [];
    if (!candidates.length) {
      const reason = responseJson?.promptFeedback?.blockReason;
      throw new Error(`Gemini returned no candidates${reason ? ` (blocked: ${reason})` : ""}.`);
    }
    const parts = candidates[0]?.content?.parts || [];
    const fullText = parts.map((p) => p.text || "").join("\n").trim();
    const parsed = extractJsonFromText(fullText);
    const grounding = extractGroundingSources(responseJson);
    grounding.effectiveModel = effectiveModel;
    if (fallbackNote) grounding.fallbackNote = fallbackNote;
    return { parsed, grounding };
  }

  function resolveBoardBlueprint(exam, subject, syllabusCtx) {
    const ex = String(exam || "").toLowerCase();
    const sub = String(subject || "").toLowerCase();

    if (ex.includes("12th cbse")) {
      if (["math", "account", "econom", "business", "english"].some((k) => sub.includes(k))) {
        return {
          totalQuestions: sub.includes("math") ? 38 : 34,
          maxMarks: 80,
          durationMinutes: 180,
          officialMcqs: 20,
          strictExactCount: true,
          sectionsGuide:
            "Exact CBSE 80-Mark 5-Section Pattern (38 questions for Maths: Section A = 18 MCQs + 2 Assertion-Reason of 1M each; Section B = 5 VSA of 2M; Section C = 6 SA of 3M; Section D = 4 LA of 5M; Section E = 3 Case-Study of 4M; or 34 Qs for Commerce/English). Include OR choices (`orQuestion`) in select Sections B, C, and D.",
        };
      }
      return {
        totalQuestions: 33,
        maxMarks: 70,
        durationMinutes: 180,
        officialMcqs: 16,
        strictExactCount: true,
        sectionsGuide:
          "Exact CBSE 70-Mark 5-Section Pattern (33 questions total): Section A = 16×1M (12 MCQs + 4 Assertion-Reason); Section B = 5×2M VSA; Section C = 7×3M SA; Section D = 2×4M Case-Study; Section E = 3×5M Long Answer (each with internal OR choice via `orQuestion`).",
      };
    }

    if (ex.includes("12th jkbose")) {
      if (["physics", "chem", "bio"].some((k) => sub.includes(k))) {
        return {
          totalQuestions: 31,
          maxMarks: 70,
          durationMinutes: 180,
          officialMcqs: 10,
          strictExactCount: true,
          sectionsGuide:
            "Exact JKBOSE Class 12 70-Mark 4-Section Pattern (31 questions total): Section A = 10×1M Objective/MCQ; Section B = 9×2M VSA; Section C = 9×3M SA; Section D = 3×5M Long Answer (each with internal OR choice via `orQuestion`).",
        };
      }
      return {
        totalQuestions: 28,
        maxMarks: 80,
        durationMinutes: 180,
        officialMcqs: 10,
        strictExactCount: false,
        sectionsGuide:
          "Official JKBOSE Class 12 80-Mark 4-Section Pattern (Section A Objective/MCQ 1M, Section B VSA 2M, Section C SA 3M/4M, Section D Long Answer 5M/6M with OR choices via `orQuestion`).",
      };
    }

    if (ex.includes("10th cbse")) {
      const total = sub.includes("science") ? 39 : sub.includes("math") ? 38 : 37;
      return {
        totalQuestions: total,
        maxMarks: 80,
        durationMinutes: 180,
        officialMcqs: 20,
        strictExactCount: true,
        sectionsGuide: `Exact CBSE Class 10 80-Mark 5-Section Pattern (${total} questions total: Section A 20×1M, B 6×2M, C 7×3M, D 3×5M with OR choices, E 3×4M Case-Study).`,
      };
    }

    if (ex.includes("10th jkbose")) {
      return {
        totalQuestions: 28,
        maxMarks: 80,
        durationMinutes: 180,
        officialMcqs: 10,
        strictExactCount: false,
        sectionsGuide:
          "Official JKBOSE Class 10 80-Mark 4-Section Pattern (Section A Objective/MCQ 1M, B VSA 2M, C SA 3M/4M, D Long Answer 5M with OR choices).",
      };
    }

    if (ex.includes("jee main")) {
      const isAll = sub.includes("all") || sub.includes("pcm");
      const total = isAll ? 75 : 25;
      return {
        totalQuestions: total,
        maxMarks: total * 4,
        durationMinutes: isAll ? 180 : 60,
        officialMcqs: isAll ? 60 : 20,
        strictExactCount: true,
        sectionsGuide: `Official NTA JEE Main Pattern (${total} questions: ${isAll ? 60 : 20} MCQs + ${isAll ? 15 : 5} Numerical Value questions, +4/-1 marking).`,
      };
    }

    if (ex.includes("neet")) {
      const isAll = sub.includes("all") || sub.includes("pcb");
      const total = sub.includes("bio") || isAll ? 90 : 45;
      return {
        totalQuestions: total,
        maxMarks: total * 4,
        durationMinutes: total === 90 ? 90 : 45,
        officialMcqs: total,
        strictExactCount: true,
        sectionsGuide: `Official NTA NEET UG NCERT-based MCQ Pattern (${total} compulsory MCQs, +4/-1 marking).`,
      };
    }

    return {
      totalQuestions: 25,
      maxMarks: 100,
      durationMinutes: 180,
      officialMcqs: 10,
      strictExactCount: false,
      sectionsGuide: syllabusCtx?.paperFormatSummary || "Follow the official latest exam blueprint, marks distribution, and internal choice rules.",
    };
  }

  function formatSyllabusConstraints(syllabusCtx, appearingYear) {
    if (!syllabusCtx || typeof syllabusCtx !== "object") {
      return `- Strictly follow the official ${appearingYear} syllabus (including rationalized/updated deletions).`;
    }
    const lines = [`- Appearing Exam Year: ${syllabusCtx.appearingYear || appearingYear}`];
    if (syllabusCtx.effectiveBoardNotice) {
      lines.push(`- Official Syllabus Rule: ${syllabusCtx.effectiveBoardNotice}`);
    }
    const included = [];
    for (const unit of syllabusCtx.includedUnits || []) {
      for (const ch of unit?.chapters || []) {
        if (ch?.chapter) {
          const topics = (ch.includedTopics || []).slice(0, 5).join(", ");
          included.push(`${ch.chapter}${topics ? ` (${topics})` : ""}`);
        }
      }
    }
    if (included.length) {
      lines.push(`- ONLY USE THESE PRESCRIBED CHAPTERS/TOPICS: ${included.join("; ")}`);
    }
    const deleted = (syllabusCtx.deletedOrExcludedTopics || []).filter(Boolean);
    if (deleted.length) {
      lines.push(`- STRICTLY FORBIDDEN (DELETED/EXCLUDED IN ${appearingYear}): ${deleted.join("; ")}`);
    }
    return lines.join("\n");
  }

  async function fetchSyllabusBrowser(payload) {
    const exam = String(payload.exam || "12th CBSE").trim();
    const subject = String(payload.subject || "Physics").trim();
    const appearingYear = String(payload.appearingYear || "2026-27 (Appearing 2027)").trim();

    const systemInstruction =
      "You are Exampoint AI, an official curriculum & exam syllabus specialist. " +
      "Use Google Search when available to verify the exact official prescribed syllabus, rationalized/deleted topics, and marks blueprint. Respond ONLY with valid JSON.";

    const prompt = `Fetch and structure the exact official syllabus for:
- Exam: ${exam}
- Subject / Stream: ${subject}
- Appearing Academic Year: ${appearingYear}

Return ONLY a single valid JSON object:
{
  "exam": "${exam}",
  "subject": "${subject}",
  "appearingYear": "${appearingYear}",
  "syllabusTitle": "Official ${exam} ${subject} Syllabus (${appearingYear})",
  "effectiveBoardNotice": "1-2 sentence summary of official syllabus status / rationalization for ${appearingYear}",
  "paperFormatSummary": "Official marks, duration, and subjective/objective structure for ${appearingYear}",
  "includedUnits": [
    {
      "unit": "Unit Name",
      "marksWeightage": "e.g. 16 marks or 15%",
      "chapters": [
        { "chapter": "Chapter Name", "includedTopics": ["Topic 1", "Topic 2", "Topic 3"] }
      ]
    }
  ],
  "deletedOrExcludedTopics": ["Explicitly deleted/excluded topic for ${appearingYear}"]
}`;

    const { parsed, grounding } = await callGeminiWithSearch({
      apiKey: payload.apiKey,
      model: payload.model || DEFAULT_MODEL,
      prompt,
      systemInstruction,
      temperature: 0.15,
      timeoutMs: 60000,
    });
    return { syllabus: parsed, grounding, model: grounding.effectiveModel || payload.model || DEFAULT_MODEL };
  }

  async function analyzePyqsBrowser(payload) {
    const exam = String(payload.exam || "JEE Main").trim();
    const subject = String(payload.subject || "Physics").trim();
    const years = Math.max(3, Math.min(Number(payload.years || 15), 20));
    const endYear = 2026;
    const startYear = endYear - years + 1;
    const appearingYear = String(payload.appearingYear || "2026-27 (Appearing 2027)").trim();
    const customFocus = String(payload.customFocus || "").trim();
    const syllabusBlock = formatSyllabusConstraints(payload.syllabusContext, appearingYear);

    const systemInstruction =
      "You are Exampoint AI, an expert exam psychometrician and PYQ analyst. " +
      "Use Google Search when available to fetch authentic previous year question papers, official exam blueprints, syllabus rationalizations, and chapter-wise frequencies across the requested span. Respond ONLY with valid JSON.";

    const prompt = `Perform a deep, authentic ${years}-year previous year question paper (PYQ) analysis using official past papers for:
- Exam: ${exam}
- Subject / Stream: ${subject}
- Authentic PYQ Archive Window: ${startYear} to ${endYear} (Last ${years} Years)
- Student Appearing Exam Year: ${appearingYear}
${syllabusBlock}
${customFocus ? `- Additional User Focus: ${customFocus}` : ""}

Return ONLY a single valid JSON object:
{
  "exam": "${exam}",
  "subject": "${subject}",
  "yearRange": "${startYear}-${endYear}",
  "examSummary": {
    "conductingBody": "string",
    "totalMarks": 100,
    "durationMinutes": 180,
    "markingScheme": "string",
    "paperPatternOverview": "2-3 sentence summary across ${startYear}-${endYear}",
    "keyTakeaway": "1 crisp actionable strategic takeaway"
  },
  "chapterWeightage": [
    {
      "chapter": "Chapter Name",
      "unit": "Unit Name",
      "avgQuestionsPerYear": 2.4,
      "weightagePercent": 12.5,
      "trend": "rising | stable | declining",
      "difficultyMix": { "easy": 30, "medium": 50, "hard": 20 },
      "highYieldSubtopics": ["Subtopic 1", "Subtopic 2", "Subtopic 3"]
    }
  ],
  "yearByYearTrend": [
    { "year": ${startYear}, "difficultyScore": 6.5, "dominantChapters": ["Chapter A", "Chapter B"], "notableShift": "Brief note" }
  ],
  "questionTypeBreakdown": [
    { "type": "Type", "percentage": 40, "marksPerQuestion": "e.g. 1-5 marks" }
  ],
  "mostRepeatedConcepts": [
    { "concept": "Concept", "chapter": "Chapter", "frequencyCount": 8, "totalYearsAnalyzed": ${years}, "lastAskedYear": ${endYear}, "tip": "Exam tip" }
  ],
  "predictedFocusNextExam": [
    { "topic": "Topic name", "confidencePercent": 92, "reason": "Reason" }
  ]
}

Rules:
- 8 to 12 entries in chapterWeightage; EVERY year from ${startYear} to ${endYear} in yearByYearTrend; 4-6 in questionTypeBreakdown; 6-8 in mostRepeatedConcepts; 5-6 in predictedFocusNextExam.`;

    const { parsed, grounding } = await callGeminiWithSearch({
      apiKey: payload.apiKey,
      model: payload.model || DEFAULT_MODEL,
      prompt,
      systemInstruction,
      temperature: 0.2,
      timeoutMs: 110000,
    });
    return { analysis: parsed, grounding, model: grounding.effectiveModel || payload.model || DEFAULT_MODEL };
  }

  function countPaperQuestions(paper) {
    let total = 0;
    let mcqs = 0;
    for (const sec of paper?.sections || []) {
      for (const q of sec?.questions || []) {
        total += 1;
        const opts = q?.options || [];
        const qtype = String(q?.type || "").toLowerCase();
        if ((Array.isArray(opts) && opts.length > 0) || (qtype.includes("mcq") && !qtype.includes("non-mcq"))) {
          mcqs += 1;
        }
      }
    }
    return { total, mcqs, subjective: Math.max(0, total - mcqs) };
  }

  function validateAndAnnotatePaper(paper, expectedQuestions, maxMcqs, appearingYear, allowTolerance) {
    const { total, mcqs, subjective } = countPaperQuestions(paper);
    if (allowTolerance) {
      if (Math.abs(total - expectedQuestions) > 3) {
        throw new Error(`Generated paper had ${total} questions instead of ~${expectedQuestions}.`);
      }
    } else if (total !== expectedQuestions) {
      throw new Error(`Generated paper had ${total} questions instead of ${expectedQuestions}.`);
    }
    if (mcqs > maxMcqs) {
      throw new Error(`Generated paper had ${mcqs} MCQs, exceeding maximum allowed ${maxMcqs}.`);
    }
    paper.appearingYear = paper.appearingYear || appearingYear;
    paper.compositionStats = {
      totalQuestions: total,
      mcqCount: mcqs,
      subjectiveCount: subjective,
      appearingYear,
    };
    return paper;
  }

  function mergeGrounding(list) {
    const seenQ = new Set();
    const searchQueries = [];
    const seenU = new Set();
    const webSources = [];
    let fallbackNote = "";
    let effectiveModel = "";

    for (const g of list) {
      if (!g) continue;
      if (g.fallbackNote && !fallbackNote) fallbackNote = g.fallbackNote;
      if (g.effectiveModel && !effectiveModel) effectiveModel = g.effectiveModel;
      for (const q of g.searchQueries || []) {
        if (q && !seenQ.has(q)) {
          seenQ.add(q);
          searchQueries.push(q);
        }
      }
      for (const s of g.webSources || []) {
        if (s?.url && !seenU.has(s.url)) {
          seenU.add(s.url);
          webSources.push(s);
        }
      }
    }
    const merged = { searchQueries, webSources };
    if (effectiveModel) merged.effectiveModel = effectiveModel;
    if (fallbackNote) merged.fallbackNote = fallbackNote;
    return merged;
  }

  async function generateMultiplePapersBrowser(payload) {
    const exam = String(payload.exam || "12th CBSE").trim();
    const subject = String(payload.subject || "Physics").trim();
    const years = Math.max(3, Math.min(Number(payload.years || 15), 20));
    const startYear = 2026 - years + 1;
    const appearingYear = String(payload.appearingYear || "2026-27 (Appearing 2027)").trim();
    const difficulty = String(payload.difficulty || "Balanced PYQ Match").trim();
    const paperMode = String(payload.paperMode || "High-Yield Predicted Mock").trim();
    const paperCount = Math.max(1, Math.min(Number(payload.paperCount || 5), 5));
    const model = payload.model || DEFAULT_MODEL;

    const groundings = [];
    let syllabusCtx = payload.syllabusContext;
    if (!syllabusCtx || !syllabusCtx.includedUnits) {
      const sylRes = await fetchSyllabusBrowser(payload);
      syllabusCtx = sylRes.syllabus;
      groundings.push(sylRes.grounding);
    }

    const boardBp = resolveBoardBlueprint(exam, subject, syllabusCtx);
    const rawQ = payload.questionCount;
    const isBoardStandard = rawQ === undefined || rawQ === null || rawQ === "" || rawQ === "board-standard";
    const questionCount = isBoardStandard ? boardBp.totalQuestions : Math.max(5, Math.min(Number(rawQ), 90));
    const allowTolerance = isBoardStandard && !boardBp.strictExactCount;

    const rawMcq = payload.maxMcqs;
    const isMcqStandard = rawMcq === undefined || rawMcq === null || rawMcq === "" || rawMcq === "board-standard";
    const maxMcqs = isMcqStandard
      ? isBoardStandard
        ? boardBp.officialMcqs
        : Math.min(boardBp.officialMcqs, questionCount)
      : Math.max(0, Math.min(Number(rawMcq), questionCount));

    const highYield = (payload.analysisContext?.chapterWeightage || [])
      .slice(0, 8)
      .filter((c) => c?.chapter)
      .map((c) => `${c.chapter} (${c.weightagePercent ?? "?"}%)`);

    const syllabusBlock = formatSyllabusConstraints(syllabusCtx, appearingYear);
    const contextLine = highYield.length
      ? `- Ground in these top ${years}-year (${startYear}–2026) high-weightage chapters: ${highYield.join(", ")}`
      : `- Ground in the highest-weightage chapters from authentic ${exam} papers of the last ${years} years (${startYear}–2026).`;

    const mcqRule = isMcqStandard
      ? `Official Board Blueprint (approx ${maxMcqs} MCQs/Assertion-Reason, rest subjective)`
      : maxMcqs === 0
      ? `ALL ${questionCount} questions MUST be subjective (0 MCQs; "options": [])`
      : `AT MOST ${maxMcqs} MCQs (with 4 options) AND at least ${questionCount - maxMcqs} SUBJECTIVE questions ("options": [])`;

    const generateOne = async (idx) => {
      const bp = PAPER_SET_BLUEPRINTS[idx % PAPER_SET_BLUEPRINTS.length];
      const setLabel = paperCount > 1 ? bp.setLabel : "Sample Paper";
      const setLetter = String.fromCharCode(65 + (idx % 26));
      const qpCode = `${subject.toLowerCase().includes("physics") ? "55" : subject.toLowerCase().includes("chem") ? "56" : "65"}/1/${setLetter}`;
      const title =
        paperCount > 1
          ? `${setLabel}: ${bp.focusTitle} — ${exam} (${subject}, ${appearingYear})`
          : `Official Standard Sample Paper — ${exam} (${subject}, ${appearingYear})`;
      const blueprintGuide = isBoardStandard
        ? boardBp.sectionsGuide
        : `Organize ${questionCount} questions into official-style sections matching ${exam} (${mcqRule}).`;

      let correction = "";
      for (let attempt = 0; attempt < 3; attempt += 1) {
        const systemInstruction =
          "You are Exampoint AI, an official national/state board examination paper setter. Match the exact standard, section structure, marks distribution, internal OR choices, question count, and prescribed syllabus. Respond ONLY with a single valid JSON object.";
        const prompt = `Generate an authentic, official board-standard sample question paper + separate official marking scheme grounded in authentic PYQs from the last ${years} years (${startYear}–2026):
- Exam: ${exam}
- Subject: ${subject}
- Appearing Exam Year: ${appearingYear}
- Paper Set / QP Code: ${setLabel} (QP Code: ${qpCode}, ${bp.focusTitle})
- Set Variation Directive: ${bp.directive}
- Paper Mode: ${paperMode}
- Target Difficulty: ${difficulty}
- Official Blueprint: Max Marks = ${boardBp.maxMarks}, Duration = ${boardBp.durationMinutes} minutes
- EXACT Total Questions Required: ${questionCount}
- Section & Question Structure: ${blueprintGuide}
- Question Type Mix Rule: ${mcqRule}
${syllabusBlock}
${contextLine}
${correction ? `CRITICAL CORRECTION FROM PREVIOUS ATTEMPT: ${correction}` : ""}

Return ONLY a single valid JSON object:
{
  "paperTitle": "${title}",
  "setLabel": "${setLabel}",
  "qpCode": "${qpCode}",
  "focusTitle": "${bp.focusTitle}",
  "exam": "${exam}",
  "subject": "${subject}",
  "appearingYear": "${appearingYear}",
  "difficulty": "${difficulty}",
  "paperMode": "${paperMode}",
  "durationMinutes": ${boardBp.durationMinutes},
  "maxMarks": ${boardBp.maxMarks},
  "generalInstructions": [
    "All questions are compulsory. However, internal choices are provided in select questions.",
    "Strictly follows ${exam} ${subject} syllabus for ${appearingYear}.",
    "Total Questions: ${questionCount} | Maximum Marks: ${boardBp.maxMarks}."
  ],
  "sections": [
    {
      "sectionName": "Section A",
      "description": "Section description",
      "questions": [
        {
          "number": 1,
          "type": "MCQ | Assertion-Reason | Very Short Answer | Short Answer | Case Study | Long Answer | Numerical",
          "marks": 1,
          "negativeMarks": 0,
          "chapter": "Prescribed Chapter Name",
          "difficulty": "Easy | Medium | Hard",
          "probabilityTag": "e.g. 93% High-Yield Match",
          "pyqReference": "e.g. Authentic PYQ 2014, 2019, 2024",
          "questionText": "Full self-contained question text with ALL numerical values, physical constants (e.g. g = 9.8 m/s², π = 22/7), and complete geometric/circuit descriptions. NEVER refer to missing/undrawn figures.",
          "stepByStepSolution": "Work out EVERY arithmetic step explicitly from given numbers to final result BEFORE filling options/answer (2-4 concise lines).",
          "correctAnswer": "Exact final value or verbatim matching MCQ option text",
          "options": ["Option A", "Option B", "Option C", "Option D"],
          "orQuestion": null
        }
      ]
    }
  ]
}

STRICT RULES:
1. Number questions 1..${questionCount}. Total MUST equal ${questionCount}.
2. Subjective questions MUST have "options": [].
3. Include internal OR choices ("orQuestion": {"questionText": "...", "stepByStepSolution": "...", "correctAnswer": "..."}) where standard for the board.
4. Count of MCQ questions MUST BE <= ${maxMcqs}.
5. SOLVABILITY & ARITHMETIC ACCURACY (CRITICAL): Design numbers backward from clean exact results. Every required constant, value, and condition MUST appear in questionText. NEVER reference unseen diagrams. Double-check every +, -, ×, ÷, power, root, and unit conversion. For MCQs, correctAnswer MUST match ONE option verbatim and all 4 options must be distinct.
6. NEVER include topics deleted/excluded for ${appearingYear}. Write math in plain Unicode (×, ÷, √, π, ±, ², ³, ⁻¹) — no raw $...$ or LaTeX backslashes.`;

        try {
          const { parsed, grounding } = await callGeminiWithSearch({
            apiKey: payload.apiKey,
            model,
            prompt,
            systemInstruction,
            temperature: 0.32 + idx * 0.04,
            timeoutMs: 140000,
          });
          validateAndAnnotatePaper(parsed, questionCount, maxMcqs, appearingYear, allowTolerance);
          const audited = await auditAndRepairPaperBrowser({ apiKey: payload.apiKey, model, paper: parsed, appearingYear });
          return { idx, paper: audited, grounding };
        } catch (err) {
          const msg = err.message || String(err);
          if (msg.includes("API_KEY_INVALID") || msg.includes("HTTP 401")) throw err;
          correction = msg;
          if (attempt === 2) throw err;
          await new Promise((r) => setTimeout(r, 1400 * (attempt + 1)));
        }
      }
    };

    const ordered = new Array(paperCount);
    // Run in two small batches (3 + 2) to stay friendly to browser & free-tier RPM limits
    const firstBatch = await Promise.all(
      Array.from({ length: Math.min(3, paperCount) }, (_, i) => generateOne(i))
    );
    for (const item of firstBatch) {
      ordered[item.idx] = item.paper;
      groundings.push(item.grounding);
    }
    if (paperCount > 3) {
      const secondBatch = await Promise.all(
        Array.from({ length: paperCount - 3 }, (_, i) => generateOne(i + 3))
      );
      for (const item of secondBatch) {
        ordered[item.idx] = item.paper;
        groundings.push(item.grounding);
      }
    }

    const mergedGrounding = mergeGrounding(groundings);
    return {
      papers: ordered,
      syllabus: syllabusCtx,
      grounding: mergedGrounding,
      model: mergedGrounding.effectiveModel || model,
    };
  }

  // ---- Pure-JS Uncompressed ZIP OOXML (.docx) Builder ----
  function xmlEsc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&apos;");
  }

  function docxP(text, opts = {}) {
    const {
      bold = false,
      italic = false,
      align = "left",
      sizeHalfPts = 22,
      spaceBefore = 0,
      spaceAfter = 100,
      borderBottom = false,
      pageBreakBefore = false,
    } = opts;
    const ppr = [`<w:spacing w:before="${spaceBefore}" w:after="${spaceAfter}" w:line="260" w:lineRule="auto"/>`];
    if (align === "center" || align === "right" || align === "both") ppr.push(`<w:jc w:val="${align}"/>`);
    if (borderBottom) ppr.push('<w:pBdr><w:bottom w:val="single" w:sz="8" w:space="4" w:color="334155"/></w:pBdr>');
    if (pageBreakBefore) ppr.push("<w:pageBreakBefore/>");

    const rpr = [`<w:sz w:val="${sizeHalfPts}"/><w:szCs w:val="${sizeHalfPts}"/>`];
    if (bold) rpr.push("<w:b/>");
    if (italic) rpr.push("<w:i/>");
    const rprXml = `<w:rPr>${rpr.join("")}</w:rPr>`;

    const lines = String(text || "").split(/\r?\n/);
    const runs = lines.map((line, i) => `${i > 0 ? "<w:r><w:br/></w:r>" : ""}<w:r>${rprXml}<w:t xml:space="preserve">${xmlEsc(line)}</w:t></w:r>`);
    return `<w:p><w:pPr>${ppr.join("")}</w:pPr>${runs.join("")}</w:p>`;
  }

  const CRC_TABLE = (() => {
    const table = new Uint32Array(256);
    for (let i = 0; i < 256; i += 1) {
      let c = i;
      for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      table[i] = c >>> 0;
    }
    return table;
  })();

  function crc32(bytes) {
    let crc = 0xffffffff;
    for (let i = 0; i < bytes.length; i += 1) {
      crc = CRC_TABLE[(crc ^ bytes[i]) & 0xff] ^ (crc >>> 8);
    }
    return (crc ^ 0xffffffff) >>> 0;
  }

  function buildStoredZipBlob(files) {
    const enc = new TextEncoder();
    const parts = [];
    const central = [];
    let offset = 0;

    for (const f of files) {
      const nameBytes = enc.encode(f.name);
      const dataBytes = enc.encode(f.content);
      const crc = crc32(dataBytes);
      const size = dataBytes.length;

      const lfh = new ArrayBuffer(30 + nameBytes.length);
      const lv = new DataView(lfh);
      lv.setUint32(0, 0x04034b50, true);
      lv.setUint16(4, 20, true);
      lv.setUint16(6, 0x0800, true); // UTF-8
      lv.setUint16(8, 0, true); // STORE
      lv.setUint16(10, 0, true);
      lv.setUint16(12, 0, true);
      lv.setUint32(14, crc, true);
      lv.setUint32(18, size, true);
      lv.setUint32(22, size, true);
      lv.setUint16(26, nameBytes.length, true);
      lv.setUint16(28, 0, true);
      new Uint8Array(lfh, 30).set(nameBytes);

      parts.push(new Uint8Array(lfh), dataBytes);

      const cdh = new ArrayBuffer(46 + nameBytes.length);
      const cv = new DataView(cdh);
      cv.setUint32(0, 0x02014b50, true);
      cv.setUint16(4, 20, true);
      cv.setUint16(6, 20, true);
      cv.setUint16(8, 0x0800, true);
      cv.setUint16(10, 0, true);
      cv.setUint16(12, 0, true);
      cv.setUint16(14, 0, true);
      cv.setUint32(16, crc, true);
      cv.setUint32(20, size, true);
      cv.setUint32(24, size, true);
      cv.setUint16(28, nameBytes.length, true);
      cv.setUint16(30, 0, true);
      cv.setUint16(32, 0, true);
      cv.setUint16(34, 0, true);
      cv.setUint16(36, 0, true);
      cv.setUint32(38, 0, true);
      cv.setUint32(42, offset, true);
      new Uint8Array(cdh, 46).set(nameBytes);

      central.push(new Uint8Array(cdh));
      offset += 30 + nameBytes.length + size;
    }

    const centralSize = central.reduce((a, b) => a + b.length, 0);
    const eocd = new ArrayBuffer(22);
    const ev = new DataView(eocd);
    ev.setUint32(0, 0x06054b50, true);
    ev.setUint16(4, 0, true);
    ev.setUint16(6, 0, true);
    ev.setUint16(8, files.length, true);
    ev.setUint16(10, files.length, true);
    ev.setUint32(12, centralSize, true);
    ev.setUint32(16, offset, true);
    ev.setUint16(20, 0, true);

    return new Blob([...parts, ...central, new Uint8Array(eocd)], {
      type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    });
  }

  async function auditAndRepairPaperBrowser({ apiKey, model, paper, appearingYear }) {
    enforceMcqConsistency(paper);
    const compact = [];
    for (const sec of paper?.sections || []) {
      for (const q of sec?.questions || []) {
        compact.push({
          number: q.number,
          type: q.type,
          marks: q.marks,
          questionText: q.questionText,
          options: q.options || [],
          correctAnswer: q.correctAnswer,
          stepByStepSolution: q.stepByStepSolution,
          orQuestion: q.orQuestion || null,
        });
      }
    }
    if (!compact.length) return paper;

    const systemInstruction =
      "You are an unforgiving Mathematics, Physics, Chemistry, and Exam Quality Auditor. Independently re-solve EVERY question from scratch. Respond ONLY with valid JSON.";
    const prompt = `Audit every question below for ${paper.exam} ${paper.subject} (${appearingYear}).

For EACH question (and its orQuestion if non-null), verify:
1. SOLVABILITY: Are all numerical values, constants, units, and conditions explicitly given so it is 100% solvable without missing figures/data? Rewrite questionText minimally if anything is missing or contradictory.
2. ARITHMETIC ACCURACY: Independently recompute every +, -, ×, ÷, fraction, exponent, root, sign, and unit conversion. Fix any wrong calculation in stepByStepSolution and correctAnswer.
3. MCQ ALIGNMENT: If options is non-empty, ensure correctAnswer equals ONE option verbatim and all 4 options are distinct.

Questions:
${JSON.stringify(compact)}

Return ONLY JSON (include ONLY questions that needed fixes; return {"patches": []} if all are 100% accurate):
{
  "patches": [
    {
      "number": 1,
      "questionText": "optional fixed questionText",
      "options": ["optional fixed 4 options"],
      "correctAnswer": "verified answer",
      "stepByStepSolution": "verified step-by-step arithmetic solution",
      "orQuestion": null
    }
  ]
}
Use plain Unicode math symbols (×, ÷, √, π, ±, ², ³) — no LaTeX backslashes.`;

    let patchedCount = 0;
    try {
      const { parsed } = await callGeminiWithSearch({
        apiKey,
        model,
        prompt,
        systemInstruction,
        temperature: 0.0,
        timeoutMs: 90000,
      });
      const patches = parsed?.patches || [];
      const byNum = new Map();
      for (const p of patches) {
        if (p && p.number !== undefined && p.number !== null) byNum.set(p.number, p);
      }
      for (const sec of paper.sections || []) {
        for (const q of sec.questions || []) {
          const patch = byNum.get(q.number);
          if (!patch) continue;
          if (patch.questionText) q.questionText = patch.questionText;
          if (Array.isArray(patch.options) && patch.options.length) q.options = patch.options;
          if (patch.correctAnswer !== undefined && patch.correctAnswer !== null) q.correctAnswer = patch.correctAnswer;
          if (patch.stepByStepSolution) q.stepByStepSolution = patch.stepByStepSolution;
          if (patch.orQuestion && typeof patch.orQuestion === "object" && patch.orQuestion.questionText) {
            q.orQuestion = patch.orQuestion;
          }
          patchedCount += 1;
        }
      }
      enforceMcqConsistency(paper);
      paper.auditMeta = { verified: true, patchedCount };
    } catch (_) {
      enforceMcqConsistency(paper);
      paper.auditMeta = { verified: false, patchedCount: 0 };
    }
    return paper;
  }

  function buildDocxBlobBrowser(papers, includeSolutions = true) {
    const paras = [];
    papers.forEach((rawPaper, pIdx) => {
      const paper = normalizePaperMath(structuredClone(rawPaper));
      if (pIdx > 0) paras.push(docxP("", { pageBreakBefore: true, spaceAfter: 0 }));
      const exam = paper.exam || "Board Examination";
      const subject = paper.subject || "";
      const appearing = paper.appearingYear || "";
      const setCode = paper.qpCode || paper.setLabel || "SET-A";
      const duration = paper.durationMinutes || 180;
      const maxMarks = paper.maxMarks || 70;
      const title = paper.paperTitle || `${exam} Sample Paper — ${subject}`;

      paras.push(docxP(`SAMPLE QUESTION PAPER (${appearing})`.trim(), { bold: true, align: "center", sizeHalfPts: 26, spaceAfter: 40 }));
      paras.push(docxP(`${exam.toUpperCase()} — ${subject.toUpperCase()}`, { bold: true, align: "center", sizeHalfPts: 28, spaceAfter: 40 }));
      paras.push(docxP(title, { italic: true, align: "center", sizeHalfPts: 20, spaceAfter: 80 }));
      paras.push(docxP(`Roll No.: _____________________          QP / Set Code: ${setCode}`, { bold: true, align: "center", sizeHalfPts: 20, spaceAfter: 60 }));
      paras.push(
        docxP(`Time Allowed: ${duration} Minutes (${Number((duration / 60).toFixed(1))} Hours)          Maximum Marks: ${maxMarks}`, {
          bold: true,
          align: "center",
          sizeHalfPts: 22,
          spaceAfter: 140,
          borderBottom: true,
        })
      );

      const insts = paper.generalInstructions || [];
      if (insts.length) {
        paras.push(docxP("General Instructions:", { bold: true, sizeHalfPts: 22, spaceBefore: 80, spaceAfter: 60 }));
        insts.forEach((inst, i) => paras.push(docxP(`${i + 1}. ${inst}`, { sizeHalfPts: 20, spaceAfter: 60 })));
      }

      for (const sec of paper.sections || []) {
        paras.push(docxP((sec.sectionName || "Section").toUpperCase(), { bold: true, align: "center", sizeHalfPts: 24, spaceBefore: 180, spaceAfter: 40, borderBottom: true }));
        if (sec.description) paras.push(docxP(sec.description, { italic: true, align: "center", sizeHalfPts: 20, spaceAfter: 100 }));
        for (const q of sec.questions || []) {
          const mTag = q.marks !== undefined ? `  [${q.marks} Mark${String(q.marks) === "1" ? "" : "s"}]` : "";
          paras.push(docxP(`Q${q.number}. ${q.questionText || ""}${mTag}`, { sizeHalfPts: 22, spaceBefore: 80, spaceAfter: 60 }));
          (q.options || []).forEach((opt, i) => paras.push(docxP(`    (${String.fromCharCode(65 + i)}) ${opt}`, { sizeHalfPts: 21, spaceAfter: 40 })));
          if (q.orQuestion?.questionText) {
            paras.push(docxP("OR", { bold: true, align: "center", sizeHalfPts: 20, spaceBefore: 40, spaceAfter: 40 }));
            paras.push(docxP(`    ${q.orQuestion.questionText}${mTag}`, { sizeHalfPts: 22, spaceAfter: 80 }));
          }
        }
      }

      if (includeSolutions) {
        paras.push(
          docxP(`OFFICIAL MARKING SCHEME & SOLUTIONS — ${setCode}`, {
            bold: true,
            align: "center",
            sizeHalfPts: 26,
            spaceAfter: 80,
            borderBottom: true,
            pageBreakBefore: true,
          })
        );
        for (const sec of paper.sections || []) {
          paras.push(docxP(sec.sectionName || "Section", { bold: true, sizeHalfPts: 22, spaceBefore: 120, spaceAfter: 60 }));
          for (const q of sec.questions || []) {
            paras.push(docxP(`Q${q.number}. Answer: ${q.correctAnswer || ""}`, { bold: true, sizeHalfPts: 21, spaceBefore: 60, spaceAfter: 30 }));
            if (q.stepByStepSolution) paras.push(docxP(`Marking Scheme / Steps: ${q.stepByStepSolution}`, { sizeHalfPts: 20, spaceAfter: 70 }));
            if (q.orQuestion?.correctAnswer || q.orQuestion?.stepByStepSolution) {
              paras.push(docxP(`Q${q.number} (OR) Answer: ${q.orQuestion.correctAnswer || ""}`, { bold: true, sizeHalfPts: 21, spaceAfter: 30 }));
              if (q.orQuestion.stepByStepSolution) {
                paras.push(docxP(`Marking Scheme / Steps: ${q.orQuestion.stepByStepSolution}`, { sizeHalfPts: 20, spaceAfter: 70 }));
              }
            }
          }
        }
      }
    });

    const documentXml =
      '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
      '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>' +
      paras.join("") +
      '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080"/></w:sectPr>' +
      "</w:body></w:document>";

    return buildStoredZipBlob([
      {
        name: "[Content_Types].xml",
        content:
          '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>',
      },
      {
        name: "_rels/.rels",
        content:
          '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
      },
      {
        name: "word/_rels/document.xml.rels",
        content:
          '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
      },
      {
        name: "word/styles.xml",
        content:
          '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr></w:rPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:pPr><w:spacing w:after="100" w:line="260" w:lineRule="auto"/></w:pPr></w:style></w:styles>',
      },
      { name: "word/document.xml", content: documentXml },
    ]);
  }

  window.EXAMPOINT_BROWSER_CLIENT = {
    fetchSyllabusBrowser,
    analyzePyqsBrowser,
    generateMultiplePapersBrowser,
    buildDocxBlobBrowser,
    normalizePaperMath,
  };
})();
