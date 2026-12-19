import streamlit as st


def apply_theme():
    """Apply a consistent, clean visual system across Capacity Connect."""
    st.markdown(
        """
        <style>
        :root {
            --cc-navy: #142B4A;
            --cc-blue: #245B9A;
            --cc-teal: #168C8C;
            --cc-bg: #F4F7FB;
            --cc-text: #1D2939;
            --cc-muted: #667085;
            --cc-border: #E3EAF2;
        }
        .stApp { background: var(--cc-bg); color: var(--cc-text); }
        [data-testid="stHeader"] { background: rgba(244,247,251,.92); }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #142B4A 0%, #1D416B 100%);
            border-right: 1px solid rgba(255,255,255,.08);
        }
        [data-testid="stSidebar"] * { color: #F7FAFF !important; }
        [data-testid="stSidebar"] [data-testid="stRadio"] label {
            padding: .45rem .55rem; border-radius: 8px;
        }
        [data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
            background: rgba(255,255,255,.10);
        }
        h1, h2, h3 { color: var(--cc-navy); letter-spacing: -.02em; }
        h1 { font-weight: 750; }
        [data-testid="stMetric"] {
            background: #FFFFFF; border: 1px solid var(--cc-border);
            padding: 16px 18px; border-radius: 13px;
            box-shadow: 0 3px 12px rgba(16,40,72,.04);
        }
        [data-testid="stMetricLabel"] { color: var(--cc-muted); }
        [data-testid="stMetricValue"] { color: var(--cc-navy); font-weight: 750; }
        [data-testid="stVerticalBlockBorderWrapper"] {
            background: #FFFFFF; border-color: var(--cc-border) !important;
            border-radius: 14px;
        }
        div.stButton > button, div.stFormSubmitButton > button {
            border-radius: 9px; border: 1px solid #245B9A;
            background: #245B9A; color: #FFFFFF; font-weight: 600;
            padding: .48rem 1rem; transition: .15s ease-in-out;
        }
        div.stButton > button:hover, div.stFormSubmitButton > button:hover {
            background: #194777; border-color: #194777; color: #FFFFFF;
        }
        div[data-testid="stDownloadButton"] button {
            border-radius: 9px; border: 1px solid var(--cc-border);
        }
        input, textarea, [data-baseweb="select"] > div {
            border-radius: 8px !important;
        }
        [data-testid="stTabs"] button { font-weight: 600; }
        hr { border-color: var(--cc-border); }
        [data-testid="stAlert"] { animation: cc-alert-timeout 30s ease-out forwards; }
        @keyframes cc-alert-timeout { 0%, 96% { opacity: 1; } 100% { opacity: 0; visibility: hidden; }
        .cc-eyebrow { color: var(--cc-teal); text-transform: uppercase;
            font-size: .76rem; font-weight: 750; letter-spacing: .12em; }
        .cc-subtitle { color: var(--cc-muted); font-size: 1rem; margin-top: -.45rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )
