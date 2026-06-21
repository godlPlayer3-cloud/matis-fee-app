# MATIS Career Institute — Fee Collection Software

A simple Fee Collection web app built with **Flask + SQLite**, branded for
**MATIS Career Institute**. Covers everything from the design doc:

- Student management (add / view / edit / remove)
- Course / fee structure management
- Fee collection (cash / online), with concessions and late fees
- Auto-generated receipts (on-screen + downloadable PDF, matching your
  original receipt format exactly, with logo)
- Reports: daily collection, pending fees, monthly collection, student-wise
  fee history
- Single admin login

---

## 1. Project structure

```
matis_fee_app/
├── app.py                  # Flask app: routes, models, business logic
├── receipt_pdf.py          # Generates the receipt PDF (ReportLab)
├── requirements.txt
├── render.yaml             # Render.com deploy config
├── Procfile                # For platforms that use Procfile (Render/Heroku-style)
├── instance/                # SQLite DB lives here (auto-created)
├── static/
│   ├── css/style.css
│   ├── images/logo.png     # MATIS shield logo
│   └── images/banner.jpeg  # MATIS banner (not currently used on pages, available if needed)
└── templates/              # All HTML pages (Jinja2 + Bootstrap 5)
```

---

## 2. Running locally

You need Python 3.10+.

```bash
cd matis_fee_app
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

python app.py
```

Open **http://127.0.0.1:5000** in your browser.

**Default login:**
- Username: `admin`
- Password: `matis@123`

The SQLite database (`instance/fee_collection.db`) is created automatically
on first run. There's no seed data — add your first course under
**Courses**, then add students.

### Changing the admin password

Easiest way — set environment variables before running:

```bash
export ADMIN_USERNAME="youradminname"
export ADMIN_PASSWORD="your-strong-password"
export SECRET_KEY="some-long-random-string"
python app.py
```

(On Windows PowerShell: `$env:ADMIN_PASSWORD="..."`)

---

## 3. Free deployment on Render.com

Render's free web service tier is the easiest no-cost option for a small
Flask app like this.

### Step-by-step

1. **Push this folder to a GitHub repo** (public or private — Render
   supports both).
   ```bash
   cd matis_fee_app
   git init
   git add .
   git commit -m "MATIS Fee Collection app"
   git branch -M main
   git remote add origin https://github.com/<your-username>/<your-repo>.git
   git push -u origin main
   ```

2. **Create a free account** at [render.com](https://render.com) and sign
   in with GitHub.

3. Click **New +** → **Web Service**, then select your repo. Render will
   auto-detect the included `render.yaml` and pre-fill these settings (or
   set them manually if asked):
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
   - **Plan:** Free

4. Under **Environment**, set (or confirm) these variables:
   - `ADMIN_USERNAME` → your chosen admin username
   - `ADMIN_PASSWORD` → your chosen admin password
   - `SECRET_KEY` → any long random string (Render can auto-generate this)

5. Click **Create Web Service**. Render will build and deploy — first
   deploy takes a few minutes. You'll get a URL like
   `https://matis-fee-collection.onrender.com`.

### ⚠️ Important limitation: free tier storage is NOT permanent

Render's **free** web service plan does not include persistent disks —
**the SQLite file is wiped every time the service restarts or redeploys**
(free instances also spin down after 15 minutes of inactivity and reset on
the next request). This is fine for a demo, but **not safe for real
student/payment data** long-term.

Two ways to fix this, when you're ready:

- **Cheapest fix:** upgrade to a Render paid plan ($7/mo "Starter") and
  attach a persistent disk (`render.yaml` already includes a `disk:`
  section for this — Render will just start honoring it once you're on a
  paid plan).
- **Free fix:** switch the database to a free hosted Postgres instance
  instead of SQLite (e.g. Render's free Postgres, or
  [Neon](https://neon.tech), or [Supabase](https://supabase.com) — both
  have generous free tiers). This requires changing one line in `app.py`
  (`SQLALCHEMY_DATABASE_URI`) and adding `psycopg2-binary` to
  `requirements.txt`. Ask me if/when you want this switched over — it's a
  quick change.

### Alternative: PythonAnywhere (also free, and disk persists)

If you'd rather avoid the Render disk-wipe issue entirely without using
Postgres, **PythonAnywhere's free tier** keeps your files (including the
SQLite db) permanently on disk between restarts. Tradeoffs: it sleeps after
inactivity if you don't ping it, and the URL looks like
`yourname.pythonanywhere.com`. Let me know if you'd like step-by-step
instructions for that instead.

---

## 4. Receipt format

The receipt (both the in-app preview and the downloadable PDF) reproduces
your original sample exactly:

- MATIS shield logo + institute name + address
- Website / email / phone row
- Reg No. / Course / Date
- Student's Name / Course Fees
- Father's/Guardian's Name / Received Fees
- Paid Amount (large) / Concession
- Amount in Words
- Auth. Signature line

The "Amount in Words" is generated automatically from the paid amount
(Indian numbering: Lakh/Crore supported).

---

## 5. Notes on data model

- **Course** → name, total fee, duration
- **Student** → linked to a Course (or a custom fee override), tracks
  concession, computes `net_payable`, `total_paid`, `balance` automatically
  from all linked payments
- **Payment** → one row per fee collection event, auto-numbered receipt
  (`R2001`, `R2002`, ...), feeds the receipt PDF and all reports

Deleting a student doesn't actually erase their row (so receipt history
stays intact) — it just hides them from the active list.

---

## 6. Security note

This uses a single hardcoded admin/password pair stored as plain
environment variables, by design, for simplicity. If you ever expose this
publicly with real student data, at minimum:
- pick a strong, unique `ADMIN_PASSWORD`
- set a random `SECRET_KEY`
- consider adding HTTPS-only cookies / rate-limiting on `/login` if this
  grows beyond a single coaching center's internal use

Happy to help harden this further if you plan to scale it up.
