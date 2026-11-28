from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.models import (
    ClassmateRankRow,
    HypotheticalMark,
    MarkEntry,
    SimulateSubjectResponse,
    SubjectRatingForecast,
    SubjectRatingImpact,
    SubjectSummary,
    TargetGoalHint,
    TomorrowRatingSummary,
)

MOSCOW_TZ = ZoneInfo("Europe/Moscow")


def moscow_today() -> date:
    """Возвращает текущую дату по московскому времени (МЭШ работает в Europe/Moscow)."""
    return datetime.now(MOSCOW_TZ).date()


def default_academic_period_start(today: date | None = None) -> date:
    """Возвращает дату начала текущего учебного года (1 сентября)."""
    ref = today or moscow_today()
    start_year = ref.year if ref.month >= 9 else ref.year - 1
    return date(start_year, 9, 1)


def extract_numeric_mark(item: Any) -> float | None:
    """Извлекает числовой балл по 5-балльной шкале из MarkItem или совместимой модели."""
    values = getattr(item, "values", None) or []
    if values:
        grade = getattr(values[0], "grade", None)
        five = getattr(grade, "five", None) if grade is not None else None
        if five is not None and 1.0 <= five <= 5.0:
            return float(five)

    raw = (getattr(item, "value", None) or "").strip().replace(",", ".")
    if raw.endswith(("+", "-")):
        raw = raw[:-1].strip()
    try:
        parsed = float(raw)
    except ValueError:
        return None
    if 1.0 <= parsed <= 5.0:
        return parsed
    return None


def normalize_mark_item(item: Any, today_str: str) -> MarkEntry:
    """Преобразует MarkItem (из schoolmospy или совместимой модели) в MarkEntry."""
    date_part = (getattr(item, "date", None) or getattr(item, "created_at", None) or "")[:10]
    raw_weight = getattr(item, "weight", None)
    weight = raw_weight if raw_weight and raw_weight > 0 else 1
    return MarkEntry(
        id=item.id,
        subject_id=item.subject_id,
        subject_name=item.subject_name,
        value=getattr(item, "value", None) or "",
        numeric_value=extract_numeric_mark(item),
        weight=weight,
        date=date_part,
        control_form_name=getattr(item, "control_form_name", None) or "",
        comment=getattr(item, "comment", None) or "",
        is_point=bool(getattr(item, "is_point", False)),
        is_exam=bool(getattr(item, "is_exam", False)),
        is_today=(date_part == today_str),
        is_hypothetical=False,
    )


def calc_weighted_stats(marks: list[MarkEntry]) -> tuple[float | None, float | None, int, float, int]:
    """Возвращает (weighted_avg, simple_avg, total_weight, weighted_sum, numeric_count)."""
    total_weight = 0
    weighted_sum = 0.0
    simple_sum = 0.0
    numeric_count = 0

    for mark in marks:
        if mark.numeric_value is None:
            continue
        w = mark.weight if mark.weight > 0 else 1
        weighted_sum += mark.numeric_value * w
        total_weight += w
        simple_sum += mark.numeric_value
        numeric_count += 1

    if total_weight == 0 or numeric_count == 0:
        return None, None, 0, 0.0, 0

    weighted_avg = round(weighted_sum / total_weight, 2)
    simple_avg = round(simple_sum / numeric_count, 2)
    return weighted_avg, simple_avg, total_weight, weighted_sum, numeric_count


def round_final_grade(avg: float | None) -> int | None:
    """Округляет средний балл до итоговой школьной оценки (порог 0.5)."""
    if avg is None:
        return None
    return int(math.floor(avg + 0.5 + 1e-9))


def build_subject_summaries(marks: list[MarkEntry]) -> list[SubjectSummary]:
    """Группирует оценки по предметам и считает средний балл по каждому."""
    grouped: dict[tuple[int, str], list[MarkEntry]] = defaultdict(list)
    for mark in marks:
        grouped[(mark.subject_id, mark.subject_name)].append(mark)

    summaries: list[SubjectSummary] = []
    for (subject_id, subject_name), subject_marks in grouped.items():
        sorted_marks = sorted(subject_marks, key=lambda m: (m.date, str(m.id)), reverse=True)
        w_avg, s_avg, total_w, w_sum, num_count = calc_weighted_stats(sorted_marks)
        today_count = sum(1 for m in sorted_marks if m.is_today and m.numeric_value is not None)
        summaries.append(
            SubjectSummary(
                subject_id=subject_id,
                subject_name=subject_name,
                marks=sorted_marks,
                weighted_average=w_avg,
                simple_average=s_avg,
                total_weight=total_w,
                numeric_count=num_count,
                weighted_sum=round(w_sum, 4),
                today_marks_count=today_count,
            )
        )

    summaries.sort(key=lambda s: s.subject_name.lower())
    return summaries


def compute_goal_hints(weighted_sum: float, total_weight: int, current_avg: float | None) -> list[TargetGoalHint]:
    """Считает, сколько пятёрок весом 1 нужно для достижения целевых средних баллов."""
    targets = [3.5, 4.0, 4.5, 4.6, 4.75]
    hints: list[TargetGoalHint] = []

    for target in targets:
        if current_avg is not None and current_avg + 1e-9 >= target:
            continue
        if total_weight == 0:
            hints.append(TargetGoalHint(target=target, needed_fives_weight_1=1, reachable=True))
            continue
        numerator = target * total_weight - weighted_sum
        denom = 5.0 - target
        if denom <= 0:
            hints.append(TargetGoalHint(target=target, needed_fives_weight_1=None, reachable=False))
            continue
        needed = max(0, math.ceil((numerator - 1e-9) / denom))
        hints.append(TargetGoalHint(target=target, needed_fives_weight_1=needed, reachable=needed <= 50))
    return hints


def simulate_subject_marks(
    existing_marks: list[MarkEntry],
    added_marks: list[HypotheticalMark],
) -> SimulateSubjectResponse:
    """Рассчитывает изменение среднего балла при добавлении гипотетических оценок."""
    cur_w_avg, cur_s_avg, cur_total_w, cur_w_sum, _ = calc_weighted_stats(existing_marks)

    hypothetical_entries = [
        MarkEntry(
            id=f"hyp-{idx}",
            subject_id=existing_marks[0].subject_id if existing_marks else 0,
            subject_name=existing_marks[0].subject_name if existing_marks else "",
            value=str(int(m.value)) if m.value.is_integer() else str(m.value),
            numeric_value=float(m.value),
            weight=m.weight,
            date="прогноз",
            control_form_name="Гипотетическая оценка",
            is_hypothetical=True,
        )
        for idx, m in enumerate(added_marks)
    ]

    combined = [*existing_marks, *hypothetical_entries]
    new_w_avg, new_s_avg, new_total_w, new_w_sum, _ = calc_weighted_stats(combined)

    delta: float | None = None
    if cur_w_avg is not None and new_w_avg is not None:
        delta = round(new_w_avg - cur_w_avg, 2)

    return SimulateSubjectResponse(
        current_weighted_avg=cur_w_avg,
        new_weighted_avg=new_w_avg,
        delta=delta,
        current_simple_avg=cur_s_avg,
        new_simple_avg=new_s_avg,
        current_total_weight=cur_total_w,
        new_total_weight=new_total_w,
        rounded_current=round_final_grade(cur_w_avg),
        rounded_new=round_final_grade(new_w_avg),
        goal_hints=compute_goal_hints(new_w_sum, new_total_w, new_w_avg),
    )


def assign_competition_ranks(rows: list[ClassmateRankRow]) -> list[ClassmateRankRow]:
    """Сортирует список учеников по убыванию балла и проставляет места (с учётом ничьих)."""
    ordered = sorted(rows, key=lambda r: (-r.average_mark_five, not r.is_me))
    ranked: list[ClassmateRankRow] = []
    last_score: float | None = None
    current_rank = 0

    for idx, row in enumerate(ordered, start=1):
        if last_score is None or abs(row.average_mark_five - last_score) > 1e-9:
            current_rank = idx
            last_score = row.average_mark_five
        ranked.append(
            ClassmateRankRow(
                position=current_rank,
                average_mark_five=round(row.average_mark_five, 2),
                is_me=row.is_me,
                trend=row.trend,
                previous_position=row.previous_position,
            )
        )
    return ranked


def calculate_tomorrow_rating(
    *,
    marks: list[MarkEntry],
    target_date_str: str,
    class_rows: list[ClassmateRankRow],
    official_subject_ranks: dict[int, tuple[float | None, int | None]] | None = None,
    source: str = "mes_api",
    rating_api_note: str | None = None,
    extra_marks: list[HypotheticalMark] | None = None,
    excluded_today_mark_ids: set[str] | None = None,
    period_key: str = "month",
    period_label: str = "За месяц (30 дней)",
    period_from_str: str | None = None,
) -> TomorrowRatingSummary:
    """
    Рассчитывает рейтинг ученика на следующий день за выбранный период:
    берёт текущий рейтинг МЭШ (учитывающий оценки до вчерашнего дня),
    выделяет оценки за сегодня (и при желании добавленные виртуальные оценки)
    и пересчитывает средний балл и место в классе на завтра.
    """
    excluded = excluded_today_mark_ids or set()

    marks_before: list[MarkEntry] = []
    today_marks_all: list[MarkEntry] = []

    for m in marks:
        if m.numeric_value is None:
            continue
        if period_from_str and m.date < period_from_str:
            continue
        if m.date == target_date_str:
            today_marks_all.append(m)
        elif m.date < target_date_str:
            marks_before.append(m)

    today_active: list[MarkEntry] = [
        m for m in today_marks_all if str(m.id) not in excluded
    ]

    for idx, hm in enumerate(extra_marks or []):
        today_active.append(
            MarkEntry(
                id=f"extra-rating-{idx}",
                subject_id=hm.subject_id or 0,
                subject_name=hm.subject_name or "Дополнительная оценка",
                value=str(int(hm.value)) if hm.value.is_integer() else str(hm.value),
                numeric_value=float(hm.value),
                weight=hm.weight,
                date=target_date_str,
                control_form_name="Планируемая оценка",
                is_today=True,
                is_hypothetical=True,
            )
        )

    before_avg, _, w_before, s_before, _ = calc_weighted_stats(marks_before)
    today_avg_only, _, w_today, s_today, _ = calc_weighted_stats(today_active)
    with_today_avg, _, _, _, _ = calc_weighted_stats([*marks_before, *today_active])

    me_today_row = next((r for r in class_rows if r.is_me), None)
    official_avg = me_today_row.average_mark_five if me_today_row else None
    current_place = me_today_row.position if me_today_row else None

    if official_avg is not None:
        current_avg = round(official_avg, 2)
        if w_today == 0:
            tomorrow_avg = current_avg
        elif w_before > 0:
            tomorrow_avg = round((official_avg * w_before + s_today) / (w_before + w_today), 2)
        else:
            tomorrow_avg = today_avg_only
    else:
        current_avg = before_avg
        tomorrow_avg = with_today_avg

    avg_delta: float | None = None
    if current_avg is not None and tomorrow_avg is not None:
        avg_delta = round(tomorrow_avg - current_avg, 2)

    if class_rows:
        today_table = sorted(class_rows, key=lambda r: (r.position, -r.average_mark_five, not r.is_me))
        other_students = [
            ClassmateRankRow(
                position=r.position,
                average_mark_five=r.average_mark_five,
                is_me=False,
                trend=r.trend,
                previous_position=r.position,
            )
            for r in today_table
            if not r.is_me
        ]
        if tomorrow_avg is not None:
            tomorrow_candidates = [
                *other_students,
                ClassmateRankRow(
                    position=0,
                    average_mark_five=tomorrow_avg,
                    is_me=True,
                    previous_position=current_place,
                ),
            ]
            tomorrow_table = assign_competition_ranks(tomorrow_candidates)
        else:
            tomorrow_table = today_table
    else:
        today_table = []
        tomorrow_table = []

    me_tomorrow_row = next((r for r in tomorrow_table if r.is_me), None)
    tomorrow_place = me_tomorrow_row.position if me_tomorrow_row else None

    place_delta: int | None = None
    if current_place is not None and tomorrow_place is not None:
        place_delta = current_place - tomorrow_place

    subject_impacts = _build_subject_impacts(
        marks_before=marks_before,
        today_active=today_active,
        official_subject_ranks=official_subject_ranks or {},
    )

    return TomorrowRatingSummary(
        period_key=period_key,  # type: ignore[arg-type]
        period_label=period_label,
        period_from=period_from_str or "",
        period_to=target_date_str,
        rating_date=target_date_str,
        target_date=target_date_str,
        source=source,  # type: ignore[arg-type]
        rating_api_note=rating_api_note,
        total_students=len(today_table),
        current_place=current_place,
        current_avg=current_avg,
        tomorrow_place=tomorrow_place,
        tomorrow_avg=tomorrow_avg,
        place_delta=place_delta,
        avg_delta=avg_delta,
        today_marks=today_active,
        weight_before_today=w_before,
        weight_today=w_today,
        marks_period_avg_before_today=before_avg,
        marks_period_avg_with_today=with_today_avg,
        class_table_today=today_table,
        class_table_tomorrow=tomorrow_table,
        subject_impacts=subject_impacts,
    )


def build_both_tomorrow_ratings(
    *,
    marks: list[MarkEntry],
    today: date,
    month_class_rows: list[ClassmateRankRow],
    year_class_rows: list[ClassmateRankRow],
    month_subject_ranks: dict[int, tuple[float | None, int | None]] | None = None,
    year_subject_ranks: dict[int, tuple[float | None, int | None]] | None = None,
    source: str = "mes_api",
    rating_api_note: str | None = None,
    extra_marks: list[HypotheticalMark] | None = None,
    excluded_today_mark_ids: set[str] | None = None,
) -> tuple[TomorrowRatingSummary, TomorrowRatingSummary]:
    """
    Строит оба рейтинга МЭШ на завтра:
    1) за месяц (за прошедшие 30 дней)
    2) за год (с начала учебного года — 1 сентября)
    """
    today_str = today.strftime("%Y-%m-%d")
    month_from_str = (today - timedelta(days=30)).strftime("%Y-%m-%d")
    year_from_str = default_academic_period_start(today).strftime("%Y-%m-%d")

    effective_month_rows = month_class_rows
    effective_year_rows = year_class_rows
    effective_month_source = source
    effective_year_source = source
    month_note = rating_api_note
    year_note = rating_api_note

    # Если МЭШ API вернул одинаковую таблицу для обоих запросов (эндпоинт без разделения периода),
    # привязываем официальную таблицу к тому периоду, чей балл до сегодняшнего дня совпадает с ней.
    if month_class_rows and year_class_rows and month_class_rows == year_class_rows and source == "mes_api":
        m_before_marks = [
            m for m in marks
            if m.numeric_value is not None and month_from_str <= m.date < today_str
        ]
        y_before_marks = [
            m for m in marks
            if m.numeric_value is not None and year_from_str <= m.date < today_str
        ]
        m_before_avg, _, _, _, _ = calc_weighted_stats(m_before_marks)
        y_before_avg, _, _, _, _ = calc_weighted_stats(y_before_marks)
        me_row = next((r for r in month_class_rows if r.is_me), None)
        official_avg = me_row.average_mark_five if me_row else None

        if official_avg is not None and m_before_avg is not None and y_before_avg is not None:
            diff_m = abs(official_avg - m_before_avg)
            diff_y = abs(official_avg - y_before_avg)
            if diff_y + 0.02 < diff_m:
                effective_month_rows = []
                effective_month_source = "calculated_fallback"
                month_note = "Официальный API МЭШ вернул годовой рейтинг — месячный рейтинг (30 дней) рассчитан точно по вашим оценкам."
            elif diff_m + 0.02 < diff_y:
                effective_year_rows = []
                effective_year_source = "calculated_fallback"
                year_note = "Официальный API МЭШ вернул месячный рейтинг — годовой рейтинг (с 1 сентября) рассчитан точно по вашим оценкам."

    month_summary = calculate_tomorrow_rating(
        marks=marks,
        target_date_str=today_str,
        class_rows=effective_month_rows,
        official_subject_ranks=month_subject_ranks,
        source=effective_month_source,
        rating_api_note=month_note,
        extra_marks=extra_marks,
        excluded_today_mark_ids=excluded_today_mark_ids,
        period_key="month",
        period_label="За месяц (прошедшие 30 дней)",
        period_from_str=month_from_str,
    )
    year_summary = calculate_tomorrow_rating(
        marks=marks,
        target_date_str=today_str,
        class_rows=effective_year_rows,
        official_subject_ranks=year_subject_ranks,
        source=effective_year_source,
        rating_api_note=year_note,
        extra_marks=extra_marks,
        excluded_today_mark_ids=excluded_today_mark_ids,
        period_key="year",
        period_label="За год (с начала учебного года)",
        period_from_str=year_from_str,
    )
    return month_summary, year_summary


def _build_subject_impacts(
    *,
    marks_before: list[MarkEntry],
    today_active: list[MarkEntry],
    official_subject_ranks: dict[int, tuple[float | None, int | None]],
) -> list[SubjectRatingImpact]:
    today_by_subj: dict[tuple[int, str], list[MarkEntry]] = defaultdict(list)
    for m in today_active:
        today_by_subj[(m.subject_id, m.subject_name)].append(m)

    before_by_subj: dict[int, list[MarkEntry]] = defaultdict(list)
    for m in marks_before:
        before_by_subj[m.subject_id].append(m)

    impacts: list[SubjectRatingImpact] = []
    for (subj_id, subj_name), t_marks in today_by_subj.items():
        b_marks = before_by_subj.get(subj_id, [])
        avg_before, _, w_before, _, _ = calc_weighted_stats(b_marks)
        _, _, w_today, s_today, _ = calc_weighted_stats(t_marks)
        avg_with, _, _, _, _ = calc_weighted_stats([*b_marks, *t_marks])

        off_avg, off_place = official_subject_ranks.get(subj_id, (None, None))
        base_avg = off_avg if off_avg is not None else avg_before

        if base_avg is not None and w_before > 0 and w_today > 0:
            projected_avg = round((base_avg * w_before + s_today) / (w_before + w_today), 2)
        else:
            projected_avg = avg_with

        delta = round(projected_avg - base_avg, 2) if (base_avg is not None and projected_avg is not None) else None

        impacts.append(
            SubjectRatingImpact(
                subject_id=subj_id,
                subject_name=subj_name,
                today_marks=t_marks,
                avg_before_today=base_avg,
                avg_with_today=projected_avg,
                delta=delta,
                official_subject_avg=off_avg,
                official_subject_place=off_place,
            )
        )

    impacts.sort(key=lambda item: item.subject_name.lower())
    return impacts


def calculate_subject_rating_forecast(
    *,
    subject_marks_year: list[MarkEntry],
    added_marks: list[HypotheticalMark],
    today_str: str,
    period_key: str,
    period_label: str,
    period_from_str: str,
    class_rows: list[ClassmateRankRow],
    fallback_avg: float | None = None,
    fallback_place: int | None = None,
    source: str = "mes_api",
    note: str | None = None,
) -> SubjectRatingForecast:
    """Рассчитывает текущий рейтинг по одному предмету и прогноз с учётом сегодняшних и добавленных оценок."""
    marks_before: list[MarkEntry] = []
    marks_today: list[MarkEntry] = []

    for m in subject_marks_year:
        if m.numeric_value is None:
            continue
        if m.date < period_from_str:
            continue
        if m.date == today_str:
            marks_today.append(m)
        elif m.date < today_str:
            marks_before.append(m)

    added_entries = [
        MarkEntry(
            id=f"subj-hyp-{idx}",
            subject_id=m.subject_id or 0,
            subject_name=m.subject_name or "",
            value=str(int(m.value)) if m.value.is_integer() else str(m.value),
            numeric_value=float(m.value),
            weight=m.weight,
            date=today_str,
            is_today=True,
            is_hypothetical=True,
        )
        for idx, m in enumerate(added_marks)
    ]

    future_marks = [*marks_today, *added_entries]
    before_avg, _, w_before, _, _ = calc_weighted_stats(marks_before)
    future_avg_only, _, w_future, s_future, _ = calc_weighted_stats(future_marks)
    all_avg, _, _, _, _ = calc_weighted_stats([*marks_before, *future_marks])

    me_row = next((r for r in class_rows if r.is_me), None)
    official_avg = me_row.average_mark_five if me_row else fallback_avg
    current_place = me_row.position if me_row else fallback_place

    if official_avg is not None:
        current_avg = round(official_avg, 2)
        if w_future == 0:
            projected_avg = current_avg
        elif w_before > 0:
            projected_avg = round((official_avg * w_before + s_future) / (w_before + w_future), 2)
        else:
            projected_avg = future_avg_only
    else:
        current_avg = before_avg
        projected_avg = all_avg

    projected_place: int | None = None
    today_table = (
        sorted(class_rows, key=lambda r: (r.position, -r.average_mark_five, not r.is_me))
        if class_rows
        else []
    )
    projected_class_rows: list[ClassmateRankRow] = []

    if class_rows and projected_avg is not None:
        others = [
            ClassmateRankRow(
                position=r.position,
                average_mark_five=r.average_mark_five,
                is_me=False,
                previous_position=r.position,
            )
            for r in today_table
            if not r.is_me
        ]
        projected_class_rows = assign_competition_ranks(
            [
                *others,
                ClassmateRankRow(
                    position=0,
                    average_mark_five=projected_avg,
                    is_me=True,
                    previous_position=current_place,
                ),
            ]
        )
        me_after = next((r for r in projected_class_rows if r.is_me), None)
        projected_place = me_after.position if me_after else None

    place_delta: int | None = None
    if current_place is not None and projected_place is not None:
        place_delta = current_place - projected_place

    avg_delta: float | None = None
    if current_avg is not None and projected_avg is not None:
        avg_delta = round(projected_avg - current_avg, 2)

    return SubjectRatingForecast(
        period_key=period_key,  # type: ignore[arg-type]
        period_label=period_label,
        period_from=period_from_str,
        period_to=today_str,
        source=source,  # type: ignore[arg-type]
        total_students=len(today_table),
        current_place=current_place,
        current_avg=current_avg,
        projected_place=projected_place,
        projected_avg=projected_avg,
        place_delta=place_delta,
        avg_delta=avg_delta,
        today_marks_count=len(marks_today),
        added_marks_count=len(added_entries),
        weight_before=w_before,
        weight_added=w_future,
        class_rows=today_table,
        projected_class_rows=projected_class_rows,
        note=note,
    )


def build_both_subject_ratings(
    *,
    subject_marks_year: list[MarkEntry],
    added_marks: list[HypotheticalMark],
    today: date,
    month_rows: list[ClassmateRankRow],
    year_rows: list[ClassmateRankRow],
    fallback_month_avg: float | None = None,
    fallback_month_place: int | None = None,
    fallback_year_avg: float | None = None,
    fallback_year_place: int | None = None,
    source: str = "mes_api",
) -> tuple[SubjectRatingForecast, SubjectRatingForecast]:
    """Строит рейтинг по предмету за месяц (30 дней) и за всё время (с начала учебного года)."""
    today_str = today.strftime("%Y-%m-%d")
    month_from_str = (today - timedelta(days=30)).strftime("%Y-%m-%d")
    year_from_str = default_academic_period_start(today).strftime("%Y-%m-%d")

    eff_month_rows = month_rows
    eff_year_rows = year_rows
    eff_month_source = source
    eff_year_source = source
    eff_fb_month_avg = fallback_month_avg
    eff_fb_month_place = fallback_month_place
    eff_fb_year_avg = fallback_year_avg
    eff_fb_year_place = fallback_year_place
    month_note: str | None = None
    year_note: str | None = None

    if month_rows and year_rows and month_rows == year_rows and source == "mes_api":
        m_before = [
            m for m in subject_marks_year
            if m.numeric_value is not None and month_from_str <= m.date < today_str
        ]
        y_before = [
            m for m in subject_marks_year
            if m.numeric_value is not None and year_from_str <= m.date < today_str
        ]
        m_avg, _, _, _, _ = calc_weighted_stats(m_before)
        y_avg, _, _, _, _ = calc_weighted_stats(y_before)
        me_row = next((r for r in month_rows if r.is_me), None)
        off_avg = me_row.average_mark_five if me_row else None

        if off_avg is not None and m_avg is not None and y_avg is not None:
            if abs(off_avg - y_avg) + 0.02 < abs(off_avg - m_avg):
                eff_month_rows = []
                eff_month_source = "calculated_fallback"
                eff_fb_month_avg = None
                eff_fb_month_place = None
                month_note = "МЭШ API вернул годовой рейтинг предмета; месячный рассчитан по оценкам за 30 дней."
            elif abs(off_avg - m_avg) + 0.02 < abs(off_avg - y_avg):
                eff_year_rows = []
                eff_year_source = "calculated_fallback"
                eff_fb_year_avg = None
                eff_fb_year_place = None
                year_note = "МЭШ API вернул месячный рейтинг предмета; годовой рассчитан по оценкам с 1 сентября."

    month_forecast = calculate_subject_rating_forecast(
        subject_marks_year=subject_marks_year,
        added_marks=added_marks,
        today_str=today_str,
        period_key="month",
        period_label="За месяц (30 дней)",
        period_from_str=month_from_str,
        class_rows=eff_month_rows,
        fallback_avg=eff_fb_month_avg,
        fallback_place=eff_fb_month_place,
        source=eff_month_source if eff_month_rows or eff_fb_month_avg is not None else "calculated_fallback",
        note=month_note,
    )
    year_forecast = calculate_subject_rating_forecast(
        subject_marks_year=subject_marks_year,
        added_marks=added_marks,
        today_str=today_str,
        period_key="year",
        period_label="За всё время (с 1 сентября)",
        period_from_str=year_from_str,
        class_rows=eff_year_rows,
        fallback_avg=eff_fb_year_avg,
        fallback_place=eff_fb_year_place,
        source=eff_year_source if eff_year_rows or eff_fb_year_avg is not None else "calculated_fallback",
        note=year_note,
    )
    return month_forecast, year_forecast
