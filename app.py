import streamlit as st
import re
import sqlite3
import bcrypt
import hashlib
from datetime import datetime
from collections import Counter
import numpy as np

# ============================================================================
#                           PAGE CONFIGURATION
# ============================================================================
st.set_page_config(
    page_title="ATS Resume Analyzer",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state variables (single initialization point)
def initialize_session_state():
    """Initialize all session state variables if not already present"""
    defaults = {
        "user": None,
        "loaded_resume": "",
        "resume_text_input": "",
        "jd_text_input": "",
        "resume_name": "",
        "company_name": "",
        "resume_search_query": ""
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

initialize_session_state()

# ============================================================================
#                      DATABASE INITIALIZATION & HELPERS
# ============================================================================

def get_db_connection():
    """Get database connection with proper settings"""
    conn = sqlite3.connect("ats_app.db", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_database():
    """Initialize database tables with schema"""
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        # Users table
        c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
        """)
        
        # Results table with skill/keyword scores
        c.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            company TEXT,
            score REAL,
            skill_score REAL DEFAULT 0,
            keyword_score REAL DEFAULT 0,
            matched TEXT,
            missing TEXT,
            resume_text TEXT,
            jd_text TEXT,
            timestamp TEXT,
            FOREIGN KEY (username) REFERENCES users(username)
        )
        """)
        
        # Resumes table with versioning
        c.execute("""
        CREATE TABLE IF NOT EXISTS resumes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            resume_name TEXT NOT NULL,
            resume_text TEXT NOT NULL,
            preview TEXT,
            hash TEXT,
            version INTEGER DEFAULT 1,
            created_at TEXT,
            updated_at TEXT,
            FOREIGN KEY (username) REFERENCES users(username)
        )
        """)
        
        conn.commit()
        
        # Migration: Add missing columns if they don't exist
        try:
            c.execute("ALTER TABLE results ADD COLUMN skill_score REAL DEFAULT 0")
            conn.commit()
        except sqlite3.OperationalError:
            pass  # Column already exists
        
        try:
            c.execute("ALTER TABLE results ADD COLUMN keyword_score REAL DEFAULT 0")
            conn.commit()
        except sqlite3.OperationalError:
            pass  # Column already exists
        
        try:
            c.execute("ALTER TABLE results ADD COLUMN resume_text TEXT")
            conn.commit()
        except sqlite3.OperationalError:
            pass  # Column already exists
        
        try:
            c.execute("ALTER TABLE results ADD COLUMN jd_text TEXT")
            conn.commit()
        except sqlite3.OperationalError:
            pass  # Column already exists
        
        try:
            c.execute("ALTER TABLE resumes ADD COLUMN version INTEGER DEFAULT 1")
            conn.commit()
        except sqlite3.OperationalError:
            pass  # Column already exists
        
        try:
            c.execute("ALTER TABLE resumes ADD COLUMN hash TEXT")
            conn.commit()
        except sqlite3.OperationalError:
            pass  # Column already exists
            
    finally:
        conn.close()

# Initialize database on app startup
init_database()

# ============================================================================
#                      SECURITY & AUTHENTICATION
# ============================================================================

def hash_password(password: str) -> str:
    """Hash password using bcrypt"""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def check_password(password: str, hashed: str) -> bool:
    """Verify password against bcrypt hash"""
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False

def signup_user(username: str, password: str) -> tuple[bool, str]:
    """
    Create new user account
    Returns: (success: bool, message: str)
    """
    if not username or not password:
        return False, "Username and password required"
    
    if len(password) < 6:
        return False, "Password must be at least 6 characters"
    
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute(
            "INSERT INTO users (username, password) VALUES (?, ?)",
            (username, hash_password(password))
        )
        conn.commit()
        return True, "Account created successfully!"
    except sqlite3.IntegrityError:
        return False, "Username already exists"
    finally:
        conn.close()

def login_user(username: str, password: str) -> tuple[bool, str]:
    """
    Authenticate user
    Returns: (success: bool, message: str)
    """
    if not username or not password:
        return False, "Username and password required"
    
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute("SELECT password FROM users WHERE username = ?", (username,))
        result = c.fetchone()
        
        if result and check_password(password, result[0]):
            return True, "Logged in successfully!"
        else:
            return False, "Invalid username or password"
    finally:
        conn.close()

# ============================================================================
#                      CSS & STYLING
# ============================================================================

st.markdown("""
<style>
:root {
    --primary: #1f2937;
    --secondary: #111827;
    --accent: #0f766e;
    --bg-main: #f0fdf4;
    --card: #ffffff;
    --text-primary: #0f172a;
    --text-secondary: #1e293b;
    --border: #cbd5e1;
    --success: #059669;
    --error: #dc2626;
}

/* Main background */
[data-testid="stAppViewContainer"] {
    background: linear-gradient(135deg, #f0fdf4 0%, #e0f2fe 100%);
}

/* Sidebar */
[data-testid="stSidebar"] {
    background: #1f2937 !important;
}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {
    color: #ffffff !important;
}

/* Text visibility - MAIN */
h1, h2, h3, h4, h5, h6 {
    color: var(--text-primary) !important;
    font-weight: 700 !important;
}

h1 {
    text-align: center !important;
    font-size: 2.5rem !important;
}

p, span, div, label {
    color: var(--text-primary) !important;
}

.subtitle {
    text-align: center;
    color: #475569 !important;
    margin-bottom: 2rem;
    font-weight: 500;
}

/* Input fields - TEXT AREAS */
textarea {
    color: var(--text-primary) !important;
    background-color: #ffffff !important;
    border: 2px solid var(--border) !important;
    font-size: 14px !important;
    line-height: 1.6 !important;
}

textarea:focus {
    border: 2px solid var(--accent) !important;
    outline: none !important;
}

/* Input fields - TEXT INPUT */
input[type="text"], input[type="password"] {
    color: var(--text-primary) !important;
    background-color: #ffffff !important;
    border: 2px solid var(--border) !important;
}

input[type="text"]:focus, input[type="password"]:focus {
    border: 2px solid var(--accent) !important;
    outline: none !important;
}

/* Labels */
label {
    color: var(--text-secondary) !important;
    font-weight: 600 !important;
    font-size: 14px !important;
}

/* SIDEBAR TEXT FIX */
[data-testid="stSidebar"] label {
    color: #ffffff !important;
}

[data-testid="stSidebar"] input {
    background-color: #ffffff !important;
    color: var(--text-primary) !important;
    border: 2px solid #cbd5e1 !important;
}

[data-testid="stSidebar"] .stTextInput input {
    color: var(--text-primary) !important;
}

/* RADIO BUTTONS IN SIDEBAR */
[data-testid="stSidebar"] [role="radio"] {
    color: #ffffff !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] label {
    color: #ffffff !important;
}

/* SELECT/DROPDOWN */
[data-baseweb="select"] input {
    color: #ffffff !important;
    background-color: #1f2937 !important;
}

[data-baseweb="select"] {
    color: #ffffff !important;
}

[data-baseweb="select"] div {
    color: #ffffff !important;
}

[data-baseweb="popover"] {
    color: #ffffff !important;
    background-color: #1f2937 !important;
}

/* Dropdown menu options */
[role="option"] {
    color: #ffffff !important;
    background-color: #1f2937 !important;
}

[role="option"]:hover {
    background-color: #0f766e !important;
    color: #ffffff !important;
}

/* Baseui menu items */
[data-baseweb="menu"] {
    background-color: #1f2937 !important;
}

[data-baseweb="menu"] > div > div {
    color: #ffffff !important;
    background-color: #1f2937 !important;
}

/* Override all option text colors */
[data-testid="stPopover"] {
    background-color: #1f2937 !important;
}

[data-testid="stPopover"] [role="option"],
[data-testid="stPopover"] li {
    color: #ffffff !important;
    background-color: #1f2937 !important;
}

[data-testid="stPopover"] [role="option"]:hover,
[data-testid="stPopover"] li:hover {
    background-color: #0f766e !important;
    color: #ffffff !important;
}

/* BUTTONS */
.stButton > button {
    background: linear-gradient(135deg, var(--accent) 0%, #0d9488 100%) !important;
    color: #ffffff !important;
    border: none !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    padding: 12px 24px !important;
}

.stButton > button:hover {
    background: linear-gradient(135deg, #0f766e 0%, #0d9488 100%) !important;
    box-shadow: 0 4px 12px rgba(15, 118, 110, 0.3) !important;
}

.stButton > button:disabled {
    background: #cbd5e1 !important;
    color: #6b7280 !important;
    cursor: not-allowed !important;
}

/* SUCCESS/INFO/WARNING BOXES */
[data-testid="stAlert"] {
    background-color: #f0fdf4 !important;
    color: #166534 !important;
    border: 2px solid #86efac !important;
    border-radius: 8px !important;
}

/* METRIC CARDS */
[data-testid="stMetric"] {
    background: #ffffff !important;
    padding: 20px !important;
    border-radius: 10px !important;
    border: 1px solid var(--border) !important;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}

[data-testid="stMetric"] label {
    color: var(--text-secondary) !important;
    font-size: 12px !important;
}

[data-testid="stMetric"] [data-testid="stMetricValue"] {
    color: var(--accent) !important;
}

/* SCORE CONTAINER */
.score-container {
    background: linear-gradient(135deg, #f0fdf4 0%, #ecfdf5 100%) !important;
    padding: 30px !important;
    border-radius: 12px !important;
    border: 2px solid #86efac !important;
    text-align: center !important;
}

.metric-card {
    background: #ffffff !important;
    padding: 20px !important;
    border-radius: 10px !important;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08) !important;
    border: 1px solid var(--border) !important;
}

/* PROGRESS BAR */
.stProgress > div > div > div > div {
    background: linear-gradient(90deg, var(--accent) 0%, #0d9488 100%) !important;
}

/* EXPANDER */
[data-testid="stExpander"] {
    border: 1px solid var(--border) !important;
}

/* TABS */
[data-testid="stTabs"] button {
    color: var(--text-primary) !important;
    font-weight: 600 !important;
}

[data-testid="stTabs"] button[aria-selected="true"] {
    color: var(--accent) !important;
    border-bottom: 2px solid var(--accent) !important;
}

/* DIVIDER */
hr {
    border-color: var(--border) !important;
}

/* MARKDOWN */
[data-testid="stMarkdownContainer"] {
    color: var(--text-primary) !important;
}

/* SIDEBAR TITLE */
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 {
    color: #ffffff !important;
}

/* Make sidebar text readable */
[data-testid="stSidebar"] * {
    color: #ffffff !important;
}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {
    color: #ffffff !important;
}

/* Override for inputs in sidebar to be readable */
[data-testid="stSidebar"] input::placeholder {
    color: #9ca3af !important;
}
</style>
""", unsafe_allow_html=True)

# ============================================================================
#                      TEXT PROCESSING & SKILL DETECTION
# ============================================================================

# Extended tech skills list with more real-world terms
TECH_SKILLS = {
    # Programming Languages
    "python", "java", "c++", "c#", "javascript", "typescript", "ruby", "go", "rust", "kotlin",
    "scala", "r", "php", "swift", "objective-c", "perl", "groovy",
    
    # Web Frameworks
    "react", "vue", "angular", "django", "flask", "fastapi", "express", "spring", "asp.net",
    "laravel", "rails", "next.js", "nuxt.js", "svelte", "ember",
    
    # Cloud & DevOps
    "aws", "azure", "gcp", "kubernetes", "docker", "ci/cd", "terraform", "ansible",
    "jenkins", "gitlab", "github", "circleci", "travis ci", "openshift",
    
    # Databases
    "sql", "mongodb", "postgresql", "mysql", "redis", "cassandra", "dynamodb", "firestore",
    "elasticsearch", "oracle", "mariadb", "sqlite", "couchdb",
    
    # Data & ML
    "machine learning", "deep learning", "tensorflow", "pytorch", "scikit-learn", "pandas",
    "numpy", "spark", "hadoop", "nlp", "computer vision", "keras", "xgboost",
    
    # Tools & Platforms
    "linux", "git", "rest api", "graphql", "microservices", "docker", "kubernetes",
    "serverless", "lambda", "api gateway", "mqtt", "kafka", "rabbitmq",
    
    # Other Important Skills
    "agile", "scrum", "jira", "confluence", "datadog", "prometheus", "grafana",
    "docker-compose", "npm", "maven", "gradle", "pip", "nodejs", "node.js",
    "rest", "soap", "websocket", "grpc"
}

# Extended synonyms for better matching
SYNONYMS = {
    "ml": "machine learning",
    "ai": "artificial intelligence",
    "py": "python",
    "js": "javascript",
    "ts": "typescript",
    "db": "sql",
    "k8s": "kubernetes",
    "k8": "kubernetes",
    "cicd": "ci/cd",
    "api": "rest api",
    "cv": "computer vision",
    "dl": "deep learning",
    "gke": "kubernetes",
    "eks": "kubernetes",
    "aks": "kubernetes",
    "node": "nodejs"
}

# High-value skills that deserve extra weight in scoring
IMPORTANT_SKILLS = {
    "python", "java", "javascript", "react", "aws", "azure", "gcp",
    "machine learning", "deep learning", "docker", "kubernetes", "sql",
    "django", "flask", "fastapi", "spring", "nodejs", "node.js",
    "tensorflow", "pytorch", "git", "ci/cd", "rest api"
}

# Common stopwords to exclude from keyword matching
STOPWORDS = {
    "the", "and", "or", "but", "a", "an", "as", "at", "be", "by", "for",
    "from", "has", "he", "in", "is", "it", "its", "of", "on", "that",
    "to", "was", "will", "with", "you", "your", "are", "this", "which",
    "their", "what", "who", "when", "where", "why", "how", "all", "each",
    "every", "if", "then", "we", "about", "just", "than", "can", "may",
    "should", "would", "could", "such", "have", "been", "being", "do",
    "does", "did", "doing", "some", "no", "not", "only", "same", "too",
    "very", "more", "most", "so", "such", "up", "out", "if", "any", "our"
}

def hash_text(text: str) -> str:
    """Compute MD5 hash of text for content versioning"""
    return hashlib.md5(text.encode()).hexdigest()

def preprocess(text: str) -> str:
    """Normalize and clean text"""
    text = text.lower()
    # Keep alphanumeric, spaces, and special chars for terms like C++ and C#
    text = re.sub(r'[^a-z0-9\s\+\#\.\-/]', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()

def expand_synonyms(text: str) -> str:
    """Expand abbreviated terms to full names"""
    for abbr, full in SYNONYMS.items():
        text = re.sub(r'\b' + re.escape(abbr) + r'\b', full, text)
    return text

def extract_tech_skills(text: str) -> set:
    """
    Extract technical skills from text
    Uses preprocessing, synonym expansion, and pattern matching
    """
    text = expand_synonyms(text)
    text = preprocess(text)
    found = set()
    
    for skill in TECH_SKILLS:
        # Create regex pattern that respects word boundaries
        pattern = r'\b' + re.escape(skill) + r'\b'
        if re.search(pattern, text):
            found.add(skill)
    
    return found

def compute_keyword_score(resume_text: str, jd_text: str) -> float:
    """
    Compute keyword match score based on word overlap, excluding stopwords
    Returns percentage (0-100) of keyword overlap
    """
    if not resume_text or not jd_text:
        return 0.0
    
    try:
        # Clean texts
        resume_clean = preprocess(resume_text)
        jd_clean = preprocess(jd_text)
        
        # Get words (excluding very short terms and stopwords)
        resume_words = set(
            w for w in resume_clean.split() 
            if len(w) > 2 and w not in STOPWORDS
        )
        jd_words = set(
            w for w in jd_clean.split() 
            if len(w) > 2 and w not in STOPWORDS
        )
        
        if not jd_words:
            return 0.0
        
        # Calculate overlap
        overlap = len(resume_words & jd_words)
        keyword_score = (overlap / len(jd_words)) * 100
        
        return min(keyword_score, 100.0)
    except Exception:
        return 0.0

def compute_weighted_skill_score(resume_text: str, jd_text: str) -> float:
    """
    Compute skill match score with weighted importance
    Important skills get weight 2, normal skills get weight 1
    Returns percentage (0-100) of required skills found by weighted value
    """
    resume_skills = extract_tech_skills(resume_text)
    jd_skills = extract_tech_skills(jd_text)
    
    if not jd_skills:
        return 0.0
    
    # Calculate total weight for JD skills
    total_jd_weight = sum(2 if skill in IMPORTANT_SKILLS else 1 for skill in jd_skills)
    
    # Calculate matched weight
    matched_skills = resume_skills & jd_skills
    matched_weight = sum(2 if skill in IMPORTANT_SKILLS else 1 for skill in matched_skills)
    
    # Calculate weighted score
    weighted_score = (matched_weight / total_jd_weight) * 100
    return min(weighted_score, 100.0)

def compute_skill_score(resume_text: str, jd_text: str) -> float:
    """
    Compute skill match score
    Returns percentage (0-100) of required skills found
    """
    resume_skills = extract_tech_skills(resume_text)
    jd_skills = extract_tech_skills(jd_text)
    
    if not jd_skills:
        return 0.0
    
    matched = len(resume_skills & jd_skills)
    return (matched / len(jd_skills)) * 100

def compute_final_score(resume_text: str, jd_text: str) -> tuple[float, float, float]:
    """
    Compute final ATS score using weighted combination
    - 70% skill matching (weighted by importance)
    - 30% keyword matching
    
    Returns: (final_score, skill_score, keyword_score)
    """
    skill_score = compute_weighted_skill_score(resume_text, jd_text)
    keyword_score = compute_keyword_score(resume_text, jd_text)
    
    final_score = (0.7 * skill_score) + (0.3 * keyword_score)
    return final_score, skill_score, keyword_score

# ============================================================================
#                      RESUME VAULT FUNCTIONS
# ============================================================================

def save_resume(username: str, resume_name: str, resume_text: str) -> tuple[bool, str]:
    """
    Save a resume to the vault with versioning and content hashing
    If same content exists (same hash), DO NOT create new version
    Only create new version if content has changed
    Returns: (success: bool, message: str)
    """
    if not resume_text.strip():
        return False, "Resume text cannot be empty"
    
    # Compute hash of resume content
    content_hash = hash_text(resume_text)
    preview = resume_text[:150] + "..." if len(resume_text) > 150 else resume_text
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        # Check if same content already exists
        c.execute(
            "SELECT id, version FROM resumes WHERE username = ? AND resume_name = ? AND hash = ?",
            (username, resume_name, content_hash)
        )
        existing = c.fetchone()
        
        if existing:
            # Content hasn't changed
            return True, f"✅ No changes detected - '{resume_name}' (Version {existing[1]}) still current"
        
        # Content has changed, get next version number
        c.execute(
            "SELECT MAX(version) FROM resumes WHERE username = ? AND resume_name = ?",
            (username, resume_name)
        )
        result = c.fetchone()
        version = (result[0] or 0) + 1
        
        # Insert new version
        c.execute("""
        INSERT INTO resumes (username, resume_name, resume_text, preview, hash, version, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (username, resume_name, resume_text, preview, content_hash, version, now, now))
        conn.commit()
        
        if version == 1:
            return True, f"✅ Saved as '{resume_name}'"
        else:
            return True, f"✅ Updated '{resume_name}' (Version {version})"
    except Exception as e:
        return False, f"Error saving resume: {str(e)}"
    finally:
        conn.close()

def get_user_resumes(username: str, search_query: str = "") -> list:
    """Get all resumes for a user, optionally filtered by search query"""
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        if search_query:
            c.execute("""
            SELECT id, resume_name, preview, created_at, version FROM resumes
            WHERE username = ? AND resume_name LIKE ?
            ORDER BY updated_at DESC
            """, (username, f"%{search_query}%"))
        else:
            c.execute("""
            SELECT id, resume_name, preview, created_at, version FROM resumes
            WHERE username = ? ORDER BY updated_at DESC
            """, (username,))
        return c.fetchall()
    finally:
        conn.close()

def get_resume_by_id(resume_id: int) -> str:
    """Get full resume text by ID"""
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute("SELECT resume_text FROM resumes WHERE id = ?", (resume_id,))
        result = c.fetchone()
        return result[0] if result else ""
    finally:
        conn.close()

def delete_resume(resume_id: int) -> tuple[bool, str]:
    """Delete a resume from vault"""
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute("DELETE FROM resumes WHERE id = ?", (resume_id,))
        conn.commit()
        return True, "Resume deleted successfully"
    except Exception as e:
        return False, f"Error deleting resume: {str(e)}"
    finally:
        conn.close()

def update_resume(resume_id: int, resume_text: str) -> tuple[bool, str]:
    """Update an existing resume"""
    if not resume_text.strip():
        return False, "Resume text cannot be empty"
    
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        preview = resume_text[:150] + "..." if len(resume_text) > 150 else resume_text
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        c.execute("""
        UPDATE resumes SET resume_text = ?, preview = ?, updated_at = ?
        WHERE id = ?
        """, (resume_text, preview, now, resume_id))
        conn.commit()
        return True, "Resume updated successfully"
    except Exception as e:
        return False, f"Error updating resume: {str(e)}"
    finally:
        conn.close()

# ============================================================================
#                      SIDEBAR AUTHENTICATION & RESUME VAULT
# ============================================================================

with st.sidebar:
    st.title("🔐 Account")

    mode = st.radio("Choose", ["Login", "Signup"], key="auth_mode")

    username = st.text_input("Username", key="auth_username")
    password = st.text_input("Password", type="password", key="auth_password")

    if mode == "Signup":
        if st.button("Create Account", key="signup_btn"):
            success, message = signup_user(username, password)
            if success:
                st.success(message)
            else:
                st.error(message)

    if mode == "Login":
        if st.button("Login", key="login_btn"):
            success, message = login_user(username, password)
            if success:
                st.session_state.user = username
                st.success(message)
                st.rerun()
            else:
                st.error(message)

    if st.session_state.get("user"):
        st.divider()
        st.write(f"👤 Logged in as **{st.session_state.user}**")

        if st.button("🚪 Logout", key="logout_btn"):
            st.session_state.user = None
            st.session_state.loaded_resume = ""
            st.rerun()
        
        st.divider()
        st.markdown("### 📁 Resume Vault")
        
        # Search functionality
        search_query = st.text_input(
            "Search resumes",
            placeholder="Type resume name...",
            key="vault_search"
        )
        
        user_resumes = get_user_resumes(st.session_state.user, search_query)
        
        if user_resumes:
            st.markdown("**Select Saved Resume:**")
            resume_options = {
                f"{name} v{version} ({date[:10]})" : rid 
                for rid, name, _, date, version in user_resumes
            }
            selected_resume_label = st.selectbox(
                "Choose a resume",
                list(resume_options.keys()),
                label_visibility="collapsed",
                key="resume_selector"
            )
            
            col1, col2 = st.columns(2)
            with col1:
                if st.button("📥 Load", key="load_btn", use_container_width=True):
                    resume_id = resume_options[selected_resume_label]
                    loaded_resume = get_resume_by_id(resume_id)
                    st.session_state.loaded_resume = loaded_resume
                    st.session_state.resume_text_input = loaded_resume
                    st.success("Resume loaded!")
                    st.rerun()
            
            with col2:
                if st.button("🗑️ Delete", key="delete_btn", use_container_width=True):
                    resume_id = resume_options[selected_resume_label]
                    success, message = delete_resume(resume_id)
                    if success:
                        st.success(message)
                    else:
                        st.error(message)
                    st.rerun()
        else:
            if search_query:
                st.info("No matching resumes found")
            else:
                st.info("No saved resumes yet")
        
        st.divider()
        st.markdown("**Save/Update Resume:**")
        resume_name = st.text_input(
            "Resume name",
            placeholder="e.g., Python Developer",
            key="resume_name_input"
        )
        
        if st.button("💾 Save Resume", key="save_btn", use_container_width=True):
            if resume_name and st.session_state.resume_text_input.strip():
                success, message = save_resume(
                    st.session_state.user,
                    resume_name,
                    st.session_state.resume_text_input
                )
                if success:
                    st.success(message)
                    st.rerun()
                else:
                    st.error(message)
            else:
                st.warning("Enter a name and write a resume first")

# ============================================================================
#                      AUTHENTICATION GUARD
# ============================================================================

if not st.session_state.user:
    st.warning("🔒 Please login to continue")
    st.stop()

# ============================================================================
#                      MAIN UI
# ============================================================================

st.title("📄 ATS Resume Analyzer")
st.markdown("<p class='subtitle'>Smart resume scoring system</p>", unsafe_allow_html=True)

tab1, tab2 = st.tabs(["🎯 Analyze", "📊 History"])

with tab1:
    col1, col2 = st.columns(2, gap="large")
    
    with col1:
        st.markdown("### 📝 Resume")
        resume_text = st.text_area(
            "Paste your resume here",
            height=350,
            key="resume_text_input",
            placeholder="Enter your resume text..."
        )
    
    with col2:
        st.markdown("### 💼 Job Description")
        jd_text = st.text_area(
            "Paste job description here",
            height=350,
            key="jd_text_input",
            placeholder="Enter the job description..."
        )
    
    st.markdown("### 🏢 Company")
    company_name = st.text_input(
        "Company name",
        placeholder="e.g., Google, Microsoft, Netflix",
        key="company_input"
    )
    
    # Check if all required fields are filled
    all_filled = bool(resume_text.strip() and jd_text.strip() and company_name.strip())
    
    analyze = st.button(
        "🔍 Analyze Resume",
        use_container_width=True,
        disabled=not all_filled
    )
    
    if not all_filled and (resume_text or jd_text or company_name):
        st.info("ℹ️ Fill all fields (Resume, Job Description, and Company) to analyze")
    
    # ============= ANALYSIS ================
    if analyze:
        # Compute scores
        final_score, skill_score, keyword_score = compute_final_score(resume_text, jd_text)
        
        resume_skills = extract_tech_skills(resume_text)
        jd_skills = extract_tech_skills(jd_text)
        matched = resume_skills & jd_skills
        missing = jd_skills - resume_skills
        
        # SAVE RESULT to database
        conn = get_db_connection()
        c = conn.cursor()
        try:
            c.execute("""
            INSERT INTO results (username, company, score, skill_score, keyword_score, matched, missing, resume_text, jd_text, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                st.session_state.user,
                company_name,
                round(float(final_score), 2),
                round(float(skill_score), 2),
                round(float(keyword_score), 2),
                ",".join(sorted(matched)),
                ",".join(sorted(missing)),
                resume_text,
                jd_text,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))
            conn.commit()
        finally:
            conn.close()
        
        # DISPLAY FINAL SCORE
        st.markdown(f"""
        <div class="score-container">
            <h2 style="color: #0A66C2; margin: 0;">{final_score:.1f}%</h2>
            <p style="color: #6b7280; margin: 5px 0 0 0;">ATS Compatibility Score</p>
        </div>
        """, unsafe_allow_html=True)
        
        st.progress(final_score / 100)
        
        # SCORE BREAKDOWN
        sb1, sb2, sb3 = st.columns(3, gap="medium")
        sb1.metric("Overall Score", f"{final_score:.1f}%")
        sb2.metric("Skill Match", f"{skill_score:.1f}%")
        sb3.metric("Keyword Match", f"{keyword_score:.1f}%")
        
        st.divider()
        
        # METRICS
        c1, c2, c3 = st.columns(3, gap="medium")
        c1.markdown(f"""
        <div class='metric-card'>
            <h3>{len(matched)}</h3>
            <p>Matched Skills</p>
        </div>
        """, unsafe_allow_html=True)
        
        c2.markdown(f"""
        <div class='metric-card'>
            <h3>{len(missing)}</h3>
            <p>Missing Skills</p>
        </div>
        """, unsafe_allow_html=True)
        
        c3.markdown(f"""
        <div class='metric-card'>
            <h3>{len(jd_skills)}</h3>
            <p>Required Skills</p>
        </div>
        """, unsafe_allow_html=True)
        
        st.divider()
        
        # SKILLS BREAKDOWN
        st.markdown("### 💻 Skills Breakdown")
        sk1, sk2 = st.columns(2, gap="large")
        
        with sk1:
            st.markdown("#### ✅ Matched Skills")
            if matched:
                for skill in sorted(matched):
                    st.markdown(f"🟢 **{skill}**")
            else:
                st.info("No matched skills found")
        
        with sk2:
            st.markdown("#### ❌ Missing Skills")
            if missing:
                for skill in sorted(missing):
                    st.markdown(f"🔴 **{skill}**")
            else:
                st.success("🎉 You have all required skills!")
        
        # RECOMMENDATIONS
        st.divider()
        st.markdown("### 💡 Recommendations")
        
        if final_score >= 80:
            st.success(f"🚀 **Excellent Match ({final_score:.1f}%)** - You're well-aligned! Apply with confidence!")
        elif final_score >= 60:
            st.info(f"👍 **Good Match ({final_score:.1f}%)** - Add the missing skills to strengthen your profile")
        elif final_score >= 40:
            st.warning(f"⚠️ **Fair Match ({final_score:.1f}%)** - Consider gaining more of the required skills")
        else:
            st.error(f"❌ **Low Match ({final_score:.1f}%)** - This role requires significant skill gaps")
        
        # SUGGESTIONS
        if missing:
            st.info(f"💡 **Suggestion:** Consider gaining expertise in: {', '.join(sorted(list(missing)[:5]))}")

with tab2:
    st.markdown("### 📊 Your ATS Analysis History")
    
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute("""
        SELECT score, skill_score, keyword_score, company, timestamp, matched, missing FROM results
        WHERE username = ? ORDER BY id DESC LIMIT 20
        """, (st.session_state.user,))
        
        rows = c.fetchall()
    finally:
        conn.close()
    
    if rows:
        for score, skill_score, keyword_score, company, timestamp, matched_str, missing_str in rows:
            with st.expander(f"⭐ **{score:.1f}%** • **{company}** • {timestamp}"):
                # Score breakdown
                hist_col1, hist_col2, hist_col3 = st.columns(3)
                hist_col1.metric("Overall", f"{score:.1f}%")
                hist_col2.metric("Skill", f"{skill_score:.1f}%")
                hist_col3.metric("Keyword", f"{keyword_score:.1f}%")
                
                col_m, col_mi = st.columns(2)
                
                with col_m:
                    st.markdown("**✅ Matched:**")
                    matched_list = [m.strip() for m in matched_str.split(",") if m.strip()]
                    for m in matched_list[:5]:
                        st.markdown(f"- {m}")
                    if len(matched_list) > 5:
                        st.caption(f"... and {len(matched_list) - 5} more")
                
                with col_mi:
                    st.markdown("**❌ Missing:**")
                    missing_list = [mi.strip() for mi in missing_str.split(",") if mi.strip()]
                    for mi in missing_list[:5]:
                        st.markdown(f"- {mi}")
                    if len(missing_list) > 5:
                        st.caption(f"... and {len(missing_list) - 5} more")
    else:
        st.info("No analysis history yet. Start by analyzing a resume!")
