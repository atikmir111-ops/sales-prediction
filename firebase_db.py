import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import firebase_admin
import pandas as pd
import streamlit as st
from firebase_admin import credentials, firestore

COLLECTION_NAME = "sales_dashboard"
DOCUMENT_ID = "current"
FORECASTS_COLLECTION = "sales_forecasts"
CUSTOMERS_COLLECTION = "customers"
LOGIN_LOGS_COLLECTION = "login_logs"


def _load_credential() -> Optional[credentials.Certificate]:
    """Load Firebase service account credentials from Streamlit secrets or env var."""
    try:
        if "firebase" in st.secrets:
            cred_info = dict(st.secrets["firebase"])
            private_key = cred_info.get("private_key", "")
            if (
                not private_key
                or "YOUR_PRIVATE_KEY" in str(private_key)
                or "YOUR_PRIVATE_KEY_ID" in str(cred_info.get("private_key_id", ""))
            ):
                return None
            if isinstance(private_key, str):
                cred_info["private_key"] = private_key.replace("\\n", "\n")
            return credentials.Certificate(cred_info)

        secret_path = st.secrets.get("firebase_service_account_path")
    except Exception:
        secret_path = None

    cred_path = secret_path or os.environ.get("FIREBASE_SERVICE_ACCOUNT_PATH")
    if cred_path:
        resolved = Path(cred_path).expanduser()
        if not resolved.is_absolute():
            resolved = Path(__file__).resolve().parent / resolved
        if resolved.is_file():
            return credentials.Certificate(str(resolved))

    return None


@st.cache_resource
def get_firestore_client() -> Optional[firestore.Client]:
    """Initialize Firebase Admin SDK once and return a Firestore client, or None if unconfigured."""
    cred = _load_credential()
    if cred is None:
        return None

    if not firebase_admin._apps:
        firebase_admin.initialize_app(cred)

    return firestore.client()


def _sales_doc_ref(client: firestore.Client, uid: Optional[str] = None):
    if uid:
        return (
            client.collection(CUSTOMERS_COLLECTION)
            .document(uid)
            .collection("sales_data")
            .document(DOCUMENT_ID)
        )
    return client.collection(COLLECTION_NAME).document(DOCUMENT_ID)


def record_customer_login(
    uid: str,
    email: str,
    full_name: str = "",
    business_name: str = "",
    is_signup: bool = False,
) -> Tuple[bool, Optional[str]]:
    """Create or update the customer's profile in Firestore and append a login log entry."""
    ok, err, _ = record_customer_login_and_profile(
        uid=uid,
        email=email,
        full_name=full_name,
        business_name=business_name,
        is_signup=is_signup,
    )
    return ok, err


def record_customer_login_and_profile(
    uid: str,
    email: str,
    full_name: str = "",
    business_name: str = "",
    is_signup: bool = False,
) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """Create/update customer profile, append login log, and return resolved profile in one read."""
    client = get_firestore_client()
    if client is None:
        return False, "Firebase Firestore is not configured.", {}

    try:
        customer_ref = client.collection(CUSTOMERS_COLLECTION).document(uid)
        existing = customer_ref.get()
        existing_data = (existing.to_dict() or {}) if existing.exists else {}

        resolved_name = (
            full_name.strip()
            or str(existing_data.get("full_name") or "").strip()
            or email.split("@")[0]
        )
        resolved_business = (
            business_name.strip()
            or str(existing_data.get("business_name") or "").strip()
        )

        payload: Dict[str, Any] = {
            "uid": uid,
            "email": email,
            "status": "active",
            "last_login_at": firestore.SERVER_TIMESTAMP,
            "login_count": firestore.Increment(1),
        }
        if full_name.strip():
            payload["full_name"] = full_name.strip()
        elif not existing.exists:
            payload["full_name"] = resolved_name

        if business_name.strip():
            payload["business_name"] = business_name.strip()

        if is_signup or not existing.exists:
            payload["created_at"] = firestore.SERVER_TIMESTAMP

        customer_ref.set(payload, merge=True)

        client.collection(LOGIN_LOGS_COLLECTION).add(
            {
                "uid": uid,
                "email": email,
                "full_name": resolved_name,
                "event_type": "signup" if is_signup else "login",
                "logged_in_at": firestore.SERVER_TIMESTAMP,
            }
        )
        return (
            True,
            None,
            {"full_name": resolved_name, "business_name": resolved_business},
        )
    except Exception as exc:
        return False, str(exc), {}


def get_customer_profile(uid: str) -> Optional[Dict[str, Any]]:
    """Fetch a single customer document from Firestore."""
    client = get_firestore_client()
    if client is None or not uid:
        return None
    try:
        doc = client.collection(CUSTOMERS_COLLECTION).document(uid).get()
        return doc.to_dict() if doc.exists else None
    except Exception:
        return None


def load_sales_from_firebase(uid: Optional[str] = None) -> Optional[pd.DataFrame]:
    """Load saved sales records from Firestore if configured and present."""
    client = get_firestore_client()
    if client is None:
        return None

    doc = _sales_doc_ref(client, uid).get()
    if not doc.exists:
        return None

    data = doc.to_dict() or {}
    records = data.get("records")
    if not records:
        return None

    df = pd.DataFrame(records)
    required = {"Month", "Month_Abbr", "Sales"}
    if not required.issubset(df.columns):
        return None

    df["Sales"] = pd.to_numeric(df["Sales"], errors="coerce")
    df = df.dropna(subset=["Month", "Sales"]).reset_index(drop=True)
    return df[["Month", "Month_Abbr", "Sales"]] if not df.empty else None


def save_sales_to_firebase(
    df: pd.DataFrame, source_name: Optional[str] = None, uid: Optional[str] = None
) -> Tuple[bool, Optional[str]]:
    """Persist cleaned monthly sales records to Firestore."""
    client = get_firestore_client()
    if client is None:
        return False, "Firebase is not configured."

    try:
        records = [
            {
                "Month": str(row["Month"]),
                "Month_Abbr": str(row["Month_Abbr"]),
                "Sales": float(row["Sales"]),
            }
            for _, row in df.iterrows()
        ]
        total_sales = float(df["Sales"].sum()) if len(df) else 0.0
        payload: Dict[str, Any] = {
            "records": records,
            "record_count": len(records),
            "total_sales": total_sales,
            "updated_at": firestore.SERVER_TIMESTAMP,
        }
        if source_name:
            payload["source_name"] = source_name

        _sales_doc_ref(client, uid).set(payload, merge=True)

        if uid:
            summary: Dict[str, Any] = {
                "record_count": len(records),
                "total_sales": total_sales,
                "last_upload_at": firestore.SERVER_TIMESTAMP,
            }
            if source_name:
                summary["last_source_name"] = source_name
            client.collection(CUSTOMERS_COLLECTION).document(uid).set(summary, merge=True)

        return True, None
    except Exception as exc:
        return False, str(exc)


def save_forecast_to_firebase(
    next_month: str,
    predicted_sales: float,
    previous_sales: float,
    expected_change_pct: float,
    uid: Optional[str] = None,
) -> Tuple[bool, Optional[str]]:
    """Persist the latest next-month forecast summary and append to forecast history."""
    client = get_firestore_client()
    if client is None:
        return False, "Firebase is not configured."

    try:
        forecast_data: Dict[str, Any] = {
            "next_month": str(next_month),
            "predicted_sales": float(predicted_sales),
            "previous_sales": float(previous_sales),
            "expected_change_pct": float(expected_change_pct),
            "created_at": firestore.SERVER_TIMESTAMP,
        }
        if uid:
            forecast_data["uid"] = uid

        _sales_doc_ref(client, uid).set(
            {"latest_forecast": forecast_data, "updated_at": firestore.SERVER_TIMESTAMP},
            merge=True,
        )
        if uid:
            client.collection(CUSTOMERS_COLLECTION).document(uid).set(
                {"latest_forecast": forecast_data, "last_forecast_at": firestore.SERVER_TIMESTAMP},
                merge=True,
            )
        client.collection(FORECASTS_COLLECTION).add(forecast_data)
        return True, None
    except Exception as exc:
        return False, str(exc)


def reset_sales_in_firebase(uid: Optional[str] = None) -> Tuple[bool, Optional[str]]:
    """Delete persisted sales data and forecast summary for the given customer (or default doc)."""
    client = get_firestore_client()
    if client is None:
        return False, "Firebase is not configured."

    try:
        _sales_doc_ref(client, uid).delete()

        if uid:
            client.collection(CUSTOMERS_COLLECTION).document(uid).set(
                {
                    "record_count": 0,
                    "total_sales": 0.0,
                    "latest_forecast": firestore.DELETE_FIELD,
                    "last_source_name": firestore.DELETE_FIELD,
                    "last_upload_at": firestore.DELETE_FIELD,
                    "last_forecast_at": firestore.DELETE_FIELD,
                },
                merge=True,
            )
            batch = client.batch()
            ops = 0
            for fc_doc in (
                client.collection(FORECASTS_COLLECTION).where("uid", "==", uid).stream()
            ):
                batch.delete(fc_doc.reference)
                ops += 1
                if ops >= 450:
                    batch.commit()
                    batch = client.batch()
                    ops = 0
            if ops > 0:
                batch.commit()

        return True, None
    except Exception as exc:
        return False, str(exc)


def list_customers() -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """List all registered/logged-in customers from Firestore for the admin panel."""
    client = get_firestore_client()
    if client is None:
        return [], "Firebase Firestore is not configured."

    try:
        docs = client.collection(CUSTOMERS_COLLECTION).stream()
        rows: List[Dict[str, Any]] = []
        for doc in docs:
            item = doc.to_dict() or {}
            item.setdefault("uid", doc.id)
            rows.append(item)

        rows.sort(
            key=lambda r: r.get("last_login_at").timestamp()
            if hasattr(r.get("last_login_at"), "timestamp")
            else 0.0,
            reverse=True,
        )
        return rows, None
    except Exception as exc:
        return [], str(exc)


def list_recent_logins(limit: int = 100) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """List recent customer login/signup events from Firestore."""
    client = get_firestore_client()
    if client is None:
        return [], "Firebase Firestore is not configured."

    try:
        query = (
            client.collection(LOGIN_LOGS_COLLECTION)
            .order_by("logged_in_at", direction=firestore.Query.DESCENDING)
            .limit(limit)
        )
        rows = [doc.to_dict() or {} for doc in query.stream()]
        return rows, None
    except Exception as exc:
        return [], str(exc)


def list_recent_forecasts(limit: int = 100) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """List recent generated forecasts from Firestore."""
    client = get_firestore_client()
    if client is None:
        return [], "Firebase Firestore is not configured."

    try:
        query = (
            client.collection(FORECASTS_COLLECTION)
            .order_by("created_at", direction=firestore.Query.DESCENDING)
            .limit(limit)
        )
        rows = [doc.to_dict() or {} for doc in query.stream()]
        return rows, None
    except Exception as exc:
        return [], str(exc)
