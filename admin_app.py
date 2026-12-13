from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta, timezone
import hmac
import html
import os
from typing import Any, Dict, List, Optional
try:
    from zoneinfo import ZoneInfo
except ImportError:
    ZoneInfo = None  # type: ignore[assignment]

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from firebase_auth import (
    brand_logo_img_html,
    create_session_token,
    get_cookie_value,
    get_firebase_web_api_key,
    get_logo_icon_path,
    inject_auth_split_styles,
    inject_global_loader_styles,
    render_auth_visual_panel,
    restore_session_from_browser,
    restore_session_from_cookie,
    revoke_session_token,
    sign_in_with_email,
    sync_browser_cookie,
)
from firebase_db import (
    get_firestore_client,
    list_customers,
    list_recent_forecasts,
    list_recent_logins,
    load_sales_from_firebase,
)

st.set_page_config(
    page_title="Admin Panel — Sales Prediction Dashboard",
    page_icon=get_logo_icon_path("🛡️"),
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_global_loader_styles()

st.html("""
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
:root {
    --bg-main: #f6f9fd;
    --card-bg: #ffffff;
    --border-color: #e3eaf3;
    --navy: #192f55;
    --navy-light: #304767;
    --muted: #8293ad;
    --subtle: #7185a3;
    --blue: #4d7fff;
    --blue-dark: #3265df;
    --green: #0ba56a;
}
* {
    -webkit-font-smoothing: antialiased !important;
    -moz-osx-font-smoothing: grayscale !important;
}
html, body, .stApp, .stMarkdown, p, span:not([data-testid="stIconMaterial"]):not([class*="material-symbols"]), div, h1, h2, h3, h4, h5, h6, button, input, select, textarea, label, td, th {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}
[data-testid="stIconMaterial"], [class*="material-symbols"] {
    font-family: 'Material Symbols Rounded', 'Material Symbols Outlined', sans-serif !important;
}
.stApp {
    background-color: var(--bg-main) !important;
    color: var(--navy) !important;
}
.block-container {
    max-width: 1420px !important;
    padding: 1.8rem 2.2rem 3rem !important;
}
header[data-testid="stHeader"] { background: transparent !important; }
#MainMenu, footer { visibility: hidden; height: 0; }

/* Hide zero-height auth cookie helper iframe without blocking script execution */
div[data-testid="stElementContainer"]:has(iframe[height="0"]),
div[data-testid="stElementContainer"]:has(iframe[src*="spd_auth_storage"]),
div[data-testid="stElementContainer"]:has(iframe[title*="spd_auth_storage"]) {
    position: absolute !important;
    width: 0 !important;
    height: 0 !important;
    overflow: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
    margin: 0 !important;
    padding: 0 !important;
}

/* Left Drawer (Sidebar) */
section[data-testid="stSidebar"] {
    background: #ffffff !important;
    border-right: 1px solid var(--border-color) !important;
    min-width: 268px !important;
    max-width: 268px !important;
    width: 268px !important;
}
[data-testid="stSidebarHeader"],
[data-testid="stSidebarCollapseButton"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"] {
    display: none !important;
}
section[data-testid="stSidebar"] > div:first-child {
    padding: 1.4rem 1rem 1.5rem !important;
}
section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"] {
    gap: 8px !important;
}
section[data-testid="stSidebar"] div[data-testid="stMarkdownContainer"] {
    margin-bottom: 0 !important;
}

/* Rectangular Drawer Tab Buttons */
section[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"],
section[data-testid="stSidebar"] button[kind="primary"] {
    background: var(--blue) !important;
    color: #ffffff !important;
    border: none !important;
    border-radius: 10px !important;
    padding: 9px 12px !important;
    min-height: 40px !important;
    font-size: 13.5px !important;
    font-weight: 600 !important;
    justify-content: flex-start !important;
    text-align: left !important;
    box-shadow: 0 6px 16px rgba(77, 127, 255, 0.22) !important;
    transition: all 0.15s ease !important;
}
section[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"]:hover,
section[data-testid="stSidebar"] button[kind="primary"]:hover {
    background: var(--blue-dark) !important;
}
section[data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"],
section[data-testid="stSidebar"] button[kind="secondary"] {
    background: #ffffff !important;
    color: var(--navy-light) !important;
    border: 1px solid #e9eff7 !important;
    border-radius: 10px !important;
    padding: 9px 12px !important;
    min-height: 40px !important;
    font-size: 13.5px !important;
    font-weight: 500 !important;
    justify-content: flex-start !important;
    text-align: left !important;
    box-shadow: none !important;
    transition: all 0.15s ease !important;
}
section[data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"]:hover,
section[data-testid="stSidebar"] button[kind="secondary"]:hover {
    background: #f3f7ff !important;
    border-color: #d4e2ff !important;
    color: var(--blue-dark) !important;
}
section[data-testid="stSidebar"] div[class*="st-key-nav_"] button[data-testid="stBaseButton-secondary"],
section[data-testid="stSidebar"] div[class*="st-key-nav_"] button[kind="secondary"] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
}
section[data-testid="stSidebar"] div[class*="st-key-nav_"] button[data-testid="stBaseButton-secondary"]:hover,
section[data-testid="stSidebar"] div[class*="st-key-nav_"] button[kind="secondary"]:hover {
    background: #f3f7ff !important;
    border: none !important;
    color: var(--blue-dark) !important;
}

/* Main Action Buttons */
.stApp div[data-testid="stMain"] button[data-testid="stBaseButton-primary"],
.stApp div[data-testid="stMain"] button[kind="primary"] {
    background: var(--blue) !important;
    color: #ffffff !important;
    border: none !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
    font-size: 13.5px !important;
    padding: 10px 18px !important;
    box-shadow: 0 4px 12px rgba(77, 127, 255, 0.22) !important;
}
.stApp div[data-testid="stMain"] button[data-testid="stBaseButton-primary"]:hover,
.stApp div[data-testid="stMain"] button[kind="primary"]:hover {
    background: var(--blue-dark) !important;
}
.stApp div[data-testid="stMain"] div[data-testid="stDownloadButton"] button {
    background: #ffffff !important;
    color: var(--navy) !important;
    border: 1px solid #dce5f2 !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
    font-size: 13px !important;
    min-height: 40px !important;
}
.stApp div[data-testid="stMain"] div[data-testid="stDownloadButton"] button:hover {
    border-color: var(--blue) !important;
    color: var(--blue-dark) !important;
    background: #f8faff !important;
}

/* Card Containers */
div[data-testid="stVerticalBlockBorderWrapper"],
div[class*="st-key-admin_card_"] {
    background: #ffffff !important;
    border: 1px solid var(--border-color) !important;
    border-radius: 16px !important;
    padding: 22px 24px !important;
    box-shadow: 0 4px 16px rgba(29, 55, 91, 0.035) !important;
    margin-bottom: 18px !important;
    box-sizing: border-box !important;
}

/* Drawer Brand & Footer */
.drawer-brand {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 2px 4px 16px;
    margin-bottom: 14px;
    border-bottom: 1px solid var(--border-color);
}
.drawer-badge {
    width: 40px;
    height: 40px;
    border-radius: 12px;
    background: var(--blue);
    color: #ffffff;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 6px 14px rgba(77, 127, 255, 0.22);
    flex-shrink: 0;
}
.drawer-title { font-size: 15.5px; font-weight: 800; color: var(--navy); letter-spacing: -0.3px; line-height: 1.2; }
.drawer-sub { font-size: 12px; color: var(--muted); margin-top: 2px; }
.drawer-section-label {
    font-size: 11px;
    font-weight: 700;
    color: var(--muted);
    letter-spacing: 0.7px;
    text-transform: uppercase;
    margin: 4px 12px 6px;
}
.drawer-admin-card {
    background: #ffffff;
    border: 1px solid var(--border-color);
    border-radius: 12px;
    padding: 12px;
    display: flex;
    align-items: center;
    gap: 10px;
    margin-top: 8px;
    margin-bottom: 0;
}
.drawer-avatar {
    width: 34px;
    height: 34px;
    border-radius: 50%;
    background: #ffffff;
    border: 1px solid #dce5f2;
    color: var(--blue-dark);
    font-weight: 700;
    font-size: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}
.drawer-admin-name { font-size: 12.5px; font-weight: 700; color: var(--navy); line-height: 1.2; word-break: break-all; }
.drawer-admin-role { font-size: 11px; color: var(--muted); margin-top: 2px; }

/* Topbar matching app.py */
.topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 22px;
}
.brand { display: flex; align-items: center; gap: 15px; }
.brand-icon {
    width: 48px;
    height: 48px;
    border-radius: 14px;
    background: var(--blue);
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 8px 20px rgba(77, 127, 255, 0.22);
    flex-shrink: 0;
}
.brand-title { font-size: 26px; font-weight: 800; color: var(--navy); letter-spacing: -0.8px; line-height: 1.15; }
.brand-sub { font-size: 14px; color: var(--muted); margin-top: 4px; }
.live-pill {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    background: #f0fdf4;
    border: 1px solid #bbf7d0;
    color: #078b59;
    font-size: 12px;
    font-weight: 600;
    padding: 7px 14px;
    border-radius: 999px;
}
.live-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #0ba56a;
    display: inline-block;
}

/* KPI Cards matching app.py */
.kpi-card {
    background: #ffffff;
    border: 1px solid var(--border-color);
    border-radius: 16px;
    padding: 22px 24px;
    box-shadow: 0 4px 16px rgba(29, 55, 91, 0.035);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 144px;
}
.kpi-card-highlight {
    background: #ffffff;
    border: 1.5px solid #93c5fd;
}
.kpi-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
}
.kpi-title {
    font-size: 13px;
    font-weight: 600;
    color: var(--subtle);
    letter-spacing: -0.1px;
}
.kpi-icon-wrap {
    width: 38px;
    height: 38px;
    border-radius: 12px;
    background: #eef3ff;
    display: flex;
    align-items: center;
    justify-content: center;
}
.kpi-icon-blue {
    width: 38px;
    height: 38px;
    border-radius: 12px;
    background: var(--blue);
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 4px 10px rgba(77, 127, 255, 0.25);
}
.kpi-value {
    font-size: 28px;
    font-weight: 800;
    color: var(--navy);
    letter-spacing: -0.8px;
    line-height: 1.2;
}
.kpi-sub {
    font-size: 12px;
    color: var(--muted);
    margin-top: 8px;
}
.kpi-sub.green { color: var(--green); font-weight: 600; }

/* Section Headers */
.section-title { font-size: 18px; font-weight: 750; color: var(--navy); letter-spacing: -0.4px; margin: 0 0 4px 0; }
.section-sub { font-size: 13.5px; color: var(--muted); margin: 0 0 14px 0; }

/* Clean HTML Tables matching app.py's records-table */
.table-scroll { width: 100%; overflow-x: auto; }
.admin-table {
    width: 100%;
    border-collapse: collapse;
    margin-top: 6px;
}
.admin-table thead th {
    text-align: left;
    padding: 12px 16px;
    background: #f8fafc;
    font-size: 12px;
    font-weight: 600;
    color: var(--subtle);
    border-bottom: 1px solid #eef2f7;
    white-space: nowrap;
}
.admin-table thead th:first-child { border-radius: 8px 0 0 8px; }
.admin-table thead th:last-child { border-radius: 0 8px 8px 0; }
.admin-table tbody td {
    padding: 13px 16px;
    border-bottom: 1px solid #f1f5f9;
    font-size: 13.5px;
    color: #1e293b;
    vertical-align: middle;
    white-space: nowrap;
}
.admin-table tbody tr:hover { background: #f8fbff; }
.admin-table tbody tr:last-child td { border-bottom: none; }

.cust-cell { display: flex; align-items: center; gap: 10px; }
.cust-avatar {
    width: 32px;
    height: 32px;
    border-radius: 50%;
    background: #eef3ff;
    color: var(--blue-dark);
    font-size: 11.5px;
    font-weight: 700;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}
.cust-name { font-weight: 600; color: var(--navy); }
.cust-email { font-size: 12px; color: var(--muted); }

.pill {
    display: inline-block;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 11.5px;
    font-weight: 600;
}
.pill-green { background: #ecfdf5; color: #059669; border: 1px solid #bbf7d0; }
.pill-red { background: #fef2f2; color: #dc2626; border: 1px solid #fecaca; }
.pill-blue { background: #eff6ff; color: #2563eb; border: 1px solid #bfdbfe; }
.pill-gray { background: #f1f5f9; color: #64748b; border: 1px solid #e2e8f0; }

/* Inspector Summary Strip */
.inspector-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;
    margin: 12px 0 18px;
}
.inspector-box {
    background: #f8fafd;
    border: 1px solid var(--border-color);
    border-radius: 12px;
    padding: 14px 16px;
}
.inspector-label { font-size: 12px; color: var(--subtle); font-weight: 500; }
.inspector-val { font-size: 20px; font-weight: 800; color: var(--navy); margin-top: 4px; letter-spacing: -0.4px; }

.records-table { width: 100%; margin-top: 4px; }
.records-header {
    display: flex; justify-content: space-between;
    padding: 11px 16px; background: #f8fafc; border-radius: 8px;
    font-size: 12px; font-weight: 600; color: var(--subtle);
}
.record-row {
    display: flex; justify-content: space-between; align-items: center;
    padding: 12px 16px; border-bottom: 1px solid #f1f5f9;
    font-size: 13.5px;
}
.record-row:last-child { border-bottom: none; }
.row-month { color: #1e293b; font-weight: 500; }
.row-sales { color: var(--navy); font-weight: 700; }
</style>
""")


_DEFAULT_IST_TZ = timezone(timedelta(hours=5, minutes=30))


def _get_display_timezone():
    """Resolve the viewer's browser timezone via Streamlit context, defaulting to IST."""
    try:
        tz_name = st.context.timezone
        if tz_name and ZoneInfo is not None:
            return ZoneInfo(tz_name)
    except Exception:
        pass
    try:
        tz_offset = st.context.timezone_offset
        if tz_offset is not None:
            return timezone(-timedelta(minutes=int(tz_offset)))
    except Exception:
        pass
    return _DEFAULT_IST_TZ


def _format_ts(val: Any) -> str:
    if val is None:
        return "—"
    if hasattr(val, "astimezone"):
        dt = val
        if getattr(dt, "tzinfo", None) is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(_get_display_timezone()).strftime("%d %b %Y, %I:%M %p")
    if hasattr(val, "strftime"):
        return val.strftime("%d %b %Y, %I:%M %p")
    return str(val)


def _format_money(val: Any) -> str:
    try:
        num = int(round(float(val)))
    except (TypeError, ValueError):
        return "—"
    s = str(abs(num))
    if len(s) <= 3:
        formatted = s
    else:
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        groups.reverse()
        formatted = ",".join(groups) + "," + last3
    return ("-₹" if num < 0 else "₹") + formatted


def _initials(name_or_email: str) -> str:
    parts = [p for p in str(name_or_email or "").strip().split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    if parts:
        return parts[0][:2].upper()
    return "US"


def _get_admin_config() -> Dict[str, Any]:
    allowed_emails: List[str] = []
    passcode: Optional[str] = None
    try:
        if "admin" in st.secrets:
            raw_emails = st.secrets["admin"].get("allowed_emails", [])
            if isinstance(raw_emails, str):
                allowed_emails = [e.strip().lower() for e in raw_emails.split(",") if e.strip()]
            else:
                allowed_emails = [str(e).strip().lower() for e in raw_emails if str(e).strip()]
            raw_code = str(st.secrets["admin"].get("passcode", "")).strip()
            if raw_code and not raw_code.startswith("YOUR_"):
                passcode = raw_code
    except Exception:
        pass

    if not allowed_emails and os.environ.get("ADMIN_ALLOWED_EMAILS"):
        allowed_emails = [
            e.strip().lower()
            for e in os.environ["ADMIN_ALLOWED_EMAILS"].split(",")
            if e.strip()
        ]
    if not passcode and os.environ.get("ADMIN_PASSCODE"):
        passcode = os.environ["ADMIN_PASSCODE"].strip() or None

    return {"allowed_emails": allowed_emails, "passcode": passcode}


ADMIN_COOKIE_NAME = "spd_admin_session"


def _activate_admin_session(admin_identity: str) -> None:
    st.session_state.admin_user = admin_identity
    st.session_state._admin_auth_token = create_session_token({"admin_user": admin_identity})
    st.session_state._sync_admin_cookie = True
    st.session_state.pop("_clear_admin_cookie", None)
    st.session_state.pop("_admin_cookie_synced", None)


def render_admin_login(admin_cfg: Dict[str, Any]) -> None:
    inject_auth_split_styles()

    with st.container(border=False, key="auth_form_col"):
            logo_html = brand_logo_img_html(height_px=46, alt="SalesPredict — Sales Prediction Dashboard")
            st.markdown(f"""
            <div style="margin-bottom: 22px;">
              {logo_html}
              <div class="auth-brand-sub" style="margin-top: 8px !important;">Sign in with your authorized administrator account.</div>
            </div>
            <div class="auth-heading">Admin Sign In</div>
            <div class="auth-subheading">Restricted to authorized admin email accounts.</div>
            """, unsafe_allow_html=True)

            has_email_auth = bool(admin_cfg["allowed_emails"] and get_firebase_web_api_key())
            has_passcode = bool(admin_cfg["passcode"])

            if not has_email_auth and not has_passcode:
                st.warning(
                    "Admin access is not configured yet. Add `[admin]` (`allowed_emails`) "
                    "to `.streamlit/secrets.toml`."
                )
            else:
                if has_email_auth:
                    with st.form("admin_email_form", border=False):
                        email = st.text_input(
                            "Admin Email",
                            placeholder="atikmir111@gmail.com",
                            autocomplete="username",
                        )
                        password = st.text_input(
                            "Password",
                            type="password",
                            placeholder="Enter your password",
                            autocomplete="current-password",
                        )
                        submit_email = st.form_submit_button("Sign In as Admin", type="primary", use_container_width=True)

                    if submit_email:
                        cleaned_email = email.strip().lower()
                        if not cleaned_email or not password:
                            st.error("Enter both email and password.")
                        elif cleaned_email not in admin_cfg["allowed_emails"]:
                            st.error("Access denied. Only authorized admin emails can sign in here.")
                        else:
                            with st.spinner("Signing in as administrator..."):
                                user, err = sign_in_with_email(cleaned_email, password)
                            if err or user is None:
                                st.error(err or "Authentication failed.")
                            else:
                                _activate_admin_session(user["email"])
                                st.rerun()

                if has_passcode:
                    if has_email_auth:
                        st.divider()
                    with st.form("admin_passcode_form", border=False):
                        code = st.text_input("Admin Passcode", type="password", autocomplete="off")
                        submit_code = st.form_submit_button("Unlock with Passcode", use_container_width=True)

                    if submit_code:
                        with st.spinner("Unlocking admin console..."):
                            valid_code = hmac.compare_digest(code, admin_cfg["passcode"])
                        if valid_code:
                            _activate_admin_session("Admin (Passcode)")
                            st.rerun()
                        else:
                            st.error("Invalid admin passcode.")

    render_auth_visual_panel("admin")


admin_cfg = _get_admin_config()
current_admin = st.session_state.get("admin_user")

if not current_admin and not st.session_state.get("_clear_admin_cookie"):
    restored, found_stale = restore_session_from_browser(ADMIN_COOKIE_NAME)
    if restored is not None:
        payload, restored_token = restored
        restored_admin = payload.get("admin_user")
        if restored_admin:
            current_admin = str(restored_admin)
            st.session_state.admin_user = current_admin
            st.session_state._admin_auth_token = restored_token
            st.session_state._sync_admin_cookie = True
    elif found_stale:
        st.session_state["_clear_admin_cookie"] = True

if current_admin:
    is_passcode_admin = current_admin == "Admin (Passcode)"
    unauthorized_passcode = is_passcode_admin and not admin_cfg["passcode"]
    unauthorized_email = (
        not is_passcode_admin
        and admin_cfg["allowed_emails"]
        and str(current_admin).strip().lower() not in admin_cfg["allowed_emails"]
    )
    if unauthorized_passcode or unauthorized_email:
        revoke_session_token(
            st.session_state.get("_admin_auth_token") or get_cookie_value(ADMIN_COOKIE_NAME)
        )
        for key in ("admin_user", "_admin_auth_token", "_admin_cookie_synced", "_sync_admin_cookie"):
            st.session_state.pop(key, None)
        st.session_state["_clear_admin_cookie"] = True
        current_admin = None

if not current_admin:
    render_admin_login(admin_cfg)
    if st.session_state.pop("_clear_admin_cookie", False) or get_cookie_value(ADMIN_COOKIE_NAME):
        sync_browser_cookie(ADMIN_COOKIE_NAME, None)
    st.stop()

if st.session_state.pop("_sync_admin_cookie", False) or not st.session_state.get("_admin_cookie_synced"):
    active_admin_token = st.session_state.get("_admin_auth_token") or create_session_token(
        {"admin_user": current_admin}
    )
    st.session_state._admin_auth_token = active_admin_token
    sync_browser_cookie(ADMIN_COOKIE_NAME, active_admin_token)
    st.session_state._admin_cookie_synced = True

# ------------------------------ Left Drawer Navigation (Rectangular Tabs) ------------------------------
NAV_TABS = [
    ("Overview", "📊  Overview"),
    ("Customers", "👥  Customers"),
    ("Login Activity", "🔐  Login Activity"),
    ("Sales & Forecasts", "📈  Sales & Forecasts"),
    ("Settings", "⚙️  Settings"),
]

if "admin_nav_tab" not in st.session_state:
    st.session_state.admin_nav_tab = "Overview"

@st.cache_data(ttl=20, show_spinner=False)
def _fetch_admin_bundle():
    # Initialize Firestore client on the main thread before concurrent queries
    get_firestore_client()
    with ThreadPoolExecutor(max_workers=3) as pool:
        fut_cust = pool.submit(list_customers)
        fut_logs = pool.submit(list_recent_logins, 200)
        fut_fc = pool.submit(list_recent_forecasts, 200)
        customers, cust_err = fut_cust.result()
        login_logs, log_err = fut_logs.result()
        forecasts, fc_err = fut_fc.result()
    return customers, cust_err, login_logs, log_err, forecasts, fc_err


@st.cache_data(ttl=20, show_spinner=False)
def _fetch_customer_sales(uid: str):
    return load_sales_from_firebase(uid=uid)


with st.sidebar:
    drawer_logo = brand_logo_img_html(height_px=38, alt="SalesPredict")
    st.markdown(f"""
    <div class="drawer-brand" style="flex-direction: column; align-items: flex-start; gap: 6px;">
      {drawer_logo}
      <div class="drawer-sub">Superadmin Console</div>
    </div>
    <div class="drawer-section-label">Menu</div>
    """, unsafe_allow_html=True)

    for tab_key, tab_label in NAV_TABS:
        is_active = st.session_state.admin_nav_tab == tab_key
        if st.button(
            tab_label,
            key=f"nav_{tab_key}",
            type="primary" if is_active else "secondary",
            use_container_width=True,
        ):
            st.session_state.admin_nav_tab = tab_key
            st.rerun()

    st.html("<div style='border-top: 1px solid #e3eaf3; margin: 10px 0 4px;'></div>")
    if st.button("↻  Refresh Data", key="drawer_refresh", type="secondary", use_container_width=True):
        _fetch_admin_bundle.clear()
        _fetch_customer_sales.clear()
        st.rerun()
    if st.button("Sign Out", key="drawer_signout", type="secondary", use_container_width=True):
        revoke_session_token(
            st.session_state.get("_admin_auth_token") or get_cookie_value(ADMIN_COOKIE_NAME)
        )
        for key in ("admin_user", "_admin_auth_token", "_admin_cookie_synced", "_sync_admin_cookie"):
            st.session_state.pop(key, None)
        st.session_state["_clear_admin_cookie"] = True
        st.rerun()

    st.html(f"""
    <div class="drawer-admin-card">
      <div class="drawer-avatar">{html.escape(_initials(str(current_admin)))}</div>
      <div>
        <div class="drawer-admin-name">{html.escape(str(current_admin))}</div>
        <div class="drawer-admin-role">Authorized Admin</div>
      </div>
    </div>
    """)

active_tab = st.session_state.admin_nav_tab

# ------------------------------ Firestore Connection & Live Data ------------------------------
if get_firestore_client() is None:
    st.error(
        "Firebase Firestore is not configured. Add your Service Account credentials under `[firebase]` "
        "or `firebase_service_account_path` in `.streamlit/secrets.toml`."
    )
    st.stop()

with st.spinner("Loading admin data from Firestore..."):
    customers, cust_err, login_logs, log_err, forecasts, fc_err = _fetch_admin_bundle()

if cust_err:
    st.error(f"Could not load customers from Firestore: {cust_err}")
if log_err:
    st.warning(f"Could not load login logs: {log_err}")
if fc_err:
    st.warning(f"Could not load forecasts: {fc_err}")

total_customers = len(customers)
total_logins = sum(int(c.get("login_count") or 0) for c in customers)
customers_with_uploads = sum(1 for c in customers if int(c.get("record_count") or 0) > 0)
customers_with_forecasts = sum(1 for c in customers if isinstance(c.get("latest_forecast"), dict))

customers_df = pd.DataFrame(
    [
        {
            "Full Name": c.get("full_name") or "—",
            "Email": c.get("email") or "—",
            "Business": c.get("business_name") or "—",
            "Logins": int(c.get("login_count") or 0),
            "Last Login": _format_ts(c.get("last_login_at")),
            "Signed Up": _format_ts(c.get("created_at")),
            "Sales Records": int(c.get("record_count") or 0),
            "Total Sales": _format_money(c.get("total_sales")),
            "Latest Forecast": (
                f"{_format_money(c['latest_forecast'].get('predicted_sales'))} "
                f"({c['latest_forecast'].get('next_month', '')})"
                if isinstance(c.get("latest_forecast"), dict)
                and c["latest_forecast"].get("predicted_sales") is not None
                else "—"
            ),
            "UID": c.get("uid") or "",
        }
        for c in customers
    ]
)

# ------------------------------ Topbar Header ------------------------------
st.markdown(f"""
<div class="topbar">
  <div class="brand">
    <div>
      <div class="brand-title">{html.escape(active_tab)}</div>
      <div class="brand-sub">Customer monitoring &amp; sales analytics · Project <code>sales-prediction-36227</code></div>
    </div>
  </div>
  <div class="live-pill">
    <span class="live-dot"></span>
    Live Firestore
  </div>
</div>
""", unsafe_allow_html=True)

# ------------------------------ Tab 1: Overview ------------------------------
if active_tab == "Overview":
    kpi_cols = st.columns(4, gap="medium")
    with kpi_cols[0]:
        st.markdown(f"""
        <div class="kpi-card">
          <div class="kpi-head">
            <span class="kpi-title">Registered Customers</span>
            <span class="kpi-icon-wrap">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#4d7fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path>
                <circle cx="9" cy="7" r="4"></circle>
                <path d="M23 21v-2a4 4 0 0 0-3-3.87"></path>
                <path d="M16 3.13a4 4 0 0 1 0 7.75"></path>
              </svg>
            </span>
          </div>
          <div class="kpi-value">{total_customers}</div>
          <div class="kpi-sub">Total customer accounts in Firestore</div>
        </div>
        """, unsafe_allow_html=True)
    with kpi_cols[1]:
        st.markdown(f"""
        <div class="kpi-card">
          <div class="kpi-head">
            <span class="kpi-title">Total Logins Recorded</span>
            <span class="kpi-icon-wrap">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#4d7fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="22 12 18 12 15 21 9 3 6 12 2 12"></polyline>
              </svg>
            </span>
          </div>
          <div class="kpi-value">{total_logins}</div>
          <div class="kpi-sub">Sign-ups and repeat sign-ins</div>
        </div>
        """, unsafe_allow_html=True)
    with kpi_cols[2]:
        st.markdown(f"""
        <div class="kpi-card">
          <div class="kpi-head">
            <span class="kpi-title">Customers with Sales Data</span>
            <span class="kpi-icon-wrap">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#4d7fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                <polyline points="14 2 14 8 20 8"></polyline>
              </svg>
            </span>
          </div>
          <div class="kpi-value">{customers_with_uploads}</div>
          <div class="kpi-sub">Uploaded CSV or Excel datasets</div>
        </div>
        """, unsafe_allow_html=True)
    with kpi_cols[3]:
        st.markdown(f"""
        <div class="kpi-card kpi-card-highlight">
          <div class="kpi-head">
            <span class="kpi-title">Generated Forecasts</span>
            <span class="kpi-icon-blue">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="7 7 17 7 17 17"></polyline>
                <line x1="7" y1="17" x2="17" y2="7"></line>
              </svg>
            </span>
          </div>
          <div class="kpi-value">{customers_with_forecasts}</div>
          <div class="kpi-sub green">Customers with saved predictions</div>
        </div>
        """, unsafe_allow_html=True)

    st.html("<div style='height: 6px;'></div>")
    ov_left, ov_right = st.columns([1.15, 1], gap="medium")

    with ov_left:
        with st.container(border=True, key="admin_card_latest_customers"):
            st.html("""
            <div class="section-title">Latest Customers</div>
            <div class="section-sub">Most recently active accounts recorded in Firestore.</div>
            """)
            if not customers:
                st.info("No customer accounts recorded in Firestore yet.")
            else:
                rows_html = ""
                for c in customers[:8]:
                    name = html.escape(str(c.get("full_name") or "—"))
                    email = html.escape(str(c.get("email") or "—"))
                    logins = int(c.get("login_count") or 0)
                    last_login = html.escape(_format_ts(c.get("last_login_at")))
                    rec_count = int(c.get("record_count") or 0)
                    badge = (
                        f"<span class='pill pill-green'>{rec_count} mos</span>"
                        if rec_count > 0
                        else "<span class='pill pill-gray'>No upload</span>"
                    )
                    rows_html += (
                        "<tr>"
                        f"<td><div class='cust-cell'><span class='cust-avatar'>{html.escape(_initials(name))}</span>"
                        f"<div><div class='cust-name'>{name}</div><div class='cust-email'>{email}</div></div></div></td>"
                        f"<td><span class='pill pill-blue'>{logins}</span></td>"
                        f"<td>{badge}</td>"
                        f"<td>{last_login}</td>"
                        "</tr>"
                    )
                st.html(
                    "<div class='table-scroll'><table class='admin-table'>"
                    "<thead><tr><th>Customer</th><th>Logins</th><th>Data</th><th>Last Login</th></tr></thead>"
                    f"<tbody>{rows_html}</tbody></table></div>"
                )

    with ov_right:
        with st.container(border=True, key="admin_card_recent_events"):
            st.html("""
            <div class="section-title">Recent Login &amp; Sign-Up Events</div>
            <div class="section-sub">Latest customer authentication activity.</div>
            """)
            if not login_logs:
                st.info("No login events recorded yet.")
            else:
                log_rows_html = ""
                for item in login_logs[:8]:
                    evt = str(item.get("event_type", "login")).upper()
                    pill_cls = "pill-green" if evt == "SIGNUP" else "pill-blue"
                    name = html.escape(str(item.get("full_name") or "—"))
                    email = html.escape(str(item.get("email") or "—"))
                    ts = html.escape(_format_ts(item.get("logged_in_at")))
                    log_rows_html += (
                        "<tr>"
                        f"<td><span class='pill {pill_cls}'>{html.escape(evt)}</span></td>"
                        f"<td><div class='cust-name'>{name}</div><div class='cust-email'>{email}</div></td>"
                        f"<td>{ts}</td>"
                        "</tr>"
                    )
                st.html(
                    "<div class='table-scroll'><table class='admin-table'>"
                    "<thead><tr><th>Event</th><th>User</th><th>Time</th></tr></thead>"
                    f"<tbody>{log_rows_html}</tbody></table></div>"
                )

# ------------------------------ Tab 2: Customers ------------------------------
elif active_tab == "Customers":
    with st.container(border=True, key="admin_card_directory"):
        st.html("""
        <div class="section-title">Customer Directory</div>
        <div class="section-sub">Search, filter, and export all customers who signed up or logged in.</div>
        """)

        if customers_df.empty:
            st.info("No customers have signed up or logged in yet.")
        else:
            f_search, f_status, f_export = st.columns([2.6, 1.3, 1])
            with f_search:
                query = st.text_input(
                    "Search customers",
                    placeholder="Search by name, email, or business...",
                    label_visibility="collapsed",
                ).strip().lower()
            with f_status:
                upload_filter = st.selectbox(
                    "Filter",
                    ["All Customers", "With Sales Data", "No Uploads Yet"],
                    label_visibility="collapsed",
                )

            filtered_records = []
            for c in customers:
                name = str(c.get("full_name") or "")
                email = str(c.get("email") or "")
                biz = str(c.get("business_name") or "")
                rec_count = int(c.get("record_count") or 0)
                if query and query not in name.lower() and query not in email.lower() and query not in biz.lower():
                    continue
                if upload_filter == "With Sales Data" and rec_count == 0:
                    continue
                if upload_filter == "No Uploads Yet" and rec_count > 0:
                    continue
                filtered_records.append(c)

            filtered_export_df = customers_df
            if query:
                filtered_export_df = filtered_export_df[
                    filtered_export_df["Full Name"].str.lower().str.contains(query, na=False)
                    | filtered_export_df["Email"].str.lower().str.contains(query, na=False)
                    | filtered_export_df["Business"].str.lower().str.contains(query, na=False)
                ]
            if upload_filter == "With Sales Data":
                filtered_export_df = filtered_export_df[filtered_export_df["Sales Records"] > 0]
            elif upload_filter == "No Uploads Yet":
                filtered_export_df = filtered_export_df[filtered_export_df["Sales Records"] == 0]

            with f_export:
                st.download_button(
                    "Export CSV",
                    data=filtered_export_df.to_csv(index=False).encode("utf-8"),
                    file_name="customers_export.csv",
                    mime="text/csv",
                    use_container_width=True,
                )

            if not filtered_records:
                st.info("No customers match the current search or filter.")
            else:
                table_html = ""
                for c in filtered_records:
                    name = html.escape(str(c.get("full_name") or "—"))
                    email = html.escape(str(c.get("email") or "—"))
                    biz = html.escape(str(c.get("business_name") or "—"))
                    logins = int(c.get("login_count") or 0)
                    last_login = html.escape(_format_ts(c.get("last_login_at")))
                    signed_up = html.escape(_format_ts(c.get("created_at")))
                    rec_count = int(c.get("record_count") or 0)
                    total_sales = html.escape(_format_money(c.get("total_sales")))
                    fc = c.get("latest_forecast") if isinstance(c.get("latest_forecast"), dict) else {}
                    fc_text = (
                        f"{html.escape(_format_money(fc.get('predicted_sales')))} ({html.escape(str(fc.get('next_month', '')))})"
                        if fc.get("predicted_sales") is not None
                        else "—"
                    )
                    status_pill = (
                        f"<span class='pill pill-green'>{rec_count} records</span>"
                        if rec_count > 0
                        else "<span class='pill pill-gray'>No upload</span>"
                    )
                    table_html += (
                        "<tr>"
                        f"<td><div class='cust-cell'><span class='cust-avatar'>{html.escape(_initials(name))}</span>"
                        f"<div><div class='cust-name'>{name}</div><div class='cust-email'>{email}</div></div></div></td>"
                        f"<td>{biz}</td>"
                        f"<td><span class='pill pill-blue'>{logins}</span></td>"
                        f"<td>{last_login}</td>"
                        f"<td>{signed_up}</td>"
                        f"<td>{status_pill}</td>"
                        f"<td><b>{total_sales}</b></td>"
                        f"<td>{fc_text}</td>"
                        "</tr>"
                    )

                st.html(
                    "<div class='table-scroll'><table class='admin-table'>"
                    "<thead><tr><th>Customer</th><th>Business</th><th>Logins</th><th>Last Login</th>"
                    "<th>Signed Up</th><th>Dataset</th><th>Total Sales</th><th>Latest Forecast</th></tr></thead>"
                    f"<tbody>{table_html}</tbody></table></div>"
                )

    with st.container(border=True, key="admin_card_inspector"):
        st.html("""
        <div class="section-title">Customer Inspector</div>
        <div class="section-sub">Select a customer to view their profile, sales chart, and monthly records.</div>
        """)

        if not customers:
            st.info("No customers available to inspect.")
        else:
            cust_map = {
                f"{c.get('email', 'unknown')} — {c.get('full_name', 'Customer')}": c
                for c in customers
                if c.get("uid")
            }
            selected_key = st.selectbox("Select Customer", list(cust_map.keys()), label_visibility="collapsed")
            sel = cust_map[selected_key]
            sel_uid = sel["uid"]

            st.html(f"""
            <div class="inspector-grid">
              <div class="inspector-box">
                <div class="inspector-label">Customer</div>
                <div class="inspector-val">{html.escape(str(sel.get("full_name") or "—"))}</div>
              </div>
              <div class="inspector-box">
                <div class="inspector-label">Logins</div>
                <div class="inspector-val">{int(sel.get("login_count") or 0)}</div>
              </div>
              <div class="inspector-box">
                <div class="inspector-label">Sales Records</div>
                <div class="inspector-val">{int(sel.get("record_count") or 0)}</div>
              </div>
              <div class="inspector-box">
                <div class="inspector-label">Total Sales</div>
                <div class="inspector-val">{html.escape(_format_money(sel.get("total_sales")))}</div>
              </div>
            </div>
            """)

            with st.spinner("Loading customer sales records..."):
                cust_sales = _fetch_customer_sales(sel_uid)
            if cust_sales is None:
                st.info("This customer has not uploaded any sales CSV/Excel file yet.")
            else:
                insp_left, insp_right = st.columns([1.3, 1], gap="medium")
                with insp_left:
                    fig = go.Figure(
                        go.Scatter(
                            x=cust_sales["Month_Abbr"],
                            y=cust_sales["Sales"],
                            mode="lines+markers",
                            line=dict(color="#4d7fff", width=2.8),
                            marker=dict(size=8, color="#ffffff", line=dict(color="#4d7fff", width=2.4)),
                            fill="tozeroy",
                            fillcolor="rgba(77, 127, 255, 0.05)",
                            hovertemplate="%{x}<br>₹%{y:,.0f}<extra></extra>",
                        )
                    )
                    fig.update_layout(
                        height=280,
                        margin=dict(l=10, r=10, t=12, b=10),
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="rgba(0,0,0,0)",
                        font=dict(family="Inter, sans-serif", color="#8293ad", size=11),
                        xaxis=dict(showgrid=False, zeroline=False),
                        yaxis=dict(tickprefix="₹", tickformat=",", gridcolor="#f1f5f9", zeroline=False),
                    )
                    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
                with insp_right:
                    rows_html = "".join(
                        f"<div class='record-row'><span class='row-month'>{html.escape(str(r['Month']))}</span>"
                        f"<span class='row-sales'>{html.escape(_format_money(r['Sales']))}</span></div>"
                        for _, r in cust_sales.iterrows()
                    )
                    st.html(
                        "<div class='records-table'>"
                        "<div class='records-header'><span>Month</span><span>Actual Sales</span></div>"
                        f"<div>{rows_html}</div></div>"
                    )

# ------------------------------ Tab 3: Login Activity ------------------------------
elif active_tab == "Login Activity":
    with st.container(border=True, key="admin_card_login_logs"):
        st.html("""
        <div class="section-title">Authentication &amp; Login Logs</div>
        <div class="section-sub">Every recorded customer sign-up and sign-in stored in Firestore.</div>
        """)

        if not login_logs:
            st.info("No login or sign-up events recorded yet.")
        else:
            l_search, l_type, l_export = st.columns([2.5, 1.3, 1])
            with l_search:
                l_query = st.text_input(
                    "Search logs",
                    placeholder="Filter by email or name...",
                    label_visibility="collapsed",
                ).strip().lower()
            with l_type:
                evt_filter = st.selectbox("Event Type", ["All Events", "SIGNUP", "LOGIN"], label_visibility="collapsed")

            filtered_items = []
            for item in login_logs:
                evt = str(item.get("event_type", "login")).upper()
                name = str(item.get("full_name") or "")
                email = str(item.get("email") or "")
                if l_query and l_query not in name.lower() and l_query not in email.lower():
                    continue
                if evt_filter != "All Events" and evt != evt_filter:
                    continue
                filtered_items.append(item)

            export_logs_df = pd.DataFrame(
                [
                    {
                        "Event": str(item.get("event_type", "login")).upper(),
                        "Name": item.get("full_name") or "—",
                        "Email": item.get("email") or "—",
                        "UID": item.get("uid") or "—",
                        "Timestamp": _format_ts(item.get("logged_in_at")),
                    }
                    for item in filtered_items
                ]
            )
            with l_export:
                st.download_button(
                    "Export Logs",
                    data=export_logs_df.to_csv(index=False).encode("utf-8"),
                    file_name="login_logs.csv",
                    mime="text/csv",
                    use_container_width=True,
                )

            if not filtered_items:
                st.info("No matching login logs.")
            else:
                log_html = ""
                for item in filtered_items:
                    evt = str(item.get("event_type", "login")).upper()
                    pill_cls = "pill-green" if evt == "SIGNUP" else "pill-blue"
                    name = html.escape(str(item.get("full_name") or "—"))
                    email = html.escape(str(item.get("email") or "—"))
                    uid = html.escape(str(item.get("uid") or "—"))
                    ts = html.escape(_format_ts(item.get("logged_in_at")))
                    log_html += (
                        "<tr>"
                        f"<td><span class='pill {pill_cls}'>{html.escape(evt)}</span></td>"
                        f"<td><div class='cust-name'>{name}</div><div class='cust-email'>{email}</div></td>"
                        f"<td><code>{uid}</code></td>"
                        f"<td>{ts}</td>"
                        "</tr>"
                    )
                st.html(
                    "<div class='table-scroll'><table class='admin-table'>"
                    "<thead><tr><th>Event</th><th>User</th><th>UID</th><th>Timestamp</th></tr></thead>"
                    f"<tbody>{log_html}</tbody></table></div>"
                )

# ------------------------------ Tab 4: Sales & Forecasts ------------------------------
elif active_tab == "Sales & Forecasts":
    with st.container(border=True, key="admin_card_forecasts"):
        st.html("""
        <div class="section-title">Saved Forecasts Across Customers</div>
        <div class="section-sub">Historical next-month predictions generated by customers (<code>sales_forecasts</code>).</div>
        """)

        if not forecasts:
            st.info("No predictions have been generated by customers yet.")
        else:
            uid_to_cust = {c.get("uid"): c for c in customers if c.get("uid")}
            fc_html = ""
            for item in forecasts:
                cust = uid_to_cust.get(item.get("uid"), {})
                cust_name = html.escape(str(cust.get("full_name") or "Customer"))
                cust_email = html.escape(str(cust.get("email") or item.get("uid") or "—"))
                next_mo = html.escape(str(item.get("next_month") or "—"))
                pred = html.escape(_format_money(item.get("predicted_sales")))
                prev = html.escape(_format_money(item.get("previous_sales")))
                pct = item.get("expected_change_pct")
                pct_str = f"{float(pct):+.1f}%" if pct is not None else "—"
                if pct is None:
                    pct_cls = "pill-gray"
                elif float(pct) < 0:
                    pct_cls = "pill-red"
                else:
                    pct_cls = "pill-green"
                ts = html.escape(_format_ts(item.get("created_at")))
                fc_html += (
                    "<tr>"
                    f"<td><div class='cust-name'>{cust_name}</div><div class='cust-email'>{cust_email}</div></td>"
                    f"<td>{next_mo}</td>"
                    f"<td><b>{pred}</b></td>"
                    f"<td>{prev}</td>"
                    f"<td><span class='pill {pct_cls}'>{html.escape(pct_str)}</span></td>"
                    f"<td>{ts}</td>"
                    "</tr>"
                )
            st.html(
                "<div class='table-scroll'><table class='admin-table'>"
                "<thead><tr><th>Customer</th><th>Target Month</th><th>Predicted Sales</th>"
                "<th>Previous Month</th><th>Expected Change</th><th>Created At</th></tr></thead>"
                f"<tbody>{fc_html}</tbody></table></div>"
            )

# ------------------------------ Tab 5: Settings ------------------------------
elif active_tab == "Settings":
    with st.container(border=True, key="admin_card_settings"):
        st.html("""
        <div class="section-title">Admin Access &amp; Firebase Configuration</div>
        <div class="section-sub">Active project settings and authorized administrator accounts.</div>
        """)

        allowed = ", ".join(admin_cfg["allowed_emails"]) if admin_cfg["allowed_emails"] else "None"
        st.html(f"""
        <div class="records-table">
          <div class="record-row">
            <span class="row-month">Firebase Project</span>
            <span class="row-sales"><code>sales-prediction-36227</code></span>
          </div>
          <div class="record-row">
            <span class="row-month">Signed-in Admin</span>
            <span class="row-sales">{html.escape(str(current_admin))}</span>
          </div>
          <div class="record-row">
            <span class="row-month">Allowed Admin Emails</span>
            <span class="row-sales"><code>{html.escape(allowed)}</code></span>
          </div>
          <div class="record-row">
            <span class="row-month">Firestore Connection</span>
            <span class="row-sales"><span class="pill pill-green">Connected</span></span>
          </div>
        </div>
        """)
