(() => {
  "use strict";

  const STORAGE_KEY_API = "exampoint_gemini_api_key";
  const STORAGE_KEY_THEME = "exampoint_theme";
  const STORAGE_KEY_HISTORY = "exampoint_history_v1";

  const SET_TYPE_NAMES = [
    "HIGH MOCK",
    "MOST REPEATED QUESTIONS",
    "COMPETENCY-BASED",
    "NUMERICAL AND MULTI-STEP",
    "RANK BOOSTER CHALLENGE",
  ];

  const state = {
    exams: [],
    models: [],
    serverKeyConfigured: false,
    staticHostMode: false,
    currentSyllabus: null,
    currentAnalysis: null,
    currentGrounding: null,
    papers: [],
    activePaperIndex: 0,
    selectedSetIndices: [0, 1, 2, 3, 4],
    selectedDownloadIndices: null,
    currentMode: "preview",
    quizAnswers: {},
    history: [],
  };

  // DOM References
  const el = {
    examSelect: document.getElementById("examSelect"),
    customExamField: document.getElementById("customExamField"),
    customExamInput: document.getElementById("customExamInput"),
    subjectSelect: document.getElementById("subjectSelect"),
    customSubjectField: document.getElementById("customSubjectField"),
    customSubjectInput: document.getElementById("customSubjectInput"),
    appearingYearSelect: document.getElementById("appearingYearSelect"),
    yearsSelect: document.getElementById("yearsSelect"),
    modelSelect: document.getElementById("modelSelect"),
    customFocusInput: document.getElementById("customFocusInput"),
    examMetaStrip: document.getElementById("examMetaStrip"),
    fetchSyllabusBtn: document.getElementById("fetchSyllabusBtn"),
    analyzeBtn: document.getElementById("analyzeBtn"),
    quickPaperCountSelect: document.getElementById("quickPaperCountSelect"),
    quickGenerateBtn: document.getElementById("quickGenerateBtn"),
    quickGenerateLabel: document.getElementById("quickGenerateLabel"),
    setTypesPromptLabel: document.getElementById("setTypesPromptLabel"),
    setTypesChipGroup: document.getElementById("setTypesChipGroup"),
    bannerArea: document.getElementById("bannerArea"),

    apiStatusBtn: document.getElementById("apiStatusBtn"),
    apiStatusDot: document.getElementById("apiStatusDot"),
    apiStatusText: document.getElementById("apiStatusText"),
    themeToggleBtn: document.getElementById("themeToggleBtn"),

    tabs: document.querySelectorAll(".tab"),
    tabPanels: document.querySelectorAll(".tab-panel"),
    analysisBadge: document.getElementById("analysisBadge"),
    paperBadge: document.getElementById("paperBadge"),
    historyBadge: document.getElementById("historyBadge"),

    analysisLoading: document.getElementById("analysisLoading"),
    analysisElapsedBadge: document.getElementById("analysisElapsedBadge"),
    loadingTitle: document.getElementById("loadingTitle"),
    loadingSubtitle: document.getElementById("loadingSubtitle"),
    analysisContent: document.getElementById("analysisContent"),
    kpiGrid: document.getElementById("kpiGrid"),
    insightBanner: document.getElementById("insightBanner"),
    syllabusCard: document.getElementById("syllabusCard"),
    syllabusCardTitle: document.getElementById("syllabusCardTitle"),
    syllabusCardSubtitle: document.getElementById("syllabusCardSubtitle"),
    syllabusYearPill: document.getElementById("syllabusYearPill"),
    syllabusBody: document.getElementById("syllabusBody"),
    yearRangePill: document.getElementById("yearRangePill"),
    chapterWeightageChart: document.getElementById("chapterWeightageChart"),
    trendSvgWrap: document.getElementById("trendSvgWrap"),
    trendDetailBox: document.getElementById("trendDetailBox"),
    questionTypeWrap: document.getElementById("questionTypeWrap"),
    repeatedConceptsWrap: document.getElementById("repeatedConceptsWrap"),
    predictionsWrap: document.getElementById("predictionsWrap"),
    sourcesCard: document.getElementById("sourcesCard"),
    sourcesWrap: document.getElementById("sourcesWrap"),

    paperModeSelect: document.getElementById("paperModeSelect"),
    difficultySelect: document.getElementById("difficultySelect"),
    paperCountSelect: document.getElementById("paperCountSelect"),
    questionsPerPaperSelect: document.getElementById("questionsPerPaperSelect"),
    maxMcqSelect: document.getElementById("maxMcqSelect"),
    generatePaperBtn: document.getElementById("generatePaperBtn"),
    practiceModeToggle: document.getElementById("practiceModeToggle"),
    showAllSolutionsToggle: document.getElementById("showAllSolutionsToggle"),
    includeMarkingSchemeToggle: document.getElementById("includeMarkingSchemeToggle"),
    quizScorePill: document.getElementById("quizScorePill"),
    verifyAllBtn: document.getElementById("verifyAllBtn"),
    pdfLayoutMode: document.getElementById("pdfLayoutMode"),
    downloadCountSelect: document.getElementById("downloadCountSelect"),
    downloadSetChecklist: document.getElementById("downloadSetChecklist"),
    printAllBtn: document.getElementById("printAllBtn"),
    printSingleBtn: document.getElementById("printSingleBtn"),
    printAnalysisReportBtn: document.getElementById("printAnalysisReportBtn"),
    printPyqReportBtn: document.getElementById("printPyqReportBtn"),
    exportDocxBtn: document.getElementById("exportDocxBtn"),
    exportSingleDocxBtn: document.getElementById("exportSingleDocxBtn"),
    exportMdBtn: document.getElementById("exportMdBtn"),
    exportJsonBtn: document.getElementById("exportJsonBtn"),
    paperLoading: document.getElementById("paperLoading"),
    paperStageBadge: document.getElementById("paperStageBadge"),
    paperElapsedBadge: document.getElementById("paperElapsedBadge"),
    paperLoadingTitle: document.getElementById("paperLoadingTitle"),
    paperLoadingSubtitle: document.getElementById("paperLoadingSubtitle"),
    paperSyllabusStrip: document.getElementById("paperSyllabusStrip"),
    paperSwitcher: document.getElementById("paperSwitcher"),
    paperSheet: document.getElementById("paperSheet"),
    allPapersPrintSheet: document.getElementById("allPapersPrintSheet"),
    qualityReportPanel: document.getElementById("qualityReportPanel"),

    pyqBankBadge: document.getElementById("pyqBankBadge"),
    researchBadge: document.getElementById("researchBadge"),
    pyqFileInput: document.getElementById("pyqFileInput"),
    pyqYearInput: document.getElementById("pyqYearInput"),
    pyqSetInput: document.getElementById("pyqSetInput"),
    pyqPagesInput: document.getElementById("pyqPagesInput"),
    pyqPasteInput: document.getElementById("pyqPasteInput"),
    pyqPreviewBtn: document.getElementById("pyqPreviewBtn"),
    pyqIngestBtn: document.getElementById("pyqIngestBtn"),
    pyqRefreshBtn: document.getElementById("pyqRefreshBtn"),
    pyqExportBtn: document.getElementById("pyqExportBtn"),
    pyqStatusFilter: document.getElementById("pyqStatusFilter"),
    pyqStagingCard: document.getElementById("pyqStagingCard"),
    pyqStagingStats: document.getElementById("pyqStagingStats"),
    pyqStagingBody: document.getElementById("pyqStagingBody"),
    pyqCommitBtn: document.getElementById("pyqCommitBtn"),
    pyqDiscardStagingBtn: document.getElementById("pyqDiscardStagingBtn"),
    pyqEvidenceSummary: document.getElementById("pyqEvidenceSummary"),
    pyqQuestionList: document.getElementById("pyqQuestionList"),
    refreshResearchBtn: document.getElementById("refreshResearchBtn"),
    printResearchReportBtn: document.getElementById("printResearchReportBtn"),
    exportResearchMdBtn: document.getElementById("exportResearchMdBtn"),
    exportResearchJsonBtn: document.getElementById("exportResearchJsonBtn"),
    researchReportBody: document.getElementById("researchReportBody"),

    questionEditModal: document.getElementById("questionEditModal"),
    questionEditMeta: document.getElementById("questionEditMeta"),
    closeEditQModalBtn: document.getElementById("closeEditQModalBtn"),
    cancelEditQBtn: document.getElementById("cancelEditQBtn"),
    saveEditQBtn: document.getElementById("saveEditQBtn"),
    recalcEditQBtn: document.getElementById("recalcEditQBtn"),
    regenEditQBtn: document.getElementById("regenEditQBtn"),
    editQText: document.getElementById("editQText"),
    editQOptions: document.getElementById("editQOptions"),
    editQAnswer: document.getElementById("editQAnswer"),
    editQSolution: document.getElementById("editQSolution"),
    editQOrText: document.getElementById("editQOrText"),

    pdfCompileOverlay: document.getElementById("pdfCompileOverlay"),
    pdfForgeTitle: document.getElementById("pdfForgeTitle"),
    pdfForgeSubtitle: document.getElementById("pdfForgeSubtitle"),
    pdfForgeProgressBar: document.getElementById("pdfForgeProgressBar"),
    pdfForgePercent: document.getElementById("pdfForgePercent"),
    pdfForgeStep1: document.getElementById("pdfForgeStep1"),
    pdfForgeStep2: document.getElementById("pdfForgeStep2"),
    pdfForgeStep3: document.getElementById("pdfForgeStep3"),
    pdfForgeSkipBtn: document.getElementById("pdfForgeSkipBtn"),

    historyList: document.getElementById("historyList"),
    clearHistoryBtn: document.getElementById("clearHistoryBtn"),

    apiModal: document.getElementById("apiModal"),
    closeModalBtn: document.getElementById("closeModalBtn"),
    apiKeyInput: document.getElementById("apiKeyInput"),
    serverKeyNote: document.getElementById("serverKeyNote"),
    saveKeyBtn: document.getElementById("saveKeyBtn"),
    removeKeyBtn: document.getElementById("removeKeyBtn"),
  };

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeHttpUrl(rawUrl) {
    try {
      const parsed = new URL(String(rawUrl));
      if (parsed.protocol === "http:" || parsed.protocol === "https:") {
        return parsed.href;
      }
    } catch (_) {
      return null;
    }
    return null;
  }

  function getSavedApiKey() {
    return (localStorage.getItem(STORAGE_KEY_API) || "").trim();
  }

  function hasLiveKey() {
    return Boolean(getSavedApiKey() || state.serverKeyConfigured);
  }

  function showBanner(message, type = "info") {
    el.bannerArea.textContent = message;
    el.bannerArea.className = `banner no-print ${type}`;
    el.bannerArea.classList.remove("hidden");
  }

  function hideBanner() {
    el.bannerArea.classList.add("hidden");
  }

  function updateApiStatusUI() {
    const live = hasLiveKey();
    el.apiStatusDot.classList.toggle("live", live);
    if (getSavedApiKey()) {
      el.apiStatusText.textContent = "Live Gemini Search Ready (Key Saved)";
    } else if (state.serverKeyConfigured) {
      el.apiStatusText.textContent = "Live Gemini Search Ready (.env Key)";
    } else {
      el.apiStatusText.textContent = "Preview Mode — Add Gemini API Key";
    }
    el.serverKeyNote.classList.toggle("hidden", !state.serverKeyConfigured);
  }

  function getSelectedExamMeta() {
    return state.exams.find((ex) => ex.id === el.examSelect.value) || state.exams[0];
  }

  function getEffectiveExamName() {
    const meta = getSelectedExamMeta();
    if (meta && meta.id === "custom") {
      return el.customExamInput.value.trim() || "Custom Exam";
    }
    return meta ? meta.name : "JEE Main";
  }

  function getEffectiveSubjectName() {
    if (el.subjectSelect.value === "__custom__") {
      return el.customSubjectInput.value.trim() || "Full Syllabus";
    }
    return el.subjectSelect.value || "Physics";
  }

  function populateExamSelect() {
    const groups = new Map();
    for (const exam of state.exams) {
      const cat = exam.category || "Other";
      if (!groups.has(cat)) groups.set(cat, []);
      groups.get(cat).push(exam);
    }

    el.examSelect.innerHTML = "";
    for (const [category, items] of groups.entries()) {
      const optgroup = document.createElement("optgroup");
      optgroup.label = category;
      for (const item of items) {
        const opt = document.createElement("option");
        opt.value = item.id;
        opt.textContent = item.name;
        optgroup.appendChild(opt);
      }
      el.examSelect.appendChild(optgroup);
    }
    onExamChanged();
  }

  function populateModelSelect() {
    el.modelSelect.innerHTML = "";
    for (const m of state.models) {
      const opt = document.createElement("option");
      opt.value = m.id;
      opt.textContent = m.label;
      el.modelSelect.appendChild(opt);
    }
  }

  function onExamChanged() {
    const meta = getSelectedExamMeta();
    if (!meta) return;

    const isCustomExam = meta.id === "custom";
    el.customExamField.classList.toggle("hidden", !isCustomExam);

    el.subjectSelect.innerHTML = "";
    for (const subj of meta.subjects || ["General"]) {
      const opt = document.createElement("option");
      opt.value = subj;
      opt.textContent = subj;
      el.subjectSelect.appendChild(opt);
    }
    const customOpt = document.createElement("option");
    customOpt.value = "__custom__";
    customOpt.textContent = "Other / Custom Subject...";
    el.subjectSelect.appendChild(customOpt);

    // Default to Physics when available so demo matches cleanly
    if ((meta.subjects || []).includes("Physics")) {
      el.subjectSelect.value = "Physics";
    }
    onSubjectChanged();

    el.examMetaStrip.innerHTML = `
      <span><strong>Body:</strong> ${escapeHtml(meta.conductingBody)}</span>
      <span><strong>Blueprint:</strong> ${escapeHtml(meta.defaultMarks)} Marks · ${escapeHtml(meta.durationMinutes)} min</span>
      <span><strong>Marking:</strong> ${escapeHtml(meta.markingScheme)}</span>
      <span>${escapeHtml(meta.notes)}</span>
    `;

    state.currentSyllabus = null;
    renderSyllabus();

    // If user switches among built-in demo exams without running live query yet, load preview automatically
    const demo = window.EXAMPOINT_DEMO_DATA?.[meta.id];
    if (demo && state.currentMode === "preview") {
      loadDemoForExam(meta.id);
    }
    loadPyqBank();
  }

  function onSubjectChanged() {
    const isCustomSubject = el.subjectSelect.value === "__custom__";
    el.customSubjectField.classList.toggle("hidden", !isCustomSubject);
    state.currentSyllabus = null;
    renderSyllabus();
    loadPyqBank();
  }

  function onAppearingYearChanged() {
    state.currentSyllabus = null;
    renderSyllabus();
  }

  function loadDemoForExam(examId) {
    const demo = window.EXAMPOINT_DEMO_DATA?.[examId] || window.EXAMPOINT_DEMO_DATA?.["jee-main"];
    if (!demo) return;

    state.currentMode = "preview";
    state.currentAnalysis = structuredClone(demo.analysis);
    state.currentGrounding = {
      searchQueries: [
        `${demo.analysis.exam} ${demo.analysis.subject} authentic previous year question papers last 15 years`,
        `${demo.analysis.exam} official syllabus pattern marking scheme 2026 2027`,
      ],
      webSources: [],
    };
    renderAnalysis();

    if (demo.paper) {
      state.papers = buildFivePreviewPapers(demo.analysis, demo.paper);
    } else {
      state.papers = buildFivePreviewPapers(demo.analysis, null);
    }
    state.activePaperIndex = 0;
    state.quizAnswers = {};
    renderPaper();
  }

  function buildFivePreviewPapers(analysis, primaryDemoPaper) {
    const sets = [
      { setLabel: "Paper 1 (Set A)", focusTitle: "HIGH MOCK" },
      { setLabel: "Paper 2 (Set B)", focusTitle: "MOST REPEATED QUESTIONS" },
      { setLabel: "Paper 3 (Set C)", focusTitle: "COMPETENCY-BASED" },
      { setLabel: "Paper 4 (Set D)", focusTitle: "NUMERICAL AND MULTI-STEP" },
      { setLabel: "Paper 5 (Set E)", focusTitle: "RANK BOOSTER CHALLENGE" },
    ];
    const chapters = analysis.chapterWeightage || [];
    const concepts = analysis.mostRepeatedConcepts || [];

    return sets.map((s, setIdx) => {
      if (setIdx === 0 && primaryDemoPaper) {
        return {
          ...structuredClone(primaryDemoPaper),
          setLabel: s.setLabel,
          focusTitle: s.focusTitle,
        };
      }

      const shiftedChapters = chapters.length
        ? chapters.map((_, i) => chapters[(i + setIdx) % chapters.length])
        : [];

      const questions = shiftedChapters.slice(0, 4).map((ch, idx) => ({
        number: idx + 1,
        type: setIdx === 2 ? "Conceptual / Case-Study" : setIdx === 3 ? "Numerical" : "Blueprint Illustrative",
        marks: analysis.exam.includes("JEE") || analysis.exam.includes("NEET") ? 4 : 3,
        negativeMarks: analysis.exam.includes("JEE") || analysis.exam.includes("NEET") ? 1 : 0,
        chapter: ch.chapter,
        difficulty: setIdx === 4 ? "Hard" : idx === 0 ? "Easy" : "Medium",
        probabilityTag: "Preview Blueprint Illustrative Item",
        pyqReference: `${s.focusTitle} · Official Weightage Reference`,
        questionText:
          `${s.setLabel} Preview (${ch.chapter}): Solve a ${s.focusTitle} problem on ${(ch.highYieldSubtopics || ["Core Concept"])[idx % Math.max(1, (ch.highYieldSubtopics || []).length)]} for ${analysis.exam}.` +
          `\n\n(Click "Generate Sample Papers" to generate full, verified English-only questions for all 5 modes.)`,
        options: [],
        correctAnswer: `Key subtopics: ${(ch.highYieldSubtopics || []).join(", ")}`,
        stepByStepSolution: concepts[(idx + setIdx) % Math.max(1, concepts.length)]?.tip || "Apply standard official-blueprint steps.",
      }));

      return {
        paperTitle: `${s.setLabel}: ${s.focusTitle} — ${analysis.exam} (${analysis.subject})`,
        setLabel: s.setLabel,
        focusTitle: s.focusTitle,
        exam: analysis.exam,
        subject: analysis.subject,
        difficulty: setIdx === 4 ? "Tough / Rank-Booster" : "Balanced PYQ Match",
        paperMode: s.focusTitle,
        durationMinutes: analysis.examSummary?.durationMinutes || 180,
        maxMarks: analysis.examSummary?.totalMarks || 100,
        generalInstructions: [
          `Preview blueprint for ${s.setLabel} (${s.focusTitle}).`,
          "Click 'Generate 5 Sample Papers' to synthesize complete solvable papers via Google Gemini + Search Grounding.",
        ],
        sections: [
          {
            sectionName: `${s.focusTitle} Section`,
            description: "Grounded in 10-year chapter weightage.",
            questions,
          },
        ],
      };
    });
  }

  function switchTab(tabName) {
    el.tabs.forEach((t) => t.classList.toggle("active", t.dataset.tab === tabName));
    el.tabPanels.forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
    if (tabName === "pyqbank") {
      loadPyqBank();
    } else if (tabName === "research") {
      loadResearchReport();
    }
  }

  // Rendering: 10-Year Analysis
  function renderAnalysis() {
    const data = state.currentAnalysis;
    if (!data) return;

    const summary = data.examSummary || {};
    const chapters = data.chapterWeightage || [];
    const topChapter = chapters[0];
    const trends = data.yearByYearTrend || [];
    const avgDiff =
      trends.length > 0
        ? (trends.reduce((acc, t) => acc + Number(t.difficultyScore || 0), 0) / trends.length).toFixed(1)
        : "N/A";

    el.analysisBadge.textContent = state.currentMode === "live" ? "Live AI + Search" : "Preview";
    el.yearRangePill.textContent = data.yearRange || "2017–2026";

    el.kpiGrid.innerHTML = `
      <div class="kpi-card">
        <div class="kpi-label">Exam &amp; Subject</div>
        <div class="kpi-value">${escapeHtml(data.exam)}</div>
        <div class="kpi-sub">${escapeHtml(data.subject)} · ${escapeHtml(summary.conductingBody || "")}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Paper Blueprint</div>
        <div class="kpi-value">${escapeHtml(summary.totalMarks ?? "—")} Marks</div>
        <div class="kpi-sub">${escapeHtml(summary.durationMinutes ?? "—")} mins · ${escapeHtml(summary.markingScheme || "")}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">#1 High-Yield Chapter</div>
        <div class="kpi-value">${escapeHtml(topChapter ? `${topChapter.weightagePercent}%` : "—")}</div>
        <div class="kpi-sub">${escapeHtml(topChapter ? topChapter.chapter : "N/A")}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">15-Yr Avg Difficulty</div>
        <div class="kpi-value">${escapeHtml(avgDiff)} / 10</div>
        <div class="kpi-sub">${trends.length} years analyzed (${escapeHtml(data.yearRange || "")})</div>
      </div>
    `;

    el.insightBanner.innerHTML = `
      <strong>Pattern Evolution:</strong> ${escapeHtml(summary.paperPatternOverview || "")}
      <div style="margin-top:0.45rem;"><strong>Strategic Takeaway:</strong> ${escapeHtml(summary.keyTakeaway || "")}</div>
    `;

    renderChapterWeightage(chapters);
    renderTrendSvg(trends);
    renderQuestionTypes(data.questionTypeBreakdown || []);
    renderRepeatedConcepts(data.mostRepeatedConcepts || []);
    renderPredictions(data.predictedFocusNextExam || []);
    renderSources(state.currentGrounding);
  }

  function renderChapterWeightage(chapters) {
    if (!chapters.length) {
      el.chapterWeightageChart.innerHTML = `<p class="muted">No chapter data returned.</p>`;
      return;
    }

    const maxWeight = Math.max(...chapters.map((c) => Number(c.weightagePercent || 0)), 1);
    el.chapterWeightageChart.innerHTML = chapters
      .map((ch) => {
        const w = Number(ch.weightagePercent || 0);
        const mix = ch.difficultyMix || { easy: 33, medium: 34, hard: 33 };
        const trend = String(ch.trend || "stable").toLowerCase();
        const trendClass =
          trend === "rising" ? "trend-rising" : trend === "declining" ? "trend-declining" : "trend-stable";
        const barWidth = Math.max(12, Math.round((w / maxWeight) * 100));
        const subtopics = (ch.highYieldSubtopics || [])
          .map((s) => `<span class="subtopic-chip">${escapeHtml(s)}</span>`)
          .join("");

        return `
          <div class="chapter-item">
            <div class="chapter-top">
              <div>
                <div class="chapter-title">${escapeHtml(ch.chapter)}</div>
                <div class="chapter-unit">${escapeHtml(ch.unit || "")}</div>
              </div>
              <div class="chapter-metrics">
                <span>${w.toFixed(1)}%</span>
                <span class="muted">(${escapeHtml(ch.avgQuestionsPerYear ?? "—")} Qs/yr)</span>
                <span class="trend-tag ${trendClass}">${escapeHtml(trend)}</span>
              </div>
            </div>
            <div class="bar-track" style="width:${barWidth}%" title="Difficulty mix: Easy ${mix.easy}% / Medium ${mix.medium}% / Hard ${mix.hard}%">
              <div class="seg-easy" style="width:${Number(mix.easy || 0)}%"></div>
              <div class="seg-medium" style="width:${Number(mix.medium || 0)}%"></div>
              <div class="seg-hard" style="width:${Number(mix.hard || 0)}%"></div>
            </div>
            <div class="subtopics-row">${subtopics}</div>
          </div>
        `;
      })
      .join("");
  }

  function renderTrendSvg(trends) {
    if (!trends.length) {
      el.trendSvgWrap.innerHTML = `<p class="muted">No yearly trend data available.</p>`;
      el.trendDetailBox.innerHTML = "";
      return;
    }

    const width = 520;
    const height = 195;
    const padL = 34;
    const padR = 18;
    const padT = 18;
    const padB = 30;
    const plotW = width - padL - padR;
    const plotH = height - padT - padB;

    const points = trends.map((t, idx) => {
      const x = trends.length === 1 ? padL + plotW / 2 : padL + (idx / (trends.length - 1)) * plotW;
      const score = Math.max(1, Math.min(10, Number(t.difficultyScore || 5)));
      const y = padT + ((10 - score) / 9) * plotH;
      return { x, y, score, data: t, idx };
    });

    const linePath = points.map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const areaPath = `${linePath} L${points[points.length - 1].x.toFixed(1)},${(padT + plotH).toFixed(1)} L${points[0].x.toFixed(1)},${(padT + plotH).toFixed(1)} Z`;

    const gridLines = [3, 5, 7, 9]
      .map((val) => {
        const gy = padT + ((10 - val) / 9) * plotH;
        return `
          <line x1="${padL}" y1="${gy.toFixed(1)}" x2="${width - padR}" y2="${gy.toFixed(1)}" stroke="rgba(148,163,184,0.18)" stroke-dasharray="3 3" />
          <text x="6" y="${(gy + 4).toFixed(1)}" fill="#94a3b8" font-size="10">${val}</text>
        `;
      })
      .join("");

    const dots = points
      .map(
        (p) => `
          <g class="trend-node" data-idx="${p.idx}" style="cursor:pointer;">
            <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="6" fill="#6366f1" stroke="#eef2ff" stroke-width="2" />
            <text x="${p.x.toFixed(1)}" y="${height - 8}" text-anchor="middle" fill="#94a3b8" font-size="10">${escapeHtml(p.data.year)}</text>
          </g>
        `
      )
      .join("");

    el.trendSvgWrap.innerHTML = `
      <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="10-Year Difficulty Chart">
        <defs>
          <linearGradient id="trendAreaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#6366f1" stop-opacity="0.38" />
            <stop offset="100%" stop-color="#6366f1" stop-opacity="0.02" />
          </linearGradient>
        </defs>
        ${gridLines}
        <path d="${areaPath}" fill="url(#trendAreaGrad)" />
        <path d="${linePath}" fill="none" stroke="#6366f1" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" />
        ${dots}
      </svg>
    `;

    const showYearDetail = (idx) => {
      const item = trends[idx];
      if (!item) return;
      el.trendDetailBox.innerHTML = `
        <div><strong>${escapeHtml(item.year)}</strong> · Difficulty: <strong>${escapeHtml(item.difficultyScore)} / 10</strong></div>
        <div class="muted" style="margin-top:0.2rem;"><strong>Dominant Chapters:</strong> ${escapeHtml((item.dominantChapters || []).join(", "))}</div>
        <div style="margin-top:0.25rem;">${escapeHtml(item.notableShift || "")}</div>
      `;
    };

    showYearDetail(trends.length - 1);

    el.trendSvgWrap.querySelectorAll(".trend-node").forEach((node) => {
      node.addEventListener("mouseenter", () => showYearDetail(Number(node.dataset.idx)));
      node.addEventListener("click", () => showYearDetail(Number(node.dataset.idx)));
    });
  }

  function renderQuestionTypes(types) {
    if (!types.length) {
      el.questionTypeWrap.innerHTML = `<p class="muted">No breakdown available.</p>`;
      return;
    }

    el.questionTypeWrap.innerHTML = types
      .map(
        (qt) => `
          <div class="qtype-row">
            <div>
              <strong>${escapeHtml(qt.type)}</strong>
              <span class="muted">(${escapeHtml(qt.marksPerQuestion || "")})</span>
            </div>
            <strong>${escapeHtml(qt.percentage)}%</strong>
            <div class="qtype-bar-bg">
              <div class="qtype-bar-fill" style="width:${Math.min(100, Number(qt.percentage || 0))}%"></div>
            </div>
          </div>
        `
      )
      .join("");
  }

  function renderRepeatedConcepts(concepts) {
    if (!concepts.length) {
      el.repeatedConceptsWrap.innerHTML = `<p class="muted">No concepts listed.</p>`;
      return;
    }

    el.repeatedConceptsWrap.innerHTML = concepts
      .map(
        (c) => `
          <div class="concept-item">
            <div class="concept-head">
              <strong>${escapeHtml(c.concept)}</strong>
              <span class="freq-badge">${escapeHtml(c.frequencyCount)}/${escapeHtml(c.totalYearsAnalyzed || 10)} yrs</span>
            </div>
            <div class="muted">${escapeHtml(c.chapter)} · Last asked: ${escapeHtml(c.lastAskedYear || "Recent")}</div>
            <div class="small" style="margin-top:0.35rem;"><strong>Tip:</strong> ${escapeHtml(c.tip || "")}</div>
          </div>
        `
      )
      .join("");
  }

  function renderPredictions(preds) {
    if (!preds.length) {
      el.predictionsWrap.innerHTML = `<p class="muted">No predictions generated.</p>`;
      return;
    }

    el.predictionsWrap.innerHTML = preds
      .map((p) => {
        const tierLabel = p.priorityTier || (p.confidencePercent ? `${p.confidencePercent}% Historical Share` : "Priority Focus");
        return `
          <div class="prediction-item">
            <div class="prediction-head">
              <strong>${escapeHtml(p.topic)}</strong>
              <span class="pill">${escapeHtml(tierLabel)}</span>
            </div>
            <div class="muted" style="margin-top:0.25rem;">${escapeHtml(p.reason || "")}</div>
          </div>
        `;
      })
      .join("");
  }

  function renderSources(grounding) {
    const queries = grounding?.searchQueries || [];
    const links = grounding?.webSources || [];
    const fallbackNote = grounding?.fallbackNote || "";

    if (!queries.length && !links.length && !fallbackNote) {
      el.sourcesCard.classList.add("hidden");
      return;
    }

    el.sourcesCard.classList.remove("hidden");

    const noteHtml = fallbackNote
      ? `<div class="info-box small">${escapeHtml(fallbackNote)}</div>`
      : "";

    const queriesHtml = queries.length
      ? `<div><div class="small muted" style="margin-bottom:0.35rem;">Google Search Queries Executed:</div><div class="query-chips">${queries
        .map((q) => `<span class="pill">${escapeHtml(q)}</span>`)
        .join("")}</div></div>`
      : "";

    const validLinks = links
      .map((src) => ({ title: src.title, href: safeHttpUrl(src.url) }))
      .filter((s) => Boolean(s.href));

    const linksHtml = validLinks.length
      ? `<div><div class="small muted" style="margin-bottom:0.35rem;">Verified Grounding Sources (${validLinks.length}):</div><div class="source-links">${validLinks
        .map(
          (s) =>
            `<a class="source-link-card" href="${escapeHtml(s.href)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(s.href)}">${escapeHtml(s.title)}</a>`
        )
        .join("")}</div></div>`
      : `<div class="small muted">${state.currentMode === "live"
        ? fallbackNote
          ? ""
          : "Gemini grounded this response internally; no external chunk URLs were returned."
        : "Preview mode active — connect a Gemini API key to fetch and display live Google Search web sources."
      }</div>`;

    el.sourcesWrap.innerHTML = `${noteHtml}${queriesHtml}${linksHtml}`;
  }

  function getActivePaper() {
    if (!state.papers.length) return null;
    const idx = Math.max(0, Math.min(state.activePaperIndex, state.papers.length - 1));
    return state.papers[idx];
  }

  function getActiveQuizAnswers() {
    if (!state.quizAnswers[state.activePaperIndex]) {
      state.quizAnswers[state.activePaperIndex] = {};
    }
    return state.quizAnswers[state.activePaperIndex];
  }

  function renderPaperSwitcher() {
    const showAddNext = state.currentMode === "live" && state.papers.length >= 1 && state.papers.length < 5;
    if (state.papers.length <= 1 && !showAddNext) {
      el.paperSwitcher.classList.add("hidden");
      el.paperSwitcher.innerHTML = "";
      return;
    }

    el.paperSwitcher.classList.remove("hidden");
    const pillsHtml = state.papers
      .map((p, idx) => {
        const qTotal = (p.sections || []).reduce((acc, s) => acc + (s.questions || []).length, 0);
        const label = p.setLabel || `Paper ${idx + 1}`;
        const sub = p.focusTitle || p.paperMode || `${qTotal} Questions`;
        const verifiedBadge = p.auditMeta?.verified
          ? `<span style="color:#10b981; font-weight:700;">✓ Verified</span>`
          : state.currentMode === "live"
            ? `<span style="color:#f59e0b;">Needs Audit</span>`
            : `<span>Preview</span>`;
        return `
          <button type="button" class="paper-pill-btn ${idx === state.activePaperIndex ? "active" : ""}" data-paper-idx="${idx}">
            <span class="paper-pill-title">${escapeHtml(label)}</span>
            <span class="paper-pill-sub">${escapeHtml(sub)} · ${qTotal} Qs · ${verifiedBadge}</span>
          </button>
        `;
      })
      .join("");
    const existingLetters = new Set(state.papers.map((p) => String(p.qpCode || "").slice(-1).toUpperCase()));
    const nextIdx = [0, 1, 2, 3, 4].find((i) => !existingLetters.has(String.fromCharCode(65 + i))) ?? state.papers.length;
    const nextLetter = String.fromCharCode(65 + (nextIdx % 26));
    const addNextHtml = showAddNext
      ? `<button type="button" id="addNextSetBtn" class="paper-pill-btn" style="border-style:dashed;" title="Generate &amp; verify another set one-by-one">+ Generate Set ${nextLetter}<span class="paper-pill-sub">${escapeHtml(SET_TYPE_NAMES[nextIdx] || "Next Set")} (1-by-1)</span></button>`
      : "";
    el.paperSwitcher.innerHTML = pillsHtml + addNextHtml;

    el.paperSwitcher.querySelectorAll(".paper-pill-btn[data-paper-idx]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activePaperIndex = Number(btn.dataset.paperIdx);
        renderPaper();
      });
    });
    const addBtn = document.getElementById("addNextSetBtn");
    if (addBtn) {
      addBtn.addEventListener("click", () => runGeneratePaper({ appendNextOnly: true, nextSetIndex: nextIdx }));
    }
  }

  function renderQuestionDiagramSvg(q) {
    if (typeof q?.svgDiagram === "string" && q.svgDiagram.trim().startsWith("<svg") && !/<script/i.test(q.svgDiagram)) {
      return `<div class="q-diagram-box">${q.svgDiagram.trim()}</div>`;
    }
    const spec = q?.diagramSpec;
    if (!spec || !spec.type) return "";
    const t = String(spec.type).toLowerCase();
    const lbls = spec.labels || {};
    let svgInner = "";
    if (t.includes("wheatstone")) {
      svgInner = `<svg viewBox="0 0 280 150" width="260" height="140" role="img" aria-label="Wheatstone Bridge"><line x1="30" y1="75" x2="140" y2="20" stroke="currentColor" stroke-width="1.6"/><line x1="140" y1="20" x2="250" y2="75" stroke="currentColor" stroke-width="1.6"/><line x1="30" y1="75" x2="140" y2="130" stroke="currentColor" stroke-width="1.6"/><line x1="140" y1="130" x2="250" y2="75" stroke="currentColor" stroke-width="1.6"/><line x1="140" y1="20" x2="140" y2="130" stroke="currentColor" stroke-width="1.4" stroke-dasharray="4 3"/><circle cx="140" cy="75" r="13" fill="none" stroke="currentColor" stroke-width="1.6"/><text x="135" y="80" font-size="12" fill="currentColor">G</text><text x="68" y="40" font-size="11" fill="currentColor">${escapeHtml(lbls.R1 || "R1")}</text><text x="192" y="40" font-size="11" fill="currentColor">${escapeHtml(lbls.R2 || "R2")}</text><text x="68" y="118" font-size="11" fill="currentColor">${escapeHtml(lbls.R3 || "R3")}</text><text x="192" y="118" font-size="11" fill="currentColor">${escapeHtml(lbls.R4 || "R4")}</text></svg>`;
    } else if (t.includes("lcr")) {
      svgInner = `<svg viewBox="0 0 320 110" width="300" height="104" role="img" aria-label="Series LCR Circuit"><polyline points="20,40 50,40 58,28 66,52 74,28 82,52 90,40 120,40" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M120 40 C128 22, 138 22, 144 40 C150 22, 160 22, 166 40 C172 22, 182 22, 188 40" fill="none" stroke="currentColor" stroke-width="1.6"/><line x1="188" y1="40" x2="224" y2="40" stroke="currentColor" stroke-width="1.6"/><line x1="224" y1="24" x2="224" y2="56" stroke="currentColor" stroke-width="2"/><line x1="234" y1="24" x2="234" y2="56" stroke="currentColor" stroke-width="2"/><polyline points="234,40 295,40 295,90 20,90 20,40" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="158" cy="90" r="13" fill="#fff" stroke="currentColor" stroke-width="1.6"/><text x="150" y="94" font-size="12" fill="currentColor">~</text><text x="66" y="22" font-size="11" fill="currentColor">${escapeHtml(lbls.R || "R")}</text><text x="150" y="20" font-size="11" fill="currentColor">${escapeHtml(lbls.L || "L")}</text><text x="223" y="18" font-size="11" fill="currentColor">${escapeHtml(lbls.C || "C")}</text></svg>`;
    } else if (t.includes("lens") || t.includes("optics")) {
      svgInner = `<svg viewBox="0 0 300 120" width="280" height="112" role="img" aria-label="Optical Lens Diagram"><line x1="15" y1="60" x2="285" y2="60" stroke="currentColor" stroke-width="1.2" stroke-dasharray="5 3"/><path d="M150 15 Q168 60 150 105 Q132 60 150 15 Z" fill="none" stroke="currentColor" stroke-width="1.8"/><line x1="65" y1="60" x2="65" y2="28" stroke="currentColor" stroke-width="2"/><polyline points="65,28 150,28 245,86" fill="none" stroke="currentColor" stroke-width="1.4"/><line x1="65" y1="28" x2="245" y2="86" stroke="currentColor" stroke-width="1.4"/><text x="145" y="116" font-size="11" fill="currentColor">O</text><text x="192" y="73" font-size="11" fill="currentColor">F</text></svg>`;
    } else if (t.includes("prism")) {
      svgInner = `<svg viewBox="0 0 240 130" width="230" height="122" role="img" aria-label="Glass Prism"><polygon points="120,20 55,110 185,110" fill="none" stroke="currentColor" stroke-width="1.8"/><polyline points="20,82 82,72 158,72 220,96" fill="none" stroke="currentColor" stroke-width="1.5"/><text x="115" y="42" font-size="11" fill="currentColor">${escapeHtml(lbls.A || "A")}</text></svg>`;
    } else if (t.includes("parabola") || t.includes("curve")) {
      svgInner = `<svg viewBox="0 0 240 140" width="230" height="132" role="img" aria-label="Coordinate Curve"><line x1="20" y1="115" x2="220" y2="115" stroke="currentColor" stroke-width="1.4"/><line x1="60" y1="15" x2="60" y2="130" stroke="currentColor" stroke-width="1.4"/><path d="M60 115 Q125 25 205 22" fill="none" stroke="currentColor" stroke-width="1.8"/><text x="210" y="110" font-size="11" fill="currentColor">X</text><text x="65" y="25" font-size="11" fill="currentColor">Y</text></svg>`;
    }
    return svgInner ? `<div class="q-diagram-box">${svgInner}</div>` : "";
  }

  function buildPaperSheetHtml(rawPaper, { interactive = true, paperIndex = state.activePaperIndex } = {}) {
    const paper = window.EXAMPOINT_BROWSER_CLIENT?.normalizePaperMath
      ? window.EXAMPOINT_BROWSER_CLIENT.normalizePaperMath(structuredClone(rawPaper))
      : rawPaper;

    const practiceOn = interactive && el.practiceModeToggle.checked;
    const showAllSolutions = interactive && el.showAllSolutionsToggle.checked;
    const answers = interactive ? getActiveQuizAnswers() : {};
    const instructionsHtml = (paper.generalInstructions || [])
      .map((inst) => `<li>${escapeHtml(inst)}</li>`)
      .join("");

    const sectionsHtml = (paper.sections || [])
      .map((sec, secIdx) => {
        const questionsHtml = (sec.questions || [])
          .map((q) => {
            const qKey = `q_${q.number}`;
            const options = q.options || [];
            const selectedOpt = answers[qKey];
            const isMcq = options.length > 0;

            const optionsHtml = isMcq
              ? `<div class="options-grid">${options
                .map((opt, idx) => {
                  const letter = String.fromCharCode(65 + idx);
                  let cls = "option-btn";
                  if (practiceOn && selectedOpt !== undefined) {
                    const isCorrect =
                      opt.trim().toLowerCase() === String(q.correctAnswer || "").trim().toLowerCase() ||
                      String(q.correctAnswer || "").trim().toLowerCase().startsWith(letter.toLowerCase() + ")");
                    if (selectedOpt === opt) {
                      cls += isCorrect ? " selected-correct" : " selected-wrong";
                    } else if (isCorrect) {
                      cls += " selected-correct";
                    }
                  }
                  const cleanOpt = String(opt || "").replace(/^(?:\(?[A-Da-d][).:\-]\s*)+/, "").trim() || opt;
                  return `<button type="button" class="${cls}" data-qkey="${escapeHtml(qKey)}" data-opt="${escapeHtml(opt)}"><strong>${letter}.</strong> ${escapeHtml(cleanOpt)}</button>`;
                })
                .join("")}</div>`
              : "";

            const shouldShowSolution = showAllSolutions || (practiceOn && selectedOpt !== undefined);
            const orQ = q.orQuestion && q.orQuestion.questionText ? q.orQuestion : null;

            const vStat = q.verificationReport?.status || "";
            const vBadge =
              vStat === "verified"
                ? `<span class="q-verify-pill verified no-print" title="${escapeHtml((q.verificationReport?.checksRun || []).join(", "))}">Independently Verified</span>`
                : vStat === "failed"
                  ? `<span class="q-verify-pill failed no-print">Verification Failed</span>`
                  : vStat === "manual_review"
                    ? `<span class="q-verify-pill manual no-print">Manual Review</span>`
                    : "";
            const pyqOrig = q.pyqTrace?.origin;
            const pyqBadge =
              pyqOrig === "verified_pyq_match"
                ? `<span class="freq-badge">Verified PYQ (${escapeHtml(q.pyqTrace.matchedYear || "Archive")})</span>`
                : q.probabilityTag
                  ? `<span class="pill no-print">${escapeHtml(q.probabilityTag)}</span>`
                  : "";

            return `
              <div class="question-card" id="${interactive ? `card-${escapeHtml(qKey)}` : `p${paperIndex}-card-${escapeHtml(qKey)}`}">
                <div class="q-head-keep">
                  <div class="q-meta">
                    <div class="q-tags">
                      <strong>Q${escapeHtml(q.number)}.</strong>
                      <span class="pill">${escapeHtml(q.type || "Question")}</span>
                      <span class="pill">${escapeHtml(q.chapter || "")}</span>
                      <span class="pill">${escapeHtml(q.difficulty || "")}</span>
                      ${pyqBadge}
                      ${vBadge}
                    </div>
                    <div class="muted">[${escapeHtml(q.marks ?? 1)} Mark${Number(q.marks ?? 1) === 1 ? "" : "s"}${q.negativeMarks ? ` | -${escapeHtml(q.negativeMarks)}` : ""}]</div>
                  </div>
                  ${q.pyqReference ? `<div class="small muted no-print" style="margin-bottom:0.45rem;">Source Trace: ${escapeHtml(q.pyqReference)}</div>` : ""}
                  <div class="q-body">${escapeHtml(q.questionText)}</div>
                  ${renderQuestionDiagramSvg(q)}
                  ${optionsHtml}
                </div>
                ${orQ
                ? `<div class="or-divider">OR</div>
                       <div class="or-block">${escapeHtml(orQ.questionText)}</div>`
                : ""
              }
                ${interactive ? `
                <div class="no-print" style="display:flex; flex-wrap:wrap; gap:0.5rem; align-items:center;">
                  <button type="button" class="btn btn-ghost toggle-sol-btn" data-target="sol-${escapeHtml(qKey)}" style="padding:0.35rem 0.7rem; font-size:0.8rem;">
                    ${shouldShowSolution ? "Hide Solution" : "Show Answer & Solution"}
                  </button>
                  <button type="button" class="btn btn-secondary edit-q-btn" data-qnum="${escapeHtml(q.number)}" style="padding:0.35rem 0.7rem; font-size:0.8rem;">
                    Edit / Key
                  </button>
                  <button type="button" class="btn btn-ghost regen-q-btn" data-qnum="${escapeHtml(q.number)}" style="padding:0.35rem 0.7rem; font-size:0.8rem;">
                    Regenerate Q
                  </button>
                </div>
                <div id="sol-${escapeHtml(qKey)}" class="solution-box ${shouldShowSolution ? "" : "hidden"}">
                  <strong>Answer:</strong> ${escapeHtml(q.correctAnswer || "")}
                  <div style="margin-top:0.35rem;"><strong>Suggested Solution / Marking Breakdown:</strong>\n${escapeHtml(q.stepByStepSolution || "")}</div>
                  ${orQ
                  ? `<div style="margin-top:0.55rem; padding-top:0.45rem; border-top:1px dashed rgba(16,185,129,0.4);"><strong>OR Answer:</strong> ${escapeHtml(orQ.correctAnswer || "")}\n<strong>Suggested Solution:</strong> ${escapeHtml(orQ.stepByStepSolution || "")}</div>`
                  : ""
                }
                </div>` : ""}
              </div>
            `;
          })
          .join("");

        return `
          <div class="section-block">
            <div class="section-banner" style="display:flex; justify-content:space-between; align-items:center; gap:0.75rem;">
              <div>
                <h3>${escapeHtml(sec.sectionName)}</h3>
                ${sec.description ? `<p class="muted">${escapeHtml(sec.description)}</p>` : ""}
              </div>
              ${interactive ? `<button type="button" class="btn btn-ghost regen-sec-btn no-print" data-secidx="${secIdx}" style="padding:0.32rem 0.7rem; font-size:0.78rem;">Regenerate Section</button>` : ""}
            </div>
            ${questionsHtml}
          </div>
        `;
      })
      .join("");

    const includeMarking = el.includeMarkingSchemeToggle?.checked ?? true;
    const markingSchemeHtml = (paper.sections || [])
      .map((sec) => {
        const items = (sec.questions || [])
          .map((q) => {
            const orQ = q.orQuestion && q.orQuestion.questionText ? q.orQuestion : null;
            return `
              <div style="margin-bottom:0.55rem;">
                <div><strong>Q${escapeHtml(q.number)}.</strong> ${escapeHtml(q.correctAnswer || "")}</div>
                <div class="small">${escapeHtml(q.stepByStepSolution || "")}</div>
                ${orQ
                ? `<div class="small" style="margin-top:0.2rem;"><em>(OR)</em> <strong>${escapeHtml(orQ.correctAnswer || "")}</strong> — ${escapeHtml(orQ.stepByStepSolution || "")}</div>`
                : ""
              }
              </div>
            `;
          })
          .join("");
        return `<h3>${escapeHtml(sec.sectionName)}</h3>${items}`;
      })
      .join("");

    return `
      <div class="paper-header">
        <div class="practice-disclaimer-bar">${escapeHtml(paper.practiceDisclaimer || "PRACTICE SAMPLE PAPER (AI-GENERATED RESEARCH MATERIAL — NOT AN OFFICIAL EXAMINATION PAPER)")}</div>
        <div class="board-official-strip">
          <span><strong>Roll No.:</strong> ___________________</span>
          <span><strong>QP / Set Code:</strong> ${escapeHtml(paper.qpCode || paper.setLabel || "SET-A")}</span>
          <span><strong>Session:</strong> ${escapeHtml(paper.appearingYear || el.appearingYearSelect.value)}</span>
        </div>
        <h1>${escapeHtml(paper.paperTitle || `${paper.exam} Sample Paper`)}</h1>
        <div class="paper-meta-row">
          <span><strong>Exam:</strong> ${escapeHtml(paper.exam)}</span>
          <span><strong>Subject:</strong> ${escapeHtml(paper.subject)}</span>
          <span><strong>Time Allowed:</strong> ${escapeHtml(paper.durationMinutes ?? 180)} Mins</span>
          <span><strong>Maximum Marks:</strong> ${escapeHtml(paper.maxMarks ?? 70)}</span>
          ${paper.compositionStats
        ? `<span class="freq-badge no-print">${escapeHtml(paper.compositionStats.totalQuestions)} Qs (${escapeHtml(paper.compositionStats.mcqCount)} MCQs · ${escapeHtml(paper.compositionStats.subjectiveCount)} Subjective)</span>`
        : ""
      }
          ${paper.auditMeta?.verified
        ? `<span class="pill no-print" title="Every question was independently re-solved and audited for arithmetic &amp; solvability">Math-Audited${paper.auditMeta.patchedCount ? ` (${paper.auditMeta.patchedCount} fixed)` : ""}</span>`
        : ""
      }
        </div>
        ${instructionsHtml
        ? `<div class="instructions-box"><strong>General Instructions:</strong><ul>${instructionsHtml}</ul></div>`
        : ""
      }
        ${paper.unitWeightageSummary && Object.keys(paper.unitWeightageSummary).length
        ? `<div class="instructions-box no-print" style="margin-top:0.55rem;"><strong>Official Unit / Chapter Marks Distribution:</strong> <span class="muted">${Object.entries(paper.unitWeightageSummary).map(([u, m]) => `${escapeHtml(u)}: ${escapeHtml(m)}M`).join(" · ")}</span></div>`
        : ""
      }
      </div>
      ${sectionsHtml}
      <div class="print-only-marking ${includeMarking ? "include-marking" : ""}">
        <div class="paper-header">
          <h1>${escapeHtml(paper.answerKeyTitle || (paper.sourceOrigin === "official_board_sqp" ? `OFFICIAL MARKING SCHEME & SOLUTIONS (${paper.qpCode || paper.setLabel || "SET-A"})` : `SUGGESTED ANSWER KEY AND DETAILED SOLUTIONS (${paper.qpCode || paper.setLabel || "SET-A"})`))}</h1>
          <div class="paper-meta-row">
            <span><strong>${escapeHtml(paper.exam)} — ${escapeHtml(paper.subject)}</strong></span>
            <span><strong>Maximum Marks:</strong> ${escapeHtml(paper.maxMarks ?? 70)}</span>
          </div>
        </div>
        ${markingSchemeHtml}
      </div>
    `;
  }

  function getSelectedBundlePapers() {
    if (!state.papers.length) return [];
    if (state.selectedDownloadIndices instanceof Set && state.selectedDownloadIndices.size > 0) {
      return state.papers.filter((_, idx) => state.selectedDownloadIndices.has(idx));
    }
    const val = el.downloadCountSelect?.value || "all";
    if (val === "all") return state.papers;
    const count = Math.max(1, Math.min(Number(val) || state.papers.length, state.papers.length));
    return state.papers.slice(0, count);
  }

  function renderDownloadSetChecklist() {
    if (!el.downloadSetChecklist) return;
    const total = state.papers.length;
    if (!total) {
      el.downloadSetChecklist.classList.add("hidden");
      el.downloadSetChecklist.innerHTML = "";
      return;
    }
    if (!(state.selectedDownloadIndices instanceof Set) || state.selectedDownloadIndices.size === 0) {
      state.selectedDownloadIndices = new Set(state.papers.map((_, i) => i));
    }
    el.downloadSetChecklist.classList.remove("hidden");
    el.downloadSetChecklist.innerHTML =
      `<span class="set-types-label">Included in PDF / DOCX download:</span>` +
      state.papers
        .map((p, idx) => {
          const checked = state.selectedDownloadIndices.has(idx);
          const lbl = p.setLabel || `Paper ${idx + 1}`;
          const focus = p.focusTitle || "";
          return `<label class="download-set-item"><input type="checkbox" data-dl-idx="${idx}" ${checked ? "checked" : ""} /><span><strong>${escapeHtml(lbl)}${focus ? ":" : ""}</strong> ${escapeHtml(focus)}</span></label>`;
        })
        .join("");

    el.downloadSetChecklist.querySelectorAll('input[type="checkbox"][data-dl-idx]').forEach((cb) => {
      cb.addEventListener("change", () => {
        const idx = Number(cb.dataset.dlIdx);
        if (!state.selectedDownloadIndices) state.selectedDownloadIndices = new Set();
        if (cb.checked) {
          state.selectedDownloadIndices.add(idx);
        } else if (state.selectedDownloadIndices.size > 1) {
          state.selectedDownloadIndices.delete(idx);
        } else {
          cb.checked = true;
          return;
        }
        if (el.downloadCountSelect) {
          const selCnt = state.selectedDownloadIndices.size;
          el.downloadCountSelect.value = selCnt === state.papers.length ? "all" : String(selCnt);
        }
        syncExportCountControls(false);
      });
    });
  }

  function syncExportCountControls(applySelectToChecklist = false) {
    const total = state.papers.length;
    if (!el.downloadCountSelect) return;
    const val = el.downloadCountSelect.value || "all";
    const allOpt = el.downloadCountSelect.querySelector('option[value="all"]');
    if (allOpt) allOpt.textContent = total ? `All Generated (${total} ${total === 1 ? "Set" : "Sets"})` : "All Generated";
    Array.from(el.downloadCountSelect.options).forEach((opt) => {
      if (opt.value !== "all") {
        opt.disabled = total > 0 && Number(opt.value) > total;
      }
    });
    if (val !== "all" && total > 0 && Number(val) > total) {
      el.downloadCountSelect.value = "all";
    }
    if (applySelectToChecklist && total > 0) {
      const selVal = el.downloadCountSelect.value;
      const targetCnt = selVal === "all" ? total : Math.max(1, Math.min(Number(selVal) || total, total));
      state.selectedDownloadIndices = new Set(Array.from({ length: targetCnt }, (_, i) => i));
    }
    renderDownloadSetChecklist();
    const selectedCnt = getSelectedBundlePapers().length || total;
    if (el.printAllBtn) {
      el.printAllBtn.textContent =
        selectedCnt <= 1 ? "Download 1 Selected (PDF)" : selectedCnt === total && total === 5 ? "Download All 5 (PDF)" : `Download ${selectedCnt} Selected (PDF)`;
    }
    if (el.exportDocxBtn) {
      el.exportDocxBtn.textContent =
        selectedCnt <= 1 ? "1 Selected (.DOCX)" : selectedCnt === total && total === 5 ? "All 5 (.DOCX)" : `${selectedCnt} Selected (.DOCX)`;
    }
  }

  function renderQualityReport(rawPaper) {
    if (!el.qualityReportPanel) return;
    if (!rawPaper) {
      el.qualityReportPanel.classList.add("hidden");
      return;
    }
    const qa =
      rawPaper.qualityReport ||
      (window.EXAMPOINT_BROWSER_CLIENT?.computeQualityReportBrowser
        ? window.EXAMPOINT_BROWSER_CLIENT.computeQualityReportBrowser(rawPaper)
        : null);
    if (!qa) {
      el.qualityReportPanel.classList.add("hidden");
      return;
    }
    el.qualityReportPanel.classList.remove("hidden");
    el.qualityReportPanel.classList.toggle("qa-blocked", !qa.ready);

    const bd = qa.breakdown || {};
    const metricLabels = [
      ["patternCompliance", "Exam Pattern"],
      ["syllabusAndCoverage", "Syllabus & Chapters"],
      ["pyqAuthenticity", "PYQ Evidence"],
      ["mathPhysicsAccuracy", "Math / Physics Solver"],
      ["diversityAndQuality", "Diversity & Clarity"],
      ["answerKeyAccuracy", "Answer Key Integrity"],
      ["pdfPresentation", "PDF Notation"],
    ];
    const metricsHtml = metricLabels
      .map(([k, lbl]) => {
        const m = bd[k] || { score: 0, max: 10 };
        return `<div class="qa-metric-box"><strong>${lbl}:</strong> ${escapeHtml(m.score)} / ${escapeHtml(m.max)}</div>`;
      })
      .join("");
    const critHtml = (qa.criticalErrors || []).length
      ? `<div style="margin-top:0.5rem;"><strong>Critical Blockers (${qa.criticalErrors.length}):</strong><ul class="qa-err-list">${qa.criticalErrors
          .slice(0, 8)
          .map((e) => `<li>${escapeHtml(e)}</li>`)
          .join("")}</ul></div>`
      : "";
    const warnHtml = (qa.warnings || []).length
      ? `<div class="muted small" style="margin-top:0.45rem;"><strong>Warnings:</strong> ${escapeHtml(qa.warnings.slice(0, 3).join(" | "))}</div>`
      : "";
    const vstats = qa.verificationStats || {};
    const vSummary = vstats.totalQuestions
      ? `<span class="pill">${vstats.independentlyVerified || 0} Solver-Verified · ${vstats.manualReviewNeeded || 0} Manual Review · ${vstats.failedVerification || 0} Failed</span>`
      : "";

    el.qualityReportPanel.innerHTML = `
      <div class="qa-report-head">
        <div>
          <h3 style="margin:0;">Automated 100-Point Quality Assurance Report</h3>
          <div class="muted small">Deterministic checks across official structure, SymPy/Physics verification, syllabus &amp; PYQ evidence ${vSummary}</div>
        </div>
        <span class="qa-score-badge ${qa.ready ? "ready" : "blocked"}">${escapeHtml(qa.score)} / 100 · ${escapeHtml(qa.statusLabel)}</span>
      </div>
      <div class="qa-bars-grid">${metricsHtml}</div>
      ${critHtml}
      ${warnHtml}
    `;
  }

  // Rendering: Sample Paper Studio
  function renderPaper() {
    syncExportCountControls(false);
    renderPaperSwitcher();
    const rawPaper = getActivePaper();
    if (!rawPaper) {
      el.paperSheet.innerHTML = `<p class="muted">No sample paper generated yet.</p>`;
      renderQualityReport(null);
      return;
    }
    renderQualityReport(rawPaper);
    el.paperBadge.textContent =
      state.currentMode === "live" ? `${state.papers.length} AI Sets` : `${state.papers.length} Preview Sets`;
    el.paperSheet.innerHTML = buildPaperSheetHtml(rawPaper, { interactive: true, paperIndex: state.activePaperIndex });

    updateQuizScore();

    // Wire MCQ option clicks
    el.paperSheet.querySelectorAll(".option-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (!el.practiceModeToggle.checked) return;
        const qKey = btn.dataset.qkey;
        const activeAnswers = getActiveQuizAnswers();
        if (activeAnswers[qKey] !== undefined) return;
        activeAnswers[qKey] = btn.dataset.opt;
        renderPaper();
      });
    });

    // Wire individual solution toggles
    el.paperSheet.querySelectorAll(".toggle-sol-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const box = document.getElementById(btn.dataset.target);
        if (!box) return;
        const willHide = !box.classList.contains("hidden");
        box.classList.toggle("hidden", willHide);
        btn.textContent = willHide ? "Show Answer & Solution" : "Hide Solution";
      });
    });

    // Wire inline question editing, section & single-question regeneration
    el.paperSheet.querySelectorAll(".edit-q-btn").forEach((btn) => {
      btn.addEventListener("click", () => openQuestionEditModal(Number(btn.dataset.qnum)));
    });
    el.paperSheet.querySelectorAll(".regen-q-btn").forEach((btn) => {
      btn.addEventListener("click", () => regenerateSingleQuestion(Number(btn.dataset.qnum)));
    });
    el.paperSheet.querySelectorAll(".regen-sec-btn").forEach((btn) => {
      btn.addEventListener("click", () => regenerateSection(Number(btn.dataset.secidx)));
    });
  }

  let _editingQNum = null;
  function findQuestionInPaper(paper, qNum) {
    for (const sec of paper?.sections || []) {
      for (const q of sec?.questions || []) {
        if (Number(q.number) === Number(qNum)) return q;
      }
    }
    return null;
  }

  function openQuestionEditModal(qNum) {
    const paper = getActivePaper();
    const q = findQuestionInPaper(paper, qNum);
    if (!q || !el.questionEditModal) return;
    _editingQNum = qNum;
    el.questionEditMeta.textContent = `Q${qNum} · ${q.chapter || ""} (${q.marks || 1} Marks · ${q.type || "Question"})`;
    el.editQText.value = q.questionText || "";
    el.editQOptions.value = (q.options || []).join("\n");
    el.editQAnswer.value = q.correctAnswer || "";
    el.editQSolution.value = q.stepByStepSolution || "";
    el.editQOrText.value = q.orQuestion?.questionText || "";
    el.questionEditModal.classList.remove("hidden");
  }

  function closeQuestionEditModal() {
    _editingQNum = null;
    el.questionEditModal?.classList.add("hidden");
  }

  async function saveEditedQuestion() {
    const paper = getActivePaper();
    const q = findQuestionInPaper(paper, _editingQNum);
    if (!paper || !q) return;
    q.questionText = el.editQText.value.trim();
    const opts = el.editQOptions.value
      .split("\n")
      .map((s) => s.trim())
      .filter(Boolean);
    q.options = opts;
    q.correctAnswer = el.editQAnswer.value.trim();
    q.stepByStepSolution = el.editQSolution.value.trim();
    const orTxt = el.editQOrText.value.trim();
    if (orTxt) {
      q.orQuestion = {
        ...(q.orQuestion || {}),
        questionText: orTxt,
      };
    } else {
      q.orQuestion = null;
    }

    const activeIdx = state.activePaperIndex;
    if (!state.staticHostMode) {
      try {
        const resp = await fetch("./api/paper/validate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            paper,
            isBoardStandard: el.questionsPerPaperSelect?.value === "board-standard",
          }),
        });
        const data = await resp.json();
        if (resp.ok && data.paper) {
          state.papers[activeIdx] = data.paper;
        }
      } catch (_) {}
    } else if (window.EXAMPOINT_BROWSER_CLIENT?.computeQualityReportBrowser) {
      paper.qualityReport = window.EXAMPOINT_BROWSER_CLIENT.computeQualityReportBrowser(paper);
    }
    closeQuestionEditModal();
    renderPaper();
    showBanner(`Updated Q${q.number} and re-ran independent validation & QA scoring.`, "success");
  }

  async function regenerateSingleQuestion(qNum) {
    const paper = getActivePaper();
    if (!paper) return;
    if (!hasLiveKey()) {
      openApiModal();
      return;
    }
    const instruction = window.prompt(
      `Regenerate Q${qNum} (${paper.subject}): enter any guidance (e.g. 'use Bayes theorem instead' or leave default):`,
      "Generate a fresh, unambiguous, syllabus-compliant replacement question distinct from other questions."
    );
    if (instruction === null) return;
    showBanner(`Regenerating & verifying Q${qNum} with math/physics audit...`, "info");
    try {
      let data;
      if (state.staticHostMode) {
        data = await window.EXAMPOINT_BROWSER_CLIENT.regenerateSingleQuestionBrowser({
          paper,
          questionNumber: qNum,
          instruction,
          model: el.modelSelect.value,
          apiKey: getSavedApiKey(),
        });
      } else {
        const resp = await fetch("./api/paper/regenerate-question", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            paper,
            questionNumber: qNum,
            instruction,
            model: el.modelSelect.value,
            apiKey: getSavedApiKey(),
          }),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      state.papers[state.activePaperIndex] = data.paper;
      closeQuestionEditModal();
      renderPaper();
      showBanner(`Q${qNum} regenerated, re-verified, and Quality Report updated (${data.qualityReport?.score ?? "?"}/100).`, "success");
    } catch (err) {
      showBanner(`Failed to regenerate Q${qNum}: ${err.message}`, "error");
    }
  }

  let _stagedPyqPreview = null;

  async function loadPyqBank() {
    if (!el.pyqEvidenceSummary || !el.pyqQuestionList) return;
    const exam = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const statusFilter = el.pyqStatusFilter?.value || "";
    try {
      let data;
      if (state.staticHostMode) {
        const cli = window.EXAMPOINT_BROWSER_CLIENT;
        data = {
          questions: cli.listPyqBankBrowser({ examName: exam, subject, statusFilter }),
          evidence: cli.analyzeEvidenceBrowser({ examName: exam, subject }),
        };
      } else {
        const resp = await fetch(
          `./api/pyq/bank?exam=${encodeURIComponent(exam)}&subject=${encodeURIComponent(subject)}&status=${encodeURIComponent(statusFilter)}`
        );
        data = await resp.json();
      }
      const ev = data.evidence || {};
      const qs = data.questions || [];
      if (el.pyqBankBadge) el.pyqBankBadge.textContent = String(ev.verifiedQuestionCount ?? qs.length);

      const freqsHtml = (ev.conceptFrequencies || []).length
        ? `<div style="margin-top:0.75rem;"><strong>Verified Concept Frequencies:</strong><div class="concept-list" style="margin-top:0.45rem;">${ev.conceptFrequencies
            .slice(0, 8)
            .map(
              (c) => `<div class="concept-item"><div class="concept-head"><strong>${escapeHtml(c.concept)}</strong><span class="freq-badge">${escapeHtml(c.totalVerifiedAppearances)} yr(s) · ${escapeHtml(c.frequencyPercent)}%</span></div><div class="small muted">Years: ${escapeHtml((c.yearsList || []).join(", "))} (${escapeHtml(c.calculationNote || "")})</div></div>`
            )
            .join("")}</div></div>`
        : "";

      el.pyqEvidenceSummary.innerHTML = `
        <div class="card-head" style="margin-bottom:0.5rem;">
          <div>
            <h2>Historical Evidence Status — ${escapeHtml(exam)} (${escapeHtml(subject)})</h2>
            <p class="muted">${escapeHtml(ev.status || "Insufficient historical data")} · ${escapeHtml(ev.verifiedQuestionCount || 0)} record(s) across ${escapeHtml(ev.verifiedPaperCount || 0)} paper(s) (${escapeHtml(ev.approvedVerifiedCount || 0)} Approved Verified · ${escapeHtml(ev.flaggedReviewCount || 0)} Flagged)</p>
          </div>
          <span class="pill">${ev.sufficientData ? "Evidence Ready" : "Insufficient Data"}</span>
        </div>
        <div class="info-box small"><strong>Calculation Method:</strong> ${escapeHtml(ev.calculationMethod || "Only verified appearances in uploaded historical papers are counted.")}</div>
        ${freqsHtml}
      `;

      el.pyqQuestionList.innerHTML = qs.length
        ? qs
            .slice(0, 80)
            .map((q) => {
              const vst = q.verificationStatus || "pending_review";
              const badgeCls = vst === "verified" ? "verified" : vst === "flagged_uncertain" ? "failed" : "manual";
              return `
              <div class="concept-item" data-pyqid="${escapeHtml(q.id)}">
                <div class="concept-head">
                  <strong>${q.originalQNo ? `${escapeHtml(q.originalQNo)} · ` : ""}${escapeHtml(q.chapter || "General")} ${q.topic ? `· ${escapeHtml(q.topic)}` : ""}</strong>
                  <div style="display:flex; gap:0.35rem; flex-wrap:wrap; align-items:center;">
                    <span class="q-verify-pill ${badgeCls}">${escapeHtml(vst)}</span>
                    <span class="freq-badge">${escapeHtml(q.examYear || "Year Unspecified")} ${q.paperSetCode ? `· ${escapeHtml(q.paperSetCode)}` : ""} · ${escapeHtml(q.marks || 1)}M</span>
                  </div>
                </div>
                <div style="font-size:0.9rem; margin:0.35rem 0; white-space:pre-line;">${escapeHtml(q.questionText)}</div>
                <div class="small muted">Source: ${escapeHtml(q.sourcePdf || "Upload")} (${escapeHtml(q.pageRef || "Ref N/A")}) · Kind: ${escapeHtml(q.repetitionKind || "Exact historical PYQ")} · Conf: ${escapeHtml(q.extractionConfidence ?? 1.0)} · Lang: ${escapeHtml(q.languageAudit || "english_only")} ${q.verifiedAnswer ? `· Ans: ${escapeHtml(q.verifiedAnswer)}` : ""}</div>
                ${q.reviewReason ? `<div class="small" style="color:#f59e0b; margin-top:0.25rem;">Flag Reason: ${escapeHtml(q.reviewReason)}</div>` : ""}
                <div class="no-print" style="display:flex; gap:0.4rem; margin-top:0.45rem;">
                  <button type="button" class="btn btn-secondary pyq-action-btn" data-qid="${escapeHtml(q.id)}" data-status="verified" style="padding:0.28rem 0.6rem; font-size:0.78rem;">Approve Verified</button>
                  <button type="button" class="btn btn-ghost pyq-action-btn" data-qid="${escapeHtml(q.id)}" data-status="flagged_uncertain" style="padding:0.28rem 0.6rem; font-size:0.78rem;">Flag Review</button>
                  <button type="button" class="btn btn-ghost pyq-action-btn" data-qid="${escapeHtml(q.id)}" data-status="rejected" style="padding:0.28rem 0.6rem; font-size:0.78rem;">Reject</button>
                </div>
              </div>`;
            })
            .join("")
        : `<p class="muted">No historical questions matching filter for ${escapeHtml(exam)} (${escapeHtml(subject)}). Upload a bilingual/English past-paper PDF or paste text above and test extract side-by-side.</p>`;

      el.pyqQuestionList.querySelectorAll(".pyq-action-btn").forEach((btn) => {
        btn.addEventListener("click", () => verifyPyqRecord(Number(btn.dataset.qid), btn.dataset.status));
      });
    } catch (err) {
      el.pyqEvidenceSummary.innerHTML = `<p class="muted">Could not load PYQ bank: ${escapeHtml(err.message)}</p>`;
    }
  }

  async function verifyPyqRecord(qid, nextStatus) {
    try {
      let data;
      if (state.staticHostMode) {
        data = window.EXAMPOINT_BROWSER_CLIENT.updatePyqRecordBrowser(qid, nextStatus);
        if (!data) throw new Error(`PYQ Record #${qid} not found.`);
      } else {
        const resp = await fetch("./api/pyq/verify-record", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ questionId: qid, verificationStatus: nextStatus }),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      await loadPyqBank();
      showBanner(`PYQ Record #${qid} updated to '${data.question?.verificationStatus}'.`, "success");
    } catch (err) {
      showBanner(`Record update failed: ${err.message}`, "error");
    }
  }

  function renderPyqStagingPreview(preview) {
    _stagedPyqPreview = preview;
    if (!el.pyqStagingCard || !el.pyqStagingBody) return;
    if (!preview) {
      el.pyqStagingCard.classList.add("hidden");
      el.pyqStagingBody.innerHTML = "";
      return;
    }
    el.pyqStagingCard.classList.remove("hidden");
    if (el.pyqStagingStats) {
      el.pyqStagingStats.textContent = `Source: ${preview.sourcePdf} · Tested ${preview.testedPageCount}/${preview.totalPages} page(s) · Extracted ${preview.extractedCount} English-only Q(s) · Hindi segments excluded: ${preview.hindiSegmentsExcluded} · Remaining Devanagari alerts: ${preview.devanagariRemainingCount} · Flagged for manual review: ${preview.flaggedCount}`;
    }
    const pagesHtml = (preview.previewPages || [])
      .map((pg) => {
        const qsHtml = (pg.extractedQuestions || [])
          .map(
            (q, idx) => `
              <div class="concept-item" style="margin-bottom:0.45rem;">
                <div class="concept-head">
                  <strong>${escapeHtml(q.originalQNo || `Item ${idx + 1}`)} · ${escapeHtml(q.questionType || "Subjective")} (${escapeHtml(q.marks || 1)}M)</strong>
                  <span class="q-verify-pill ${q.needsManualReview ? "failed" : "verified"}">${q.needsManualReview ? "Flagged Manual Review" : `Clean English-Only (${q.extractionConfidence ?? 0.9})`}</span>
                </div>
                <div class="small" style="white-space:pre-line; margin:0.25rem 0;">${escapeHtml(q.questionText)}</div>
                ${(q.options || []).length ? `<div class="small muted">Options: ${escapeHtml(q.options.join(" | "))}</div>` : ""}
                ${q.reviewReason ? `<div class="small" style="color:#f59e0b;">Note: ${escapeHtml(q.reviewReason)}</div>` : ""}
              </div>`
          )
          .join("");
        return `
          <div class="two-col" style="margin-bottom:0.85rem; align-items:start;">
            <div class="info-box small" style="white-space:pre-wrap; max-height:320px; overflow:auto;">
              <strong>Original Page ${escapeHtml(pg.pageNumber)} (${escapeHtml(pg.pageRef)}) ${pg.hasDevanagariOnOriginalPage ? "· Bilingual Hindi+English Detected" : ""}</strong>\n${escapeHtml(pg.originalExcerpt || "")}
            </div>
            <div>
              <div class="small muted" style="margin-bottom:0.35rem;"><strong>Extracted English-Only Questions (${(pg.extractedQuestions || []).length})</strong></div>
              ${qsHtml || '<p class="muted small">No questions extracted on this page.</p>'}
            </div>
          </div>`;
      })
      .join("");
    el.pyqStagingBody.innerHTML = pagesHtml;
  }

  async function readSelectedPyqPayload() {
    const file = el.pyqFileInput?.files?.[0];
    const plainText = el.pyqPasteInput?.value?.trim() || "";
    let fileBase64 = "";
    let mimeType = "";
    if (file) {
      mimeType = file.type || "";
      fileBase64 = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || ""));
        reader.onerror = reject;
        reader.readAsDataURL(file);
      });
    }
    return {
      filename: file ? file.name : "Pasted_PYQ_Excerpt.txt",
      fileBase64,
      mimeType,
      plainText,
      board: getEffectiveExamName(),
      examName: getEffectiveExamName(),
      subject: getEffectiveSubjectName(),
      academicSession: el.appearingYearSelect?.value || "",
      examYear: el.pyqYearInput?.value ? Number(el.pyqYearInput.value) : null,
      paperSetCode: el.pyqSetInput?.value?.trim() || "",
      pageNumbers: el.pyqPagesInput?.value?.trim() || "",
      model: el.modelSelect.value,
      apiKey: getSavedApiKey(),
    };
  }

  async function previewBilingualPyq() {
    const file = el.pyqFileInput?.files?.[0];
    const plainText = el.pyqPasteInput?.value?.trim() || "";
    if (!file && !plainText) {
      showBanner("Select a PDF/image file or paste a bilingual/English paper excerpt to preview.", "error");
      return;
    }
    if (state.staticHostMode && !hasLiveKey()) {
      openApiModal();
      showBanner("Add your Google Gemini API key in API Settings to extract PDF/image PYQs in browser mode.", "error");
      return;
    }
    el.pyqPreviewBtn.disabled = true;
    showBanner("Running Bilingual English-Only extraction preview (original document unchanged)...", "info");
    try {
      const payload = await readSelectedPyqPayload();
      let data;
      if (state.staticHostMode) {
        data = await window.EXAMPOINT_BROWSER_CLIENT.previewBilingualExtractionBrowser(payload);
      } else {
        const resp = await fetch("./api/pyq/preview-extract", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      renderPyqStagingPreview(data.preview);
      showBanner(
        `Preview ready: ${data.preview.extractedCount} English-only Q(s) extracted (${data.preview.flaggedCount} flagged, ${data.preview.devanagariRemainingCount} with remaining Devanagari). Inspect side-by-side and click 'Approve & Save Clean Questions'.`,
        data.preview.devanagariRemainingCount ? "info" : "success"
      );
    } catch (err) {
      showBanner(`Preview extraction failed: ${err.message}`, "error");
    } finally {
      el.pyqPreviewBtn.disabled = false;
    }
  }

  async function commitStagedPyqs() {
    if (!_stagedPyqPreview?.questions?.length) return;
    el.pyqCommitBtn.disabled = true;
    try {
      const commitPayload = {
        questions: _stagedPyqPreview.questions,
        filename: _stagedPyqPreview.sourcePdf,
        board: getEffectiveExamName(),
        examName: getEffectiveExamName(),
        subject: getEffectiveSubjectName(),
        academicSession: el.appearingYearSelect?.value || "",
        examYear: el.pyqYearInput?.value ? Number(el.pyqYearInput.value) : null,
        paperSetCode: el.pyqSetInput?.value?.trim() || "",
        totalPages: _stagedPyqPreview.totalPages || 1,
        ocrUsed: Boolean(_stagedPyqPreview.ocrUsed),
        approveClean: true,
      };
      let data;
      if (state.staticHostMode) {
        data = window.EXAMPOINT_BROWSER_CLIENT.commitReviewedQuestionsBrowser(commitPayload);
      } else {
        const resp = await fetch("./api/pyq/commit-batch", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(commitPayload),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      const c = data.commit || {};
      renderPyqStagingPreview(null);
      if (el.pyqFileInput) el.pyqFileInput.value = "";
      if (el.pyqPasteInput) el.pyqPasteInput.value = "";
      await loadPyqBank();
      showBanner(
        `Committed ${c.inserted || 0} PYQ(s) to Verified Bank (${c.duplicatesOrVariationsLinked || 0} duplicates/variations linked, ${c.flaggedForReview || 0} quarantined for review).`,
        "success"
      );
    } catch (err) {
      showBanner(`Commit failed: ${err.message}`, "error");
    } finally {
      el.pyqCommitBtn.disabled = false;
    }
  }

  let _latestResearchReport = null;
  let _latestResearchMarkdown = "";

  async function loadResearchReport() {
    if (!el.researchReportBody) return;
    const exam = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const appearingYear = el.appearingYearSelect.value;
    const years = Number(el.yearsSelect.value || 15);
    try {
      let data;
      if (state.staticHostMode) {
        data = window.EXAMPOINT_BROWSER_CLIENT.generateResearchReportBrowser({
          exam,
          subject,
          appearingYear,
          years,
          papers: state.papers,
        });
      } else {
        const resp = await fetch("./api/research-report", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            exam,
            subject,
            appearingYear,
            years,
            papers: state.papers,
            analysisContext: state.currentAnalysis,
          }),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      _latestResearchReport = data.report;
      _latestResearchMarkdown = data.markdown || "";
      const rep = data.report;
      const qa = rep.qaSummary || {};

      const sectionsHtml = (rep.sections || [])
        .map(
          (s) => `
          <div class="concept-item" style="margin-bottom:0.6rem;">
            <div class="concept-head"><strong>${escapeHtml(s.number)}. ${escapeHtml(s.title)}</strong></div>
            ${s.content ? `<div class="small" style="margin-top:0.25rem; line-height:1.55;">${escapeHtml(s.content)}</div>` : ""}
            ${(s.items || []).length ? `<ul class="small" style="margin:0.35rem 0 0 1.2rem;">${s.items.map((it) => `<li>${escapeHtml(it)}</li>`).join("")}</ul>` : ""}
          </div>`
        )
        .join("");

      const qaPapersHtml = (qa.papers || [])
        .map(
          (p) => `
          <div class="qa-metric-box" style="padding:0.6rem;">
            <strong>${escapeHtml(p.setLabel)} · ${escapeHtml(p.mode)}</strong>
            <div>Score: <strong>${escapeHtml(p.score)} / 100</strong> (${escapeHtml(p.statusLabel)})</div>
            <div class="small muted">Solver-Verified: ${escapeHtml(p.verificationStats?.independentlyVerified ?? 0)} | Academic Review: ${escapeHtml(p.verificationStats?.manualReviewNeeded ?? 0)} | Critical: ${escapeHtml((p.criticalErrors || []).length)}</div>
          </div>`
        )
        .join("");

      el.researchReportBody.innerHTML = `
        <div class="paper-header">
          <div class="practice-disclaimer-bar">${escapeHtml(rep.institution || "Exampoint AI Research Studio")}</div>
          <h1>${escapeHtml(rep.reportTitle)}</h1>
          <div class="paper-meta-row">
            <span><strong>Documented Historical Papers:</strong> ${escapeHtml(rep.evidenceSummary?.verifiedPaperCount ?? 0)}</span>
            <span><strong>Verified Questions:</strong> ${escapeHtml(rep.evidenceSummary?.verifiedQuestionCount ?? 0)}</span>
            <span><strong>Generated Sample Sets:</strong> ${escapeHtml(qa.paperCount ?? 0)}</span>
            <span><strong>Bundle Avg QA Score:</strong> ${escapeHtml(qa.averageQualityScore ?? 0)} / 100</span>
          </div>
        </div>
        ${qaPapersHtml ? `<div style="margin:0.85rem 0;"><h3>Deliverable 6: Sample-Paper Bundle Quality-Assurance Summary</h3><div class="qa-bars-grid">${qaPapersHtml}</div></div>` : ""}
        <div>${sectionsHtml}</div>
      `;
    } catch (err) {
      el.researchReportBody.innerHTML = `<p class="muted">Could not generate Research Report: ${escapeHtml(err.message)}</p>`;
    }
  }

  async function handlePyqIngest() {
    const file = el.pyqFileInput?.files?.[0];
    const plainText = el.pyqPasteInput?.value?.trim() || "";
    if (!file && !plainText) {
      showBanner("Select a PDF/image file or paste raw past-paper questions first.", "error");
      return;
    }
    if (state.staticHostMode && !hasLiveKey()) {
      openApiModal();
      showBanner("Add your Google Gemini API key in API Settings to extract PDF/image PYQs in browser mode.", "error");
      return;
    }
    el.pyqIngestBtn.disabled = true;
    showBanner(`Extracting (English-only) & deduplicating PYQs from ${file ? file.name : "pasted text"}...`, "info");
    try {
      const payload = await readSelectedPyqPayload();
      let ing;
      if (state.staticHostMode) {
        const prev = await window.EXAMPOINT_BROWSER_CLIENT.previewBilingualExtractionBrowser(payload);
        const committed = window.EXAMPOINT_BROWSER_CLIENT.commitReviewedQuestionsBrowser({
          questions: prev.preview.questions,
          filename: prev.preview.sourcePdf,
          examName: payload.examName,
          subject: payload.subject,
          academicSession: payload.academicSession,
          examYear: payload.examYear,
          paperSetCode: payload.paperSetCode,
          totalPages: prev.preview.totalPages,
          ocrUsed: prev.preview.ocrUsed,
          approveClean: false,
        });
        ing = { ...committed.commit, ocrUsed: prev.preview.ocrUsed };
      } else {
        const resp = await fetch("./api/pyq/ingest", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
        ing = data.ingest || {};
      }
      if (el.pyqFileInput) el.pyqFileInput.value = "";
      if (el.pyqPasteInput) el.pyqPasteInput.value = "";
      await loadPyqBank();
      showBanner(
        `Ingested ${ing.inserted || 0} PYQ(s) into queue (${ing.duplicatesOrVariationsLinked || 0} duplicates linked, ${ing.flaggedForReview || 0} flagged${ing.ocrUsed ? ", OCR used" : ""}).`,
        "success"
      );
    } catch (err) {
      showBanner(`PYQ ingestion failed: ${err.message}`, "error");
    } finally {
      el.pyqIngestBtn.disabled = false;
    }
  }

  async function recalculateEditedQuestionKey() {
    const paper = getActivePaper();
    const q = findQuestionInPaper(paper, _editingQNum);
    if (!paper || !q) return;
    if (state.staticHostMode && !hasLiveKey()) {
      openApiModal();
      showBanner("Add your Gemini API key in API Settings to recalculate & verify answers in browser mode.", "error");
      return;
    }
    q.questionText = el.editQText.value.trim();
    q.options = el.editQOptions.value.split("\n").map((s) => s.trim()).filter(Boolean);
    q.correctAnswer = el.editQAnswer.value.trim();
    q.stepByStepSolution = el.editQSolution.value.trim();
    el.recalcEditQBtn.disabled = true;
    try {
      let data;
      if (state.staticHostMode) {
        data = await window.EXAMPOINT_BROWSER_CLIENT.verifySingleQuestionBrowser({
          paper,
          questionNumber: _editingQNum,
          model: el.modelSelect.value,
          apiKey: getSavedApiKey(),
        });
      } else {
        const resp = await fetch("./api/paper/verify-question", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            paper,
            questionNumber: _editingQNum,
            model: el.modelSelect.value,
            apiKey: getSavedApiKey(),
          }),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      state.papers[state.activePaperIndex] = data.paper;
      const updatedQ = findQuestionInPaper(data.paper, _editingQNum);
      if (updatedQ) {
        el.editQAnswer.value = updatedQ.correctAnswer || "";
        el.editQSolution.value = updatedQ.stepByStepSolution || "";
      }
      renderPaper();
      const method = data.recomputeInfo?.verified ? data.recomputeInfo.method : (data.recomputeInfo?.method || "T=0 Audit");
      showBanner(`Q${_editingQNum} answer key recalculated & verified (${method}; score ${data.qualityReport?.score ?? "?"}/100).`, "success");
    } catch (err) {
      showBanner(`Answer recalculation failed: ${err.message}`, "error");
    } finally {
      el.recalcEditQBtn.disabled = false;
    }
  }

  async function regenerateSection(secIdx) {
    const paper = getActivePaper();
    const sec = (paper?.sections || [])[secIdx];
    if (!paper || !sec) return;
    if (!hasLiveKey()) {
      openApiModal();
      return;
    }
    const instruction = window.prompt(
      `Regenerate ${sec.sectionName}: enter optional focus (e.g. 'more application numericals') or keep default:`,
      "Regenerate this section with fresh, distinct, high-yield board-standard questions."
    );
    if (instruction === null) return;
    showBanner(`Regenerating ${sec.sectionName} (${(sec.questions || []).length} questions) + QA audit...`, "info");
    try {
      let data;
      if (state.staticHostMode) {
        data = await window.EXAMPOINT_BROWSER_CLIENT.regenerateSectionBrowser({
          paper,
          sectionIndex: secIdx,
          instruction,
          model: el.modelSelect.value,
          apiKey: getSavedApiKey(),
        });
      } else {
        const resp = await fetch("./api/paper/regenerate-section", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            paper,
            sectionIndex: secIdx,
            instruction,
            model: el.modelSelect.value,
            apiKey: getSavedApiKey(),
          }),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      state.papers[state.activePaperIndex] = data.paper;
      renderPaper();
      showBanner(`${sec.sectionName} regenerated & QA updated (${data.qualityReport?.score ?? "?"}/100).`, "success");
    } catch (err) {
      showBanner(`Failed to regenerate section: ${err.message}`, "error");
    }
  }

  function updateQuizScore() {
    const paper = getActivePaper();
    if (!paper || !el.practiceModeToggle.checked) {
      el.quizScorePill.classList.add("hidden");
      return;
    }

    const answers = getActiveQuizAnswers();
    let totalMcqMarks = 0;
    let earnedMarks = 0;
    let answered = 0;

    for (const sec of paper.sections || []) {
      for (const q of sec.questions || []) {
        if ((q.options || []).length > 0) {
          const marks = Number(q.marks ?? 4);
          const neg = Number(q.negativeMarks ?? 0);
          totalMcqMarks += marks;
          const chosen = answers[`q_${q.number}`];
          if (chosen !== undefined) {
            answered += 1;
            const correct = chosen.trim().toLowerCase() === String(q.correctAnswer || "").trim().toLowerCase();
            earnedMarks += correct ? marks : -neg;
          }
        }
      }
    }

    if (totalMcqMarks > 0) {
      el.quizScorePill.textContent = `MCQ Score: ${earnedMarks} / ${totalMcqMarks} (${answered} answered)`;
      el.quizScorePill.classList.remove("hidden");
    } else {
      el.quizScorePill.classList.add("hidden");
    }
  }

  // History persistence
  function loadHistory() {
    try {
      state.history = JSON.parse(localStorage.getItem(STORAGE_KEY_HISTORY) || "[]");
    } catch (_) {
      state.history = [];
    }
    renderHistory();
  }

  function saveToHistory(entry) {
    state.history.unshift({
      id: `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
      createdAt: new Date().toLocaleString(),
      ...entry,
    });
    state.history = state.history.slice(0, 20);
    localStorage.setItem(STORAGE_KEY_HISTORY, JSON.stringify(state.history));
    renderHistory();
  }

  function renderHistory() {
    el.historyBadge.textContent = String(state.history.length);
    if (!state.history.length) {
      el.historyList.innerHTML = `<p class="muted">No saved live analyses or sample papers yet. Run an analysis or generate a paper to save it here automatically.</p>`;
      return;
    }

    el.historyList.innerHTML = state.history
      .map(
        (item) => `
          <div class="history-item">
            <div style="display:flex; justify-content:space-between; gap:0.5rem;">
              <strong>${escapeHtml(item.exam)} — ${escapeHtml(item.subject)}</strong>
              <span class="pill">${escapeHtml(item.kind === "paper" ? `${(item.papers || []).length || 1} Sample Paper(s)` : "10-Yr Analysis")}</span>
            </div>
            <div class="small muted">${escapeHtml(item.createdAt)} · ${escapeHtml(item.model || "")}</div>
            <div style="display:flex; gap:0.5rem; margin-top:0.25rem;">
              <button type="button" class="btn btn-secondary load-history-btn" data-id="${escapeHtml(item.id)}" style="padding:0.4rem 0.75rem; font-size:0.82rem;">Open</button>
              <button type="button" class="btn btn-ghost delete-history-btn" data-id="${escapeHtml(item.id)}" style="padding:0.4rem 0.75rem; font-size:0.82rem;">Delete</button>
            </div>
          </div>
        `
      )
      .join("");

    el.historyList.querySelectorAll(".load-history-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const found = state.history.find((h) => h.id === btn.dataset.id);
        if (!found) return;
        state.currentMode = "live";
        state.currentSyllabus = found.syllabus || null;
        renderSyllabus();
        if (found.analysis) {
          state.currentAnalysis = found.analysis;
          state.currentGrounding = found.grounding || null;
          renderAnalysis();
        }
        if (found.papers && found.papers.length) {
          state.papers = found.papers;
          state.activePaperIndex = 0;
          state.quizAnswers = {};
          renderPaper();
        } else if (found.paper) {
          state.papers = [found.paper];
          state.activePaperIndex = 0;
          state.quizAnswers = {};
          renderPaper();
        }
        switchTab(found.kind === "paper" ? "paper" : "analysis");
      });
    });

    el.historyList.querySelectorAll(".delete-history-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.history = state.history.filter((h) => h.id !== btn.dataset.id);
        localStorage.setItem(STORAGE_KEY_HISTORY, JSON.stringify(state.history));
        renderHistory();
      });
    });
  }

  function renderSyllabus() {
    const syl = state.currentSyllabus;
    if (!syl) {
      el.syllabusCard.classList.add("hidden");
      el.paperSyllabusStrip.classList.add("hidden");
      return;
    }

    el.syllabusCard.classList.remove("hidden");
    el.syllabusCardTitle.textContent = syl.syllabusTitle || `Official Syllabus — ${syl.exam} (${syl.subject})`;
    el.syllabusCardSubtitle.textContent = syl.effectiveBoardNotice || "Prescribed units and deleted topics";
    el.syllabusYearPill.textContent = syl.appearingYear || el.appearingYearSelect.value;

    const unitsHtml = (syl.includedUnits || [])
      .map((u) => {
        const chHtml = (u.chapters || [])
          .map(
            (c) =>
              `<div class="small" style="margin-top:0.25rem;"><strong>${escapeHtml(c.chapter)}:</strong> ${escapeHtml((c.includedTopics || []).join(", "))}</div>`
          )
          .join("");
        return `
          <div class="chapter-item" style="margin-bottom:0.55rem;">
            <div class="chapter-top">
              <span class="chapter-title">${escapeHtml(u.unit)}</span>
              <span class="pill">${escapeHtml(u.marksWeightage || "Prescribed")}</span>
            </div>
            ${chHtml}
          </div>
        `;
      })
      .join("");

    const deleted = syl.deletedOrExcludedTopics || [];
    const deletedHtml = deleted.length
      ? `<div class="info-box small" style="margin-top:0.6rem;"><strong>Excluded / Deleted for ${escapeHtml(syl.appearingYear || "")} (Filtered out of Sample Papers):</strong> ${escapeHtml(deleted.join(" · "))}</div>`
      : `<div class="small muted" style="margin-top:0.5rem;">No deleted topics flagged for this academic year.</div>`;

    el.syllabusBody.innerHTML = `${unitsHtml}${deletedHtml}`;

    el.paperSyllabusStrip.classList.remove("hidden");
    el.paperSyllabusStrip.innerHTML = `
      <strong>Syllabus Locked (${escapeHtml(syl.appearingYear || "")}):</strong> ${escapeHtml(syl.syllabusTitle || `${syl.exam} ${syl.subject}`)}
      ${deleted.length ? `<div class="small muted" style="margin-top:0.25rem;">Excluded topics omitted from all 5 papers: ${escapeHtml(deleted.slice(0, 5).join(", "))}</div>` : ""}
    `;
  }

  // Live API Calls
  async function runFetchSyllabus() {
    hideBanner();
    if (!hasLiveKey()) {
      openApiModal();
      showBanner("Add your Google Gemini API key to fetch the official syllabus for your appearing year.", "error");
      return;
    }

    const exam = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const appearingYear = el.appearingYearSelect.value;
    const model = el.modelSelect.value;

    switchTab("analysis");
    el.loadingTitle.textContent = `Fetching ${appearingYear} syllabus for ${exam} (${subject})...`;
    el.loadingSubtitle.textContent = `Retrieving prescribed chapters and deleted/excluded topics via ${model}.`;
    el.analysisLoading.classList.remove("hidden");
    el.fetchSyllabusBtn.disabled = true;

    try {
      let json;
      if (state.staticHostMode) {
        json = await window.EXAMPOINT_BROWSER_CLIENT.fetchSyllabusBrowser({
          exam,
          subject,
          appearingYear,
          model,
          apiKey: getSavedApiKey(),
        });
      } else {
        const resp = await fetch("./api/syllabus", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            exam,
            subject,
            appearingYear,
            model,
            apiKey: getSavedApiKey(),
          }),
        });
        json = await resp.json();
        if (!resp.ok) {
          throw new Error(json.error || `HTTP ${resp.status}`);
        }
      }

      state.currentSyllabus = json.syllabus;
      if (json.grounding) {
        state.currentGrounding = json.grounding;
        renderSources(state.currentGrounding);
      }
      renderSyllabus();
      showBanner(`Fetched ${appearingYear} syllabus for ${exam} (${subject}). Sample papers will strictly follow this syllabus.`, "success");
    } catch (err) {
      showBanner(`Syllabus fetch failed: ${err.message}`, "error");
    } finally {
      el.analysisLoading.classList.add("hidden");
      el.fetchSyllabusBtn.disabled = false;
    }
  }

  async function runAnalysis() {
    hideBanner();
    if (!hasLiveKey()) {
      openApiModal();
      showBanner("Add your Google Gemini API key to fetch real-time 10-year papers across the internet.", "error");
      return;
    }

    const exam = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const years = Number(el.yearsSelect.value || 15);
    const appearingYear = el.appearingYearSelect.value;
    const model = el.modelSelect.value;
    const customFocus = el.customFocusInput.value.trim();

    switchTab("analysis");
    el.loadingTitle.textContent = `Searching ${years}-year papers & ${appearingYear} syllabus for ${exam} (${subject})...`;
    el.loadingSubtitle.textContent = `Running analysis with ${model}. This typically takes 12–30 seconds.`;
    el.analysisLoading.classList.remove("hidden");
    const stopClock = startElapsedClock(el.analysisElapsedBadge);
    el.analyzeBtn.disabled = true;

    try {
      let json;
      if (state.staticHostMode) {
        json = await window.EXAMPOINT_BROWSER_CLIENT.analyzePyqsBrowser({
          exam,
          subject,
          years,
          appearingYear,
          syllabusContext: state.currentSyllabus,
          customFocus,
          model,
          apiKey: getSavedApiKey(),
        });
      } else {
        const resp = await fetch("./api/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            exam,
            subject,
            years,
            appearingYear,
            syllabusContext: state.currentSyllabus,
            customFocus,
            model,
            apiKey: getSavedApiKey(),
          }),
        });
        json = await resp.json();
        if (!resp.ok) {
          throw new Error(json.error || `HTTP ${resp.status}`);
        }
      }

      state.currentMode = "live";
      state.currentAnalysis = json.analysis;
      state.currentGrounding = json.grounding;
      renderAnalysis();

      saveToHistory({
        kind: "analysis",
        exam,
        subject,
        model: json.grounding?.effectiveModel || json.model,
        analysis: json.analysis,
        syllabus: state.currentSyllabus,
        grounding: json.grounding,
      });

      showBanner(
        `Live ${years}-year analysis complete for ${exam} (${subject}, ${appearingYear}) using ${json.grounding?.effectiveModel || json.model}.`,
        "success"
      );
    } catch (err) {
      showBanner(`Analysis failed: ${err.message}`, "error");
    } finally {
      stopClock();
      el.analysisLoading.classList.add("hidden");
      el.analyzeBtn.disabled = false;
    }
  }

  function startElapsedClock(badgeEl) {
    if (!badgeEl) return () => {};
    const startedAt = Date.now();
    const renderTick = () => {
      const totalSec = Math.max(0, Math.floor((Date.now() - startedAt) / 1000));
      const mm = String(Math.floor(totalSec / 60)).padStart(2, "0");
      const ss = String(totalSec % 60).padStart(2, "0");
      badgeEl.textContent = `${mm}:${ss}`;
    };
    renderTick();
    const id = setInterval(renderTick, 1000);
    return () => clearInterval(id);
  }

  async function runGeneratePaper(opts = {}) {
    const appendNextOnly = Boolean(opts && opts.appendNextOnly);
    hideBanner();
    if (!hasLiveKey()) {
      openApiModal();
      showBanner("Add your Google Gemini API key to generate custom AI-predicted sample papers.", "error");
      return;
    }

    const exam = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const years = Number(el.yearsSelect.value || 15);
    const appearingYear = el.appearingYearSelect.value;
    const model = el.modelSelect.value;
    const paperMode = el.paperModeSelect.value;
    const difficulty = el.difficultySelect.value;
    const generatedPapers = appendNextOnly ? [...state.papers] : [];
    const chosenSetIndices = appendNextOnly
      ? [Number.isInteger(opts.nextSetIndex) ? opts.nextSetIndex : generatedPapers.length]
      : [...(state.selectedSetIndices.length ? state.selectedSetIndices : [0])];
    const paperCount = appendNextOnly ? generatedPapers.length + 1 : chosenSetIndices.length;
    const questionCountRaw = el.questionsPerPaperSelect.value || "board-standard";
    const maxMcqsRaw = el.maxMcqSelect.value ?? "board-standard";
    const qDesc = questionCountRaw === "board-standard" ? "official board-standard questions & sections" : `${questionCountRaw} questions each`;

    switchTab("paper");
    el.paperLoadingTitle.textContent = `Fetching ${appearingYear} syllabus & preparing ${appendNextOnly ? "next sample paper" : `${paperCount} selected sample paper${paperCount > 1 ? "s" : ""}`}...`;
    el.paperLoadingSubtitle.textContent = `Grounded in authentic ${years}-year PYQs (${2026 - years + 1}–2026), generating one-by-one (${qDesc}) with T=0 re-solve + adversarial critic.`;
    if (el.paperStageBadge) el.paperStageBadge.textContent = "Starting";
    el.paperLoading.classList.remove("hidden");
    const stopClock = startElapsedClock(el.paperElapsedBadge);
    el.generatePaperBtn.disabled = true;
    el.quickGenerateBtn.disabled = true;

    try {
      let syllabusCtx = state.currentSyllabus;
      const baseReq = {
        exam,
        subject,
        years,
        appearingYear,
        paperMode,
        difficulty,
        questionCount: questionCountRaw === "board-standard" ? "board-standard" : Number(questionCountRaw),
        maxMcqs: maxMcqsRaw === "board-standard" ? "board-standard" : Number(maxMcqsRaw),
        model,
        analysisContext: state.currentAnalysis,
        apiKey: getSavedApiKey(),
      };

      if (!syllabusCtx || !syllabusCtx.includedUnits) {
        el.paperLoadingTitle.textContent = `Fetching ${appearingYear} syllabus & preparing sequential Set 1 of ${paperCount}...`;
        el.paperLoadingSubtitle.textContent = `Generating & verifying one by one (${qDesc}, T=0 re-solve + adversarial critic) so every set is 100% accurate.`;
        if (state.staticHostMode) {
          const sylRes = await window.EXAMPOINT_BROWSER_CLIENT.fetchSyllabusBrowser(baseReq);
          syllabusCtx = sylRes.syllabus;
        } else {
          const sResp = await fetch("./api/syllabus", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(baseReq),
          });
          const sJson = await sResp.json();
          if (!sResp.ok) throw new Error(sJson.error || `HTTP ${sResp.status}`);
          syllabusCtx = sJson.syllabus;
        }
        if (syllabusCtx) {
          state.currentSyllabus = syllabusCtx;
          renderSyllabus();
        }
      }

      let lastModel = model;
      let mergedGrounding = state.currentGrounding || { searchQueries: [], webSources: [] };
      const avoidQuestions = [];
      for (const existingPaper of generatedPapers) {
        for (const sec of existingPaper.sections || []) {
          for (const q of sec.questions || []) {
            if (q?.questionText) avoidQuestions.push(String(q.questionText).slice(0, 110));
          }
        }
      }

      for (let pos = 0; pos < chosenSetIndices.length; pos += 1) {
        const setIdx = chosenSetIndices[pos];
        const setLetter = String.fromCharCode(65 + (setIdx % 26));
        const setTypeName = SET_TYPE_NAMES[setIdx % SET_TYPE_NAMES.length] || `Set ${setLetter}`;
        const jobId = `job_${Date.now()}_${pos}`;
        const updateStageUi = (stage, detail) => {
          if (stage && el.paperStageBadge) el.paperStageBadge.textContent = stage;
          if (detail) {
            const prefix = generatedPapers.length > 0 ? `${generatedPapers.length} verified set(s) ready above · ` : "";
            el.paperLoadingSubtitle.textContent = `${prefix}${detail}`;
          }
        };
        el.paperLoadingTitle.textContent = `Generating & Auditing Sample Paper ${pos + 1} of ${chosenSetIndices.length} (Set ${setLetter}: ${setTypeName})...`;
        updateStageUi("Stage 2/4 · Drafting", `Preparing Set ${setLetter} (${setTypeName}) — ${qDesc}...`);

        const onePayload = {
          ...baseReq,
          paperCount: 1,
          setIndex: setIdx,
          totalPapers: paperCount,
          syllabusContext: syllabusCtx,
          avoidQuestions: avoidQuestions.slice(-45),
          jobId,
        };

        let oneJson;
        if (state.staticHostMode) {
          oneJson = await window.EXAMPOINT_BROWSER_CLIENT.generateSinglePaperBrowser({
            ...onePayload,
            onProgress: updateStageUi,
          });
        } else {
          const pollTimer = setInterval(async () => {
            try {
              const pr = await fetch(`./api/progress?id=${encodeURIComponent(jobId)}`);
              if (pr.ok) {
                const pj = await pr.json();
                if (pj?.stage || pj?.detail) updateStageUi(pj.stage, pj.detail);
              }
            } catch (_) {}
          }, 1200);
          try {
            const resp = await fetch("./api/generate-paper", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify(onePayload),
            });
            oneJson = await resp.json();
            if (!resp.ok) throw new Error(oneJson.error || `HTTP ${resp.status}`);
          } finally {
            clearInterval(pollTimer);
          }
        }

        const p = oneJson.paper;
        if (!p) throw new Error(`Set ${setLetter} returned empty paper.`);
        generatedPapers.push(p);
        for (const sec of p.sections || []) {
          for (const q of sec.questions || []) {
            if (q?.questionText) avoidQuestions.push(String(q.questionText).slice(0, 110));
          }
        }
        if (oneJson.grounding) {
          mergedGrounding = oneJson.grounding;
          state.currentGrounding = mergedGrounding;
          renderSources(mergedGrounding);
        }
        lastModel = oneJson.grounding?.effectiveModel || oneJson.model || lastModel;

        state.currentMode = "live";
        state.papers = [...generatedPapers];
        state.selectedDownloadIndices = new Set(state.papers.map((_, i) => i));
        if (pos === 0 || appendNextOnly) {
          state.activePaperIndex = appendNextOnly ? generatedPapers.length - 1 : 0;
          if (!appendNextOnly && pos === 0) state.quizAnswers = {};
        }
        renderPaper();
      }

      saveToHistory({
        kind: "paper",
        exam,
        subject,
        model: lastModel,
        analysis: state.currentAnalysis,
        syllabus: state.currentSyllabus,
        grounding: mergedGrounding,
        papers: state.papers,
      });

      const firstStats = state.papers[0]?.compositionStats;
      showBanner(
        `Generated & verified ${state.papers.length} official-standard sample paper${state.papers.length === 1 ? "" : "s"} one-by-one${firstStats ? ` (${firstStats.totalQuestions} Qs/paper)` : ""} for ${exam} (${subject}, ${appearingYear})!`,
        "success"
      );
    } catch (err) {
      showBanner(
        generatedPapers.length
          ? `Stopped after ${generatedPapers.length} verified set(s): ${err.message}`
          : `Sample paper generation failed: ${err.message}`,
        "error"
      );
    } finally {
      stopClock();
      el.paperLoading.classList.add("hidden");
      el.generatePaperBtn.disabled = false;
      el.quickGenerateBtn.disabled = false;
    }
  }

  // Pre-export 5-set Verification Gate & Export Helpers
  function allPapersAlreadyVerified(papersList) {
    if (!papersList || !papersList.length) return false;
    return papersList.every((p) => {
      const issues = window.EXAMPOINT_BROWSER_CLIENT?.findIntegrityIssuesBrowser
        ? window.EXAMPOINT_BROWSER_CLIENT.findIntegrityIssuesBrowser(p)
        : [];
      return Boolean(p?.auditMeta?.verified) && issues.length === 0;
    });
  }

  async function verifyPapersBundle(force = false) {
    if (!state.papers.length) return false;
    if (!force && allPapersAlreadyVerified(state.papers)) {
      return true;
    }
    if (!hasLiveKey()) {
      showBanner("Preview papers are unverified demo samples. Add a Gemini API key and generate live papers for full T=0 math verification.", "error");
      return false;
    }

    const model = el.modelSelect.value;
    const appearingYear = el.appearingYearSelect.value;
    el.paperLoadingTitle.textContent = `Auditing & verifying all ${state.papers.length} sample paper sets...`;
    el.paperLoadingSubtitle.textContent = `Re-solving every question, checking solvability, MCQ options, and answer keys across Sets A–E before export.`;
    el.paperLoading.classList.remove("hidden");
    el.verifyAllBtn.disabled = true;
    el.exportDocxBtn.disabled = true;
    el.exportSingleDocxBtn.disabled = true;

    try {
      let json;
      if (state.staticHostMode) {
        const verified = await window.EXAMPOINT_BROWSER_CLIENT.verifyPapersBundleBrowser({
          apiKey: getSavedApiKey(),
          model,
          papers: state.papers,
          appearingYear,
          force,
        });
        json = { papers: verified };
      } else {
        const resp = await fetch("./api/verify-papers", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            papers: state.papers,
            appearingYear,
            model,
            force,
            apiKey: getSavedApiKey(),
          }),
        });
        json = await resp.json();
        if (!resp.ok) throw new Error(json.error || `HTTP ${resp.status}`);
      }

      state.papers = json.papers || state.papers;
      renderPaper();
      const totalPatched = state.papers.reduce((acc, p) => acc + Number(p?.auditMeta?.patchedCount || 0), 0);
      const allOk = allPapersAlreadyVerified(state.papers);
      showBanner(
        allOk
          ? `All ${state.papers.length} sample paper sets passed independent solvability, option, and answer-key verification (${totalPatched} fixes applied)!`
          : `Audit completed across ${state.papers.length} sets (${totalPatched} fixes applied). Review any flagged set badge above.`,
        allOk ? "success" : "info"
      );
      return true;
    } catch (err) {
      showBanner(`Pre-export verification failed: ${err.message}`, "error");
      return false;
    } finally {
      el.paperLoading.classList.add("hidden");
      el.verifyAllBtn.disabled = false;
      el.exportDocxBtn.disabled = false;
      el.exportSingleDocxBtn.disabled = false;
    }
  }

  function downloadFile(filename, content, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  async function exportPaperDocx(onlyActive = false) {
    if (!state.papers.length) return;
    hideBanner();
    let targetPapers = onlyActive ? [getActivePaper()].filter(Boolean) : getSelectedBundlePapers();
    if (!targetPapers.length) return;
    if (state.currentMode === "live" && !allPapersAlreadyVerified(targetPapers)) {
      const ok = await verifyPapersBundle(false);
      if (!ok) return;
      targetPapers = onlyActive ? [getActivePaper()].filter(Boolean) : getSelectedBundlePapers();
    }

    el.exportDocxBtn.disabled = true;
    el.exportSingleDocxBtn.disabled = true;
    try {
      const includeSolutions = el.includeMarkingSchemeToggle?.checked ?? true;
      let blob;
      if (state.staticHostMode) {
        blob = window.EXAMPOINT_BROWSER_CLIENT.buildDocxBlobBrowser(targetPapers, includeSolutions);
      } else {
        const resp = await fetch("./api/export-docx", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            papers: targetPapers,
            includeSolutions,
          }),
        });
        if (!resp.ok) {
          const err = await resp.json().catch(() => ({}));
          throw new Error(err.error || `HTTP ${resp.status}`);
        }
        blob = await resp.blob();
      }
      const first = targetPapers[0];
      const safeSlug = `${first.exam}_${first.subject}`.toLowerCase().replace(/[^a-z0-9]+/g, "_");
      const setTag = onlyActive ? `_${(first.setLabel || "set").toLowerCase().replace(/[^a-z0-9]+/g, "_")}` : `_${targetPapers.length}_sets`;
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${safeSlug}${setTag}_board_sample_paper.docx`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      showBanner(`DOCX export failed: ${err.message}`, "error");
    } finally {
      el.exportDocxBtn.disabled = false;
      el.exportSingleDocxBtn.disabled = false;
    }
  }

  function runPdfForgeAnimation({ title, subtitle }) {
    if (!el.pdfCompileOverlay) return Promise.resolve();
    const steps = [el.pdfForgeStep1, el.pdfForgeStep2, el.pdfForgeStep3].filter(Boolean);
    const setStage = (pct, activeIdx) => {
      if (el.pdfForgeProgressBar) el.pdfForgeProgressBar.style.width = `${pct}%`;
      if (el.pdfForgePercent) el.pdfForgePercent.textContent = `${pct}%`;
      steps.forEach((stepEl, i) => {
        stepEl.classList.toggle("done", i < activeIdx);
        stepEl.classList.toggle("active", i === activeIdx);
      });
    };

    if (el.pdfForgeTitle) el.pdfForgeTitle.textContent = title;
    if (el.pdfForgeSubtitle) el.pdfForgeSubtitle.textContent = subtitle;
    setStage(12, 0);
    el.pdfCompileOverlay.classList.remove("hidden");

    return new Promise((resolve) => {
      const timers = [];
      let finished = false;
      const finish = () => {
        if (finished) return;
        finished = true;
        timers.forEach((t) => clearTimeout(t));
        if (el.pdfForgeSkipBtn) {
          el.pdfForgeSkipBtn.removeEventListener("click", finish);
        }
        el.pdfCompileOverlay.classList.add("hidden");
        resolve();
      };

      if (el.pdfForgeSkipBtn) {
        el.pdfForgeSkipBtn.addEventListener("click", finish, { once: true });
      }

      timers.push(setTimeout(() => setStage(46, 1), 450));
      timers.push(setTimeout(() => setStage(82, 2), 1050));
      timers.push(setTimeout(() => setStage(100, 3), 1550));
      timers.push(setTimeout(finish, 1850));
    });
  }

  async function printPapersPdf(printAll = false) {
    if (!state.papers.length) return;
    let targetPapers = printAll ? getSelectedBundlePapers() : [getActivePaper()].filter(Boolean);
    if (!targetPapers.length) return;
    if (state.currentMode === "live" && !allPapersAlreadyVerified(targetPapers)) {
      const ok = await verifyPapersBundle(false);
      if (!ok) return;
      targetPapers = printAll ? getSelectedBundlePapers() : [getActivePaper()].filter(Boolean);
      if (!allPapersAlreadyVerified(targetPapers)) {
        showBanner("Audit finished with flagged blockers shown above. Review or fix flagged items before exporting PDF.", "error");
        return;
      }
    }

    const first = targetPapers[0];
    const layoutMode = el.pdfLayoutMode?.value || "full";
    const layoutCls =
      layoutMode === "questions" ? "print-questions-only" :
      layoutMode === "key" ? "print-key-only" :
      layoutMode === "solutions" ? "print-solutions-only" : "";
    const forgeTitle = printAll
      ? `Forging ${targetPapers.length}-Set ${first?.exam || "Board"} PDF Bundle...`
      : `Forging ${first?.setLabel || "Active"} ${first?.subject || "Sample Paper"} PDF...`;
    const forgeSubtitle = `${first?.exam || ""} · ${first?.subject || ""} (${targetPapers.length} verified paper${targetPapers.length > 1 ? "s" : ""} · ${layoutMode} layout)`;

    const clearLayoutCls = () => {
      document.body.classList.remove("print-questions-only", "print-key-only", "print-solutions-only");
    };
    clearLayoutCls();
    if (layoutCls) document.body.classList.add(layoutCls);

    if (printAll) {
      if (window._printCleanupTimer) clearTimeout(window._printCleanupTimer);
      el.allPapersPrintSheet.innerHTML = targetPapers
        .map(
          (p, idx) =>
            `<article class="paper-sheet card print-paper-bundle-item">${buildPaperSheetHtml(p, {
              interactive: false,
              paperIndex: idx,
            })}</article>`
        )
        .join("");
      document.body.classList.add("printing-all");
      const cleanup = () => {
        if (window._printCleanupTimer) {
          clearTimeout(window._printCleanupTimer);
          window._printCleanupTimer = null;
        }
        document.body.classList.remove("printing-all");
        clearLayoutCls();
        el.allPapersPrintSheet.innerHTML = "";
        window.removeEventListener("afterprint", cleanup);
      };
      window.addEventListener("afterprint", cleanup);
      window._printCleanupTimer = setTimeout(cleanup, 180000);
      await runPdfForgeAnimation({ title: forgeTitle, subtitle: forgeSubtitle });
      window.print();
    } else {
      document.body.classList.remove("printing-all");
      el.allPapersPrintSheet.innerHTML = "";
      const cleanupSingle = () => {
        clearLayoutCls();
        window.removeEventListener("afterprint", cleanupSingle);
      };
      window.addEventListener("afterprint", cleanupSingle);
      await runPdfForgeAnimation({ title: forgeTitle, subtitle: forgeSubtitle });
      window.print();
    }
  }

  async function printSpecialReport(clsName, title, subtitle) {
    document.body.classList.remove("printing-analysis", "printing-pyq", "printing-research", "printing-all");
    document.body.classList.add(clsName);
    const cleanup = () => {
      document.body.classList.remove("printing-analysis", "printing-pyq", "printing-research");
      window.removeEventListener("afterprint", cleanup);
    };
    window.addEventListener("afterprint", cleanup);
    await runPdfForgeAnimation({ title, subtitle });
    window.print();
  }

  async function exportPaperMarkdown() {
    if (!state.papers.length) return;
    if (state.currentMode === "live" && !allPapersAlreadyVerified(state.papers)) {
      const ok = await verifyPapersBundle(false);
      if (!ok) return;
    }
    const first = state.papers[0];
    const includeSolutions = el.includeMarkingSchemeToggle?.checked ?? true;
    const lines = [];

    state.papers.forEach((rawP, idx) => {
      const p = window.EXAMPOINT_BROWSER_CLIENT?.normalizePaperMath
        ? window.EXAMPOINT_BROWSER_CLIENT.normalizePaperMath(structuredClone(rawP))
        : rawP;
      if (idx > 0) lines.push("\n---\n");
      lines.push(
        `# ${p.paperTitle || `${p.exam} Sample Paper ${idx + 1}`}`,
        `- **Exam:** ${p.exam} | **Subject:** ${p.subject} | **QP Code:** ${p.qpCode || p.setLabel || "SET-A"}`,
        `- **Time Allowed:** ${p.durationMinutes} mins | **Maximum Marks:** ${p.maxMarks}`,
        "",
        "## General Instructions",
        ...(p.generalInstructions || []).map((i) => `- ${i}`),
        ""
      );

      for (const sec of p.sections || []) {
        lines.push(`## ${sec.sectionName}`);
        if (sec.description) lines.push(`_${sec.description}_`, "");
        for (const q of sec.questions || []) {
          lines.push(`**Q${q.number}.** ${q.questionText} **[${q.marks} Mark${Number(q.marks) === 1 ? "" : "s"}]**`, "");
          if ((q.options || []).length) {
            q.options.forEach((opt, i) => lines.push(`- **(${String.fromCharCode(65 + i)})** ${opt}`));
            lines.push("");
          }
          if (q.orQuestion && q.orQuestion.questionText) {
            lines.push(`**OR**`, "", `${q.orQuestion.questionText} **[${q.marks} Mark${Number(q.marks) === 1 ? "" : "s"}]**`, "");
          }
        }
      }

      if (includeSolutions) {
        const mdHeading =
          p.sourceOrigin === "official_board_sqp"
            ? `Official Marking Scheme & Solutions (${p.qpCode || p.setLabel || "SET-A"})`
            : `SUGGESTED ANSWER KEY AND DETAILED SOLUTIONS (${p.qpCode || p.setLabel || "SET-A"})`;
        lines.push("", `## ${mdHeading}`, "");
        for (const sec of p.sections || []) {
          for (const q of sec.questions || []) {
            lines.push(`- **Q${q.number}:** ${q.correctAnswer} — ${q.stepByStepSolution}`);
            if (q.orQuestion && q.orQuestion.correctAnswer) {
              lines.push(`  - **OR:** ${q.orQuestion.correctAnswer} — ${q.orQuestion.stepByStepSolution}`);
            }
          }
        }
      }
    });

    const safeSlug = `${first.exam}_${first.subject}`.toLowerCase().replace(/[^a-z0-9]+/g, "_");
    downloadFile(`${safeSlug}_${state.papers.length}_board_sample_papers.md`, lines.join("\n"), "text/markdown;charset=utf-8");
  }

  async function exportPaperJson() {
    if (!state.papers.length) return;
    if (state.currentMode === "live" && !allPapersAlreadyVerified(state.papers)) {
      const ok = await verifyPapersBundle(false);
      if (!ok) return;
    }
    const normalized = state.papers.map((rawP) =>
      window.EXAMPOINT_BROWSER_CLIENT?.normalizePaperMath
        ? window.EXAMPOINT_BROWSER_CLIENT.normalizePaperMath(structuredClone(rawP))
        : rawP
    );
    const first = normalized[0];
    const safeSlug = `${first.exam}_${first.subject}`.toLowerCase().replace(/[^a-z0-9]+/g, "_");
    downloadFile(
      `${safeSlug}_${normalized.length}_sample_papers.json`,
      JSON.stringify({ papers: normalized }, null, 2),
      "application/json;charset=utf-8"
    );
  }

  // Modal & Theme
  function openApiModal() {
    el.apiKeyInput.value = getSavedApiKey();
    el.apiModal.classList.remove("hidden");
  }

  function closeApiModal() {
    el.apiModal.classList.add("hidden");
  }

  function initTheme() {
    const saved = localStorage.getItem(STORAGE_KEY_THEME) || "dark";
    document.documentElement.setAttribute("data-theme", saved);
  }

  function toggleTheme() {
    const current = document.documentElement.getAttribute("data-theme") || "dark";
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem(STORAGE_KEY_THEME, next);
  }

  // Bootstrap
  async function init() {
    initTheme();
    loadHistory();

    try {
      const [healthRes, examsRes] = await Promise.all([fetch("./api/health"), fetch("./api/exams")]);
      if (!healthRes.ok || !examsRes.ok) {
        throw new Error("Static host detected");
      }
      const health = await healthRes.json();
      const examsData = await examsRes.json();
      state.staticHostMode = false;
      state.serverKeyConfigured = Boolean(health.serverKeyConfigured);
      state.models = health.models || [];
      state.exams = examsData.exams || [];
    } catch (_) {
      state.staticHostMode = true;
      state.serverKeyConfigured = false;
      state.models = window.EXAMPOINT_STATIC_CATALOG?.models || [];
      state.exams = window.EXAMPOINT_STATIC_CATALOG?.exams || [];
    }

    populateModelSelect();
    populateExamSelect();
    updateApiStatusUI();
    loadDemoForExam(el.examSelect.value);
    loadPyqBank();

    // Event bindings
    el.examSelect.addEventListener("change", onExamChanged);
    el.subjectSelect.addEventListener("change", onSubjectChanged);
    el.appearingYearSelect.addEventListener("change", onAppearingYearChanged);
    el.fetchSyllabusBtn.addEventListener("click", runFetchSyllabus);
    el.analyzeBtn.addEventListener("click", runAnalysis);
    el.quickGenerateBtn.addEventListener("click", runGeneratePaper);
    el.generatePaperBtn.addEventListener("click", runGeneratePaper);

    const renderSetTypeChips = () => {
      const selected = new Set(state.selectedSetIndices);
      const count = selected.size;
      if (el.setTypesChipGroup) {
        el.setTypesChipGroup.querySelectorAll(".set-type-chip").forEach((btn) => {
          btn.classList.toggle("active", selected.has(Number(btn.dataset.setIdx)));
        });
      }
      if (el.setTypesPromptLabel) {
        el.setTypesPromptLabel.textContent =
          count === 1
            ? `Choose which 1 sample paper type to generate (${SET_TYPE_NAMES[state.selectedSetIndices[0]]}):`
            : count === 5
              ? "All 5 sample paper types selected (Sets A–E):"
              : `Choose which ${count} sample paper types to generate (${count} selected):`;
      }
      const btnText =
        count === 1
          ? `Generate 1 Paper (${SET_TYPE_NAMES[state.selectedSetIndices[0]]})`
          : `Generate ${count} Sample Papers`;
      if (el.generatePaperBtn) el.generatePaperBtn.textContent = btnText;
      if (el.quickGenerateLabel) el.quickGenerateLabel.textContent = btnText;
    };

    const syncPaperCountUi = (val) => {
      const n = Math.max(1, Math.min(Number(val || 5), 5));
      if (el.paperCountSelect) el.paperCountSelect.value = String(n);
      if (el.quickPaperCountSelect) el.quickPaperCountSelect.value = String(n);
      let next = [...state.selectedSetIndices];
      if (n === 5) {
        next = [0, 1, 2, 3, 4];
      } else if (next.length > n) {
        next = next.slice(0, n);
      } else if (next.length < n) {
        for (let i = 0; i < 5 && next.length < n; i += 1) {
          if (!next.includes(i)) next.push(i);
        }
        next.sort((a, b) => a - b);
      }
      state.selectedSetIndices = next;
      renderSetTypeChips();
    };

    el.paperCountSelect.addEventListener("change", (e) => syncPaperCountUi(e.target.value));
    el.quickPaperCountSelect?.addEventListener("change", (e) => syncPaperCountUi(e.target.value));
    el.setTypesChipGroup?.querySelectorAll(".set-type-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        const idx = Number(chip.dataset.setIdx);
        const curCount = state.selectedSetIndices.length;
        if (curCount === 1) {
          state.selectedSetIndices = [idx];
        } else if (state.selectedSetIndices.includes(idx)) {
          state.selectedSetIndices = state.selectedSetIndices.filter((x) => x !== idx);
        } else {
          state.selectedSetIndices = [...state.selectedSetIndices, idx].sort((a, b) => a - b);
        }
        const n = state.selectedSetIndices.length;
        if (el.paperCountSelect) el.paperCountSelect.value = String(n);
        if (el.quickPaperCountSelect) el.quickPaperCountSelect.value = String(n);
        renderSetTypeChips();
      });
    });
    syncPaperCountUi(el.paperCountSelect?.value || 5);

    el.tabs.forEach((tab) => {
      tab.addEventListener("click", () => switchTab(tab.dataset.tab));
    });

    el.practiceModeToggle.addEventListener("change", renderPaper);
    el.showAllSolutionsToggle.addEventListener("change", renderPaper);
    el.includeMarkingSchemeToggle.addEventListener("change", renderPaper);
    el.downloadCountSelect?.addEventListener("change", () => syncExportCountControls(true));
    el.verifyAllBtn.addEventListener("click", () => verifyPapersBundle(true));
    el.printAllBtn.addEventListener("click", () => printPapersPdf(true));
    el.printSingleBtn.addEventListener("click", () => printPapersPdf(false));
    el.exportDocxBtn.addEventListener("click", () => exportPaperDocx(false));
    el.exportSingleDocxBtn.addEventListener("click", () => exportPaperDocx(true));
    el.exportMdBtn.addEventListener("click", exportPaperMarkdown);
    el.exportJsonBtn.addEventListener("click", exportPaperJson);
    el.printAnalysisReportBtn?.addEventListener("click", () =>
      printSpecialReport("printing-analysis", "Forging Chapter-Wise PYQ Analysis Report (PDF)...", `${getEffectiveExamName()} · ${getEffectiveSubjectName()}`)
    );
    el.printPyqReportBtn?.addEventListener("click", () =>
      printSpecialReport("printing-pyq", "Forging Verified PYQ Frequency Report (PDF)...", `${getEffectiveExamName()} · ${getEffectiveSubjectName()}`)
    );
    el.pyqPreviewBtn?.addEventListener("click", previewBilingualPyq);
    el.pyqCommitBtn?.addEventListener("click", commitStagedPyqs);
    el.pyqDiscardStagingBtn?.addEventListener("click", () => renderPyqStagingPreview(null));
    el.pyqStatusFilter?.addEventListener("change", loadPyqBank);
    el.pyqExportBtn?.addEventListener("click", () => {
      const ex = getEffectiveExamName();
      const sb = getEffectiveSubjectName();
      if (state.staticHostMode) {
        const cli = window.EXAMPOINT_BROWSER_CLIENT;
        const payload = {
          exam: ex,
          subject: sb,
          evidence: cli.analyzeEvidenceBrowser({ examName: ex, subject: sb }),
          questions: cli.listPyqBankBrowser({ examName: ex, subject: sb }),
        };
        downloadFile("verified_pyq_bank.json", JSON.stringify(payload, null, 2), "application/json;charset=utf-8");
      } else {
        window.open(`./api/pyq/export?exam=${encodeURIComponent(ex)}&subject=${encodeURIComponent(sb)}`, "_blank");
      }
    });
    el.pyqIngestBtn?.addEventListener("click", handlePyqIngest);
    el.pyqRefreshBtn?.addEventListener("click", loadPyqBank);
    el.refreshResearchBtn?.addEventListener("click", loadResearchReport);
    el.printResearchReportBtn?.addEventListener("click", async () => {
      await loadResearchReport();
      await printSpecialReport("printing-research", "Forging Academic Research & QA Report (PDF)...", `${getEffectiveExamName()} · ${getEffectiveSubjectName()}`);
    });
    el.exportResearchMdBtn?.addEventListener("click", async () => {
      await loadResearchReport();
      if (_latestResearchMarkdown) {
        downloadFile("exampoint_academic_research_report.md", _latestResearchMarkdown, "text/markdown;charset=utf-8");
      }
    });
    el.exportResearchJsonBtn?.addEventListener("click", async () => {
      await loadResearchReport();
      if (_latestResearchReport) {
        downloadFile("exampoint_research_and_qa_deliverables.json", JSON.stringify(_latestResearchReport, null, 2), "application/json;charset=utf-8");
      }
    });
    el.closeEditQModalBtn?.addEventListener("click", closeQuestionEditModal);
    el.cancelEditQBtn?.addEventListener("click", closeQuestionEditModal);
    el.saveEditQBtn?.addEventListener("click", saveEditedQuestion);
    el.recalcEditQBtn?.addEventListener("click", recalculateEditedQuestionKey);
    el.regenEditQBtn?.addEventListener("click", () => {
      if (_editingQNum) regenerateSingleQuestion(_editingQNum);
    });

    el.clearHistoryBtn.addEventListener("click", () => {
      state.history = [];
      localStorage.removeItem(STORAGE_KEY_HISTORY);
      renderHistory();
    });

    el.apiStatusBtn.addEventListener("click", openApiModal);
    el.closeModalBtn.addEventListener("click", closeApiModal);
    el.apiModal.addEventListener("click", (e) => {
      if (e.target === el.apiModal) closeApiModal();
    });

    el.saveKeyBtn.addEventListener("click", () => {
      const val = el.apiKeyInput.value.trim();
      if (val) {
        localStorage.setItem(STORAGE_KEY_API, val);
      } else {
        localStorage.removeItem(STORAGE_KEY_API);
      }
      updateApiStatusUI();
      closeApiModal();
      showBanner(
        hasLiveKey()
          ? "Gemini API key saved! Click 'Fetch & Analyze 15-Yr Papers' to run live analysis."
          : "API key cleared; running in Preview Mode.",
        "success"
      );
    });

    el.removeKeyBtn.addEventListener("click", () => {
      localStorage.removeItem(STORAGE_KEY_API);
      el.apiKeyInput.value = "";
      updateApiStatusUI();
      closeApiModal();
    });

    el.themeToggleBtn.addEventListener("click", toggleTheme);
  }

  document.addEventListener("DOMContentLoaded", init);
})();
