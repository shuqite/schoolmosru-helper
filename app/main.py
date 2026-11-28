from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from schoolmospy.utils.exceptions import APIError, AuthError

from app.calculator import (
    build_both_subject_ratings,
    build_both_tomorrow_ratings,
    build_subject_summaries,
    calc_weighted_stats,
    default_academic_period_start,
    moscow_today,
    simulate_subject_marks,
)
from app.demo_data import (
    get_demo_children,
    get_demo_class_ratings,
    get_demo_marks,
    get_demo_subject_class_ratings,
)
from app.models import (
    DashboardRequest,
    DashboardResponse,
    RecalculateRatingsRequest,
    RecalculateRatingsResponse,
    SimulateSubjectRequest,
    SimulateSubjectResponse,
    SubjectRatingRequest,
    SubjectRatingResponse,
)
from app.mos_client import MosRatingService, children_to_infos

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="SchoolMos Helper",
    description="Калькулятор оценок и прогноз рейтинга МЭШ на следующий день на базе schoolmospy",
    version="1.1.0",
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/simulate-subject", response_model=SimulateSubjectResponse)
async def api_simulate_subject(payload: SimulateSubjectRequest) -> SimulateSubjectResponse:
    """Мгновенный пересчёт среднего балла по предмету при добавлении оценок."""
    return simulate_subject_marks(payload.existing_marks, payload.added_marks)


@app.post("/api/subject-rating", response_model=SubjectRatingResponse)
async def api_subject_rating(payload: SubjectRatingRequest) -> SubjectRatingResponse:
    """Возвращает рейтинг по предмету за месяц (30 дней) и за всё время с прогнозом."""
    today = moscow_today()
    source = "demo" if payload.demo else "mes_api"
    effective_marks_year = payload.subject_marks_year

    if payload.demo and not effective_marks_year:
        year_start = default_academic_period_start(today)
        effective_marks_year = [
            m
            for m in get_demo_marks(today=today, from_date=year_start, to_date=today)
            if m.subject_id == payload.subject_id
        ]

    if payload.cached_month_rows is not None and payload.cached_year_rows is not None:
        month_rows = payload.cached_month_rows
        year_rows = payload.cached_year_rows
        if not payload.demo and not month_rows and not year_rows:
            source = "calculated_fallback"
    elif payload.demo:
        month_rows, year_rows = get_demo_subject_class_ratings(
            effective_marks_year, payload.subject_id, today
        )
    else:
        token = (payload.token or "").strip()
        if not token:
            month_rows, year_rows, source = [], [], "calculated_fallback"
        else:
            service = MosRatingService(token=token, profile_id=payload.profile_id)
            try:
                profile = await service.fetch_profile()
                child = service.select_child(profile, child_id=payload.child_id)
                month_rows, year_rows, source = await service.fetch_both_subject_class_ratings(
                    child=child,
                    subject_id=payload.subject_id,
                    on_date=today,
                )
            except (AuthError, APIError, ValidationError, ValueError):
                month_rows, year_rows, source = [], [], "calculated_fallback"

    month_forecast, year_forecast = build_both_subject_ratings(
        subject_marks_year=effective_marks_year,
        added_marks=payload.added_marks,
        today=today,
        month_rows=month_rows,
        year_rows=year_rows,
        fallback_month_avg=payload.fallback_month_avg,
        fallback_month_place=payload.fallback_month_place,
        fallback_year_avg=payload.fallback_year_avg,
        fallback_year_place=payload.fallback_year_place,
        source=source,
    )
    return SubjectRatingResponse(
        subject_id=payload.subject_id,
        month=month_forecast,
        year=year_forecast,
    )


@app.post("/api/recalculate-ratings", response_model=RecalculateRatingsResponse)
async def api_recalculate_ratings(payload: RecalculateRatingsRequest) -> RecalculateRatingsResponse:
    """Мгновенно пересчитывает рейтинги за месяц и за год с учётом добавленных/исключённых оценок."""
    today = moscow_today()
    excluded_ids = {str(mid) for mid in payload.excluded_today_mark_ids}
    rating_month, rating_year = build_both_tomorrow_ratings(
        marks=payload.all_marks_year,
        today=today,
        month_class_rows=payload.official_class_rows_month,
        year_class_rows=payload.official_class_rows_year,
        month_subject_ranks=payload.subject_official_ranks_month,
        year_subject_ranks=payload.subject_official_ranks_year,
        source=payload.rating_source,
        rating_api_note=payload.rating_api_note,
        extra_marks=payload.extra_marks,
        excluded_today_mark_ids=excluded_ids,
    )
    return RecalculateRatingsResponse(
        tomorrow_rating_month=rating_month,
        tomorrow_rating_year=rating_year,
    )


@app.post("/api/dashboard", response_model=DashboardResponse)
async def api_dashboard(payload: DashboardRequest) -> DashboardResponse:
    """Загружает оценки и оба рейтинга ученика (за месяц и за год) через schoolmospy."""
    today = moscow_today()
    today_str = today.strftime("%Y-%m-%d")
    year_start = default_academic_period_start(today)
    from_date = payload.from_date or year_start
    to_date = payload.to_date or today

    if from_date > to_date:
        raise HTTPException(
            status_code=400,
            detail="Дата начала периода не может быть позже даты окончания.",
        )

    fetch_from = min(from_date, year_start)
    fetch_to = max(to_date, today)
    from_str = from_date.strftime("%Y-%m-%d")
    to_str = to_date.strftime("%Y-%m-%d")
    excluded_ids = {str(mid) for mid in payload.excluded_today_mark_ids}

    if payload.demo:
        children = get_demo_children()
        selected_child = children[0]
        all_marks = get_demo_marks(today=today, from_date=fetch_from, to_date=fetch_to)
        month_rows, year_rows, month_subj_ranks, year_subj_ranks = get_demo_class_ratings(
            all_marks, today
        )
        rating_source = "demo"
        rating_note = "Демо-режим: показаны примерные оценки и оба рейтинга класса (за 30 дней и с 1 сентября)."
    else:
        token = (payload.token or "").strip()
        if not token:
            raise HTTPException(
                status_code=400,
                detail="Укажите токен school.mos.ru или включите демо-режим.",
            )

        service = MosRatingService(token=token, profile_id=payload.profile_id)
        try:
            profile = await service.fetch_profile()
            child = service.select_child(profile, child_id=payload.child_id)
            children = children_to_infos(profile)
            selected_child = next((c for c in children if c.id == child.id), children[0])

            all_marks = await service.fetch_marks(
                student_id=child.id,
                from_date=fetch_from,
                to_date=fetch_to,
                today_str=today_str,
            )
            (
                month_rows,
                year_rows,
                month_subj_ranks,
                year_subj_ranks,
                rating_source,
                rating_note,
            ) = await service.fetch_both_class_and_subject_ratings(child=child, on_date=today)
        except AuthError as exc:
            raise HTTPException(
                status_code=401,
                detail="Неверный или просроченный токен school.mos.ru. Обновите токен в браузере.",
            ) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except ValidationError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Неожиданный формат ответа от API МЭШ: {exc}",
            ) from exc
        except APIError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Ошибка обращения к API МЭШ: {exc}",
            ) from exc

    period_marks = [m for m in all_marks if from_str <= m.date <= to_str]
    subjects = build_subject_summaries(period_marks)
    overall_avg, _, _, _, numeric_total = calc_weighted_stats(period_marks)

    rating_month, rating_year = build_both_tomorrow_ratings(
        marks=all_marks,
        today=today,
        month_class_rows=month_rows,
        year_class_rows=year_rows,
        month_subject_ranks=month_subj_ranks,
        year_subject_ranks=year_subj_ranks,
        source=rating_source,
        rating_api_note=rating_note,
        extra_marks=payload.extra_marks,
        excluded_today_mark_ids=excluded_ids,
    )

    return DashboardResponse(
        demo=payload.demo,
        from_date=from_str,
        to_date=to_str,
        today_date=today_str,
        selected_child=selected_child,
        children=children,
        subjects=subjects,
        all_marks_year=all_marks,
        official_class_rows_month=month_rows,
        official_class_rows_year=year_rows,
        subject_official_ranks_month=month_subj_ranks,
        subject_official_ranks_year=year_subj_ranks,
        rating_source=rating_source,  # type: ignore[arg-type]
        rating_api_note=rating_note,
        overall_weighted_avg=overall_avg,
        total_marks_count=numeric_total,
        tomorrow_rating_month=rating_month,
        tomorrow_rating_year=rating_year,
    )
