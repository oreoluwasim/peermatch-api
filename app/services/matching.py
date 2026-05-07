import json
from typing import List
from sqlalchemy.orm import Session
from app.models.user import User

def build_feature_vector(user: User) -> List[float]:
    departments = ["Computer Science", "Engineering", "Mathematics", "Business Administration", "Medicine", "Law"]
    years = ["Year 1", "Year 2", "Year 3", "Year 4", "Postgraduate"]
    styles = ["Visual", "Auditory", "Reading / Writing", "Kinesthetic"]
    paces = ["Fast-paced", "Balanced", "Slow & thorough"]
    formats = ["Online", "In-person", "No preference"]

    def one_hot(val, options):
        return [1.0 if val == o else 0.0 for o in options]

    dept_vec = one_hot(user.department, departments)
    year_vec = one_hot(user.year, years)
    style_vec = one_hot(user.learning_style, styles)
    pace_vec = one_hot(user.study_pace, paces)
    format_vec = one_hot(user.session_format, formats)
    gpa_vec = [float(user.gpa or 0) / 5.0]

    return dept_vec + year_vec + style_vec + pace_vec + format_vec + gpa_vec

def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    mag_a = sum(a ** 2 for a in vec_a) ** 0.5
    mag_b = sum(b ** 2 for b in vec_b) ** 0.5
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)

def get_course_overlap(learner: User, tutor: User) -> float:
    try:
        l_courses = set(json.loads(learner.courses or "[]"))
        t_courses = set(json.loads(tutor.courses or "[]"))
        if not l_courses or not t_courses:
            return 0.0
        overlap = len(l_courses & t_courses)
        return min(overlap / max(len(l_courses), 1), 1.0)
    except Exception:
        return 0.0

def get_availability_overlap(learner: User, tutor: User) -> float:
    try:
        l_slots = set(json.loads(learner.availability or "[]"))
        t_slots = set(json.loads(tutor.availability or "[]"))
        if not l_slots or not t_slots:
            return 0.0
        overlap = len(l_slots & t_slots)
        return min(overlap / max(len(l_slots), 1), 1.0)
    except Exception:
        return 0.0

def compute_compatibility(learner: User, tutor: User) -> float:
    learner_vec = build_feature_vector(learner)
    tutor_vec = build_feature_vector(tutor)
    profile_score = cosine_similarity(learner_vec, tutor_vec)
    course_score = get_course_overlap(learner, tutor)
    availability_score = get_availability_overlap(learner, tutor)
    final_score = (profile_score * 0.5) + (course_score * 0.3) + (availability_score * 0.2)
    return round(final_score * 100, 1)

def get_ranked_matches(learner_id: int, db: Session, top_k: int = 10):
    learner = db.query(User).filter(User.id == learner_id).first()
    if not learner:
        return []
    tutors = db.query(User).filter(
        User.role == "tutor",
        User.is_verified_tutor == True,
        User.is_active == True,
        User.id != learner_id
    ).all()
    scored = []
    for tutor in tutors:
        score = compute_compatibility(learner, tutor)
        scored.append({
            "tutor_id": tutor.id,
            "name": f"{tutor.first_name} {tutor.last_name}",
            "initials": f"{tutor.first_name[0]}{tutor.last_name[0]}",
            "department": tutor.department,
            "year": tutor.year,
            "expertise": tutor.expertise,
            "compatibility_score": score,
            "learning_style": tutor.learning_style,
        })
    scored.sort(key=lambda x: x["compatibility_score"], reverse=True)
    return scored[:top_k]

def get_ranked_study_partners(learner_id: int, db: Session, top_k: int = 10):
    learner = db.query(User).filter(User.id == learner_id).first()
    if not learner:
        return []

    # Find other learners with at least some profile data
    candidates = db.query(User).filter(
        User.role == "learner",
        User.is_active == True,
        User.id != learner_id,
        User.department != None
    ).all()

    scored = []
    for candidate in candidates:
        score = compute_compatibility(learner, candidate)
        scored.append({
            "tutor_id": candidate.id,  # keeping field name for frontend compatibility
            "name": f"{candidate.first_name} {candidate.last_name}",
            "initials": f"{candidate.first_name[0]}{candidate.last_name[0]}",
            "department": candidate.department,
            "year": candidate.year,
            "expertise": candidate.courses,  # learners have courses not expertise
            "compatibility_score": score,
            "learning_style": candidate.learning_style,
            "match_type": "study_partner"
        })

    scored.sort(key=lambda x: x["compatibility_score"], reverse=True)
    return scored[:top_k]