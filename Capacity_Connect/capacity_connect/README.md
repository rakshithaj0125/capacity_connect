# Capacity Connect

Capacity Connect is a Python project designed to manage competencies related to trainees and courses. It provides functionalities to retrieve skills, calculate competency, and recommend courses based on user skills.

## Project Structure

```
capacity_connect
├── capacity_connect
│   ├── __init__.py
│   └── competency.py
├── tests
│   └── __init__.py
├── .gitignore
├── README.md
└── requirements.txt
```

## Features

- **Get Trainee Skills**: Retrieve the skills associated with a specific trainee.
- **Get Course Skills**: Retrieve the skills required for a specific course.
- **Calculate Competency**: Assess the competency of a trainee based on their skills compared to required skills for a course.
- **Get All Courses**: Retrieve a list of all available courses.
- **Recommend Courses**: Suggest courses to trainees based on their existing skills.
- **Calculate Trainer Match**: Evaluate how well a trainer's skills match with a trainee's skills.

## Setup Instructions

1. Clone the repository:
   ```
   git clone https://github.com/yourusername/capacity_connect.git
   ```
2. Navigate to the project directory:
   ```
   cd capacity_connect
   ```
3. Install the required dependencies:
   ```
   pip install -r requirements.txt
   ```

## Usage Examples

To use the functionalities provided by the `competency.py` module, you can import the necessary functions and call them as needed. For example:

```python
from capacity_connect.competency import get_trainee_skills, get_recommended_courses

user_skills = get_trainee_skills(user_id)
recommended_courses = get_recommended_courses(user_skills)
```

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.