import requests

API_URL = "http://localhost:8000"

# Shared session so we reuse the TCP connection to the backend
_session = requests.Session()


def _handle(resp):
    """Raise HTTPError with the parsed 'detail' attached, or return JSON."""
    if resp.status_code >= 400:
        try:
            detail = resp.json().get("detail", resp.text)
        except Exception:
            detail = resp.text
        err = requests.exceptions.HTTPError(f"{resp.status_code}: {detail}", response=resp)
        err.detail = detail
        raise err
    try:
        return resp.json()
    except Exception:
        return resp.content


# ---------- AUTH ----------
def login(email, password):
    r = _session.post(f"{API_URL}/auth/login", json={"email": email, "password": password})
    return _handle(r)


def register(name, email, password):
    r = _session.post(f"{API_URL}/auth/register",
                      json={"name": name, "email": email, "password": password})
    return _handle(r)


# ---------- STUDENT PROFILE ----------
def get_profile(user_id):
    r = _session.get(f"{API_URL}/students/{user_id}/profile")
    return _handle(r)


def update_profile(user_id, data):
    r = _session.put(f"{API_URL}/students/{user_id}/profile", json=data)
    return _handle(r)


# ---------- RECOMMENDATIONS ----------
def get_recommendations(user_id):
    r = _session.get(f"{API_URL}/students/{user_id}/recommendations")
    return _handle(r)


# ---------- APPLICATIONS ----------
def apply(student_user_id, scholarship_id, statement):
    r = _session.post(f"{API_URL}/applications",
                      json={"student_user_id": student_user_id,
                            "scholarship_id": scholarship_id,
                            "statement": statement})
    return _handle(r)


def upload_document(app_id, doc_type, uploaded_file):
    # CRITICAL: uploaded.getvalue() — Streamlit file objects are one-read
    files = {"file": (uploaded_file.name,
                      uploaded_file.getvalue(),
                      uploaded_file.type or "application/octet-stream")}
    r = _session.post(f"{API_URL}/applications/{app_id}/documents",
                      data={"doc_type": doc_type}, files=files)
    return _handle(r)


def get_student_applications(user_id):
    r = _session.get(f"{API_URL}/students/{user_id}/applications")
    return _handle(r)


# ---------- SCHOLARSHIPS (public read) ----------
def get_scholarships(search="", degree="", category="", open_only=True):
    params = {"search": search, "degree": degree, "category": category,
              "open_only": str(open_only).lower()}
    r = _session.get(f"{API_URL}/scholarships", params=params)
    return _handle(r)


# ---------- ADMIN ----------
def _admin_headers(user_id):
    return {"X-User-Id": str(user_id)}


def admin_get_applications(user_id, status=None, scholarship_id=None):
    params = {}
    if status:
        params["status"] = status
    if scholarship_id:
        params["scholarship_id"] = scholarship_id
    r = _session.get(f"{API_URL}/admin/applications",
                     headers=_admin_headers(user_id), params=params)
    return _handle(r)


def admin_create_scholarship(user_id, data):
    r = _session.post(f"{API_URL}/scholarships", headers=_admin_headers(user_id), json=data)
    return _handle(r)


def admin_toggle_scholarship(user_id, sch_id, is_active):
    r = _session.patch(f"{API_URL}/scholarships/{sch_id}",
                       headers=_admin_headers(user_id),
                       json={"is_active": is_active})
    return _handle(r)


def admin_review_application(user_id, app_id, status, remarks):
    r = _session.patch(f"{API_URL}/applications/{app_id}/status",
                       headers=_admin_headers(user_id),
                       json={"status": status, "admin_remarks": remarks})
    return _handle(r)


def download_document(document_id):
    r = _session.get(f"{API_URL}/documents/{document_id}/download")
    return _handle(r)