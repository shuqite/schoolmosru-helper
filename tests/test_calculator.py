from __future__ import annotations

from schoolmospy.models.marks import Grade, MarkItem, Value

from app.calculator import (
    assign_competition_ranks,
    build_subject_summaries,
    calculate_tomorrow_rating,
    extract_numeric_mark,
    normalize_mark_item,
    simulate_subject_marks,
)
from app.models import ClassmateRankRow, HypotheticalMark, MarkEntry


def _make_raw_mark(
    *,
    mark_id: int,
    value: str,
    five: float,
    weight: int,
    date_str: str,
    subject_id: int = 1,
    subject_name: str = "Алгебра",
) -> MarkItem:
    values = (
        [
            Value(
                name="5-балльная",
                nmax=5.0,
                grade=Grade(origin=value, five=five, ten=five * 2, hundred=five * 20),
                grade_system_id=1,
                grade_system_type="five",
            )
        ]
        if five > 0
        else []
    )
    return MarkItem(
        id=mark_id,
        value=value,
        values=values,
        comment="",
        weight=weight,
        point_date=None,
        control_form_name="Контрольная",
        comment_exists=False,
        created_at=f"{date_str}T10:00:00",
        updated_at=f"{date_str}T10:00:00",
        criteria=None,
        date=date_str,
        subject_name=subject_name,
        subject_id=subject_id,
        has_files=False,
        is_point=False,
        is_exam=False,
        original_grade_system_type="five",
    )


def test_extract_numeric_mark_ignores_non_numeric() -> None:
    numeric = _make_raw_mark(mark_id=1, value="5", five=5.0, weight=2, date_str="2026-11-27")
    absent = _make_raw_mark(mark_id=2, value="Н", five=0.0, weight=1, date_str="2026-11-27")
    plus_mark = _make_raw_mark(mark_id=3, value="4+", five=0.0, weight=1, date_str="2026-11-27")

    assert extract_numeric_mark(numeric) == 5.0
    assert extract_numeric_mark(absent) is None
    assert extract_numeric_mark(plus_mark) == 4.0


def test_simulate_subject_marks_weighted_average_and_goals() -> None:
    existing = [
        MarkEntry(
            id=1,
            subject_id=1,
            subject_name="Физика",
            value="4",
            numeric_value=4.0,
            weight=2,
            date="2026-11-10",
        ),
        MarkEntry(
            id=2,
            subject_id=1,
            subject_name="Физика",
            value="3",
            numeric_value=3.0,
            weight=1,
            date="2026-11-15",
        ),
    ]
    # Current weighted avg: (4*2 + 3*1) / 3 = 11 / 3 = 3.67
    # Add 5 with weight 3 -> (11 + 15) / 6 = 26 / 6 = 4.33
    sim = simulate_subject_marks(existing, [HypotheticalMark(value=5.0, weight=3)])

    assert sim.current_weighted_avg == 3.67
    assert sim.new_weighted_avg == 4.33
    assert sim.delta == 0.66
    assert sim.rounded_current == 4
    assert sim.rounded_new == 4
    assert sim.current_total_weight == 3
    assert sim.new_total_weight == 6

    hint_45 = next(h for h in sim.goal_hints if h.target == 4.5)
    # (26 + 5*n) / (6 + n) >= 4.5 => 0.5*n >= 1 => n = 2
    assert hint_45.needed_fives_weight_1 == 2


def test_tomorrow_rating_adds_today_marks_and_updates_place() -> None:
    today = "2026-11-28"
    raw_marks = [
        _make_raw_mark(mark_id=1, value="4", five=4.0, weight=2, date_str="2026-11-20"),
        _make_raw_mark(mark_id=2, value="4", five=4.0, weight=2, date_str="2026-11-22"),
        # Today's new mark: 5 with weight 4 -> shifts avg from 4.00 to (4*4 + 5*4)/8 = 4.50
        _make_raw_mark(mark_id=3, value="5", five=5.0, weight=4, date_str=today),
    ]
    marks = [normalize_mark_item(m, today) for m in raw_marks]

    class_rows = [
        ClassmateRankRow(position=1, average_mark_five=4.70, is_me=False),
        ClassmateRankRow(position=2, average_mark_five=4.40, is_me=False),
        ClassmateRankRow(position=3, average_mark_five=4.20, is_me=False),
        ClassmateRankRow(position=4, average_mark_five=4.00, is_me=True),
        ClassmateRankRow(position=5, average_mark_five=3.80, is_me=False),
    ]

    result = calculate_tomorrow_rating(
        marks=marks,
        target_date_str=today,
        class_rows=class_rows,
        official_subject_ranks={1: (4.00, 4)},
        source="mes_api",
    )

    assert result.current_place == 4
    assert result.current_avg == 4.00
    assert result.tomorrow_avg == 4.50
    assert result.tomorrow_place == 2
    assert result.place_delta == 2
    assert result.avg_delta == 0.50
    assert len(result.today_marks) == 1
    assert len(result.subject_impacts) == 1
    assert result.subject_impacts[0].avg_before_today == 4.00
    assert result.subject_impacts[0].avg_with_today == 4.50


def test_assign_competition_ranks_handles_ties() -> None:
    ranked = assign_competition_ranks(
        [
            ClassmateRankRow(position=0, average_mark_five=4.8, is_me=False),
            ClassmateRankRow(position=0, average_mark_five=4.5, is_me=False),
            ClassmateRankRow(position=0, average_mark_five=4.5, is_me=True),
            ClassmateRankRow(position=0, average_mark_five=4.1, is_me=False),
        ]
    )
    assert [r.position for r in ranked] == [1, 2, 2, 4]
    assert ranked[1].is_me is True


def test_build_subject_summaries_groups_and_counts_today() -> None:
    today = "2026-11-28"
    marks = [
        normalize_mark_item(
            _make_raw_mark(mark_id=1, value="5", five=5.0, weight=1, date_str=today, subject_id=10, subject_name="Химия"),
            today,
        ),
        normalize_mark_item(
            _make_raw_mark(mark_id=2, value="4", five=4.0, weight=1, date_str="2026-11-25", subject_id=10, subject_name="Химия"),
            today,
        ),
    ]
    summaries = build_subject_summaries(marks)
    assert len(summaries) == 1
    assert summaries[0].weighted_average == 4.5
    assert summaries[0].today_marks_count == 1


def test_tolerant_models_parse_non_numeric_grades_and_null_comment() -> None:
    from app.mos_client import TolerantMarks

    raw_payload = {
        "payload": [
            {
                "id": 13,
                "value": "См",
                "values": [
                    {
                        "name": "5-балльная",
                        "nmax": 5.0,
                        "grade": {"origin": "См"},
                        "grade_system_id": 1,
                        "grade_system_type": "five",
                    }
                ],
                "comment": None,
                "weight": 1,
                "control_form_name": "Проверочная",
                "date": "2026-11-28",
                "subject_name": "Физика",
                "subject_id": 103,
            },
            {
                "id": 14,
                "value": "НВ",
                "values": [{"grade": {"origin": "НВ"}}],
                "comment": None,
                "weight": 1,
                "date": "2026-11-27",
                "subject_name": "Физика",
                "subject_id": 103,
            },
            {
                "id": 15,
                "value": "5",
                "values": [{"grade": {"origin": "5", "five": 5.0, "ten": 10.0, "hundred": 100.0}}],
                "comment": None,
                "weight": 2,
                "date": "2026-11-27",
                "subject_name": "Физика",
                "subject_id": 103,
            },
        ]
    }

    parsed = TolerantMarks.model_validate(raw_payload)
    entries = [normalize_mark_item(m, "2026-11-28") for m in parsed.payload]
    assert entries[0].numeric_value is None
    assert entries[0].value == "См"
    assert entries[0].comment == ""
    assert entries[1].numeric_value is None
    assert entries[2].numeric_value == 5.0

    summaries = build_subject_summaries(entries)
    assert len(summaries) == 1
    assert summaries[0].weighted_average == 5.0
    assert summaries[0].numeric_count == 1
    assert len(summaries[0].marks) == 3


def test_build_both_tomorrow_ratings_separates_month_and_year() -> None:
    from datetime import date, timedelta

    from app.calculator import build_both_tomorrow_ratings

    today = date(2026, 11, 28)
    today_str = today.strftime("%Y-%m-%d")
    old_date_str = (today - timedelta(days=50)).strftime("%Y-%m-%d")
    recent_date_str = (today - timedelta(days=5)).strftime("%Y-%m-%d")

    marks = [
        # Старая оценка (только в годовом рейтинге): 5 x 4
        MarkEntry(id=1, subject_id=1, subject_name="Алгебра", value="5", numeric_value=5.0, weight=4, date=old_date_str),
        # Оценка за последние 30 дней: 3 x 2
        MarkEntry(id=2, subject_id=1, subject_name="Алгебра", value="3", numeric_value=3.0, weight=2, date=recent_date_str),
        # Сегодня: 5 x 2
        MarkEntry(id=3, subject_id=1, subject_name="Алгебра", value="5", numeric_value=5.0, weight=2, date=today_str, is_today=True),
    ]

    # Допустим, официальный API вернул только 30-дневный рейтинг (3.00)
    shared_rows = [
        ClassmateRankRow(position=1, average_mark_five=4.40, is_me=False),
        ClassmateRankRow(position=2, average_mark_five=3.00, is_me=True),
    ]

    month_r, year_r = build_both_tomorrow_ratings(
        marks=marks,
        today=today,
        month_class_rows=shared_rows,
        year_class_rows=shared_rows,
        source="mes_api",
    )

    # Месячный: база 3.00 (вес 2) + сегодня 5x2 => (6 + 10)/4 = 4.00
    assert month_r.current_avg == 3.00
    assert month_r.tomorrow_avg == 4.00
    assert month_r.weight_before_today == 2

    # Годовой: база (5*4 + 3*2)/6 = 4.33 (вес 6) + сегодня 5x2 => (26 + 10)/8 = 4.50
    assert year_r.current_avg == 4.33
    assert year_r.tomorrow_avg == 4.50
    assert year_r.weight_before_today == 6
