import enum
import uuid
from datetime import date, datetime
from sqlalchemy import Boolean, Date, DateTime, Enum, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base


def uuid_value(): return str(uuid.uuid4())


class UserRole(str, enum.Enum):
    SUPER_ADMIN = "SUPER_ADMIN"
    RECRUITMENT_ADMIN = "RECRUITMENT_ADMIN"
    ONLINE_TEST_EVALUATOR = "ONLINE_TEST_EVALUATOR"
    TECHNICAL_INTERVIEWER = "TECHNICAL_INTERVIEWER"
    HR_INTERVIEWER = "HR_INTERVIEWER"
    MANAGEMENT_VIEWER = "MANAGEMENT_VIEWER"


class RoundStatus(str, enum.Enum):
    PENDING = "PENDING"
    PASSED = "PASSED"
    FAILED = "FAILED"
    ON_HOLD = "ON_HOLD"
    NOT_ATTENDED = "NOT_ATTENDED"
    WITHDRAWN = "WITHDRAWN"


class ApplicationStatus(str, enum.Enum):
    REGISTERED = "REGISTERED"
    ONLINE_TEST_PENDING = "ONLINE_TEST_PENDING"
    TECHNICAL_PENDING = "TECHNICAL_PENDING"
    HR_PENDING = "HR_PENDING"
    SELECTED = "SELECTED"
    REJECTED = "REJECTED"
    ON_HOLD = "ON_HOLD"
    WITHDRAWN = "WITHDRAWN"


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_value)
    full_name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(Enum(UserRole))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class College(Base):
    __tablename__ = "colleges"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_value)
    college_code: Mapped[str] = mapped_column(String(50), unique=True)
    college_name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str] = mapped_column(String(100), default="India")
    placement_officer: Mapped[str | None] = mapped_column(String(200), nullable=True)
    contact_number: Mapped[str | None] = mapped_column(String(30), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    students: Mapped[list["Student"]] = relationship(back_populates="college")


class Student(Base):
    __tablename__ = "students"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_value)
    student_code: Mapped[str] = mapped_column(String(50), unique=True)
    full_name: Mapped[str] = mapped_column(String(200))
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"))
    registration_number: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(320), unique=True)
    normalized_email: Mapped[str] = mapped_column(String(320), unique=True)
    phone: Mapped[str] = mapped_column(String(30))
    normalized_phone: Mapped[str] = mapped_column(String(30), unique=True)
    branch: Mapped[str] = mapped_column(String(100))
    degree: Mapped[str] = mapped_column(String(100), default="B.Tech")
    graduation_year: Mapped[int] = mapped_column(Integer)
    cgpa: Mapped[float] = mapped_column(Float)
    backlog_count: Mapped[int] = mapped_column(Integer, default=0)
    resume_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    college: Mapped["College"] = relationship(back_populates="students")
    applications: Mapped[list["Application"]] = relationship(back_populates="student")
    __table_args__ = (
        UniqueConstraint("college_id", "registration_number", name="uq_college_registration"),
        Index("ix_students_college_branch_year", "college_id", "branch", "graduation_year"),
    )


class RecruitmentDrive(Base):
    __tablename__ = "recruitment_drives"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_value)
    drive_code: Mapped[str] = mapped_column(String(50), unique=True)
    drive_name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    recruitment_year: Mapped[int] = mapped_column(Integer)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")
    min_cgpa: Mapped[float] = mapped_column(Float, default=0)
    max_backlogs: Mapped[int] = mapped_column(Integer, default=999)
    eligible_branches: Mapped[str] = mapped_column(String(500), default="")
    eligible_graduation_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    applications: Mapped[list["Application"]] = relationship(back_populates="drive")


class Application(Base):
    __tablename__ = "applications"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_value)
    application_code: Mapped[str] = mapped_column(String(50), unique=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"))
    drive_id: Mapped[str] = mapped_column(ForeignKey("recruitment_drives.id"))
    application_status: Mapped[ApplicationStatus] = mapped_column(Enum(ApplicationStatus), default=ApplicationStatus.ONLINE_TEST_PENDING)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    applied_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    student: Mapped["Student"] = relationship(back_populates="applications")
    drive: Mapped["RecruitmentDrive"] = relationship(back_populates="applications")
    round_results: Mapped[list["RoundResult"]] = relationship(back_populates="application")
    __table_args__ = (
        UniqueConstraint("student_id", "drive_id", name="uq_student_drive"),
        Index("ix_applications_drive_status", "drive_id", "application_status"),
    )


class RoundResult(Base):
    __tablename__ = "round_results"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_value)
    application_id: Mapped[str] = mapped_column(ForeignKey("applications.id"))
    round_type: Mapped[str] = mapped_column(String(20))
    result_status: Mapped[RoundStatus] = mapped_column(Enum(RoundStatus), default=RoundStatus.PENDING)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    maximum_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    interviewer_id: Mapped[str | None] = mapped_column(String, ForeignKey("users.id"), nullable=True)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    evaluated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    application: Mapped["Application"] = relationship(back_populates="round_results")
    __table_args__ = (
        UniqueConstraint("application_id", "round_type", name="uq_application_round"),
        Index("ix_round_results_round_status", "round_type", "result_status"),
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_value)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(40))
    entity_type: Mapped[str] = mapped_column(String(60), index=True)
    entity_id: Mapped[str] = mapped_column(String(100), index=True)
    old_values: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_values: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
