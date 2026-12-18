import re
from uuid import uuid4

from sqlalchemy import Uuid

from app.core.security import create_access_token, get_token_payload
from app.models import (
    Certificate,
    Course,
    Enrollment,
    OrganizationProfile,
    PasswordResetToken,
    Student,
    Trainer,
    User,
)
from app.models.enrollment import generate_request_number


def test_all_model_primary_keys_use_uuid():
    models = (
        User,
        Student,
        Trainer,
        Course,
        Enrollment,
        Certificate,
        OrganizationProfile,
        PasswordResetToken,
    )

    assert all(isinstance(model.__table__.c.id.type, Uuid) for model in models)


def test_foreign_key_columns_use_uuid():
    foreign_key_columns = (
        Trainer.__table__.c.user_id,
        Enrollment.__table__.c.student_id,
        Enrollment.__table__.c.course_id,
        Certificate.__table__.c.enrollment_id,
        PasswordResetToken.__table__.c.user_id,
    )

    assert all(isinstance(column.type, Uuid) for column in foreign_key_columns)


def test_enrollment_request_number_uses_public_random_code_format():
    codes = {generate_request_number() for _ in range(10)}

    assert len(codes) == 10
    assert all(re.fullmatch(r"DMD-[A-F0-9]{32}", code) for code in codes)


def test_access_token_subject_supports_uuid():
    user_id = uuid4()

    payload = get_token_payload(create_access_token(user_id, "admin"))

    assert payload["sub"] == str(user_id)
