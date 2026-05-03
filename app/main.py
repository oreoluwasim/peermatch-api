from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import engine, Base
from app.routers import auth, learner, tutor, match, ai, admin, messages, payments

Base.metadata.create_all(bind=engine)

app = FastAPI(title="PeerMatch API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:5174", "https://peermatch-two.vercel.app", "https://peermatch-ac7q.vercel.app", "https://web-production-55669.up.railway.app"],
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

@app.get("/")
def root():
    return {"message": "PeerMatch API is running", "version": "1.0.0"}

@app.get("/health")
def health():
    return {"status": "healthy"}