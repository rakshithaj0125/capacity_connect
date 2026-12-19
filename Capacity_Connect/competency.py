
from database import get_connection


# ============================================================
# GET TRAINEE SKILLS
# ============================================================

def get_trainee_skills(user_id):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT skills FROM profiles WHERE user_id = ?",
            (user_id,)
        )

        result = cursor.fetchone()

        if result and result[0]:
            return [
                skill.strip().lower()
                for skill in result[0].split(",")
                if skill.strip()
            ]

        return []

    finally:
        connection.close()


# ============================================================
# GET COURSE SKILLS
# ============================================================

def get_course_skills(course_id):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT skills FROM courses WHERE id = ?",
            (course_id,)
        )

        result = cursor.fetchone()

        if result and result[0]:
            return [
                skill.strip().lower()
                for skill in result[0].split(",")
                if skill.strip()
            ]

        return []

    finally:
        connection.close()


# ============================================================
# CALCULATE COMPETENCY
# ============================================================

def calculate_competency(user_skills, required_skills):

    user_skills = [
        skill.strip().lower()
        for skill in user_skills
        if skill and skill.strip()
    ]

    required_skills = [
        skill.strip().lower()
        for skill in required_skills
        if skill and skill.strip()
    ]

    if not required_skills:
        return {
            "matched": [],
            "missing": [],
            "percentage": 0
        }

    matched = [
        skill for skill in required_skills
        if skill in user_skills
    ]

    missing = [
        skill for skill in required_skills
        if skill not in user_skills
    ]

    percentage = round(
        (len(matched) / len(required_skills)) * 100
    )

    return {
        "matched": matched,
        "missing": missing,
        "percentage": percentage
    }


# ============================================================
# GET ALL COURSES
# ============================================================

def get_all_courses():

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                id,
                title,
                description,
                trainer,
                duration,
                skills
            FROM courses
            ORDER BY id
        """)

        return cursor.fetchall()

    finally:
        connection.close()


# ============================================================
# GET RECOMMENDED COURSES
# ============================================================

def get_recommended_courses(user_skills):

    courses = get_all_courses()
    recommendations = []

    for course in courses:

        course_id = course[0]
        title = course[1]
        description = course[2]
        trainer = course[3]
        duration = course[4]
        skills_text = course[5] or ""

        required_skills = [
            skill.strip().lower()
            for skill in skills_text.split(",")
            if skill.strip()
        ]

        result = calculate_competency(
            user_skills,
            required_skills
        )

        if result["missing"]:

            recommendations.append({
                "course_id": course_id,
                "title": title,
                "description": description,
                "trainer": trainer,
                "duration": duration,
                "matched": result["matched"],
                "missing": result["missing"],
                "percentage": result["percentage"]
            })

    recommendations.sort(
        key=lambda x: x["percentage"],
        reverse=True
    )

    return recommendations


# ============================================================
# CALCULATE TRAINER MATCH
# ============================================================

def calculate_trainer_match(trainee_skills, trainer_skills):

    trainee_skills = [
        skill.strip().lower()
        for skill in trainee_skills
        if skill and skill.strip()
    ]

    trainer_skills = [
        skill.strip().lower()
        for skill in trainer_skills
        if skill and skill.strip()
    ]

    if not trainer_skills:
        return 0

    matched = sum(
        1 for skill in trainer_skills
        if skill in trainee_skills
    )

    score = round(
        (matched / len(trainer_skills)) * 100
    )

    return score
