import sqlite3
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import engine, Base
from app.routers import auth, learner, tutor, match, ai, admin, messages, payments, disputes

Base.metadata.create_all(bind=engine)

def run_migrations():
    try:
        conn = sqlite3.connect("peermatch.db")
        cursor = conn.cursor()

        # tutor_verifications columns
        existing = [row[1] for row in cursor.execute("PRAGMA table_info(tutor_verifications)")]
        if "credential_file_2" not in existing:
            cursor.execute("ALTER TABLE tutor_verifications ADD COLUMN credential_file_2 TEXT")
        if "declaration" not in existing:
            cursor.execute("ALTER TABLE tutor_verifications ADD COLUMN declaration TEXT")

        # disputes table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS disputes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filed_by INTEGER NOT NULL,
                learner_id INTEGER NOT NULL,
                tutor_id INTEGER NOT NULL,
                dispute_type TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT DEFAULT 'open',
                resolution_note TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                resolved_at DATETIME
            )
        """)

        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Migration warning: {e}")

run_migrations()

app = FastAPI(title="PeerMatch API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "https://peermatch-two.vercel.app",
        "https://peermatch-ac7q.vercel.app",
        "https://web-production-55669.up.railway.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(learner.router)
app.include_router(tutor.router)
app.include_router(match.router)
app.include_router(ai.router)
app.include_router(admin.router)
app.include_router(messages.router)
app.include_router(payments.router)
app.include_router(disputes.router)

@app.get("/")
def root():
    return {"message": "PeerMatch API is running", "version": "1.0.0"}

@app.get("/health")
def health():
    return {"status": "healthy"}