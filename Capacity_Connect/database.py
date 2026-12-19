
import sqlite3
import os

# Always use the database inside the main project folder
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_NAME = os.path.join(BASE_DIR, "capacity_connect.db")


def get_connection():
    connection = sqlite3.connect(DATABASE_NAME)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def create_tables():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE NOT NULL,
            qualification TEXT,
            skills TEXT,
            experience TEXT,
            interests TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            trainer TEXT,
            duration TEXT,
            skills TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS enrollments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,
            enrolled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, course_id),
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (course_id) REFERENCES courses(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS study_materials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            material_type TEXT,
            description TEXT,
            file_path TEXT,
            FOREIGN KEY (course_id) REFERENCES courses(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS assessments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            FOREIGN KEY (course_id) REFERENCES courses(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            assessment_id INTEGER NOT NULL,
            question TEXT NOT NULL,
            option_a TEXT NOT NULL,
            option_b TEXT NOT NULL,
            option_c TEXT NOT NULL,
            option_d TEXT NOT NULL,
            correct_option TEXT NOT NULL,
            FOREIGN KEY (assessment_id) REFERENCES assessments(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS assessment_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            assessment_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            score INTEGER NOT NULL,
            total_questions INTEGER NOT NULL,
            submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(assessment_id, user_id),
            FOREIGN KEY (assessment_id) REFERENCES assessments(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS certificates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,
            certificate_number TEXT UNIQUE NOT NULL,
            issued_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (course_id) REFERENCES courses(id)
        )
    """)

    cursor.execute("PRAGMA table_info(enrollments)")
    columns = [row[1] for row in cursor.fetchall()]

    if "status" not in columns:
        cursor.execute("""
            ALTER TABLE enrollments
            ADD COLUMN status TEXT NOT NULL DEFAULT 'active'
        """)

    connection.commit()
    connection.close()


def delete_course(course_id):
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("BEGIN")

        cursor.execute(
            "SELECT id FROM assessments WHERE course_id = ?",
            (course_id,)
        )
        assessment_ids = [row[0] for row in cursor.fetchall()]

        if assessment_ids:
            placeholders = ",".join("?" for _ in assessment_ids)

            cursor.execute(
                f"DELETE FROM assessment_results WHERE assessment_id IN ({placeholders})",
                assessment_ids
            )

            cursor.execute(
                f"DELETE FROM questions WHERE assessment_id IN ({placeholders})",
                assessment_ids
            )

            cursor.execute(
                f"DELETE FROM assessments WHERE id IN ({placeholders})",
                assessment_ids
            )

        cursor.execute(
            "DELETE FROM enrollments WHERE course_id = ?",
            (course_id,)
        )

        cursor.execute(
            "DELETE FROM study_materials WHERE course_id = ?",
            (course_id,)
        )

        cursor.execute(
            "DELETE FROM certificates WHERE course_id = ?",
            (course_id,)
        )

        cursor.execute(
            "DELETE FROM courses WHERE id = ?",
            (course_id,)
        )

        deleted = cursor.rowcount
        connection.commit()
        return deleted > 0

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
