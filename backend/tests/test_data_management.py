from datetime import date, datetime, timedelta

import pytest
from fastapi import HTTPException
from jose import jwt
from sqlalchemy import select

from app.main import (
    ApplicationCreate,
    JWT_ALGORITHM,
    JWT_SECRET,
    ResultUpdate,
    applications,
    colleges,
    create_application,
    create_token,
    dashboard,
    require_super_admin,
    round_candidates,
    selected,
    students,
    update_result,
    validate_csv_records,
)
from app.models import (
    Application,
    ApplicationStatus,
    College,
    RecruitmentDrive,
    RoundResult,
    RoundStatus,
    Student,
    User,
    UserRole,
)


@pytest.fixture
def admin(db):
    user = User(
        full_name="Test Administrator",
        email="admin@example.com",
        password_hash="not-used",
        role=UserRole.SUPER_ADMIN,
    )
    db.add(user)
    db.flush()
    return user


def test_new_jwt_expires_after_seven_days():
    issued_before = datetime.utcnow()
    token = create_token("test-user")
    claims = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    expires_at = datetime.utcfromtimestamp(claims["exp"])

    lifetime = expires_at - issued_before
    assert timedelta(days=7) - timedelta(seconds=1) <= lifetime <= timedelta(days=7)


def make_college(db, code="TEST"):
    college = College(college_code=code, college_name=f"{code} College", status="ACTIVE")
    db.add(college)
    db.flush()
    return college


def make_student(db, college, suffix="1", cgpa=8.0):
    student = Student(
        student_code=f"STU-{suffix}",
        full_name=f"Candidate {suffix}",
        college_id=college.id,
        registration_number=f"REG-{suffix}",
        email=f"candidate{suffix}@example.com",
        normalized_email=f"candidate{suffix}@example.com",
        phone=f"98765432{int(suffix):02d}",
        normalized_phone=f"98765432{int(suffix):02d}",
        branch="CSE",
        degree="B.Tech",
        graduation_year=2027,
        cgpa=cgpa,
        backlog_count=0,
    )
    db.add(student)
    db.flush()
    return student


def make_drive(db, min_cgpa=7.0):
    drive = RecruitmentDrive(
        drive_code="DRIVE-TEST",
        drive_name="Test Drive",
        recruitment_year=2027,
        start_date=date(2027, 1, 1),
        end_date=date(2027, 12, 31),
        status="ACTIVE",
        min_cgpa=min_cgpa,
        max_backlogs=0,
        eligible_branches="CSE",
    )
    db.add(drive)
    db.flush()
    return drive


def test_csv_preview_marks_database_and_file_duplicates(db):
    make_college(db, "EXISTING")
    rows = [
        (2, {"college_code": "EXISTING", "college_name": "Duplicate"}),
        (3, {"college_code": "NEW", "college_name": "New College"}),
        (4, {"college_code": "NEW", "college_name": "Repeated College"}),
    ]

    result = validate_csv_records("colleges", rows, db)

    assert [row["valid"] for row in result] == [False, True, False]
    assert "already exists" in result[0]["errors"][0]
    assert "already exists" in result[2]["errors"][0]


def test_application_creation_enforces_drive_eligibility(db, admin):
    college = make_college(db)
    student = make_student(db, college, cgpa=6.5)
    drive = make_drive(db, min_cgpa=7.0)

    with pytest.raises(HTTPException) as error:
        create_application(ApplicationCreate(student_id=student.id, drive_id=drive.id), db, admin)

    assert error.value.status_code == 422
    assert db.scalar(select(Application).where(Application.student_id == student.id)) is None


def test_round_passes_unlock_progression_and_failure_has_reason(db, admin):
    college = make_college(db)
    student = make_student(db, college)
    drive = make_drive(db)
    application = Application(application_code="APP-TEST", student_id=student.id, drive_id=drive.id)
    db.add(application)
    db.flush()
    db.add(RoundResult(application_id=application.id, round_type="ONLINE"))
    db.commit()

    update_result(ResultUpdate(application_id=application.id, round_type="ONLINE",
                               result_status=RoundStatus.PASSED, score=80, maximum_score=100), db, admin)
    update_result(ResultUpdate(application_id=application.id, round_type="TECHNICAL",
                               result_status=RoundStatus.PASSED, score=80, maximum_score=100), db, admin)
    update_result(ResultUpdate(application_id=application.id, round_type="HR",
                               result_status=RoundStatus.PASSED, score=80, maximum_score=100), db, admin)

    db.refresh(application)
    assert application.application_status == ApplicationStatus.SELECTED

    update_result(ResultUpdate(application_id=application.id, round_type="ONLINE",
                               result_status=RoundStatus.FAILED, feedback="Assessment not cleared"), db, admin)
    db.refresh(application)
    assert application.application_status == ApplicationStatus.REJECTED
    assert application.rejection_reason == "Assessment not cleared"


def test_college_listing_is_paginated(db, admin):
    make_college(db, "ONE")
    make_college(db, "TWO")

    page = colleges(status_value="", page=1, page_size=1, db=db, _=admin)

    assert len(page["items"]) == 1
    assert page["total"] == 2
    assert page["page"] == 1


def test_student_and_application_pages_include_related_records(db, admin):
    college = make_college(db)
    student = make_student(db, college)
    drive = make_drive(db)
    application = Application(application_code="APP-TEST", student_id=student.id, drive_id=drive.id)
    db.add(application)
    db.flush()

    student_page = students("", "", "", None, "", 1, 25, "full_name", "asc", db, admin)
    application_page = applications("", "", "", None, "", "", 1, 25, "applied_at", "desc", db, admin)

    assert student_page["items"][0]["college"] == college.college_name
    assert application_page["items"][0]["student_name"] == student.full_name
    assert application_page["items"][0]["drive_name"] == drive.drive_name


def test_round_candidate_list_is_eligible_filtered_and_paginated(db):
    college = make_college(db)
    passed_student = make_student(db, college, suffix="1")
    pending_student = make_student(db, college, suffix="2")
    drive = make_drive(db)
    passed_application = Application(
        application_code="APP-PASSED", student_id=passed_student.id, drive_id=drive.id
    )
    pending_application = Application(
        application_code="APP-PENDING", student_id=pending_student.id, drive_id=drive.id
    )
    db.add_all([passed_application, pending_application])
    db.flush()
    db.add(RoundResult(
        application_id=passed_application.id,
        round_type="ONLINE",
        result_status=RoundStatus.PASSED,
    ))
    db.commit()

    page = round_candidates(
        db, "TECHNICAL", "", "", "", "", None, 1, 1, "student_name", "asc"
    )

    assert page["total"] == 1
    assert len(page["items"]) == 1
    assert page["items"][0]["id"] == passed_application.id


def test_online_candidate_filter_uses_score_percentage_inclusive_bounds(db):
    college = make_college(db)
    drive = make_drive(db)
    scored = [
        (make_student(db, college, suffix="1"), 80, 100),
        (make_student(db, college, suffix="2"), 75, 100),
        (make_student(db, college, suffix="3"), 8, 10),
        (make_student(db, college, suffix="4"), 100, 100),
    ]
    for index, (student, score, maximum_score) in enumerate(scored, start=1):
        application = Application(
            application_code=f"APP-SCORE-{index}",
            student_id=student.id,
            drive_id=drive.id,
        )
        db.add(application)
        db.flush()
        db.add(RoundResult(
            application_id=application.id,
            round_type="ONLINE",
            result_status=RoundStatus.PASSED,
            score=score,
            maximum_score=maximum_score,
        ))
    db.commit()

    range_page = round_candidates(
        db, "ONLINE", "", "", "", "", None, 1, 25, "student_name", "asc", 80, 100
    )
    perfect_page = round_candidates(
        db, "ONLINE", "", "", "", "", None, 1, 25, "student_name", "asc", 100, 100
    )

    assert range_page["total"] == 3
    assert all(80 <= item["score_percentage"] <= 100 for item in range_page["items"])
    assert perfect_page["total"] == 1
    assert perfect_page["items"][0]["score_percentage"] == 100


def test_online_score_filter_rejects_reversed_range(db):
    with pytest.raises(HTTPException) as error:
        round_candidates(db, "ONLINE", "", "", "", "", None, 1, 25,
                         "student_name", "asc", 100, 80)

    assert error.value.status_code == 422


def test_selected_list_is_paginated_and_includes_round_scores(db, admin):
    college = make_college(db)
    student = make_student(db, college)
    drive = make_drive(db)
    application = Application(
        application_code="APP-SELECTED",
        student_id=student.id,
        drive_id=drive.id,
        application_status=ApplicationStatus.SELECTED,
    )
    db.add(application)
    db.flush()
    db.add(RoundResult(
        application_id=application.id,
        round_type="HR",
        result_status=RoundStatus.PASSED,
        score=90,
    ))
    db.commit()

    page = selected(1, 1, db, admin)

    assert page["total"] == 1
    assert page["items"][0]["student_code"] == student.student_code
    assert page["items"][0]["hr_score"] == 90


def test_dashboard_marks_synthetic_sample_data(db, admin):
    assert dashboard(db=db, _=admin)["synthetic_sample_data"] is False

    college = make_college(db)
    student = make_student(db, college)
    student.student_code = "DEMO-STU-0001"
    db.commit()

    assert dashboard(db=db, _=admin)["synthetic_sample_data"] is True


def test_super_admin_guard_rejects_other_roles():
    viewer = User(
        full_name="Viewer",
        email="viewer@example.com",
        password_hash="not-used",
        role=UserRole.MANAGEMENT_VIEWER,
    )
    with pytest.raises(HTTPException) as error:
        require_super_admin(viewer)
    assert error.value.status_code == 403