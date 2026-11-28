const state = {
  demo: false,
  token: "",
  profileId: null,
  childId: null,
  fromDate: null,
  toDate: null,
  dashboard: null,
  selectedSubjectId: null,
  selectedWeight: 1,
  // subjectId -> [{ value, weight }]
  addedBySubject: {},
  // subjectId -> SimulateSubjectResponse
  simResultsBySubject: {},
  // subjectId -> { month: ClassmateRankRow[], year: ClassmateRankRow[] }
  subjectRatingRowsCache: {},
  // рейтинг на завтра: исключённые id оценок за сегодня
  excludedTodayIds: new Set(),
  activeRatingScope: "month",
  activeRatingTable: "tomorrow",
  modalSubjectId: null,
  modalSubjectData: null,
  modalScope: "month",
  modalState: "projected",
};

const els = {
  authCard: document.getElementById("auth-card"),
  authForm: document.getElementById("auth-form"),
  tokenInput: document.getElementById("token-input"),
  profileIdInput: document.getElementById("profile-id-input"),
  rememberToken: document.getElementById("remember-token"),
  connectBtn: document.getElementById("connect-btn"),
  demoBtn: document.getElementById("demo-btn"),
  errorBanner: document.getElementById("error-banner"),

  studentBar: document.getElementById("student-bar"),
  studentName: document.getElementById("student-name"),
  studentDetails: document.getElementById("student-details"),
  childSelect: document.getElementById("child-select"),
  periodSelect: document.getElementById("period-select"),
  toggleAuthBtn: document.getElementById("toggle-auth-btn"),
  customDatesBar: document.getElementById("custom-dates-bar"),
  fromDateInput: document.getElementById("from-date-input"),
  toDateInput: document.getElementById("to-date-input"),
  applyDatesBtn: document.getElementById("apply-dates-btn"),

  workspace: document.getElementById("workspace"),
  todayBadge: document.getElementById("today-badge"),
  overallAvgPill: document.getElementById("overall-avg-pill"),

  subjectsCount: document.getElementById("subjects-count"),
  subjectsList: document.getElementById("subjects-list"),
  subjectEmpty: document.getElementById("subject-empty"),
  subjectContent: document.getElementById("subject-content"),
  detailSubjectName: document.getElementById("detail-subject-name"),
  detailSubjectMeta: document.getElementById("detail-subject-meta"),
  resetSimBtn: document.getElementById("reset-sim-btn"),
  simCurrentAvg: document.getElementById("sim-current-avg"),
  simCurrentSub: document.getElementById("sim-current-sub"),
  simNewAvg: document.getElementById("sim-new-avg"),
  simNewSub: document.getElementById("sim-new-sub"),
  simDeltaBadge: document.getElementById("sim-delta-badge"),
  addedMarksWrap: document.getElementById("added-marks-wrap"),
  addedMarksList: document.getElementById("added-marks-list"),
  goalHintsWrap: document.getElementById("goal-hints-wrap"),
  goalHintsList: document.getElementById("goal-hints-list"),
  existingMarksList: document.getElementById("existing-marks-list"),

  subjRatingStatus: document.getElementById("subj-rating-status"),
  subjMonthDelta: document.getElementById("subj-month-delta"),
  subjMonthCurPlace: document.getElementById("subj-month-cur-place"),
  subjMonthCurAvg: document.getElementById("subj-month-cur-avg"),
  subjMonthProjPlace: document.getElementById("subj-month-proj-place"),
  subjMonthProjAvg: document.getElementById("subj-month-proj-avg"),
  subjMonthNote: document.getElementById("subj-month-note"),
  subjYearDelta: document.getElementById("subj-year-delta"),
  subjYearCurPlace: document.getElementById("subj-year-cur-place"),
  subjYearCurAvg: document.getElementById("subj-year-cur-avg"),
  subjYearProjPlace: document.getElementById("subj-year-proj-place"),
  subjYearProjAvg: document.getElementById("subj-year-proj-avg"),
  subjYearNote: document.getElementById("subj-year-note"),
  calcShowFullSubjectRankBtn: document.getElementById("calc-show-full-subject-rank-btn"),

  ratingNoteBanner: document.getElementById("rating-note-banner"),
  scopeCardMonth: document.getElementById("scope-card-month"),
  scopeCardYear: document.getElementById("scope-card-year"),
  monthPeriodRange: document.getElementById("month-period-range"),
  monthTodayPlace: document.getElementById("month-today-place"),
  monthTodayTotal: document.getElementById("month-today-total"),
  monthTodayAvg: document.getElementById("month-today-avg"),
  monthTomorrowPlace: document.getElementById("month-tomorrow-place"),
  monthTomorrowTotal: document.getElementById("month-tomorrow-total"),
  monthTomorrowAvg: document.getElementById("month-tomorrow-avg"),
  monthPlaceDeltaBadge: document.getElementById("month-place-delta-badge"),
  monthAvgDeltaText: document.getElementById("month-avg-delta-text"),
  monthWeightSummary: document.getElementById("month-weight-summary"),

  yearPeriodRange: document.getElementById("year-period-range"),
  yearTodayPlace: document.getElementById("year-today-place"),
  yearTodayTotal: document.getElementById("year-today-total"),
  yearTodayAvg: document.getElementById("year-today-avg"),
  yearTomorrowPlace: document.getElementById("year-tomorrow-place"),
  yearTomorrowTotal: document.getElementById("year-tomorrow-total"),
  yearTomorrowAvg: document.getElementById("year-tomorrow-avg"),
  yearPlaceDeltaBadge: document.getElementById("year-place-delta-badge"),
  yearAvgDeltaText: document.getElementById("year-avg-delta-text"),
  yearWeightSummary: document.getElementById("year-weight-summary"),

  impactsScopeLabel: document.getElementById("impacts-scope-label"),
  tableScopeLabel: document.getElementById("table-scope-label"),
  todayMarksCount: document.getElementById("today-marks-count"),
  todayMarksList: document.getElementById("today-marks-list"),
  extraSubjectSelect: document.getElementById("extra-subject-select"),
  extraValueSelect: document.getElementById("extra-value-select"),
  extraWeightSelect: document.getElementById("extra-weight-select"),
  addExtraRatingBtn: document.getElementById("add-extra-rating-btn"),
  ratingShowFullSubjectRankBtn: document.getElementById("rating-show-full-subject-rank-btn"),
  extraRatingChips: document.getElementById("extra-rating-chips"),
  clearAllExtraBtn: document.getElementById("clear-all-extra-btn"),
  subjectImpactsWrap: document.getElementById("subject-impacts-wrap"),
  subjectImpactsList: document.getElementById("subject-impacts-list"),
  classRankTable: document.getElementById("class-rank-table"),

  subjectClassModal: document.getElementById("subject-class-modal"),
  modalSubjectTitle: document.getElementById("modal-subject-title"),
  modalSubjectSummary: document.getElementById("modal-subject-summary"),
  modalCloseBtn: document.getElementById("modal-close-btn"),
  modalRankList: document.getElementById("modal-rank-list"),
};

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function fmtAvg(val) {
  return val === null || val === undefined ? "—" : Number(val).toFixed(2);
}

function avgClass(val) {
  if (val === null || val === undefined) return "avg-mid";
  if (val >= 4.5) return "avg-good";
  if (val >= 3.5) return "avg-mid";
  if (val >= 2.5) return "avg-warn";
  return "avg-bad";
}

function showError(msg) {
  if (!msg) {
    els.errorBanner.classList.add("hidden");
    els.errorBanner.textContent = "";
    return;
  }
  els.errorBanner.textContent = msg;
  els.errorBanner.classList.remove("hidden");
}

function toIsoDate(d) {
  const yyyy = d.getFullYear();
  const mm = String(d.getMonth() + 1).padStart(2, "0");
  const dd = String(d.getDate()).padStart(2, "0");
  return `${yyyy}-${mm}-${dd}`;
}

function computePeriodDates(periodKey) {
  const now = new Date();
  const to = toIsoDate(now);
  if (periodKey === "month") {
    const d = new Date(now);
    d.setDate(d.getDate() - 30);
    return { from: toIsoDate(d), to };
  }
  if (periodKey === "quarter") {
    const d = new Date(now);
    d.setDate(d.getDate() - 60);
    return { from: toIsoDate(d), to };
  }
  if (periodKey === "custom") {
    return {
      from: els.fromDateInput.value || null,
      to: els.toDateInput.value || null,
    };
  }
  const yearStart = now.getMonth() >= 8 ? now.getFullYear() : now.getFullYear() - 1;
  return { from: `${yearStart}-09-01`, to };
}

function getAllAddedMarks() {
  const result = [];
  for (const [sidStr, list] of Object.entries(state.addedBySubject)) {
    const sid = Number(sidStr);
    const subj = state.dashboard?.subjects.find((s) => s.subject_id === sid);
    const fallbackName = subj ? subj.subject_name : "Дополнительная оценка";
    list.forEach((m, idx) => {
      result.push({
        subject_id: sid,
        subject_name: m.subject_name || fallbackName,
        value: m.value,
        weight: m.weight,
        _idx: idx,
      });
    });
  }
  return result;
}

async function recalculateBothRatings() {
  const d = state.dashboard;
  if (!d) return;

  const extraMarks = getAllAddedMarks().map(({ subject_id, subject_name, value, weight }) => ({
    subject_id,
    subject_name,
    value,
    weight,
  }));

  try {
    const res = await fetch("/api/recalculate-ratings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        all_marks_year: d.all_marks_year || [],
        official_class_rows_month: d.official_class_rows_month || [],
        official_class_rows_year: d.official_class_rows_year || [],
        subject_official_ranks_month: d.subject_official_ranks_month || {},
        subject_official_ranks_year: d.subject_official_ranks_year || {},
        rating_source: d.rating_source || "mes_api",
        rating_api_note: d.rating_api_note || null,
        extra_marks: extraMarks,
        excluded_today_mark_ids: Array.from(state.excludedTodayIds),
      }),
    });
    if (!res.ok) return;
    const updated = await res.json();
    d.tomorrow_rating_month = updated.tomorrow_rating_month;
    d.tomorrow_rating_year = updated.tomorrow_rating_year;
    renderRatingTab();
  } catch {
    // ignore transient errors during interactive updates
  }
}

async function fetchDashboard() {
  showError("");
  els.connectBtn.disabled = true;
  els.demoBtn.disabled = true;

  try {
    const body = {
      demo: state.demo,
      token: state.demo ? null : state.token,
      profile_id: state.demo ? null : state.profileId,
      child_id: state.childId,
      from_date: state.fromDate,
      to_date: state.toDate,
      extra_marks: getAllAddedMarks().map(({ subject_id, subject_name, value, weight }) => ({
        subject_id,
        subject_name,
        value,
        weight,
      })),
      excluded_today_mark_ids: Array.from(state.excludedTodayIds),
    };

    const res = await fetch("/api/dashboard", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Не удалось загрузить данные.");
    }

    state.dashboard = data;
    state.childId = data.selected_child.id;

    if (!state.selectedSubjectId && data.subjects.length > 0) {
      state.selectedSubjectId = data.subjects[0].subject_id;
    } else if (
      state.selectedSubjectId &&
      !data.subjects.some((s) => s.subject_id === state.selectedSubjectId)
    ) {
      state.selectedSubjectId = data.subjects[0]?.subject_id ?? null;
    }

    els.authCard.classList.add("hidden");
    els.studentBar.classList.remove("hidden");
    els.workspace.classList.remove("hidden");

    renderHeader();
    await renderCalculatorTab();
    renderRatingTab();
  } catch (err) {
    showError(err.message || "Произошла ошибка при обращении к серверу.");
    els.authCard.classList.remove("hidden");
  } finally {
    els.connectBtn.disabled = false;
    els.demoBtn.disabled = false;
  }
}

function renderHeader() {
  const d = state.dashboard;
  const child = d.selected_child;
  els.studentName.textContent = `${child.full_name} (${child.class_name})${d.demo ? " • Демо" : ""}`;
  els.studentDetails.textContent = `${child.school_name} • Период: ${d.from_date} — ${d.to_date} • Оценок: ${d.total_marks_count}`;

  els.fromDateInput.value = d.from_date;
  els.toDateInput.value = d.to_date;

  if (d.children.length > 1) {
    els.childSelect.innerHTML = d.children
      .map(
        (c) =>
          `<option value="${c.id}" ${c.id === child.id ? "selected" : ""}>${escapeHtml(c.full_name)} (${escapeHtml(c.class_name)})</option>`
      )
      .join("");
    els.childSelect.classList.remove("hidden");
  } else {
    els.childSelect.classList.add("hidden");
  }

  els.overallAvgPill.textContent = fmtAvg(d.overall_weighted_avg);

  const todayCount = d.tomorrow_rating_month.today_marks.filter((m) => !m.is_hypothetical).length;
  if (todayCount > 0) {
    els.todayBadge.textContent = `${todayCount} сегодня`;
    els.todayBadge.classList.remove("hidden");
  } else {
    els.todayBadge.classList.add("hidden");
  }
}

function getSelectedSubject() {
  if (!state.dashboard) return null;
  return (
    state.dashboard.subjects.find((s) => s.subject_id === state.selectedSubjectId) || null
  );
}

async function runSubjectSimulation(subject) {
  const added = state.addedBySubject[subject.subject_id] || [];
  if (added.length === 0) {
    state.simResultsBySubject[subject.subject_id] = null;
    return null;
  }

  const res = await fetch("/api/simulate-subject", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      existing_marks: subject.marks,
      added_marks: added,
    }),
  });
  if (!res.ok) return null;
  const sim = await res.json();
  state.simResultsBySubject[subject.subject_id] = sim;
  return sim;
}

function renderSubjectRatingBox(prefix, forecast) {
  const deltaEl = els[`subj${prefix}Delta`];
  const curPlaceEl = els[`subj${prefix}CurPlace`];
  const curAvgEl = els[`subj${prefix}CurAvg`];
  const projPlaceEl = els[`subj${prefix}ProjPlace`];
  const projAvgEl = els[`subj${prefix}ProjAvg`];
  const noteEl = els[`subj${prefix}Note`];

  const totalSuffix = forecast.total_students > 1 ? ` из ${forecast.total_students}` : "";
  curPlaceEl.textContent = forecast.current_place ? `${forecast.current_place} место${totalSuffix}` : "место —";
  curAvgEl.textContent = fmtAvg(forecast.current_avg);

  projPlaceEl.textContent = forecast.projected_place ? `${forecast.projected_place} место${totalSuffix}` : "место —";
  projAvgEl.textContent = fmtAvg(forecast.projected_avg);

  const parts = [];
  if (forecast.place_delta !== null && forecast.place_delta !== 0) {
    parts.push(`${forecast.place_delta > 0 ? "+" : ""}${forecast.place_delta} поз.`);
  }
  if (forecast.avg_delta !== null && forecast.avg_delta !== 0) {
    parts.push(`${forecast.avg_delta > 0 ? "+" : ""}${forecast.avg_delta.toFixed(2)}`);
  }

  if (parts.length > 0) {
    deltaEl.textContent = parts.join(" • ");
    const positive =
      (forecast.place_delta !== null && forecast.place_delta > 0) ||
      (forecast.place_delta === 0 && forecast.avg_delta > 0) ||
      (forecast.place_delta === null && forecast.avg_delta > 0);
    const negative =
      (forecast.place_delta !== null && forecast.place_delta < 0) ||
      (forecast.place_delta === 0 && forecast.avg_delta < 0) ||
      (forecast.place_delta === null && forecast.avg_delta < 0);
    deltaEl.className = `delta-badge ${positive ? "delta-up" : negative ? "delta-down" : "delta-flat"}`;
  } else {
    deltaEl.textContent = "без изм.";
    deltaEl.className = "delta-badge delta-flat";
  }

  const notes = [];
  if (forecast.today_marks_count > 0) {
    notes.push(`сегодня: +${forecast.today_marks_count} оц.`);
  }
  if (forecast.added_marks_count > 0) {
    notes.push(`добавлено: +${forecast.added_marks_count} оц.`);
  }
  if (forecast.note) {
    notes.push(forecast.note);
  }
  noteEl.textContent = notes.join(" • ");
}

async function fetchSubjectRating(subject) {
  const d = state.dashboard;
  if (!d || !subject) return null;

  const subjectId = subject.subject_id;
  const cached = state.subjectRatingRowsCache[subjectId];
  const marksYear = (d.all_marks_year || []).filter((m) => m.subject_id === subjectId);
  const added = state.addedBySubject[subjectId] || [];

  const fbMonth = (d.subject_official_ranks_month || {})[String(subjectId)] || [null, null];
  const fbYear = (d.subject_official_ranks_year || {})[String(subjectId)] || [null, null];

  const res = await fetch("/api/subject-rating", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      demo: state.demo,
      token: state.demo ? null : state.token,
      profile_id: state.demo ? null : state.profileId,
      child_id: state.childId,
      subject_id: subjectId,
      subject_name: subject.subject_name,
      subject_marks_year: marksYear.length > 0 ? marksYear : subject.marks,
      added_marks: added,
      cached_month_rows: cached ? cached.month : null,
      cached_year_rows: cached ? cached.year : null,
      fallback_month_avg: fbMonth[0],
      fallback_month_place: fbMonth[1],
      fallback_year_avg: fbYear[0],
      fallback_year_place: fbYear[1],
    }),
  });
  if (!res.ok) return null;
  const data = await res.json();

  if (!cached) {
    state.subjectRatingRowsCache[subjectId] = {
      month: data.month.class_rows || [],
      year: data.year.class_rows || [],
    };
  }
  return data;
}

async function refreshSubjectRatingPanel(subject) {
  if (!state.dashboard || !subject) return;
  const subjectId = subject.subject_id;
  if (!state.subjectRatingRowsCache[subjectId]) {
    els.subjRatingStatus.textContent = "Загрузка рейтинга...";
  }

  try {
    const data = await fetchSubjectRating(subject);
    if (!data) {
      els.subjRatingStatus.textContent = "Не удалось загрузить";
      return;
    }
    if (state.selectedSubjectId !== subjectId) return;

    renderSubjectRatingBox("Month", data.month);
    renderSubjectRatingBox("Year", data.year);

    const hasClassList = data.month.total_students > 1 || data.year.total_students > 1;
    els.subjRatingStatus.textContent = hasClassList
      ? "По классу"
      : "По оценкам (нет списка класса по предмету)";
  } catch {
    els.subjRatingStatus.textContent = "";
  }
}

function renderSubjectClassModal() {
  const data = state.modalSubjectData;
  if (!data) return;

  const forecast = state.modalScope === "year" ? data.year : data.month;
  const rows =
    state.modalState === "today" ? forecast.class_rows : forecast.projected_class_rows;

  document.querySelectorAll(".modal-scope-chip").forEach((b) => {
    b.classList.toggle("active", b.dataset.scope === state.modalScope);
  });
  document.querySelectorAll(".modal-state-chip").forEach((b) => {
    b.classList.toggle("active", b.dataset.state === state.modalState);
  });

  const curText = forecast.current_place
    ? `${forecast.current_place} место (${fmtAvg(forecast.current_avg)})`
    : fmtAvg(forecast.current_avg);
  const projText = forecast.projected_place
    ? `${forecast.projected_place} место (${fmtAvg(forecast.projected_avg)})`
    : fmtAvg(forecast.projected_avg);
  els.modalSubjectSummary.textContent = `${forecast.period_label}: Сегодня ${curText} → Прогноз ${projText}`;

  if (!rows || rows.length === 0 || (rows.length === 1 && rows[0].is_me)) {
    const otherScope = state.modalScope === "month" ? "year" : "month";
    const otherForecast = otherScope === "year" ? data.year : data.month;
    const otherHasClass = (otherForecast.class_rows || []).some((r) => !r.is_me);
    const otherLabel = otherScope === "year" ? "За всё время (год)" : "За месяц (30 дней)";
    const noteHtml = forecast.note
      ? `<p class="muted small-note">${escapeHtml(forecast.note)}</p>`
      : `<p class="muted small-note">МЭШ API не отдал список одноклассников по этому предмету за выбранный период (показывается только ваш балл).</p>`;
    const switchBtnHtml = otherHasClass
      ? `<button type="button" id="modal-switch-other-scope" class="btn btn-primary btn-sm" style="margin-top:10px;">Открыть «${otherLabel}» (${otherForecast.total_students} чел.)</button>`
      : "";
    els.modalRankList.innerHTML = `<div class="empty-state">${noteHtml}${switchBtnHtml}</div>`;
    const switchBtn = document.getElementById("modal-switch-other-scope");
    if (switchBtn) {
      switchBtn.addEventListener("click", () => {
        state.modalScope = otherScope;
        renderSubjectClassModal();
      });
    }
    return;
  }

  els.modalRankList.innerHTML = rows
    .map((row) => {
      const pct = Math.max(0, Math.min(100, (row.average_mark_five / 5) * 100));
      let label = "Ученик класса";
      if (row.is_me) {
        if (
          state.modalState === "projected" &&
          row.previous_position &&
          row.previous_position !== row.position
        ) {
          const diff = row.previous_position - row.position;
          label = `Вы (прогноз: ${diff > 0 ? `+${diff}` : diff} от сегодня)`;
        } else {
          label = state.modalState === "projected" ? "Вы (прогноз)" : "Вы сегодня";
        }
      }
      return `
        <div class="rank-row ${row.is_me ? "is-me" : ""}">
          <div class="rank-pos">#${row.position}</div>
          <div class="rank-bar-wrap">
            <div class="rank-label">${escapeHtml(label)}</div>
            <div class="rank-bar-track">
              <div class="rank-bar-fill" style="width:${pct.toFixed(1)}%"></div>
            </div>
          </div>
          <div class="rank-score">${row.average_mark_five.toFixed(2)}</div>
        </div>
      `;
    })
    .join("");
}

async function openSubjectClassModal(subjectId, initialScope = "month") {
  const d = state.dashboard;
  if (!d || !subjectId) return;
  const subj = d.subjects.find((s) => s.subject_id === Number(subjectId));
  if (!subj) return;

  state.modalSubjectId = subj.subject_id;
  state.modalScope = initialScope;
  state.modalState = "projected";
  els.modalSubjectTitle.textContent = `Рейтинг класса: ${subj.subject_name}`;
  els.modalSubjectSummary.textContent = "Загрузка рейтинга класса...";
  els.modalRankList.innerHTML = `<div class="empty-state">Загрузка...</div>`;
  els.subjectClassModal.classList.remove("hidden");

  try {
    const data = await fetchSubjectRating(subj);
    if (!data || state.modalSubjectId !== subj.subject_id) return;
    state.modalSubjectData = data;
    const initialHasClass = ((state.modalScope === "year" ? data.year : data.month).class_rows || []).some((r) => !r.is_me);
    const otherScope = state.modalScope === "year" ? "month" : "year";
    const otherHasClass = ((otherScope === "year" ? data.year : data.month).class_rows || []).some((r) => !r.is_me);
    if (!initialHasClass && otherHasClass) {
      state.modalScope = otherScope;
    }
    renderSubjectClassModal();
  } catch {
    els.modalRankList.innerHTML = `<div class="empty-state">Не удалось загрузить рейтинг по предмету.</div>`;
  }
}

function closeSubjectClassModal() {
  els.subjectClassModal.classList.add("hidden");
  state.modalSubjectId = null;
}

function renderSubjectsSidebar() {
  const subjects = state.dashboard?.subjects || [];
  els.subjectsCount.textContent = `${subjects.length}`;

  if (subjects.length === 0) {
    els.subjectsList.innerHTML = `<div class="empty-state">За выбранный период оценок нет.</div>`;
    return;
  }

  els.subjectsList.innerHTML = subjects
    .map((subj) => {
      const isActive = subj.subject_id === state.selectedSubjectId;
      const sim = state.simResultsBySubject[subj.subject_id];
      const addedCount = (state.addedBySubject[subj.subject_id] || []).length;
      const displayAvg = sim ? sim.new_weighted_avg : subj.weighted_average;
      const todayTag =
        subj.today_marks_count > 0
          ? `<span class="today-dot">+${subj.today_marks_count} сегодня</span>`
          : "";
      const simTag =
        addedCount > 0 && sim && sim.delta !== null
          ? `<span class="today-dot" style="background:#dbeafe;color:#1d4ed8;">тест ${sim.delta >= 0 ? "+" : ""}${sim.delta.toFixed(2)}</span>`
          : "";

      return `
        <button type="button" class="subject-item ${isActive ? "active" : ""}" data-subject-id="${subj.subject_id}">
          <div>
            <div class="subject-item-name">${escapeHtml(subj.subject_name)}</div>
            <div class="subject-item-meta">
              <span>${subj.numeric_count} оц. • вес ${subj.total_weight}</span>
              ${todayTag}
              ${simTag}
            </div>
          </div>
          <div class="avg-pill ${avgClass(displayAvg)}">${fmtAvg(displayAvg)}</div>
        </button>
      `;
    })
    .join("");

  els.subjectsList.querySelectorAll(".subject-item").forEach((btn) => {
    btn.addEventListener("click", async () => {
      state.selectedSubjectId = Number(btn.dataset.subjectId);
      await renderCalculatorTab();
    });
  });
}

async function renderCalculatorTab() {
  renderSubjectsSidebar();
  const subject = getSelectedSubject();

  if (!subject) {
    els.subjectEmpty.classList.remove("hidden");
    els.subjectContent.classList.add("hidden");
    return;
  }

  els.subjectEmpty.classList.add("hidden");
  els.subjectContent.classList.remove("hidden");

  let sim = state.simResultsBySubject[subject.subject_id];
  const added = state.addedBySubject[subject.subject_id] || [];
  if (added.length > 0 && !sim) {
    sim = await runSubjectSimulation(subject);
  }
  if (!sim) {
    const res = await fetch("/api/simulate-subject", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ existing_marks: subject.marks, added_marks: [] }),
    });
    sim = res.ok ? await res.json() : null;
  }

  renderSubjectsSidebar();

  els.detailSubjectName.textContent = subject.subject_name;
  els.detailSubjectMeta.textContent = `Оценок: ${subject.numeric_count} • Сумма весов: ${subject.total_weight}`;
  els.resetSimBtn.classList.toggle("hidden", added.length === 0);

  const curAvg = sim ? sim.current_weighted_avg : subject.weighted_average;
  const newAvg = sim ? sim.new_weighted_avg : subject.weighted_average;
  const delta = sim ? sim.delta : 0;

  els.simCurrentAvg.textContent = fmtAvg(curAvg);
  els.simCurrentSub.textContent =
    sim && sim.rounded_current
      ? `Итог по округлению: ${sim.rounded_current} • Простое ср.: ${fmtAvg(sim.current_simple_avg)}`
      : "Нет числовых оценок";

  els.simNewAvg.textContent = fmtAvg(newAvg);
  els.simNewSub.textContent =
    sim && sim.rounded_new
      ? `Итог по округлению: ${sim.rounded_new} • Вес: ${sim.current_total_weight} → ${sim.new_total_weight}`
      : "Добавьте оценку ниже";

  if (added.length === 0 || delta === null) {
    els.simDeltaBadge.textContent = "без добавлений";
    els.simDeltaBadge.className = "delta-badge delta-flat";
  } else if (delta > 0) {
    els.simDeltaBadge.textContent = `+${delta.toFixed(2)} ↑`;
    els.simDeltaBadge.className = "delta-badge delta-up";
  } else if (delta < 0) {
    els.simDeltaBadge.textContent = `${delta.toFixed(2)} ↓`;
    els.simDeltaBadge.className = "delta-badge delta-down";
  } else {
    els.simDeltaBadge.textContent = "0.00";
    els.simDeltaBadge.className = "delta-badge delta-flat";
  }

  if (added.length > 0) {
    els.addedMarksWrap.classList.remove("hidden");
    els.addedMarksList.innerHTML = added
      .map(
        (m, idx) =>
          `<button type="button" class="hyp-chip" data-idx="${idx}">${m.value} <span style="opacity:.75;">×${m.weight}</span> ✕</button>`
      )
      .join("");
    els.addedMarksList.querySelectorAll(".hyp-chip").forEach((chip) => {
      chip.addEventListener("click", async () => {
        const i = Number(chip.dataset.idx);
        state.addedBySubject[subject.subject_id].splice(i, 1);
        await runSubjectSimulation(subject);
        await renderCalculatorTab();
        await recalculateBothRatings();
      });
    });
  } else {
    els.addedMarksWrap.classList.add("hidden");
    els.addedMarksList.innerHTML = "";
  }

  const hints = (sim?.goal_hints || []).filter((h) => h.reachable && h.needed_fives_weight_1 > 0);
  if (hints.length > 0) {
    els.goalHintsWrap.classList.remove("hidden");
    els.goalHintsList.innerHTML = hints
      .map(
        (h) =>
          `<div class="hint-pill">До <strong>${h.target.toFixed(2)}</strong>: нужно <strong>${h.needed_fives_weight_1}</strong> шт. «5» (×1)</div>`
      )
      .join("");
  } else {
    els.goalHintsWrap.classList.add("hidden");
    els.goalHintsList.innerHTML = "";
  }

  if (subject.marks.length === 0) {
    els.existingMarksList.innerHTML = `<div class="muted">Оценок за период пока нет.</div>`;
  } else {
    els.existingMarksList.innerHTML = subject.marks
      .map((m) => {
        const title = m.comment ? ` title="${escapeHtml(m.comment)}"` : "";
        return `
          <div class="mark-tile ${m.is_today ? "is-today" : ""}"${title}>
            <div class="mark-tile-top">
              <span class="mark-num">${escapeHtml(m.value)}</span>
              <span class="mark-weight">×${m.weight}</span>
            </div>
            <div class="mark-date">${escapeHtml(m.date)}${m.is_today ? " • сегодня" : ""}</div>
            <div class="mark-form-label">${escapeHtml(m.control_form_name || "Оценка")}</div>
          </div>
        `;
      })
      .join("");
  }

  await refreshSubjectRatingPanel(subject);
}

function getActiveRatingSummary() {
  const d = state.dashboard;
  if (!d) return null;
  return state.activeRatingScope === "year"
    ? d.tomorrow_rating_year
    : d.tomorrow_rating_month;
}

function renderScopeCard(prefix, summary, subtitle) {
  const periodRangeEl = els[`${prefix}PeriodRange`];
  const todayPlaceEl = els[`${prefix}TodayPlace`];
  const todayTotalEl = els[`${prefix}TodayTotal`];
  const todayAvgEl = els[`${prefix}TodayAvg`];
  const tomorrowPlaceEl = els[`${prefix}TomorrowPlace`];
  const tomorrowTotalEl = els[`${prefix}TomorrowTotal`];
  const tomorrowAvgEl = els[`${prefix}TomorrowAvg`];
  const deltaBadgeEl = els[`${prefix}PlaceDeltaBadge`];
  const avgDeltaEl = els[`${prefix}AvgDeltaText`];
  const weightEl = els[`${prefix}WeightSummary`];

  periodRangeEl.textContent = `${subtitle} (${summary.period_from} — ${summary.period_to})`;
  todayPlaceEl.textContent = summary.current_place ? `${summary.current_place} место` : "—";
  todayTotalEl.textContent = summary.total_students > 1 ? `из ${summary.total_students}` : "";
  todayAvgEl.textContent = fmtAvg(summary.current_avg);

  tomorrowPlaceEl.textContent = summary.tomorrow_place ? `${summary.tomorrow_place} место` : "—";
  tomorrowTotalEl.textContent = summary.total_students > 1 ? `из ${summary.total_students}` : "";
  tomorrowAvgEl.textContent = fmtAvg(summary.tomorrow_avg);

  weightEl.textContent = `Вес базы: ${summary.weight_before_today} • Вес за сегодня: +${summary.weight_today}`;

  if (summary.place_delta !== null && summary.place_delta > 0) {
    deltaBadgeEl.textContent = `+${summary.place_delta} позиц. ↑`;
    deltaBadgeEl.className = "big-delta-pill delta-up";
  } else if (summary.place_delta !== null && summary.place_delta < 0) {
    deltaBadgeEl.textContent = `${summary.place_delta} позиц. ↓`;
    deltaBadgeEl.className = "big-delta-pill delta-down";
  } else {
    deltaBadgeEl.textContent = "Без изменений";
    deltaBadgeEl.className = "big-delta-pill delta-flat";
  }

  if (summary.avg_delta !== null && summary.avg_delta !== 0) {
    const sign = summary.avg_delta > 0 ? "+" : "";
    avgDeltaEl.textContent = `(${sign}${summary.avg_delta.toFixed(2)})`;
  } else {
    avgDeltaEl.textContent = "";
  }
}

function renderRatingTab() {
  const d = state.dashboard;
  if (!d) return;
  const monthSummary = d.tomorrow_rating_month;
  const yearSummary = d.tomorrow_rating_year;
  const activeSummary = getActiveRatingSummary();

  renderScopeCard("month", monthSummary, "За прошедшие 30 дней");
  renderScopeCard("year", yearSummary, "С начала учебного года");

  els.scopeCardMonth.classList.toggle("active", state.activeRatingScope === "month");
  els.scopeCardYear.classList.toggle("active", state.activeRatingScope === "year");
  document.querySelectorAll(".scope-chip").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.scope === state.activeRatingScope);
  });

  const scopeWord = state.activeRatingScope === "year" ? "за год" : "за месяц";
  els.impactsScopeLabel.textContent = scopeWord;
  els.tableScopeLabel.textContent = scopeWord;

  const notes = [monthSummary.rating_api_note, yearSummary.rating_api_note].filter(Boolean);
  const uniqueNotes = Array.from(new Set(notes));
  if (uniqueNotes.length > 0) {
    els.ratingNoteBanner.textContent = uniqueNotes.join(" ");
    els.ratingNoteBanner.classList.remove("hidden");
  } else {
    els.ratingNoteBanner.classList.add("hidden");
  }

  // Список всех сегодняшних оценок (включая временно выключенные)
  const seenIds = new Set();
  const allRealTodayMarks = [];
  for (const s of d.subjects) {
    for (const m of s.marks) {
      if (m.is_today && m.numeric_value !== null && !seenIds.has(String(m.id))) {
        seenIds.add(String(m.id));
        allRealTodayMarks.push(m);
      }
    }
  }
  els.todayMarksCount.textContent = `${allRealTodayMarks.length}`;

  if (allRealTodayMarks.length === 0) {
    els.todayMarksList.innerHTML = `<div class="muted" style="padding:10px 0;">За сегодня (${escapeHtml(d.today_date)}) новых оценок в журнале пока нет. Вы можете добавить планируемую оценку ниже.</div>`;
  } else {
    els.todayMarksList.innerHTML = allRealTodayMarks
      .map((m) => {
        const isExcluded = state.excludedTodayIds.has(String(m.id));
        return `
          <label class="today-mark-row ${isExcluded ? "excluded" : ""}">
            <div class="today-mark-left">
              <input type="checkbox" class="today-mark-checkbox" data-mark-id="${escapeHtml(m.id)}" ${isExcluded ? "" : "checked"}>
              <div>
                <div><strong>${escapeHtml(m.subject_name)}</strong></div>
                <div class="muted" style="font-size:12px;">${escapeHtml(m.control_form_name || "Оценка за сегодня")}</div>
              </div>
            </div>
            <div style="display:flex;align-items:center;gap:8px;">
              <span class="mark-weight">×${m.weight}</span>
              <span class="avg-pill ${m.numeric_value >= 4.5 ? "avg-good" : m.numeric_value >= 3.5 ? "avg-mid" : "avg-bad"}">${escapeHtml(m.value)}</span>
            </div>
          </label>
        `;
      })
      .join("");

    els.todayMarksList.querySelectorAll(".today-mark-checkbox").forEach((cb) => {
      cb.addEventListener("change", async () => {
        const id = cb.dataset.markId;
        if (cb.checked) {
          state.excludedTodayIds.delete(id);
        } else {
          state.excludedTodayIds.add(id);
        }
        await recalculateBothRatings();
      });
    });
  }

  // Список предметов для планируемой оценки в прогнозе рейтинга
  const prevSubj = els.extraSubjectSelect.value;
  els.extraSubjectSelect.innerHTML = [
    `<option value="0">Любой предмет</option>`,
    ...d.subjects.map(
      (s) => `<option value="${s.subject_id}">${escapeHtml(s.subject_name)}</option>`
    ),
  ].join("");
  if (prevSubj) els.extraSubjectSelect.value = prevSubj;
  updateRatingSubjectButtonVisibility();

  const allAdded = getAllAddedMarks();
  els.clearAllExtraBtn.classList.toggle("hidden", allAdded.length === 0);
  els.extraRatingChips.innerHTML = allAdded
    .map(
      (m) =>
        `<button type="button" class="hyp-chip" data-subj-id="${m.subject_id}" data-subj-idx="${m._idx}">${escapeHtml(m.subject_name)}: ${m.value} ×${m.weight} ✕</button>`
    )
    .join("");
  els.extraRatingChips.querySelectorAll(".hyp-chip").forEach((chip) => {
    chip.addEventListener("click", async () => {
      const sid = Number(chip.dataset.subjId);
      const idx = Number(chip.dataset.subjIdx);
      if (state.addedBySubject[sid]) {
        state.addedBySubject[sid].splice(idx, 1);
        state.simResultsBySubject[sid] = null;
      }
      await recalculateBothRatings();
      await renderCalculatorTab();
    });
  });

  // Влияние на предметы для активного рейтинга (месяц или год)
  if (activeSummary && activeSummary.subject_impacts.length > 0) {
    els.subjectImpactsWrap.classList.remove("hidden");
    els.subjectImpactsList.innerHTML = activeSummary.subject_impacts
      .map((imp) => {
        const dStr =
          imp.delta !== null
            ? `${imp.delta > 0 ? "+" : ""}${imp.delta.toFixed(2)}`
            : "—";
        const deltaCls =
          imp.delta > 0 ? "delta-up" : imp.delta < 0 ? "delta-down" : "delta-flat";
        const rankInfo = imp.official_subject_place
          ? ` • сейчас ${imp.official_subject_place} место`
          : "";
        const rankBtn =
          imp.subject_id > 0
            ? `<button type="button" class="btn btn-secondary btn-sm impact-rank-btn" data-subj-id="${imp.subject_id}">Весь рейтинг класса</button>`
            : "";
        return `
          <div class="impact-row">
            <div>
              <div><strong>${escapeHtml(imp.subject_name)}</strong></div>
              <div class="muted" style="font-size:12px;">
                Сегодня: ${imp.today_marks.map((m) => `${escapeHtml(m.value)}×${m.weight}`).join(", ")}${rankInfo}
              </div>
            </div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;justify-content:flex-end;">
              <span>${fmtAvg(imp.avg_before_today)} → <strong>${fmtAvg(imp.avg_with_today)}</strong></span>
              <span class="delta-badge ${deltaCls}">${dStr}</span>
              ${rankBtn}
            </div>
          </div>
        `;
      })
      .join("");
    els.subjectImpactsList.querySelectorAll(".impact-rank-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        openSubjectClassModal(Number(btn.dataset.subjId), state.activeRatingScope);
      });
    });
  } else {
    els.subjectImpactsWrap.classList.add("hidden");
  }

  renderClassRankTable();
}

function renderClassRankTable() {
  const r = getActiveRatingSummary();
  if (!r) return;
  const rows =
    state.activeRatingTable === "today" ? r.class_table_today : r.class_table_tomorrow;

  if (!rows || rows.length === 0 || (rows.length === 1 && rows[0].is_me)) {
    const otherScope = state.activeRatingScope === "month" ? "year" : "month";
    const otherSummary = otherScope === "year" ? state.dashboard?.tomorrow_rating_year : state.dashboard?.tomorrow_rating_month;
    const otherHasClass = (otherSummary?.class_table_today || []).some((row) => !row.is_me);
    const otherLabel = otherScope === "year" ? "Год" : "Месяц";
    const switchBtn = otherHasClass
      ? `<div style="margin-top:10px;"><button type="button" id="table-switch-other-scope" class="btn btn-primary btn-sm">Показать рейтинг за «${otherLabel}»</button></div>`
      : "";
    els.classRankTable.innerHTML = `<div class="empty-state">МЭШ API не вернул список одноклассников для этого периода.${switchBtn}</div>`;
    const btn = document.getElementById("table-switch-other-scope");
    if (btn) {
      btn.addEventListener("click", () => setActiveRatingScope(otherScope));
    }
    return;
  }

  els.classRankTable.innerHTML = rows
    .map((row) => {
      const pct = Math.max(0, Math.min(100, (row.average_mark_five / 5) * 100));
      let label = "Ученик класса";
      if (row.is_me) {
        if (
          state.activeRatingTable === "tomorrow" &&
          row.previous_position &&
          row.previous_position !== row.position
        ) {
          const diff = row.previous_position - row.position;
          label = `Вы завтра (${diff > 0 ? `+${diff}` : diff} от сегодня)`;
        } else {
          label = state.activeRatingTable === "tomorrow" ? "Вы (прогноз на завтра)" : "Вы сегодня";
        }
      }
      return `
        <div class="rank-row ${row.is_me ? "is-me" : ""}">
          <div class="rank-pos">#${row.position}</div>
          <div class="rank-bar-wrap">
            <div class="rank-label">${escapeHtml(label)}</div>
            <div class="rank-bar-track">
              <div class="rank-bar-fill" style="width:${pct.toFixed(1)}%"></div>
            </div>
          </div>
          <div class="rank-score">${row.average_mark_five.toFixed(2)}</div>
        </div>
      `;
    })
    .join("");
}

// Event listeners
els.authForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const token = els.tokenInput.value.trim();
  if (!token) {
    showError("Введите токен авторизации МЭШ или нажмите «Запустить демо-режим».");
    return;
  }
  state.demo = false;
  state.token = token;
  state.profileId = els.profileIdInput.value ? Number(els.profileIdInput.value) : null;
  state.childId = null;
  state.addedBySubject = {};
  state.simResultsBySubject = {};
  state.subjectRatingRowsCache = {};
  state.excludedTodayIds.clear();

  if (els.rememberToken.checked) {
    sessionStorage.setItem("schoolmos_token", token);
    if (state.profileId) {
      sessionStorage.setItem("schoolmos_profile_id", String(state.profileId));
    }
  } else {
    sessionStorage.removeItem("schoolmos_token");
    sessionStorage.removeItem("schoolmos_profile_id");
  }

  await fetchDashboard();
});

els.demoBtn.addEventListener("click", async () => {
  state.demo = true;
  state.token = "";
  state.profileId = null;
  state.childId = null;
  state.addedBySubject = {};
  state.simResultsBySubject = {};
  state.subjectRatingRowsCache = {};
  state.excludedTodayIds.clear();
  await fetchDashboard();
});

els.toggleAuthBtn.addEventListener("click", () => {
  els.authCard.classList.toggle("hidden");
});

els.childSelect.addEventListener("change", async () => {
  state.childId = Number(els.childSelect.value);
  state.addedBySubject = {};
  state.simResultsBySubject = {};
  state.subjectRatingRowsCache = {};
  state.excludedTodayIds.clear();
  await fetchDashboard();
});

els.periodSelect.addEventListener("change", async () => {
  const val = els.periodSelect.value;
  if (val === "custom") {
    els.customDatesBar.classList.remove("hidden");
    return;
  }
  els.customDatesBar.classList.add("hidden");
  const { from, to } = computePeriodDates(val);
  state.fromDate = from;
  state.toDate = to;
  await fetchDashboard();
});

els.applyDatesBtn.addEventListener("click", async () => {
  state.fromDate = els.fromDateInput.value || null;
  state.toDate = els.toDateInput.value || null;
  await fetchDashboard();
});

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const tab = btn.dataset.tab;
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b === btn));
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === `tab-${tab}`);
    });
  });
});

document.querySelectorAll(".weight-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    state.selectedWeight = Number(btn.dataset.weight);
    document.querySelectorAll(".weight-btn").forEach((b) => b.classList.toggle("active", b === btn));
  });
});

document.querySelectorAll(".grade-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const subject = getSelectedSubject();
    if (!subject) return;
    const val = Number(btn.dataset.val);
    if (!state.addedBySubject[subject.subject_id]) {
      state.addedBySubject[subject.subject_id] = [];
    }
    state.addedBySubject[subject.subject_id].push({
      subject_id: subject.subject_id,
      subject_name: subject.subject_name,
      value: val,
      weight: state.selectedWeight,
    });
    await runSubjectSimulation(subject);
    await renderCalculatorTab();
    await recalculateBothRatings();
  });
});

els.resetSimBtn.addEventListener("click", async () => {
  const subject = getSelectedSubject();
  if (!subject) return;
  state.addedBySubject[subject.subject_id] = [];
  state.simResultsBySubject[subject.subject_id] = null;
  await renderCalculatorTab();
  await recalculateBothRatings();
});

els.addExtraRatingBtn.addEventListener("click", async () => {
  const sid = Number(els.extraSubjectSelect.value);
  const subj = state.dashboard?.subjects.find((s) => s.subject_id === sid);
  if (!state.addedBySubject[sid]) {
    state.addedBySubject[sid] = [];
  }
  state.addedBySubject[sid].push({
    subject_id: sid,
    subject_name: subj ? subj.subject_name : "Дополнительная оценка",
    value: Number(els.extraValueSelect.value),
    weight: Number(els.extraWeightSelect.value),
  });
  state.simResultsBySubject[sid] = null;
  await recalculateBothRatings();
  await renderCalculatorTab();
});

els.clearAllExtraBtn.addEventListener("click", async () => {
  state.addedBySubject = {};
  state.simResultsBySubject = {};
  await recalculateBothRatings();
  await renderCalculatorTab();
});

document.querySelectorAll(".toggle-chip").forEach((btn) => {
  btn.addEventListener("click", () => {
    state.activeRatingTable = btn.dataset.table;
    document.querySelectorAll(".toggle-chip").forEach((b) => b.classList.toggle("active", b === btn));
    renderClassRankTable();
  });
});

function setActiveRatingScope(scope) {
  state.activeRatingScope = scope;
  renderRatingTab();
}

els.scopeCardMonth.addEventListener("click", () => setActiveRatingScope("month"));
els.scopeCardYear.addEventListener("click", () => setActiveRatingScope("year"));
document.querySelectorAll(".scope-chip").forEach((btn) => {
  btn.addEventListener("click", () => setActiveRatingScope(btn.dataset.scope));
});

function updateRatingSubjectButtonVisibility() {
  const sid = Number(els.extraSubjectSelect.value);
  els.ratingShowFullSubjectRankBtn.classList.toggle("hidden", !sid);
}

els.calcShowFullSubjectRankBtn.addEventListener("click", () => {
  if (state.selectedSubjectId) {
    openSubjectClassModal(state.selectedSubjectId, "month");
  }
});

els.extraSubjectSelect.addEventListener("change", updateRatingSubjectButtonVisibility);

els.ratingShowFullSubjectRankBtn.addEventListener("click", () => {
  const sid = Number(els.extraSubjectSelect.value);
  if (sid > 0) {
    openSubjectClassModal(sid, state.activeRatingScope);
  }
});

els.modalCloseBtn.addEventListener("click", closeSubjectClassModal);
els.subjectClassModal.addEventListener("click", (e) => {
  if (e.target === els.subjectClassModal) closeSubjectClassModal();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !els.subjectClassModal.classList.contains("hidden")) {
    closeSubjectClassModal();
  }
});
document.querySelectorAll(".modal-scope-chip").forEach((btn) => {
  btn.addEventListener("click", () => {
    state.modalScope = btn.dataset.scope;
    renderSubjectClassModal();
  });
});
document.querySelectorAll(".modal-state-chip").forEach((btn) => {
  btn.addEventListener("click", () => {
    state.modalState = btn.dataset.state;
    renderSubjectClassModal();
  });
});

// Restore token from sessionStorage if saved in current tab
window.addEventListener("DOMContentLoaded", () => {
  const savedToken = sessionStorage.getItem("schoolmos_token");
  const savedProfileId = sessionStorage.getItem("schoolmos_profile_id");
  if (savedToken) {
    els.tokenInput.value = savedToken;
    els.rememberToken.checked = true;
  }
  if (savedProfileId) {
    els.profileIdInput.value = savedProfileId;
  }
});
