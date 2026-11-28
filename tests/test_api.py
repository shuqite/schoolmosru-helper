from __future__ import annotations

from fastapi.testclient import TestClient
from schoolmospy.models.marks import Grade, MarkItem, Marks, Value
from schoolmospy.models.profile import Child, Profile, School, _Profile

from app.main import app
from app.models import ClassmateRankRow
from app.mos_client import MosRatingService

client = TestClient(app)


def test_health_and_index() -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}

    html = client.get("/")
    assert html.status_code == 200
    assert "МЭШ Помощник" in html.text


def test_demo_dashboard_and_exclusion() -> None:
    resp = client.post("/api/dashboard", json={"demo": True})
    assert resp.status_code == 200
    data = resp.json()

    assert data["demo"] is True
    assert len(data["subjects"]) >= 5

    month_rating = data["tomorrow_rating_month"]
    year_rating = data["tomorrow_rating_year"]

    assert month_rating["source"] == "demo"
    assert year_rating["source"] == "demo"
    assert month_rating["period_key"] == "month"
    assert year_rating["period_key"] == "year"
    assert len(month_rating["today_marks"]) > 0
    assert month_rating["tomorrow_avg"] > month_rating["current_avg"]
    assert year_rating["tomorrow_avg"] > year_rating["current_avg"]
    assert month_rating["weight_before_today"] < year_rating["weight_before_today"]

    # Exclude all today marks -> tomorrow should equal today for both ratings
    today_ids = [m["id"] for m in month_rating["today_marks"]]
    resp_excl = client.post(
        "/api/dashboard",
        json={"demo": True, "excluded_today_mark_ids": today_ids},
    )
    assert resp_excl.status_code == 200
    excl_data = resp_excl.json()
    assert excl_data["tomorrow_rating_month"]["tomorrow_avg"] == excl_data["tomorrow_rating_month"]["current_avg"]
    assert excl_data["tomorrow_rating_month"]["place_delta"] == 0
    assert excl_data["tomorrow_rating_year"]["tomorrow_avg"] == excl_data["tomorrow_rating_year"]["current_avg"]
    assert excl_data["tomorrow_rating_year"]["place_delta"] == 0


def test_simulate_subject_endpoint() -> None:
    resp = client.post(
        "/api/simulate-subject",
        json={
            "existing_marks": [
                {
                    "id": 1,
                    "subject_id": 101,
                    "subject_name": "Алгебра",
                    "value": "4",
                    "numeric_value": 4.0,
                    "weight": 2,
                    "date": "2026-11-20",
                }
            ],
            "added_marks": [{"value": 5, "weight": 2}],
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["current_weighted_avg"] == 4.0
    assert data["new_weighted_avg"] == 4.5
    assert data["delta"] == 0.5
    assert data["rounded_new"] == 5


def test_subject_rating_endpoint_demo_month_and_year() -> None:
    dash = client.post("/api/dashboard", json={"demo": True}).json()
    algebra_marks = [m for m in dash["all_marks_year"] if m["subject_id"] == 101]

    # Без добавленных оценок (прогноз на завтра с учётом сегодняшней оценки)
    resp = client.post(
        "/api/subject-rating",
        json={
            "demo": True,
            "subject_id": 101,
            "subject_name": "Алгебра",
            "subject_marks_year": algebra_marks,
            "added_marks": [],
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["subject_id"] == 101
    assert data["month"]["projected_avg"] > data["month"]["current_avg"]
    assert data["year"]["projected_avg"] > data["year"]["current_avg"]
    assert data["month"]["today_marks_count"] == 1

    # С добавлением гипотетической пятёрки (вес 3) и кэшированными строками класса
    resp_added = client.post(
        "/api/subject-rating",
        json={
            "demo": True,
            "subject_id": 101,
            "subject_name": "Алгебра",
            "subject_marks_year": algebra_marks,
            "added_marks": [{"value": 5, "weight": 3}],
            "cached_month_rows": data["month"]["class_rows"],
            "cached_year_rows": data["year"]["class_rows"],
        },
    )
    assert resp_added.status_code == 200
    data_added = resp_added.json()
    assert data_added["month"]["projected_avg"] > data["month"]["projected_avg"]
    assert data_added["year"]["projected_avg"] > data["year"]["projected_avg"]
    assert data_added["month"]["added_marks_count"] == 1
    assert data_added["month"]["place_delta"] >= 1
    assert len(data_added["month"]["class_rows"]) == len(data_added["month"]["projected_class_rows"])
    me_proj = next(r for r in data_added["month"]["projected_class_rows"] if r["is_me"])
    assert me_proj["position"] == data_added["month"]["projected_place"]
    assert me_proj["previous_position"] == data_added["month"]["current_place"]


def test_recalculate_ratings_syncs_added_marks() -> None:
    dash = client.post("/api/dashboard", json={"demo": True}).json()
    base_month_avg = dash["tomorrow_rating_month"]["tomorrow_avg"]
    base_year_avg = dash["tomorrow_rating_year"]["tomorrow_avg"]

    recalc = client.post(
        "/api/recalculate-ratings",
        json={
            "all_marks_year": dash["all_marks_year"],
            "official_class_rows_month": dash["official_class_rows_month"],
            "official_class_rows_year": dash["official_class_rows_year"],
            "subject_official_ranks_month": dash["subject_official_ranks_month"],
            "subject_official_ranks_year": dash["subject_official_ranks_year"],
            "rating_source": dash["rating_source"],
            "rating_api_note": dash["rating_api_note"],
            "extra_marks": [
                {
                    "subject_id": 103,
                    "subject_name": "Физика",
                    "value": 5,
                    "weight": 4,
                }
            ],
            "excluded_today_mark_ids": [],
        },
    )
    assert recalc.status_code == 200
    data = recalc.json()
    assert data["tomorrow_rating_month"]["tomorrow_avg"] > base_month_avg
    assert data["tomorrow_rating_year"]["tomorrow_avg"] > base_year_avg
    phys_impact = next(
        imp for imp in data["tomorrow_rating_month"]["subject_impacts"] if imp["subject_id"] == 103
    )
    assert any(m["is_hypothetical"] for m in phys_impact["today_marks"])


def test_dashboard_requires_token_when_not_demo() -> None:
    resp = client.post("/api/dashboard", json={"demo": False, "token": ""})
    assert resp.status_code == 400


def test_dashboard_with_mocked_schoolmospy_service(monkeypatch) -> None:
    fake_profile = Profile(
        profile=_Profile(
            last_name="Иванов",
            first_name="Иван",
            middle_name="Иванович",
            birth_date="2010-05-05",
            sex="male",
            user_id=1,
            id=100,
            phone="+70000000000",
            email="ivan@example.com",
            snils="000-000-000 00",
            type="student",
        ),
        children=[
            Child(
                last_name="Иванов",
                first_name="Иван",
                middle_name="Иванович",
                birth_date="2010-05-05",
                sex="male",
                user_id=1,
                id=200,
                phone="+70000000000",
                email="ivan@example.com",
                snils="000-000-000 00",
                type="student",
                school=School(
                    id=10,
                    name="Школа 1",
                    short_name="Школа №1",
                    county="ЦАО",
                    principal="Директор",
                    phone="+70000000000",
                    global_school_id=10,
                    municipal_unit_name=None,
                ),
                class_name="8Б",
                class_level_id=8,
                class_unit_id=555,
                class_uid="uid",
                age=15,
                groups=[],
                representatives=[],
                sections=[],
                sudir_account_exists=True,
                sudir_login=None,
                is_legal_representative=False,
                contingent_guid="guid-200",
                enrollment_date="2020-09-01",
                service_type_id=1,
                parallel_curriculum_id=1,
                profession_specialty_code=None,
                profession_specialty_name=None,
            )
        ],
        hash="hash",
    )

    async def fake_fetch_profile(self):
        return fake_profile

    async def fake_fetch_marks(self, student_id, from_date, to_date, today_str):
        from datetime import date, timedelta

        from app.calculator import normalize_mark_item

        yesterday_str = (date.fromisoformat(today_str) - timedelta(days=5)).strftime("%Y-%m-%d")
        items = Marks(
            payload=[
                MarkItem(
                    id=1,
                    value="4",
                    values=[Value(name="5", nmax=5, grade=Grade(origin="4", five=4.0, ten=8.0, hundred=80.0), grade_system_id=1, grade_system_type="five")],
                    comment="",
                    weight=1,
                    point_date=None,
                    control_form_name="Ответ",
                    comment_exists=False,
                    created_at=f"{yesterday_str}T10:00:00",
                    updated_at=f"{yesterday_str}T10:00:00",
                    criteria=None,
                    date=yesterday_str,
                    subject_name="История",
                    subject_id=50,
                    has_files=False,
                    is_point=False,
                    is_exam=False,
                    original_grade_system_type="five",
                ),
                MarkItem(
                    id=2,
                    value="5",
                    values=[Value(name="5", nmax=5, grade=Grade(origin="5", five=5.0, ten=10.0, hundred=100.0), grade_system_id=1, grade_system_type="five")],
                    comment="",
                    weight=1,
                    point_date=None,
                    control_form_name="Тест",
                    comment_exists=False,
                    created_at=f"{today_str}T10:00:00",
                    updated_at=f"{today_str}T10:00:00",
                    criteria=None,
                    date=today_str,
                    subject_name="История",
                    subject_id=50,
                    has_files=False,
                    is_point=False,
                    is_exam=False,
                    original_grade_system_type="five",
                ),
            ]
        )
        return [normalize_mark_item(m, today_str) for m in items.payload]

    async def fake_fetch_ratings(self, child, on_date=None):
        return (
            [
                ClassmateRankRow(position=1, average_mark_five=4.30, is_me=False),
                ClassmateRankRow(position=2, average_mark_five=4.00, is_me=True),
            ],
            [
                ClassmateRankRow(position=1, average_mark_five=4.30, is_me=False),
                ClassmateRankRow(position=2, average_mark_five=4.00, is_me=True),
            ],
            {50: (4.00, 2)},
            {50: (4.00, 2)},
            "mes_api",
            None,
        )

    monkeypatch.setattr(MosRatingService, "fetch_profile", fake_fetch_profile)
    monkeypatch.setattr(MosRatingService, "fetch_marks", fake_fetch_marks)
    monkeypatch.setattr(MosRatingService, "fetch_both_class_and_subject_ratings", fake_fetch_ratings)

    resp = client.post("/api/dashboard", json={"demo": False, "token": "fake-token"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["selected_child"]["full_name"] == "Иванов Иван Иванович"
    assert data["tomorrow_rating_month"]["current_place"] == 2
    assert data["tomorrow_rating_month"]["tomorrow_avg"] == 4.50
    assert data["tomorrow_rating_month"]["tomorrow_place"] == 1
    assert data["tomorrow_rating_month"]["place_delta"] == 1
    assert data["tomorrow_rating_year"]["tomorrow_avg"] == 4.50
