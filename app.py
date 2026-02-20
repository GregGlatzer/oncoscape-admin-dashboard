import streamlit as st
import psycopg2
from psycopg2.extras import RealDictCursor
import pandas as pd

st.set_page_config(page_title="Oncoscape Admin Dashboard", layout="wide", initial_sidebar_state="expanded")

# Custom styling
st.markdown("""
    <style>
    .metric-card {
        background-color: #f0f2f6;
        padding: 20px;
        border-radius: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    </style>
    """, unsafe_allow_html=True)

st.title("📊 Oncoscape Admin Dashboard")
st.markdown("---")

# Sidebar for environment selection
with st.sidebar:
    st.header("⚙️ Configuration")
    env = st.radio("Environment", ["development", "production"], index=0)

@st.cache_resource
def db_connect(env):
    db_config = st.secrets[env]
    return psycopg2.connect(db_config["DATABASE_URL"])

def execute_query(conn, query, fetchone=False):
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query)
            return cur.fetchone() if fetchone else cur.fetchall()
    except Exception as e:
        st.error(f"Query failed: {str(e)}")
        return None

try:
    conn = db_connect(env)
    st.success(f"✅ Connected to **{env.upper()}** database")
    
    # Key Metrics Section
    st.subheader("📈 Key Metrics")
    metrics = [
        ("Total Users", "SELECT COUNT(*) as count FROM users"),
        ("Total Datasets", "SELECT COUNT(*) as count FROM datasets"),
        ("Total Teams", "SELECT COUNT(*) as count FROM teams"),
        ("Total Patient Cohorts (Clinician Persona)", "SELECT COUNT(*) as count FROM patient_cohorts"),
        ("Pending Requests", "SELECT COUNT(*) as count FROM access_requests WHERE status = 'pending'"),
        ("Total Reports (Clinician Persona)", "SELECT COUNT(*) as count FROM reports"),
    ]
    cols = st.columns(4)
    for idx, (label, query) in enumerate(metrics):
        result = execute_query(conn, query, fetchone=True)
        with cols[idx % 4]:
            count = result['count'] if result and isinstance(result, dict) else "N/A"
            st.metric(label, count)
    
    st.markdown("---")
    
    # Activity and Datasets
    col_left, col_right = st.columns(2)
    
    with col_left:
        st.subheader("📁 Largest Datasets")
        datasets = execute_query(conn, """
            SELECT d.name, ROUND(SUM(f.size_bytes) / 1024 / 1024::numeric, 2) AS size_mb
            FROM datasets d
            JOIN dataset_versions dv ON dv.dataset_id = d.id
            JOIN dataset_version_files dvf ON dvf.dataset_version_id = dv.id
            JOIN files f ON f.id = dvf.file_id
            GROUP BY d.id, d.name
            ORDER BY size_mb DESC LIMIT 10
        """)
        if datasets:
            st.dataframe(pd.DataFrame(datasets), use_container_width=True, hide_index=True)
        else:
            st.info("No dataset data found")
    
    with col_right:
        st.subheader("👥 Largest Teams")
        teams = execute_query(conn, """
            SELECT t.name, COUNT(tm.user_id) AS members
            FROM teams t
            LEFT JOIN team_members tm ON t.id = tm.team_id
            GROUP BY t.id, t.name
            ORDER BY members DESC LIMIT 10
        """)
        if teams:
            st.dataframe(pd.DataFrame(teams), use_container_width=True, hide_index=True)
        else:
            st.info("No team data found")
    
    # Teams and Access
    col_left, col_right = st.columns(2)
    
    with col_left:
        st.subheader("📦👥 Datasets per Team")
        dpa = execute_query(conn, """
            SELECT t.name, COUNT(dta.dataset_id) AS datasets
            FROM teams t
            LEFT JOIN dataset_team_access dta ON t.id = dta.team_id
            GROUP BY t.id, t.name
            ORDER BY datasets DESC LIMIT 10
        """)
        if dpa:
            st.dataframe(pd.DataFrame(dpa), use_container_width=True, hide_index=True)
        else:
            st.info("No data found")
    
    with col_right:
        st.subheader("📦 Datasets per User")
        dpu = execute_query(conn, """
            SELECT u.name, u.email, COUNT(d.id) AS datasets
            FROM users u
            LEFT JOIN datasets d ON d.owner_user_id = u.id
            GROUP BY u.id, u.name, u.email
            ORDER BY datasets DESC LIMIT 10
        """)
        if dpu:
            st.dataframe(pd.DataFrame(dpu), use_container_width=True, hide_index=True)
        else:
            st.info("No data found")
       


except psycopg2.Error as e:
    st.error(f"❌ Database connection failed: {e}")
