import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import time
from typing import Any, Dict, Optional, Set, Tuple

import requests
import streamlit as st
import streamlit.components.v1 as components

IDENTITY_TOOLKIT_BASE = "https://identitytoolkit.googleapis.com/v1"

_AUTH_ERROR_MESSAGES = {
    "EMAIL_EXISTS": "An account with this email already exists. Try signing in instead.",
    "OPERATION_NOT_ALLOWED": "Email/Password sign-in is not enabled in Firebase Authentication.",
    "TOO_MANY_ATTEMPTS_TRY_LATER": "Too many attempts. Please wait a moment and try again.",
    "EMAIL_NOT_FOUND": "No account found with this email.",
    "INVALID_PASSWORD": "Incorrect password.",
    "INVALID_LOGIN_CREDENTIALS": "Invalid email or password.",
    "USER_DISABLED": "This account has been disabled.",
    "INVALID_EMAIL": "Please enter a valid email address.",
    "WEAK_PASSWORD": "Password should be at least 6 characters.",
}


def get_firebase_web_api_key() -> Optional[str]:
    """Read the Firebase Web API key from Streamlit secrets or environment variable."""
    try:
        if "firebase_web" in st.secrets and "api_key" in st.secrets["firebase_web"]:
            key = str(st.secrets["firebase_web"]["api_key"]).strip()
            if key and not key.startswith("YOUR_"):
                return key
    except Exception:
        pass

    env_key = os.environ.get("FIREBASE_WEB_API_KEY", "").strip()
    return env_key or None


def _friendly_auth_error(resp: requests.Response) -> str:
    try:
        raw_msg = resp.json().get("error", {}).get("message", "")
    except Exception:
        raw_msg = ""
    code = raw_msg.split(":")[0].strip()
    return _AUTH_ERROR_MESSAGES.get(code, raw_msg or f"Authentication failed ({resp.status_code}).")


@st.cache_resource
def _http_session() -> requests.Session:
    """Reuse an HTTP session for connection pooling across Firebase Auth requests."""
    return requests.Session()


def _post_auth(endpoint: str, payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    api_key = get_firebase_web_api_key()
    if not api_key:
        return None, "Firebase Web API key is not configured in .streamlit/secrets.toml."

    try:
        resp = _http_session().post(
            f"{IDENTITY_TOOLKIT_BASE}/{endpoint}",
            params={"key": api_key},
            json=payload,
            timeout=15,
        )
    except requests.RequestException as exc:
        err_text = str(exc).split("?key=")[0]
        return None, f"Network error contacting Firebase Auth ({type(exc).__name__}): {err_text}"

    if not resp.ok:
        return None, _friendly_auth_error(resp)

    data = resp.json()
    return {
        "uid": data.get("localId"),
        "email": data.get("email"),
        "display_name": data.get("displayName") or "",
        "id_token": data.get("idToken"),
        "refresh_token": data.get("refreshToken"),
    }, None


def sign_up_with_email(
    email: str, password: str, display_name: str = ""
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Register a new Firebase Auth user via email & password."""
    user, err = _post_auth(
        "accounts:signUp",
        {
            "email": email.strip(),
            "password": password,
            "returnSecureToken": True,
        },
    )
    if err or user is None:
        return None, err

    if display_name.strip():
        api_key = get_firebase_web_api_key()
        try:
            _http_session().post(
                f"{IDENTITY_TOOLKIT_BASE}/accounts:update",
                params={"key": api_key},
                json={
                    "idToken": user["id_token"],
                    "displayName": display_name.strip(),
                    "returnSecureToken": False,
                },
                timeout=10,
            )
            user["display_name"] = display_name.strip()
        except requests.RequestException:
            pass

    return user, None


def sign_in_with_email(
    email: str, password: str
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Sign in an existing Firebase Auth user via email & password."""
    return _post_auth(
        "accounts:signInWithPassword",
        {
            "email": email.strip(),
            "password": password,
            "returnSecureToken": True,
        },
    )


# ------------------------------ Persistent Browser Cookie Sessions ------------------------------
DEFAULT_SESSION_TTL_SECONDS = 30 * 24 * 3600


@st.cache_resource
def _fallback_session_secret() -> bytes:
    return secrets.token_bytes(32)


@st.cache_resource
def _revoked_session_jtis() -> Set[str]:
    return set()


def _get_session_secret() -> bytes:
    """Derive a stable HMAC signing key from configured app secrets."""
    parts = []
    try:
        if "firebase" in st.secrets:
            fb = st.secrets["firebase"]
            for key in ("private_key_id", "private_key", "client_email", "project_id"):
                val = fb.get(key)
                if val:
                    parts.append(str(val))
        if "firebase_web" in st.secrets and st.secrets["firebase_web"].get("api_key"):
            parts.append(str(st.secrets["firebase_web"]["api_key"]))
        if "admin" in st.secrets and st.secrets["admin"].get("passcode"):
            parts.append(str(st.secrets["admin"]["passcode"]))
    except Exception:
        pass

    for env_key in ("FIREBASE_WEB_API_KEY", "ADMIN_PASSCODE", "FIREBASE_SERVICE_ACCOUNT_PATH"):
        val = os.environ.get(env_key)
        if val:
            parts.append(val)

    if not parts:
        return _fallback_session_secret()

    material = "|".join(parts).encode("utf-8")
    return hashlib.sha256(b"spd_session_v1:" + material).digest()


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def create_session_token(
    payload: Dict[str, Any], ttl_seconds: int = DEFAULT_SESSION_TTL_SECONDS
) -> str:
    """Create an HMAC-SHA256 signed session token for browser cookie storage."""
    now = int(time.time())
    body = {
        "jti": secrets.token_hex(16),
        "iat": now,
        "exp": now + int(ttl_seconds),
        "data": payload,
    }
    encoded = _b64url_encode(
        json.dumps(body, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    sig = hmac.new(_get_session_secret(), encoded.encode("ascii"), hashlib.sha256).digest()
    return f"{encoded}.{_b64url_encode(sig)}"


def _decode_and_verify_body(token: Optional[str]) -> Optional[Dict[str, Any]]:
    if not token or not isinstance(token, str) or "." not in token:
        return None
    try:
        encoded, sig_b64 = token.strip().split(".", 1)
        expected_sig = hmac.new(
            _get_session_secret(), encoded.encode("ascii"), hashlib.sha256
        ).digest()
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None

        body = json.loads(_b64url_decode(encoded).decode("utf-8"))
        if not isinstance(body, dict):
            return None
        if int(body.get("exp", 0)) < int(time.time()):
            return None
        jti = body.get("jti")
        if not jti or jti in _revoked_session_jtis():
            return None
        return body
    except Exception:
        return None


def verify_session_token(token: Optional[str]) -> Optional[Dict[str, Any]]:
    """Verify a signed session token and return its user payload, or None if invalid."""
    body = _decode_and_verify_body(token)
    if body is None:
        return None
    data = body.get("data")
    return data if isinstance(data, dict) else None


def revoke_session_token(token: Optional[str]) -> None:
    """Revoke a session token server-side so refreshes cannot restore it after sign-out."""
    body = _decode_and_verify_body(token)
    if body and body.get("jti"):
        _revoked_session_jtis().add(str(body["jti"]))


_AUTH_STORAGE_DIR = Path(__file__).resolve().parent / "auth_storage"
_auth_storage_component = components.declare_component(
    "spd_auth_storage",
    path=str(_AUTH_STORAGE_DIR),
)


def get_cookie_value(cookie_name: str) -> Optional[str]:
    """Read a cookie from the current Streamlit request context."""
    try:
        val = st.context.cookies.get(cookie_name)
        return str(val) if val else None
    except Exception:
        return None


def restore_session_from_cookie(cookie_name: str) -> Optional[Tuple[Dict[str, Any], str]]:
    """Return (payload, token) if the named browser cookie holds a valid session token."""
    token = get_cookie_value(cookie_name)
    data = verify_session_token(token)
    if data is None or token is None:
        return None
    return data, token


def restore_session_from_browser(
    cookie_name: str,
) -> Tuple[Optional[Tuple[Dict[str, Any], str]], bool]:
    """Read and verify a persisted session token from browser cookie or localStorage."""
    cookie_restored = restore_session_from_cookie(cookie_name)
    if cookie_restored is not None:
        return cookie_restored, False

    stored_token = _auth_storage_component(
        action="get",
        storage_key=cookie_name,
        token=None,
        ttl=0,
        default=None,
        key=f"spd_storage_get_{cookie_name}",
    )
    if not stored_token or not isinstance(stored_token, str):
        return None, False

    data = verify_session_token(stored_token)
    if data is None:
        return None, True
    return (data, stored_token), False


def sync_browser_cookie(
    cookie_name: str,
    token: Optional[str],
    max_age_seconds: int = DEFAULT_SESSION_TTL_SECONDS,
) -> None:
    """Persist or clear a session token in both browser localStorage and cookies."""
    if token:
        _auth_storage_component(
            action="set",
            storage_key=cookie_name,
            token=token,
            ttl=int(max_age_seconds),
            default=None,
            key=f"spd_storage_set_{cookie_name}",
        )
    else:
        _auth_storage_component(
            action="clear",
            storage_key=cookie_name,
            token=None,
            ttl=0,
            default=None,
            key=f"spd_storage_clear_{cookie_name}",
        )


# ------------------------------ Shared Split-Screen Auth UI & Brand Assets ------------------------------
@st.cache_data
def _load_asset_data_uri(filename: str, mime: str) -> Optional[str]:
    """Load a workspace asset image as a cached base64 data URI."""
    img_path = Path(__file__).resolve().parent / "assets" / filename
    if not img_path.is_file():
        return None
    encoded = base64.b64encode(img_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def get_logo_full_data_uri() -> Optional[str]:
    return _load_asset_data_uri("logo_full.png", "image/png")


def get_logo_icon_data_uri() -> Optional[str]:
    return _load_asset_data_uri("logo_icon.png", "image/png")


def get_logo_icon_path(fallback: str = "📊") -> str:
    icon_path = Path(__file__).resolve().parent / "assets" / "logo_icon.png"
    return str(icon_path) if icon_path.is_file() else fallback


def brand_logo_img_html(height_px: int = 46, icon_only: bool = False, alt: str = "SalesPredict") -> str:
    """Return an <img> tag for the full logo or square icon with clean fallback."""
    uri = get_logo_icon_data_uri() if icon_only else get_logo_full_data_uri()
    if not uri:
        return ""
    width_style = f"width: {height_px}px; height: {height_px}px;" if icon_only else f"height: {height_px}px; width: auto;"
    return (
        f'<img src="{uri}" alt="{alt}" '
        f'style="{width_style} display: block; object-fit: contain; flex-shrink: 0;" />'
    )


def inject_auth_split_styles() -> None:
    """Inject clean full-bleed split-screen login styles scoped to the unauthenticated screen."""
    st.markdown(
        """<style>
.stApp {
    background: #ffffff !important;
}
header[data-testid="stHeader"],
section[data-testid="stSidebar"],
div[data-testid="stSidebarCollapsedControl"] {
    display: none !important;
}
.block-container {
    width: 50vw !important;
    max-width: 50vw !important;
    margin-left: 0 !important;
    margin-right: auto !important;
    min-height: 100vh !important;
    padding: 2rem 3rem !important;
    display: flex !important;
    flex-direction: column !important;
    box-sizing: border-box !important;
}
.block-container > div[data-testid="stVerticalBlock"] {
    flex: 1 1 auto !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: center !important;
}
div.st-key-auth_form_col {
    max-width: 400px !important;
    width: 100% !important;
    margin: auto !important;
    padding: 8px 0 !important;
    border: none !important;
    background: transparent !important;
    box-shadow: none !important;
}
.auth-brand-row {
    display: flex;
    align-items: center;
    gap: 13px;
    margin-bottom: 24px;
}
.auth-brand-icon {
    width: 42px;
    height: 42px;
    border-radius: 12px;
    background: #4d7fff;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 8px 18px rgba(77, 127, 255, 0.24);
    flex-shrink: 0;
}
.auth-brand-title {
    font-size: 19px !important;
    font-weight: 800 !important;
    color: #192f55 !important;
    letter-spacing: -0.5px !important;
    line-height: 1.2 !important;
}
.auth-brand-sub {
    font-size: 13px !important;
    color: #7c8ea8 !important;
    margin-top: 2px !important;
    line-height: 1.35 !important;
}
.auth-heading {
    font-size: 28px !important;
    font-weight: 800 !important;
    color: #192f55 !important;
    letter-spacing: -0.75px !important;
    line-height: 1.15 !important;
    margin: 0 0 6px 0 !important;
}
.auth-subheading {
    font-size: 14px !important;
    color: #7c8ea8 !important;
    margin: 0 0 20px 0 !important;
    line-height: 1.45 !important;
}
div.st-key-auth_form_col div[data-testid="stForm"] {
    border: none !important;
    padding: 0 !important;
    background: transparent !important;
    box-shadow: none !important;
}
div[data-testid="InputInstructions"] {
    display: none !important;
}
div.st-key-auth_form_col div[data-testid="stTextInput"] label p {
    font-size: 13px !important;
    font-weight: 600 !important;
    color: #192f55 !important;
}
div.st-key-auth_form_col div[data-baseweb="input"] {
    background: #ffffff !important;
    border: 1px solid #dde6f0 !important;
    border-radius: 10px !important;
    min-height: 44px !important;
    box-shadow: none !important;
    transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
}
div.st-key-auth_form_col div[data-baseweb="input"]:focus-within {
    border-color: #4d7fff !important;
    box-shadow: 0 0 0 3px rgba(77, 127, 255, 0.14) !important;
}
div.st-key-auth_form_col div[data-baseweb="base-input"] {
    background: transparent !important;
}
div.st-key-auth_form_col div[data-baseweb="input"] input {
    font-size: 14px !important;
    color: #192f55 !important;
    background: transparent !important;
    padding: 10px 14px !important;
}
div.st-key-auth_form_col div[data-baseweb="input"] input::placeholder {
    color: #9aa9be !important;
}
div.st-key-auth_form_col div[data-baseweb="input"] input:-webkit-autofill,
div.st-key-auth_form_col div[data-baseweb="input"] input:-webkit-autofill:hover,
div.st-key-auth_form_col div[data-baseweb="input"] input:-webkit-autofill:focus {
    -webkit-box-shadow: 0 0 0 1000px #ffffff inset !important;
    -webkit-text-fill-color: #192f55 !important;
}
div.st-key-auth_form_col div[data-baseweb="input"] button {
    background: transparent !important;
    border: none !important;
    color: #64748b !important;
    padding-right: 12px !important;
}
div.st-key-auth_form_col div[data-testid="stTabs"] button[role="tab"] {
    font-size: 14px !important;
    font-weight: 600 !important;
    padding: 8px 4px 10px !important;
    color: #7c8ea8 !important;
}
div.st-key-auth_form_col div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
    color: #4d7fff !important;
}
div.st-key-auth_form_col div[data-testid="stFormSubmitButton"],
div.st-key-auth_form_col div[data-testid="stFormSubmitButton"] button {
    width: 100% !important;
}
div.st-key-auth_form_col div[data-testid="stFormSubmitButton"] button {
    height: 44px !important;
    min-height: 44px !important;
    border-radius: 10px !important;
    font-size: 14px !important;
    font-weight: 600 !important;
    margin-top: 6px !important;
}
div[data-testid="stElementContainer"]:has(.auth-visual-frame) {
    position: fixed !important;
    top: 0 !important;
    right: 0 !important;
    bottom: 0 !important;
    width: 50vw !important;
    height: 100vh !important;
    margin: 0 !important;
    padding: 0 !important;
    z-index: 2 !important;
}
.auth-visual-frame {
    position: fixed !important;
    top: 0 !important;
    right: 0 !important;
    bottom: 0 !important;
    width: 50vw !important;
    height: 100vh !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: hidden !important;
    background: linear-gradient(145deg, #f2f6ff 0%, #e6efff 48%, #ebf9f3 100%);
}
.auth-visual-frame img {
    width: 100% !important;
    height: 100% !important;
    object-fit: cover !important;
    object-position: center !important;
    display: block !important;
}
@media (max-width: 900px) {
    div[data-testid="stElementContainer"]:has(.auth-visual-frame),
    .auth-visual-frame {
        display: none !important;
    }
    .block-container {
        width: 100% !important;
        max-width: 100% !important;
        margin: 0 auto !important;
        padding: 1.5rem 1.25rem !important;
    }
}
</style>""",
        unsafe_allow_html=True,
    )


def render_auth_visual_panel(variant: str = "customer") -> None:
    """Render an edge-to-end full-bleed image panel on the right half of the login screen."""
    data_uri = _load_asset_data_uri("auth_panel.jpg", "image/jpeg")
    if data_uri:
        st.markdown(
            f'<div class="auth-visual-frame" aria-hidden="true"><img src="{data_uri}" alt="" /></div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown('<div class="auth-visual-frame" aria-hidden="true"></div>', unsafe_allow_html=True)


def inject_global_loader_styles() -> None:
    """Show an instant top progress bar and floating pill loader whenever Streamlit is executing."""
    st.markdown(
        """<style>
@keyframes spdProgressSlide {
    0% { background-position: 200% 0; }
    100% { background-position: -200% 0; }
}
@keyframes spdPillPulse {
    0%, 100% { opacity: 0.96; }
    50% { opacity: 0.80; }
}
[data-testid="stStatusWidget"] {
    display: none !important;
}
div[data-testid="stApp"][data-test-script-state="running"]::before,
div[data-testid="stApp"][data-test-script-state="rerunRequested"]::before {
    content: "";
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    height: 3.5px;
    background: linear-gradient(90deg, #4d7fff 0%, #0ba56a 50%, #4d7fff 100%);
    background-size: 200% 100%;
    animation: spdProgressSlide 1.1s linear infinite;
    z-index: 999999;
    pointer-events: none;
}
div[data-testid="stApp"][data-test-script-state="running"]::after,
div[data-testid="stApp"][data-test-script-state="rerunRequested"]::after {
    content: "Loading...";
    position: fixed;
    top: 14px;
    left: 50%;
    transform: translateX(-50%);
    background: rgba(25, 47, 85, 0.92);
    color: #ffffff;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    font-size: 12.5px;
    font-weight: 600;
    letter-spacing: 0.2px;
    padding: 7px 18px;
    border-radius: 999px;
    box-shadow: 0 8px 24px rgba(25, 47, 85, 0.22);
    backdrop-filter: blur(8px);
    animation: spdPillPulse 1.2s ease-in-out infinite;
    z-index: 999999;
    pointer-events: none;
}
div[data-testid="stApp"][data-test-script-state="running"] [data-testid="stMain"],
div[data-testid="stApp"][data-test-script-state="rerunRequested"] [data-testid="stMain"] {
    opacity: 0.72;
    transition: opacity 0.12s ease;
    cursor: progress;
}
</style>""",
        unsafe_allow_html=True,
    )
