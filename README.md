# Sales Prediction Dashboard

A Streamlit sales prediction dashboard with Firebase Authentication, Cloud Firestore persistence, and a standalone Admin Panel.

## Apps in this repo
- **`app.py`** — Customer-facing dashboard with Sign In / Sign Up (Firebase Auth), CSV/Excel upload, per-user Firestore persistence, charts, and Linear Regression next-month forecast.
- **`admin_app.py`** — Standalone Admin Panel (designed to run on separate hosting) showing registered customers, login counts/timestamps, uploaded sales datasets, and CSV export.

## Features
- Firebase Email/Password Sign In & Sign Up (`firebase_auth.py`), recording customer profiles and login logs in Cloud Firestore (`firebase_db.py`).
- KPI cards for total sales, average monthly sales, best sales month, and next-month prediction.
- CSV and Excel upload (`Month` + `Sales` columns; `Date` + `Revenue` are also accepted).
- Built-in sample dataset fallback.
- Separate actual-sales history and actual-vs-forecast charts.
- Monthly sales records table.
- Linear Regression forecast based on the order of the uploaded monthly records.

## Firebase Setup (`sales-prediction-36227`)
1. In Firebase Console:
   - Enable **Authentication → Sign-in method → Email/Password**.
   - Enable **Build → Firestore Database**.
   - Download a Service Account key (**Project settings → Service accounts → Generate new private key**).
2. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill in:
   - `[firebase_web]` (`api_key` from your Firebase Web app config)
   - `[firebase]` (or `firebase_service_account_path`)
   - `[admin]` (`allowed_emails` and/or `passcode` for `admin_app.py`)

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Customer dashboard (default port 8501)
streamlit run app.py

# Admin panel on a separate port (8502)
streamlit run admin_app.py --server.port 8502
```

## Separate Hosting
You can deploy `app.py` and `admin_app.py` as two separate apps/services (for example on Streamlit Community Cloud, Cloud Run, or Render) pointing to the same Firebase project (`sales-prediction-36227`) with `.streamlit/secrets.toml` configured on each host.

## Data format

CSV or Excel file with two columns:

| Month | Sales |
|---|---:|
| January | 52000 |
| February | 58000 |

Sales values should be numeric and non-negative. Upload at least two records for a forecast.

## Prediction method

The app fits a scikit-learn `LinearRegression` model using the chronological record index (0, 1, 2, ...) as the input and sales as the target. It predicts the next index and rounds the estimate to the nearest ₹500 for readability. This is a simple educational trend forecast, not a guarantee of future sales.
