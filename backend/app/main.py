import csv
import io
import json
import os
import uuid
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.responses import Response, StreamingResponse
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr, Field, ValidationError
from sqlalchemy import case, desc, func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dotenv import load_dotenv
load_dotenv()

from .db import Base, engine, get_db
from .models import Application, ApplicationStatus, AuditLog, College, RecruitmentDrive, RoundResult, RoundStatus, Student, User, UserRole

Base.metadata.create_all(bind=engine)


def ensure_drive_eligibility_columns():
    existing = {column["name"] for column in inspect(engine).get_columns("recruitment_drives")}
    additions = {
        "min_cgpa": "FLOAT NOT NULL DEFAULT 0",
        "max_backlogs": "INTEGER NOT NULL DEFAULT 999",
        "eligible_branches": "VARCHAR(500) NOT NULL DEFAULT ''",
        "eligible_graduation_year": "INTEGER",
    }
    with engine.begin() as connection:
        for column, definition in additions.items():
            if column not in existing:
                connection.execute(text(f"ALTER TABLE recruitment_drives ADD COLUMN {column} {definition}"))
        application_columns = {column["name"] for column in inspect(engine).get_columns("applications")}
        if "rejection_reason" not in application_columns:
            connection.execute(text("ALTER TABLE applications ADD COLUMN rejection_reason TEXT"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_applications_drive_status ON applications (drive_id, application_status)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_round_results_round_status ON round_results (round_type, result_status)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_students_college_branch_year ON students (college_id, branch, graduation_year)"))


ensure_drive_eligibility_columns()

JWT_SECRET = os.getenv("JWT_SECRET", "development-only-secret-change-before-production")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
TOKEN_MINUTES = int(os.getenv("ACCESS_TOKEN_MINUTES", "10080"))
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer = HTTPBearer(auto_error=False)

app = FastAPI(title="HYUNDAI CAMPUSCONNECT API", version="1.0.0")
origins = [item.strip() for item in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if item.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CollegeCreate(BaseModel):
    college_code: str
    college_name: str
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: str = "India"
    placement_officer: Optional[str] = None
    contact_number: Optional[str] = None


class StudentCreate(BaseModel):
    student_code: Optional[str] = None
    full_name: str = Field(min_length=2)
    college_id: str
    registration_number: str
    email: EmailStr
    phone: str
    branch: str
    degree: str = "B.Tech"
    graduation_year: int = Field(ge=2024, le=2035)
    cgpa: float = Field(ge=0, le=10)
    backlog_count: int = Field(ge=0, default=0)


class DriveCreate(BaseModel):
    drive_code: Optional[str] = None
    drive_name: str
    description: Optional[str] = None
    recruitment_year: int
    start_date: date
    end_date: date
    status: str = "DRAFT"
    min_cgpa: float = Field(ge=0, le=10, default=0)
    max_backlogs: int = Field(ge=0, default=999)
    eligible_branches: list[str] = Field(default_factory=list)
    eligible_graduation_year: Optional[int] = None


class CollegeUpdate(CollegeCreate):
    pass


class StudentUpdate(BaseModel):
    full_name: str = Field(min_length=2)
    college_id: str
    registration_number: str
    email: EmailStr
    phone: str
    branch: str
    degree: str = "B.Tech"
    graduation_year: int = Field(ge=2024, le=2035)
    cgpa: float = Field(ge=0, le=10)
    backlog_count: int = Field(ge=0, default=0)


class DriveUpdate(DriveCreate):
    pass


class ApplicationCreate(BaseModel):
    student_id: str
    drive_id: str


class ResultUpdate(BaseModel):
    application_id: str
    round_type: str
    result_status: RoundStatus
    score: Optional[float] = None
    maximum_score: Optional[float] = None
    feedback: Optional[str] = None


class UserCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    role: UserRole


class UserStatusUpdate(BaseModel):
    is_active: bool


class UserUpdate(BaseModel):
    full_name: str
    role: UserRole


class PasswordReset(BaseModel):
    password: str = Field(min_length=12, max_length=72)


class BulkResultUpdate(BaseModel):
    application_ids: list[str] = Field(min_length=1, max_length=100)
    round_type: str
    result_status: RoundStatus
    score: Optional[float] = None
    maximum_score: Optional[float] = None
    feedback: Optional[str] = None


def create_token(user_id: str):
    expire = datetime.utcnow() + timedelta(minutes=TOKEN_MINUTES)
    return jwt.encode({"sub": user_id, "exp": expire}, JWT_SECRET, algorithm=JWT_ALGORITHM)


def current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)):
    if credentials is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Inactive or unknown account")
    return user


def require_admin(user: User = Depends(current_user)):
    if user.role not in (UserRole.SUPER_ADMIN, UserRole.RECRUITMENT_ADMIN):
        raise HTTPException(status_code=403, detail="Administrator permission required")
    return user


def require_super_admin(user: User = Depends(current_user)):
    if user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Super administrator permission required")
    return user


def audit(db: Session, user: User, action: str, entity_type: str, entity_id: str,
          old_values: dict | None = None, new_values: dict | None = None):
    db.add(AuditLog(
        user_id=user.id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        old_values=json.dumps(old_values, default=str) if old_values is not None else None,
        new_values=json.dumps(new_values, default=str) if new_values is not None else None,
    ))


def normalize_phone(value: str):
    digits = "".join(char for char in value if char.isdigit())
    if len(digits) < 10 or len(digits) > 15:
        raise HTTPException(status_code=422, detail="Phone number must contain 10 to 15 digits")
    return digits


COLLEGE_IMPORT_FIELDS = ["college_code", "college_name", "email", "city", "state", "address", "placement_officer", "contact_number"]
STUDENT_IMPORT_FIELDS = ["full_name", "college_code", "registration_number", "email", "phone",
                         "branch", "degree", "graduation_year", "cgpa", "backlog_count"]


async def parse_csv_upload(upload: UploadFile, entity: str):
    if entity not in ("colleges", "students"):
        raise HTTPException(status_code=404, detail="Unsupported import type")
    if not upload.filename or not upload.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload a .csv file")
    content = await upload.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="CSV file exceeds 5 MB")
    try:
        text_content = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="CSV must be encoded as UTF-8")
    reader = csv.DictReader(io.StringIO(text_content))
    required_headers = set(COLLEGE_IMPORT_FIELDS if entity == "colleges" else STUDENT_IMPORT_FIELDS)
    headers = {str(header or "").strip().lower() for header in (reader.fieldnames or [])}
    missing = required_headers - headers
    if missing:
        raise HTTPException(status_code=422, detail=f"CSV is missing columns: {', '.join(sorted(missing))}")
    records = []
    try:
        for row_number, raw in enumerate(reader, start=2):
            extras = raw.get(None) or []
            values = {str(key or "").strip().lower(): (value or "").strip()
                      for key, value in raw.items() if key is not None}
            if extras:
                values["__extra_columns"] = ", ".join(extras)
            if not any(values.values()):
                continue
            records.append((row_number, values))
    except csv.Error as error:
        raise HTTPException(status_code=400, detail=f"Malformed CSV: {error}")
    return records


def validate_csv_records(entity: str, records: list[tuple[int, dict]], db: Session):
    seen_codes: set[str] = set()
    seen_emails: set[str] = set()
    seen_phones: set[str] = set()
    seen_registrations: set[tuple[str, str]] = set()
    college_ids = {row.college_code.casefold(): row.id for row in db.scalars(select(College)).all()}
    results = []
    for row_number, raw in records:
        errors: list[str] = []
        if raw.get("__extra_columns"):
            errors.append("Row contains values beyond the CSV template columns")
        record: dict = {}
        if entity == "colleges":
            code = raw.get("college_code", "").strip().upper()
            name = raw.get("college_name", "").strip()
            if not code:
                errors.append("College code is required")
            elif code in seen_codes or db.scalar(select(College.id).where(College.college_code == code)):
                errors.append("College code already exists in this file or database")
            if not name:
                errors.append("College name is required")
            if raw.get("email"):
                try:
                    record["email"] = CollegeCreate.model_validate({
                        "college_code": code, "college_name": name, "email": raw["email"]
                    }).email
                except ValidationError:
                    errors.append("College email is invalid")
            if code:
                seen_codes.add(code)
            record.update({
                "college_code": code, "college_name": name, "address": raw.get("address") or None,
                "city": raw.get("city") or None, "state": raw.get("state") or None,
                "placement_officer": raw.get("placement_officer") or None,
                "contact_number": raw.get("contact_number") or None, "country": "India",
            })
        else:
            required = ["full_name", "college_code", "registration_number", "email", "phone", "branch",
                        "graduation_year", "cgpa", "backlog_count"]
            for key in required:
                if not raw.get(key):
                    errors.append(f"{key.replace('_', ' ').title()} is required")
            college_code = raw.get("college_code", "").strip().casefold()
            college_id = college_ids.get(college_code)
            if raw.get("college_code") and not college_id:
                errors.append(f"College code '{raw['college_code']}' does not exist")
            email = raw.get("email", "").lower().strip()
            if email:
                try:
                    email = str(StudentCreate.model_validate({
                        "full_name": raw.get("full_name") or "CSV Candidate",
                        "college_id": college_id or "unresolved", "registration_number": raw.get("registration_number") or "unresolved",
                        "email": email, "phone": "9876543210", "branch": raw.get("branch") or "Other",
                        "graduation_year": int(raw.get("graduation_year") or 2027), "cgpa": float(raw.get("cgpa") or 0),
                    }).email).lower()
                except (ValidationError, ValueError):
                    errors.append("Email or student fields have invalid format")
                if email in seen_emails or db.scalar(select(Student.id).where(Student.normalized_email == email)):
                    errors.append("Email already exists in this file or database")
                seen_emails.add(email)
            try:
                phone = normalize_phone(raw.get("phone", ""))
                if phone in seen_phones or db.scalar(select(Student.id).where(Student.normalized_phone == phone)):
                    errors.append("Phone already exists in this file or database")
                seen_phones.add(phone)
            except HTTPException:
                phone = ""
                errors.append("Phone must contain 10 to 15 digits")
            registration = raw.get("registration_number", "").strip()
            pair = (college_id or "", registration.casefold())
            if college_id and registration:
                if pair in seen_registrations or db.scalar(select(Student.id).where(
                    Student.college_id == college_id, Student.registration_number == registration)):
                    errors.append("College registration number already exists in this file or database")
                seen_registrations.add(pair)
            try:
                graduation_year = int(raw.get("graduation_year") or 0)
                cgpa = float(raw.get("cgpa") or 0)
                backlog_count = int(raw.get("backlog_count") or 0)
                degree = raw.get("degree") or "B.Tech"
                if graduation_year < 2024 or graduation_year > 2035:
                    errors.append("Graduation year must be from 2024 to 2035")
                if cgpa < 0 or cgpa > 10:
                    errors.append("CGPA must be between 0 and 10")
                if backlog_count < 0:
                    errors.append("Backlog count cannot be negative")
            except ValueError:
                graduation_year, cgpa, backlog_count, degree = 0, 0, 0, raw.get("degree") or "B.Tech"
                errors.append("Graduation year, CGPA, and backlog count must be numeric")
            record = {
                "full_name": raw.get("full_name", "").strip(), "college_id": college_id,
                "registration_number": registration, "email": email, "normalized_email": email,
                "phone": phone, "normalized_phone": phone, "branch": raw.get("branch", "").strip(),
                "degree": degree, "graduation_year": graduation_year, "cgpa": cgpa,
                "backlog_count": backlog_count,
            }
        results.append({"row_number": row_number, "data": raw, "record": record,
                        "valid": not errors, "errors": errors})
    return results


@app.get("/api/v1/imports/templates/{entity}")
def import_template(entity: str, _=Depends(require_admin)):
    if entity not in ("colleges", "students"):
        raise HTTPException(status_code=404, detail="Unsupported import type")
    fields = COLLEGE_IMPORT_FIELDS if entity == "colleges" else STUDENT_IMPORT_FIELDS
    buffer = io.StringIO()
    csv.writer(buffer).writerow(fields)
    return Response(content=buffer.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{entity}-template.csv"'})


@app.post("/api/v1/imports/{entity}/preview")
async def import_preview(entity: str, file: UploadFile = File(...),
                         db: Session = Depends(get_db), _=Depends(require_admin)):
    records = await parse_csv_upload(file, entity)
    rows = validate_csv_records(entity, records, db)
    return {"entity": entity, "total_rows": len(rows),
            "valid_rows": sum(1 for row in rows if row["valid"]),
            "invalid_rows": sum(1 for row in rows if not row["valid"]),
            "rows": rows}


@app.post("/api/v1/imports/{entity}/commit")
async def import_commit(entity: str, file: UploadFile = File(...),
                        db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    records = await parse_csv_upload(file, entity)
    rows = validate_csv_records(entity, records, db)
    for row in rows:
        if not row["valid"]:
            continue
        try:
            if entity == "colleges":
                model = College(**row["record"])
                db.add(model); db.flush()
                audit(db, actor, "IMPORT_CREATE", "COLLEGE", model.id,
                      new_values={"college_code": model.college_code, "college_name": model.college_name})
            else:
                model = Student(student_code=f"STU-{uuid.uuid4().hex[:8].upper()}", **row["record"])
                db.add(model); db.flush()
                audit(db, actor, "IMPORT_CREATE", "STUDENT", model.id,
                      new_values={"student_code": model.student_code, "college_id": model.college_id})
            db.commit()
            row["imported"] = True
        except IntegrityError:
            db.rollback()
            row["valid"] = False
            row["imported"] = False
            row["errors"].append("Record conflicts with an existing database record")
        except Exception:
            db.rollback()
            raise
    for row in rows:
        if not row["valid"]:
            row["imported"] = False
    return {"entity": entity, "total_rows": len(rows),
            "succeeded": sum(1 for row in rows if row.get("imported")),
            "failed": sum(1 for row in rows if not row.get("imported")),
            "rows": rows}


@app.on_event("startup")
def seed_database():
    db = SessionLocalLocal()
    try:
        if not db.scalar(select(User)):
            admin_email = os.getenv("ADMIN_EMAIL", "admin@example.com")
            admin_password = os.getenv("ADMIN_PASSWORD")
            if not admin_password:
                admin_password = "Campus@2027!" if os.getenv("ENVIRONMENT", "development") != "production" else None
            if admin_password:
                if len(admin_password.encode("utf-8")) > 72:
                    raise RuntimeError("ADMIN_PASSWORD must be at most 72 UTF-8 bytes when using bcrypt")
                db.add(User(full_name="CampusConnect Administrator", email=admin_email,
                            password_hash=pwd_context.hash(admin_password), role=UserRole.SUPER_ADMIN))
                db.commit()
    finally:
        db.close()


from .db import SessionLocal as SessionLocalLocal


@app.get("/api/v1/health")
def health():
    return {"status": "healthy", "service": "HYUNDAI CAMPUSCONNECT"}


@app.post("/api/v1/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    if len(payload.password.encode("utf-8")) > 72:
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not pwd_context.verify(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is inactive")
    return {"access_token": create_token(user.id)}


@app.get("/api/v1/auth/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "full_name": user.full_name, "email": user.email, "role": user.role.value}


@app.get("/api/v1/lookups")
def lookups(db: Session = Depends(get_db), _=Depends(current_user)):
    return {
        "colleges": [{"id": row.id, "college_code": row.college_code, "college_name": row.college_name}
                     for row in db.scalars(select(College).where(College.status == "ACTIVE").order_by(College.college_name)).all()],
        "drives": [{"id": row.id, "drive_code": row.drive_code, "drive_name": row.drive_name,
                    "status": row.status, "min_cgpa": row.min_cgpa, "max_backlogs": row.max_backlogs}
                   for row in db.scalars(select(RecruitmentDrive).order_by(RecruitmentDrive.drive_name)).all()],
    }


@app.get("/api/v1/users")
def users(db: Session = Depends(get_db), _=Depends(require_super_admin)):
    return [{"id": u.id, "full_name": u.full_name, "email": u.email, "role": u.role.value,
             "is_active": u.is_active, "created_at": u.created_at.isoformat()}
            for u in db.scalars(select(User).order_by(User.created_at.desc())).all()]


@app.post("/api/v1/users", status_code=201)
def create_user(payload: UserCreate, db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    if len(payload.password.encode("utf-8")) > 72:
        raise HTTPException(status_code=422, detail="Password must be at most 72 UTF-8 bytes")
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="Email already exists")
    user = User(full_name=payload.full_name, email=email, password_hash=pwd_context.hash(payload.password), role=payload.role)
    db.add(user); db.flush()
    audit(db, actor, "CREATE", "USER", user.id, new_values={"email": user.email, "role": user.role.value, "is_active": True})
    db.commit(); db.refresh(user)
    return {"id": user.id, "full_name": user.full_name, "email": user.email, "role": user.role.value, "is_active": user.is_active}


@app.put("/api/v1/users/{user_id}")
def update_user(user_id: str, payload: UserUpdate, db: Session = Depends(get_db),
                actor: User = Depends(require_super_admin)):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Account not found")
    if target.role == UserRole.SUPER_ADMIN and payload.role != UserRole.SUPER_ADMIN and target.is_active:
        active_admins = db.scalar(select(func.count(User.id)).where(
            User.role == UserRole.SUPER_ADMIN, User.is_active.is_(True)))
        if active_admins <= 1:
            raise HTTPException(status_code=400, detail="At least one active super administrator must remain")
    old_values = {"full_name": target.full_name, "role": target.role.value}
    target.full_name = payload.full_name.strip()
    target.role = payload.role
    audit(db, actor, "UPDATE", "USER", target.id, old_values=old_values,
          new_values={"full_name": target.full_name, "role": target.role.value})
    db.commit()
    return {"id": target.id, "full_name": target.full_name, "email": target.email,
            "role": target.role.value, "is_active": target.is_active}


@app.patch("/api/v1/users/{user_id}/status")
def update_user_status(user_id: str, payload: UserStatusUpdate, db: Session = Depends(get_db),
                       actor: User = Depends(require_super_admin)):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Account not found")
    if target.id == actor.id and not payload.is_active:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own account")
    if target.role == UserRole.SUPER_ADMIN and target.is_active and not payload.is_active:
        active_admins = db.scalar(select(func.count(User.id)).where(
            User.role == UserRole.SUPER_ADMIN, User.is_active.is_(True)))
        if active_admins <= 1:
            raise HTTPException(status_code=400, detail="At least one active super administrator must remain")
    old = {"is_active": target.is_active}
    target.is_active = payload.is_active
    audit(db, actor, "DEACTIVATE" if not payload.is_active else "ACTIVATE", "USER", target.id,
          old_values=old, new_values={"is_active": target.is_active})
    db.commit()
    return {"id": target.id, "is_active": target.is_active}


@app.post("/api/v1/users/{user_id}/reset-password")
def reset_user_password(user_id: str, payload: PasswordReset, db: Session = Depends(get_db),
                        actor: User = Depends(require_super_admin)):
    if len(payload.password.encode("utf-8")) > 72:
        raise HTTPException(status_code=422, detail="Password must be at most 72 UTF-8 bytes")
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Account not found")
    target.password_hash = pwd_context.hash(payload.password)
    audit(db, actor, "RESET_PASSWORD", "USER", target.id,
          new_values={"password_reset": True})
    db.commit()
    return {"id": target.id, "password_reset": True}


@app.get("/api/v1/audit-logs")
def audit_logs(page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
               entity_type: str = "", action: str = "", db: Session = Depends(get_db),
               _=Depends(require_super_admin)):
    stmt = select(AuditLog)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type.upper())
    if action:
        stmt = stmt.where(AuditLog.action == action.upper())
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(stmt.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    users_by_id = {u.id: u.email for u in db.scalars(select(User)).all()}
    return {"items": [{"id": row.id, "actor": users_by_id.get(row.user_id, "Deleted account"),
                       "action": row.action, "entity_type": row.entity_type, "entity_id": row.entity_id,
                       "old_values": row.old_values, "new_values": row.new_values,
                       "created_at": row.created_at.isoformat()} for row in items],
            "total": total, "page": page, "page_size": page_size}


@app.get("/api/v1/colleges")
def colleges(search: str = "", city: str = "", state: str = "", status_value: str = Query("", alias="status"),
             page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
             sort_by: str = "college_name", sort_order: str = "asc",
             db: Session = Depends(get_db), _=Depends(current_user)):
    stmt = select(College)
    if search:
        stmt = stmt.where(College.college_name.ilike(f"%{search}%") |
                          College.college_code.ilike(f"%{search}%") |
                          College.city.ilike(f"%{search}%"))
    if city:
        stmt = stmt.where(College.city.ilike(f"%{city}%"))
    if state:
        stmt = stmt.where(College.state.ilike(f"%{state}%"))
    if status_value:
        stmt = stmt.where(College.status == status_value.upper())
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    orderable = {"college_code": College.college_code, "college_name": College.college_name,
                 "city": College.city, "state": College.state, "status": College.status}
    sort_column = orderable.get(sort_by, College.college_name)
    stmt = stmt.order_by(desc(sort_column) if sort_order.lower() == "desc" else sort_column.asc())
    records = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    items = [{"id": c.id, "college_code": c.college_code, "college_name": c.college_name,
             "email": c.email, "address": c.address, "country": c.country,
             "city": c.city, "state": c.state, "placement_officer": c.placement_officer,
             "contact_number": c.contact_number,
             "status": c.status} for c in records]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@app.post("/api/v1/colleges", status_code=201)
def create_college(payload: CollegeCreate, db: Session = Depends(get_db), _=Depends(require_admin)):
    code = payload.college_code.upper().strip()
    if db.scalar(select(College).where(College.college_code == code)):
        raise HTTPException(status_code=409, detail="College code already exists")
    college_values = payload.model_dump()
    college_values["college_code"] = code
    college = College(**college_values)
    db.add(college); db.flush()
    audit(db, _, "CREATE", "COLLEGE", college.id,
          new_values={"college_code": college.college_code, "college_name": college.college_name})
    db.commit(); db.refresh(college)
    return {"id": college.id, "college_code": college.college_code, "college_name": college.college_name}


@app.put("/api/v1/colleges/{college_id}")
def update_college(college_id: str, payload: CollegeUpdate, db: Session = Depends(get_db), _=Depends(require_admin)):
    college = db.get(College, college_id)
    if not college:
        raise HTTPException(status_code=404, detail="College not found")
    code = payload.college_code.upper().strip()
    duplicate = db.scalar(select(College).where(College.college_code == code, College.id != college_id))
    if duplicate:
        raise HTTPException(status_code=409, detail="College code already exists")
    old_values = {"college_code": college.college_code, "college_name": college.college_name,
                  "city": college.city, "state": college.state, "status": college.status}
    for key, value in payload.model_dump().items():
        setattr(college, key, code if key == "college_code" else value)
    audit(db, _, "UPDATE", "COLLEGE", college.id, old_values=old_values,
          new_values={"college_code": college.college_code, "college_name": college.college_name,
                      "city": college.city, "state": college.state, "status": college.status})
    db.commit()
    return {"id": college.id, "college_code": college.college_code, "college_name": college.college_name}


@app.patch("/api/v1/colleges/{college_id}/status")
def update_college_status(college_id: str, status_value: str = Query(pattern="^(ACTIVE|INACTIVE)$"),
                          db: Session = Depends(get_db), _=Depends(require_admin)):
    college = db.get(College, college_id)
    if not college:
        raise HTTPException(status_code=404, detail="College not found")
    old = college.status
    college.status = status_value
    audit(db, _, "UPDATE_STATUS", "COLLEGE", college.id, old_values={"status": old},
          new_values={"status": college.status})
    db.commit()
    return {"id": college.id, "status": college.status}


@app.get("/api/v1/students")
def students(search: str = "", college_id: str = "", branch: str = "",
             graduation_year: int | None = None, stage: str = "",
             page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
             sort_by: str = "full_name", sort_order: str = "asc",
             db: Session = Depends(get_db), _=Depends(current_user)):
    stmt = select(Student, College).join(College, Student.college_id == College.id)
    if search:
        stmt = stmt.where(Student.full_name.ilike(f"%{search}%") | Student.student_code.ilike(f"%{search}%") |
                          Student.email.ilike(f"%{search}%") | Student.phone.ilike(f"%{search}%"))
    if college_id:
        stmt = stmt.where(Student.college_id == college_id)
    if branch:
        stmt = stmt.where(Student.branch.ilike(f"%{branch}%"))
    if graduation_year is not None:
        stmt = stmt.where(Student.graduation_year == graduation_year)
    if stage:
        try:
            stage_value = ApplicationStatus(stage.upper())
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid application stage filter")
        stmt = stmt.where(Student.id.in_(select(Application.student_id).where(Application.application_status == stage_value)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    orderable = {"student_code": Student.student_code, "full_name": Student.full_name,
                 "branch": Student.branch, "graduation_year": Student.graduation_year,
                 "email": Student.email, "cgpa": Student.cgpa}
    sort_column = orderable.get(sort_by, Student.full_name)
    stmt = stmt.order_by(desc(sort_column) if sort_order.lower() == "desc" else sort_column.asc())
    records = db.execute(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    result = []
    for s, college in records:
        result.append({"id": s.id, "student_code": s.student_code, "full_name": s.full_name,
                       "college": college.college_name, "college_id": s.college_id,
                       "registration_number": s.registration_number, "degree": s.degree,
                       "branch": s.branch,
                       "graduation_year": s.graduation_year, "email": s.email, "phone": s.phone,
                       "cgpa": s.cgpa, "backlog_count": s.backlog_count})
    return {"items": result, "total": total, "page": page, "page_size": page_size}


@app.post("/api/v1/students", status_code=201)
def create_student(payload: StudentCreate, db: Session = Depends(get_db), _=Depends(require_admin)):
    email = payload.email.lower().strip()
    phone = normalize_phone(payload.phone)
    if db.scalar(select(Student).where(Student.normalized_email == email)):
        raise HTTPException(status_code=409, detail="Email already registered")
    if db.scalar(select(Student).where(Student.normalized_phone == phone)):
        raise HTTPException(status_code=409, detail="Phone number already registered")
    if db.scalar(select(Student).where(Student.college_id == payload.college_id, Student.registration_number == payload.registration_number)):
        raise HTTPException(status_code=409, detail="College registration number already registered")
    student_values = payload.model_dump(exclude={"student_code", "email", "phone"})
    student = Student(**student_values, student_code=payload.student_code or f"STU-{uuid.uuid4().hex[:8].upper()}",
                      email=email, normalized_email=email,
                      phone=phone, normalized_phone=phone)
    db.add(student); db.flush()
    audit(db, _, "CREATE", "STUDENT", student.id,
          new_values={"student_code": student.student_code, "college_id": student.college_id})
    db.commit(); db.refresh(student)
    return {"id": student.id, "student_code": student.student_code, "full_name": student.full_name}


@app.put("/api/v1/students/{student_id}")
def update_student(student_id: str, payload: StudentUpdate, db: Session = Depends(get_db), _=Depends(require_admin)):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    email = payload.email.lower().strip()
    phone = normalize_phone(payload.phone)
    if db.scalar(select(Student).where(Student.normalized_email == email, Student.id != student_id)):
        raise HTTPException(status_code=409, detail="Email already registered")
    if db.scalar(select(Student).where(Student.normalized_phone == phone, Student.id != student_id)):
        raise HTTPException(status_code=409, detail="Phone number already registered")
    if db.scalar(select(Student).where(Student.college_id == payload.college_id,
                                       Student.registration_number == payload.registration_number,
                                       Student.id != student_id)):
        raise HTTPException(status_code=409, detail="College registration number already registered")
    old_values = {"college_id": student.college_id, "branch": student.branch,
                  "graduation_year": student.graduation_year, "cgpa": student.cgpa,
                  "backlog_count": student.backlog_count}
    for key, value in payload.model_dump().items():
        setattr(student, key, value)
    student.email = student.normalized_email = email
    student.phone = student.normalized_phone = phone
    audit(db, _, "UPDATE", "STUDENT", student.id, old_values=old_values,
          new_values={"college_id": student.college_id, "branch": student.branch,
                      "graduation_year": student.graduation_year, "cgpa": student.cgpa,
                      "backlog_count": student.backlog_count})
    db.commit()
    return {"id": student.id, "student_code": student.student_code, "full_name": student.full_name}


@app.get("/api/v1/drives")
def drives(search: str = "", status_value: str = Query("", alias="status"), year: int | None = None,
           page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
           sort_by: str = "start_date", sort_order: str = "desc",
           db: Session = Depends(get_db), _=Depends(current_user)):
    stmt = select(RecruitmentDrive)
    if search:
        stmt = stmt.where(RecruitmentDrive.drive_name.ilike(f"%{search}%") |
                          RecruitmentDrive.drive_code.ilike(f"%{search}%"))
    if status_value:
        stmt = stmt.where(RecruitmentDrive.status == status_value.upper())
    if year is not None:
        stmt = stmt.where(RecruitmentDrive.recruitment_year == year)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    orderable = {"drive_code": RecruitmentDrive.drive_code, "drive_name": RecruitmentDrive.drive_name,
                 "recruitment_year": RecruitmentDrive.recruitment_year, "start_date": RecruitmentDrive.start_date,
                 "status": RecruitmentDrive.status}
    sort_column = orderable.get(sort_by, RecruitmentDrive.start_date)
    stmt = stmt.order_by(desc(sort_column) if sort_order.lower() == "desc" else sort_column.asc())
    records = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    items = [{"id": d.id, "drive_code": d.drive_code, "drive_name": d.drive_name,
             "recruitment_year": d.recruitment_year, "start_date": d.start_date.isoformat(),
             "end_date": d.end_date.isoformat(), "status": d.status, "description": d.description,
             "min_cgpa": d.min_cgpa, "max_backlogs": d.max_backlogs,
             "eligible_branches": d.eligible_branches,
             "eligible_graduation_year": d.eligible_graduation_year}
            for d in records]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@app.post("/api/v1/drives", status_code=201)
def create_drive(payload: DriveCreate, db: Session = Depends(get_db), _=Depends(require_admin)):
    drive_code = (payload.drive_code or f"HYU-{payload.recruitment_year}-{uuid.uuid4().hex[:5]}").upper()
    if db.scalar(select(RecruitmentDrive).where(RecruitmentDrive.drive_code == drive_code)):
        raise HTTPException(status_code=409, detail="Drive code already exists")
    values = payload.model_dump(exclude={"drive_code", "eligible_branches"})
    values["eligible_branches"] = ",".join(branch.strip() for branch in payload.eligible_branches if branch.strip())
    drive = RecruitmentDrive(**values, drive_code=drive_code)
    db.add(drive); db.flush()
    audit(db, _, "CREATE", "DRIVE", drive.id,
          new_values={"drive_code": drive.drive_code, "drive_name": drive.drive_name})
    db.commit(); db.refresh(drive)
    return {"id": drive.id, "drive_code": drive.drive_code, "drive_name": drive.drive_name}


@app.put("/api/v1/drives/{drive_id}")
def update_drive(drive_id: str, payload: DriveUpdate, db: Session = Depends(get_db), _=Depends(require_admin)):
    drive = db.get(RecruitmentDrive, drive_id)
    if not drive:
        raise HTTPException(status_code=404, detail="Recruitment drive not found")
    drive_code = (payload.drive_code or drive.drive_code).upper()
    if db.scalar(select(RecruitmentDrive).where(RecruitmentDrive.drive_code == drive_code, RecruitmentDrive.id != drive_id)):
        raise HTTPException(status_code=409, detail="Drive code already exists")
    for key, value in payload.model_dump(exclude={"eligible_branches"}).items():
        setattr(drive, key, value)
    drive.drive_code = drive_code
    drive.eligible_branches = ",".join(branch.strip() for branch in payload.eligible_branches if branch.strip())
    audit(db, _, "UPDATE", "DRIVE", drive.id,
          new_values={"drive_code": drive.drive_code, "drive_name": drive.drive_name,
                      "status": drive.status, "min_cgpa": drive.min_cgpa,
                      "max_backlogs": drive.max_backlogs})
    db.commit()
    return {"id": drive.id, "drive_code": drive.drive_code, "drive_name": drive.drive_name}


@app.get("/api/v1/applications")
def applications(search: str = "", college_id: str = "", branch: str = "",
                 graduation_year: int | None = None, drive_id: str = "", stage: str = "",
                 page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
                 sort_by: str = "applied_at", sort_order: str = "desc",
                 db: Session = Depends(get_db), _=Depends(current_user)):
    stmt = select(Application, Student, College, RecruitmentDrive).join(
        Student, Application.student_id == Student.id).join(
        College, Student.college_id == College.id).join(
        RecruitmentDrive, Application.drive_id == RecruitmentDrive.id)
    if search:
        stmt = stmt.where(Student.full_name.ilike(f"%{search}%") |
                          Student.student_code.ilike(f"%{search}%") |
                          Student.email.ilike(f"%{search}%") |
                          Application.application_code.ilike(f"%{search}%"))
    if college_id:
        stmt = stmt.where(Student.college_id == college_id)
    if branch:
        stmt = stmt.where(Student.branch.ilike(f"%{branch}%"))
    if graduation_year is not None:
        stmt = stmt.where(Student.graduation_year == graduation_year)
    if drive_id:
        stmt = stmt.where(Application.drive_id == drive_id)
    if stage:
        try:
            stage_value = ApplicationStatus(stage.upper())
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid application stage filter")
        stmt = stmt.where(Application.application_status == stage_value)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    orderable = {"application_code": Application.application_code,
                 "application_status": Application.application_status, "applied_at": Application.applied_at,
                 "student_name": Student.full_name, "college": College.college_name,
                 "branch": Student.branch, "drive_name": RecruitmentDrive.drive_name}
    sort_column = orderable.get(sort_by, Application.applied_at)
    stmt = stmt.order_by(desc(sort_column) if sort_order.lower() == "desc" else sort_column.asc())
    records = db.execute(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    application_ids = [application.id for application, _, _, _ in records]
    round_rows = db.scalars(select(RoundResult).where(RoundResult.application_id.in_(application_ids))).all() if application_ids else []
    rounds_by_app = {(item.application_id, item.round_type): item for item in round_rows}
    rows = []
    for app_row, student, college, drive in records:
        online = rounds_by_app.get((app_row.id, "ONLINE"))
        technical = rounds_by_app.get((app_row.id, "TECHNICAL"))
        hr = rounds_by_app.get((app_row.id, "HR"))
        rows.append({"id": app_row.id, "application_code": app_row.application_code,
                     "application_status": app_row.application_status.value,
                     "student_id": student.id,
                     "student_code": student.student_code,
                     "student_name": student.full_name,
                     "college": college.college_name,
                     "branch": student.branch,
                     "graduation_year": student.graduation_year,
                     "email": student.email,
                     "phone": student.phone,
                     "drive_id": drive.id,
                     "drive_name": drive.drive_name,
                     "eligibility_status": "ELIGIBLE",
                     "online_status": online.result_status.value if online else "PENDING",
                     "technical_status": technical.result_status.value if technical else "NOT_ELIGIBLE",
                     "hr_status": hr.result_status.value if hr else "NOT_ELIGIBLE",
                     "rejection_reason": app_row.rejection_reason})
    return {"items": rows, "total": total, "page": page, "page_size": page_size}


@app.post("/api/v1/applications", status_code=201)
def create_application(payload: ApplicationCreate, db: Session = Depends(get_db), _=Depends(require_admin)):
    if db.scalar(select(Application).where(Application.student_id == payload.student_id, Application.drive_id == payload.drive_id)):
        raise HTTPException(status_code=409, detail="Student already applied to this drive")
    student = db.get(Student, payload.student_id)
    drive = db.get(RecruitmentDrive, payload.drive_id)
    if not student or not drive:
        raise HTTPException(status_code=404, detail="Student or recruitment drive not found")
    if drive.status not in ("ACTIVE", "UPCOMING"):
        raise HTTPException(status_code=400, detail="This recruitment drive is not accepting applications")
    college = db.get(College, student.college_id)
    if not college or college.status != "ACTIVE":
        raise HTTPException(status_code=400, detail="Candidate's college is inactive")
    reasons = []
    if student.cgpa < drive.min_cgpa:
        reasons.append(f"CGPA {student.cgpa} is below required {drive.min_cgpa}")
    if student.backlog_count > drive.max_backlogs:
        reasons.append(f"Backlogs {student.backlog_count} exceed maximum {drive.max_backlogs}")
    branches = [branch.strip().casefold() for branch in drive.eligible_branches.split(",") if branch.strip()]
    if branches and student.branch.casefold() not in branches:
        reasons.append(f"Branch {student.branch} is not eligible")
    if drive.eligible_graduation_year and student.graduation_year != drive.eligible_graduation_year:
        reasons.append(f"Graduation year must be {drive.eligible_graduation_year}")
    if reasons:
        raise HTTPException(status_code=422, detail={"message": "Candidate does not meet drive eligibility", "reasons": reasons})
    application = Application(application_code=f"APP-{uuid.uuid4().hex[:10].upper()}",
                              student_id=payload.student_id, drive_id=payload.drive_id)
    db.add(application); db.flush()
    audit(db, _, "CREATE", "APPLICATION", application.id,
          new_values={"student_id": student.id, "drive_id": drive.id, "eligibility": "ELIGIBLE"})
    db.commit(); db.refresh(application)
    db.add(RoundResult(application_id=application.id, round_type="ONLINE"))
    db.commit()
    return {"id": application.id, "application_code": application.application_code}


def round_candidates(db: Session, round_type: str, search: str, drive_id: str, college_id: str,
                     branch: str, graduation_year: int | None, page: int, page_size: int,
                     sort_by: str, sort_order: str, score_min: float | None = None,
                     score_max: float | None = None):
    if score_min is not None and not 0 <= score_min <= 100:
        raise HTTPException(status_code=422, detail="Minimum score percentage must be between 0 and 100")
    if score_max is not None and not 0 <= score_max <= 100:
        raise HTTPException(status_code=422, detail="Maximum score percentage must be between 0 and 100")
    if score_min is not None and score_max is not None and score_min > score_max:
        raise HTTPException(status_code=422, detail="Minimum score percentage cannot exceed maximum")
    eligible = select(Application.id)
    if round_type == "TECHNICAL":
        eligible = eligible.where(Application.id.in_(select(RoundResult.application_id).where(
            RoundResult.round_type == "ONLINE", RoundResult.result_status == RoundStatus.PASSED)))
    elif round_type == "HR":
        eligible = eligible.where(Application.id.in_(select(RoundResult.application_id).where(
            RoundResult.round_type == "TECHNICAL", RoundResult.result_status == RoundStatus.PASSED)))
    if score_min is not None or score_max is not None:
        score_filter = select(RoundResult.application_id).where(
            RoundResult.round_type == round_type,
            RoundResult.score.is_not(None),
            RoundResult.maximum_score.is_not(None),
            RoundResult.maximum_score > 0)
        if score_min is not None:
            score_filter = score_filter.where(RoundResult.score * 100 >= score_min * RoundResult.maximum_score)
        if score_max is not None:
            score_filter = score_filter.where(RoundResult.score * 100 <= score_max * RoundResult.maximum_score)
        eligible = eligible.where(Application.id.in_(score_filter))
    stmt = select(Application, Student, College, RecruitmentDrive).join(
        Student, Application.student_id == Student.id).join(
        College, Student.college_id == College.id).join(
        RecruitmentDrive, Application.drive_id == RecruitmentDrive.id).where(Application.id.in_(eligible))
    if search:
        stmt = stmt.where(Student.full_name.ilike(f"%{search}%") |
                          Student.student_code.ilike(f"%{search}%") |
                          Student.email.ilike(f"%{search}%"))
    if drive_id:
        stmt = stmt.where(Application.drive_id == drive_id)
    if college_id:
        stmt = stmt.where(Student.college_id == college_id)
    if branch:
        stmt = stmt.where(Student.branch.ilike(f"%{branch}%"))
    if graduation_year is not None:
        stmt = stmt.where(Student.graduation_year == graduation_year)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    orderable = {"student_code": Student.student_code, "student_name": Student.full_name,
                 "college": College.college_name, "branch": Student.branch,
                 "drive_name": RecruitmentDrive.drive_name}
    sort_column = orderable.get(sort_by, Student.full_name)
    stmt = stmt.order_by(desc(sort_column) if sort_order.lower() == "desc" else sort_column.asc())
    records = db.execute(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    application_ids = [application.id for application, _, _, _ in records]
    round_results = db.scalars(select(RoundResult).where(
        RoundResult.application_id.in_(application_ids), RoundResult.round_type == round_type
    )).all() if application_ids else []
    results_by_application = {result.application_id: result for result in round_results}
    rows = []
    for application, student, college, drive in records:
        result = results_by_application.get(application.id)
        rows.append({"id": application.id, "student_code": student.student_code,
                     "student_name": student.full_name, "college": college.college_name,
                     "branch": student.branch, "email": student.email, "phone": student.phone,
                     "drive_name": drive.drive_name,
                     "score": result.score if result else None,
                     "maximum_score": result.maximum_score if result else None,
                     "score_percentage": round(result.score * 100 / result.maximum_score, 2)
                     if result and result.score is not None and result.maximum_score else None,
                     "status": result.result_status.value if result else "PENDING",
                     "feedback": result.feedback if result else ""})
    return {"items": rows, "total": total, "page": page, "page_size": page_size}


def round_list_params(search: str = "", drive_id: str = "", college_id: str = "", branch: str = "",
                      graduation_year: int | None = None, page: int = 1, page_size: int = 25,
                      sort_by: str = "student_name", sort_order: str = "asc",
                      score_min: float | None = None, score_max: float | None = None):
    return (search, drive_id, college_id, branch, graduation_year, page, page_size,
            sort_by, sort_order, score_min, score_max)


def refresh_application_status(db: Session, application: Application):
    results = {
        row.round_type: row
        for row in db.scalars(select(RoundResult).where(RoundResult.application_id == application.id)).all()
    }
    for round_type in ("ONLINE", "TECHNICAL", "HR"):
        result = results.get(round_type)
        if result and result.result_status == RoundStatus.FAILED:
            application.application_status = ApplicationStatus.REJECTED
            application.rejection_reason = result.feedback or f"{round_type.replace('_', ' ').title()} round failed"
            return
    if any(row.result_status == RoundStatus.WITHDRAWN for row in results.values()):
        application.application_status = ApplicationStatus.WITHDRAWN
        application.rejection_reason = None
        return
    if any(row.result_status in (RoundStatus.ON_HOLD, RoundStatus.NOT_ATTENDED) for row in results.values()):
        application.application_status = ApplicationStatus.ON_HOLD
        application.rejection_reason = None
        return
    application.rejection_reason = None
    if not results.get("ONLINE") or results["ONLINE"].result_status != RoundStatus.PASSED:
        application.application_status = ApplicationStatus.ONLINE_TEST_PENDING
    elif not results.get("TECHNICAL") or results["TECHNICAL"].result_status != RoundStatus.PASSED:
        application.application_status = ApplicationStatus.TECHNICAL_PENDING
    elif not results.get("HR") or results["HR"].result_status != RoundStatus.PASSED:
        application.application_status = ApplicationStatus.HR_PENDING
    else:
        application.application_status = ApplicationStatus.SELECTED


@app.get("/api/v1/rounds/online")
def online(search: str = "", drive_id: str = "", college_id: str = "", branch: str = "",
           graduation_year: int | None = None, page: int = Query(1, ge=1),
           page_size: int = Query(25, ge=1, le=100), sort_by: str = "student_name",
           sort_order: str = "asc", score_min: float | None = None, score_max: float | None = None,
           db: Session = Depends(get_db), _=Depends(current_user)):
    return round_candidates(db, "ONLINE", *round_list_params(search, drive_id, college_id, branch,
                            graduation_year, page, page_size, sort_by, sort_order, score_min, score_max))


@app.get("/api/v1/rounds/technical")
def technical(search: str = "", drive_id: str = "", college_id: str = "", branch: str = "",
              graduation_year: int | None = None, page: int = Query(1, ge=1),
              page_size: int = Query(25, ge=1, le=100), sort_by: str = "student_name",
              sort_order: str = "asc", db: Session = Depends(get_db), _=Depends(current_user)):
    return round_candidates(db, "TECHNICAL", *round_list_params(search, drive_id, college_id, branch,
                            graduation_year, page, page_size, sort_by, sort_order))


@app.get("/api/v1/rounds/hr")
def hr(search: str = "", drive_id: str = "", college_id: str = "", branch: str = "",
       graduation_year: int | None = None, page: int = Query(1, ge=1),
       page_size: int = Query(25, ge=1, le=100), sort_by: str = "student_name",
       sort_order: str = "asc", db: Session = Depends(get_db), _=Depends(current_user)):
    return round_candidates(db, "HR", *round_list_params(search, drive_id, college_id, branch,
                            graduation_year, page, page_size, sort_by, sort_order))


@app.post("/api/v1/rounds/results")
def update_result(payload: ResultUpdate, db: Session = Depends(get_db), user: User = Depends(current_user)):
    round_type = payload.round_type.upper()
    if round_type not in ("ONLINE", "TECHNICAL", "HR"):
        raise HTTPException(status_code=422, detail="Round type must be ONLINE, TECHNICAL, or HR")
    allowed = (
        user.role == UserRole.SUPER_ADMIN or user.role == UserRole.RECRUITMENT_ADMIN or
        (round_type == "ONLINE" and user.role == UserRole.ONLINE_TEST_EVALUATOR) or
        (round_type == "TECHNICAL" and user.role == UserRole.TECHNICAL_INTERVIEWER) or
        (round_type == "HR" and user.role == UserRole.HR_INTERVIEWER)
    )
    if not allowed:
        raise HTTPException(status_code=403, detail="You cannot evaluate this round")

    application = db.get(Application, payload.application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    if round_type == "TECHNICAL":
        online = db.scalar(select(RoundResult).where(RoundResult.application_id == application.id, RoundResult.round_type == "ONLINE"))
        if not online or online.result_status != RoundStatus.PASSED:
            raise HTTPException(status_code=400, detail="Candidate has not passed the online test")
    if round_type == "HR":
        technical = db.scalar(select(RoundResult).where(RoundResult.application_id == application.id, RoundResult.round_type == "TECHNICAL"))
        if not technical or technical.result_status != RoundStatus.PASSED:
            raise HTTPException(status_code=400, detail="Candidate has not passed the technical interview")

    if payload.score is not None and payload.score < 0:
        raise HTTPException(status_code=422, detail="Score cannot be negative")
    if payload.maximum_score is not None and payload.maximum_score <= 0:
        raise HTTPException(status_code=422, detail="Maximum score must be greater than zero")
    if payload.score is not None and payload.maximum_score is not None and payload.score > payload.maximum_score:
        raise HTTPException(status_code=422, detail="Score cannot exceed maximum score")

    result = db.scalar(select(RoundResult).where(RoundResult.application_id == application.id, RoundResult.round_type == round_type))
    if not result:
        result = RoundResult(application_id=application.id, round_type=round_type)
        db.add(result)
    old_values = {"result_status": result.result_status.value if result.id else "PENDING",
                  "score": result.score, "feedback": result.feedback}
    result.result_status = payload.result_status
    result.score = payload.score
    result.maximum_score = payload.maximum_score
    result.feedback = payload.feedback
    result.interviewer_id = user.id
    result.evaluated_at = datetime.utcnow()
    db.flush()

    refresh_application_status(db, application)
    audit(db, user, "UPDATE_RESULT", "APPLICATION", application.id,
          old_values={"round_type": round_type, **old_values},
          new_values={"round_type": round_type, "result_status": result.result_status.value,
                      "score": result.score, "application_status": application.application_status.value,
                      "rejection_reason": application.rejection_reason})
    db.commit()
    return {"application_id": application.id, "round_type": round_type, "result_status": payload.result_status.value,
            "application_status": application.application_status.value}


@app.post("/api/v1/rounds/results/bulk")
def bulk_update_results(payload: BulkResultUpdate, db: Session = Depends(get_db),
                        actor: User = Depends(require_admin)):
    round_type = payload.round_type.upper()
    if round_type not in ("ONLINE", "TECHNICAL", "HR"):
        raise HTTPException(status_code=422, detail="Invalid round type")
    if len(set(payload.application_ids)) != len(payload.application_ids):
        raise HTTPException(status_code=422, detail="Application IDs must not contain duplicates")
    if payload.score is not None and (payload.score < 0 or
       (payload.maximum_score is not None and payload.score > payload.maximum_score)):
        raise HTTPException(status_code=422, detail="Bulk score is outside the allowed range")
    if payload.maximum_score is not None and payload.maximum_score <= 0:
        raise HTTPException(status_code=422, detail="Maximum score must be greater than zero")
    applications_by_id = {row.id: row for row in db.scalars(
        select(Application).where(Application.id.in_(payload.application_ids))).all()}
    if len(applications_by_id) != len(payload.application_ids):
        raise HTTPException(status_code=404, detail="One or more applications were not found")
    for application in applications_by_id.values():
        if round_type == "TECHNICAL":
            prior = db.scalar(select(RoundResult).where(
                RoundResult.application_id == application.id, RoundResult.round_type == "ONLINE"))
            if not prior or prior.result_status != RoundStatus.PASSED:
                raise HTTPException(status_code=400, detail=f"{application.application_code} has not passed the online test")
        if round_type == "HR":
            prior = db.scalar(select(RoundResult).where(
                RoundResult.application_id == application.id, RoundResult.round_type == "TECHNICAL"))
            if not prior or prior.result_status != RoundStatus.PASSED:
                raise HTTPException(status_code=400, detail=f"{application.application_code} has not passed technical")
    for application in applications_by_id.values():
        result = db.scalar(select(RoundResult).where(
            RoundResult.application_id == application.id, RoundResult.round_type == round_type))
        old_status = result.result_status.value if result else "PENDING"
        if not result:
            result = RoundResult(application_id=application.id, round_type=round_type)
            db.add(result)
        result.result_status = payload.result_status
        result.score = payload.score
        result.maximum_score = payload.maximum_score
        result.feedback = payload.feedback
        result.interviewer_id = actor.id
        result.evaluated_at = datetime.utcnow()
        db.flush()
        refresh_application_status(db, application)
        audit(db, actor, "BULK_UPDATE_RESULT", "APPLICATION", application.id,
              old_values={"round_type": round_type, "result_status": old_status},
              new_values={"round_type": round_type, "result_status": payload.result_status.value,
                          "application_status": application.application_status.value,
                          "rejection_reason": application.rejection_reason})
    db.commit()
    return {"updated": len(applications_by_id), "round_type": round_type,
            "result_status": payload.result_status.value}


@app.get("/api/v1/selected")
def selected(page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
             db: Session = Depends(get_db), _=Depends(current_user)):
    stmt = select(Application, Student, College, RecruitmentDrive).join(
        Student, Application.student_id == Student.id).join(
        College, Student.college_id == College.id).join(
        RecruitmentDrive, Application.drive_id == RecruitmentDrive.id).where(
        Application.application_status == ApplicationStatus.SELECTED)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    records = db.execute(stmt.order_by(desc(Application.updated_at)).offset(
        (page - 1) * page_size).limit(page_size)).all()
    application_ids = [application.id for application, _, _, _ in records]
    round_results = db.scalars(select(RoundResult).where(
        RoundResult.application_id.in_(application_ids))).all() if application_ids else []
    results_by_round = {(result.application_id, result.round_type): result for result in round_results}
    rows = []
    for application, student, college, drive in records:
        online = results_by_round.get((application.id, "ONLINE"))
        technical = results_by_round.get((application.id, "TECHNICAL"))
        hr = results_by_round.get((application.id, "HR"))
        rows.append({"id": application.id, "student_code": student.student_code,
                     "student_name": student.full_name, "college": college.college_name,
                     "branch": student.branch, "email": student.email, "phone": student.phone,
                     "online_score": online.score if online else None,
                     "technical_score": technical.score if technical else None,
                     "hr_score": hr.score if hr else None, "drive_name": drive.drive_name,
                     "selection_date": application.updated_at.isoformat()})
    return {"items": rows, "total": total, "page": page, "page_size": page_size}


def filtered_application_ids(drive_id: str = "", college_id: str = "", branch: str = "",
                             graduation_year: int | None = None, stage: str = ""):
    stmt = select(Application.id).join(Student, Application.student_id == Student.id)
    if drive_id:
        stmt = stmt.where(Application.drive_id == drive_id)
    if college_id:
        stmt = stmt.where(Student.college_id == college_id)
    if branch:
        stmt = stmt.where(Student.branch.ilike(f"%{branch}%"))
    if graduation_year is not None:
        stmt = stmt.where(Student.graduation_year == graduation_year)
    if stage:
        try:
            stmt = stmt.where(Application.application_status == ApplicationStatus(stage.upper()))
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid application stage filter")
    return stmt


def round_report(db: Session, application_ids):
    results = db.execute(
        select(RoundResult.round_type, RoundResult.result_status, func.count(RoundResult.id))
        .where(RoundResult.application_id.in_(application_ids))
        .group_by(RoundResult.round_type, RoundResult.result_status)
    ).all() if application_ids is not None else []
    counts: dict[str, dict[str, int]] = {}
    for round_type, result_status, count in results:
        counts.setdefault(round_type, {})[result_status.value] = count
    response = []
    for round_type in ("ONLINE", "TECHNICAL", "HR"):
        round_counts = counts.get(round_type, {})
        passed, failed = round_counts.get("PASSED", 0), round_counts.get("FAILED", 0)
        evaluated = passed + failed
        response.append({"round": round_type, "passed": passed, "failed": failed,
                         "evaluated": evaluated,
                         "pass_rate": round(passed * 100 / evaluated, 1) if evaluated else 0})
    return response


@app.get("/api/v1/dashboard/summary")
def dashboard(drive_id: str = "", college_id: str = "", branch: str = "",
              graduation_year: int | None = None, stage: str = "",
              db: Session = Depends(get_db), _=Depends(current_user)):
    filtered_ids = filtered_application_ids(drive_id, college_id, branch, graduation_year, stage)
    selected_filter = Application.id.in_(filtered_ids)
    total_apps = db.scalar(select(func.count(Application.id)).where(selected_filter)) or 0
    selected = db.scalar(select(func.count(Application.id)).where(
        selected_filter, Application.application_status == ApplicationStatus.SELECTED)) or 0
    rejected = db.scalar(select(func.count(Application.id)).where(
        selected_filter, Application.application_status == ApplicationStatus.REJECTED)) or 0
    pending = db.scalar(select(func.count(Application.id)).where(
        selected_filter, Application.application_status.in_([
            ApplicationStatus.ONLINE_TEST_PENDING, ApplicationStatus.TECHNICAL_PENDING,
            ApplicationStatus.HR_PENDING]))) or 0
    rounds = round_report(db, filtered_ids)
    round_passes = {item["round"]: item["passed"] for item in rounds}
    filtered_colleges = db.scalar(select(func.count(func.distinct(Student.college_id)))
                                  .where(Student.id.in_(select(Application.student_id).where(selected_filter)))) or 0
    filtered_students = db.scalar(select(func.count(func.distinct(Application.student_id))).where(selected_filter)) or 0
    filtered_drives = db.scalar(select(func.count(func.distinct(Application.drive_id))).where(selected_filter)) or 0
    has_sample_data = db.scalar(
        select(Student.id).where(Student.student_code.like("DEMO-STU-%")).limit(1)
    ) is not None
    return {"synthetic_sample_data": has_sample_data,
            "drives": filtered_drives if any((drive_id, college_id, branch, graduation_year, stage)) else db.query(RecruitmentDrive).count(),
            "colleges": filtered_colleges if any((drive_id, college_id, branch, graduation_year, stage)) else db.query(College).count(),
            "students": db.query(Student).count() if not any((drive_id, college_id, branch, graduation_year, stage)) else filtered_students,
            "applicants": total_apps, "online_pass": round_passes["ONLINE"],
            "technical_pass": round_passes["TECHNICAL"], "hr_pass": round_passes["HR"],
            "selected": selected, "rejected": rejected, "pending": pending}


@app.get("/api/v1/dashboard/funnel")
def funnel(drive_id: str = "", college_id: str = "", branch: str = "",
           graduation_year: int | None = None, stage: str = "",
           db: Session = Depends(get_db), _=Depends(current_user)):
    filtered_ids = filtered_application_ids(drive_id, college_id, branch, graduation_year, stage)
    total = db.scalar(select(func.count(Application.id)).where(Application.id.in_(filtered_ids))) or 0
    rounds = round_report(db, filtered_ids)
    return [{"name": "Registered", "value": total},
            {"name": "Online Passed", "value": next(item["passed"] for item in rounds if item["round"] == "ONLINE")},
            {"name": "Technical Passed", "value": next(item["passed"] for item in rounds if item["round"] == "TECHNICAL")},
            {"name": "HR Passed", "value": next(item["passed"] for item in rounds if item["round"] == "HR")},
            {"name": "Selected", "value": db.scalar(select(func.count(Application.id)).where(
                Application.id.in_(filtered_ids), Application.application_status == ApplicationStatus.SELECTED)) or 0}]


@app.get("/api/v1/reports/summary")
def reports_summary(drive_id: str = "", college_id: str = "", branch: str = "",
                    graduation_year: int | None = None, stage: str = "",
                    db: Session = Depends(get_db), _=Depends(current_user)):
    filtered_ids = filtered_application_ids(drive_id, college_id, branch, graduation_year, stage)
    applicant_count = db.scalar(select(func.count(Application.id)).where(Application.id.in_(filtered_ids))) or 0
    selected_count = db.scalar(select(func.count(Application.id)).where(
        Application.id.in_(filtered_ids), Application.application_status == ApplicationStatus.SELECTED)) or 0
    rejected_count = db.scalar(select(func.count(Application.id)).where(
        Application.id.in_(filtered_ids), Application.application_status == ApplicationStatus.REJECTED)) or 0
    pending_count = db.scalar(select(func.count(Application.id)).where(
        Application.id.in_(filtered_ids), Application.application_status.in_([
            ApplicationStatus.ONLINE_TEST_PENDING, ApplicationStatus.TECHNICAL_PENDING,
            ApplicationStatus.HR_PENDING]))) or 0
    on_hold_count = db.scalar(select(func.count(Application.id)).where(
        Application.id.in_(filtered_ids), Application.application_status == ApplicationStatus.ON_HOLD)) or 0
    withdrawn_count = db.scalar(select(func.count(Application.id)).where(
        Application.id.in_(filtered_ids), Application.application_status == ApplicationStatus.WITHDRAWN)) or 0
    college_counts = db.execute(
        select(College.college_name, func.count(Application.id),
               func.sum(case((Application.application_status == ApplicationStatus.SELECTED, 1), else_=0)))
        .select_from(Application).join(Student, Application.student_id == Student.id)
        .join(College, Student.college_id == College.id)
        .where(Application.id.in_(filtered_ids))
        .group_by(College.college_name).order_by(College.college_name)
    ).all() if applicant_count else []
    return {"applicants": applicant_count, "selected": selected_count, "rejected": rejected_count,
            "pending": pending_count, "on_hold": on_hold_count, "withdrawn": withdrawn_count,
            "rounds": round_report(db, filtered_ids),
            "college_participation": [{"college": name, "applicants": int(count), "selected": int(selected or 0)}
                                      for name, count, selected in college_counts]}


@app.get("/api/v1/reports/export")
def export_report(report_type: str = "applications", drive_id: str = "", college_id: str = "",
                  branch: str = "", graduation_year: int | None = None, stage: str = "",
                  db: Session = Depends(get_db), _=Depends(current_user)):
    if report_type not in ("applications", "selected", "college-participation", "round-pass-rates"):
        raise HTTPException(status_code=422, detail="Unsupported report type")
    ids = filtered_application_ids(drive_id, college_id, branch, graduation_year, stage)
    output = io.StringIO()
    writer = csv.writer(output)
    if report_type in ("applications", "selected"):
        stmt = select(Application, Student, College, RecruitmentDrive).join(
            Student, Application.student_id == Student.id).join(
            College, Student.college_id == College.id).join(
            RecruitmentDrive, Application.drive_id == RecruitmentDrive.id).where(Application.id.in_(ids))
        if report_type == "selected":
            stmt = stmt.where(Application.application_status == ApplicationStatus.SELECTED)
        writer.writerow(["application_code", "student_code", "student_name", "college", "branch",
                         "graduation_year", "drive", "stage", "rejection_reason", "applied_at"])
        for application, student, college, drive in db.execute(stmt.order_by(Application.applied_at.desc())).all():
            writer.writerow([application.application_code, student.student_code, student.full_name, college.college_name,
                             student.branch, student.graduation_year, drive.drive_name,
                             application.application_status.value, application.rejection_reason,
                             application.applied_at.isoformat()])
    elif report_type == "college-participation":
        writer.writerow(["college", "applicants", "selected"])
        for name, count, selected_count in db.execute(
            select(College.college_name, func.count(Application.id),
                   func.sum(case((Application.application_status == ApplicationStatus.SELECTED, 1), else_=0)))
            .select_from(Application).join(Student, Application.student_id == Student.id)
            .join(College, Student.college_id == College.id).where(Application.id.in_(ids))
            .group_by(College.college_name).order_by(College.college_name)
        ).all():
            writer.writerow([name, count, selected_count or 0])
    else:
        writer.writerow(["round", "passed", "failed", "evaluated", "pass_rate_percent"])
        for item in round_report(db, ids):
            writer.writerow([item["round"], item["passed"], item["failed"], item["evaluated"], item["pass_rate"]])
    filename = f"campusconnect-{report_type}.csv"
    return Response(content=output.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})