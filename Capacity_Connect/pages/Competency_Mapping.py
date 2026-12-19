
import streamlit as st
from ui import apply_theme

from competency import (
    get_trainee_skills,
    get_course_skills,
    calculate_competency,
    get_all_courses
)


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Competency Mapping",
    layout="wide"
)

apply_theme()

st.title("Competency Mapping")

st.write(
    "Analyze your current skills, identify skill gaps "
    "and discover personalized course and trainer recommendations."
)

st.divider()


# =========================================================
# CHECK LOGIN
# =========================================================

if (
    "logged_in" not in st.session_state
    or not st.session_state.logged_in
):
    st.warning("Please login to use Competency Mapping.")
    st.stop()

if "user" not in st.session_state or not st.session_state.user:
    st.warning("User session not found. Please login again.")
    st.stop()

user_id, name, email, role = st.session_state.user[:4]

if role != "Trainee":
    st.error("Competency Mapping is currently available to trainees.")
    st.stop()


# =========================================================
# GET TRAINEE SKILLS
# =========================================================

trainee_skills = get_trainee_skills(user_id)

st.header("1. Your Current Competencies")

if trainee_skills:

    columns = st.columns(min(len(trainee_skills), 4))

    for index, skill in enumerate(trainee_skills):

        with columns[index % len(columns)]:
            st.success(skill.title())

else:

    st.warning(
        "No skills found in your profile. Please update your profile first."
    )

    st.info(
        "Go to My Profile and enter your skills separated by commas."
    )

    st.stop()


st.divider()


# =========================================================
# FETCH ALL COURSES
# =========================================================

courses = get_all_courses()

if not courses:

    st.info("No courses are currently available.")
    st.stop()


# =========================================================
# COURSE COMPETENCY ANALYSIS
# =========================================================

st.header("2. Course Competency Analysis")

st.write(
    "The system automatically compares your current skills "
    "with the required competencies of every available course."
)

recommendations = []

course_results = []

for course in courses:

    course_id = course[0]
    course_title = course[1]
    description = course[2]
    trainer = course[3]
    duration = course[4]

    required_skills = get_course_skills(course_id)

    result = calculate_competency(
        trainee_skills,
        required_skills
    )

    percentage = result["percentage"]

    course_results.append({
        "id": course_id,
        "title": course_title,
        "description": description,
        "trainer": trainer,
        "duration": duration,
        "percentage": percentage,
        "matched": result["matched"],
        "missing": result["missing"]
    })

    if result["missing"]:

        recommendations.append({
            "title": course_title,
            "description": description,
            "trainer": trainer,
            "duration": duration,
            "percentage": percentage,
            "missing": result["missing"]
        })


# =========================================================
# DISPLAY EVERY COURSE
# =========================================================

for index, course in enumerate(course_results, start=1):

    with st.container(border=True):

        st.subheader(f"{index}. {course['title']}")

        st.write(
            course["description"] or "No course description available."
        )

        col1, col2 = st.columns(2)

        col1.write(
            f"**Trainer:** {course['trainer'] or 'Not assigned'}"
        )

        col2.write(
            f"**Duration:** {course['duration'] or 'Not specified'}"
        )

        st.markdown("### Competency Score")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Competency Match",
            f"{course['percentage']}%"
        )

        col2.metric(
            "Skills Matched",
            len(course["matched"])
        )

        col3.metric(
            "Skill Gaps",
            len(course["missing"])
        )

        st.progress(
            min(max(course["percentage"], 0), 100) / 100
        )

        st.divider()

        # MATCHING SKILLS

        st.markdown("#### Matching Skills")

        if course["matched"]:

            st.success(
                ", ".join(
                    skill.title()
                    for skill in course["matched"]
                )
            )

        else:

            st.info("No matching skills found for this course.")

        # SKILL GAPS

        st.markdown("#### Skill Gap Analysis")

        if course["missing"]:

            for skill in course["missing"]:

                st.warning(
                    f"Missing skill: {skill.title()}"
                )

        else:

            st.success(
                "You already have all the required profile-listed skills."
            )

        # PERSONALIZED RECOMMENDATION

        st.markdown("#### Personalized Recommendation")

        if course["missing"]:

            missing_text = ", ".join(
                skill.title()
                for skill in course["missing"]
            )

            st.info(
                f"To improve your competency in {course['title']}, "
                f"focus on learning: {missing_text}."
            )

            st.write("Recommended learning path:")

            for skill in course["missing"]:

                st.write(
                    f"- Learn {skill.title()}"
                )

        else:

            st.success(
                "Your profile matches all the listed course requirements."
            )


st.divider()


# =========================================================
# RECOMMENDED COURSES
# =========================================================

st.header("3. Recommended Courses")

st.write(
    "Courses are ranked according to how closely your current skills "
    "match their required competencies."
)

recommendations.sort(
    key=lambda item: item["percentage"],
    reverse=True
)

if recommendations:

    for index, recommendation in enumerate(
        recommendations, start=1
    ):

        with st.container(border=True):

            st.subheader(
                f"{index}. {recommendation['title']}"
            )

            st.write(
                recommendation["description"] or
                "No course description available."
            )

            st.write(
                f"**Trainer:** {recommendation['trainer'] or 'Not assigned'}"
            )

            st.write(
                f"**Duration:** {recommendation['duration'] or 'Not specified'}"
            )

            st.metric(
                "Current Competency Match",
                f"{recommendation['percentage']}%"
            )

            missing = ", ".join(
                skill.title()
                for skill in recommendation["missing"]
            )

            st.warning(
                f"Skills to improve: {missing}"
            )

else:

    st.success(
        "Your current profile skills match all available course requirements."
    )


st.divider()


# =========================================================
# TRAINER MATCHING
# =========================================================

st.header("4. Trainer Matching Score")

st.write(
    "The system compares your current skills with the expertise "
    "of available trainer categories."
)

trainer_data = [
    (
        "Python & Programming Trainer",
        ["python", "programming", "problem solving"]
    ),

    (
        "Database & SQL Trainer",
        ["sql", "dbms", "database design"]
    ),

    (
        "Web Development Trainer",
        ["html", "css", "javascript"]
    )
]

trainer_scores = []

for trainer_name, trainer_skills in trainer_data:

    matched = [
        skill
        for skill in trainee_skills
        if skill in trainer_skills
    ]

    score = (
        round(
            len(matched) / len(trainee_skills) * 100
        )
        if trainee_skills else 0
    )

    trainer_scores.append({
        "name": trainer_name,
        "score": score,
        "matched": matched
    })


trainer_scores.sort(
    key=lambda item: item["score"],
    reverse=True
)


for trainer in trainer_scores:

    with st.container(border=True):

        st.subheader(trainer["name"])

        st.metric(
            "Matching Score",
            f"{trainer['score']}%"
        )

        st.progress(
            trainer["score"] / 100
        )

        if trainer["matched"]:

            matched_text = ", ".join(
                skill.title()
                for skill in trainer["matched"]
            )

            st.write(
                f"**Matching expertise:** {matched_text}"
            )

        else:

            st.write(
                "No direct skill match found."
            )


st.divider()


# =========================================================
# FINAL SUMMARY
# =========================================================

st.header("5. Competency Analysis Summary")

st.write(
    f"**Total courses analysed:** {len(course_results)}"
)

st.write(
    f"**Courses with identified skill gaps:** {len(recommendations)}"
)

st.write(
    f"**Current profile skills:** {len(trainee_skills)}"
)

st.success(
    "Competency Mapping completed successfully!"
)

st.caption(
    "The system analyses trainee profile skills against course "
    "requirements, identifies skill gaps, recommends suitable courses "
    "and calculates trainer expertise matching scores."
)
