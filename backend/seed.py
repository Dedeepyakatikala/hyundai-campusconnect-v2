import os
from datetime import date
from passlib.context import CryptContext
from sqlalchemy import select

from app.db import Base, engine, SessionLocal
from app.models import College, RecruitmentDrive, Student, User, UserRole, Application, ApplicationStatus, RoundResult, RoundStatus

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
Base.metadata.create_all(bind=engine)
db = SessionLocal()

if not db.scalar(select(User)):
    roles = [
        ("Super Admin", "superadmin@example.com", "SUPER_ADMIN"),
        ("Recruitment Admin", "recruitment@example.com", "RECRUITMENT_ADMIN"),
        ("Online Evaluator", "online@example.com", "ONLINE_TEST_EVALUATOR"),
        ("Technical Interviewer", "technical@example.com", "TECHNICAL_INTERVIEWER"),
        ("HR Interviewer", "hr@example.com", "HR_INTERVIEWER"),
        ("Management Viewer", "viewer@example.com", "MANAGEMENT_VIEWER"),
    ]
    for name, email, role in roles:
        db.add(User(full_name=name, email=email, password_hash=pwd.hash("Campus@2027!"), role=UserRole(role)))

college_data = [
    ("IITC", "International Institute of Technology", "Chennai", "Tamil Nadu"),
    ("VPEC", "Vidyapeeth Engineering College", "Pune", "Maharashtra"),
    ("NECG", "National Engineering College", "Gurugram", "Haryana"),
    ("BTEC", "Bengal Technical College", "Kolkata", "West Bengal"),
    ("SKIE", "South Karnataka Institute of Engineering", "Bengaluru", "Karnataka"),
]
colleges = []
for code, name, city, state in college_data:
    college = db.scalar(select(College).where(College.college_code == code))
    if not college:
        college = College(college_code=code, college_name=name, city=city, state=state,
                          placement_officer="Placement Office", status="ACTIVE")
        db.add(college); db.flush()
    colleges.append(college)

drives = []
for code, name, year in [
    ("HYU-2027", "Hyundai Campus Recruitment 2027", 2027),
    ("GET-2028", "Graduate Engineer Trainee 2028", 2028),
]:
    drive = db.scalar(select(RecruitmentDrive).where(RecruitmentDrive.drive_code == code))
    if not drive:
        drive = RecruitmentDrive(drive_code=code, drive_name=name, recruitment_year=year,
                                 start_date=date(year, 7, 1), end_date=date(year, 8, 31), status="ACTIVE")
        db.add(drive); db.flush()
    drives.append(drive)

branches = ["CSE", "ECE", "EEE", "Mechanical", "Automobile"]
created_students = []
for i in range(1, 51):
    student_code = f"STU-{i:04d}"
    student = db.scalar(select(Student).where(Student.student_code == student_code))
    if not student:
        college = colleges[(i - 1) % len(colleges)]
        email = f"student{i:03d}@example.test"
        student = Student(
            student_code=student_code, full_name=f"Demo Candidate {i:02d}",
            college_id=college.id, registration_number=f"{college.college_code}-{i:04d}",
            email=email, normalized_email=email, phone=f"900000{i:04d}"[-10:] if i >= 10 else f"900000000{i}",
            normalized_phone=f"900000{i:04d}"[-10:] if i >= 10 else f"900000000{i}",
            branch=branches[(i - 1) % len(branches)], degree="B.Tech",
            graduation_year=2027 if i % 2 else 2028, cgpa=round(6.5 + (i % 35) / 10, 1),
            backlog_count=0 if i % 4 else 1,
        )
        db.add(student); db.flush()
    created_students.append(student)

for i, student in enumerate(created_students):
    drive = drives[0] if i < 38 else drives[1]
    application = db.scalar(select(Application).where(Application.student_id == student.id, Application.drive_id == drive.id))
    if not application:
        application = Application(application_code=f"APP-{i+1:05d}", student_id=student.id, drive_id=drive.id)
        db.add(application); db.flush()
        online_status = RoundStatus.PASSED if i < 28 else (RoundStatus.FAILED if i < 38 else RoundStatus.PENDING)
        online = RoundResult(application_id=application.id, round_type="ONLINE", result_status=online_status,
                             score=75 if online_status == RoundStatus.PASSED else 45, maximum_score=100)
        db.add(online)
        if i < 22:
            technical_status = RoundStatus.PASSED if i < 16 else RoundStatus.FAILED
            db.add(RoundResult(application_id=application.id, round_type="TECHNICAL",
                               result_status=technical_status, score=78 if i < 16 else 48, maximum_score=100))
        if i < 12:
            hr_status = RoundStatus.PASSED if i < 8 else RoundStatus.FAILED
            db.add(RoundResult(application_id=application.id, round_type="HR",
                               result_status=hr_status, score=82 if i < 8 else 55, maximum_score=100))

        if i < 8:
            application.application_status = ApplicationStatus.SELECTED
        elif i < 12:
            application.application_status = ApplicationStatus.REJECTED
        elif i < 16:
            application.application_status = ApplicationStatus.HR_PENDING
        elif i < 22:
            application.application_status = ApplicationStatus.REJECTED
        elif i < 28:
            application.application_status = ApplicationStatus.TECHNICAL_PENDING
        elif i < 38:
            application.application_status = ApplicationStatus.REJECTED
        else:
            application.application_status = ApplicationStatus.ONLINE_TEST_PENDING

db.commit()
db.close()
print("Development seed data created.")
