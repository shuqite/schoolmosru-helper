from __future__ import annotations

from datetime import date, timedelta

from schoolmospy.models.marks import Grade, MarkItem, Marks, Value

from app.calculator import calc_weighted_stats, normalize_mark_item
from app.models import ChildInfo, ClassmateRankRow, MarkEntry


def get_demo_children() -> list[ChildInfo]:
    return [
        ChildInfo(
            id=17234613,
            full_name="Алексеев Максим Дмитриевич",
            class_name="9А",
            class_unit_id=45210,
            school_name="ГБОУ Школа № 1535",
            contingent_guid="demo-guid-9a-maxim",
        )
    ]


def _make_mark_item(
    *,
    mark_id: int,
    subject_id: int,
    subject_name: str,
    val: int,
    weight: int,
    mark_date: date,
    control_form: str,
    comment: str = "",
) -> MarkItem:
    date_str = mark_date.strftime("%Y-%m-%d")
    return MarkItem(
        id=mark_id,
        value=str(val),
        values=[
            Value(
                name="5-балльная",
                nmax=5.0,
                grade=Grade(
                    origin=str(val),
                    five=float(val),
                    ten=float(val * 2),
                    hundred=float(val * 20),
                ),
                grade_system_id=1,
                grade_system_type="five",
            )
        ],
        comment=comment,
        weight=weight,
        point_date=None,
        control_form_name=control_form,
        comment_exists=bool(comment),
        created_at=f"{date_str}T12:15:00",
        updated_at=f"{date_str}T12:15:00",
        criteria=None,
        date=date_str,
        subject_name=subject_name,
        subject_id=subject_id,
        has_files=False,
        is_point=False,
        is_exam=False,
        original_grade_system_type="five",
    )


def get_demo_marks(today: date, from_date: date, to_date: date) -> list[MarkEntry]:
    """Создаёт реалистичный набор оценок за период, включая оценки за сегодняшний день."""
    raw_specs: list[tuple[int, str, int, int, int, str, str]] = [
        # Оценки старше 30 дней (учитываются в годовом рейтинге, но не в 30-дневном)
        (101, "Алгебра", 5, 3, 52, "Входная контрольная", ""),
        (102, "Русский язык", 5, 2, 49, "Сочинение", ""),
        (103, "Физика", 5, 2, 45, "Лабораторная работа", ""),
        (105, "История", 5, 2, 42, "Тест", ""),
        (106, "Английский язык", 5, 2, 38, "Аудирование", ""),
        (107, "Геометрия", 5, 2, 35, "Проверочная работа", ""),

        # Оценки за последние 30 дней и сегодня
        (101, "Алгебра", 4, 1, 24, "Работа на уроке", ""),
        (101, "Алгебра", 5, 2, 18, "Самостоятельная работа", "Квадратные уравнения"),
        (101, "Алгебра", 4, 3, 12, "Контрольная работа", "Немного поспешил в 4 задании"),
        (101, "Алгебра", 4, 1, 6, "Домашнее задание", ""),
        (101, "Алгебра", 5, 3, 0, "Контрольная работа", "Отлично!"),

        (102, "Русский язык", 4, 1, 22, "Работа на уроке", ""),
        (102, "Русский язык", 5, 2, 15, "Диктант", "Без ошибок"),
        (102, "Русский язык", 4, 2, 8, "Изложение", ""),
        (102, "Русский язык", 5, 1, 3, "Домашнее задание", ""),

        (103, "Физика", 4, 2, 20, "Лабораторная работа", ""),
        (103, "Физика", 3, 3, 14, "Контрольная работа", "Законы Ньютона"),
        (103, "Физика", 4, 1, 7, "Устный ответ", ""),
        (103, "Физика", 5, 2, 0, "Самостоятельная работа", "Хорошая работа у доски"),

        (104, "Информатика", 5, 1, 21, "Практическая работа", ""),
        (104, "Информатика", 5, 2, 10, "Тест", "Алгоритмы"),
        (104, "Информатика", 5, 2, 0, "Проверочная работа", "Python"),

        (105, "История", 4, 1, 19, "Устный ответ", ""),
        (105, "История", 5, 2, 9, "Проверочная работа", ""),
        (105, "История", 4, 1, 2, "Работа на уроке", ""),

        (106, "Английский язык", 5, 1, 23, "Словарный диктант", ""),
        (106, "Английский язык", 4, 2, 13, "Тест", "Passive Voice"),
        (106, "Английский язык", 5, 1, 5, "Аудирование", ""),

        (107, "Геометрия", 4, 2, 17, "Самостоятельная работа", ""),
        (107, "Геометрия", 4, 3, 11, "Контрольная работа", ""),
        (107, "Геометрия", 5, 1, 4, "Домашнее задание", ""),

        (108, "Химия", 4, 1, 16, "Работа на уроке", ""),
        (108, "Химия", 5, 2, 7, "Лабораторная работа", ""),
    ]

    items: list[MarkItem] = []
    for idx, (sid, sname, val, weight, days_ago, form, comment) in enumerate(raw_specs, start=1):
        m_date = today - timedelta(days=days_ago)
        if from_date <= m_date <= to_date:
            items.append(
                _make_mark_item(
                    mark_id=9000 + idx,
                    subject_id=sid,
                    subject_name=sname,
                    val=val,
                    weight=weight,
                    mark_date=m_date,
                    control_form=form,
                    comment=comment,
                )
            )

    marks_model = Marks(payload=items)
    today_str = today.strftime("%Y-%m-%d")
    return [normalize_mark_item(item, today_str) for item in marks_model.payload]


def _build_demo_rows(me_score: float, other_scores: list[float]) -> list[ClassmateRankRow]:
    all_entries: list[tuple[float, bool]] = [(s, False) for s in other_scores]
    all_entries.append((me_score, True))
    all_entries.sort(key=lambda pair: (-pair[0], not pair[1]))

    rows: list[ClassmateRankRow] = []
    for pos, (score, is_me) in enumerate(all_entries, start=1):
        rows.append(
            ClassmateRankRow(
                position=pos,
                average_mark_five=round(score, 2),
                is_me=is_me,
                trend="UP" if is_me else None,
                previous_position=pos + 1 if is_me else None,
            )
        )
    return rows


def get_demo_class_ratings(
    marks: list[MarkEntry],
    today: date,
) -> tuple[
    list[ClassmateRankRow],
    list[ClassmateRankRow],
    dict[int, tuple[float | None, int | None]],
    dict[int, tuple[float | None, int | None]],
]:
    """
    Формирует обезличенные рейтинги класса на 'сегодня' (до вчерашнего дня):
    1) за месяц (прошедшие 30 дней)
    2) за год (с начала учебного года)
    """
    today_str = today.strftime("%Y-%m-%d")
    month_start_str = (today - timedelta(days=30)).strftime("%Y-%m-%d")

    month_before = [
        m for m in marks
        if month_start_str <= m.date < today_str and m.numeric_value is not None
    ]
    year_before = [
        m for m in marks
        if m.date < today_str and m.numeric_value is not None
    ]

    month_avg, _, _, _, _ = calc_weighted_stats(month_before)
    year_avg, _, _, _, _ = calc_weighted_stats(year_before)

    month_other_scores = [
        4.92, 4.84, 4.76, 4.68, 4.55, 4.48, 4.41, 4.34,
        4.29, 4.22, 4.15, 4.08, 3.95, 3.86, 3.74,
    ]
    year_other_scores = [
        4.90, 4.82, 4.74, 4.66, 4.58, 4.53, 4.49, 4.44,
        4.36, 4.28, 4.21, 4.12, 4.01, 3.91, 3.80,
    ]

    month_rows = _build_demo_rows(month_avg if month_avg is not None else 4.35, month_other_scores)
    year_rows = _build_demo_rows(year_avg if year_avg is not None else 4.52, year_other_scores)

    month_subject_ranks: dict[int, tuple[float | None, int | None]] = {
        101: (4.29, 9),
        103: (3.67, 12),
        104: (5.00, 1),
    }
    year_subject_ranks: dict[int, tuple[float | None, int | None]] = {
        101: (4.50, 6),
        103: (4.00, 9),
        104: (5.00, 1),
    }
    return month_rows, year_rows, month_subject_ranks, year_subject_ranks


def get_demo_subject_class_ratings(
    marks: list[MarkEntry],
    subject_id: int,
    today: date,
) -> tuple[list[ClassmateRankRow], list[ClassmateRankRow]]:
    """Формирует обезличенные рейтинги класса по конкретному предмету (за 30 дней и за всё время)."""
    today_str = today.strftime("%Y-%m-%d")
    month_start_str = (today - timedelta(days=30)).strftime("%Y-%m-%d")

    subj_month_before = [
        m for m in marks
        if m.subject_id == subject_id and month_start_str <= m.date < today_str and m.numeric_value is not None
    ]
    subj_year_before = [
        m for m in marks
        if m.subject_id == subject_id and m.date < today_str and m.numeric_value is not None
    ]

    m_avg, _, _, _, _ = calc_weighted_stats(subj_month_before)
    y_avg, _, _, _, _ = calc_weighted_stats(subj_year_before)

    other_scores_month = [
        4.95, 4.86, 4.78, 4.70, 4.62, 4.54, 4.46, 4.38,
        4.30, 4.21, 4.12, 4.00, 3.88, 3.75, 3.60,
    ]
    other_scores_year = [
        4.92, 4.84, 4.75, 4.67, 4.59, 4.51, 4.44, 4.35,
        4.26, 4.18, 4.09, 3.98, 3.87, 3.74, 3.62,
    ]

    month_rows = _build_demo_rows(m_avg if m_avg is not None else 4.20, other_scores_month)
    year_rows = _build_demo_rows(y_avg if y_avg is not None else 4.40, other_scores_year)
    return month_rows, year_rows
