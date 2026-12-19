import streamlit as st
import sqlite3
import pandas as pd
import altair as alt
from ui import apply_theme
from database import delete_course

st.set_page_config(
    page_title="Admin Dashboard",
    layout="wide"
)

apply_theme()

DATABASE_NAME = "capacity_connect.db"


# =========================================================
# DATABASE CONNECTION
# =========================================================

def get_connection():
    return sqlite3.connect(DATABASE_NAME)


# =========================================================
# LOGIN CHECK
# =========================================================

if "user" not in st.session_state or not st.session_state.user:
    st.error("Please login first.")
    st.stop()


user = st.session_state.user

user_id = user[0]
user_name = user[1]
user_email = user[2]
user_role = user[3]


# =========================================================
# ADMIN ACCESS CHECK
# =========================================================

if user_role != "Admin":
    st.error("Access denied. This page is only for Admin users.")
    st.stop()


# =========================================================
# HEADER
# =========================================================

st.title(" Admin Dashboard")

st.write(
    f"Welcome, **{user_name.upper()}** "
)

st.caption(
    "Monitor users, courses, enrollments and assessment performance."
)


# =========================================================
# DATABASE
# =========================================================

connection = get_connection()
cursor = connection.cursor()


# =========================================================
# SYSTEM COUNTS
# =========================================================

cursor.execute("SELECT COUNT(*) FROM users")
total_users = cursor.fetchone()[0]

cursor.execute(
    "SELECT COUNT(*) FROM users WHERE role = 'Trainee'"
)
total_trainees = cursor.fetchone()[0]

cursor.execute(
    "SELECT COUNT(*) FROM users WHERE role = 'Trainer'"
)
total_trainers = cursor.fetchone()[0]

cursor.execute("SELECT COUNT(*) FROM courses")
total_courses = cursor.fetchone()[0]

cursor.execute("SELECT COUNT(*) FROM enrollments")
total_enrollments = cursor.fetchone()[0]

cursor.execute("SELECT COUNT(*) FROM assessments")
total_assessments = cursor.fetchone()[0]

cursor.execute("SELECT COUNT(*) FROM assessment_results")
total_attempts = cursor.fetchone()[0]

cursor.execute("""
    SELECT AVG(
        CASE
            WHEN total_questions > 0
            THEN (CAST(score AS FLOAT) / total_questions) * 100
        END
    )
    FROM assessment_results
""")

average_performance = cursor.fetchone()[0]

if average_performance is None:
    average_performance = 0


# =========================================================
# SYSTEM OVERVIEW
# =========================================================

st.subheader(" System Overview")


col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        " Total Users",
        total_users
    )

with col2:
    st.metric(
        " Trainees",
        total_trainees
    )

with col3:
    st.metric(
        " Trainers",
        total_trainers
    )

with col4:
    st.metric(
        " Courses",
        total_courses
    )


col5, col6, col7, col8 = st.columns(4)

with col5:
    st.metric(
        " Assessments",
        total_assessments
    )

with col6:
    st.metric(
        " Enrollments",
        total_enrollments
    )

with col7:
    st.metric(
        " Attempts",
        total_attempts
    )

with col8:
    st.metric(
        " Avg Performance",
        f"{average_performance:.1f}%"
    )


# =========================================================
# USER MANAGEMENT
# =========================================================

st.divider()

st.subheader(" User Management")


cursor.execute("""
    SELECT
        id,
        name,
        email,
        role,
        created_at
    FROM users
    ORDER BY id
""")

users_data = cursor.fetchall()

users_df = pd.DataFrame(
    users_data,
    columns=[
        "ID",
        "Name",
        "Email",
        "Role",
        "Created At"
    ]
)


if not users_df.empty:

    with st.expander(
        "View User Details",
        expanded=True
    ):

        st.dataframe(
            users_df,
            use_container_width=True,
            height=220,
            hide_index=True
        )

else:

    st.info("No users found.")


# =========================================================
# COURSE MANAGEMENT
# =========================================================

st.subheader(" Course Management")


cursor.execute("""
    SELECT
        id,
        title,
        trainer,
        duration,
        skills
    FROM courses
    ORDER BY id
""")

courses_data = cursor.fetchall()

courses_df = pd.DataFrame(
    courses_data,
    columns=[
        "ID",
        "Course",
        "Trainer",
        "Duration",
        "Required Skills"
    ]
)


if not courses_df.empty:

    with st.expander(
        "View Course Details",
        expanded=True
    ):

        st.dataframe(
            courses_df,
            use_container_width=True,
            height=220,
            hide_index=True
        )

else:

    st.info("No courses found.")

if not courses_df.empty:
    st.markdown("#### Course administration")
    course_choices = {
        f"{row[1]} (ID: {row[0]})": int(row[0])
        for row in courses_data
    }
    selected_course_label = st.selectbox(
        "Select a course to delete",
        list(course_choices.keys()),
        key="admin_delete_course_select"
    )
    selected_course_id = course_choices[selected_course_label]
    confirm_admin_delete = st.checkbox(
        "I confirm that this course and its related records should be permanently deleted.",
        key="admin_confirm_course_delete"
    )
    if st.button(
        "Delete Selected Course",
        key="admin_delete_course_button",
        disabled=not confirm_admin_delete
    ):
        connection.close()
        if delete_course(selected_course_id):
            st.success("Course and related records deleted successfully.")
            st.rerun()
        else:
            st.error("The selected course could not be found.")


# =========================================================
# ANALYTICS
# =========================================================

st.divider()

st.subheader(" Analytics")


analytics_col1, analytics_col2 = st.columns(2)


# =========================================================
# COURSE ENROLLMENT ANALYTICS
# =========================================================

with analytics_col1:

    st.markdown("###  Course Enrollments")


    cursor.execute("""
        SELECT
            courses.title,
            COUNT(enrollments.id)
        FROM courses
        LEFT JOIN enrollments
        ON courses.id = enrollments.course_id
        GROUP BY courses.id, courses.title
        ORDER BY COUNT(enrollments.id) DESC
    """)

    enrollment_data = cursor.fetchall()


    enrollment_df = pd.DataFrame(
        enrollment_data,
        columns=[
            "Course",
            "Enrollments"
        ]
    )


    if not enrollment_df.empty:

        enrollment_chart = alt.Chart(
            enrollment_df
        ).mark_bar().encode(

            x=alt.X(
                "Enrollments:Q",
                title="Number of Enrollments",
                scale=alt.Scale(
                    domain=[
                        0,
                        max(
                            1,
                            int(
                                enrollment_df[
                                    "Enrollments"
                                ].max()
                            )
                        )
                    ]
                )
            ),

            y=alt.Y(
                "Course:N",
                title="Course",
                sort="-x"
            ),

            tooltip=[
                alt.Tooltip(
                    "Course:N",
                    title="Course"
                ),

                alt.Tooltip(
                    "Enrollments:Q",
                    title="Enrollments"
                )
            ]
        ).properties(
            height=260
        )


        st.altair_chart(
            enrollment_chart,
            use_container_width=True
        )


        with st.expander(
            "View Enrollment Data"
        ):

            st.dataframe(
                enrollment_df,
                use_container_width=True,
                hide_index=True
            )

    else:

        st.info(
            "No enrollment data available."
        )


# =========================================================
# ASSESSMENT PERFORMANCE
# =========================================================

with analytics_col2:

    st.markdown("###  Assessment Performance")


    cursor.execute("""
        SELECT
            users.name,
            courses.title,
            assessment_results.score,
            assessment_results.total_questions,
            ROUND(
                (
                    CAST(
                        assessment_results.score
                        AS FLOAT
                    )
                    /
                    assessment_results.total_questions
                ) * 100,
                1
            ) AS percentage
        FROM assessment_results

        JOIN users
        ON assessment_results.user_id = users.id

        JOIN assessments
        ON assessment_results.assessment_id = assessments.id

        JOIN courses
        ON assessments.course_id = courses.id

        ORDER BY assessment_results.submitted_at
    """)


    performance_data = cursor.fetchall()


    performance_df = pd.DataFrame(
        performance_data,
        columns=[
            "Trainee",
            "Course",
            "Score",
            "Total",
            "Percentage"
        ]
    )


    if not performance_df.empty:

        performance_df[
            "Trainee - Course"
        ] = (
            performance_df["Trainee"]
            + " - "
            + performance_df["Course"]
        )


        performance_chart = alt.Chart(
            performance_df
        ).mark_bar().encode(

            x=alt.X(
                "Percentage:Q",
                title="Performance (%)",
                scale=alt.Scale(
                    domain=[0, 100]
                )
            ),

            y=alt.Y(
                "Trainee - Course:N",
                title="Trainee / Course",
                sort="-x"
            ),

            tooltip=[

                alt.Tooltip(
                    "Trainee:N",
                    title="Trainee"
                ),

                alt.Tooltip(
                    "Course:N",
                    title="Course"
                ),

                alt.Tooltip(
                    "Score:Q",
                    title="Score"
                ),

                alt.Tooltip(
                    "Total:Q",
                    title="Total Questions"
                ),

                alt.Tooltip(
                    "Percentage:Q",
                    title="Performance",
                    format=".1f"
                )
            ]
        ).properties(
            height=260
        )


        st.altair_chart(
            performance_chart,
            use_container_width=True
        )


        with st.expander(
            "View Assessment Data"
        ):

            st.dataframe(
                performance_df[
                    [
                        "Trainee",
                        "Course",
                        "Score",
                        "Total",
                        "Percentage"
                    ]
                ],
                use_container_width=True,
                hide_index=True
            )

    else:

        st.info(
            "No assessment attempts available."
        )


# =========================================================
# PERFORMANCE SUMMARY
# =========================================================

st.divider()

st.subheader(" Performance Summary")


cursor.execute("""
    SELECT COUNT(*)
    FROM assessment_results
    WHERE total_questions > 0
    AND
    (
        CAST(score AS FLOAT)
        /
        total_questions
    ) * 100 >= 50
""")

passed_count = cursor.fetchone()[0]


cursor.execute("""
    SELECT COUNT(*)
    FROM assessment_results
    WHERE total_questions > 0
    AND
    (
        CAST(score AS FLOAT)
        /
        total_questions
    ) * 100 < 50
""")

needs_improvement_count = cursor.fetchone()[0]


summary_col1, summary_col2 = st.columns(2)


with summary_col1:

    st.metric(
        " Passed Assessments",
        passed_count
    )


with summary_col2:

    st.metric(
        " Needs Improvement",
        needs_improvement_count
    )


# =========================================================
# SYSTEM SUMMARY
# =========================================================

st.divider()

st.subheader(" System Summary")


st.markdown(
    f"""
**Capacity Connect** currently contains:

-  **{total_users}** registered users
-  **{total_trainees}** trainees
-  **{total_trainers}** trainers
-  **{total_courses}** courses
-  **{total_enrollments}** enrollments
-  **{total_assessments}** assessments
-  **{total_attempts}** assessment attempts
-  **{average_performance:.1f}%** average assessment performance
"""
)


# =========================================================
# CLOSE DATABASE
# =========================================================

connection.close()