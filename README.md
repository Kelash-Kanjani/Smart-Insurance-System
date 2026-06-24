# 🏥 Smart Health Insurance Claim Processing & Fraud Detection System
### k2-project

---

## Setup

1. Install dependency:
   ```
   pip install flask
   ```

2. Run the application:
   ```
   python app.py
   ```

3. Open browser: **http://127.0.0.1:5000**

---

## Demo Login Credentials

| Role | Username / ID | Password |
|------|--------------|----------|
| Insurance Officer | `OFC001` | `admin123` |
| Hospital (Aga Khan) | `H001` | `hosp123` |
| Hospital (Shifa) | `H002` | `hosp123` |
| Hospital (Services) | `H003` | `hosp123` |
| Policyholder (Sara Ahmed) | `POL-1001` | `user123` |
| Policyholder (Ali Raza) | `POL-1002` | `user123` |
| Policyholder (Fatima Malik) | `POL-1003` | `user123` |

---

## System Features

### ✅ All Requirements Covered

| Requirement | Implemented |
|---|---|
| Online claim submission | ✅ Hospital submit_claim form |
| Policy coverage validation | ✅ Live policy lookup + eligibility check |
| Fraud risk scoring | ✅ Rule-based scoring (0–100) |
| Claim approval / rejection workflow | ✅ Officer review screen |
| Role-based dashboards | ✅ Separate for Officer / Hospital / Policyholder |
| Claim tracking for policyholders | ✅ Policyholder dashboard with history |
| Notifications & alerts | ✅ Flash messages on all actions |
| Audit trail & reporting | ✅ Full audit log page |
| Request additional information | ✅ Officer can send info request |
| Secure role-based access | ✅ Session-based access control |
| Enter key to submit forms | ✅ All forms support Enter key |
| Auto-expiry / validation | ✅ Exceeds-limit warning, fraud flag |

---

## Fraud Scoring Logic

```
Claim > 100% of coverage limit  →  +60 pts
Claim > 80% of coverage limit   →  +40 pts
Claim > 60% of coverage limit   →  +20 pts
Round number (50000, 100000...) →  +15 pts
Vague treatment keyword         →  +20 pts
Hospital > 10 claims/30 days    →  +10 pts
─────────────────────────────────────────
Score ≥ 60  →  🚨 HIGH RISK
Score 30-59 →  ⚠️  MEDIUM RISK
Score < 30  →  ✅  LOW RISK
```

---

## Project Structure

```
k2-project/
├── app.py                              ← Flask application (all routes + logic)
├── insurance.db                        ← SQLite database (auto-created)
├── README.md
├── static/
│   └── style.css                       ← Full custom CSS (Sora + Plus Jakarta Sans)
└── templates/
    ├── base.html                       ← Shared layout (sidebar + topbar)
    ├── login.html                      ← Role-selector login page
    ├── officer_dashboard.html          ← Insurance officer main dashboard
    ├── officer_claims.html             ← All claims with filter
    ├── review_claim.html               ← Detailed claim review + decision
    ├── officer_policyholders.html      ← Policyholder management
    ├── officer_hospitals.html          ← Hospital management
    ├── audit_log.html                  ← Complete audit trail
    ├── hospital_dashboard.html         ← Hospital main dashboard
    ├── submit_claim.html               ← Claim submission form
    ├── hospital_claims.html            ← Hospital's submitted claims
    ├── verify_policy.html              ← Policy verification tool
    └── policyholder_dashboard.html     ← Policyholder claim tracking
```
