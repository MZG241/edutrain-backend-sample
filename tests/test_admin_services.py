import importlib
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.repositories import student_repository
from app.api.v1.endpoints.courses import (
    get_course_stats,
    get_courses_management_page,
)
from app.api.v1.endpoints.certificates import get_certificates_page
from app.api.v1.endpoints.dashboard import get_dashboard_summary
from app.api.v1.endpoints.students import get_student_enrollments
from app.repositories.course_repository import course_repository
from app.services.certificate_service import certificate_service
from app.services.course_service import course_service
from app.services.student_service import student_service
from app.services.user_service import user_service


class ScalarResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value


class RowResult:
    def __init__(self, value):
        self.value = value

    def one_or_none(self):
        return self.value


class RowsResult:
    def __init__(self, values):
        self.values = values

    def all(self):
        return self.values


class SingleRowResult:
    def __init__(self, value):
        self.value = value

    def one(self):
        return self.value


@pytest.mark.asyncio
async def test_count_students_is_available_on_the_service(monkeypatch):
    count = AsyncMock(return_value=3)
    monkeypatch.setattr(student_repository, "count", count)

    assert await student_service.count_students(object()) == 3


@pytest.mark.asyncio
async def test_course_stats_count_each_enrollment_status(monkeypatch):
    course_id = uuid4()
    monkeypatch.setattr(course_repository, "get_by_id", AsyncMock(return_value=object()))
    db = SimpleNamespace(
        execute=AsyncMock(
            return_value=RowsResult(
                [("pending", 2), ("approved", 3), ("rejected", 1)]
            )
        )
    )

    stats = await get_course_stats(course_id, db, _staff=None)

    assert stats == {
        "total_enrollments": 6,
        "pending_enrollments": 2,
        "approved_enrollments": 3,
        "rejected_enrollments": 1,
        "cancelled_enrollments": 0,
    }


@pytest.mark.asyncio
async def test_course_management_page_includes_enrollment_count():
    course = SimpleNamespace(
        id=uuid4(),
        title="Web Design",
        slug="web-design",
        code="WEB-DESIGN",
        description=None,
        duration_hours=40,
        duration_months=2,
        price=100,
        is_active=True,
        thumbnail_url=None,
        created_at=datetime(2026, 1, 1),
    )
    db = SimpleNamespace(
        execute=AsyncMock(return_value=RowsResult([(course, 7)])),
        scalar=AsyncMock(return_value=1),
    )

    page = await get_courses_management_page(
        page=1,
        per_page=5,
        search=None,
        is_active=None,
        db=db,
        _staff=None,
    )

    assert page["items"][0]["enrollment_count"] == 7


@pytest.mark.asyncio
async def test_dashboard_aggregates_monthly_activity_in_database():
    db = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[
                SingleRowResult(
                    SimpleNamespace(
                        students=8,
                        courses=3,
                        certificates=5,
                        valid_certificates=4,
                    )
                ),
                RowsResult([]),
                RowsResult([("pending", 2), ("approved", 6)]),
                RowsResult([]),
            ]
        )
    )

    dashboard = await get_dashboard_summary(db)

    assert dashboard["stats"] == {
        "students": 8,
        "courses": 3,
        "pending_enrollments": 2,
        "certificates": 5,
        "valid_certificates": 4,
    }
    assert len(dashboard["charts"]["enrollments_by_month"]) == 6
    assert db.execute.await_count == 4


@pytest.mark.asyncio
async def test_user_service_prevents_admin_from_deleting_their_own_account():
    user_id = uuid4()

    with pytest.raises(ValueError, match="propre compte"):
        await user_service.delete_user(object(), user_id, user_id)


@pytest.mark.asyncio
async def test_profile_password_update_requires_the_current_password(monkeypatch):
    user_service_module = importlib.import_module("app.services.user_service")
    user = SimpleNamespace(id=uuid4(), password_hash="stored-hash")
    update = AsyncMock()
    monkeypatch.setattr(user_service_module, "verify_password", lambda *_: False)
    monkeypatch.setattr(user_service_module.user_repository, "update", update)

    with pytest.raises(ValueError, match="mot de passe actuel"):
        await user_service.update_profile(
            SimpleNamespace(),
            user,
            {"current_password": "wrong", "new_password": "new-strong-password"},
        )

    update.assert_not_awaited()


@pytest.mark.asyncio
async def test_profile_update_saves_normalized_name_and_email(monkeypatch):
    user_service_module = importlib.import_module("app.services.user_service")
    user = SimpleNamespace(id=uuid4(), password_hash="stored-hash")
    db = SimpleNamespace(scalar=AsyncMock(return_value=None))
    saved_user = SimpleNamespace(id=user.id, full_name="Ada Lovelace", email="ada@example.com")
    update = AsyncMock(return_value=saved_user)
    monkeypatch.setattr(user_service_module.user_repository, "update", update)

    result = await user_service.update_profile(
        db,
        user,
        {"full_name": " Ada Lovelace ", "email": "Ada@Example.com"},
    )

    assert result is saved_user
    update.assert_awaited_once_with(
        db,
        user,
        {"full_name": "Ada Lovelace", "email": "ada@example.com"},
    )


@pytest.mark.asyncio
async def test_student_enrollments_show_course_details_without_technical_ids():
    student_id = uuid4()
    enrollment_date = datetime(2026, 12, 18)
    db = SimpleNamespace(
        get=AsyncMock(return_value=object()),
        execute=AsyncMock(
            return_value=RowsResult(
                [("Comptabilité pour PME", "COMP-PME", "approved", enrollment_date)]
            )
        ),
    )

    enrollments = await get_student_enrollments(student_id, db)

    assert enrollments == [
        {
            "course_title": "Comptabilité pour PME",
            "course_code": "COMP-PME",
            "status": "approved",
            "enrollment_date": enrollment_date,
        }
    ]


@pytest.mark.asyncio
async def test_certificate_page_includes_student_and_course_for_searchable_table():
    certificate = SimpleNamespace(
        id=uuid4(),
        enrollment_id=uuid4(),
        certificate_number="EDT-2026-0001",
        verification_code="verify-code",
        issue_date=datetime(2026, 12, 18),
        is_valid=True,
        created_at=datetime(2026, 12, 18),
    )
    db = SimpleNamespace(
        execute=AsyncMock(
            return_value=RowsResult(
                [(certificate, "Ada", "Lovelace", "Comptabilité pour PME")]
            )
        ),
        scalar=AsyncMock(return_value=1),
    )

    page = await get_certificates_page(
        page=1,
        per_page=5,
        search="Ada",
        is_valid=None,
        db=db,
        _staff=None,
    )

    assert page["items"][0]["student_name"] == "Ada Lovelace"
    assert page["items"][0]["course_title"] == "Comptabilité pour PME"


@pytest.mark.asyncio
async def test_course_code_generation_avoids_existing_codes():
    db = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[
                ScalarResult(object()),
                ScalarResult(None),
            ]
        )
    )

    code = await course_service.generate_unique_code(db, "Web Design")

    assert code == "WEB-DESIGN-2"


@pytest.mark.asyncio
async def test_course_creation_uses_server_generated_code(monkeypatch):
    create = AsyncMock(side_effect=lambda _db, data: data)
    monkeypatch.setattr(course_service, "generate_unique_slug", AsyncMock(return_value="web-design"))
    monkeypatch.setattr(course_service, "generate_unique_code", AsyncMock(return_value="WEB-DESIGN"))
    monkeypatch.setattr(course_service.repository, "create", create)

    course = await course_service.create_course(
        object(),
        {"title": "Web Design", "code": "CLIENT-CODE"},
    )

    assert course["code"] == "WEB-DESIGN"


@pytest.mark.asyncio
async def test_certificate_pdf_generates_without_a_qr_dependency():
    certificate = SimpleNamespace(
        certificate_number="EDT-2026-0001",
        issue_date=datetime(2026, 12, 1),
        is_valid=True,
    )
    student = SimpleNamespace(first_name="Ada", last_name="Lovelace")
    course = SimpleNamespace(title="Web Design", duration_months=0, duration_hours=40)
    db = SimpleNamespace(
        execute=AsyncMock(return_value=RowResult((certificate, student, course))),
        scalar=AsyncMock(return_value=None),
    )

    pdf = await certificate_service.generate_pdf(db)

    assert pdf.read(4) == b"%PDF"


@pytest.mark.asyncio
async def test_certificate_pdf_renders_saved_template_and_signature(tmp_path, monkeypatch):
    from PIL import Image
    from reportlab.pdfgen import canvas as reportlab_canvas

    monkeypatch.setattr("app.services.certificate_service.UPLOADS_DIR", tmp_path)
    original_canvas = reportlab_canvas.Canvas
    drawn_text = []

    class TrackingCanvas:
        def __init__(self, *args, **kwargs):
            self.canvas = original_canvas(*args, **kwargs)

        def drawCentredString(self, x, y, text):
            drawn_text.append((y, text))
            self.canvas.drawCentredString(x, y, text)

        def __getattr__(self, name):
            return getattr(self.canvas, name)

    monkeypatch.setattr(reportlab_canvas, "Canvas", TrackingCanvas)
    Image.new("RGBA", (260, 100), (20, 70, 50, 255)).save(
        tmp_path / "signature.png"
    )
    Image.new("RGBA", (240, 240), (30, 90, 65, 255)).save(
        tmp_path / "logo.png"
    )
    certificate = SimpleNamespace(
        certificate_number="EDT-2026-0002",
        issue_date=datetime(2026, 12, 1),
        is_valid=True,
    )
    student = SimpleNamespace(
        first_name="Ada " + "LongBeneficiaryName " * 3,
        last_name="Lovelace " * 3,
    )
    course = SimpleNamespace(
        title="Comptabilité avancée et gestion complète des petites entreprises " * 2,
        duration_months=24,
        duration_hours=400,
    )
    organization = SimpleNamespace(
        company_name="EduTrain Centre de formation professionnelle et de développement des compétences",
        logo_filename="logo.png",
        signature_filename="signature.png",
        description="Centre de formation professionnelle " * 8,
        address="Adresse institutionnelle détaillée " * 8,
        email="contact@edutrain.example",
        phone="+000000000000",
        website="https://edutrain.example",
        registration_number="REG-EDUTRAIN-2026",
        certificate_label="ATTESTATION OFFICIELLE DE RÉUSSITE AU PARCOURS PROFESSIONNEL",
        certificate_title="Attestation de réussite au parcours professionnel avancé",
        certificate_intro="La direction du centre délivre la présente attestation à la personne suivante",
        certificate_completion_text="pour avoir suivi avec succès l’ensemble des modules et satisfait aux exigences du programme de formation",
        certificate_accent_color="#21745a",
        certificate_signatory_name="Marie Dupont",
        certificate_logo_size=130,
    )
    db = SimpleNamespace(
        execute=AsyncMock(return_value=RowResult((certificate, student, course))),
        scalar=AsyncMock(return_value=organization),
    )

    pdf = await certificate_service.generate_pdf(db)

    assert pdf.read(4) == b"%PDF"
    body_text = [
        (y, text)
        for y, text in drawn_text
        if any(
            marker in text
            for marker in ("ATTESTATION", "Attestation de réussite", "délivre la présente", "Ada", "suivi avec succès", "Comptabilité")
        )
    ]
    assert body_text
    assert min(y for y, _ in body_text) >= 128
    assert any("ATTESTATION OFFICIELLE" in text for _, text in drawn_text)
    assert not any(
        text.startswith("Attestation de réussite")
        for _, text in drawn_text
    )
    description_index = next(
        index
        for index, (_, text) in enumerate(drawn_text)
        if text.startswith("Centre de formation professionnelle")
    )
    body_index = next(
        index
        for index, (_, text) in enumerate(drawn_text)
        if "ATTESTATION" in text
    )
    intro_index = next(
        index
        for index, (_, text) in enumerate(drawn_text)
        if text.startswith("La direction du centre")
    )
    assert drawn_text[description_index - 1][0] - drawn_text[description_index][0] >= 18
    assert drawn_text[body_index - 1][0] - drawn_text[body_index][0] >= 20
    assert drawn_text[intro_index - 1][0] - drawn_text[intro_index][0] >= 20
