import calendar
import html
import io
import warnings
from datetime import datetime

import numpy as np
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
    sign_up_with_email,
    sync_browser_cookie,
)
from firebase_db import (
    get_firestore_client,
    load_sales_from_firebase,
    record_customer_login,
    record_customer_login_and_profile,
    reset_sales_in_firebase,
    save_forecast_to_firebase,
    save_sales_to_firebase,
)

st.set_page_config(
    page_title="Sales Prediction Dashboard",
    page_icon=get_logo_icon_path("📊"),
    layout="wide",
    initial_sidebar_state="collapsed"
)
inject_global_loader_styles()

# ------------------------------ Custom CSS & Typography (Inter) ------------------------------
st.markdown("""
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:ital,opsz,wght@0,14..32,100..900;1,14..32,100..900&display=swap" rel="stylesheet">

<style>
:root {
    --bg-main: #f6f9fd;
    --card-bg: #ffffff;
    --border-color: #e3eaf3;
    --navy: #192f55;
    --navy-light: #304767;
    --muted: #8293ad;
    --subtle: #7185a3;
    --line: #e4ebf4;
    --blue: #4d7fff;
    --blue-dark: #3265df;
    --green: #0ba56a;
}

* {
    -webkit-font-smoothing: antialiased !important;
    -moz-osx-font-smoothing: grayscale !important;
    text-rendering: optimizeLegibility !important;
}

html, body, .stApp, .stMarkdown, p, span:not([data-testid="stIconMaterial"]):not([class*="material-symbols"]), div, h1, h2, h3, h4, h5, h6, button, input, select, textarea, label, td, th {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
    font-feature-settings: 'cv02', 'cv03', 'cv04', 'cv11';
}

[data-testid="stIconMaterial"], [class*="material-symbols"] {
    font-family: 'Material Symbols Rounded', 'Material Symbols Outlined', sans-serif !important;
    font-feature-settings: 'liga' !important;
}

.stApp {
    background-color: var(--bg-main) !important;
    color: var(--navy) !important;
}

.block-container {
    max-width: 1420px !important;
    padding: 5.5rem 2.2rem 3rem !important;
}

header[data-testid="stHeader"] {
    display: none !important;
}

#MainMenu, footer {
    visibility: hidden;
    height: 0;
}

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

/* Card container override (supports both legacy stVerticalBlockBorderWrapper and Streamlit 1.50+ keyed containers) */
div[data-testid="stVerticalBlockBorderWrapper"],
div.st-key-auth_card,
div.st-key-upload_card,
div.st-key-predict_card,
div.st-key-sales_history_card,
div.st-key-sales_forecast_card,
div.st-key-sales_records_card {
    background: var(--card-bg) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: 16px !important;
    padding: 24px 26px 26px !important;
    box-shadow: 0 4px 16px rgba(29, 55, 91, 0.035) !important;
    margin-bottom: 20px !important;
    box-sizing: border-box !important;
}

/* Top Navigation Bar */
.topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 26px;
}
.brand {
    display: flex;
    align-items: center;
    gap: 16px;
}
.brand-icon {
    width: 50px;
    height: 50px;
    border-radius: 14px;
    background: var(--blue);
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 8px 20px rgba(77, 127, 255, 0.22);
}
.brand-title {
    font-family: 'Inter', sans-serif !important;
    font-size: 28px !important;
    font-weight: 800 !important;
    color: var(--navy) !important;
    letter-spacing: -1px !important;
    line-height: 1.15 !important;
}
.brand-sub {
    font-family: 'Inter', sans-serif !important;
    font-size: 14.5px !important;
    font-weight: 400 !important;
    color: var(--muted) !important;
    margin-top: 5px !important;
}
.profile {
    display: flex;
    align-items: center;
    gap: 12px;
}
.profile-name {
    font-family: 'Inter', sans-serif !important;
    font-size: 14px !important;
    font-weight: 700 !important;
    color: var(--navy) !important;
    text-align: right !important;
}
.profile-role {
    font-family: 'Inter', sans-serif !important;
    font-size: 12px !important;
    font-weight: 400 !important;
    color: var(--muted) !important;
    margin-top: 2px !important;
    text-align: right !important;
}
.profile-avatar {
    width: 44px;
    height: 44px;
    border-radius: 50%;
    background: #ffffff;
    border: 1px solid #dce5f2;
    color: var(--blue-dark);
    font-weight: 700 !important;
    font-size: 14px !important;
    display: flex;
    align-items: center;
    justify-content: center;
}

/* KPI Cards */
.kpi-card {
    background: #ffffff;
    border: 1px solid var(--border-color);
    border-radius: 16px;
    padding: 22px 24px;
    box-shadow: 0 4px 16px rgba(29, 55, 91, 0.035);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 148px;
    height: 100%;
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
    font-family: 'Inter', sans-serif !important;
    font-size: 13px !important;
    font-weight: 600 !important;
    color: var(--subtle) !important;
    letter-spacing: -0.1px !important;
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
    font-family: 'Inter', sans-serif !important;
    font-size: 28px !important;
    font-weight: 800 !important;
    color: var(--navy) !important;
    letter-spacing: -0.8px !important;
    line-height: 1.2 !important;
}
.kpi-sub {
    font-family: 'Inter', sans-serif !important;
    font-size: 12px !important;
    font-weight: 400 !important;
    color: var(--muted) !important;
    margin-top: 8px !important;
    display: flex;
    align-items: center;
    gap: 4px;
}
.kpi-sub.green {
    color: var(--green) !important;
    font-weight: 600 !important;
}
.kpi-sub.red {
    color: #dc2626 !important;
    font-weight: 600 !important;
}

/* Section Titles matching user image */
.section-title {
    font-family: 'Inter', sans-serif !important;
    font-size: 19px !important;
    font-weight: 750 !important;
    color: var(--navy) !important;
    letter-spacing: -0.45px !important;
    margin: 0 0 6px 0 !important;
}
.section-sub {
    font-family: 'Inter', sans-serif !important;
    font-size: 14px !important;
    font-weight: 400 !important;
    color: var(--muted) !important;
    margin: 0 0 18px 0 !important;
    line-height: 1.5 !important;
}

/* Prediction Box Inside Right Card - Exact match to Image 2 */
.prediction-box {
    border: 1px solid #e2e8f0;
    background: #f8fafc;
    border-radius: 12px;
    padding: 16px 22px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    width: 100%;
    margin-top: 14px !important;
    margin-bottom: 0 !important;
    min-height: 98px;
    box-sizing: border-box;
}
.pred-left {
    display: flex;
    flex-direction: column;
}
.pred-right-wrap {
    display: flex;
    align-items: center;
}
.pred-divider {
    width: 1px;
    height: 44px;
    background: #e2e8f0;
    margin: 0 26px 0 0;
    flex-shrink: 0;
}
.pred-mid {
    min-width: 100px;
    margin-right: 24px;
}
.pred-right {
    min-width: 90px;
}
.pred-label {
    font-family: 'Inter', sans-serif !important;
    font-size: 12px !important;
    color: #7185a3 !important;
    font-weight: 500 !important;
    margin-bottom: 3px !important;
}
.pred-value {
    font-family: 'Inter', sans-serif !important;
    font-size: 28px !important;
    font-weight: 800 !important;
    color: #2563eb !important;
    letter-spacing: -0.5px !important;
    line-height: 1.1 !important;
    margin: 2px 0 3px 0 !important;
}
.pred-small {
    font-family: 'Inter', sans-serif !important;
    font-size: 12px !important;
    font-weight: 400 !important;
    color: #7185a3 !important;
}
.pred-side-label {
    font-family: 'Inter', sans-serif !important;
    font-size: 12px !important;
    color: #7185a3 !important;
    margin-bottom: 4px !important;
    font-weight: 500 !important;
}
.pred-side-value {
    font-family: 'Inter', sans-serif !important;
    font-size: 17px !important;
    font-weight: 700 !important;
    color: #192f55 !important;
    line-height: 1.2 !important;
}
.pred-side-value.green-text {
    color: #0ba56a !important;
    font-size: 15px !important;
}
.pred-side-value.red-text {
    color: #dc2626 !important;
    font-size: 15px !important;
}

/* Action Cards (Upload & Prediction): equal height row without stretching inner children */
div[data-testid="stHorizontalBlock"]:has(.st-key-upload_card) {
    align-items: stretch !important;
    margin-bottom: 20px !important;
}
div[data-testid="stHorizontalBlock"]:has(.st-key-upload_card) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.st-key-upload_card) > div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"],
div[data-testid="stHorizontalBlock"]:has(.st-key-upload_card) div[data-testid="stLayoutWrapper"]:has(> .st-key-upload_card),
div[data-testid="stHorizontalBlock"]:has(.st-key-upload_card) div[data-testid="stLayoutWrapper"]:has(> .st-key-predict_card) {
    height: 100% !important;
    display: flex !important;
    flex-direction: column !important;
}
div.st-key-upload_card,
div.st-key-predict_card {
    height: 100% !important;
    min-height: 256px !important;
    margin-bottom: 0 !important;
    display: flex !important;
    flex-direction: column !important;
    gap: 16px !important;
}
div.st-key-upload_card {
    justify-content: space-between !important;
}
div.st-key-upload_card .section-sub {
    margin: 0 0 6px 0 !important;
}
div.st-key-upload_card div[data-testid="stFileUploader"] {
    margin: 8px 0 4px !important;
}
div.st-key-predict_card {
    justify-content: flex-start !important;
    gap: 14px !important;
}
div.st-key-predict_card .section-sub {
    margin: 0 !important;
}
div.st-key-predict_card .prediction-box {
    margin-top: 14px !important;
}

/* Predict Next Month button flush right */
div.st-key-pred_btn,
div[data-testid="stElementContainer"].st-key-pred_btn {
    width: 100% !important;
    display: flex !important;
    justify-content: flex-end !important;
    margin-left: auto !important;
    align-self: flex-end !important;
}
div.st-key-pred_btn .stButton {
    display: flex !important;
    justify-content: flex-end !important;
    width: auto !important;
}

/* Align bottom row of upload card: file hint & Use Sample Data link on exact same baseline */
div[data-testid="stHorizontalBlock"]:has(.st-key-sample_btn) {
    align-items: center !important;
    margin-top: 14px !important;
}
div[data-testid="stHorizontalBlock"]:has(.st-key-sample_btn) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.st-key-sample_btn) div[data-testid="stVerticalBlock"],
div[data-testid="stHorizontalBlock"]:has(.st-key-sample_btn) div[data-testid="stElementContainer"] {
    display: flex !important;
    align-items: center !important;
    height: auto !important;
    min-height: 0 !important;
}
div[data-testid="stHorizontalBlock"]:has(.st-key-sample_btn) .st-key-sample_btn .stButton,
div[data-testid="stHorizontalBlock"]:has(.st-key-sample_btn) .st-key-sample_btn button,
div[data-testid="stHorizontalBlock"]:has(.st-key-sample_btn) .st-key-sample_btn button p {
    display: flex !important;
    align-items: center !important;
    justify-content: flex-end !important;
    min-height: 0 !important;
    height: auto !important;
    margin: 0 !important;
    padding: 0 !important;
    line-height: 1.4 !important;
}

/* File Uploader Customization - Exact match to Image 2 */
div[data-testid="stFileUploader"] {
    margin-bottom: 8px;
}
div[data-testid="stFileUploader"] section {
    background: #ffffff !important;
    border: 1.5px dashed #cbdcf5 !important;
    border-radius: 12px !important;
    padding: 22px 24px !important;
    min-height: 98px !important;
    display: flex !important;
    flex-direction: row !important;
    align-items: center !important;
    justify-content: space-between !important;
    box-sizing: border-box !important;
    gap: 16px !important;
    transition: all 0.15s ease !important;
}
div[data-testid="stFileUploader"] section:hover {
    border-color: #4d7fff !important;
    background: #fbfdff !important;
}

/* Dropzone Instructions: holds [Icon] on left, [Text] in middle */
div[data-testid="stFileUploaderDropzoneInstructions"] {
    display: flex !important;
    flex-direction: row !important;
    align-items: center !important;
    flex: 1 !important;
    gap: 14px !important;
    min-width: 0 !important;
    margin-right: auto !important;
}

/* 1. Light-blue upload icon inside rounded light-blue square on the left */
div[data-testid="stFileUploaderDropzoneInstructions"] > span:first-child {
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    width: 46px !important;
    height: 46px !important;
    min-width: 46px !important;
    min-height: 46px !important;
    background: #eff6ff !important;
    border-radius: 12px !important;
    flex-shrink: 0 !important;
}

div[data-testid="stFileUploaderDropzoneInstructions"] > span:first-child svg {
    width: 24px !important;
    height: 24px !important;
    display: block !important;
    fill: #4d7fff !important;
    color: #4d7fff !important;
}

/* 2. Text container in the middle */
div[data-testid="stFileUploaderDropzoneInstructions"] > div:last-child {
    display: flex !important;
    flex-direction: column !important;
    justify-content: center !important;
    gap: 3px !important;
    min-width: 0 !important;
}

/* Top line: "Drag and drop your file here" */
div[data-testid="stFileUploaderDropzoneInstructions"] > div:last-child > span:first-child {
    font-size: 0 !important;
    line-height: 1.25 !important;
    display: block !important;
}
div[data-testid="stFileUploaderDropzoneInstructions"] > div:last-child > span:first-child::before {
    content: "Drag and drop your file here" !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 14.5px !important;
    font-weight: 700 !important;
    color: #192f55 !important;
    display: block !important;
    line-height: 1.25 !important;
    letter-spacing: -0.2px !important;
}

/* Bottom line: "CSV or Excel files supported" */
div[data-testid="stFileUploaderDropzoneInstructions"] > div:last-child > span:last-child {
    font-size: 0 !important;
    line-height: 1.25 !important;
    display: block !important;
}
div[data-testid="stFileUploaderDropzoneInstructions"] > div:last-child > span:last-child::before {
    content: "CSV or Excel files supported" !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 13px !important;
    font-weight: 400 !important;
    color: #8293ad !important;
    display: block !important;
    line-height: 1.25 !important;
}

/* 3. Browse Files button aligned on the right side */
div[data-testid="stFileUploader"] section button {
    font-size: 0 !important;
    background: #ffffff !important;
    border: 1.5px solid #dce5f2 !important;
    border-radius: 8px !important;
    padding: 8px 18px !important;
    box-shadow: none !important;
    cursor: pointer !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    flex-shrink: 0 !important;
    white-space: nowrap !important;
    transition: all 0.15s ease !important;
}
div[data-testid="stFileUploader"] section button > * {
    display: none !important;
}
div[data-testid="stFileUploader"] section button::after {
    content: "Browse Files" !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 13px !important;
    font-weight: 700 !important;
    color: #3265df !important;
    display: block !important;
}
div[data-testid="stFileUploader"] section button:hover {
    background: #f8faff !important;
    border-color: #3265df !important;
}

/* Primary Button (Predict Next Month) */
button[kind="primary"], button[data-testid="stBaseButton-primary"] {
    font-family: 'Inter', sans-serif !important;
    background: #4d7fff !important;
    color: #ffffff !important;
    border: 1px solid #4d7fff !important;
    border-radius: 9px !important;
    font-size: 13px !important;
    font-weight: 600 !important;
    padding: 8px 16px !important;
    box-shadow: 0 4px 12px rgba(77, 127, 255, 0.22) !important;
    transition: all 0.15s ease !important;
    height: 38px !important;
    line-height: 1 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    width: auto !important;
}
button[kind="primary"]:hover, button[data-testid="stBaseButton-primary"]:hover {
    background: #3265df !important;
    border-color: #3265df !important;
    box-shadow: 0 6px 16px rgba(50, 101, 223, 0.3) !important;
}

div[data-testid="stLayoutWrapper"]:has(> .st-key-top_navbar) {
    height: 0 !important;
    min-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}
div.st-key-top_navbar {
    position: fixed !important;
    top: 0 !important;
    left: 0 !important;
    right: 0 !important;
    width: 100% !important;
    background: #ffffff !important;
    border-bottom: 1px solid #e3eaf3 !important;
    box-shadow: 0 2px 14px rgba(25, 47, 85, 0.045) !important;
    z-index: 990 !important;
    padding: 12px max(2.2rem, calc((100vw - 1420px) / 2 + 2.2rem)) !important;
    box-sizing: border-box !important;
}
div.st-key-top_navbar div[data-testid="stHorizontalBlock"] {
    align-items: center !important;
    gap: 12px !important;
}
div.st-key-top_navbar div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:first-child {
    flex: 1 1 auto !important;
    width: auto !important;
    min-width: 0 !important;
}
div.st-key-top_navbar div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:not(:first-child) {
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: max-content !important;
}
div.st-key-top_navbar div[data-testid="stElementContainer"],
div.st-key-top_navbar div[data-testid="stMarkdownContainer"] {
    margin: 0 !important;
}
div.st-key-top_navbar .profile {
    justify-content: flex-end !important;
    gap: 10px !important;
    margin-left: 6px !important;
}
div.st-key-top_navbar .profile-name,
div.st-key-top_navbar .profile-role {
    white-space: nowrap !important;
}
div.st-key-top_navbar .profile-avatar {
    width: 40px !important;
    height: 40px !important;
    flex-shrink: 0 !important;
}
div.st-key-reset_btn button {
    background: #ffffff !important;
    color: #475569 !important;
    border: 1px solid #dce5f2 !important;
    border-radius: 9px !important;
    padding: 6px 14px !important;
    height: 36px !important;
    font-size: 13px !important;
    font-weight: 600 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    white-space: nowrap !important;
    text-decoration: none !important;
    transition: all 0.15s ease !important;
}
div.st-key-reset_btn button:hover:not(:disabled) {
    background: #fef2f2 !important;
    border-color: #fca5a5 !important;
    color: #dc2626 !important;
    text-decoration: none !important;
}
div.st-key-reset_btn button:disabled {
    opacity: 0.45 !important;
    cursor: not-allowed !important;
}
div.st-key-signout_btn button {
    background: #f8faff !important;
    color: #3265df !important;
    border: 1px solid #dbeafe !important;
    border-radius: 9px !important;
    padding: 6px 14px !important;
    height: 36px !important;
    font-size: 13px !important;
    font-weight: 600 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    white-space: nowrap !important;
    text-decoration: none !important;
    transition: all 0.15s ease !important;
}
div.st-key-signout_btn button:hover {
    background: #eff6ff !important;
    border-color: #93c5fd !important;
    color: #2563eb !important;
    text-decoration: none !important;
}
@media (max-width: 900px) {
    div.st-key-top_navbar {
        position: relative !important;
        padding: 12px 1.25rem !important;
        margin-bottom: 16px !important;
    }
    .block-container {
        padding: 1rem 1.25rem 2rem !important;
    }
}

/* Secondary Button (Use Sample Data Link) */
button[kind="secondary"], button[data-testid="stBaseButton-secondary"] {
    font-family: 'Inter', sans-serif !important;
    background: transparent !important;
    color: #3265df !important;
    border: none !important;
    box-shadow: none !important;
    font-weight: 600 !important;
    font-size: 13px !important;
    padding: 0 !important;
    min-height: auto !important;
    height: auto !important;
    line-height: 1.4 !important;
    text-align: right !important;
    margin: 0 !important;
    display: inline-block !important;
}
button[kind="secondary"]:hover, button[data-testid="stBaseButton-secondary"]:hover {
    color: #4d7fff !important;
    text-decoration: underline !important;
    background: transparent !important;
}

/* Spinner / Loader */
div[data-testid="stSpinner"] {
    font-family: 'Inter', sans-serif !important;
    color: var(--blue) !important;
    font-weight: 600 !important;
    font-size: 13.5px !important;
    padding: 10px 0 !important;
}
div[data-testid="stSpinner"] > div {
    border-color: var(--blue) transparent transparent transparent !important;
}

/* Records Table */
.records-table {
    width: 100%;
    margin-top: 8px;
}
.records-header {
    display: flex;
    justify-content: space-between;
    padding: 12px 20px;
    background: #f8fafc;
    border-radius: 8px;
    font-family: 'Inter', sans-serif !important;
    font-size: 12px !important;
    font-weight: 600 !important;
    color: var(--subtle) !important;
    letter-spacing: 0.1px !important;
    margin-bottom: 2px;
}
.record-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 14px 20px;
    border-bottom: 1px solid #f1f5f9;
}
.record-row:last-child {
    border-bottom: none;
}
.row-month {
    font-family: 'Inter', sans-serif !important;
    color: #1e293b !important;
    font-size: 14px !important;
    font-weight: 500 !important;
}
.row-sales {
    font-family: 'Inter', sans-serif !important;
    color: var(--navy) !important;
    font-size: 14px !important;
    font-weight: 750 !important;
    letter-spacing: -0.2px !important;
}

/* Responsive tweaks */
@media (max-width: 900px) {
    .prediction-box {
        flex-direction: column;
        align-items: flex-start;
        gap: 16px;
    }
    .pred-side {
        border-left: none;
        border-top: 1px solid #d7e1ef;
        padding-left: 0;
        padding-top: 14px;
        width: 100%;
    }
}
</style>
""", unsafe_allow_html=True)

# ------------------------------ Constants & Data Helpers ------------------------------
EMPTY_DF = pd.DataFrame(columns=["Month", "Month_Abbr", "Sales"])

MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
MONTHS_ABBR = {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m}

def money(number):
    num = int(round(float(number)))
    sign = "-" if num < 0 else ""
    s = str(abs(num))
    if len(s) <= 3:
        return f"{sign}₹{s}"
    last3 = s[-3:]
    rest = s[:-3]
    groups = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    groups.reverse()
    return f"{sign}₹{','.join(groups)},{last3}"

def clean_data(df):
    if df is None or df.empty:
        raise ValueError("The uploaded file is empty.")
    cols = {str(c).strip().lower(): c for c in df.columns}
    month_col = next((cols[k] for k in cols if k in ["month", "date", "period"]), None)
    sales_col = next((cols[k] for k in cols if k in ["sales", "revenue", "amount", "total sales"]), None)
    if month_col is None or sales_col is None:
        raise ValueError("Please include two columns named Month and Sales (Date and Revenue are also accepted).")
    
    out = df[[month_col, sales_col]].copy()
    out.columns = ["Month", "Sales"]
    out["Sales"] = pd.to_numeric(out["Sales"].astype(str).str.replace(r"[₹,$, ]", "", regex=True), errors="coerce")
    out = out.dropna(subset=["Month", "Sales"])
    if out.empty:
        raise ValueError("No valid sales rows were found. Check the Month and Sales columns.")
    if (out["Sales"] < 0).any():
        raise ValueError("Sales values cannot be negative.")
        
    full_months = []
    abbr_months = []
    year_abbrs = []
    order_keys = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        for i, val in enumerate(out["Month"].astype(str)):
            s = val.strip()
            low = s.lower()
            if low in MONTHS:
                m_num = MONTHS[low]
                full_months.append(calendar.month_name[m_num])
                abbr = calendar.month_abbr[m_num]
                abbr_months.append(abbr)
                year_abbrs.append(abbr)
                order_keys.append(m_num)
            elif low in MONTHS_ABBR:
                m_num = MONTHS_ABBR[low]
                full_months.append(calendar.month_name[m_num])
                abbr = calendar.month_abbr[m_num]
                abbr_months.append(abbr)
                year_abbrs.append(abbr)
                order_keys.append(m_num)
            else:
                dt = pd.to_datetime(s, errors="coerce")
                if pd.isna(dt):
                    full_months.append(s)
                    abbr = s[:3]
                    abbr_months.append(abbr)
                    year_abbrs.append(s[:6] if len(s) > 3 else abbr)
                    order_keys.append(i)
                else:
                    full_months.append(dt.strftime("%B %Y"))
                    abbr_months.append(dt.strftime("%b"))
                    year_abbrs.append(dt.strftime("%b '%y"))
                    order_keys.append(dt.year * 12 + dt.month)

    if len(set(abbr_months)) < len(abbr_months):
        abbr_months = year_abbrs

    out["Month"] = full_months
    out["Month_Abbr"] = abbr_months
    out["_order"] = order_keys
    out = out.sort_values("_order", kind="stable").reset_index(drop=True)
    return out[["Month", "Month_Abbr", "Sales"]]

def get_next_month_info(last_month_name, last_abbr):
    s = str(last_month_name).strip()
    low = s.lower()
    if low in MONTHS:
        nxt_num = (MONTHS[low] % 12) + 1
        return calendar.month_name[nxt_num], calendar.month_abbr[nxt_num]
    low_abbr = str(last_abbr).strip().lower()
    if low_abbr in MONTHS_ABBR:
        nxt_num = (MONTHS_ABBR[low_abbr] % 12) + 1
        return calendar.month_name[nxt_num], calendar.month_abbr[nxt_num]
    try:
        dt = pd.to_datetime(s, errors="raise")
        nxt = dt + pd.DateOffset(months=1)
        return nxt.strftime("%B"), nxt.strftime("%b")
    except Exception:
        return "Next Month", "Next"

def _initials(name_or_email):
    parts = [p for p in str(name_or_email or "").strip().split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    if parts:
        return parts[0][:2].upper()
    return "US"


CUSTOMER_COOKIE_NAME = "spd_customer_session"


def _activate_customer_session(auth_payload):
    st.session_state.auth_user = auth_payload
    st.session_state._auth_token = create_session_token(auth_payload)
    st.session_state._sync_auth_cookie = True
    st.session_state.pop("_clear_auth_cookie", None)
    st.session_state.pop("_auth_cookie_synced", None)


def render_auth_screen():
    inject_auth_split_styles()

    with st.container(border=False, key="auth_form_col"):
            logo_html = brand_logo_img_html(height_px=48, alt="SalesPredict — Sales Prediction Dashboard")
            st.markdown(f"""
            <div style="margin-bottom: 22px;">
              {logo_html}
              <div class="auth-brand-sub" style="margin-top: 8px !important;">Sign in or create an account to manage and predict your sales.</div>
            </div>
            <div class="auth-heading">Welcome</div>
            <div class="auth-subheading">Access your saved monthly sales history and forecasts.</div>
            """, unsafe_allow_html=True)

            if not get_firebase_web_api_key():
                st.info(
                    "Firebase Auth needs `[firebase_web] api_key` in `.streamlit/secrets.toml` "
                    "(see `.streamlit/secrets.toml.example`)."
                )

            sign_in_tab, sign_up_tab = st.tabs(["Sign In", "Sign Up"])

            with sign_in_tab:
                with st.form("signin_form", clear_on_submit=False, border=False):
                    email = st.text_input(
                        "Email address",
                        placeholder="you@company.com",
                        autocomplete="username",
                    )
                    password = st.text_input(
                        "Password",
                        type="password",
                        placeholder="Enter your password",
                        autocomplete="current-password",
                    )
                    submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)

                if submitted:
                    if not email.strip() or not password:
                        st.error("Please enter both email and password.")
                    else:
                        with st.spinner("Signing in and loading your account..."):
                            user, err = sign_in_with_email(email, password)
                            if err is None and user is not None:
                                recorded, rec_err, profile = record_customer_login_and_profile(
                                    uid=user["uid"],
                                    email=user["email"],
                                    full_name=user.get("display_name") or "",
                                    is_signup=False,
                                )
                                full_name = (
                                    profile.get("full_name")
                                    or user.get("display_name")
                                    or user["email"].split("@")[0]
                                )
                                business_name = profile.get("business_name", "")
                        if err or user is None:
                            st.error(err or "Sign in failed.")
                        else:
                            _activate_customer_session({
                                "uid": user["uid"],
                                "email": user["email"],
                                "full_name": full_name,
                                "business_name": business_name,
                            })
                            st.session_state.pop("sales_df", None)
                            st.session_state.pop("current_file_id", None)
                            if recorded:
                                st.session_state.firebase_notice = f"Welcome back, {full_name}!"
                            elif rec_err:
                                st.session_state.firebase_warning = f"Signed in, but could not record login in Firestore: {rec_err}"
                            st.rerun()

            with sign_up_tab:
                with st.form("signup_form", clear_on_submit=False, border=False):
                    full_name = st.text_input("Full Name", placeholder="Atik Mir")
                    business_name = st.text_input("Business Name (optional)", placeholder="Mir Retail")
                    new_email = st.text_input("Email address", placeholder="you@company.com")
                    new_password = st.text_input("Password", type="password", placeholder="At least 6 characters")
                    confirm_password = st.text_input("Confirm Password", type="password", placeholder="Re-enter password")
                    create_submitted = st.form_submit_button("Create Account", type="primary", use_container_width=True)

                if create_submitted:
                    if not full_name.strip() or not new_email.strip() or not new_password:
                        st.error("Please fill in your name, email, and password.")
                    elif len(new_password) < 6:
                        st.error("Password must be at least 6 characters.")
                    elif new_password != confirm_password:
                        st.error("Passwords do not match.")
                    else:
                        with st.spinner("Creating your account..."):
                            user, err = sign_up_with_email(new_email, new_password, display_name=full_name)
                            if err is None and user is not None:
                                recorded, rec_err = record_customer_login(
                                    uid=user["uid"],
                                    email=user["email"],
                                    full_name=full_name.strip(),
                                    business_name=business_name.strip(),
                                    is_signup=True,
                                )
                        if err or user is None:
                            st.error(err or "Could not create account.")
                        else:
                            _activate_customer_session({
                                "uid": user["uid"],
                                "email": user["email"],
                                "full_name": full_name.strip(),
                                "business_name": business_name.strip(),
                            })
                            st.session_state.pop("sales_df", None)
                            st.session_state.pop("current_file_id", None)
                            if recorded:
                                st.session_state.firebase_notice = "Account created and recorded in Firebase!"
                            elif rec_err:
                                st.session_state.firebase_warning = f"Account created, but could not record profile in Firestore: {rec_err}"
                            st.rerun()

    render_auth_visual_panel("customer")


# ------------------------------ Authentication Gate ------------------------------
auth_user = st.session_state.get("auth_user")
if auth_user is None and not st.session_state.get("_clear_auth_cookie"):
    restored, found_stale = restore_session_from_browser(CUSTOMER_COOKIE_NAME)
    if restored is not None:
        auth_user, restored_token = restored
        st.session_state.auth_user = auth_user
        st.session_state._auth_token = restored_token
        st.session_state._sync_auth_cookie = True
    elif found_stale:
        st.session_state["_clear_auth_cookie"] = True

if auth_user is None:
    render_auth_screen()
    if st.session_state.pop("_clear_auth_cookie", False) or get_cookie_value(CUSTOMER_COOKIE_NAME):
        sync_browser_cookie(CUSTOMER_COOKIE_NAME, None)
    st.stop()

if st.session_state.pop("_sync_auth_cookie", False) or not st.session_state.get("_auth_cookie_synced"):
    active_token = st.session_state.get("_auth_token") or create_session_token(auth_user)
    st.session_state._auth_token = active_token
    sync_browser_cookie(CUSTOMER_COOKIE_NAME, active_token)
    st.session_state._auth_cookie_synced = True

user_uid = auth_user["uid"]

# ------------------------------ Session State Initialization ------------------------------
if "sales_df" not in st.session_state:
    firebase_df = None
    with st.spinner("Loading your sales dashboard..."):
        try:
            firebase_df = load_sales_from_firebase(uid=user_uid)
        except Exception:
            firebase_df = None

    if firebase_df is not None:
        st.session_state.sales_df = firebase_df
        st.session_state.current_file_id = "firebase"
    else:
        st.session_state.sales_df = EMPTY_DF.copy()
        st.session_state.current_file_id = "empty"
if "current_file_id" not in st.session_state:
    st.session_state.current_file_id = "empty"

if notice := st.session_state.pop("firebase_notice", None):
    st.toast(notice, icon="🔥")
if warning := st.session_state.pop("firebase_warning", None):
    st.warning(warning)

df = st.session_state.sales_df

# ------------------------------ Topbar Header ------------------------------
display_name = html.escape(auth_user.get("full_name") or auth_user.get("email") or "Customer")
display_role = html.escape(auth_user.get("business_name") or auth_user.get("email") or "Customer")
avatar_text = html.escape(_initials(auth_user.get("full_name") or auth_user.get("email")))

with st.container(border=False, key="top_navbar"):
    nav_brand, nav_reset, nav_signout, nav_account = st.columns(
        [4.3, 0.95, 0.72, 1.53],
        vertical_alignment="center",
        gap="small",
    )
    with nav_brand:
        topbar_logo = brand_logo_img_html(
            height_px=42, alt="SalesPredict — Sales Prediction Dashboard"
        )
        st.markdown(
            f'<div class="brand" style="display: flex; align-items: center;">{topbar_logo}</div>',
            unsafe_allow_html=True,
        )
    with nav_reset:
        if st.button(
            "↺ Reset Data",
            type="secondary",
            key="reset_btn",
            disabled=df.empty,
            use_container_width=False,
        ):
            with st.spinner("Resetting all sales data..."):
                if get_firestore_client() is not None:
                    ok, reset_err = reset_sales_in_firebase(uid=user_uid)
                    if ok:
                        st.session_state.firebase_notice = "All sales data has been reset."
                    elif reset_err:
                        st.session_state.firebase_warning = f"Reset locally, but could not clear Firebase: {reset_err}"
                else:
                    st.session_state.firebase_notice = "All sales data has been reset."
                st.session_state.sales_df = EMPTY_DF.copy()
                st.session_state.current_file_id = "empty"
                st.session_state["uploader_version"] = st.session_state.get("uploader_version", 0) + 1
            st.rerun()
    with nav_signout:
        if st.button("Sign Out", type="secondary", key="signout_btn", use_container_width=False):
            revoke_session_token(
                st.session_state.get("_auth_token") or get_cookie_value(CUSTOMER_COOKIE_NAME)
            )
            for key in (
                "auth_user",
                "_auth_token",
                "_auth_cookie_synced",
                "_sync_auth_cookie",
                "sales_df",
                "current_file_id",
            ):
                st.session_state.pop(key, None)
            st.session_state["_clear_auth_cookie"] = True
            st.rerun()
    with nav_account:
        st.markdown(
            f"""
            <div class="profile">
              <div>
                <div class="profile-name">{display_name}</div>
                <div class="profile-role">{display_role}</div>
              </div>
              <div class="profile-avatar">{avatar_text}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

# ------------------------------ Prediction & Metrics Calculation ------------------------------
if len(df) == 0:
    forecast = 0.0
    best_idx = 0
    best_month = "—"
    best_sales = 0.0
    average = 0.0
    total = 0.0
    last_sales = 0.0
    change = 0.0
    last_full = "—"
    last_abbr = "—"
    next_label, next_abbr = "Next Month", "Next"
else:
    if len(df) < 2:
        forecast = float(df["Sales"].iloc[-1])
    else:
        from sklearn.linear_model import LinearRegression

        model = LinearRegression()
        model.fit(np.arange(len(df)).reshape(-1, 1), df["Sales"].values)
        forecast = max(0.0, float(model.predict(np.array([[len(df)]]))[0]))
        forecast = round(forecast / 500) * 500

    best_idx = int(df["Sales"].idxmax())
    best_month = str(df.loc[best_idx, "Month"])
    best_sales = float(df.loc[best_idx, "Sales"])
    average = float(df["Sales"].mean())
    total = float(df["Sales"].sum())
    last_sales = float(df["Sales"].iloc[-1])
    change = ((forecast - last_sales) / last_sales * 100) if last_sales else 0.0

    last_full = df["Month"].iloc[-1]
    last_abbr = df["Month_Abbr"].iloc[-1]
    next_label, next_abbr = get_next_month_info(last_full, last_abbr)

# ------------------------------ KPI Cards Row ------------------------------
kpi_cols = st.columns(4, gap="medium")

# Card 1: Total Sales
with kpi_cols[0]:
    st.markdown(f"""
    <div class="kpi-card">
      <div class="kpi-head">
        <span class="kpi-title">Total Sales</span>
        <span class="kpi-icon-wrap">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#4d7fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="2" y="5" width="20" height="14" rx="2"></rect>
            <line x1="2" y1="10" x2="22" y2="10"></line>
          </svg>
        </span>
      </div>
      <div class="kpi-value">{money(total) if len(df) else '—'}</div>
      <div class="kpi-sub">{f'Across the last {len(df)} months' if len(df) else 'Upload sales data to calculate'}</div>
    </div>
    """, unsafe_allow_html=True)

# Card 2: Average Monthly Sales
with kpi_cols[1]:
    st.markdown(f"""
    <div class="kpi-card">
      <div class="kpi-head">
        <span class="kpi-title">Average Monthly Sales</span>
        <span class="kpi-icon-wrap">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#4d7fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="22 12 18 12 15 21 9 3 6 12 2 12"></polyline>
          </svg>
        </span>
      </div>
      <div class="kpi-value">{money(average) if len(df) else '—'}</div>
      <div class="kpi-sub">{'Based on monthly average' if len(df) else 'No records uploaded yet'}</div>
    </div>
    """, unsafe_allow_html=True)

# Card 3: Best Sales Month
with kpi_cols[2]:
    st.markdown(f"""
    <div class="kpi-card">
      <div class="kpi-head">
        <span class="kpi-title">Best Sales Month</span>
        <span class="kpi-icon-wrap">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#4d7fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6"></path>
            <path d="M18 9h1.5a2.5 2.5 0 0 0 0-5H18"></path>
            <path d="M4 22h16"></path>
            <path d="M10 14.66V17c0 .55-.45 1-1 1H8c-.55 0-1 .45-1 1s.45 1 1 1h8c.55 0 1-.45 1-1s-.45-1-1-1h-1c-.55 0-1-.45-1-1v-2.34"></path>
            <path d="M6 4h12v6a6 6 0 0 1-12 0V4Z"></path>
          </svg>
        </span>
      </div>
      <div class="kpi-value">{html.escape(best_month)}</div>
      <div class="kpi-sub">{f'{money(best_sales)} in sales' if len(df) else 'No records uploaded yet'}</div>
    </div>
    """, unsafe_allow_html=True)

# Card 4: Next Month's Predicted Sales
with kpi_cols[3]:
    st.markdown(f"""
    <div class="kpi-card kpi-card-highlight">
      <div class="kpi-head">
        <span class="kpi-title">Next Month's Predicted Sales</span>
        <span class="kpi-icon-blue">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="7 7 17 7 17 17"></polyline>
            <line x1="7" y1="17" x2="17" y2="7"></line>
          </svg>
        </span>
      </div>
      <div class="kpi-value">{money(forecast) if len(df) else '—'}</div>
      <div class="kpi-sub {'green' if change >= 0 else 'red'}">{f'{"↗" if change >= 0 else "↘"} {abs(change):.0f}% {"above" if change >= 0 else "below"} {html.escape(str(last_full))}' if len(df) else 'Waiting for sales upload'}</div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

# ------------------------------ Action Panels (Exact match to media_1795674005159_e8a5ea9c.png) ------------------------------
row2_col1, row2_col2 = st.columns([1, 1], gap="medium")

with row2_col1:
    with st.container(border=True, key="upload_card"):
        st.markdown("""
        <div class="section-title">Upload Your Sales Data</div>
        <div class="section-sub">Upload your CSV or Excel file to understand your sales performance.</div>
        """, unsafe_allow_html=True)
        
        uploader_key = f"file_uploader_{st.session_state.get('uploader_version', 0)}"
        uploaded = st.file_uploader(
            "Drag and drop your file here",
            type=["csv", "xlsx", "xls"],
            label_visibility="collapsed",
            key=uploader_key,
        )
        
        st.markdown("""
        <div style="display: flex; align-items: center; gap: 8px; color: #8293ad; font-size: 13px; font-weight: 400; line-height: 1.4; margin: 0;">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#8293ad" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
            <polyline points="14 2 14 8 20 8"></polyline>
            <line x1="16" y1="13" x2="8" y2="13"></line>
            <line x1="16" y1="17" x2="8" y2="17"></line>
          </svg>
          <span>Your file should contain Month and Sales columns.</span>
        </div>
        """, unsafe_allow_html=True)

        # Handle file upload safely without infinite rerun loops
        new_file_id = f"{uploaded.name}_{uploaded.size}" if uploaded is not None else None
        if uploaded is not None and st.session_state.get("current_file_id") != new_file_id:
            try:
                with st.spinner("Processing file and generating predictions..."):
                    raw = pd.read_excel(uploaded) if uploaded.name.lower().endswith((".xlsx", ".xls")) else pd.read_csv(uploaded)
                    cleaned = clean_data(raw)
                    st.session_state.sales_df = cleaned
                    st.session_state.current_file_id = new_file_id
                    if get_firestore_client() is not None:
                        saved, err = save_sales_to_firebase(
                            cleaned, source_name=uploaded.name, uid=user_uid
                        )
                        if saved:
                            st.session_state.firebase_notice = "Sales data synced to Firebase."
                        elif err:
                            st.session_state.firebase_warning = f"Could not save to Firebase: {err}"
                st.rerun()
            except Exception as e:
                st.error(f"Error reading file: {e}")
        elif uploaded is None and st.session_state.get("current_file_id") not in [None, "empty", "firebase"]:
            firebase_df = None
            with st.spinner("Loading saved sales data..."):
                try:
                    firebase_df = load_sales_from_firebase(uid=user_uid)
                except Exception:
                    firebase_df = None
            if firebase_df is not None:
                st.session_state.sales_df = firebase_df
                st.session_state.current_file_id = "firebase"
            else:
                st.session_state.sales_df = EMPTY_DF.copy()
                st.session_state.current_file_id = "empty"
            st.rerun()

with row2_col2:
    with st.container(border=True, key="predict_card"):
        pred_head_left, pred_head_right = st.columns([2.35, 1.25])
        with pred_head_left:
            st.markdown("""
            <div class="section-title">Predict Next Month's Sales</div>
            <div class="section-sub" style="margin-bottom: 0;">See how much you could sell next month based on your previous sales.</div>
            """, unsafe_allow_html=True)
        with pred_head_right:
            predict_clicked = st.button(
                "✨ Predict Next Month",
                type="primary",
                key="pred_btn",
                use_container_width=False,
                disabled=df.empty,
            )
            if predict_clicked and not df.empty:
                if get_firestore_client() is not None:
                    saved, err = save_forecast_to_firebase(
                        next_label, forecast, last_sales, change, uid=user_uid
                    )
                    if saved:
                        st.toast("Prediction updated and saved to Firebase!", icon="✨")
                    else:
                        st.toast(f"Prediction updated (Firebase save failed: {err})", icon="⚠️")
                else:
                    st.toast("Sales prediction updated successfully!", icon="✨")

        st.markdown(f"""
        <div class="prediction-box">
          <div class="pred-left">
            <div class="pred-label">Predicted Sales</div>
            <div class="pred-value">{money(forecast) if len(df) else '—'}</div>
            <div class="pred-small">{f'Expected for {html.escape(str(next_label))}' if len(df) else 'Upload sales CSV/Excel to predict'}</div>
          </div>
          <div class="pred-right-wrap">
            <div class="pred-divider"></div>
            <div class="pred-mid">
              <div class="pred-side-label">Previous Month</div>
              <div class="pred-side-value">{money(last_sales) if len(df) else '—'}</div>
            </div>
            <div class="pred-right">
              <div class="pred-side-label">Expected Change</div>
              <div class="pred-side-value {('green-text' if change >= 0 else 'red-text') if len(df) else ''}">
                {f"{'↑ +' if change >= 0 else '↓ -'}{abs(change):.0f}%" if len(df) else '—'}
              </div>
            </div>
          </div>
        </div>
        """, unsafe_allow_html=True)

# ------------------------------ Chart 1: Sales History ------------------------------
with st.container(border=True, key="sales_history_card"):
    sh_head_left, sh_head_right = st.columns([3, 1])
    with sh_head_left:
        st.markdown(f"""
        <div class="section-title">Sales History</div>
        <div class="section-sub">{f'Track your actual sales performance over the last {len(df)} months.' if len(df) else 'Upload a CSV or Excel file to view your sales history.'}</div>
        """, unsafe_allow_html=True)
    with sh_head_right:
        st.markdown("""
        <div style="display: flex; justify-content: flex-end; align-items: center; gap: 6px; color: #687c9a; font-family: 'Inter', sans-serif; font-size: 12px; font-weight: 500; height: 100%;">
          <span style="display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: #4d7fff;"></span> Actual sales
        </div>
        """, unsafe_allow_html=True)

    if df.empty:
        st.info("No sales data uploaded yet. Upload your monthly CSV or Excel file above to see charts.")
    else:
        x_labels = df["Month_Abbr"].tolist() if "Month_Abbr" in df.columns else [m[:3] for m in df["Month"]]
        y_values = df["Sales"].tolist()

        # Dynamic hover tooltip data for all months
        full_months = df["Month"].tolist()
        sales_formatted = [money(val) for val in df["Sales"].tolist()]
        custom_data = np.stack((full_months, sales_formatted), axis=-1)

        fig_hist = go.Figure()
        fig_hist.add_trace(go.Scatter(
            x=x_labels,
            y=y_values,
            mode="lines+markers",
            line=dict(color="#4d7fff", width=2.8),
            marker=dict(size=8, color="white", line=dict(color="#4d7fff", width=2.5)),
            fill="tozeroy",
            fillcolor="rgba(77, 127, 255, 0.04)",
            customdata=custom_data,
            hovertemplate=(
                "<span style='font-family:Inter,sans-serif;font-size:11px;opacity:0.85;'>%{customdata[0]}</span><br>"
                "<b style='font-family:Inter,sans-serif;font-size:13px;line-height:1.4;'>%{customdata[1]}</b>"
                "<extra></extra>"
            ),
            hoverlabel=dict(
                bgcolor="#192f55",
                bordercolor="#192f55",
                font=dict(color="#ffffff", family="Inter, sans-serif", size=12),
                align="auto"
            )
        ))

        min_y = min(y_values) * 0.7
        y_max = max(y_values)
        y_upper = max(10000, int(np.ceil(y_max / 10000) * 10000) + 10000)

        fig_hist.update_layout(
            height=320,
            margin=dict(l=10, r=10, t=20, b=10),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Inter, -apple-system, sans-serif", color="#8293ad", size=11),
            showlegend=False,
            hovermode="closest",
            hoverdistance=30,
            hoverlabel=dict(
                bgcolor="#192f55",
                bordercolor="#192f55",
                font=dict(color="#ffffff", family="Inter, sans-serif", size=12),
                align="auto"
            ),
            xaxis=dict(
                showgrid=False,
                zeroline=False,
                tickfont=dict(family="Inter, sans-serif", color="#8293ad", size=11, weight=500),
                fixedrange=True
            ),
            yaxis=dict(
                range=[min_y, y_upper],
                tickprefix="₹",
                tickformat=",",
                showgrid=True,
                gridcolor="#f1f5f9",
                zeroline=False,
                tickfont=dict(family="Inter, sans-serif", color="#8293ad", size=11, weight=500),
                fixedrange=True
            )
        )
        st.plotly_chart(fig_hist, use_container_width=True, config={"displayModeBar": False})

# ------------------------------ Chart 2: Sales Forecast ------------------------------
with st.container(border=True, key="sales_forecast_card"):
    fc_head_left, fc_head_right = st.columns([2.5, 2])
    with fc_head_left:
        st.markdown("""
        <div class="section-title">Sales Forecast</div>
        <div class="section-sub">See how your sales could change next month.</div>
        """, unsafe_allow_html=True)
    with fc_head_right:
        st.markdown(f"""
        <div style="display: flex; justify-content: flex-end; align-items: center; gap: 20px; height: 100%;">
          <div style="background: #f0fdf4; border: 1px solid #dcfce7; border-radius: 10px; padding: 6px 14px; text-align: left;">
            <div style="font-family: 'Inter', sans-serif; font-size: 11px; color: #687c9a; font-weight: 500;">{html.escape(str(next_label))} prediction</div>
            <div style="font-family: 'Inter', sans-serif; font-size: 16px; font-weight: 800; color: #0ba56a; line-height: 1.2; letter-spacing: -0.3px;">{money(forecast) if len(df) else '—'}</div>
          </div>
          <div style="display: flex; align-items: center; gap: 14px; font-family: 'Inter', sans-serif; font-size: 12px; color: #687c9a; font-weight: 500;">
            <div style="display: flex; align-items: center; gap: 6px;">
              <span style="display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: #4d7fff;"></span> Actual sales
            </div>
            <div style="display: flex; align-items: center; gap: 6px;">
              <span style="display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: #0ba56a;"></span> Predicted sales
            </div>
          </div>
        </div>
        """, unsafe_allow_html=True)

    if df.empty:
        st.info("Upload at least 2 months of sales records to generate a forecast chart.")
    else:
        recent_df = df.tail(6).copy()
        rec_abbrs = recent_df["Month_Abbr"].tolist() if "Month_Abbr" in recent_df.columns else [m[:3] for m in recent_df["Month"]]
        rec_sales = recent_df["Sales"].tolist()

        pred_x_label = f"{next_abbr} - Predicted"

        fig_fc = go.Figure()

        # Actual recent sales line
        fig_fc.add_trace(go.Scatter(
            x=rec_abbrs,
            y=rec_sales,
            mode="lines+markers",
            line=dict(color="#4d7fff", width=2.8),
            marker=dict(size=8, color="white", line=dict(color="#4d7fff", width=2.5)),
            hovertemplate="%{x}<br>₹%{y:,.0f}<extra></extra>"
        ))

        # Forecast dashed line to next month
        fig_fc.add_trace(go.Scatter(
            x=[rec_abbrs[-1], pred_x_label],
            y=[rec_sales[-1], forecast],
            mode="lines+markers",
            line=dict(color="#0ba56a", width=2.8, dash="dash"),
            marker=dict(size=[0, 9], color="#0ba56a", line=dict(color="white", width=2.5)),
            hovertemplate="%{x}<br>₹%{y:,.0f}<extra></extra>"
        ))

        fc_all_y = rec_sales + [forecast]
        fc_min_y = min(fc_all_y) * 0.85
        fc_max_y = max(fc_all_y)
        fc_upper = max(10000, int(np.ceil(fc_max_y / 10000) * 10000) + 10000)

        x_vals = rec_abbrs + [pred_x_label]
        x_display_texts = rec_abbrs + [f'<b style="font-family:Inter,sans-serif;color:#078b59;">{pred_x_label}</b>']

        fig_fc.update_layout(
            height=320,
            margin=dict(l=10, r=10, t=20, b=10),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Inter, -apple-system, sans-serif", color="#8293ad", size=11),
            showlegend=False,
            xaxis=dict(
                tickvals=x_vals,
                ticktext=x_display_texts,
                showgrid=False,
                zeroline=False,
                tickfont=dict(family="Inter, sans-serif", color="#8293ad", size=11, weight=500),
                fixedrange=True
            ),
            yaxis=dict(
                range=[fc_min_y, fc_upper],
                tickprefix="₹",
                tickformat=",",
                showgrid=True,
                gridcolor="#f1f5f9",
                zeroline=False,
                tickfont=dict(family="Inter, sans-serif", color="#8293ad", size=11, weight=500),
                fixedrange=True
            )
        )
        st.plotly_chart(fig_fc, use_container_width=True, config={"displayModeBar": False})

# ------------------------------ Table: Sales History ------------------------------
with st.container(border=True, key="sales_records_card"):
    tbl_left, tbl_right = st.columns([3, 1])
    with tbl_left:
        st.markdown("""
        <div class="section-title">Sales History</div>
        <div class="section-sub">A complete view of your monthly sales records.</div>
        """, unsafe_allow_html=True)
    with tbl_right:
        st.markdown(f"""
        <div style="display: flex; justify-content: flex-end; align-items: center; height: 100%;">
          <div style="font-family: 'Inter', sans-serif; background: #f1f5fa; color: #7185a3; font-size: 12px; font-weight: 600; padding: 5px 12px; border-radius: 6px;">
            {len(df)} records
          </div>
        </div>
        """, unsafe_allow_html=True)

    if df.empty:
        st.info("No monthly records available yet.")
    else:
        rows_html = "".join([
            f'<div class="record-row"><span class="row-month">{html.escape(str(row["Month"]))}</span><span class="row-sales">{money(row["Sales"])}</span></div>'
            for _, row in df.iterrows()
        ])

        st.markdown(
            f'<div class="records-table"><div class="records-header"><span>Month</span><span>Actual Sales</span></div><div>{rows_html}</div></div>',
            unsafe_allow_html=True
        )
