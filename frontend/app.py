import streamlit as st
st.title("app.py works")
from views import auth, student_profile, student_applications, admin_portal

st.set_page_config(page_title="Kaelix Scholarship Platform", page_icon="🎓", layout="wide")

# ---- Initialize session state ----
for key in ("user_id", "name", "email", "role"):
    if key not in st.session_state:
        st.session_state[key] = None

# Selected scholarship coming from Screen 2 -> Screen 3
if "selected_scholarship" not in st.session_state:
    st.session_state["selected_scholarship"] = None

# ---- Routing ----
if st.session_state["user_id"] is None:
    auth.render()
else:
    if st.session_state["role"] == "admin":
        admin_portal.render()
    else:
        # Student sidebar nav
        with st.sidebar:
            st.markdown(f"**{st.session_state['name']}**  \n{st.session_state['email']}")
            st.divider()
            page = st.radio("Navigate", ["Profile & Recommendations", "Applications"], index=0)
            st.divider()
            if st.button("Log out"):
                for k in ("user_id", "name", "email", "role", "selected_scholarship"):
                    st.session_state[k] = None
                st.rerun()

        if page == "Profile & Recommendations":
            student_profile.render()
        else:
            student_applications.render()