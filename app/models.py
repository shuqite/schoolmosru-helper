from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class MarkEntry(BaseModel):
    """Нормализованная оценка ученика (из schoolmospy MarkItem или виртуальная)."""

    id: int | str
    subject_id: int
    subject_name: str
    value: str
    numeric_value: float | None = None
    weight: int = Field(default=1, ge=1)
    date: str
    control_form_name: str = ""
    comment: str = ""
    is_point: bool = False
    is_exam: bool = False
    is_today: bool = False
    is_hypothetical: bool = False


class HypotheticalMark(BaseModel):
    """Гипотетическая оценка, добавляемая пользователем для расчёта."""

    value: float = Field(ge=1.0, le=5.0)
    weight: int = Field(default=1, ge=1, le=10)
    subject_id: int | None = None
    subject_name: str | None = None


class SubjectSummary(BaseModel):
    """Сводка оценок и среднего балла по одному предмету."""

    subject_id: int
    subject_name: str
    marks: list[MarkEntry]
    weighted_average: float | None
    simple_average: float | None
    total_weight: int
    numeric_count: int
    weighted_sum: float
    today_marks_count: int = 0


class SimulateSubjectRequest(BaseModel):
    """Запрос на симуляцию изменения среднего балла по предмету."""

    existing_marks: list[MarkEntry] = Field(default_factory=list)
    added_marks: list[HypotheticalMark] = Field(default_factory=list)


class TargetGoalHint(BaseModel):
    """Подсказка: сколько оценок нужно до целевого балла."""

    target: float
    needed_fives_weight_1: int | None
    reachable: bool


class SimulateSubjectResponse(BaseModel):
    """Результат симуляции среднего балла по предмету."""

    current_weighted_avg: float | None
    new_weighted_avg: float | None
    delta: float | None
    current_simple_avg: float | None
    new_simple_avg: float | None
    current_total_weight: int
    new_total_weight: int
    rounded_current: int | None
    rounded_new: int | None
    goal_hints: list[TargetGoalHint] = Field(default_factory=list)


class ClassmateRankRow(BaseModel):
    """Обезличенная строка рейтинга ученика в классе."""

    position: int
    average_mark_five: float
    is_me: bool = False
    trend: str | None = None
    previous_position: int | None = None


class SubjectRatingImpact(BaseModel):
    """Влияние сегодняшних оценок на рейтинг и средний балл по предмету."""

    subject_id: int
    subject_name: str
    today_marks: list[MarkEntry]
    avg_before_today: float | None
    avg_with_today: float | None
    delta: float | None
    official_subject_avg: float | None = None
    official_subject_place: int | None = None


class TomorrowRatingSummary(BaseModel):
    """Сравнение текущего рейтинга МЭШ и прогноза рейтинга на следующий день."""

    period_key: Literal["month", "year"] = "month"
    period_label: str = "За месяц (30 дней)"
    period_from: str = ""
    period_to: str = ""
    rating_date: str
    target_date: str
    source: Literal["mes_api", "calculated_fallback", "demo"]
    rating_api_note: str | None = None

    total_students: int
    current_place: int | None
    current_avg: float | None

    tomorrow_place: int | None
    tomorrow_avg: float | None
    place_delta: int | None
    avg_delta: float | None

    today_marks: list[MarkEntry]
    weight_before_today: int
    weight_today: int
    marks_period_avg_before_today: float | None = None
    marks_period_avg_with_today: float | None = None

    class_table_today: list[ClassmateRankRow] = Field(default_factory=list)
    class_table_tomorrow: list[ClassmateRankRow] = Field(default_factory=list)
    subject_impacts: list[SubjectRatingImpact] = Field(default_factory=list)


class ChildInfo(BaseModel):
    """Данные ученика из профиля schoolmospy."""

    id: int
    full_name: str
    class_name: str
    class_unit_id: int
    school_name: str
    contingent_guid: str


class DashboardRequest(BaseModel):
    """Параметры загрузки данных ученика (токен МЭШ или демо-режим)."""

    demo: bool = False
    token: str | None = None
    profile_id: int | None = None
    child_id: int | None = None
    from_date: date | None = None
    to_date: date | None = None
    extra_marks: list[HypotheticalMark] = Field(default_factory=list)
    excluded_today_mark_ids: list[int | str] = Field(default_factory=list)


class SubjectRatingForecast(BaseModel):
    """Рейтинг ученика по конкретному предмету (текущий и прогноз на завтра/с учётом добавленных оценок)."""

    period_key: Literal["month", "year"]
    period_label: str
    period_from: str
    period_to: str
    source: Literal["mes_api", "calculated_fallback", "demo"]
    total_students: int
    current_place: int | None
    current_avg: float | None
    projected_place: int | None
    projected_avg: float | None
    place_delta: int | None
    avg_delta: float | None
    today_marks_count: int = 0
    added_marks_count: int = 0
    weight_before: int = 0
    weight_added: int = 0
    class_rows: list[ClassmateRankRow] = Field(default_factory=list)
    projected_class_rows: list[ClassmateRankRow] = Field(default_factory=list)
    note: str | None = None


class SubjectRatingRequest(BaseModel):
    """Запрос расчёта предметного рейтинга (за месяц и за всё время)."""

    demo: bool = False
    token: str | None = None
    profile_id: int | None = None
    child_id: int | None = None
    subject_id: int
    subject_name: str = ""
    subject_marks_year: list[MarkEntry] = Field(default_factory=list)
    added_marks: list[HypotheticalMark] = Field(default_factory=list)
    cached_month_rows: list[ClassmateRankRow] | None = None
    cached_year_rows: list[ClassmateRankRow] | None = None
    fallback_month_avg: float | None = None
    fallback_month_place: int | None = None
    fallback_year_avg: float | None = None
    fallback_year_place: int | None = None


class SubjectRatingResponse(BaseModel):
    """Рейтинг по предмету за месяц (30 дней) и за всё время (с начала года)."""

    subject_id: int
    month: SubjectRatingForecast
    year: SubjectRatingForecast


class RecalculateRatingsRequest(BaseModel):
    """Быстрый пересчёт обоих рейтингов на завтра без повторных запросов к МЭШ API."""

    all_marks_year: list[MarkEntry] = Field(default_factory=list)
    official_class_rows_month: list[ClassmateRankRow] = Field(default_factory=list)
    official_class_rows_year: list[ClassmateRankRow] = Field(default_factory=list)
    subject_official_ranks_month: dict[int, tuple[float | None, int | None]] = Field(default_factory=dict)
    subject_official_ranks_year: dict[int, tuple[float | None, int | None]] = Field(default_factory=dict)
    rating_source: Literal["mes_api", "calculated_fallback", "demo"] = "mes_api"
    rating_api_note: str | None = None
    extra_marks: list[HypotheticalMark] = Field(default_factory=list)
    excluded_today_mark_ids: list[int | str] = Field(default_factory=list)


class RecalculateRatingsResponse(BaseModel):
    """Обновлённые рейтинги за месяц и за год."""

    tomorrow_rating_month: TomorrowRatingSummary
    tomorrow_rating_year: TomorrowRatingSummary


class DashboardResponse(BaseModel):
    """Полный ответ для отображения сайта."""

    demo: bool
    from_date: str
    to_date: str
    today_date: str
    selected_child: ChildInfo
    children: list[ChildInfo]
    subjects: list[SubjectSummary]
    all_marks_year: list[MarkEntry] = Field(default_factory=list)
    official_class_rows_month: list[ClassmateRankRow] = Field(default_factory=list)
    official_class_rows_year: list[ClassmateRankRow] = Field(default_factory=list)
    subject_official_ranks_month: dict[int, tuple[float | None, int | None]] = Field(default_factory=dict)
    subject_official_ranks_year: dict[int, tuple[float | None, int | None]] = Field(default_factory=dict)
    rating_source: Literal["mes_api", "calculated_fallback", "demo"] = "mes_api"
    rating_api_note: str | None = None
    overall_weighted_avg: float | None
    total_marks_count: int
    tomorrow_rating_month: TomorrowRatingSummary
    tomorrow_rating_year: TomorrowRatingSummary
