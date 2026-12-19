
import streamlit as st
import sqlite3
from ui import apply_theme

from competency import (
    get_trainee_skills,
    get_course_skills,
    calculate_competency
)


# ============================================================
# DATABASE
# ============================================================

DATABASE_NAME = "capacity_connect.db"


def get_connection():
    return sqlite3.connect(DATABASE_NAME)


# ============================================================
# GET ENROLLED COURSES
# ============================================================

def get_enrolled_courses(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            courses.id,
            courses.title,
            courses.description,
            courses.trainer,
            courses.duration,
            courses.skills
        FROM courses
        INNER JOIN enrollments
        ON courses.id = enrollments.course_id
        WHERE enrollments.user_id = ?
        ORDER BY courses.id
        """,
        (user_id,)
    )

    courses = cursor.fetchall()
    connection.close()

    return courses


# ============================================================
# GET ASSESSMENT RESULT
# ============================================================

def get_assessment_result(user_id, course_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            assessment_results.score,
            assessment_results.total_questions,
            assessment_results.submitted_at
        FROM assessment_results
        INNER JOIN assessments
        ON assessment_results.assessment_id = assessments.id
        WHERE assessment_results.user_id = ?
        AND assessments.course_id = ?
        ORDER BY assessment_results.id DESC
        LIMIT 1
        """,
        (user_id, course_id)
    )

    result = cursor.fetchone()
    connection.close()

    return result


# ============================================================
# GET LEARNING MATERIALS
# ============================================================

def get_learning_materials(course_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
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
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Skill Gap Analysis",
    layout="wide"
)

apply_theme()


# ============================================================
# LOGIN CHECK
# ============================================================

if "user" not in st.session_state or st.session_state.user is None:

    st.warning("Please login first.")
    st.stop()


# ============================================================
# USER DETAILS
# ============================================================

user_id, name, email, role = st.session_state.user[:4]


if role != "Trainee":

    st.error("This page is available only for trainees.")
    st.stop()


# ============================================================
# HEADER
# ============================================================

st.title("Skill Gap Analysis")

st.write(
    "Identify your missing skills and get personalized "
    "learning recommendations for all your enrolled courses."
)

st.divider()


# ============================================================
# CURRENT SKILLS
# ============================================================

trainee_skills = get_trainee_skills(user_id)

st.subheader("Your Current Skills")

if trainee_skills:

    st.success(
        " • ".join(skill.title() for skill in trainee_skills)
    )

else:

    st.warning(
        "No skills found in your profile. "
        "Please update your profile with your skills."
    )


st.divider()


# ============================================================
# GET ALL ENROLLED COURSES
# ============================================================

courses = get_enrolled_courses(user_id)

if not courses:

    st.info("You have not enrolled in any courses yet.")
    st.stop()


st.subheader("Your Course Competency Analysis")

st.caption(
    f"Automatically analyzing {len(courses)} enrolled course(s)."
)


# ============================================================
# ANALYZE EACH COURSE AUTOMATICALLY
# ============================================================

for course in courses:

    course_id = course[0]
    course_title = course[1]
    course_description = course[2]
    course_trainer = course[3]
    course_duration = course[4]

    st.divider()

    st.header(course_title)

    # --------------------------------------------------------
    # COURSE INFORMATION
    # --------------------------------------------------------

    st.subheader("Course Information")

    info_col1, info_col2 = st.columns(2)

    with info_col1:

        st.write("**Trainer**")
        st.write(course_trainer if course_trainer else "Not assigned")

    with info_col2:

        st.write("**Duration**")
        st.write(course_duration if course_duration else "Not specified")

    if course_description:

        st.write("**Description:**")
        st.write(course_description)

    # --------------------------------------------------------
    # REQUIRED SKILLS
    # --------------------------------------------------------

    required_skills = get_course_skills(course_id)

    st.subheader("Required Skills")

    if required_skills:

        st.info(
            " • ".join(skill.title() for skill in required_skills)
        )

    else:

        st.warning(
            "No required skills have been added to this course."
        )

    # --------------------------------------------------------
    # COMPETENCY CALCULATION
    # --------------------------------------------------------

    analysis = calculate_competency(
        trainee_skills,
        required_skills
    )

    matched_skills = analysis["matched"]
    missing_skills = analysis["missing"]
    competency_percentage = analysis["percentage"]

    st.subheader("Competency Analysis")

    metric1, metric2, metric3 = st.columns(3)

    with metric1:

        st.metric(
            "Competency Level",
            f"{competency_percentage}%"
        )

    with metric2:

        st.metric(
            "Matched Skills",
            len(matched_skills)
        )

    with metric3:

        st.metric(
            "Skill Gaps",
            len(missing_skills)
        )

    st.progress(
        max(0.0, min(1.0, competency_percentage / 100))
    )

    # --------------------------------------------------------
    # MATCHED SKILLS
    # --------------------------------------------------------

    st.subheader("Matched Skills")

    if matched_skills:

        st.success(
            ", ".join(skill.title() for skill in matched_skills)
        )

    else:

        st.warning(
            "No required skills currently match your profile."
        )

    # --------------------------------------------------------
    # IDENTIFIED SKILL GAPS
    # --------------------------------------------------------

    st.subheader("Identified Skill Gaps")

    if missing_skills:

        for skill in missing_skills:

            st.error(skill.title())

    else:

        st.success(
            "No major skill gaps identified for this course!"
        )

    # --------------------------------------------------------
    # ASSESSMENT PERFORMANCE
    # --------------------------------------------------------

    st.subheader("Assessment Performance")

    assessment_result = get_assessment_result(
        user_id,
        course_id
    )

    if assessment_result:

        score = assessment_result[0]
        total_questions = assessment_result[1]
        submitted_at = assessment_result[2]

        percentage = round(
            (score / total_questions) * 100
        ) if total_questions else 0

        col1, col2, col3 = st.columns(3)

        with col1:

            st.metric(
                "Score",
                f"{score}/{total_questions}"
            )

        with col2:

            st.metric(
                "Assessment Percentage",
                f"{percentage}%"
            )

        with col3:

            st.metric(
                "Status",
                "Passed" if percentage >= 50 else "Needs Improvement"
            )

        st.caption(f"Submitted: {submitted_at}")

        if percentage < 50:

            st.warning(
                "Your assessment score shows that you need "
                "additional practice in this course."
            )

        else:

            st.success(
                "Your assessment performance is satisfactory."
            )

    else:

        st.info(
            "You have not completed an assessment for this course yet."
        )

    # --------------------------------------------------------
    # PERSONALIZED LEARNING RECOMMENDATIONS
    # --------------------------------------------------------

    st.subheader("Personalized Learning Recommendations")

    if missing_skills:

        st.write(
            "Based on your identified skill gaps, "
            "focus on improving the following areas:"
        )

        for skill in missing_skills:

            st.info(f"Improve your knowledge of {skill.title()}")

        st.write("### Recommended Learning Materials")

        materials = get_learning_materials(course_id)

        if materials:

            for index, material in enumerate(materials):

                material_title = material[0]
                material_type = material[1]
                material_description = material[2]
                file_path = material[3]

                with st.container(border=True):

                    st.write(f"**{material_title}**")

                    if material_type:

                        st.caption(f"Type: {material_type}")

                    if material_description:

                        st.write(material_description)

                    if file_path:

                        try:

                            with open(file_path, "rb") as file:

                                file_data = file.read()

                            st.download_button(
                                label="Open / Download Material",
                                data=file_data,
                                file_name=file_path.replace("\\", "/").split("/")[-1],
                                key=f"gap_material_{course_id}_{index}"
                            )

                        except Exception:

                            st.caption(
                                "Material file is currently unavailable."
                            )

        else:

            st.info(
                "No learning materials are available yet. "
                "Please check the My Learning page."
            )

    else:

        st.success(
            "You have no identified skill gaps for this course."
        )

    # --------------------------------------------------------
    # TRAINER MATCHING
    # --------------------------------------------------------

    st.subheader("Trainer Matching")

    if course_trainer:

        st.info(f"Assigned Trainer: {course_trainer}")

        st.write(
            "Your assigned trainer can support you in improving "
            "the identified skill gaps."
        )

    else:

        st.warning(
            "No trainer has been assigned to this course yet."
        )

    # --------------------------------------------------------
    # COURSE SUMMARY
    # --------------------------------------------------------

    st.subheader("Course Skill Gap Summary")

    summary_col1, summary_col2 = st.columns(2)

    with summary_col1:

        st.write("**Current Skills**")

        if trainee_skills:

            for skill in trainee_skills:

                st.write(f"- {skill.title()}")

        else:

            st.write("No skills added.")

    with summary_col2:

        st.write("**Skills to Improve**")

        if missing_skills:

            for skill in missing_skills:

                st.write(f"- {skill.title()}")

        else:

            st.write("No skill gaps identified.")


# ============================================================
# FINAL SUMMARY
# ============================================================

st.divider()

st.success(
    "Capacity Connect has completed the competency analysis "
    "for all your enrolled courses and provided personalized "
    "learning guidance."
)
