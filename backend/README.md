# ThreatWise – Cybersecurity Awareness Platform (Backend)

A beginner-friendly, modular **Python + Flask + MySQL REST API** powering **ThreatWise**, a cybersecurity awareness gaming platform with a separate advisory Threat Detector.

---

## 1. Features Included

- **Authentication**: Register, login, bcrypt password hashing, JWT tokens, logout (persistent MySQL revocation blocklist), get current user, change password.
- **User Profiles**: View and update permitted info (`username`, `email`, `age` or `date_of_birth`), total points, daily lives, and game progress.
- **Age-Group Games**: Configurable age groups (`children`, `teens`, `adults`, `seniors`) in both `.env` and MySQL `age_groups`.
- **Multiple Game Formats**: Games, levels, questions, and options support `quiz`, `phishing_inspect`, `scenario`, `password_check`, `spot_the_fake`, `escape_room`, and more.
- **Level Progression**: Backend-enforced unlocking (locked levels return `403`). Correct answers and explanations are never leaked before submission.
- **Points & Scoring**: Calculated 100% on the backend inside an atomic MySQL transaction. Duplicate point awards are prevented via `submission_key` and `UNIQUE(attempt_id)` in `points_ledger`.
- **Daily Lives System**: 5 lives/day by default. Configurable scope (`global` vs `per_game`), reset hour/minute, and timezone in `.env`.
- **Game History**: Complete attempt log with scores, completion status, and points earned.
- **Threat Detector (Standalone)**: Message scam check, URL check (never visits URLs), and QR image upload/decode (validated & decoded in memory without storing images or private content). Does **not** award points or consume lives.

---

## 2. Folder Structure

```text
backend/
├── app/
│   ├── __init__.py          # Flask app factory, CORS, JWT blocklist, error handlers
│   ├── config.py            # All settings loaded from .env
│   ├── db.py                # MySQL connection pool & atomic transaction() helper
│   ├── extensions.py        # Bcrypt, CORS, JWT, Rate Limiter objects
│   ├── models/              # Parameterized SQL data-access modules
│   │   ├── user.py
│   │   ├── game.py
│   │   ├── level.py
│   │   ├── progress.py
│   │   ├── attempt.py
│   │   ├── points.py
│   │   ├── lives.py
│   │   └── token_blocklist.py
│   ├── routes/              # Flask Blueprint REST endpoints
│   │   ├── auth_routes.py
│   │   ├── profile_routes.py
│   │   ├── game_routes.py
│   │   ├── level_routes.py
│   │   ├── points_routes.py
│   │   ├── lives_routes.py
│   │   ├── history_routes.py
│   │   └── detector_routes.py
│   ├── services/            # Business logic layer
│   │   ├── auth_service.py
│   │   ├── game_service.py
│   │   ├── scoring_service.py
│   │   ├── lives_service.py
│   │   └── detector_service.py
│   └── utils/
│       ├── validators.py
│       └── responses.py
├── uploads/                 # Kept empty (QR codes are decoded in memory)
├── tests/                   # Automated pytest test suite
├── .env                     # Local secrets (gitignored - NEVER commit!)
├── .env.example             # Template for .env
├── .gitignore
├── postman_collection.json  # Ready-to-import Postman requests
├── requirements.txt
├── schema.sql               # Full MySQL schema (threatwise_db)
├── seed.sql                 # Optional starter games/levels/questions
├── run.py                   # Entry point to start Flask server
└── README.md
```

*Why `app/db.py`, `models/points.py`, `models/token_blocklist.py`, and `routes/history_routes.py` were added:* keeping connection pooling, points ledger SQL, JWT logout revocation, and game history routes in small dedicated files keeps every file short, readable, and easy to modify as a beginner.

---

## 3. Required Software

- **Python 3.10+** (tested on Python 3.14 on Windows)
- **MySQL Server 8.0+** and **MySQL Workbench**
- **Visual Studio Code** (recommended)
- **Postman** (optional, for manual API testing)

---

## 4. Setup on Windows (PowerShell)

### Step 1: Open the `backend` folder
```powershell
cd C:\Users\manua\.gemini\antigravity\scratch\threatwise\backend
```

### Step 2: Create and activate a virtual environment
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```
If PowerShell blocks script execution, run once:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
.\venv\Scripts\Activate.ps1
```

### Step 3: Install dependencies
```powershell
pip install -r requirements.txt
```

### Step 4: Set up MySQL Database (`threatwise_db`)
1. Open **MySQL Workbench** and connect to your local MySQL server.
2. Open `schema.sql` (`File -> Open SQL Script...`) and click **Execute (⚡)**.
3. *(Optional)* Open `seed.sql` and click **Execute (⚡)** to load starter games, levels, and questions across all 4 age groups.

#### Database Tables Overview
| Table | Purpose |
|---|---|
| `age_groups` | Configurable age ranges (`children`, `teens`, `adults`, `seniors`) |
| `users` | Accounts, bcrypt password hashes, age/DOB, cached `total_points` |
| `revoked_tokens` | Logged-out JWT IDs (`jti`) so old tokens stop working |
| `games` | Cybersecurity games linked to `age_groups` |
| `levels` | Ordered levels per game with `game_format` & `pass_score` |
| `questions` | Challenges/prompts per level (with `metadata_json` & post-submit `explanation`) |
| `question_options` | Selectable options and backend-only `is_correct` flag |
| `user_game_progress` | Per-user progress summary for each game |
| `user_level_progress` | Unlock status, completion, best score, attempts per user & level |
| `game_attempts` | Full immutable game history (`submission_key` prevents duplicate submits) |
| `points_ledger` | Points awarded per attempt (`UNIQUE(attempt_id)` blocks double awards) |
| `user_lives` | Daily remaining lives (`scope_key='global'` or `'game:<id>'`) |

### Step 5: Configure `.env`
Open `.env` (already created from `.env.example`) and set your real MySQL password and strong random secrets:
```env
SECRET_KEY=your-long-random-secret-key
JWT_SECRET_KEY=your-long-random-jwt-secret-key
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=YOUR_REAL_MYSQL_PASSWORD
DB_NAME=threatwise_db
```

### Step 6: Run the Flask server
```powershell
python run.py
```
Verify it works by opening `http://127.0.0.1:5000/api/health` in your browser!

---

## 5. REST API Reference

All responses use a consistent JSON wrapper:
```json
// Success
{ "success": true, "message": "...", "data": { ... } }

// Error
{ "success": false, "error": "...", "message": "..." }
```

### Authentication (`/api/auth`)
| Method | Endpoint | Auth | Body / Purpose | Errors |
|---|---|---|---|---|
| `POST` | `/api/auth/register` | Public | `{username, email, password, age \| date_of_birth}` → returns `201` + `{access_token, user}` | `400` validation, `409` duplicate email/username, `429` rate limit |
| `POST` | `/api/auth/login` | Public | `{email, password}` → returns `200` + `{access_token, user}` | `400` missing, `401` invalid credentials, `429` rate limit |
| `GET` | `/api/auth/me` | Bearer JWT | Returns current user details (no password hash) | `401` missing/expired/revoked token |
| `POST` | `/api/auth/logout` | Bearer JWT | Revokes the current JWT token | `401` |

### Profile (`/api/profile`)
| Method | Endpoint | Auth | Body / Purpose | Errors |
|---|---|---|---|---|
| `GET` | `/api/profile` | Bearer JWT | Returns user details, total points, daily lives, and `game_progress` | `401`, `404` |
| `PUT` | `/api/profile` | Bearer JWT | Update `{username, email, age \| date_of_birth}` | `400`, `409` |
| `PUT` | `/api/profile/password` | Bearer JWT | `{current_password, new_password}` | `400`, `401` wrong current password |

### Games & Levels
| Method | Endpoint | Auth | Purpose | Errors |
|---|---|---|---|---|
| `GET` | `/api/games` | Bearer JWT | Lists active games for user's age group + progress | `401` |
| `GET` | `/api/games/{game_id}` | Bearer JWT | Game details + user progress | `403` wrong age group, `404` |
| `GET` | `/api/games/{game_id}/levels` | Bearer JWT | Levels list with `is_unlocked` & `is_completed` | `403`, `404` |
| `GET` | `/api/levels/{level_id}` | Bearer JWT | Playable questions & options (NO answers/explanations) | `403` locked or wrong age group, `404` |
| `POST` | `/api/levels/{level_id}/submit` | Bearer JWT | `{answers: [{question_id, selected_option_id \| selected_option_ids \| text_answer}], submission_key?}` → backend grades & returns feedback + points + unlock | `400`, `403` locked or 0 lives, `404` |
| `GET` | `/api/levels/{level_id}/progress` | Bearer JWT | User's progress on that level | `401`, `404` |

### Points, Lives & History
| Method | Endpoint | Auth | Purpose | Errors |
|---|---|---|---|---|
| `GET` | `/api/points` | Bearer JWT | Total points & award count | `401` |
| `GET` | `/api/points/history` | Bearer JWT | Paginated points ledger (`?limit=50&offset=0`) | `401` |
| `GET` | `/api/lives` | Bearer JWT | Remaining daily lives & next reset time | `401` |
| `POST` | `/api/lives/reset` | Internal Key | Protected by `X-Internal-API-Key` header (ordinary users get `403`) | `403` |
| `GET` | `/api/history` | Bearer JWT | Paginated game attempts (`?game_id=&limit=50&offset=0`) | `401` |

### Threat Detector (`/api/detector`) — Separate from Games/Points/Lives
| Method | Endpoint | Auth | Input | Output |
|---|---|---|---|---|
| `POST` | `/api/detector/message` | Public (rate-limited) | JSON `{ "message": "..." }` | `risk_level`, `risk_score`, `categories`, `reasons`, `embedded_urls`, `recommended_action`, `disclaimer` |
| `POST` | `/api/detector/url` | Public (rate-limited) | JSON `{ "url": "..." }` | `risk_level`, `risk_score`, `hostname`, `scheme`, `reasons`, `recommended_action`, `disclaimer` |
| `POST` | `/api/detector/qr` | Public (rate-limited) | `multipart/form-data` with field `file` (PNG/JPG/WEBP, max 5 MB) | `decoded_content`, `decoded_content_type`, `risk_level`, `risk_score`, `reasons`, `recommended_action`, `disclaimer` |

---

## 6. Connecting React to Flask

```javascript
const API_BASE = "http://127.0.0.1:5000/api";

// 1. Login and store token
export async function login(email, password) {
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  return res.json();
}

// 2. Call a protected endpoint
export async function getGames(token) {
  const res = await fetch(`${API_BASE}/games`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  return res.json();
}

// 3. Submit a level attempt
export async function submitLevel(token, levelId, answers, submissionKey) {
  const res = await fetch(`${API_BASE}/levels/${levelId}/submit`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ answers, submission_key: submissionKey }),
  });
  return res.json();
}

// 4. Upload a QR code image
export async function checkQrCode(file) {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(`${API_BASE}/detector/qr`, {
    method: "POST",
    body: formData, // Do NOT set Content-Type manually for FormData!
  });
  return res.json();
}
```

---

## 7. Running Automated Tests

```powershell
pytest -v
```
Tests run against an in-memory database fake wired to the real Flask app, so they execute safely even if MySQL is stopped.

You can also import `postman_collection.json` directly into **Postman** to test every endpoint against your live MySQL database.

---

## 8. Common Beginner Errors & Solutions

| Error | Fix |
|---|---|
| `running scripts is disabled on this system` | Run `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser` once in PowerShell. |
| `ModuleNotFoundError: No module named 'flask'` | Make sure `(venv)` is active (`.\venv\Scripts\Activate.ps1`) and run `pip install -r requirements.txt`. |
| `Access denied for user 'root'@'localhost'` | Update `DB_PASSWORD` in `.env` to match your MySQL Workbench password. |
| `Unknown database 'threatwise_db'` | Run `schema.sql` in MySQL Workbench first. |
| React CORS error in browser | Add your React dev URL (e.g. `http://localhost:5173`) to `CORS_ORIGINS` in `.env` and restart `python run.py`. |
| QR upload returns `413 Payload Too Large` | Image exceeds `MAX_UPLOAD_SIZE_MB` (default `5` MB). |
