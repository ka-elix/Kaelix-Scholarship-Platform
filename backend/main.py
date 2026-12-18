import os
import uuid
import random
import string
from datetime import timedelta

from datetime import datetime, timezone, date
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator
from pydantic import BaseModel, EmailStr, Field
from pydantic import ConfigDict

from fastapi import FastAPI, HTTPException, Header, UploadFile, File, Form
from fastapi.responses import FileResponse

from pydantic import BaseModel, EmailStr, Field
from fastapi import FastAPI, HTTPException, Header, UploadFile, File, Form, Depends, Query

from eligibility import evaluate
from database import get_connection

from dml import insert_row, select_rows, update_row, verify_login
from db_queries import (
    get_student_with_user,
    get_scholarships_filtered,
    get_documents_by_application_ids,
    get_student_applications_detailed,
    get_admin_applications,
    get_admin_summary_stats,
)


app = FastAPI(title="KAELIX Scholarship Platform")
from fastapi.responses import FileResponse
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

@app.get("/")
def serve_frontend():
    return FileResponse(os.path.join(BASE_DIR, "static", "index.html"))
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}
MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB





def require_admin(x_user_id: Optional[str] = Header(None, alias="X-User-Id")):
    if not x_user_id:
        raise HTTPException(status_code=401, detail="Missing X-User-Id header")
    try:
        uid = int(x_user_id)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid X-User-Id header")
    rows = select_rows("users", id=uid)
    if not rows:
        raise HTTPException(status_code=401, detail="Unknown user")
    if rows[0]["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return rows[0]



# Health

@app.get("/health")
def health():
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.fetchone()
        conn.close()
        return {"status": "ok", "db": "connected"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"DB error: {e}")



# Auth endpoints


class RegisterIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=100)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


def _profile_completed(user_id: int) -> bool:
    rows = select_rows("student_profiles", user_id=user_id)
    return bool(rows)


@app.post("/auth/register", status_code=201)
def register(data: RegisterIn):
    existing = select_rows("users", email=data.email)
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")
    result = insert_row(
        "users",
        name=data.name,
        email=data.email,
        password=data.password,
        role="student",
    )
    new_id = result["inserted_id"]
    return {
        "user_id": new_id,
        "name": data.name,
        "email": data.email,
        "role": "student",
        "profile_completed": False,
    }


@app.post("/auth/login")
def login(data: LoginIn):
    user = verify_login(data.email, data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    role_rows = select_rows("users", id=user["id"])
    role = role_rows[0]["role"] if role_rows else "student"
    return {
        "user_id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "role": role,
        "profile_completed": _profile_completed(user["id"]) if role == "student" else False,
    }


# Student Profile


class ProfileIn(BaseModel):
    phone: Optional[str] = Field(None, max_length=20)
    degree_level: str
    department: str = Field(..., min_length=1, max_length=100)
    year_of_study: int = Field(..., ge=1, le=6)
    cgpa: float = Field(..., ge=0.0, le=10.0)
    annual_family_income: float = Field(..., ge=0.0)
    category: str
    gender: str

    @field_validator("degree_level")
    @classmethod
    def _v_degree(cls, v):
        if v not in ("UG", "PG", "Diploma", "PhD"):
            raise ValueError("degree_level must be one of UG, PG, Diploma, PhD")
        return v

    @field_validator("category")
    @classmethod
    def _v_category(cls, v):
        if v not in ("General", "OBC", "SC", "ST", "EWS"):
            raise ValueError("category must be one of General, OBC, SC, ST, EWS")
        return v

    @field_validator("gender")
    @classmethod
    def _v_gender(cls, v):
        if v not in ("Male", "Female", "Other"):
            raise ValueError("gender must be one of Male, Female, Other")
        return v


def _serialize_profile(row: dict) -> dict:
    return {
        "id": row["id"],
        "phone": row.get("phone"),
        "degree_level": row["degree_level"],
        "department": row["department"],
        "year_of_study": row["year_of_study"],
        "cgpa": float(row["cgpa"]),
        "annual_family_income": float(row["annual_family_income"]),
        "category": row["category"],
        "gender": row["gender"],
        "updated_at": row["updated_at"].isoformat()
        if hasattr(row["updated_at"], "isoformat")
        else str(row["updated_at"]),
    }


def _get_student_or_404(user_id: int) -> dict:
    rows = select_rows("users", id=user_id)
    if not rows:
        raise HTTPException(status_code=404, detail="Student not found")
    if rows[0]["role"] != "student":
        raise HTTPException(status_code=404, detail="Student not found")
    return rows[0]


@app.get("/students/{user_id}/profile")
def get_profile(user_id: int):
    user_row = _get_student_or_404(user_id)
    profile_rows = select_rows("student_profiles", user_id=user_id)
    profile = _serialize_profile(profile_rows[0]) if profile_rows else None
    return {
        "user_id": user_row["id"],
        "name": user_row["name"],
        "email": user_row["email"],
        "profile_completed": profile is not None,
        "profile": profile,
    }


@app.put("/students/{user_id}/profile")
def update_profile(user_id: int, data: ProfileIn):
    user_row = _get_student_or_404(user_id)
    existing = select_rows("student_profiles", user_id=user_id)

    payload = {
        "phone": data.phone,
        "degree_level": data.degree_level,
        "department": data.department,
        "year_of_study": data.year_of_study,
        "cgpa": data.cgpa,
        "annual_family_income": data.annual_family_income,
        "category": data.category,
        "gender": data.gender,
    }

    if existing:
        # CRITICAL: pass profile_row's OWN id, not user_id
        update_row("student_profiles", id=existing[0]["id"], **payload)
    else:
        insert_row("student_profiles", user_id=user_id, **payload)

    fresh = select_rows("student_profiles", user_id=user_id)[0]
    return {
        "user_id": user_row["id"],
        "name": user_row["name"],
        "email": user_row["email"],
        "profile_completed": True,
        "profile": _serialize_profile(fresh),
    }


# Scholarships


from fastapi import Query


class ScholarshipIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=150)
    provider: str = Field(..., min_length=1, max_length=120)
    description: str = Field(..., min_length=1)
    amount: float = Field(..., gt=0.0)
    deadline: str  # ISO date string YYYY-MM-DD
    min_cgpa: float = Field(0.0, ge=0.0, le=10.0)
    max_family_income: Optional[float] = Field(None, ge=0.0)
    eligible_degree: str = "Any"
    eligible_department: str = "Any"
    eligible_category: str = "Any"
    eligible_gender: str = "Any"
    required_documents: str = "Marksheet, Income Certificate"

    @field_validator("deadline")
    @classmethod
    def _v_deadline(cls, v):
        try:
            date.fromisoformat(v)
        except ValueError:
            raise ValueError("deadline must be YYYY-MM-DD")
        return v

    @field_validator("eligible_degree")
    @classmethod
    def _v_deg(cls, v):
        if v not in ("Any", "UG", "PG", "Diploma", "PhD"):
            raise ValueError("eligible_degree must be Any/UG/PG/Diploma/PhD")
        return v

    @field_validator("eligible_category")
    @classmethod
    def _v_cat(cls, v):
        if v not in ("Any", "General", "OBC", "SC", "ST", "EWS"):
            raise ValueError("eligible_category must be Any/General/OBC/SC/ST/EWS")
        return v

    @field_validator("eligible_gender")
    @classmethod
    def _v_gen(cls, v):
        if v not in ("Any", "Male", "Female", "Other"):
            raise ValueError("eligible_gender must be Any/Male/Female/Other")
        return v


class ScholarshipPatch(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=150)
    provider: Optional[str] = Field(None, min_length=1, max_length=120)
    description: Optional[str] = Field(None, min_length=1)
    amount: Optional[float] = Field(None, gt=0.0)
    deadline: Optional[str] = None
    min_cgpa: Optional[float] = Field(None, ge=0.0, le=10.0)
    max_family_income: Optional[float] = Field(None, ge=0.0)
    eligible_degree: Optional[str] = None
    eligible_department: Optional[str] = None
    eligible_category: Optional[str] = None
    eligible_gender: Optional[str] = None
    required_documents: Optional[str] = None
    is_active: Optional[bool] = None


def _serialize_scholarship(row: dict) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "provider": row["provider"],
        "description": row["description"],
        "amount": float(row["amount"]),
        "deadline": row["deadline"].isoformat()
        if hasattr(row["deadline"], "isoformat")
        else str(row["deadline"]),
        "min_cgpa": float(row["min_cgpa"]),
        "max_family_income": float(row["max_family_income"])
        if row["max_family_income"] is not None
        else None,
        "eligible_degree": row["eligible_degree"],
        "eligible_department": row["eligible_department"],
        "eligible_category": row["eligible_category"],
        "eligible_gender": row["eligible_gender"],
        "required_documents": row["required_documents"],
        "is_active": bool(row["is_active"]),
        "created_at": row["created_at"].isoformat()
        if hasattr(row["created_at"], "isoformat")
        else str(row["created_at"]),
    }


@app.get("/scholarships")
def list_scholarships(
    search: Optional[str] = Query(None),
    degree: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    open_only: bool = Query(True),
):
    rows = get_scholarships_filtered(
        search=search, degree=degree, category=category, open_only=open_only
    )
    items = [_serialize_scholarship(r) for r in rows]
    return {"total": len(items), "items": items}


@app.post("/scholarships", status_code=201)
def create_scholarship(data: ScholarshipIn, admin: dict = Depends(require_admin)):
    existing = select_rows("scholarships", title=data.title)
    if existing:
        raise HTTPException(status_code=409, detail="Scholarship title already exists")
    result = insert_row(
        "scholarships",
        title=data.title,
        provider=data.provider,
        description=data.description,
        amount=data.amount,
        deadline=data.deadline,
        min_cgpa=data.min_cgpa,
        max_family_income=data.max_family_income,
        eligible_degree=data.eligible_degree,
        eligible_department=data.eligible_department,
        eligible_category=data.eligible_category,
        eligible_gender=data.eligible_gender,
        required_documents=data.required_documents,
        is_active=True,
        created_by=admin["id"],
    )
    row = select_rows("scholarships", id=result["inserted_id"])[0]
    # Notify all students about the new scholarship
    students = select_rows("users", role="student")
    for s in students:
        _notify(s["id"], "New scholarship available",
                f"'{data.title}' by {data.provider} — ₹{data.amount:,.0f}. Check if you qualify.",
                "new_scholarship")
    return _serialize_scholarship(row)


@app.patch("/scholarships/{scholarship_id}")
def patch_scholarship(
    scholarship_id: int,
    data: ScholarshipPatch,
    admin: dict = Depends(require_admin),
):
    existing = select_rows("scholarships", id=scholarship_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Scholarship not found")

    updates = data.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(status_code=422, detail="No updates provided")

    if "title" in updates and updates["title"] != existing[0]["title"]:
        dupe = select_rows("scholarships", title=updates["title"])
        if dupe:
            raise HTTPException(status_code=409, detail="Scholarship title already exists")

    update_row("scholarships", id=scholarship_id, **updates)
    row = select_rows("scholarships", id=scholarship_id)[0]
    return _serialize_scholarship(row)



# Recommendations


def _scholarship_card(row: dict) -> dict:
    """Minimal scholarship object shown inside a recommendation card."""
    return {
        "id": row["id"],
        "title": row["title"],
        "provider": row["provider"],
        "amount": float(row["amount"]),
        "deadline": row["deadline"].isoformat()
        if hasattr(row["deadline"], "isoformat")
        else str(row["deadline"]),
        "required_documents": row["required_documents"],
    }


@app.get("/students/{user_id}/recommendations")
def recommendations(user_id: int):
    student = get_student_with_user(user_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    if student["role"] != "student":
        raise HTTPException(status_code=404, detail="Student not found")

    if not student.get("profile_id"):
        raise HTTPException(status_code=400, detail="Complete student profile first")

    # Build a normalized profile dict the eligibility engine can read
    profile = {
        "cgpa": student["cgpa"],
        "annual_family_income": student["annual_family_income"],
        "degree_level": student["degree_level"],
        "department": student["department"],
        "category": student["category"],
        "gender": student["gender"],
    }

    # Open scholarships only
    scholarships = get_scholarships_filtered(open_only=True)

    # Which scholarship_ids has this student already applied to?
    apps = select_rows("applications", student_user_id=user_id)
    applied_ids = {a["scholarship_id"] for a in apps}

    recommended = []
    others = []

    for sch in scholarships:
        result = evaluate(profile, sch)
        already = sch["id"] in applied_ids
        entry = {
            "scholarship": _scholarship_card(sch),
            "is_eligible": result["is_eligible"],
            "match_score": result["match_score"],
            "already_applied": already,
            "passed_criteria": result["passed_criteria"],
            "failed_criteria": result["failed_criteria"],
            "suggestions": result.get("suggestions", []),
        }
        if result["is_eligible"] and not already:
            recommended.append(entry)
        else:
            others.append(entry)

    # Sort recommended: match_score DESC, amount DESC, deadline ASC
    recommended.sort(
        key=lambda e: (
            -e["match_score"],
            -e["scholarship"]["amount"],
            e["scholarship"]["deadline"],
        )
    )

    return {
        "user_id": user_id,
        "recommended": recommended,
        "other_scholarships": others,
    }



# Applications


class ApplicationIn(BaseModel):
    student_user_id: int
    scholarship_id: int
    statement: Optional[str] = None


def _serialize_application(row: dict) -> dict:
    return {
        "id": row["id"],
        "student_user_id": row["student_user_id"],
        "scholarship_id": row["scholarship_id"],
        "match_score": float(row["match_score"]),
        "status": row["status"],
        "statement": row.get("statement"),
        "applied_at": row["applied_at"].isoformat()
        if hasattr(row["applied_at"], "isoformat")
        else str(row["applied_at"]),
    }


@app.post("/applications", status_code=201)
def submit_application(data: ApplicationIn):
    # 1. Student exists & is a student
    student = get_student_with_user(data.student_user_id)
    if not student or student["role"] != "student":
        raise HTTPException(status_code=404, detail="Student not found")

    # 2. Profile must be completed
    if not student.get("profile_id"):
        raise HTTPException(status_code=400, detail="Complete student profile first")

    # 3. Scholarship exists
    sch_rows = select_rows("scholarships", id=data.scholarship_id)
    if not sch_rows:
        raise HTTPException(status_code=404, detail="Scholarship not found")
    sch = sch_rows[0]

    # 4. Duplicate check
    existing = select_rows(
        "applications",
        student_user_id=data.student_user_id,
        scholarship_id=data.scholarship_id,
    )
    if existing:
        raise HTTPException(status_code=409, detail="Already applied to this scholarship")

    # 5. Server-side eligibility re-check (never trust client)
    profile = {
        "cgpa": student["cgpa"],
        "annual_family_income": student["annual_family_income"],
        "degree_level": student["degree_level"],
        "department": student["department"],
        "category": student["category"],
        "gender": student["gender"],
    }
    result = evaluate(profile, sch)
    if not result["is_eligible"]:
        # Contract: 400 with nested detail {message, failed_criteria}
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Not eligible",
                "failed_criteria": result["failed_criteria"],
                "suggestions": result.get("suggestions", []),
            },
        )

    # 6. Insert with snapshot match_score
    ins = insert_row(
        "applications",
        student_user_id=data.student_user_id,
        scholarship_id=data.scholarship_id,
        statement=data.statement,
        match_score=result["match_score"],
        status="Submitted",
    )

    # 7. Re-fetch to include applied_at in response
    row = select_rows("applications", id=ins["inserted_id"])[0]
    return _serialize_application(row)


# Document upload + download


@app.post("/applications/{application_id}/documents", status_code=201)
async def upload_document(
    application_id: int,
    doc_type: str = Form(...),
    file: UploadFile = File(...),
):
    # 1. Application exists
    app_rows = select_rows("applications", id=application_id)
    if not app_rows:
        raise HTTPException(status_code=404, detail="Application not found")
    app_row = app_rows[0]

    # 2. Cannot upload after Approved/Rejected
    if app_row["status"] in ("Approved", "Rejected"):
        raise HTTPException(
            status_code=400,
            detail="Cannot upload documents for a finalized application",
        )

    # 3. Validate extension
    original_name = file.filename or "upload"
    ext = os.path.splitext(original_name)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )

    # 4. Read + size check
    content = await file.read()
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(status_code=400, detail="File exceeds 5 MB limit")

    # 5. Sanitized storage filename (prevents ../ traversal)
    safe_base = os.path.basename(original_name)
    stored_name = f"{application_id}_{uuid.uuid4().hex}_{safe_base}"
    stored_path = os.path.join(UPLOAD_DIR, stored_name)

    with open(stored_path, "wb") as f:
        f.write(content)

    # 6. Save metadata
    ins = insert_row(
        "application_documents",
        application_id=application_id,
        doc_type=doc_type,
        file_name=original_name,
        file_path=stored_path,
    )

    row = select_rows("application_documents", id=ins["inserted_id"])[0]
    return {
        "id": row["id"],
        "application_id": row["application_id"],
        "doc_type": row["doc_type"],
        "file_name": row["file_name"],
        "uploaded_at": row["uploaded_at"].isoformat()
        if hasattr(row["uploaded_at"], "isoformat")
        else str(row["uploaded_at"]),
    }


@app.get("/documents/{document_id}/download")
def download_document(document_id: int):
    rows = select_rows("application_documents", id=document_id)
    if not rows:
        raise HTTPException(status_code=404, detail="Document not found")
    doc = rows[0]
    if not os.path.exists(doc["file_path"]):
        raise HTTPException(status_code=404, detail="File not found on disk")
    return FileResponse(doc["file_path"], filename=doc["file_name"])



# Student applications tracker


@app.get("/students/{user_id}/applications")
def list_student_applications(user_id: int):
    user_rows = select_rows("users", id=user_id)
    if not user_rows or user_rows[0]["role"] != "student":
        raise HTTPException(status_code=404, detail="Student not found")

    rows = get_student_applications_detailed(user_id)
    items = []
    for r in rows:
        items.append({
            "id": r["id"],
            "scholarship_id": r["scholarship_id"],
            "scholarship_title": r.get("scholarship_title", ""),
            "provider": r.get("provider", ""),
            "amount": float(r["amount"]) if r.get("amount") is not None else 0.0,
            "deadline": r["deadline"].isoformat()
            if hasattr(r.get("deadline"), "isoformat")
            else r.get("deadline"),
            "match_score": float(r["match_score"]),
            "status": r["status"],
            "statement": r.get("statement"),
            "admin_remarks": r.get("admin_remarks"),
            "applied_at": r["applied_at"].isoformat()
            if hasattr(r["applied_at"], "isoformat")
            else str(r["applied_at"]),
            "reviewed_at": r["reviewed_at"].isoformat()
            if r.get("reviewed_at") and hasattr(r["reviewed_at"], "isoformat")
            else r.get("reviewed_at"),
            "documents": [
                {
                    "id": d["id"],
                    "doc_type": d["doc_type"],
                    "file_name": d["file_name"],
                    "uploaded_at": d["uploaded_at"].isoformat()
                    if hasattr(d["uploaded_at"], "isoformat")
                    else str(d["uploaded_at"]),
                }
                for d in r.get("documents", [])
            ],
        })
    return {"total": len(items), "items": items}



# Admin endpoints


class ReviewIn(BaseModel):
    status: str
    admin_remarks: Optional[str] = Field(None, max_length=500)

    @field_validator("status")
    @classmethod
    def _v_status(cls, v):
        if v not in ("Under Review", "Approved", "Rejected"):
            raise ValueError("status must be Under Review / Approved / Rejected")
        return v


@app.get("/admin/applications")
def admin_applications(
    status: Optional[str] = Query(None),
    scholarship_id: Optional[int] = Query(None),
    admin: dict = Depends(require_admin),
):
    rows = get_admin_applications(status=status, scholarship_id=scholarship_id)
    stats = get_admin_summary_stats()

    items = []
    for r in rows:
        items.append({
            "id": r["id"],
            "student_user_id": r["student_user_id"],
            "student_name": r.get("student_name", ""),
            "student_email": r.get("student_email", ""),
            "degree_level": r.get("degree_level"),
            "department": r.get("department"),
            "cgpa": float(r["cgpa"]) if r.get("cgpa") is not None else None,
            "annual_family_income": float(r["annual_family_income"])
            if r.get("annual_family_income") is not None
            else None,
            "category": r.get("category"),
            "scholarship_id": r["scholarship_id"],
            "scholarship_title": r.get("scholarship_title", ""),
            "amount": float(r["amount"]) if r.get("amount") is not None else 0.0,
            "match_score": float(r["match_score"]),
            "status": r["status"],
            "statement": r.get("statement"),
            "admin_remarks": r.get("admin_remarks"),
            "applied_at": r["applied_at"].isoformat()
            if hasattr(r["applied_at"], "isoformat")
            else str(r["applied_at"]),
            "documents": [
                {
                    "id": d["id"],
                    "doc_type": d["doc_type"],
                    "file_name": d["file_name"],
                    "uploaded_at": d["uploaded_at"].isoformat()
                    if hasattr(d["uploaded_at"], "isoformat")
                    else str(d["uploaded_at"]),
                }
                for d in r.get("documents", [])
            ],
        })
    return {"stats": stats, "items": items}


@app.patch("/applications/{application_id}/status")
def review_application(
    application_id: int,
    data: ReviewIn,
    admin: dict = Depends(require_admin),
):
    rows = select_rows("applications", id=application_id)
    if not rows:
        raise HTTPException(status_code=404, detail="Application not found")

    update_row(
        "applications",
        id=application_id,
        status=data.status,
        admin_remarks=data.admin_remarks,
        reviewed_by=admin["id"],
        reviewed_at=datetime.now(timezone.utc),
    )

    fresh = select_rows("applications", id=application_id)[0]
    # Notify the student about the decision
    try:
        sch = select_rows("scholarships", id=fresh["scholarship_id"])[0]
        _notify(
            fresh["student_user_id"],
            f"Application {fresh['status']}",
            f"Your application for '{sch['title']}' is now {fresh['status']}. {data.admin_remarks or ''}".strip(),
            "status_update",
        )
    except Exception:
        pass
    return {
        "id": fresh["id"],
        "status": fresh["status"],
        "admin_remarks": fresh.get("admin_remarks"),
        "reviewed_by": fresh.get("reviewed_by"),
        "reviewed_at": fresh["reviewed_at"].isoformat()
        if fresh.get("reviewed_at") and hasattr(fresh["reviewed_at"], "isoformat")
        else fresh.get("reviewed_at"),
    }

# ============================================================
# NEW FEATURES: OTP, notifications, bookmarks
# ============================================================

def _generate_otp():
    return "".join(random.choices(string.digits, k=6))


def _create_otp(email: str, purpose: str):
    """Generate OTP, store in DB, return the code (for demo)."""
    otp = _generate_otp()
    expires = datetime.now(timezone.utc) + timedelta(minutes=10)
    insert_row(
        "otp_codes",
        email=email,
        otp=otp,
        purpose=purpose,
        expires_at=expires.strftime("%Y-%m-%d %H:%M:%S"),
        used=False,
    )
    return otp


def _verify_otp(email: str, otp: str, purpose: str) -> bool:
    rows = select_rows("otp_codes", email=email, purpose=purpose, otp=otp, used=False)
    if not rows:
        return False
    now = datetime.now(timezone.utc)
    latest = rows[-1]
    exp = latest["expires_at"]
    if not hasattr(exp, "timestamp"):
        exp = datetime.fromisoformat(str(exp))
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now:
        return False
    update_row("otp_codes", id=latest["id"], used=True)
    return True


def _notify(user_id: int, title: str, body: str, notif_type: str = "info"):
    try:
        insert_row("notifications", user_id=user_id, title=title, body=body, type=notif_type, is_read=False)
    except Exception:
        pass


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    email: EmailStr
    otp: str
    new_password: str = Field(..., min_length=6, max_length=100)


@app.post("/auth/forgot-password")
def forgot_password(data: ForgotIn):
    user_rows = select_rows("users", email=data.email)
    if not user_rows:
        raise HTTPException(status_code=404, detail="No account with that email")
    otp = _create_otp(data.email, "reset_password")
    # In production: send email. For demo: return OTP so UI can show it.
    return {"sent": True, "demo_otp": otp, "expires_in_minutes": 10}


@app.post("/auth/reset-password")
def reset_password(data: ResetIn):
    user_rows = select_rows("users", email=data.email)
    if not user_rows:
        raise HTTPException(status_code=404, detail="Account not found")
    if not _verify_otp(data.email, data.otp, "reset_password"):
        raise HTTPException(status_code=400, detail="Invalid or expired OTP")
    # Hash the new password — reuse insert_row's password hashing pattern
    import bcrypt
    hashed = bcrypt.hashpw(data.new_password.encode(), bcrypt.gensalt()).decode()
    update_row("users", id=user_rows[0]["id"], password_hash=hashed)
    return {"ok": True, "message": "Password reset successfully"}


# ---------- Bookmarks ----------
@app.get("/students/{user_id}/saved")
def get_saved(user_id: int):
    rows = select_rows("saved_scholarships", user_id=user_id)
    sch_ids = [r["scholarship_id"] for r in rows]
    if not sch_ids:
        return {"total": 0, "items": []}
    all_s = get_scholarships_filtered(open_only=False)
    items = [_serialize_scholarship(s) for s in all_s if s["id"] in sch_ids]
    return {"total": len(items), "items": items}


@app.post("/students/{user_id}/saved/{scholarship_id}", status_code=201)
def save_scholarship(user_id: int, scholarship_id: int):
    existing = select_rows("saved_scholarships", user_id=user_id, scholarship_id=scholarship_id)
    if existing:
        return {"ok": True, "already_saved": True}
    insert_row("saved_scholarships", user_id=user_id, scholarship_id=scholarship_id)
    return {"ok": True, "already_saved": False}


@app.delete("/students/{user_id}/saved/{scholarship_id}")
def unsave_scholarship(user_id: int, scholarship_id: int):
    existing = select_rows("saved_scholarships", user_id=user_id, scholarship_id=scholarship_id)
    if existing:
        for row in existing:
            delete_rows("saved_scholarships", id=row["id"])
    return {"ok": True}


# ---------- Notifications ----------
@app.get("/notifications/{user_id}")
def get_notifications(user_id: int):
    rows = select_rows("notifications", user_id=user_id)
    rows.sort(key=lambda r: r["created_at"], reverse=True)
    unread = sum(1 for r in rows if not r["is_read"])
    items = []
    for r in rows[:50]:
        items.append({
            "id": r["id"],
            "title": r["title"],
            "body": r["body"],
            "type": r["type"],
            "is_read": bool(r["is_read"]),
            "created_at": r["created_at"].isoformat() if hasattr(r["created_at"], "isoformat") else str(r["created_at"]),
        })
    return {"unread_count": unread, "items": items}


@app.patch("/notifications/{notif_id}/read")
def mark_notif_read(notif_id: int):
    update_row("notifications", id=notif_id, is_read=True)
    return {"ok": True}


@app.post("/notifications/{user_id}/mark-all-read")
def mark_all_read(user_id: int):
    rows = select_rows("notifications", user_id=user_id, is_read=False)
    for r in rows:
        update_row("notifications", id=r["id"], is_read=True)
    return {"ok": True, "marked": len(rows)}


@app.delete("/notifications/{notif_id}")
def delete_notification(notif_id: int):
    delete_rows("notifications", id=notif_id)
    return {"ok": True}