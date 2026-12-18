from datetime import date
from dml import insert_row, select_rows

ADMIN_EMAIL = "admin@kaelix.edu"
STUDENT_EMAIL = "ananya@college.edu"

SCHOLARSHIPS = [
    {
        "title": "State Merit-Cum-Means",
        "provider": "Dept. of Higher Education",
        "description": "Merit + need support for UG students.",
        "amount": 50000,
        "deadline": date(2027, 1, 31),
        "min_cgpa": 7.5,
        "max_family_income": 500000,
        "eligible_degree": "UG",
        "eligible_department": "Any",
        "eligible_category": "Any",
        "eligible_gender": "Any",
        "required_documents": "Marksheet, Income Certificate",
    },
    {
        "title": "Women in STEM Grant",
        "provider": "Tech Foundation",
        "description": "Encourages female students in STEM.",
        "amount": 75000,
        "deadline": date(2027, 2, 15),
        "min_cgpa": 8.0,
        "max_family_income": 800000,
        "eligible_degree": "UG",
        "eligible_department": "CSE",
        "eligible_category": "Any",
        "eligible_gender": "Female",
        "required_documents": "Marksheet, Income Certificate, ID Proof",
    },
    {
        "title": "National Need Support",
        "provider": "National Education Trust",
        "description": "Support for low-income families.",
        "amount": 30000,
        "deadline": date(2027, 1, 25),
        "min_cgpa": 6.5,
        "max_family_income": 250000,
        "eligible_degree": "Any",
        "eligible_department": "Any",
        "eligible_category": "Any",
        "eligible_gender": "Any",
        "required_documents": "Marksheet, Income Certificate",
    },
    {
        "title": "SC/ST Post-Matric Aid",
        "provider": "Ministry of Social Justice",
        "description": "Higher education support for SC/ST students.",
        "amount": 40000,
        "deadline": date(2027, 1, 20),
        "min_cgpa": 6.0,
        "max_family_income": 400000,
        "eligible_degree": "Any",
        "eligible_department": "Any",
        "eligible_category": "SC",
        "eligible_gender": "Any",
        "required_documents": "Marksheet, Caste Certificate, Income Certificate",
    },
    {
        "title": "PG Research Fellowship",
        "provider": "Research Council",
        "description": "Fellowship for PG research students.",
        "amount": 90000,
        "deadline": date(2027, 2, 28),
        "min_cgpa": 8.0,
        "max_family_income": None,
        "eligible_degree": "PG",
        "eligible_department": "Any",
        "eligible_category": "Any",
        "eligible_gender": "Any",
        "required_documents": "Marksheet, Research Proposal",
    },
]


def seed_admin():
    existing = select_rows("users", email=ADMIN_EMAIL)
    if existing:
        return existing[0]["id"]
    res = insert_row(
        "users",
        name="KAELIX Admin",
        email=ADMIN_EMAIL,
        password="admin123",
        role="admin",
    )
    return res["inserted_id"]


def seed_student():
    existing = select_rows("users", email=STUDENT_EMAIL)
    if existing:
        return existing[0]["id"]
    res = insert_row(
        "users",
        name="Ananya Rao",
        email=STUDENT_EMAIL,
        password="student123",
        role="student",
    )
    return res["inserted_id"]


def seed_profile(user_id):
    existing = select_rows("student_profiles", user_id=user_id)
    if existing:
        return existing[0]["id"]
    res = insert_row(
        "student_profiles",
        user_id=user_id,
        phone="9876543210",
        degree_level="UG",
        department="CSE",
        year_of_study=3,
        cgpa=8.65,
        annual_family_income=320000,
        category="OBC",
        gender="Female",
    )
    return res["inserted_id"]


def seed_scholarships(admin_id):
    for s in SCHOLARSHIPS:
        existing = select_rows("scholarships", title=s["title"])
        if existing:
            continue
        insert_row("scholarships", is_active=True, created_by=admin_id, **s)


def main():
    admin_id = seed_admin()
    student_id = seed_student()
    seed_profile(student_id)
    seed_scholarships(admin_id)
    print("Seed complete.")


if __name__ == "__main__":
    main()