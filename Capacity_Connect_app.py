import streamlit as st
import hashlib
import sqlite3
import io
import uuid
import os
import re
import hmac
from datetime import datetime

from database import get_connection, create_tables
from ui import apply_theme

from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas


# ============================================================
# DATABASE SETUP
# ============================================================

create_tables()


# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="Capacity Connect",
    layout="wide"
)

apply_theme()


# ============================================================
# SESSION STATE
# ============================================================

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "user" not in st.session_state:
    st.session_state.user = None


# ============================================================
# PASSWORD
# ============================================================

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


# ============================================================
# AUTOMATIC ONLINE ADMIN ACCOUNT SETUP
# ============================================================

def ensure_online_admin():
    """Create/update the Admin account from Streamlit Cloud Secrets."""
    try:
        admin_email = str(st.secrets["ADMIN_EMAIL"]).strip().lower()
        admin_password = str(st.secrets["ADMIN_PASSWORD"])
    except Exception:
        return

    if not admin_email or not admin_password:
        return

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "SELECT id, role FROM users WHERE LOWER(email) = ?",
            (admin_email,)
        )
        existing = cursor.fetchone()

        if existing:
            if str(existing[1]).strip().lower() != "admin":
                raise RuntimeError(
                    "ADMIN_EMAIL is already registered with a non-Admin role. "
                    "Choose a different ADMIN_EMAIL in Streamlit Secrets."
                )
            cursor.execute(
                "UPDATE users SET password = ? WHERE id = ?",
                (hash_password(admin_password), existing[0])
            )
        else:
            cursor.execute(
                """
                INSERT INTO users (name, email, password, role)
                VALUES (?, ?, ?, ?)
                """,
                (
                    "Capacity Connect Admin",
                    admin_email,
                    hash_password(admin_password),
                    "Admin"
                )
            )

        connection.commit()
    finally:
        connection.close()


ensure_online_admin()


# ============================================================
# USER FUNCTIONS
# ============================================================

def register_user(name, email, password, role):

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO users
            (name, email, password, role)
            VALUES (?, ?, ?, ?)
            """,
            (
                name,
                email,
                hash_password(password),
                role
            )
        )

        connection.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        connection.close()


def login_user(email, password):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT id, name, email, role
        FROM users
        WHERE email = ?
        AND password = ?
        """,
        (
            email,
            hash_password(password)
        )
    )

    user = cursor.fetchone()

    connection.close()

    return user


def admin_exists():
    """Return True when an Admin account is already registered."""
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT 1 FROM users WHERE LOWER(role) = 'admin' LIMIT 1")
    exists = cursor.fetchone() is not None
    connection.close()
    return exists


def get_admin_setup_key():
    """Read the private one-time setup key from Streamlit secrets."""
    try:
        return str(st.secrets.get("ADMIN_SETUP_KEY", "")).strip()
    except Exception:
        return ""


def create_initial_admin(name, email, password, setup_key):
    """Create the first Admin only when the private setup key matches."""
    configured_key = get_admin_setup_key()

    if admin_exists():
        return False, "An Admin account already exists. Admin setup is closed."

    if not configured_key:
        return False, "Admin setup is not configured. Add ADMIN_SETUP_KEY in Streamlit app Secrets first."

    if not hmac.compare_digest(str(setup_key).strip(), configured_key):
        return False, "The Admin setup key is incorrect."

    if not name.strip() or not email.strip() or len(password) < 8:
        return False, "Enter your name and email, and use a password with at least 8 characters."

    if register_user(name.strip(), email.strip().lower(), password, "Admin"):
        return True, "Admin account created. You can now log in using the Login tab."

    return False, "An account with this email already exists."


# ============================================================
# COURSE FUNCTIONS
# ============================================================

def get_courses():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            id,
            title,
            description,
            trainer,
            duration,
            skills
        FROM courses
        ORDER BY id
        """
    )

    courses = cursor.fetchall()

    connection.close()

    return courses


def get_enrolled_courses(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            c.id,
            c.title,
            c.description,
            c.trainer,
            c.duration,
            c.skills
        FROM courses c
        INNER JOIN enrollments e
            ON c.id = e.course_id
        WHERE e.user_id = ? AND COALESCE(e.status, 'active') = 'active'
        ORDER BY c.id
        """,
        (user_id,)
    )

    courses = cursor.fetchall()

    connection.close()

    return courses


def enroll_user(user_id, course_id):

    connection = get_connection()
    cursor = connection.cursor()

    try:

        cursor.execute(
            "SELECT id, status FROM enrollments WHERE user_id = ? AND course_id = ?",
            (user_id, course_id)
        )
        existing = cursor.fetchone()
        if existing:
            if existing[1] != "active":
                cursor.execute("UPDATE enrollments SET status = 'active' WHERE id = ?", (existing[0],))
                connection.commit()
                return True
            return False

        cursor.execute(
            "INSERT INTO enrollments (user_id, course_id, status) VALUES (?, ?, 'active')",
            (user_id, course_id)
        )
        connection.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:

        connection.close()


def unenroll_user(user_id, course_id):
    """Mark an enrollment inactive without deleting the learning history."""
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        "UPDATE enrollments SET status = 'inactive' WHERE user_id = ? AND course_id = ? AND status = 'active'",
        (user_id, course_id)
    )
    changed = cursor.rowcount > 0
    connection.commit()
    connection.close()
    return changed


def is_enrolled(user_id, course_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT id
        FROM enrollments
        WHERE user_id = ?
        AND course_id = ? AND COALESCE(status, 'active') = 'active' 
        """,
        (
            user_id,
            course_id
        )
    )

    result = cursor.fetchone()

    connection.close()

    return result is not None


# ============================================================
# PROFILE FUNCTIONS
# ============================================================

def get_profile(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            qualification,
            skills,
            experience,
            interests
        FROM profiles
        WHERE user_id = ?
        """,
        (user_id,)
    )

    profile = cursor.fetchone()

    connection.close()

    return profile


def save_profile(
    user_id,
    qualification,
    skills,
    experience,
    interests
):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT id
        FROM profiles
        WHERE user_id = ?
        """,
        (user_id,)
    )

    existing = cursor.fetchone()

    if existing:

        cursor.execute(
            """
            UPDATE profiles
            SET
                qualification = ?,
                skills = ?,
                experience = ?,
                interests = ?
            WHERE user_id = ?
            """,
            (
                qualification,
                skills,
                experience,
                interests,
                user_id
            )
        )

    else:

        cursor.execute(
            """
            INSERT INTO profiles
            (
                user_id,
                qualification,
                skills,
                experience,
                interests
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                user_id,
                qualification,
                skills,
                experience,
                interests
            )
        )

    connection.commit()
    connection.close()


# ============================================================
# ASSESSMENT FUNCTIONS
# ============================================================

def get_assessment_for_course(course_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            id,
            title,
            description
        FROM assessments
        WHERE course_id = ?
        ORDER BY id
        LIMIT 1
        """,
        (course_id,)
    )

    assessment = cursor.fetchone()

    connection.close()

    return assessment


def get_questions(assessment_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            id,
            question,
            option_a,
            option_b,
            option_c,
            option_d,
            correct_option
        FROM questions
        WHERE assessment_id = ?
        ORDER BY id
        """,
        (assessment_id,)
    )

    questions = cursor.fetchall()

    connection.close()

    return questions


def get_result(user_id, assessment_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            score,
            total_questions,
            submitted_at
        FROM assessment_results
        WHERE user_id = ?
        AND assessment_id = ?
        """,
        (
            user_id,
            assessment_id
        )
    )

    result = cursor.fetchone()

    connection.close()

    return result


def save_result(
    user_id,
    assessment_id,
    score,
    total_questions
):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT OR REPLACE INTO assessment_results
        (
            assessment_id,
            user_id,
            score,
            total_questions
        )
        VALUES (?, ?, ?, ?)
        """,
        (
            assessment_id,
            user_id,
            score,
            total_questions
        )
    )

    connection.commit()
    connection.close()


# ============================================================
# CERTIFICATE FUNCTIONS
# ============================================================

def get_certificate(user_id, course_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            id,
            certificate_number,
            issued_at
        FROM certificates
        WHERE user_id = ?
        AND course_id = ?
        """,
        (
            user_id,
            course_id
        )
    )

    certificate = cursor.fetchone()

    connection.close()

    return certificate


def create_certificate(user_id, course_id):

    existing = get_certificate(
        user_id,
        course_id
    )

    if existing:
        return existing

    certificate_number = (
        f"CC-{user_id}-{course_id}-"
        f"{uuid.uuid4().hex[:8].upper()}"
    )

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO certificates
        (
            user_id,
            course_id,
            certificate_number
        )
        VALUES (?, ?, ?)
        """,
        (
            user_id,
            course_id,
            certificate_number
        )
    )

    connection.commit()
    connection.close()

    return get_certificate(
        user_id,
        course_id
    )


def generate_certificate_pdf(
    student_name,
    course_name,
    certificate_number,
    issued_at
):

    buffer = io.BytesIO()

    pdf = canvas.Canvas(
        buffer,
        pagesize=landscape(A4)
    )

    width, height = landscape(A4)

    # Outer border
    pdf.setLineWidth(4)

    pdf.rect(
        30,
        30,
        width - 60,
        height - 60
    )

    # Inner border
    pdf.setLineWidth(1)

    pdf.rect(
        45,
        45,
        width - 90,
        height - 90
    )

    # Main title
    pdf.setFont(
        "Helvetica-Bold",
        30
    )

    pdf.drawCentredString(
        width / 2,
        height - 110,
        "CAPACITY CONNECT"
    )

    pdf.setFont(
        "Helvetica-Bold",
        25
    )

    pdf.drawCentredString(
        width / 2,
        height - 155,
        "CERTIFICATE OF COMPLETION"
    )

    pdf.setFont(
        "Helvetica",
        15
    )

    pdf.drawCentredString(
        width / 2,
        height - 205,
        "This certificate is proudly presented to"
    )

    # Student
    pdf.setFont(
        "Helvetica-Bold",
        28
    )

    pdf.drawCentredString(
        width / 2,
        height - 255,
        student_name.upper()
    )

    pdf.setFont(
        "Helvetica",
        15
    )

    pdf.drawCentredString(
        width / 2,
        height - 305,
        "for successfully completing the course"
    )

    # Course
    pdf.setFont(
        "Helvetica-Bold",
        22
    )

    pdf.drawCentredString(
        width / 2,
        height - 345,
        course_name
    )

    # Certificate number
    pdf.setFont(
        "Helvetica",
        11
    )

    pdf.drawString(
        70,
        80,
        f"Certificate Number: {certificate_number}"
    )

    # Date
    pdf.drawRightString(
        width - 70,
        80,
        f"Issued: {issued_at}"
    )

    # Signature
    pdf.line(
        width / 2 - 80,
        125,
        width / 2 + 80,
        125
    )

    pdf.setFont(
        "Helvetica",
        10
    )

    pdf.drawCentredString(
        width / 2,
        110,
        "Authorized by Capacity Connect"
    )

    pdf.save()

    buffer.seek(0)

    return buffer.getvalue()


# ============================================================
# MATERIAL FUNCTIONS
# ============================================================

def get_course_materials(course_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            id,
            title,
            material_type,
            description,
            file_path
        FROM study_materials
        WHERE course_id = ?
        ORDER BY id
        """,
        (course_id,)
    )

    materials = cursor.fetchall()

    connection.close()

    return materials


# ============================================================
# NEW ROBUST FILE SEARCH
# ============================================================

def normalize_text(text):

    if not text:
        return ""

    return re.sub(
        r"[^a-z0-9]",
        "",
        text.lower()
    )


def get_words(text):

    if not text:
        return []

    text = text.lower()

    words = re.findall(
        r"[a-z0-9]+",
        text
    )

    return words


def find_material_file(
    file_path,
    material_title
):

    """
    Finds the actual uploaded file.

    1. Checks the database path.
    2. Checks absolute database path.
    3. Searches uploads folder.
    4. Matches title words with filename words.
    5. Handles filenames such as:
       BCS302_...3Notes.pdf
    """

    # --------------------------------------------------------
    # STEP 1: Database path
    # --------------------------------------------------------

    if file_path:

        possible_paths = [
            file_path,
            os.path.abspath(file_path)
        ]

        for path in possible_paths:

            if os.path.isfile(path):

                return os.path.abspath(path)

    # --------------------------------------------------------
    # STEP 2: Find uploads directory
    # --------------------------------------------------------

    possible_upload_folders = [
        "uploads",
        os.path.join(os.getcwd(), "uploads"),
        os.path.join(
            os.path.dirname(
                os.path.abspath(__file__)
            ),
            "uploads"
        )
    ]

    uploads_folder = None

    for folder in possible_upload_folders:

        if os.path.isdir(folder):

            uploads_folder = folder
            break

    if not uploads_folder:
        return None

    # --------------------------------------------------------
    # STEP 3: Collect all files
    # --------------------------------------------------------

    all_files = []

    for root, directories, files in os.walk(
        uploads_folder
    ):

        for filename in files:

            full_path = os.path.join(
                root,
                filename
            )

            if os.path.isfile(full_path):

                all_files.append(
                    os.path.abspath(full_path)
                )

    if not all_files:
        return None

    # --------------------------------------------------------
    # STEP 4: Exact normalized title match
    # --------------------------------------------------------

    title_normalized = normalize_text(
        material_title
    )

    for path in all_files:

        filename_without_extension = os.path.splitext(
            os.path.basename(path)
        )[0]

        filename_normalized = normalize_text(
            filename_without_extension
        )

        if (
            title_normalized
            and title_normalized in filename_normalized
        ):

            return path

        if (
            filename_normalized
            and filename_normalized in title_normalized
        ):

            return path

    # --------------------------------------------------------
    # STEP 5: Word matching
    # --------------------------------------------------------

    title_words = get_words(
        material_title
    )

    best_file = None
    best_score = 0

    for path in all_files:

        filename = os.path.splitext(
            os.path.basename(path)
        )[0]

        filename_words = get_words(
            filename
        )

        score = 0

        for word in title_words:

            if len(word) < 2:
                continue

            for filename_word in filename_words:

                if (
                    word in filename_word
                    or filename_word in word
                ):

                    score += 1
                    break

        if score > best_score:

            best_score = score
            best_file = path

    # Require at least one meaningful matching word
    if best_file and best_score >= 1:

        return best_file

    return None


# ============================================================
# SAMPLE DATA
# ============================================================

def create_sample_courses():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT COUNT(*) FROM courses"
    )

    count = cursor.fetchone()[0]

    if count == 0:

        courses = [

            (
                "Python Programming",
                "Learn Python programming from basics to advanced concepts.",
                "Capacity Connect Trainer",
                "6 Weeks",
                "Python, Programming, Problem Solving"
            ),

            (
                "Database Management",
                "Learn database concepts, SQL and database design.",
                "Capacity Connect Trainer",
                "5 Weeks",
                "SQL, DBMS, Database Design"
            ),

            (
                "Web Development",
                "Learn HTML, CSS, JavaScript and web development basics.",
                "Capacity Connect Trainer",
                "6 Weeks",
                "HTML, CSS, JavaScript"
            )
        ]

        cursor.executemany(
            """
            INSERT INTO courses
            (
                title,
                description,
                trainer,
                duration,
                skills
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            courses
        )

        connection.commit()

    connection.close()


def create_sample_materials():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT id
        FROM courses
        WHERE title = 'Python Programming'
        LIMIT 1
        """
    )

    course = cursor.fetchone()

    if not course:

        connection.close()
        return

    course_id = course[0]

    cursor.execute(
        """
        SELECT COUNT(*)
        FROM study_materials
        WHERE course_id = ?
        """,
        (course_id,)
    )

    count = cursor.fetchone()[0]

    if count == 0:

        materials = [

            (
                course_id,
                "Python Basics Notes",
                "PDF",
                "Introduction to Python programming.",
                ""
            ),

            (
                course_id,
                "Python Programming Video",
                "Recorded Lecture",
                "Video lecture covering Python basics.",
                ""
            ),

            (
                course_id,
                "Python Practice Questions",
                "Practice",
                "Practice questions for Python programming.",
                ""
            )
        ]

        cursor.executemany(
            """
            INSERT INTO study_materials
            (
                course_id,
                title,
                material_type,
                description,
                file_path
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            materials
        )

        connection.commit()

    connection.close()


def create_sample_assessments():

    connection = get_connection()
    cursor = connection.cursor()

    # ========================================================
    # PYTHON
    # ========================================================

    cursor.execute(
        """
        SELECT id
        FROM courses
        WHERE title = 'Python Programming'
        LIMIT 1
        """
    )

    python_course = cursor.fetchone()

    if python_course:

        python_course_id = python_course[0]

        cursor.execute(
            """
            SELECT id
            FROM assessments
            WHERE course_id = ?
            """,
            (python_course_id,)
        )

        existing = cursor.fetchone()

        if not existing:

            cursor.execute(
                """
                INSERT INTO assessments
                (
                    course_id,
                    title,
                    description
                )
                VALUES (?, ?, ?)
                """,
                (
                    python_course_id,
                    "Python Programming Assessment",
                    "Test your basic understanding of Python programming."
                )
            )

            assessment_id = cursor.lastrowid

            questions = [

                (
                    assessment_id,
                    "Which keyword is used to define a function in Python?",
                    "function",
                    "def",
                    "fun",
                    "define",
                    "B"
                ),

                (
                    assessment_id,
                    "Which data type is used to store True or False?",
                    "String",
                    "Integer",
                    "Boolean",
                    "Float",
                    "C"
                ),

                (
                    assessment_id,
                    "Which symbol is used for comments in Python?",
                    "//",
                    "#",
                    "/*",
                    "--",
                    "B"
                ),

                (
                    assessment_id,
                    "Which function is used to display output?",
                    "input()",
                    "display()",
                    "print()",
                    "show()",
                    "C"
                ),

                (
                    assessment_id,
                    "Which of the following is a Python collection?",
                    "List",
                    "Loop",
                    "Function",
                    "Operator",
                    "A"
                )
            ]

            cursor.executemany(
                """
                INSERT INTO questions
                (
                    assessment_id,
                    question,
                    option_a,
                    option_b,
                    option_c,
                    option_d,
                    correct_option
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                questions
            )

    # ========================================================
    # JAVA
    # ========================================================

    cursor.execute(
        """
        SELECT id
        FROM courses
        WHERE title = 'Java Programming'
        LIMIT 1
        """
    )

    java_course = cursor.fetchone()

    if java_course:

        java_course_id = java_course[0]

        cursor.execute(
            """
            SELECT id
            FROM assessments
            WHERE course_id = ?
            """,
            (java_course_id,)
        )

        existing = cursor.fetchone()

        if not existing:

            cursor.execute(
                """
                INSERT INTO assessments
                (
                    course_id,
                    title,
                    description
                )
                VALUES (?, ?, ?)
                """,
                (
                    java_course_id,
                    "Java Programming Assessment",
                    "Test your basic understanding of Java programming."
                )
            )

            assessment_id = cursor.lastrowid

            questions = [

                (
                    assessment_id,
                    "Which keyword is used to create a class in Java?",
                    "class",
                    "Class",
                    "create",
                    "newclass",
                    "A"
                ),

                (
                    assessment_id,
                    "Which method is the starting point of a Java program?",
                    "start()",
                    "main()",
                    "run()",
                    "begin()",
                    "B"
                ),

                (
                    assessment_id,
                    "Which keyword is used to create an object?",
                    "object",
                    "create",
                    "new",
                    "instance",
                    "C"
                ),

                (
                    assessment_id,
                    "Which language is Java?",
                    "Programming language",
                    "Database",
                    "Operating system",
                    "Browser",
                    "A"
                ),

                (
                    assessment_id,
                    "Which symbol ends a Java statement?",
                    ".",
                    ":",
                    ";",
                    ",",
                    "C"
                )
            ]

            cursor.executemany(
                """
                INSERT INTO questions
                (
                    assessment_id,
                    question,
                    option_a,
                    option_b,
                    option_c,
                    option_d,
                    correct_option
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                questions
            )

    connection.commit()
    connection.close()


create_sample_courses()
create_sample_materials()
create_sample_assessments()


# ============================================================
# LOGIN PAGE
# ============================================================

if not st.session_state.logged_in:

    st.title(" Capacity Connect")

    st.write(
        "A Digital Capacity Building and Learning Management Portal"
    )

    st.divider()

    if admin_exists():
        login_tab, signup_tab = st.tabs([" Login", " Sign Up"])
        admin_setup_tab = None
    else:
        login_tab, signup_tab, admin_setup_tab = st.tabs(
            [" Login", " Sign Up", " Initial Admin Setup"]
        )

    # ========================================================
    # LOGIN
    # ========================================================

    with login_tab:

        st.subheader("Login")

        email = st.text_input(
            "Email",
            key="login_email"
        )

        password = st.text_input(
            "Password",
            type="password",
            key="login_password"
        )

        if st.button(
            "Login",
            use_container_width=True
        ):

            if not email or not password:

                st.error(
                    "Please enter email and password."
                )

            else:

                user = login_user(
                    email,
                    password
                )

                if user:

                    st.session_state.logged_in = True
                    st.session_state.user = user

                    st.success(
                        "Login successful!"
                    )

                    st.rerun()

                else:

                    st.error(
                        "Invalid email or password."
                    )

    # ========================================================
    # SIGN UP
    # ========================================================

    with signup_tab:

        st.subheader("Create Account")

        name = st.text_input(
            "Full Name",
            key="signup_name"
        )

        email = st.text_input(
            "Email",
            key="signup_email"
        )

        password = st.text_input(
            "Password",
            type="password",
            key="signup_password"
        )

        role = st.selectbox(
            "Role",
            [
                "Trainee",
                "Trainer"
            ]
        )

        if st.button(
            "Create Account",
            use_container_width=True
        ):

            if not name or not email or not password:

                st.error(
                    "Please fill all fields."
                )

            else:

                success = register_user(
                    name,
                    email,
                    password,
                    role
                )

                if success:

                    st.success(
                        "Account created successfully! "
                        "Please login."
                    )

                else:

                    st.error(
                        "An account with this email already exists."
                    )

    if admin_setup_tab is not None:
        with admin_setup_tab:
            st.subheader("Create Initial Admin Account")
            st.warning(
                "This setup is available only until the first Admin account is created. "
                "Do not share your private setup key."
            )
            admin_name = st.text_input("Admin Name", key="initial_admin_name")
            admin_email = st.text_input("Admin Email", key="initial_admin_email")
            admin_password = st.text_input(
                "Admin Password (minimum 8 characters)",
                type="password",
                key="initial_admin_password"
            )
            setup_key = st.text_input(
                "Private Admin Setup Key",
                type="password",
                key="initial_admin_setup_key"
            )
            if st.button("Create Admin Account", use_container_width=True):
                success, message = create_initial_admin(
                    admin_name, admin_email, admin_password, setup_key
                )
                if success:
                    st.success(message)
                else:
                    st.error(message)

    st.stop()


# ============================================================
# USER DETAILS
# ============================================================

user_id, name, email, role = st.session_state.user[:4]


# ============================================================
# SIDEBAR
# ============================================================

st.sidebar.title(" Capacity Connect")

st.sidebar.write(
    f" **{name}**"
)

st.sidebar.write(
    f"Role: **{role}**"
)

st.sidebar.divider()


if st.sidebar.button(
    " Logout",
    use_container_width=True
):

    st.session_state.logged_in = False
    st.session_state.user = None

    st.rerun()


# ============================================================
# TRAINEE
# ============================================================

if role == "Trainee":

    st.title(
        f"Welcome, {name.upper()}! "
    )

    st.write(
        "You are logged in as a **Trainee**"
    )

    st.divider()

    menu = st.sidebar.radio(
        "Navigation",
        [
            " Dashboard",
            " My Profile",
            " Courses",
            " My Learning",
            " My Progress",
            " My Certificates",
            " Assessment"
        ]
    )

    # ========================================================
    # DASHBOARD
    # ========================================================

    if menu == " Dashboard":

        st.header(
            "Trainee Dashboard"
        )

        enrolled_courses = get_enrolled_courses(
            user_id
        )

        completed_count = 0
        certificate_count = 0

        for course in enrolled_courses:

            assessment = get_assessment_for_course(
                course[0]
            )

            if assessment:

                result = get_result(
                    user_id,
                    assessment[0]
                )

                if result:

                    score = result[0]
                    total = result[1]

                    percentage = (
                        score / total * 100
                        if total
                        else 0
                    )

                    if percentage >= 50:

                        completed_count += 1

                        if get_certificate(
                            user_id,
                            course[0]
                        ):

                            certificate_count += 1

        col1, col2, col3 = st.columns(3)

        with col1:

            st.metric(
                "My Courses",
                len(enrolled_courses)
            )

        with col2:

            st.metric(
                "Completed",
                completed_count
            )

        with col3:

            st.metric(
                "Certificates",
                certificate_count
            )

        st.divider()

        st.subheader(
            " Learning Journey"
        )

        st.write(
            "Complete your profile, enroll in courses, "
            "study learning materials, attend assessments "
            "and earn certificates."
        )

    # ========================================================
    # PROFILE
    # ========================================================

    elif menu == " My Profile":

        st.header(
            " My Profile"
        )

        profile = get_profile(
            user_id
        )

        if profile:

            qualification_value = profile[0] or ""
            skills_value = profile[1] or ""
            experience_value = profile[2] or ""
            interests_value = profile[3] or ""

        else:

            qualification_value = ""
            skills_value = ""
            experience_value = ""
            interests_value = ""

        qualification = st.text_input(
            "Qualification",
            value=qualification_value
        )

        skills = st.text_input(
            "Skills",
            value=skills_value,
            placeholder="Example: Python, C, C++, SQL, HTML, CSS"
        )

        experience = st.text_area(
            "Experience",
            value=experience_value
        )

        interests = st.text_area(
            "Interests",
            value=interests_value
        )

        if st.button(
            " Save Profile"
        ):

            save_profile(
                user_id,
                qualification,
                skills,
                experience,
                interests
            )

            st.success(
                "Profile saved successfully!"
            )

    # ========================================================
    # COURSES
    # ========================================================

    elif menu == " Courses":

        st.header(
            " Available Courses"
        )

        courses = get_courses()

        for course in courses:

            course_id = course[0]

            with st.container(
                border=True
            ):

                st.subheader(
                    f" {course[1]}"
                )

                st.write(
                    course[2]
                )

                st.write(
                    f" **Trainer:** {course[3]}"
                )

                st.write(
                    f" **Duration:** {course[4]}"
                )

                st.write(
                    f" **Skills:** {course[5]}"
                )

                if is_enrolled(
                    user_id,
                    course_id
                ):

                    st.success(
                        " You are already enrolled"
                    )

                else:

                    if st.button(
                        " Enroll",
                        key=f"enroll_{course_id}"
                    ):

                        if enroll_user(
                            user_id,
                            course_id
                        ):

                            st.success(
                                "Course enrolled successfully!"
                            )

                            st.rerun()

    # ========================================================
    # MY LEARNING
    # ========================================================

    elif menu == " My Learning":

        st.header(
            " My Learning"
        )

        st.write(
            "Access your enrolled courses, study materials and assessments."
        )

        enrolled_courses = get_enrolled_courses(
            user_id
        )

        if not enrolled_courses:

            st.info(
                "You have not enrolled in any courses yet."
            )

        for course in enrolled_courses:

            course_id = course[0]

            st.divider()

            st.subheader(course[1])
            confirm_remove = st.checkbox(
                f"Confirm removing {course[1]} from My Learning",
                key=f"confirm_unenroll_{course_id}"
            )
            if st.button("Remove from My Learning", key=f"unenroll_{course_id}", disabled=not confirm_remove):
                if unenroll_user(user_id, course_id):
                    st.success("Course removed from your active learning list. Your history is retained.")
                    st.rerun()

            st.write(
                course[2]
            )

            st.write(
                f" Trainer: {course[3]}"
            )

            st.write(
                f" Duration: {course[4]}"
            )

            # ------------------------------------------------
            # MATERIALS
            # ------------------------------------------------

            st.subheader(
                " Study Materials"
            )

            materials = get_course_materials(
                course_id
            )

            if not materials:

                st.info(
                    "No study materials available yet."
                )

            for material in materials:

                material_id = material[0]
                material_title = material[1]
                material_type = material[2]
                material_description = material[3]
                database_file_path = material[4]

                with st.container(
                    border=True
                ):

                    st.markdown(
                        f"####  {material_title}"
                    )

                    st.write(
                        f" **Type:** {material_type}"
                    )

                    if material_description:

                        st.write(
                            material_description
                        )

                    # ========================================
                    # FIND REAL FILE
                    # ========================================

                    actual_file = find_material_file(
                        database_file_path,
                        material_title
                    )

                    if actual_file:

                        try:

                            with open(
                                actual_file,
                                "rb"
                            ) as uploaded_file:

                                file_data = uploaded_file.read()

                            download_name = os.path.basename(
                                actual_file
                            )

                            st.success(
                                f" File available: {download_name}"
                            )

                            st.download_button(
                                label=" Download Material",
                                data=file_data,
                                file_name=download_name,
                                mime="application/pdf"
                                if download_name.lower().endswith(".pdf")
                                else "application/octet-stream",
                                key=f"download_{material_id}"
                            )

                        except Exception as error:

                            st.error(
                                f"Could not open the file: {error}"
                            )

                    else:

                        st.warning(
                            " The material is listed, but the uploaded file could not be found in the uploads folder."
                        )

            # ------------------------------------------------
            # ASSESSMENT
            # ------------------------------------------------

            st.subheader(
                " Assessment"
            )

            assessment = get_assessment_for_course(
                course_id
            )

            if assessment:

                st.write(
                    f"**{assessment[1]}**"
                )

                result = get_result(
                    user_id,
                    assessment[0]
                )

                if result:

                    score = result[0]
                    total = result[1]

                    percentage = round(
                        score / total * 100
                    )

                    st.write(
                        f" Score: **{score}/{total}**"
                    )

                    st.write(
                        f" Percentage: **{percentage}%**"
                    )

                    if percentage >= 50:

                        st.success(
                            " Assessment Passed"
                        )

                    else:

                        st.warning(
                            " Assessment needs improvement"
                        )

                else:

                    st.info(
                        " Assessment is available. "
                        "Go to Assessment."
                    )

    # ========================================================
    # PROGRESS
    # ========================================================

    elif menu == " My Progress":

        st.header(
            " My Progress"
        )

        enrolled_courses = get_enrolled_courses(
            user_id
        )

        for course in enrolled_courses:

            st.subheader(
                f" {course[1]}"
            )

            assessment = get_assessment_for_course(
                course[0]
            )

            if assessment:

                result = get_result(
                    user_id,
                    assessment[0]
                )

                if result:

                    score = result[0]
                    total = result[1]

                    percentage = round(
                        score / total * 100
                    )

                    st.progress(
                        percentage / 100
                    )

                    st.write(
                        f"Score: **{score}/{total}**"
                    )

                    st.write(
                        f"Progress: **{percentage}%**"
                    )

                    if percentage >= 50:

                        st.success(
                            "Course completed successfully!"
                        )

                    else:

                        st.warning(
                            "Continue learning and improve your score."
                        )

                else:

                    st.info(
                        "Assessment not completed yet."
                    )

    # ========================================================
    # CERTIFICATES
    # ========================================================

    elif menu == " My Certificates":

        st.header(
            " My Certificates"
        )

        st.write(
            "View and download certificates for successfully completed courses."
        )

        enrolled_courses = get_enrolled_courses(
            user_id
        )

        certificate_found = False

        for course in enrolled_courses:

            course_id = course[0]
            course_name = course[1]

            assessment = get_assessment_for_course(
                course_id
            )

            if not assessment:
                continue

            result = get_result(
                user_id,
                assessment[0]
            )

            if not result:
                continue

            score = result[0]
            total = result[1]

            percentage = round(
                score / total * 100
            )

            st.divider()

            st.subheader(
                f" {course_name}"
            )

            st.write(
                f" Assessment: **{assessment[1]}**"
            )

            st.write(
                f" Score: **{score} / {total}**"
            )

            st.write(
                f" Percentage: **{percentage}%**"
            )

            if percentage >= 50:

                certificate_found = True

                st.success(
                    " You have successfully completed this course!"
                )

                certificate = create_certificate(
                    user_id,
                    course_id
                )

                certificate_id = certificate[0]
                certificate_number = certificate[1]
                issued_at = certificate[2]

                st.success(
                    " Certificate generated successfully!"
                )

                st.write(
                    f"**Certificate Number:** {certificate_number}"
                )

                st.write(
                    f"**Issued:** {issued_at}"
                )

                pdf_data = generate_certificate_pdf(
                    name,
                    course_name,
                    certificate_number,
                    issued_at
                )

                safe_name = (
                    course_name
                    .replace(" ", "_")
                    .replace("/", "_")
                )

                st.download_button(
                    label=" Download Certificate PDF",
                    data=pdf_data,
                    file_name=f"{safe_name}_Certificate.pdf",
                    mime="application/pdf",
                    key=f"certificate_{certificate_id}"
                )

            else:

                st.warning(
                    " Complete the course successfully "
                    "to receive a certificate."
                )

        if not certificate_found:

            st.info(
                "No certificates available yet."
            )

    # ========================================================
    # ASSESSMENT
    # ========================================================

    elif menu == " Assessment":

        st.header(
            " Assessment"
        )

        enrolled_courses = get_enrolled_courses(
            user_id
        )

        if not enrolled_courses:

            st.info(
                "Enroll in a course first."
            )

        else:

            course_options = {
                course[1]: course[0]
                for course in enrolled_courses
            }

            selected_course_name = st.selectbox(
                "Select Course",
                list(course_options.keys())
            )

            selected_course_id = course_options[
                selected_course_name
            ]

            assessment = get_assessment_for_course(
                selected_course_id
            )

            if not assessment:

                st.info(
                    "No assessment available for this course."
                )

            else:

                assessment_id = assessment[0]

                st.subheader(
                    f" {assessment[1]}"
                )

                st.write(
                    assessment[2]
                )

                questions = get_questions(
                    assessment_id
                )

                previous_result = get_result(
                    user_id,
                    assessment_id
                )

                if previous_result:

                    score = previous_result[0]
                    total = previous_result[1]

                    percentage = round(
                        score / total * 100
                    )

                    st.success(
                        " Assessment Submitted Successfully!"
                    )

                    st.write(
                        f" Your Score: **{score} / {total}**"
                    )

                    st.write(
                        f" Percentage: **{percentage}%**"
                    )

                    if percentage >= 50:

                        st.success(
                            " Passed"
                        )

                    else:

                        st.error(
                            " Not Passed"
                        )

                    st.info(
                        "Your result is already saved."
                    )

                else:

                    answers = {}

                    for index, question in enumerate(
                        questions
                    ):

                        question_id = question[0]

                        options = [
                            f"A. {question[2]}",
                            f"B. {question[3]}",
                            f"C. {question[4]}",
                            f"D. {question[5]}"
                        ]

                        answer = st.radio(
                            f"{index + 1}. {question[1]}",
                            options,
                            key=f"question_{question_id}"
                        )

                        answers[
                            question_id
                        ] = answer[0]

                    if st.button(
                        " Submit Assessment",
                        use_container_width=True
                    ):

                        score = 0

                        for question in questions:

                            question_id = question[0]

                            if (
                                answers.get(
                                    question_id
                                )
                                == question[6]
                            ):

                                score += 1

                        total_questions = len(
                            questions
                        )

                        save_result(
                            user_id,
                            assessment_id,
                            score,
                            total_questions
                        )

                        percentage = round(
                            score / total_questions * 100
                        )

                        if percentage >= 50:

                            st.success(
                                " Assessment Submitted Successfully!"
                            )

                            st.success(
                                f" Passed — Score: {score}/{total_questions} ({percentage}%)"
                            )

                        else:

                            st.warning(
                                f"Assessment submitted — Score: {score}/{total_questions} ({percentage}%)"
                            )

                        st.rerun()


# ============================================================
# TRAINER
# ============================================================

elif role == "Trainer":

    st.title(
        f"Welcome, {name.upper()}! "
    )

    st.write(
        "You are logged in as a **Trainer**."
    )

    st.info(
        "Use the Trainer Dashboard from the Pages section "
        "to create courses, upload materials and track trainee performance."
    )


# ============================================================
# ADMIN
# ============================================================

elif role == "Admin":

    st.title(
        f"Welcome, {name.upper()}! "
    )

    st.write(
        "You are logged in as an **Admin**."
    )

    st.info(
        "Use the Admin Dashboard from the Pages section "
        "to manage users, courses, assessments and analytics."
    )