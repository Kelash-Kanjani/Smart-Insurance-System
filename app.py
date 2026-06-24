from flask import Flask, render_template, request, redirect, flash, session, jsonify
import sqlite3
from datetime import date, datetime
import random
import string

app = Flask(__name__)
app.secret_key = "healthinsure_secret_2024"


# ─────────────────────────────────────────────
#  DATABASE
# ─────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect("insurance.db")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    # Policyholders
    cur.execute("""
    CREATE TABLE IF NOT EXISTS Policyholder (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        policy_number TEXT UNIQUE,
        name TEXT,
        email TEXT,
        phone TEXT,
        plan TEXT,
        coverage_limit REAL,
        password TEXT,
        created_date TEXT
    )""")

    # Hospitals
    cur.execute("""
    CREATE TABLE IF NOT EXISTS Hospital (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        hospital_code TEXT UNIQUE,
        name TEXT,
        city TEXT,
        email TEXT,
        password TEXT,
        is_approved INTEGER DEFAULT 1
    )""")

    # Insurance Officers
    cur.execute("""
    CREATE TABLE IF NOT EXISTS Officer (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id TEXT UNIQUE,
        name TEXT,
        email TEXT,
        password TEXT
    )""")

    # Claims
    cur.execute("""
    CREATE TABLE IF NOT EXISTS Claim (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        claim_number TEXT UNIQUE,
        policy_number TEXT,
        hospital_code TEXT,
        treatment TEXT,
        claim_amount REAL,
        submission_date TEXT,
        documents TEXT,
        status TEXT DEFAULT 'Pending',
        fraud_score INTEGER DEFAULT 0,
        fraud_flag TEXT DEFAULT 'Low',
        officer_notes TEXT,
        reviewed_by TEXT,
        reviewed_date TEXT
    )""")

    # Audit Trail
    cur.execute("""
    CREATE TABLE IF NOT EXISTS AuditLog (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        action TEXT,
        performed_by TEXT,
        claim_number TEXT,
        timestamp TEXT,
        details TEXT
    )""")

    conn.commit()

    # Seed demo data if empty
    cur.execute("SELECT COUNT(*) FROM Officer")
    if cur.fetchone()[0] == 0:
        cur.execute("""
        INSERT INTO Officer(employee_id, name, email, password)
        VALUES('OFC001','Ahmed Khan','ahmed@insurance.pk','admin123')
        """)

    cur.execute("SELECT COUNT(*) FROM Hospital")
    if cur.fetchone()[0] == 0:
        hospitals = [
            ("H001", "Aga Khan Hospital", "Karachi", "aga@hospital.pk", "hosp123"),
            ("H002", "Shifa International", "Islamabad", "shifa@hospital.pk", "hosp123"),
            ("H003", "Services Hospital", "Lahore", "services@hospital.pk", "hosp123"),
        ]
        cur.executemany("""
        INSERT INTO Hospital(hospital_code, name, city, email, password)
        VALUES(?,?,?,?,?)
        """, hospitals)

    cur.execute("SELECT COUNT(*) FROM Policyholder")
    if cur.fetchone()[0] == 0:
        policyholders = [
            ("POL-1001", "Sara Ahmed", "sara@email.com", "0300-1234567", "Gold", 500000, "user123"),
            ("POL-1002", "Ali Raza", "ali@email.com", "0311-9876543", "Silver", 250000, "user123"),
            ("POL-1003", "Fatima Malik", "fatima@email.com", "0333-5551234", "Platinum", 1000000, "user123"),
        ]
        today = str(date.today())
        cur.executemany("""
        INSERT INTO Policyholder(policy_number, name, email, phone, plan, coverage_limit, password, created_date)
        VALUES(?,?,?,?,?,?,?,?)
        """, [(*p, today) for p in policyholders])

    conn.commit()
    conn.close()


init_db()


# ─────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────

def generate_claim_number():
    return "CLM-" + date.today().strftime("%Y%m%d") + "-" + ''.join(random.choices(string.digits, k=4))


def calculate_fraud_score(claim_amount, policy_limit, treatment, hospital_code):
    """
    Simple rule-based fraud risk scoring (0-100).
    Rules:
      - Claim > 80% of policy limit → +40 pts
      - Claim > policy limit        → +60 pts
      - Round-number amount (e.g. 50000, 100000) → +15 pts
      - Keyword suspicion in treatment → +20 pts
      - High-frequency hospital (placeholder) → +10 pts
    """
    score = 0

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT coverage_limit FROM Policyholder WHERE policy_number IN "
                "(SELECT policy_number FROM Claim WHERE hospital_code=? ORDER BY id DESC LIMIT 1)",
                (hospital_code,))
    # Use passed policy_limit directly
    conn.close()

    ratio = claim_amount / policy_limit if policy_limit > 0 else 0
    if ratio > 1.0:
        score += 60
    elif ratio > 0.8:
        score += 40
    elif ratio > 0.6:
        score += 20

    if claim_amount % 10000 == 0 or claim_amount % 5000 == 0:
        score += 15

    suspicious_keywords = ["cosmetic", "luxury", "unspecified", "misc", "other"]
    if any(kw in treatment.lower() for kw in suspicious_keywords):
        score += 20

    # Count recent claims from same hospital in last 30 days
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM Claim WHERE hospital_code=? AND submission_date >= date('now','-30 days')",
                (hospital_code,))
    freq = cur.fetchone()[0]
    conn.close()
    if freq > 10:
        score += 10

    score = min(score, 100)

    if score >= 60:
        flag = "High"
    elif score >= 30:
        flag = "Medium"
    else:
        flag = "Low"

    return score, flag


def log_audit(action, performed_by, claim_number, details):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO AuditLog(action, performed_by, claim_number, timestamp, details)
    VALUES(?,?,?,?,?)
    """, (action, performed_by, claim_number, str(datetime.now().strftime("%Y-%m-%d %H:%M:%S")), details))
    conn.commit()
    conn.close()


# ─────────────────────────────────────────────
#  HOME / LOGIN ROUTER
# ─────────────────────────────────────────────

@app.route("/")
def home():
    return redirect("/login")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        role     = request.form["role"]
        username = request.form["username"].strip()
        password = request.form["password"].strip()
        conn = get_db()
        cur  = conn.cursor()

        if role == "officer":
            cur.execute("SELECT * FROM Officer WHERE (employee_id=? OR email=?) AND password=?",
                        (username, username, password))
            user = cur.fetchone()
            if user:
                session["user"] = user["name"]
                session["role"] = "officer"
                session["uid"]  = user["employee_id"]
                conn.close()
                return redirect("/officer/dashboard")

        elif role == "hospital":
            cur.execute("SELECT * FROM Hospital WHERE (hospital_code=? OR email=?) AND password=?",
                        (username, username, password))
            user = cur.fetchone()
            if user:
                session["user"] = user["name"]
                session["role"] = "hospital"
                session["uid"]  = user["hospital_code"]
                conn.close()
                return redirect("/hospital/dashboard")

        elif role == "policyholder":
            cur.execute("SELECT * FROM Policyholder WHERE (policy_number=? OR email=?) AND password=?",
                        (username, username, password))
            user = cur.fetchone()
            if user:
                session["user"] = user["name"]
                session["role"] = "policyholder"
                session["uid"]  = user["policy_number"]
                conn.close()
                return redirect("/policyholder/dashboard")

        conn.close()
        flash("Invalid credentials. Please try again.")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ─────────────────────────────────────────────
#  HOSPITAL ROUTES
# ─────────────────────────────────────────────

@app.route("/hospital/dashboard")
def hospital_dashboard():
    if session.get("role") != "hospital":
        return redirect("/login")
    conn = get_db()
    cur  = conn.cursor()
    code = session["uid"]

    cur.execute("SELECT COUNT(*) FROM Claim WHERE hospital_code=?", (code,))
    total = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM Claim WHERE hospital_code=? AND status='Approved'", (code,))
    approved = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM Claim WHERE hospital_code=? AND status='Pending'", (code,))
    pending = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM Claim WHERE hospital_code=? AND status='Rejected'", (code,))
    rejected = cur.fetchone()[0]
    cur.execute("SELECT * FROM Claim WHERE hospital_code=? ORDER BY id DESC LIMIT 5", (code,))
    recent = cur.fetchall()
    conn.close()
    return render_template("hospital_dashboard.html",
                           total=total, approved=approved,
                           pending=pending, rejected=rejected,
                           recent=recent)


@app.route("/hospital/submit_claim", methods=["GET", "POST"])
def submit_claim():
    if session.get("role") != "hospital":
        return redirect("/login")

    if request.method == "POST":
        policy_number = request.form["policy_number"].strip()
        treatment     = request.form["treatment"].strip()
        claim_amount  = float(request.form["claim_amount"])
        documents     = request.form.get("documents", "").strip()
        hospital_code = session["uid"]

        conn = get_db()
        cur  = conn.cursor()

        # Validate policy
        cur.execute("SELECT * FROM Policyholder WHERE policy_number=?", (policy_number,))
        policy = cur.fetchone()

        if not policy:
            flash("Policy number not found. Please verify.")
            conn.close()
            return redirect("/hospital/submit_claim")

        if claim_amount > policy["coverage_limit"]:
            flash(f"Claim amount exceeds coverage limit of PKR {policy['coverage_limit']:,.0f}.")

        fraud_score, fraud_flag = calculate_fraud_score(
            claim_amount, policy["coverage_limit"], treatment, hospital_code
        )

        claim_number = generate_claim_number()
        today = str(date.today())

        cur.execute("""
        INSERT INTO Claim(claim_number, policy_number, hospital_code, treatment,
                          claim_amount, submission_date, documents,
                          fraud_score, fraud_flag)
        VALUES(?,?,?,?,?,?,?,?,?)
        """, (claim_number, policy_number, hospital_code, treatment,
              claim_amount, today, documents, fraud_score, fraud_flag))

        conn.commit()
        conn.close()

        log_audit("Claim Submitted", session["user"], claim_number,
                  f"Amount: PKR {claim_amount:,.0f} | Fraud: {fraud_flag} ({fraud_score})")

        flash(f"Claim {claim_number} submitted successfully! Fraud Risk: {fraud_flag}")
        return redirect("/hospital/my_claims")

    return render_template("submit_claim.html")


@app.route("/hospital/my_claims")
def hospital_claims():
    if session.get("role") != "hospital":
        return redirect("/login")
    conn = get_db()
    cur  = conn.cursor()
    cur.execute("""
    SELECT c.*, p.name as policyholder_name
    FROM Claim c
    JOIN Policyholder p ON c.policy_number = p.policy_number
    WHERE c.hospital_code=?
    ORDER BY c.id DESC
    """, (session["uid"],))
    claims = cur.fetchall()
    conn.close()
    return render_template("hospital_claims.html", claims=claims)


@app.route("/hospital/verify_policy", methods=["GET", "POST"])
def verify_policy():
    if session.get("role") != "hospital":
        return redirect("/login")
    policy = None
    if request.method == "POST":
        pnum = request.form["policy_number"].strip()
        conn = get_db()
        cur  = conn.cursor()
        cur.execute("SELECT * FROM Policyholder WHERE policy_number=?", (pnum,))
        policy = cur.fetchone()
        conn.close()
        if not policy:
            flash("Policy not found.")
    return render_template("verify_policy.html", policy=policy)


# ─────────────────────────────────────────────
#  INSURANCE OFFICER ROUTES
# ─────────────────────────────────────────────

@app.route("/officer/dashboard")
def officer_dashboard():
    if session.get("role") != "officer":
        return redirect("/login")
    conn = get_db()
    cur  = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM Claim")
    total = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM Claim WHERE status='Pending'")
    pending = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM Claim WHERE status='Approved'")
    approved = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM Claim WHERE status='Rejected'")
    rejected = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM Claim WHERE fraud_flag='High'")
    high_fraud = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM Policyholder")
    total_policies = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM Hospital")
    total_hospitals = cur.fetchone()[0]

    # Recent high-fraud claims
    cur.execute("""
    SELECT c.*, p.name as policyholder_name, h.name as hospital_name
    FROM Claim c
    JOIN Policyholder p ON c.policy_number = p.policy_number
    JOIN Hospital h ON c.hospital_code = h.hospital_code
    WHERE c.fraud_flag='High'
    ORDER BY c.id DESC LIMIT 5
    """)
    flagged = cur.fetchall()

    conn.close()
    return render_template("officer_dashboard.html",
                           total=total, pending=pending,
                           approved=approved, rejected=rejected,
                           high_fraud=high_fraud,
                           total_policies=total_policies,
                           total_hospitals=total_hospitals,
                           flagged=flagged)


@app.route("/officer/claims")
def officer_claims():
    if session.get("role") != "officer":
        return redirect("/login")
    status_filter = request.args.get("status", "All")
    fraud_filter  = request.args.get("fraud", "All")
    conn = get_db()
    cur  = conn.cursor()

    query = """
    SELECT c.*, p.name as policyholder_name, h.name as hospital_name
    FROM Claim c
    JOIN Policyholder p ON c.policy_number = p.policy_number
    JOIN Hospital h ON c.hospital_code = h.hospital_code
    WHERE 1=1
    """
    params = []
    if status_filter != "All":
        query += " AND c.status=?"
        params.append(status_filter)
    if fraud_filter != "All":
        query += " AND c.fraud_flag=?"
        params.append(fraud_filter)
    query += " ORDER BY c.id DESC"

    cur.execute(query, params)
    claims = cur.fetchall()
    conn.close()
    return render_template("officer_claims.html", claims=claims,
                           status_filter=status_filter, fraud_filter=fraud_filter)


@app.route("/officer/review/<claim_number>", methods=["GET", "POST"])
def review_claim(claim_number):
    if session.get("role") != "officer":
        return redirect("/login")
    conn = get_db()
    cur  = conn.cursor()

    if request.method == "POST":
        action = request.form["action"]
        notes  = request.form.get("notes", "").strip()
        today  = str(date.today())

        cur.execute("""
        UPDATE Claim SET status=?, officer_notes=?, reviewed_by=?, reviewed_date=?
        WHERE claim_number=?
        """, (action, notes, session["user"], today, claim_number))
        conn.commit()

        log_audit(f"Claim {action}", session["user"], claim_number, notes)
        flash(f"Claim {claim_number} has been {action}.")
        conn.close()
        return redirect("/officer/claims")

    cur.execute("""
    SELECT c.*, p.name as policyholder_name, p.plan, p.coverage_limit,
           h.name as hospital_name, h.city
    FROM Claim c
    JOIN Policyholder p ON c.policy_number = p.policy_number
    JOIN Hospital h ON c.hospital_code = h.hospital_code
    WHERE c.claim_number=?
    """, (claim_number,))
    claim = cur.fetchone()
    conn.close()
    return render_template("review_claim.html", claim=claim)


@app.route("/officer/policyholders")
def officer_policyholders():
    if session.get("role") != "officer":
        return redirect("/login")
    conn = get_db()
    cur  = conn.cursor()
    cur.execute("SELECT * FROM Policyholder ORDER BY id DESC")
    data = cur.fetchall()
    conn.close()
    return render_template("officer_policyholders.html", data=data)


@app.route("/officer/hospitals")
def officer_hospitals():
    if session.get("role") != "officer":
        return redirect("/login")
    conn = get_db()
    cur  = conn.cursor()
    cur.execute("SELECT * FROM Hospital ORDER BY id")
    data = cur.fetchall()
    conn.close()
    return render_template("officer_hospitals.html", data=data)


@app.route("/officer/audit")
def audit_log():
    if session.get("role") != "officer":
        return redirect("/login")
    conn = get_db()
    cur  = conn.cursor()
    cur.execute("SELECT * FROM AuditLog ORDER BY id DESC")
    logs = cur.fetchall()
    conn.close()
    return render_template("audit_log.html", logs=logs)


# ─────────────────────────────────────────────
#  POLICYHOLDER ROUTES
# ─────────────────────────────────────────────

@app.route("/policyholder/dashboard")
def policyholder_dashboard():
    if session.get("role") != "policyholder":
        return redirect("/login")
    conn = get_db()
    cur  = conn.cursor()
    pnum = session["uid"]

    cur.execute("SELECT * FROM Policyholder WHERE policy_number=?", (pnum,))
    policy = cur.fetchone()

    cur.execute("SELECT COUNT(*) FROM Claim WHERE policy_number=?", (pnum,))
    total = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM Claim WHERE policy_number=? AND status='Approved'", (pnum,))
    approved = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM Claim WHERE policy_number=? AND status='Pending'", (pnum,))
    pending = cur.fetchone()[0]
    cur.execute("SELECT SUM(claim_amount) FROM Claim WHERE policy_number=? AND status='Approved'", (pnum,))
    used = cur.fetchone()[0] or 0

    cur.execute("""
    SELECT c.*, h.name as hospital_name
    FROM Claim c
    JOIN Hospital h ON c.hospital_code = h.hospital_code
    WHERE c.policy_number=?
    ORDER BY c.id DESC
    """, (pnum,))
    claims = cur.fetchall()

    conn.close()
    return render_template("policyholder_dashboard.html",
                           policy=policy, total=total,
                           approved=approved, pending=pending,
                           used=used, claims=claims)


# ─────────────────────────────────────────────
#  API – policy lookup (used in submit form)
# ─────────────────────────────────────────────

@app.route("/api/policy/<pnum>")
def api_policy(pnum):
    if session.get("role") != "hospital":
        return jsonify({"error": "unauthorized"})
    conn = get_db()
    cur  = conn.cursor()
    cur.execute("SELECT policy_number, name, plan, coverage_limit FROM Policyholder WHERE policy_number=?", (pnum,))
    row = cur.fetchone()
    conn.close()
    if row:
        return jsonify(dict(row))
    return jsonify({"error": "not found"})


# ─────────────────────────────────────────────
#  REGISTER NEW POLICYHOLDER (public + officer)
# ─────────────────────────────────────────────

PLAN_LIMITS = {
    "Silver":   250000,
    "Gold":     500000,
    "Platinum": 1000000,
}

def generate_policy_number():
    conn = get_db()
    cur  = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM Policyholder")
    count = cur.fetchone()[0]
    conn.close()
    return f"POL-{2000 + count + 1}"


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name     = request.form["name"].strip()
        email    = request.form["email"].strip()
        phone    = request.form["phone"].strip()
        plan     = request.form["plan"]
        password = request.form["password"].strip()
        confirm  = request.form["confirm"].strip()

        if password != confirm:
            flash("Passwords do not match.")
            return redirect("/register")
        if len(password) < 6:
            flash("Password must be at least 6 characters.")
            return redirect("/register")

        conn = get_db()
        cur  = conn.cursor()
        cur.execute("SELECT id FROM Policyholder WHERE email=?", (email,))
        if cur.fetchone():
            flash("An account with this email already exists.")
            conn.close()
            return redirect("/register")

        policy_number = generate_policy_number()
        coverage      = PLAN_LIMITS.get(plan, 250000)
        today         = str(date.today())

        cur.execute("""
        INSERT INTO Policyholder(policy_number, name, email, phone, plan, coverage_limit, password, created_date)
        VALUES(?,?,?,?,?,?,?,?)
        """, (policy_number, name, email, phone, plan, coverage, password, today))
        conn.commit()
        conn.close()

        flash(f"Account created! Your Policy Number is {policy_number}. Please login.")
        return redirect("/login")

    return render_template("register.html")


@app.route("/officer/add_policyholder", methods=["GET", "POST"])
def officer_add_policyholder():
    if session.get("role") != "officer":
        return redirect("/login")

    if request.method == "POST":
        name     = request.form["name"].strip()
        email    = request.form["email"].strip()
        phone    = request.form["phone"].strip()
        plan     = request.form["plan"]
        password = request.form["password"].strip()

        conn = get_db()
        cur  = conn.cursor()
        cur.execute("SELECT id FROM Policyholder WHERE email=?", (email,))
        if cur.fetchone():
            flash("A policyholder with this email already exists.")
            conn.close()
            return redirect("/officer/add_policyholder")

        policy_number = generate_policy_number()
        coverage      = PLAN_LIMITS.get(plan, 250000)
        today         = str(date.today())

        cur.execute("""
        INSERT INTO Policyholder(policy_number, name, email, phone, plan, coverage_limit, password, created_date)
        VALUES(?,?,?,?,?,?,?,?)
        """, (policy_number, name, email, phone, plan, coverage, password, today))
        conn.commit()
        conn.close()

        flash(f"Policyholder added! Policy Number: {policy_number}")
        return redirect("/officer/policyholders")

    return render_template("add_policyholder.html")


@app.route("/officer/delete_policyholder/<int:pid>")
def delete_policyholder(pid):
    if session.get("role") != "officer":
        return redirect("/login")
    conn = get_db()
    cur  = conn.cursor()
    cur.execute("DELETE FROM Policyholder WHERE id=?", (pid,))
    conn.commit()
    conn.close()
    flash("Policyholder removed.")
    return redirect("/officer/policyholders")


if __name__ == "__main__":
    app.run(debug=True)
