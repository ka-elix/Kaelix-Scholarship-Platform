import streamlit as st
import requests

API = "http://localhost:8000"

st.set_page_config(page_title="KAELIX Scholarships", layout="wide")

# ---------- session state init ----------
for k, v in [
    ("user", None),
    ("applied_id", None),
    ("applied_title", ""),
    ("latest_app_id", None),
    ("student_nav", "Profile & Recommendations"),
    ("pending_nav", None),
]:
    if k not in st.session_state:
        st.session_state[k] = v


def api_get(path):
    return requests.get(f"{API}{path}", timeout=10)


def api_put(path, data):
    return requests.put(f"{API}{path}", json=data, timeout=10)


def api_post(path, data=None, headers=None):
    return requests.post(f"{API}{path}", json=data, headers=headers, timeout=10)


@st.cache_data(ttl=30, show_spinner=False)
def fetch_profile(user_id):
    return api_get(f"/students/{user_id}/profile").json()


@st.cache_data(ttl=30, show_spinner=False)
def fetch_recommendations(user_id):
    return api_get(f"/students/{user_id}/recommendations").json()


@st.cache_data(ttl=30, show_spinner=False)
def fetch_applications(user_id):
    return api_get(f"/students/{user_id}/applications").json()


@st.cache_data(ttl=30, show_spinner=False)
def fetch_scholarships(open_only="false"):
    return api_get(f"/scholarships?open_only={open_only}").json()


@st.cache_data(ttl=15, show_spinner=False)
def fetch_admin_data(user_id):
    return requests.get(
        f"{API}/admin/applications",
        headers={"X-User-Id": str(user_id)},
        timeout=10
    ).json()


# ---------------- AUTH ----------------
def show_auth():
    st.title("🎓 KAELIX Scholarship Platform")
    tab1, tab2 = st.tabs(["Login", "Register"])

    with tab1:
        email = st.text_input("Email", key="login_email")
        password = st.text_input("Password", type="password", key="login_password")
        if st.button("Login", key="btn_login"):
            try:
                r = api_post("/auth/login", {"email": email, "password": password})
                if r.status_code == 200:
                    st.session_state.user = r.json()
                    st.cache_data.clear()
                    st.rerun()
                else:
                    st.error(r.json().get("detail", "Login failed"))
            except Exception as e:
                st.error(f"Backend not reachable: {e}")

    with tab2:
        name = st.text_input("Name", key="reg_name")
        email = st.text_input("Email", key="reg_email")
        password = st.text_input("Password", type="password", key="reg_password")
        if st.button("Register", key="btn_register"):
            try:
                r = api_post("/auth/register",
                             {"name": name, "email": email, "password": password})
                if r.status_code == 201:
                    st.success("Registered. Now log in.")
                else:
                    st.error(r.json().get("detail", "Registration failed"))
            except Exception as e:
                st.error(f"Backend not reachable: {e}")


# ---------------- STUDENT PROFILE + RECOMMENDATIONS ----------------
def show_student_profile(u):
    st.header("Profile")

    prof = fetch_profile(u["user_id"])
    existing = prof.get("profile") or {}

    with st.form("profile_form"):
        c1, c2, c3 = st.columns(3)
        phone = c1.text_input("Phone", value=existing.get("phone", "") or "")
        degree = c2.selectbox(
            "Degree",
            ["UG", "PG", "Diploma", "PhD"],
            index=["UG", "PG", "Diploma", "PhD"].index(existing.get("degree_level") or "UG"),
        )
        dept = c3.text_input("Department", value=existing.get("department", "") or "")

        c4, c5, c6 = st.columns(3)
        year = c4.number_input("Year of Study", 1, 6, int(existing.get("year_of_study") or 1))
        cgpa = c5.number_input("CGPA", 0.0, 10.0, float(existing.get("cgpa") or 0.0), step=0.01)
        income = c6.number_input(
            "Annual Family Income (₹)",
            0.0,
            10000000.0,
            float(existing.get("annual_family_income") or 0.0),
            step=1000.0,
        )

        c7, c8 = st.columns(2)
        cat_options = ["General", "OBC", "SC", "ST", "EWS"]
        cat = c7.selectbox(
            "Category",
            cat_options,
            index=cat_options.index(existing.get("category") or "General"),
        )
        gen_options = ["Male", "Female", "Other"]
        gen = c8.selectbox(
            "Gender",
            gen_options,
            index=gen_options.index(existing.get("gender") or "Other"),
        )

        if st.form_submit_button("Save Profile"):
            payload = {
                "phone": phone or None,
                "degree_level": degree,
                "department": dept,
                "year_of_study": int(year),
                "cgpa": float(cgpa),
                "annual_family_income": float(income),
                "category": cat,
                "gender": gen,
            }
            r = api_put(f"/students/{u['user_id']}/profile", payload)
            if r.status_code == 200:
                st.cache_data.clear()
                st.success("Profile saved.")
                st.rerun()
            else:
                st.error(r.json().get("detail", "Save failed"))

    if "profile_completed" not in prof:
        st.error(prof.get("detail", "Failed to load profile"))
        return

    if not prof.get("profile_completed"):
        st.info("Save your profile to see recommendations.")
        return

    st.header("Recommended Scholarships")
    data = fetch_recommendations(u["user_id"])
    if "recommended" not in data:
        st.error(data.get("detail", "Could not load recommendations"))
        return

    for item in data.get("recommended", []):
        sch = item["scholarship"]
        with st.container(border=True):
            c1, c2 = st.columns([3, 1])
            c1.markdown(f"### {sch['title']}")
            c1.caption(f"{sch['provider']} · Deadline: {sch['deadline']}")
            c2.metric("Match", f"{item['match_score']:.1f}%")
            st.write(f"**Amount:** ₹{sch['amount']:,.0f}")
            if item["passed_criteria"]:
                st.markdown("**Why you qualify:**")
                for c in item["passed_criteria"]:
                    st.write(f"✅ {c}")
            if item["already_applied"]:
                st.info("You've already applied to this scholarship.")
            else:
                if st.button(
                    f"🚀 Apply → {sch['title']}",
                    key=f"apply_{sch['id']}",
                    type="primary",
                ):
                    st.session_state.applied_id = sch["id"]
                    st.session_state.applied_title = sch["title"]
                    st.session_state.pending_nav = "My Applications"
                    st.rerun()

    st.header("Other Scholarships")
    for item in data.get("other_scholarships", []):
        sch = item["scholarship"]
        with st.container(border=True):
            c1, c2 = st.columns([3, 1])
            c1.markdown(f"#### {sch['title']}")
            c1.caption(f"{sch['provider']} · Deadline: {sch['deadline']}")
            c2.metric("Match", f"{item['match_score']:.1f}%")
            if item["already_applied"]:
                st.info("Already applied.")
            elif item["failed_criteria"]:
                st.markdown("**Why you don't qualify:**")
                for c in item["failed_criteria"]:
                    st.write(f"❌ {c}")


# ---------------- STUDENT APPLICATIONS ----------------
def show_student_applications(u):
    if st.session_state.applied_id:
        st.header(f"Apply to: {st.session_state.applied_title}")

        with st.form("apply_form"):
            statement = st.text_area(
                "Statement (optional)",
                placeholder="Tell us why you're applying...",
            )
            submit = st.form_submit_button("Submit Application")

        if submit:
            r = api_post(
                "/applications",
                {
                    "student_user_id": u["user_id"],
                    "scholarship_id": st.session_state.applied_id,
                    "statement": statement or None,
                },
            )
            if r.status_code == 201:
                app = r.json()
                st.cache_data.clear()
                st.success(f"Application submitted! ID: {app['id']} · Match: {app['match_score']}%")
                st.session_state.latest_app_id = app["id"]
                st.session_state.applied_id = None
                st.session_state.applied_title = ""
                st.rerun()
            elif r.status_code == 400:
                detail = r.json().get("detail")
                if isinstance(detail, dict):
                    st.error(f"Not eligible: {detail.get('message', '')}")
                    for fc in detail.get("failed_criteria", []):
                        st.write(f"❌ {fc}")
                else:
                    st.error(detail)
            elif r.status_code == 409:
                st.warning("You've already applied to this scholarship.")
                st.session_state.applied_id = None
                st.session_state.applied_title = ""
            else:
                st.error(r.json().get("detail", "Failed to apply"))

        if st.button("Cancel", key="cancel_apply"):
            st.session_state.applied_id = None
            st.session_state.applied_title = ""
            st.rerun()

        st.divider()

    if st.session_state.latest_app_id:
        app_id_now = st.session_state.latest_app_id
        st.header(f"📎 Upload Documents for Application #{app_id_now}")
        st.caption("Upload marksheet, income certificate, etc. Allowed: PDF, PNG, JPG (max 5 MB)")

        doc_type = st.selectbox(
            "Document Type",
            ["Marksheet", "Income Certificate", "Caste Certificate", "ID Proof", "Other"],
            key=f"upload_doc_type_{app_id_now}",
        )
        uploaded = st.file_uploader(
            "Choose file",
            type=["pdf", "png", "jpg", "jpeg"],
            key=f"upload_file_{app_id_now}",
        )

        if uploaded and st.button("Upload Document", key=f"upload_btn_{app_id_now}"):
            files = {"file": (uploaded.name, uploaded.getvalue(),
                              uploaded.type or "application/octet-stream")}
            data = {"doc_type": doc_type}
            r = requests.post(
                f"{API}/applications/{app_id_now}/documents",
                data=data,
                files=files,
                timeout=30,
            )
            if r.status_code == 201:
                st.cache_data.clear()
                st.success(f"Uploaded {uploaded.name}")
                st.session_state.latest_app_id = None
                st.rerun()
            else:
                st.error(r.json().get("detail", "Upload failed"))

        st.divider()

    st.header("📋 My Applications")

    data = fetch_applications(u["user_id"])
    if "items" not in data:
        st.error(data.get("detail", "Failed to load applications"))
        return

    items = data.get("items", [])

    if not items:
        st.info("No applications yet. Go to **Profile & Recommendations** and click Apply on a matching scholarship.")
        return

    for app in items:
        with st.container(border=True):
            c1, c2 = st.columns([3, 1])
            c1.markdown(f"### {app['scholarship_title']}")
            c1.caption(f"{app['provider']} · Applied: {app['applied_at'][:10]}")

            status = app["status"]
            if status == "Approved":
                c2.success(f"✅ {status}")
            elif status == "Rejected":
                c2.error(f"❌ {status}")
            elif status == "Under Review":
                c2.warning(f"⏳ {status}")
            else:
                c2.info(f"📤 {status}")

            st.write(f"**Amount:** ₹{app['amount']:,.0f} · **Match Score:** {app['match_score']}%")

            if app.get("statement"):
                st.caption(f"📝 {app['statement']}")

            if app.get("admin_remarks"):
                st.info(f"**Admin Remarks:** {app['admin_remarks']}")

            docs = app.get("documents", [])
            if docs:
                st.markdown("**Uploaded Documents:**")
                for d in docs:
                    st.write(f"📎 **{d['doc_type']}** — {d['file_name']}")

            if status in ("Submitted", "Under Review"):
                with st.expander("➕ Upload additional document"):
                    doc_type2 = st.selectbox(
                        "Document Type",
                        ["Marksheet", "Income Certificate", "Caste Certificate", "ID Proof", "Other"],
                        key=f"dt_{app['id']}",
                    )
                    uploaded2 = st.file_uploader(
                        "Choose file",
                        type=["pdf", "png", "jpg", "jpeg"],
                        key=f"up_{app['id']}",
                    )
                    if uploaded2 and st.button("Upload", key=f"upl_{app['id']}"):
                        files = {"file": (uploaded2.name, uploaded2.getvalue(),
                                          uploaded2.type or "application/octet-stream")}
                        data_post = {"doc_type": doc_type2}
                        rr = requests.post(
                            f"{API}/applications/{app['id']}/documents",
                            data=data_post,
                            files=files,
                            timeout=30,
                        )
                        if rr.status_code == 201:
                            st.cache_data.clear()
                            st.success("Uploaded")
                            st.rerun()
                        else:
                            st.error(rr.json().get("detail", "Upload failed"))


# ---------------- STUDENT SHELL ----------------
def show_student():
    u = st.session_state.user

    # Consume pending navigation BEFORE the radio widget is instantiated.
    # This is the correct pattern — setting a widget's key after the widget
    # was created raises StreamlitWidgetAlreadyInstantiatedError.
    if st.session_state.get("pending_nav"):
        st.session_state.student_nav = st.session_state.pending_nav
        st.session_state.pending_nav = None

    st.sidebar.success(f"{u['name']} ({u['role']})")
    st.sidebar.markdown(f"**User ID:** {u['user_id']}")

    page = st.sidebar.radio(
        "Navigate",
        ["Profile & Recommendations", "My Applications"],
        key="student_nav",
    )

    if st.sidebar.button("Logout", key="logout_student"):
        st.session_state.user = None
        st.session_state.applied_id = None
        st.session_state.applied_title = ""
        st.session_state.latest_app_id = None
        st.session_state.pending_nav = "Profile & Recommendations"
        st.cache_data.clear()
        st.rerun()

    st.title("📚 My Dashboard")

    if page == "Profile & Recommendations":
        show_student_profile(u)
    else:
        show_student_applications(u)


# ---------------- ADMIN PORTAL ----------------
def show_admin():
    u = st.session_state.user
    admin_headers = {"X-User-Id": str(u["user_id"])}

    st.sidebar.success(f"{u['name']} ({u['role']})")
    st.sidebar.markdown(f"**Admin ID:** {u['user_id']}")

    if st.sidebar.button("Logout", key="logout_admin"):
        st.session_state.user = None
        st.cache_data.clear()
        st.rerun()

    st.title("🛠️ Admin Portal")

    data = fetch_admin_data(u["user_id"])
    if "stats" not in data:
        st.error(data.get("detail", "Failed to load admin data"))
        return

    stats = data["stats"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Active Scholarships", stats["active_scholarships"])
    c2.metric("Total Applications", stats["total_applications"])
    c3.metric("Approved", stats["approved_count"])
    c4.metric("Approved Amount", f"₹{stats['total_approved_amount']:,.0f}")

    st.divider()

    tab_review, tab_create, tab_manage = st.tabs(
        ["📋 Review Queue", "➕ Create Scholarship", "⚙️ Manage Scholarships"]
    )

    # ============ REVIEW QUEUE ============
    with tab_review:
        f1, f2 = st.columns(2)
        status_filter = f1.selectbox(
            "Filter by status",
            ["All", "Submitted", "Under Review", "Approved", "Rejected"],
            key="rq_status",
        )

        all_s = fetch_scholarships("false").get("items", [])
        sch_options = {"All": None}
        for s in all_s:
            sch_options[f"{s['id']} · {s['title']}"] = s["id"]
        sch_choice = f2.selectbox("Filter by scholarship", list(sch_options.keys()), key="rq_sch")

        params = []
        if status_filter != "All":
            params.append(f"status={status_filter}")
        if sch_options[sch_choice] is not None:
            params.append(f"scholarship_id={sch_options[sch_choice]}")
        qs = ("?" + "&".join(params)) if params else ""

        rq = requests.get(f"{API}/admin/applications{qs}", headers=admin_headers, timeout=10)
        if rq.status_code != 200:
            st.error(rq.json().get("detail", "Failed to load applications"))
        else:
            queue = rq.json().get("items", [])
            if not queue:
                st.info("No applications match the filter.")
            for app in queue:
                with st.container(border=True):
                    c1, c2 = st.columns([3, 1])
                    c1.markdown(f"### {app['student_name']} — {app['scholarship_title']}")
                    c1.caption(
                        f"{app['student_email']} · {app.get('degree_level', '')} · "
                        f"{app.get('department', '')} · CGPA {app.get('cgpa', '')} · "
                        f"Income ₹{app.get('annual_family_income', 0):,.0f} · "
                        f"{app.get('category', '')}"
                    )

                    st_code = app["status"]
                    if st_code == "Approved":
                        c2.success(f"✅ {st_code}")
                    elif st_code == "Rejected":
                        c2.error(f"❌ {st_code}")
                    elif st_code == "Under Review":
                        c2.warning(f"⏳ {st_code}")
                    else:
                        c2.info(f"📤 {st_code}")

                    st.write(
                        f"**Amount:** ₹{app['amount']:,.0f} · "
                        f"**Match:** {app['match_score']}% · "
                        f"**Applied:** {app['applied_at'][:10]}"
                    )

                    if app.get("statement"):
                        st.caption(f"📝 {app['statement']}")

                    if app.get("admin_remarks"):
                        st.info(f"**Admin Remarks:** {app['admin_remarks']}")

                    docs = app.get("documents", [])
                    if docs:
                        st.markdown("**Documents:**")
                        for d in docs:
                            dcol1, dcol2 = st.columns([4, 1])
                            dcol1.write(f"📎 **{d['doc_type']}** — {d['file_name']}")
                            dcol2.markdown(f"[⬇️ Download]({API}/documents/{d['id']}/download)")

                    with st.expander("Review this application"):
                        new_status = st.selectbox(
                            "Decision",
                            ["Under Review", "Approved", "Rejected"],
                            index=(
                                ["Under Review", "Approved", "Rejected"].index(app["status"])
                                if app["status"] in ("Under Review", "Approved", "Rejected")
                                else 0
                            ),
                            key=f"stat_{app['id']}",
                        )
                        remarks = st.text_area(
                            "Admin Remarks",
                            value=app.get("admin_remarks") or "",
                            key=f"rem_{app['id']}",
                        )
                        if st.button("Submit Decision", key=f"sub_{app['id']}"):
                            rr = requests.patch(
                                f"{API}/applications/{app['id']}/status",
                                headers=admin_headers,
                                json={"status": new_status, "admin_remarks": remarks or None},
                                timeout=10,
                            )
                            if rr.status_code == 200:
                                st.cache_data.clear()
                                st.success(f"Application marked {new_status}.")
                                st.rerun()
                            else:
                                st.error(rr.json().get("detail", "Update failed"))

    # ============ CREATE SCHOLARSHIP ============
    with tab_create:
        st.markdown("### Create New Scholarship")

        with st.form("create_scholarship_form"):
            c1, c2 = st.columns(2)
            title = c1.text_input("Title")
            provider = c2.text_input("Provider")
            description = st.text_area("Description")

            c3, c4, c5 = st.columns(3)
            amount = c3.number_input("Amount (₹)", 0.0, step=1000.0)
            deadline = c4.text_input("Deadline (YYYY-MM-DD)", value="2027-03-31")
            min_cgpa = c5.number_input("Minimum CGPA", 0.0, 10.0, step=0.1)

            c6, c7 = st.columns(2)
            max_income = c6.number_input("Max Family Income (₹, 0 = no cap)", 0.0, step=10000.0)
            req_docs = c7.text_input("Required Documents", value="Marksheet, Income Certificate")

            c8, c9, c10, c11 = st.columns(4)
            edeg = c8.selectbox("Eligible Degree", ["Any", "UG", "PG", "Diploma", "PhD"])
            edept = c9.text_input("Eligible Department (or Any)", value="Any")
            ecat = c10.selectbox("Eligible Category", ["Any", "General", "OBC", "SC", "ST", "EWS"])
            egen = c11.selectbox("Eligible Gender", ["Any", "Male", "Female", "Other"])

            if st.form_submit_button("Create Scholarship"):
                payload = {
                    "title": title,
                    "provider": provider,
                    "description": description,
                    "amount": float(amount),
                    "deadline": deadline,
                    "min_cgpa": float(min_cgpa),
                    "max_family_income": float(max_income) if max_income > 0 else None,
                    "eligible_degree": edeg,
                    "eligible_department": edept,
                    "eligible_category": ecat,
                    "eligible_gender": egen,
                    "required_documents": req_docs,
                }
                rr = requests.post(
                    f"{API}/scholarships",
                    headers=admin_headers,
                    json=payload,
                    timeout=10,
                )
                if rr.status_code == 201:
                    st.cache_data.clear()
                    st.success(f"Scholarship created (ID: {rr.json()['id']})")
                    st.rerun()
                elif rr.status_code == 409:
                    st.error("A scholarship with this title already exists.")
                else:
                    st.error(rr.json().get("detail", "Creation failed"))

    # ============ MANAGE SCHOLARSHIPS ============
    with tab_manage:
        st.markdown("### All Scholarships")
        all_s2 = fetch_scholarships("false").get("items", [])
        if not all_s2:
            st.info("No scholarships found.")
        for s in all_s2:
            with st.container(border=True):
                c1, c2, c3 = st.columns([3, 1, 1])
                c1.markdown(f"#### {s['title']}")
                c1.caption(f"{s['provider']} · ₹{s['amount']:,.0f} · Deadline {s['deadline']}")
                c2.metric("Min CGPA", f"{s['min_cgpa']:.2f}")
                if s["is_active"]:
                    c3.success("✅ Active")
                else:
                    c3.error("❌ Inactive")

                if st.button(
                    f"{'Deactivate' if s['is_active'] else 'Activate'} — {s['title']}",
                    key=f"toggle_{s['id']}",
                ):
                    rr = requests.patch(
                        f"{API}/scholarships/{s['id']}",
                        headers=admin_headers,
                        json={"is_active": not s["is_active"]},
                        timeout=10,
                    )
                    if rr.status_code == 200:
                        st.cache_data.clear()
                        st.rerun()
                    else:
                        st.error(rr.json().get("detail", "Update failed"))


# ---------------- ROUTING ----------------
if st.session_state.user is None:
    show_auth()
elif st.session_state.user["role"] == "student":
    show_student()
else:
    show_admin()