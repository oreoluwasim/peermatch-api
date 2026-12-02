[README(1).md](https://github.com/user-attachments/files/35745714/README.1.md)
# PeerMatch API

Backend for **PeerMatch — Intelligent Peer Academic Support Matching System**, a Final Year Project at Nile University of Nigeria.

Built with FastAPI, SQLAlchemy and SQLite. It provides authentication, an ML-based matching engine, a RAG study assistant, tutor verification, session booking, Paystack payments, messaging, disputes and an AI-assisted support inbox.

- **Live API:** https://web-production-55669.up.railway.app
- **Interactive docs (Swagger):** https://web-production-55669.up.railway.app/docs
- **Frontend repo:** https://github.com/oreoluwasim/peermatch
- **Live frontend:** https://peermatch-ac7q.vercel.app

**Author:** Oreoluwa Martha Sim-Afe (20220269) · Supervisor: Mr. Abdulazeez Omeiza Salawu

---

## Features

| Area | What it does |
|---|---|
| **Auth** | Registration and login for learners, tutors and admins. JWT bearer tokens, bcrypt password hashing, role-based access control. |
| **ML matching (FR2)** | Cosine-similarity engine that ranks tutors and study partners for a learner. No training data required. |
| **RAG study assistant (FR3, FR4)** | Upload PDFs, index them into per-user ChromaDB collections, ask questions and get answers from Gemini with source citations. Modes: practice questions, concept breakdown, summary. |
| **Tutor verification** | Peer tutors submit a transcript, a tutoring declaration and an optional lecturer recommendation. Admins approve, reject or revoke. |
| **Sessions and payments (FR8)** | Session booking, Paystack initialisation and verification, tutor earnings. |
| **Messaging** | Contacts, conversation history and send endpoints for learner/tutor and learner/learner chats. |
| **Disputes (FR12)** | Learners and tutors file disputes, admins resolve them with a note. |
| **Support chat** | Gemini-powered support assistant with automatic escalation to an admin inbox. |

### How matching works

Each user's profile is turned into a feature vector from department, year, GPA, learning style, study pace and session format. The final compatibility score is:

```
score = 0.50 × profile_similarity (cosine)
      + 0.30 × course_overlap
      + 0.20 × availability_overlap
```

`GET /match/results` returns ranked tutors and ranked study partners together. Scores are computed live, never stored.

---

## Tech stack

- **Framework:** FastAPI + Uvicorn
- **Database:** SQLite via SQLAlchemy (schema is PostgreSQL-compatible)
- **Auth:** python-jose (JWT), passlib + bcrypt
- **AI:** LangChain, ChromaDB, Google Gemini (`gemini-2.5-flash` for chat, `models/gemini-embedding-001` for embeddings)
- **Payments:** Paystack (test mode, NGN)
- **Document parsing:** pypdf
- **Deployment:** Railway

> ⚠️ **Do not upgrade `bcrypt` or `passlib`.** Keep `bcrypt==4.0.1` and `passlib==1.7.4`. Newer bcrypt versions break passlib's handler with a "password cannot be longer than 72 bytes" error.

---

## Project structure

```
peermatch-api/
├── app/
│   ├── main.py              # App entry, CORS, router registration, startup migrations
│   ├── database.py          # Engine, SessionLocal, Base, get_db
│   ├── models/
│   │   ├── user.py          # User, TutorVerification
│   │   └── session.py       # MatchRequest, Session, Payment, Message, Material,
│   │                        # Dispute, SupportConversation, SupportMessage
│   ├── routers/
│   │   ├── auth.py          # /auth
│   │   ├── learner.py       # /learner
│   │   ├── tutor.py         # /tutor
│   │   ├── match.py         # /match
│   │   ├── ai.py            # /ai
│   │   ├── admin.py         # /admin
│   │   ├── messages.py      # /messages
│   │   ├── payments.py      # /payments
│   │   ├── disputes.py      # /disputes
│   │   └── support.py       # /support and /admin/conversations
│   └── services/
│       ├── matching.py      # Cosine similarity, tutor and study-partner ranking
│       ├── rag.py           # Indexing and retrieval with ChromaDB + Gemini
│       └── support_ai.py    # Support assistant with escalation detection
├── seed.py                  # Resets the database to a known demo state
├── peermatch.db             # Seeded SQLite database (committed on purpose, see below)
├── Procfile                 # Railway start command
├── requirements.txt
└── .env                     # Local environment variables (not committed)
```

---

## Getting started

### Prerequisites

- Python 3.10+
- A Google AI Studio API key (https://aistudio.google.com/app/apikey)
- A Paystack test secret key (optional, only needed for the payment flow)

### Install

```powershell
git clone https://github.com/oreoluwasim/peermatch-api.git
cd peermatch-api

python -m venv venv
.\venv\Scripts\activate        # Windows PowerShell
# source venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
```

### Configure environment

Create a `.env` file in the project root:

```env
DATABASE_URL=sqlite:///./peermatch.db
SECRET_KEY=change-me-to-a-long-random-string
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440

GOOGLE_API_KEY=your-gemini-api-key
PAYSTACK_SECRET_KEY=sk_test_xxxxxxxxxxxxxxxx
FRONTEND_URL=http://localhost:5173
```

> Check the variable names above against what `app/services/rag.py`, `support_ai.py` and `payments.py` actually read with `os.getenv()`, and adjust the `.env` to match.

### Seed demo data

```powershell
python seed.py
```

This creates 4 learners, 5 tutors (verified and unverified), match requests, study-partner requests, sessions, payments and messages, plus the admin account.

> After re-seeding, clear `localStorage` in the browser (F12 → Application → Local Storage) or use an incognito window. Old JWTs reference user IDs that no longer exist.

### Run

```powershell
uvicorn app.main:app --reload --port 8000
```

- API: http://localhost:8000
- Swagger docs: http://localhost:8000/docs

Tables are created automatically on startup, and `run_migrations()` adds any newer columns or tables to an existing database.

---

## Demo accounts

| Role | Email | Password |
|---|---|---|
| Learner (primary) | o.simafe@nileuniversity.edu.ng | password123 |
| Learner 2 | c.obi@nileuniversity.edu.ng | password123 |
| Learner 3 | k.eze@nileuniversity.edu.ng | password123 |
| Learner 4 | n.adeleke@nileuniversity.edu.ng | password123 |
| Tutor (verified) | a.kalu@nileuniversity.edu.ng | password123 |
| Tutor (unverified) | e.okafor@nileuniversity.edu.ng | password123 |
| Admin | admin@nileuniversity.edu.ng | admin123 |

These are demo credentials for the seeded database only.

---

## API reference

All endpoints except registration and login require `Authorization: Bearer <token>`. Admin endpoints additionally require the admin role.

### Auth
| Method | Path | Description |
|---|---|---|
| POST | `/auth/register` | Create an account |
| POST | `/auth/login` | Log in, returns JWT and user object (includes `isVerifiedTutor`) |

### Learner
| Method | Path | Description |
|---|---|---|
| GET | `/learner/dashboard` | Stats, matches (sent and received, live scores), upcoming sessions |
| PUT | `/learner/profile` | Save profile-setup fields used by the matching engine |
| GET | `/learner/profile-status` | Profile completion percentage and `isComplete` (gate is 4 of 7 fields) |
| GET | `/learner/profile/full` | Full profile for editing |
| PUT | `/learner/profile/edit` | Update profile |
| POST | `/learner/sessions/book` | Book a session |
| GET | `/learner/sessions` | List the learner's sessions |

### Tutor
| Method | Path | Description |
|---|---|---|
| GET | `/tutor/dashboard` | Earnings, rating, request and session details |
| GET | `/tutor/sessions` | Tutor's sessions |
| GET | `/tutor/earnings` | Total, pending, paid out and transaction history |
| GET | `/tutor/learners` | Learners the tutor works with |
| GET | `/tutor/profile/full` | Full profile for editing |
| PUT | `/tutor/profile/edit` | Update profile |

### Matching
| Method | Path | Description |
|---|---|---|
| GET | `/match/results` | Ranked tutors and study partners, with `already_requested` status |
| POST | `/match/request/{tutor_id}` | Send a match request (tutoring or study partner) |
| GET | `/match/requests/incoming` | Tutor's incoming requests |
| GET | `/match/requests/incoming-learner` | Learner's incoming study-partner requests |
| PUT | `/match/requests/{id}/respond` | Accept or decline a request |

### AI study assistant
| Method | Path | Description |
|---|---|---|
| POST | `/ai/upload` | Upload and index a PDF |
| GET | `/ai/materials` | List uploaded materials with indexing status |
| DELETE | `/ai/materials/{id}` | Delete a material |
| POST | `/ai/query` | Ask a question, returns an answer with sources |

### Messages
| Method | Path | Description |
|---|---|---|
| GET | `/messages/contacts` | Contacts list |
| GET | `/messages/{user_id}` | Conversation with a user |
| POST | `/messages/send` | Send a message |

### Payments
| Method | Path | Description |
|---|---|---|
| POST | `/payments/initialize` | Start a Paystack transaction (session rate ₦1,500) |
| GET | `/payments/verify/{reference}` | Verify and record a payment |

### Disputes
| Method | Path | Description |
|---|---|---|
| POST | `/disputes/file` | File a dispute (learner or tutor) |
| GET | `/disputes/mine` | Disputes filed by the current user |
| GET | `/disputes/all` | All disputes (admin) |
| PUT | `/disputes/{id}/resolve` | Resolve with a note (admin) |

### Support
| Method | Path | Description |
|---|---|---|
| POST | `/support/message` | Send a message, get an AI reply, may escalate |
| GET | `/support/conversation` | Current user's conversation |
| PUT | `/support/conversation/close` | Close the conversation |
| GET | `/admin/conversations` | Admin inbox |
| GET | `/admin/conversations/{id}` | Conversation thread |
| POST | `/admin/conversations/{id}/reply` | Admin reply |
| PUT | `/admin/conversations/{id}/resolve` | Resolve with a closing message |

### Admin
| Method | Path | Description |
|---|---|---|
| GET | `/admin/dashboard` | User counts, pending verifications, open disputes, activity feed |
| GET | `/admin/users` | All users |
| PUT | `/admin/users/{id}/suspend` | Suspend or reactivate a user |
| POST | `/admin/verifications` | Submit a tutor verification (two files plus declaration) |
| GET | `/admin/verifications` | Pending applications and currently verified tutors |
| PUT | `/admin/verifications/{id}/approve` | Approve or reject |
| PUT | `/admin/users/{id}/revoke-verification` | Revoke a tutor's verified status |

Exact paths and request bodies are always visible in the Swagger docs at `/docs`.

---

## Database

Main tables: `users`, `tutor_verifications`, `match_requests`, `sessions`, `payments`, `messages`, `materials`, `disputes`, `support_conversations`, `support_messages`.

Study-partner requests reuse `match_requests`: the recipient's `user_id` is stored in `tutor_id` and the request type is `study_partner`. The dashboard queries both directions.

To move to PostgreSQL, change `DATABASE_URL` in the environment (for example a Supabase connection string) and add the `psycopg2-binary` driver.

---

## Deployment (Railway)

1. Push the repo to GitHub and create a Railway project from it.
2. Railway starts the app using the `Procfile`:
   ```
   web: uvicorn app.main:app --host 0.0.0.0 --port $PORT
   ```
3. Set the environment variables from the `.env` section above in the Railway dashboard. Set `FRONTEND_URL` to the Vercel URL so Paystack redirects correctly.
4. CORS in `app/main.py` allows localhost and the Vercel frontend origins.

### Known deployment behaviour

- **The filesystem resets on every deploy.** `peermatch.db` is overwritten by the committed copy. Create demo data locally, commit `peermatch.db`, push, and do not push code afterwards or runtime data will be wiped.
- **The ChromaDB vector store also resets on redeploy**, so uploaded materials must be re-indexed.
- If `os.getenv()` returns `None` for a variable that is set in Railway, delete and re-add the variable.

---

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `password cannot be longer than 72 bytes` | bcrypt/passlib mismatch. Reinstall `bcrypt==4.0.1 passlib==1.7.4`. |
| PDF upload fails silently | `pypdf` missing. `pip install pypdf` and check the uvicorn terminal for the real error. |
| LangChain `ModuleNotFoundError` | Use `langchain_text_splitters`, `langchain_chroma` and `langchain_google_genai`. `RetrievalQA` is not used. |
| Gemini returns 404 | Use `gemini-2.5-flash` and `models/gemini-embedding-001`. Other variants are not available on v1beta. |
| Gemini quota error (`limit: 0`) | Free-tier key exhausted. Generate a new key in AI Studio. |
| Login fails after reseeding | Stale JWT. Clear localStorage. |
| Paystack redirects to localhost | `FRONTEND_URL` not loaded. Delete and re-add it in Railway. |

---

## Scope and limitations

- SQLite is used for the demo. PostgreSQL migration is a planned improvement.
- ChromaDB persistence across redeploys is not yet solved.
- Registration does not send OTP emails.
- Paystack runs in test mode, so no real money moves.
- Sessions take place on an agreed external platform (Zoom, Meet). There is no in-platform video calling.
- Matching is content-based cosine similarity. There is no collaborative filtering and no student information system integration.

---

## License

Academic project submitted for a Bachelor's degree at Nile University of Nigeria. All rights reserved by the author unless stated otherwise.
