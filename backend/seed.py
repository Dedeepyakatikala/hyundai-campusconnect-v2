import random
from datetime import date, datetime, timedelta

from passlib.context import CryptContext
from sqlalchemy import delete, select

from app.db import Base, SessionLocal, engine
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


pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

CAMPUSES = [
    ("Chennai", "Tamil Nadu"), ("Coimbatore", "Tamil Nadu"), ("Madurai", "Tamil Nadu"),
    ("Tiruchirappalli", "Tamil Nadu"), ("Bengaluru", "Karnataka"), ("Mysuru", "Karnataka"),
    ("Mangaluru", "Karnataka"), ("Hubballi", "Karnataka"), ("Hyderabad", "Telangana"),
    ("Warangal", "Telangana"), ("Pune", "Maharashtra"), ("Nagpur", "Maharashtra"),
    ("Mumbai", "Maharashtra"), ("Nashik", "Maharashtra"), ("Kochi", "Kerala"),
    ("Thiruvananthapuram", "Kerala"), ("Kozhikode", "Kerala"), ("Vijayawada", "Andhra Pradesh"),
    ("Visakhapatnam", "Andhra Pradesh"), ("Tirupati", "Andhra Pradesh"),
    ("Bhubaneswar", "Odisha"), ("Cuttack", "Odisha"), ("Kolkata", "West Bengal"),
    ("Durgapur", "West Bengal"), ("Guwahati", "Assam"), ("Jaipur", "Rajasthan"),
    ("Jodhpur", "Rajasthan"), ("Bhopal", "Madhya Pradesh"), ("Indore", "Madhya Pradesh"),
    ("Lucknow", "Uttar Pradesh"), ("Kanpur", "Uttar Pradesh"), ("Dehradun", "Uttarakhand"),
    ("Chandigarh", "Chandigarh"), ("Delhi", "Delhi"), ("Gurugram", "Haryana"),
    ("Faridabad", "Haryana"), ("Ahmedabad", "Gujarat"), ("Vadodara", "Gujarat"),
    ("Surat", "Gujarat"), ("Raipur", "Chhattisgarh"),
]

COMPANIES = [
    "Asterion Mobility", "BluePeak Automotive", "Cedar Motors", "Driftline EV Systems",
    "Evergreen Auto Technologies", "Fleetway Components", "Granite Mobility Labs",
    "Horizon Vehicle Systems", "Indus Motion Works", "Juniper Automotive",
]
ROLES = [
    "Graduate Engineer Trainee", "Embedded Systems Engineer",
    "Quality Engineer", "Manufacturing Engineer",
]
BRANCHES = ["CSE", "ECE", "EEE", "Mechanical", "Automobile"]
FIRST_NAMES = ["Aarav", "Aditi", "Ananya", "Arjun", "Diya", "Ishaan", "Kavya", "Neha", "Rohan", "Sahana"]
LAST_NAMES = ["Iyer", "Kulkarni", "Menon", "Rao", "Sharma"]

LEGACY_COLLEGES = {
    "IITC": "International Institute of Technology",
    "VPEC": "Vidyapeeth Engineering College",
    "NECG": "National Engineering College",
    "BTEC": "Bengal Technical College",
    "SKIE": "South Karnataka Institute of Engineering",
}
LEGACY_DRIVES = {
    "HYU-2027": "Hyundai Campus Recruitment 2027",
    "GET-2028": "Graduate Engineer Trainee 2028",
}


def _ensure_users(db):
    if db.scalar(select(User)):
        return
    roles = [
        ("Super Admin", "superadmin@example.com", UserRole.SUPER_ADMIN),
        ("Recruitment Admin", "recruitment@example.com", UserRole.RECRUITMENT_ADMIN),
        ("Online Evaluator", "online@example.com", UserRole.ONLINE_TEST_EVALUATOR),
        ("Technical Interviewer", "technical@example.com", UserRole.TECHNICAL_INTERVIEWER),
        ("HR Interviewer", "hr@example.com", UserRole.HR_INTERVIEWER),
        ("Management Viewer", "viewer@example.com", UserRole.MANAGEMENT_VIEWER),
    ]
    for name, email, role in roles:
        db.add(User(
            full_name=name,
            email=email,
            password_hash=pwd.hash("Campus@2027!"),
            role=role,
        ))


def _ensure_colleges(db):
    colleges = []
    for index, (city, state) in enumerate(CAMPUSES, start=1):
        code = f"DEMO-COL-{index:03d}"
        college = db.scalar(select(College).where(College.college_code == code))
        if not college:
            legacy_code = next(
                (old_code for old_code, old_name in LEGACY_COLLEGES.items()
                 if old_name == db.scalar(select(College.college_name).where(
                     College.college_code == old_code))),
                None,
            )
            if legacy_code and index <= len(LEGACY_COLLEGES):
                college = db.scalar(select(College).where(College.college_code == legacy_code))
                if college:
                    college.college_code = code
        if not college:
            college = College(college_code=code)
            db.add(college)
        college.college_name = f"CampusConnect Institute of Engineering, {city}"
        college.city = city
        college.state = state
        college.country = "India"
        college.email = f"placements+{index:03d}@example.test"
        college.address = f"Academic District, {city}"
        college.placement_officer = "Placement Office"
        college.contact_number = None
        college.status = "ACTIVE"
        colleges.append(college)
    db.flush()
    return colleges


def _ensure_drives(db):
    drives = []
    for index, (company, role) in enumerate(
        ((company, role) for company in COMPANIES for role in ROLES),
        start=1,
    ):
        code = f"DEMO-DRV-{index:03d}"
        drive = db.scalar(select(RecruitmentDrive).where(RecruitmentDrive.drive_code == code))
        if not drive:
            legacy_code = next(
                (old_code for old_code, old_name in LEGACY_DRIVES.items()
                 if old_name == db.scalar(select(RecruitmentDrive.drive_name).where(
                     RecruitmentDrive.drive_code == old_code))),
                None,
            )
            if legacy_code and index <= len(LEGACY_DRIVES):
                drive = db.scalar(select(RecruitmentDrive).where(RecruitmentDrive.drive_code == legacy_code))
                if drive:
                    drive.drive_code = code
        if not drive:
            drive = RecruitmentDrive(drive_code=code)
            db.add(drive)
        year = 2026 if index % 4 == 0 else 2027
        start_date = date(year, 1, 1) + timedelta(days=(index * 17) % 250)
        drive.drive_name = f"{company} - {role}"
        drive.description = (
            "Synthetic sample recruitment scenario for workflow testing; "
            "not a real vacancy or employer affiliation."
        )
        drive.recruitment_year = year
        drive.start_date = start_date
        drive.end_date = start_date + timedelta(days=35)
        drive.status = "CLOSED" if year == 2026 else "ACTIVE"
        drive.min_cgpa = 6.0
        drive.max_backlogs = 1
        drive.eligible_branches = ",".join(BRANCHES)
        drive.eligible_graduation_year = None
        drives.append(drive)
    db.flush()
    return drives


def _ensure_students(db, colleges):
    students = []
    for index in range(1, 51):
        code = f"DEMO-STU-{index:04d}"
        student = db.scalar(select(Student).where(Student.student_code == code))
        if not student:
            legacy_code = f"STU-{index:04d}"
            legacy = db.scalar(select(Student).where(Student.student_code == legacy_code))
            if legacy and legacy.full_name == f"Demo Candidate {index:02d}":
                student = legacy
                student.student_code = code
        if not student:
            student = Student(student_code=code)
            db.add(student)
        first_name = FIRST_NAMES[(index - 1) % len(FIRST_NAMES)]
        last_name = LAST_NAMES[(index - 1) // len(FIRST_NAMES)]
        email = f"candidate{index:04d}@example.test"
        phone = f"000000{index:04d}"
        student.full_name = f"{first_name} {last_name}"
        student.college_id = colleges[(index - 1) % len(colleges)].id
        student.registration_number = f"DEMO-REG-{2027 + (index % 2)}-{index:04d}"
        student.email = email
        student.normalized_email = email
        student.phone = phone
        student.normalized_phone = phone
        student.branch = BRANCHES[(index * 3) % len(BRANCHES)]
        student.degree = "B.Tech"
        student.graduation_year = 2027 if index % 2 else 2028
        student.cgpa = round(6.4 + (index * 37 % 35) / 10, 1)
        student.backlog_count = 1 if index % 9 == 0 else 0
        students.append(student)
    db.flush()
    return students


def _remove_legacy_sample_applications(db, students):
    student_ids = {student.id for student in students}
    old_codes = {f"APP-{index:05d}" for index in range(1, 51)}
    sample_codes = {f"DEMO-APP-{index:04d}" for index in range(1, 201)}
    all_applications = db.scalars(select(Application)).all()
    sample_ids = [
        row.id for row in all_applications
        if row.student_id in student_ids
        and (row.application_code in sample_codes or row.application_code in old_codes)
    ]
    if sample_ids:
        db.execute(delete(RoundResult).where(RoundResult.application_id.in_(sample_ids)))
        db.execute(delete(Application).where(Application.id.in_(sample_ids)))
        db.flush()


def _ensure_applications(db, students, drives):
    all_applications = db.scalars(select(Application)).all()
    occupied_pairs = {
        (row.student_id, row.drive_id)
        for row in all_applications
    }
    plans = []
    planned_pairs = set()
    for student_index, student in enumerate(students):
        for slot in range(4):
            start_index = (student_index * 7 + slot * 11) % len(drives)
            drive_index = None
            for offset in range(len(drives)):
                candidate_index = (start_index + offset) % len(drives)
                pair = (student.id, drives[candidate_index].id)
                if pair not in occupied_pairs and pair not in planned_pairs:
                    drive_index = candidate_index
                    break
            if drive_index is None:
                raise RuntimeError(f"No sample recruitment drive is available for {student.student_code}")
            drive = drives[drive_index]
            planned_pairs.add((student.id, drive.id))
            plans.append((student, drive))

    applications = []
    for index, (student, drive) in enumerate(plans, start=1):
        code = f"DEMO-APP-{index:04d}"
        application = Application(
            application_code=code,
            student_id=student.id,
            drive_id=drive.id,
            application_status=ApplicationStatus.ONLINE_TEST_PENDING,
        )
        db.add(application)
        applications.append(application)
    db.flush()
    return applications


def _seed_round_results(db, applications):
    rng = random.Random(2027)
    order = list(range(len(applications)))
    rng.shuffle(order)
    online_passed = set(order[:160])
    online_failed = set(order[160:180])
    technical_order = list(online_passed)
    rng.shuffle(technical_order)
    technical_passed = set(technical_order[:120])
    technical_failed = set(technical_order[120:140])
    hr_order = list(technical_passed)
    rng.shuffle(hr_order)
    hr_passed = set(hr_order[:45])
    hr_failed = set(hr_order[45:90])

    results = []
    for index, application in enumerate(applications):
        if index in online_passed:
            online_status = RoundStatus.PASSED
        elif index in online_failed:
            online_status = RoundStatus.FAILED
        else:
            online_status = RoundStatus.PENDING
        results.append(_round_result(application, "ONLINE", online_status, index))

        if index in online_passed:
            technical_status = (
                RoundStatus.PASSED if index in technical_passed
                else RoundStatus.FAILED if index in technical_failed
                else RoundStatus.PENDING
            )
            results.append(_round_result(application, "TECHNICAL", technical_status, index))

        if index in technical_passed:
            hr_status = (
                RoundStatus.PASSED if index in hr_passed
                else RoundStatus.FAILED if index in hr_failed
                else RoundStatus.PENDING
            )
            results.append(_round_result(application, "HR", hr_status, index))

        if index in online_failed or index in technical_failed or index in hr_failed:
            application.application_status = ApplicationStatus.REJECTED
            application.rejection_reason = "Synthetic sample outcome; not a hiring decision."
        elif index in hr_passed:
            application.application_status = ApplicationStatus.SELECTED
        elif index in technical_passed:
            application.application_status = ApplicationStatus.HR_PENDING
        elif index in online_passed:
            application.application_status = ApplicationStatus.TECHNICAL_PENDING
        else:
            application.application_status = ApplicationStatus.ONLINE_TEST_PENDING
    db.add_all(results)


def _round_result(application, round_type, status, index):
    feedback = None
    score = None
    evaluated_at = None
    if status != RoundStatus.PENDING:
        evaluated_at = datetime.utcnow()
        if status == RoundStatus.PASSED:
            score = 65 + (index * 17 % 34)
            feedback = "Sample evaluation: demonstrated the expected fundamentals."
        else:
            score = 32 + (index * 11 % 28)
            feedback = "Sample evaluation: further assessment would be recommended."
    return RoundResult(
        application_id=application.id,
        round_type=round_type,
        result_status=status,
        score=score,
        maximum_score=100,
        feedback=feedback,
        evaluated_at=evaluated_at,
    )


def seed_database():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        _ensure_users(db)
        existing_students = db.scalar(
            select(Student.id).where(Student.student_code.like("DEMO-STU-%")).limit(1)
        )
        existing_apps = db.scalar(
            select(Application.id).where(Application.application_code == "DEMO-APP-0200").limit(1)
        )
        if existing_students and existing_apps:
            db.commit()
            print("Synthetic sample dataset is already present.")
            return

        colleges = _ensure_colleges(db)
        drives = _ensure_drives(db)
        students = _ensure_students(db, colleges)
        _remove_legacy_sample_applications(db, students)
        applications = _ensure_applications(db, students, drives)
        _seed_round_results(db, applications)
        db.commit()
        print(
            "Synthetic sample dataset created: 40 colleges, 40 drives, "
            "50 students, 200 applications, 200 online results, "
            "160 technical evaluations, 120 HR evaluations, 45 selected."
        )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
