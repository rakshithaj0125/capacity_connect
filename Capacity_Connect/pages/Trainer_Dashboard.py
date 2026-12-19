
import os
import uuid
import sqlite3
import streamlit as st
import pandas as pd

from ui import apply_theme
from database import get_connection, delete_course


# =====================================================
# PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="Trainer Dashboard | Capacity Connect",
    layout="wide"
)

apply_theme()

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# =====================================================
# LOGIN VERIFICATION
# =====================================================

if not st.session_state.get("logged_in", False):
    st.warning("Please login to access the Trainer Dashboard.")
    st.stop()

user_id, name, email, role = st.session_state.user[:4]

if str(role).lower() != "trainer":
    st.error("This page is available only for trainers.")
    st.stop()


# =====================================================
# DATABASE SETUP AND MIGRATION
# =====================================================

def setup_database():

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("PRAGMA table_info(courses)")
        columns = [row[1] for row in cursor.fetchall()]

        if "trainer_id" not in columns:
            cursor.execute(
                "ALTER TABLE courses ADD COLUMN trainer_id INTEGER"
            )

        cursor.execute("PRAGMA table_info(study_materials)")
        columns = [row[1] for row in cursor.fetchall()]

        if "trainer_id" not in columns:
            cursor.execute(
                "ALTER TABLE study_materials ADD COLUMN trainer_id INTEGER"
            )

        cursor.execute("PRAGMA table_info(enrollments)")
        columns = [row[1] for row in cursor.fetchall()]

        if "status" not in columns:
            cursor.execute("""
                ALTER TABLE enrollments
                ADD COLUMN status TEXT NOT NULL DEFAULT 'active'
            """)

        cursor.execute("""
            UPDATE courses
            SET trainer_id = ?
            WHERE trainer_id IS NULL
            AND LOWER(TRIM(trainer)) = LOWER(TRIM(?))
        """, (user_id, name))

        cursor.execute("""
            UPDATE study_materials
            SET trainer_id = (
                SELECT trainer_id
                FROM courses
                WHERE courses.id = study_materials.course_id
            )
            WHERE trainer_id IS NULL
        """)

        connection.commit()

    finally:
        connection.close()


setup_database()


# =====================================================
# DATABASE FUNCTIONS
# =====================================================

def get_courses():

    connection = get_connection()

    result = connection.execute("""
        SELECT id, title, description, duration, skills
        FROM courses
        WHERE trainer_id = ?
        ORDER BY id DESC
    """, (user_id,)).fetchall()

    connection.close()
    return result


def get_statistics():

    connection = get_connection()

    courses = connection.execute("""
        SELECT COUNT(*)
        FROM courses
        WHERE trainer_id = ?
    """, (user_id,)).fetchone()[0]

    materials = connection.execute("""
        SELECT COUNT(*)
        FROM study_materials
        WHERE trainer_id = ?
    """, (user_id,)).fetchone()[0]

    videos = connection.execute("""
        SELECT COUNT(*)
        FROM study_materials sm
        JOIN courses c ON sm.course_id = c.id
        WHERE c.trainer_id = ?
        AND LOWER(sm.material_type) LIKE '%video%'
    """, (user_id,)).fetchone()[0]

    trainees = connection.execute("""
        SELECT COUNT(DISTINCT e.user_id)
        FROM enrollments e
        JOIN courses c ON e.course_id = c.id
        WHERE c.trainer_id = ?
        AND LOWER(e.status) = 'active'
    """, (user_id,)).fetchone()[0]

    connection.close()

    return courses, materials, videos, trainees


def get_trainees(course_id):

    connection = get_connection()

    result = connection.execute("""
        SELECT u.name, u.email, e.enrolled_at, e.status
        FROM enrollments e
        JOIN users u ON e.user_id = u.id
        JOIN courses c ON e.course_id = c.id
        WHERE e.course_id = ?
        AND c.trainer_id = ?
        ORDER BY e.enrolled_at DESC
    """, (course_id, user_id)).fetchall()

    connection.close()
    return result


def get_materials(course_id):

    connection = get_connection()

    result = connection.execute("""
        SELECT id, title, material_type, description, file_path
        FROM study_materials
        WHERE course_id = ?
        AND trainer_id = ?
        ORDER BY id DESC
    """, (course_id, user_id)).fetchall()

    connection.close()
    return result


def delete_material(material_id):

    connection = get_connection()

    try:

        record = connection.execute("""
            SELECT file_path
            FROM study_materials
            WHERE id = ? AND trainer_id = ?
        """, (material_id, user_id)).fetchone()

        if not record:
            return False

        file_path = record[0]

        connection.execute("""
            DELETE FROM study_materials
            WHERE id = ? AND trainer_id = ?
        """, (material_id, user_id))

        connection.commit()

        if file_path and os.path.isfile(file_path):

            absolute_path = os.path.abspath(file_path)
            upload_root = os.path.abspath(UPLOAD_FOLDER)

            if os.path.commonpath(
                [absolute_path, upload_root]
            ) == upload_root:

                os.remove(absolute_path)

        return True

    finally:
        connection.close()


# =====================================================
# HEADER
# =====================================================

st.title("Trainer Dashboard")

st.write(
    f"Welcome, **{name}**! Manage your courses, "
    "learning materials and trainee performance."
)

st.divider()


# =====================================================
# DASHBOARD STATISTICS
# =====================================================

st.subheader("Dashboard Overview")

course_count, material_count, video_count, trainee_count = (
    get_statistics()
)

col1, col2, col3, col4 = st.columns(4)

col1.metric("My Courses", course_count)
col2.metric("Learning Materials", material_count)
col3.metric("Uploaded Videos", video_count)
col4.metric("Enrolled Trainees", trainee_count)

st.divider()


# =====================================================
# DASHBOARD NAVIGATION
# =====================================================

tab1, tab2, tab3, tab4 = st.tabs([
    "Course Management",
    "Learning Resources",
    "Trainee Management",
    "Performance Analytics"
])


# =====================================================
# TAB 1 - COURSE MANAGEMENT
# =====================================================

with tab1:

    st.subheader("Create New Course")

    with st.form("create_course_form"):

        title = st.text_input("Course Title")

        description = st.text_area("Course Description")

        duration = st.text_input(
            "Course Duration",
            placeholder="Example: 6 Weeks"
        )

        skills = st.text_input(
            "Required Skills",
            placeholder="Python, SQL, Programming"
        )

        confirm = st.checkbox(
            "I confirm that the course details are correct."
        )

        submitted = st.form_submit_button("Create Course")

        if submitted:

            if not all([
                title.strip(),
                description.strip(),
                duration.strip(),
                skills.strip()
            ]):

                st.error("Please complete all fields.")

            elif not confirm:

                st.warning("Please confirm the course details.")

            else:

                connection = get_connection()

                existing = connection.execute("""
                    SELECT id FROM courses
                    WHERE LOWER(title) = LOWER(?)
                    AND trainer_id = ?
                """, (title.strip(), user_id)).fetchone()

                if existing:

                    st.error("This course already exists.")

                else:

                    connection.execute("""
                        INSERT INTO courses
                        (
                            title,
                            description,
                            trainer,
                            duration,
                            skills,
                            trainer_id
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        title.strip(),
                        description.strip(),
                        name,
                        duration.strip(),
                        skills.strip(),
                        user_id
                    ))

                    connection.commit()

                    st.success("Course created successfully!")
                    connection.close()
                    st.rerun()

                connection.close()

    st.divider()

    st.subheader("My Courses")

    courses = get_courses()

    if not courses:

        st.info("You have not created any courses yet.")

    for course in courses:

        course_id, title, description, duration, skills = course

        with st.container(border=True):

            st.markdown(f"### {title}")
            st.write(description)

            st.write(f"**Duration:** {duration}")
            st.write(f"**Required Skills:** {skills}")

            with st.expander("Edit Course"):

                with st.form(f"edit_{course_id}"):

                    new_title = st.text_input(
                        "Course Title",
                        value=title
                    )

                    new_description = st.text_area(
                        "Description",
                        value=description or ""
                    )

                    new_duration = st.text_input(
                        "Duration",
                        value=duration or ""
                    )

                    new_skills = st.text_input(
                        "Required Skills",
                        value=skills or ""
                    )

                    update = st.form_submit_button("Save Changes")

                    if update:

                        if not all([
                            new_title.strip(),
                            new_description.strip(),
                            new_duration.strip(),
                            new_skills.strip()
                        ]):

                            st.error("Complete all fields.")

                        else:

                            connection = get_connection()

                            connection.execute("""
                                UPDATE courses
                                SET title = ?,
                                    description = ?,
                                    duration = ?,
                                    skills = ?
                                WHERE id = ?
                                AND trainer_id = ?
                            """, (
                                new_title.strip(),
                                new_description.strip(),
                                new_duration.strip(),
                                new_skills.strip(),
                                course_id,
                                user_id
                            ))

                            connection.commit()
                            connection.close()

                            st.success("Course updated successfully!")
                            st.rerun()

            with st.expander("Delete Course"):

                st.warning(
                    "This permanently deletes the course and its "
                    "related enrollments, assessments and records."
                )

                confirm_delete = st.checkbox(
                    "Confirm course deletion",
                    key=f"confirm_delete_{course_id}"
                )

                if st.button(
                    "Delete Course",
                    key=f"delete_{course_id}",
                    disabled=not confirm_delete
                ):

                    connection = get_connection()

                    owned = connection.execute("""
                        SELECT id FROM courses
                        WHERE id = ? AND trainer_id = ?
                    """, (course_id, user_id)).fetchone()

                    connection.close()

                    if owned:

                        try:

                            if delete_course(course_id):

                                st.success(
                                    "Course deleted successfully!"
                                )
                                st.rerun()

                        except Exception as error:

                            st.error(str(error))


# =====================================================
# TAB 2 - LEARNING RESOURCES
# =====================================================

with tab2:

    st.subheader("Upload Learning Resources")

    courses = get_courses()

    if not courses:

        st.info("Create a course before uploading resources.")

    else:

        course_options = {
            f"{course[1]} (ID: {course[0]})": course[0]
            for course in courses
        }

        selected_label = st.selectbox(
            "Select Course",
            list(course_options.keys())
        )

        selected_course_id = course_options[selected_label]

        uploaded_file = st.file_uploader(
            "Upload Video, PDF, PPT, Document or Image",
            type=[
                "pdf", "txt", "docx", "doc",
                "pptx", "ppt", "png", "jpg", "jpeg",
                "mp4", "mov", "webm", "m4v"
            ],
            key="resource_file"
        )

        material_title = st.text_input("Material Title")

        material_description = st.text_area(
            "Material Description"
        )

        if st.button("Upload Resource", type="primary"):

            if uploaded_file is None:

                st.error("Please select a file.")

            elif not material_title.strip():

                st.error("Enter the material title.")

            else:

                extension = os.path.splitext(
                    uploaded_file.name
                )[1].lower()

                filename = f"{uuid.uuid4().hex}{extension}"

                file_path = os.path.join(
                    UPLOAD_FOLDER,
                    filename
                )

                try:

                    with open(file_path, "wb") as file:
                        file.write(uploaded_file.getbuffer())

                    connection = get_connection()

                    connection.execute("""
                        INSERT INTO study_materials
                        (
                            course_id,
                            title,
                            material_type,
                            description,
                            file_path,
                            trainer_id
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        selected_course_id,
                        material_title.strip(),
                        uploaded_file.type or extension,
                        material_description.strip(),
                        file_path,
                        user_id
                    ))

                    connection.commit()
                    connection.close()

                    st.success("Resource uploaded successfully!")
                    st.rerun()

                except Exception as error:

                    if os.path.exists(file_path):
                        os.remove(file_path)

                    st.error(f"Upload failed: {error}")

    st.divider()

    st.subheader("Uploaded Resources")

    for course in get_courses():

        course_id = course[0]
        course_title = course[1]

        with st.expander(course_title):

            materials = get_materials(course_id)

            if not materials:

                st.info("No resources uploaded.")

            for material in materials:

                material_id, title, file_type, desc, file_path = material

                st.markdown(f"**{title}**")
                st.caption(f"File type: {file_type}")

                if desc:
                    st.write(desc)

                if file_path and os.path.isfile(file_path):

                    extension = os.path.splitext(
                        file_path
                    )[1].lower()

                    try:

                        with open(file_path, "rb") as file:
                            file_data = file.read()

                        if extension in [
                            ".mp4", ".mov", ".webm", ".m4v"
                        ]:

                            st.video(file_data)

                        elif extension in [
                            ".png", ".jpg", ".jpeg"
                        ]:

                            st.image(file_data)

                        st.download_button(
                            "Download Resource",
                            data=file_data,
                            file_name=os.path.basename(file_path),
                            key=f"download_{material_id}"
                        )

                    except OSError:

                        st.error("Unable to read uploaded file.")

                else:

                    st.warning("Uploaded file is missing.")

                confirm_material = st.checkbox(
                    "Confirm material deletion",
                    key=f"confirm_material_{material_id}"
                )

                if st.button(
                    "Delete Material",
                    key=f"delete_material_{material_id}",
                    disabled=not confirm_material
                ):

                    try:

                        if delete_material(material_id):

                            st.success(
                                "Material deleted successfully!"
                            )
                            st.rerun()

                    except Exception as error:

                        st.error(str(error))

                st.divider()


# =====================================================
# TAB 3 - TRAINEE MANAGEMENT
# =====================================================

with tab3:

    st.subheader("Trainee Management")

    courses = get_courses()

    if not courses:

        st.info("No courses available.")

    else:

        course_options = {
            f"{course[1]} (ID: {course[0]})": course[0]
            for course in courses
        }

        selected_label = st.selectbox(
            "Select Course",
            list(course_options.keys()),
            key="trainee_course"
        )

        selected_course_id = course_options[selected_label]

        trainees = get_trainees(selected_course_id)

        if not trainees:

            st.info("No trainees enrolled in this course.")

        else:

            trainee_data = []

            for trainee in trainees:

                trainee_data.append({
                    "Trainee Name": trainee[0],
                    "Email": trainee[1],
                    "Enrollment Date": trainee[2],
                    "Status": trainee[3]
                })

            df_trainees = pd.DataFrame(trainee_data)

            st.metric("Total Enrollments", len(trainees))

            st.dataframe(
                df_trainees,
                use_container_width=True,
                hide_index=True
            )

            csv = df_trainees.to_csv(index=False).encode("utf-8")

            st.download_button(
                "Download Trainee List",
                data=csv,
                file_name="trainee_list.csv",
                mime="text/csv"
            )


# =====================================================
# TAB 4 - PERFORMANCE ANALYTICS
# =====================================================

with tab4:

    st.subheader("Performance Analytics")

    connection = get_connection()

    performance = connection.execute("""
        SELECT
            u.name,
            c.title,
            a.title,
            ar.score,
            ar.total_questions,
            ar.submitted_at
        FROM assessment_results ar
        JOIN users u ON ar.user_id = u.id
        JOIN assessments a ON ar.assessment_id = a.id
        JOIN courses c ON a.course_id = c.id
        WHERE c.trainer_id = ?
        ORDER BY ar.submitted_at DESC
    """, (user_id,)).fetchall()

    connection.close()

    if not performance:

        st.info("No assessment results available yet.")

    else:

        data = []

        for result in performance:

            trainee, course, assessment, score, total, submitted = result

            percentage = (
                round((score / total) * 100, 2)
                if total else 0
            )

            data.append({
                "Trainee": trainee,
                "Course": course,
                "Assessment": assessment,
                "Score": score,
                "Total Questions": total,
                "Percentage": percentage,
                "Submitted At": submitted
            })

        df = pd.DataFrame(data)

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Average Performance",
            f"{df['Percentage'].mean():.2f}%"
        )

        col2.metric(
            "Highest Performance",
            f"{df['Percentage'].max():.2f}%"
        )

        col3.metric(
            "Assessment Attempts",
            len(df)
        )

        st.divider()

        st.markdown("### Individual Assessment Results")

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        st.markdown("### Performance by Trainee")

        trainee_average = (
            df.groupby("Trainee")["Percentage"].mean()
        )

        st.bar_chart(trainee_average)

        st.markdown("### Performance by Course")

        course_average = (
            df.groupby("Course")["Percentage"].mean()
        )

        st.bar_chart(course_average)

        st.markdown("### Assessment Performance Trend")

        st.line_chart(
            df["Percentage"].reset_index(drop=True)
        )

        csv = df.to_csv(index=False).encode("utf-8")

        st.download_button(
            "Download Performance Report",
            data=csv,
            file_name="performance_report.csv",
            mime="text/csv"
        )


# =====================================================
# FOOTER
# =====================================================

st.divider()

st.caption(
    "Capacity Connect | Trainer Management Portal"
)

st.caption(
    "Manage courses, upload learning resources and "
    "monitor trainee performance."
)
