from database import get_connection


def get_student_with_user(user_id: int) -> dict | None:
    sql = """
        SELECT u.id AS user_id, u.name, u.email, u.role,
               sp.id AS profile_id, sp.phone, sp.degree_level, sp.department,
               sp.year_of_study, sp.cgpa, sp.annual_family_income,
               sp.category, sp.gender, sp.updated_at
        FROM users u
        LEFT JOIN student_profiles sp ON sp.user_id = u.id
        WHERE u.id = %s
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, (user_id,))
            return cur.fetchone()
    finally:
        conn.close()


def get_scholarships_filtered(search=None, degree=None, category=None, open_only=True) -> list[dict]:
    sql = "SELECT * FROM scholarships"
    clauses = []
    values = []

    if search:
        clauses.append("(title LIKE %s OR provider LIKE %s)")
        like = f"%{search}%"
        values.extend([like, like])
    if degree:
        clauses.append("(eligible_degree = %s OR eligible_degree = 'Any')")
        values.append(degree)
    if category:
        clauses.append("(eligible_category = %s OR eligible_category = 'Any')")
        values.append(category)
    if open_only:
        clauses.append("is_active = TRUE AND deadline >= CURDATE()")

    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY deadline ASC"

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, values)
            return cur.fetchall()
    finally:
        conn.close()


def get_documents_by_application_ids(application_ids: list[int]) -> dict[int, list[dict]]:
    if not application_ids:
        return {}

    placeholders = ",".join(["%s"] * len(application_ids))
    sql = (
        "SELECT id, application_id, doc_type, file_name, uploaded_at "
        "FROM application_documents "
        f"WHERE application_id IN ({placeholders}) "
        "ORDER BY uploaded_at ASC"
    )

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, application_ids)
            rows = cur.fetchall()
    finally:
        conn.close()

    grouped: dict[int, list[dict]] = {}
    for row in rows:
        grouped.setdefault(row["application_id"], []).append(row)
    return grouped


def get_student_applications_detailed(student_user_id: int) -> list[dict]:
    sql = """
        SELECT a.*, s.title AS scholarship_title, s.provider, s.amount, s.deadline,
               r.name AS reviewed_by_name
        FROM applications a
        JOIN scholarships s ON a.scholarship_id = s.id
        LEFT JOIN users r ON a.reviewed_by = r.id
        WHERE a.student_user_id = %s
        ORDER BY a.applied_at DESC
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, (student_user_id,))
            apps = cur.fetchall()
    finally:
        conn.close()

    ids = [a["id"] for a in apps]
    docs = get_documents_by_application_ids(ids)
    for a in apps:
        a["documents"] = docs.get(a["id"], [])
    return apps


def get_admin_applications(status=None, scholarship_id=None) -> list[dict]:
    sql = """
        SELECT a.*, s.title AS scholarship_title, s.amount,
               u.name AS student_name, u.email AS student_email,
               sp.degree_level, sp.department, sp.cgpa,
               sp.annual_family_income, sp.category
        FROM applications a
        JOIN scholarships s ON a.scholarship_id = s.id
        JOIN users u ON a.student_user_id = u.id
        LEFT JOIN student_profiles sp ON sp.user_id = u.id
    """
    clauses = []
    values = []
    if status:
        clauses.append("a.status = %s")
        values.append(status)
    if scholarship_id:
        clauses.append("a.scholarship_id = %s")
        values.append(scholarship_id)
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY a.applied_at DESC"

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, values)
            apps = cur.fetchall()
    finally:
        conn.close()

    ids = [a["id"] for a in apps]
    docs = get_documents_by_application_ids(ids)
    for a in apps:
        a["documents"] = docs.get(a["id"], [])
    return apps


def get_admin_summary_stats() -> dict:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS c FROM scholarships WHERE is_active = TRUE")
            active_scholarships = cur.fetchone()["c"]

            cur.execute("SELECT COUNT(*) AS c FROM applications")
            total_applications = cur.fetchone()["c"]

            cur.execute(
                "SELECT status, COUNT(*) AS c FROM applications GROUP BY status"
            )
            status_counts = {row["status"]: row["c"] for row in cur.fetchall()}

            cur.execute(
                "SELECT COALESCE(SUM(s.amount), 0) AS total "
                "FROM applications a "
                "LEFT JOIN scholarships s ON a.scholarship_id = s.id "
                "WHERE a.status = 'Approved'"
            )
            total_approved_amount = float(cur.fetchone()["total"])
    finally:
        conn.close()

    return {
        "active_scholarships": active_scholarships,
        "total_applications": total_applications,
        "submitted_count": status_counts.get("Submitted", 0),
        "under_review_count": status_counts.get("Under Review", 0),
        "approved_count": status_counts.get("Approved", 0),
        "rejected_count": status_counts.get("Rejected", 0),
        "total_approved_amount": total_approved_amount,
    }