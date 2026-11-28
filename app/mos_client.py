from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from schoolmospy import BasicClient, StudentClient
from schoolmospy.utils.exceptions import APIError

from app.calculator import default_academic_period_start, moscow_today, normalize_mark_item
from app.models import ChildInfo, ClassmateRankRow, MarkEntry

logger = logging.getLogger(__name__)


class TolerantGrade(BaseModel):
    model_config = ConfigDict(extra="ignore")

    origin: str | None = None
    five: float | None = None
    ten: float | None = None
    hundred: float | None = None


class TolerantValue(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str | None = None
    nmax: float | None = None
    grade: TolerantGrade | None = None
    grade_system_id: int | None = None
    grade_system_type: str | None = None


class TolerantMarkItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    value: str = ""
    values: list[TolerantValue] = Field(default_factory=list)
    comment: str | None = None
    weight: int | None = 1
    point_date: Any = None
    control_form_name: str | None = None
    comment_exists: bool = False
    created_at: str | None = None
    updated_at: str | None = None
    criteria: Any = None
    date: str | None = None
    subject_name: str
    subject_id: int
    has_files: bool = False
    is_point: bool = False
    is_exam: bool = False
    original_grade_system_type: str | None = None


class TolerantMarks(BaseModel):
    model_config = ConfigDict(extra="ignore")

    payload: list[TolerantMarkItem] = Field(default_factory=list)


class TolerantSchool(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    name: str
    short_name: str | None = None


class TolerantChild(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    last_name: str
    first_name: str
    middle_name: str | None = None
    school: TolerantSchool
    class_name: str
    class_unit_id: int
    contingent_guid: str


class TolerantProfile(BaseModel):
    model_config = ConfigDict(extra="ignore")

    children: list[TolerantChild] = Field(default_factory=list)


def _child_to_info(child: Any) -> ChildInfo:
    parts = [child.last_name, child.first_name, getattr(child, "middle_name", None) or ""]
    full_name = " ".join(p for p in parts if p).strip()
    return ChildInfo(
        id=child.id,
        full_name=full_name,
        class_name=child.class_name,
        class_unit_id=child.class_unit_id,
        school_name=child.school.short_name or child.school.name,
        contingent_guid=child.contingent_guid,
    )


class MosRatingService:
    """Обёртка над schoolmospy для получения оценок, профиля и рейтинга МЭШ."""

    def __init__(self, token: str, profile_id: int | None = None) -> None:
        self.token = token
        self.profile_id = profile_id
        self.client = StudentClient(token=token, profile_id=profile_id)

    async def fetch_profile(self) -> TolerantProfile:
        return await self.client.get("/api/family/web/v1/profile", TolerantProfile)

    def select_child(self, profile: Any, child_id: int | None = None) -> Any:
        if not profile.children:
            raise ValueError("В профиле МЭШ не найдено ни одного ученика (children пуст).")

        target_id = child_id or self.profile_id
        if target_id:
            for child in profile.children:
                if child.id == target_id:
                    return child
        return profile.children[0]

    async def fetch_marks(
        self,
        student_id: int,
        from_date: date,
        to_date: date,
        today_str: str,
    ) -> list[MarkEntry]:
        self.client.profile_id = student_id
        from_dt = datetime.combine(from_date, time.min)
        to_dt = datetime.combine(to_date, time.min)
        marks_resp = await self.client.get(
            "/api/family/web/v1/marks",
            TolerantMarks,
            params={
                "from": from_dt.strftime("%Y-%m-%d"),
                "to": to_dt.strftime("%Y-%m-%d"),
                "student_id": student_id,
            },
        )
        return [normalize_mark_item(item, today_str) for item in marks_resp.payload]

    async def _fetch_rating_for_range(
        self,
        *,
        rating_client: BasicClient,
        child: Any,
        rating_headers: dict[str, str],
        begin_date: str,
        end_date: str,
    ) -> tuple[list[ClassmateRankRow], dict[int, tuple[float | None, int | None]]]:
        """Запрашивает рейтинг класса и предметов с учётом диапазона дат и fallback на date."""
        try:
            raw_class_data = await rating_client.get(
                "/api/ej/rating/v1/rank/class",
                params={
                    "personId": child.contingent_guid,
                    "beginDate": begin_date,
                    "endDate": end_date,
                },
                headers=rating_headers,
            )
        except APIError:
            raw_class_data = await rating_client.get(
                "/api/ej/rating/v1/rank/class",
                params={
                    "personId": child.contingent_guid,
                    "date": end_date,
                },
                headers=rating_headers,
            )

        raw_subjects_data: Any = None
        try:
            raw_subjects_data = await rating_client.get(
                "/api/ej/rating/v1/rank/subjects",
                params={
                    "personId": child.contingent_guid,
                    "beginDate": begin_date,
                    "endDate": end_date,
                },
                headers=rating_headers,
            )
        except APIError:
            try:
                raw_subjects_data = await rating_client.get(
                    "/api/ej/rating/v1/rank/subjects",
                    params={
                        "personId": child.contingent_guid,
                        "date": end_date,
                    },
                    headers=rating_headers,
                )
            except APIError as subj_err:
                logger.debug("Не удалось получить предметный рейтинг: %s", subj_err)

        return _parse_class_rating_rows(raw_class_data, child.contingent_guid), _parse_subject_ranks(raw_subjects_data)

    async def fetch_both_class_and_subject_ratings(
        self,
        child: Any,
        on_date: date | None = None,
    ) -> tuple[
        list[ClassmateRankRow],
        list[ClassmateRankRow],
        dict[int, tuple[float | None, int | None]],
        dict[int, tuple[float | None, int | None]],
        str,
        str | None,
    ]:
        """
        Получает рейтинги класса и предметов за месяц (30 дней) и за учебный год
        через МЭШ API с использованием BasicClient из schoolmospy.
        """
        ref_date = on_date or moscow_today()
        target_date = ref_date.strftime("%Y-%m-%d")
        month_begin = (ref_date - timedelta(days=30)).strftime("%Y-%m-%d")
        year_begin = default_academic_period_start(ref_date).strftime("%Y-%m-%d")

        access_token = self.client.access_token or self.token
        rating_headers: dict[str, str] = {
            "X-mes-subsystem": "familymp",
            "client-type": "diary-mobile",
            "Profile-Id": str(child.id),
        }
        if access_token:
            rating_headers["Auth-Token"] = access_token

        last_error: str | None = None
        for base_url in ("https://school.mos.ru", "https://dnevnik.mos.ru"):
            rating_client = BasicClient(
                base_url=base_url,
                token=self.token,
                profile_id=child.id,
            )
            try:
                month_rows, month_subj = await self._fetch_rating_for_range(
                    rating_client=rating_client,
                    child=child,
                    rating_headers=rating_headers,
                    begin_date=month_begin,
                    end_date=target_date,
                )
                year_rows, year_subj = await self._fetch_rating_for_range(
                    rating_client=rating_client,
                    child=child,
                    rating_headers=rating_headers,
                    begin_date=year_begin,
                    end_date=target_date,
                )
                if month_rows or year_rows:
                    return month_rows, year_rows, month_subj, year_subj, "mes_api", None
            except APIError as err:
                last_error = str(err)
                logger.debug("Ошибка запроса рейтинга с %s: %s", base_url, err)

        note = (
            "Не удалось получить официальный рейтинг класса из МЭШ API "
            "(возможно, рейтинг отключён в настройках МЭШ или изменён эндпоинт). "
            "Показан расчёт на основе ваших оценок."
        )
        if last_error:
            note = f"{note} ({last_error})"
        return [], [], {}, {}, "calculated_fallback", note

    async def _fetch_subject_class_for_range(
        self,
        *,
        rating_client: BasicClient,
        child: Any,
        subject_id: int,
        rating_headers: dict[str, str],
        begin_date: str,
        end_date: str,
    ) -> list[ClassmateRankRow]:
        try:
            raw = await rating_client.get(
                "/api/ej/rating/v1/rank/class",
                params={
                    "personId": child.contingent_guid,
                    "classUnitId": child.class_unit_id,
                    "subjectId": subject_id,
                    "beginDate": begin_date,
                    "endDate": end_date,
                },
                headers=rating_headers,
            )
        except APIError:
            raw = await rating_client.get(
                "/api/ej/rating/v1/rank/class",
                params={
                    "personId": child.contingent_guid,
                    "classUnitId": child.class_unit_id,
                    "subjectId": subject_id,
                    "date": end_date,
                },
                headers=rating_headers,
            )
        return _parse_class_rating_rows(raw, child.contingent_guid)

    async def fetch_both_subject_class_ratings(
        self,
        child: Any,
        subject_id: int,
        on_date: date | None = None,
    ) -> tuple[list[ClassmateRankRow], list[ClassmateRankRow], str]:
        """Получает рейтинг класса по конкретному предмету за месяц (30 дней) и за год."""
        ref_date = on_date or moscow_today()
        target_date = ref_date.strftime("%Y-%m-%d")
        month_begin = (ref_date - timedelta(days=30)).strftime("%Y-%m-%d")
        year_begin = default_academic_period_start(ref_date).strftime("%Y-%m-%d")

        access_token = self.client.access_token or self.token
        rating_headers: dict[str, str] = {
            "X-mes-subsystem": "familymp",
            "client-type": "diary-mobile",
            "Profile-Id": str(child.id),
        }
        if access_token:
            rating_headers["Auth-Token"] = access_token

        for base_url in ("https://school.mos.ru", "https://dnevnik.mos.ru"):
            rating_client = BasicClient(
                base_url=base_url,
                token=self.token,
                profile_id=child.id,
            )
            try:
                month_rows = await self._fetch_subject_class_for_range(
                    rating_client=rating_client,
                    child=child,
                    subject_id=subject_id,
                    rating_headers=rating_headers,
                    begin_date=month_begin,
                    end_date=target_date,
                )
                year_rows = await self._fetch_subject_class_for_range(
                    rating_client=rating_client,
                    child=child,
                    subject_id=subject_id,
                    rating_headers=rating_headers,
                    begin_date=year_begin,
                    end_date=target_date,
                )
                if month_rows or year_rows:
                    return month_rows, year_rows, "mes_api"
            except APIError as err:
                logger.debug("Ошибка запроса предметного рейтинга с %s: %s", base_url, err)

        return [], [], "calculated_fallback"


def _parse_class_rating_rows(raw_data: Any, contingent_guid: str) -> list[ClassmateRankRow]:
    if not isinstance(raw_data, list):
        return []

    rows: list[ClassmateRankRow] = []
    for item in raw_data:
        if not isinstance(item, dict):
            continue
        rank = item.get("rank") or {}
        avg = rank.get("averageMarkFive")
        place = rank.get("rankPlace")
        if avg is None or place is None:
            continue
        prev = item.get("previousRank") or {}
        person_id = item.get("personId")
        rows.append(
            ClassmateRankRow(
                position=int(place),
                average_mark_five=round(float(avg), 2),
                is_me=bool(person_id and str(person_id).lower() == contingent_guid.lower()),
                trend=rank.get("trend"),
                previous_position=prev.get("rankPlace"),
            )
        )
    return rows


def _parse_subject_ranks(raw_data: Any) -> dict[int, tuple[float | None, int | None]]:
    result: dict[int, tuple[float | None, int | None]] = {}
    if not isinstance(raw_data, list):
        return result
    for item in raw_data:
        if not isinstance(item, dict):
            continue
        subj_id = item.get("subjectId")
        rank = item.get("rank") or {}
        if subj_id is None:
            continue
        avg = rank.get("averageMarkFive")
        place = rank.get("rankPlace")
        result[int(subj_id)] = (
            round(float(avg), 2) if avg is not None else None,
            int(place) if place is not None else None,
        )
    return result


def children_to_infos(profile: Any) -> list[ChildInfo]:
    return [_child_to_info(c) for c in profile.children]
