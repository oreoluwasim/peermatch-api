from app.database import SessionLocal, engine, Base
from app.models.user import User, TutorVerification
from app.models.session import MatchRequest, Session, Payment, Message
from passlib.context import CryptContext
from datetime import datetime, timedelta
import json

Base.metadata.create_all(bind=engine)
db = SessionLocal()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def h(p): return pwd_context.hash(p[:72])

print("Clearing existing data...")
db.query(Payment).delete()
db.query(Message).delete()
db.query(Session).delete()
db.query(MatchRequest).delete()
db.query(TutorVerification).delete()
db.query(User).delete()
db.commit()

print("Creating users...")
users = [
    # Learners — indices 0-3
    User(first_name="Oreoluwa", last_name="Sim-Afe", email="o.simafe@nileuniversity.edu.ng",
         student_id="20220269", hashed_password=h("password123"), role="learner",
         department="Computer Science", year="Year 4", gpa=3.8,
         learning_style="Visual", study_pace="Balanced", session_format="Online",
         availability=json.dumps(["Mon AM","Mon PM","Wed AM","Fri PM","Sat AM"]),
         courses=json.dumps(["Data Structures","Algorithms","Operating Systems"]),
         is_active=True),

    User(first_name="Chisom", last_name="Obi", email="c.obi@nileuniversity.edu.ng",
         student_id="20220310", hashed_password=h("password123"), role="learner",
         department="Computer Science", year="Year 4", gpa=3.6,
         learning_style="Reading / Writing", study_pace="Balanced", session_format="Online",
         availability=json.dumps(["Mon AM","Wed PM","Fri AM","Sat AM"]),
         courses=json.dumps(["Data Structures","Algorithms","Databases"]),
         is_active=True),

    User(first_name="Kelvin", last_name="Eze", email="k.eze@nileuniversity.edu.ng",
         student_id="20220445", hashed_password=h("password123"), role="learner",
         department="Computer Science", year="Year 3", gpa=3.4,
         learning_style="Visual", study_pace="Fast-paced", session_format="Online",
         availability=json.dumps(["Tue AM","Thu PM","Fri AM","Sat PM"]),
         courses=json.dumps(["Operating Systems","Computer Networks","Python"]),
         is_active=True),

    User(first_name="Ngozi", last_name="Adeleke", email="n.adeleke@nileuniversity.edu.ng",
         student_id="20220512", hashed_password=h("password123"), role="learner",
         department="Mathematics", year="Year 3", gpa=3.9,
         learning_style="Visual", study_pace="Slow & thorough", session_format="In-person",
         availability=json.dumps(["Mon PM","Wed AM","Thu AM","Sat AM"]),
         courses=json.dumps(["Linear Algebra","Calculus","Statistics"]),
         is_active=True),

    # Tutors — indices 4-8
    User(first_name="Amara", last_name="Kalu", email="a.kalu@nileuniversity.edu.ng",
         student_id="20210134", hashed_password=h("password123"), role="tutor",
         department="Computer Science", year="Year 4", gpa=4.5,
         learning_style="Visual", study_pace="Balanced", session_format="Online",
         availability=json.dumps(["Mon AM","Mon PM","Wed AM","Thu PM","Fri PM"]),
         courses=json.dumps(["Data Structures","Algorithms","Linear Algebra"]),
         expertise=json.dumps(["Data Structures","Algorithms","Linear Algebra"]),
         is_verified_tutor=True, is_active=True),

    User(first_name="Tunde", last_name="Nwosu", email="t.nwosu@nileuniversity.edu.ng",
         student_id="20210089", hashed_password=h("password123"), role="tutor",
         department="Computer Science", year="Year 3", gpa=4.2,
         learning_style="Reading / Writing", study_pace="Fast-paced", session_format="Online",
         availability=json.dumps(["Mon AM","Tue PM","Wed AM","Fri AM","Sat PM"]),
         courses=json.dumps(["Algorithms","Data Structures","Databases"]),
         expertise=json.dumps(["Algorithms","Databases","Python"]),
         is_verified_tutor=True, is_active=True),

    User(first_name="Fatima", last_name="Musa", email="f.musa@nileuniversity.edu.ng",
         student_id="20220315", hashed_password=h("password123"), role="tutor",
         department="Mathematics", year="Year 4", gpa=4.7,
         learning_style="Visual", study_pace="Slow & thorough", session_format="In-person",
         availability=json.dumps(["Tue AM","Thu AM","Thu PM","Sat AM","Sat PM"]),
         courses=json.dumps(["Linear Algebra","Calculus","Statistics"]),
         expertise=json.dumps(["Linear Algebra","Calculus","Statistics"]),
         is_verified_tutor=True, is_active=True),

    User(first_name="Bello", last_name="Ibrahim", email="b.ibrahim@nileuniversity.edu.ng",
         student_id="20210201", hashed_password=h("password123"), role="tutor",
         department="Computer Science", year="Year 3", gpa=4.0,
         learning_style="Kinesthetic", study_pace="Balanced", session_format="Online",
         availability=json.dumps(["Mon PM","Wed PM","Fri AM","Fri PM","Sat AM"]),
         courses=json.dumps(["Operating Systems","Databases","Computer Networks"]),
         expertise=json.dumps(["Operating Systems","Computer Networks"]),
         is_verified_tutor=True, is_active=True),

    User(first_name="Emeka", last_name="Okafor", email="e.okafor@nileuniversity.edu.ng",
         student_id="20220401", hashed_password=h("password123"), role="tutor",
         department="Computer Science", year="Year 4", gpa=3.9,
         learning_style="Auditory", study_pace="Fast-paced", session_format="Online",
         availability=json.dumps(["Tue AM","Tue PM","Thu AM","Sat PM"]),
         courses=json.dumps(["Algorithms","Data Structures","Python"]),
         expertise=json.dumps(["Algorithms","Python"]),
         is_verified_tutor=False, is_active=True),

   # Admin — index 9
    User(first_name="Admin", last_name="PeerMatch", email="admin@nileuniversity.edu.ng",
         student_id="00000001", hashed_password=h("admin123"), role="admin",
         is_active=True),
]

for u in users: db.add(u)
db.commit()
for u in users: db.refresh(u)
print(f"Created {len(users)} users")

# Named references — correct indices
learner  = users[0]  # Oreoluwa
learner2 = users[1]  # Chisom
learner3 = users[2]  # Kelvin
learner4 = users[3]  # Ngozi
tutor1   = users[4]  # Amara Kalu
tutor2   = users[5]  # Tunde Nwosu
tutor3   = users[6]  # Fatima Musa
tutor4   = users[7]  # Bello Ibrahim
tutor5   = users[8]  # Emeka Okafor (unverified)

print("Creating verifications...")
verifications = [
    TutorVerification(
        user_id=tutor5.id,
        subjects="Algorithms,Python",
        declaration="I have consistently performed well in Algorithms and Python coursework, achieving a GPA of 3.9. I have informally helped peers debug code and understand algorithm complexity. I am confident I can provide structured, effective tutoring sessions in these areas.",
        credential_file="uploads/emeka_okafor_transcript.pdf",
        credential_file_2=None,
        status="pending"
    ),
]
for v in verifications: db.add(v)
db.commit()

print("Creating match requests...")
matches = [
    # Oreoluwa's tutor matches
    MatchRequest(learner_id=learner.id, tutor_id=tutor1.id, subject="Data Structures",
                 match_type="tutoring", compatibility_score=None, status="accepted"),
    MatchRequest(learner_id=learner.id, tutor_id=tutor2.id, subject="Algorithms",
                 match_type="tutoring", compatibility_score=None, status="accepted"),
    MatchRequest(learner_id=learner.id, tutor_id=tutor3.id, subject="Linear Algebra",
                 match_type="tutoring", compatibility_score=None, status="accepted"),
    MatchRequest(learner_id=learner.id, tutor_id=tutor4.id, subject="Operating Systems",
                 match_type="tutoring", compatibility_score=None, status="pending"),
    # Oreoluwa → Chisom study partner
    MatchRequest(learner_id=learner.id, tutor_id=learner2.id, subject="Data Structures",
                 match_type="study_partner", compatibility_score=None, status="accepted"),
    # Chisom → Kelvin study partner
    MatchRequest(learner_id=learner2.id, tutor_id=learner3.id, subject="Algorithms",
                 match_type="study_partner", compatibility_score=None, status="accepted"),
]
for m in matches: db.add(m)
db.commit()

print("Creating sessions...")
now = datetime.now()
sessions = [
    Session(learner_id=learner.id, tutor_id=tutor1.id, subject="Data Structures",
            scheduled_time=now + timedelta(hours=3), format="Online", status="upcoming"),
    Session(learner_id=learner.id, tutor_id=tutor2.id, subject="Algorithms",
            scheduled_time=now + timedelta(days=2), format="In-person", status="upcoming"),
    Session(learner_id=learner.id, tutor_id=tutor3.id, subject="Linear Algebra",
            scheduled_time=now + timedelta(days=3), format="Online", status="upcoming"),
    Session(learner_id=learner.id, tutor_id=tutor1.id, subject="Data Structures",
            scheduled_time=now - timedelta(days=4), format="Online", status="completed"),
    Session(learner_id=learner.id, tutor_id=tutor2.id, subject="Algorithms",
            scheduled_time=now - timedelta(days=7), format="Online", status="completed"),
]
for s in sessions: db.add(s)
db.commit()
for s in sessions: db.refresh(s)

print("Creating payments...")
payments = [
    Payment(session_id=sessions[3].id, tutor_id=tutor1.id, learner_id=learner.id,
            amount=1500.0, status="paid"),
    Payment(session_id=sessions[4].id, tutor_id=tutor2.id, learner_id=learner.id,
            amount=1500.0, status="paid"),
]
for p in payments: db.add(p)
db.commit()

print("Creating messages...")
messages = [
    Message(sender_id=tutor1.id, receiver_id=learner.id,
            content="Hey! Ready for today's session?"),
    Message(sender_id=learner.id, receiver_id=tutor1.id,
            content="Yes! See you at 4pm"),
    Message(sender_id=tutor1.id, receiver_id=learner.id,
            content="See you at 4pm today!"),
    Message(sender_id=tutor2.id, receiver_id=learner.id,
            content="Can we reschedule Friday?"),
    Message(sender_id=learner.id, receiver_id=tutor3.id,
            content="Great session today!"),
    Message(sender_id=tutor3.id, receiver_id=learner.id,
            content="Thanks for the session!"),
    Message(sender_id=learner.id, receiver_id=learner2.id,
            content="Hey Chisom! Looking forward to studying together."),
    Message(sender_id=learner2.id, receiver_id=learner.id,
            content="Same here! Shall we start with Data Structures?"),
]
for m in messages: db.add(m)
db.commit()

db.close()
print("✓ Database seeded successfully!")
print(f"  Learner:            o.simafe@nileuniversity.edu.ng / password123")
print(f"  Learner2:           c.obi@nileuniversity.edu.ng / password123")
print(f"  Learner3:           k.eze@nileuniversity.edu.ng / password123")
print(f"  Learner4:           n.adeleke@nileuniversity.edu.ng / password123")
print(f"  Tutor (verified):   a.kalu@nileuniversity.edu.ng / password123")
print(f"  Tutor (unverified): e.okafor@nileuniversity.edu.ng / password123")
print(f"  Admin:              admin@nileuniversity.edu.ng / admin123")