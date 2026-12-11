"""
AquaLoop AI (HydroCortex) — Mint Green x Dark Forest Neo-Brutalism Design System.
Strict Brand Palette:
  - Mint Green:  #A7F3D0
  - Dark Forest: #102A27
Supporting Neutrals:
  - White:       #FFFFFF
  - Off-white:   #F5F7F2
  - Light grey:  #E5E7EB
"""
import base64
import html
import json
from pathlib import Path
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

# ================= STRICT DESIGN TOKENS =================
PALETTE = {
    "mint": "#A7F3D0",
    "forest": "#102A27",
    "white": "#FFFFFF",
    "offwhite": "#F5F7F2",
    "grey": "#E5E7EB",
}

ACTION_STYLE = {
    "REUSE": {
        "bg": "#A7F3D0", "ink": "#102A27", "tag_bg": "#102A27", "tag_ink": "#A7F3D0",
        "tag": "OPTIMAL", "icon": "♻",
    },
    "TREAT": {
        "bg": "#F5F7F2", "ink": "#102A27", "tag_bg": "#A7F3D0", "tag_ink": "#102A27",
        "tag": "PROCESS", "icon": "⚙",
    },
    "DISCHARGE": {
        "bg": "#102A27", "ink": "#FFFFFF", "tag_bg": "#A7F3D0", "tag_ink": "#102A27",
        "tag": "BLOWDOWN", "icon": "▲",
    },
    "HOLD / VERIFY": {
        "bg": "#E5E7EB", "ink": "#102A27", "tag_bg": "#102A27", "tag_ink": "#FFFFFF",
        "tag": "FAIL-SAFE", "icon": "■",
    },
}

STATUS_STYLE = {
    "OK": ("#A7F3D0", "#102A27"),
    "NORMAL": ("#A7F3D0", "#102A27"),
    "PASS": ("#A7F3D0", "#102A27"),
    "LIVE": ("#A7F3D0", "#102A27"),
    "WARN": ("#F5F7F2", "#102A27"),
    "WARNING": ("#F5F7F2", "#102A27"),
    "INFO": ("#FFFFFF", "#102A27"),
    "CRIT": ("#102A27", "#A7F3D0"),
    "CRITICAL": ("#102A27", "#A7F3D0"),
    "FAIL": ("#102A27", "#A7F3D0"),
    "HOLD": ("#E5E7EB", "#102A27"),
}

CHART_SERIES = [
    {"color": "#102A27", "dash": "solid", "width": 2.6},
    {"color": "#102A27", "dash": "dash", "width": 2.2},
    {"color": "#A7F3D0", "dash": "solid", "width": 3.0},
    {"color": "#102A27", "dash": "dot", "width": 2.0},
]

BAR_FILLS = ["#A7F3D0", "#102A27", "#F5F7F2", "#E5E7EB", "#FFFFFF"]


def _esc(val):
    return html.escape(str(val))


@st.cache_data
def _comic_relief_font_css():
    fonts_dir = Path(__file__).resolve().parents[1] / "assets" / "fonts"
    reg = fonts_dir / "ComicRelief-Regular.ttf"
    bold = fonts_dir / "ComicRelief-Bold.ttf"
    rules = []
    if reg.exists():
        b64_reg = base64.b64encode(reg.read_bytes()).decode("ascii")
        rules.append(
            f"@font-face {{ font-family: 'Comic Relief'; src: url(data:font/ttf;base64,{b64_reg}) format('truetype'); font-weight: 400; font-style: normal; font-display: swap; }}"
        )
    if bold.exists():
        b64_bold = base64.b64encode(bold.read_bytes()).decode("ascii")
        for w in (700, 800):
            rules.append(
                f"@font-face {{ font-family: 'Comic Relief'; src: url(data:font/ttf;base64,{b64_bold}) format('truetype'); font-weight: {w}; font-style: normal; font-display: swap; }}"
            )
    return "\n".join(rules)


# ================= GLOBAL CSS =================
def inject_theme_css():
    font_faces = _comic_relief_font_css()
    st.markdown(f"<style>{font_faces}</style>", unsafe_allow_html=True)
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;700;800&family=Space+Grotesk:wght@600;700;800&display=swap');

        :root {
            --nb-mint: #A7F3D0;
            --nb-forest: #102A27;
            --nb-white: #FFFFFF;
            --nb-offwhite: #F5F7F2;
            --nb-grey: #E5E7EB;
            --nb-shadow: 4px 4px 0px #102A27;
            --nb-border: 2.5px solid #102A27;
            --nb-radius: 6px;
        }

        /* ---- App Canvas ---- */
        html, body, [data-testid="stAppViewContainer"], .stApp,
        p, button, input, select, textarea, label,
        span:not([data-testid="stIconMaterial"]):not(.material-symbols-rounded):not(.material-icons) {
            font-family: 'Comic Relief', 'Space Grotesk', sans-serif !important;
        }

        [data-testid="stIconMaterial"],
        .material-symbols-rounded,
        .material-icons {
            font-family: 'Material Symbols Rounded', 'Material Icons', sans-serif !important;
        }

        html, body, [data-testid="stAppViewContainer"], .stApp {
            background-color: var(--nb-offwhite) !important;
            color: var(--nb-forest) !important;
        }

        [data-testid="stHeader"] {
            background: rgba(245, 247, 242, 0.97) !important;
            border-bottom: 2.5px solid #102A27 !important;
        }
        [data-testid="stHeader"] *,
        [data-testid="stToolbar"] * {
            color: #102A27 !important;
        }

        .block-container {
            padding-top: 3.75rem !important;
            padding-bottom: 3rem !important;
            max-width: 1440px !important;
        }

        h1, h2, h3, h4 {
            font-family: 'Comic Relief', 'Comic Relief', 'Space Grotesk', sans-serif !important;
            color: #102A27 !important;
            font-weight: 800 !important;
            letter-spacing: -0.01em !important;
        }

        /* High-contrast labels & captions in main area */
        [data-testid="stMain"] [data-testid="stWidgetLabel"],
        [data-testid="stMain"] [data-testid="stWidgetLabel"] p,
        [data-testid="stMain"] [data-testid="stWidgetLabel"] span,
        [data-testid="stMain"] label,
        [data-testid="stMain"] label p,
        [data-testid="stMain"] [data-testid="stCaptionContainer"] p,
        [data-testid="stMain"] [data-testid="stSliderTickBarMin"],
        [data-testid="stMain"] [data-testid="stSliderTickBarMax"],
        [data-testid="stMain"] [data-testid="stThumbValue"] {
            color: #102A27 !important;
            font-weight: 700 !important;
        }

        /* ---- Dark Forest Sidebar ---- */
        [data-testid="stSidebar"] {
            background-color: #102A27 !important;
            border-right: 3px solid #102A27 !important;
        }

        [data-testid="stSidebar"] * {
            color: #F5F7F2;
        }

        [data-testid="stSidebarHeader"] {
            padding: 0.6rem 1rem 0.2rem 1rem !important;
            min-height: 0 !important;
            height: auto !important;
        }

        [data-testid="stSidebarUserContent"] {
            padding-top: 0.35rem !important;
            padding-bottom: 1.5rem !important;
        }

        /* Sidebar Navigation Buttons (Primary = Active Mint Green, Secondary = Inactive Dark Forest) */
        [data-testid="stSidebar"] .stButton {
            margin-bottom: -6px !important;
        }

        [data-testid="stSidebar"] .stButton > button {
            width: 100% !important;
            justify-content: flex-start !important;
            text-align: left !important;
            border-radius: 6px !important;
            padding: 0.46rem 0.72rem !important;
            font-family: 'Comic Relief', 'Space Grotesk', sans-serif !important;
            font-size: 0.80rem !important;
            letter-spacing: 0.02em !important;
            white-space: nowrap !important;
            overflow: hidden !important;
            text-overflow: ellipsis !important;
            transition: transform 0.1s ease, background 0.12s ease !important;
        }

        [data-testid="stSidebar"] .stButton > button[kind="secondary"] {
            background: #163632 !important;
            color: #F5F7F2 !important;
            border: 1.5px solid rgba(167, 243, 208, 0.28) !important;
            box-shadow: none !important;
            font-weight: 600 !important;
        }

        [data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover {
            background: #1D4540 !important;
            border-color: #A7F3D0 !important;
            transform: translate(-1px, -1px);
        }

        [data-testid="stSidebar"] .stButton > button[kind="primary"] {
            background: #A7F3D0 !important;
            color: #102A27 !important;
            border: 2px solid #FFFFFF !important;
            box-shadow: 3px 3px 0px #000000 !important;
            font-weight: 800 !important;
        }

        [data-testid="stSidebar"] .stButton > button[kind="primary"] p,
        [data-testid="stSidebar"] .stButton > button[kind="primary"] span {
            color: #102A27 !important;
            font-weight: 800 !important;
        }

        /* Sidebar unified selectboxes & inputs (fix double-box arrow glitch) */
        [data-testid="stSidebar"] [data-baseweb="select"] {
            background-color: #163632 !important;
            border: 2px solid #A7F3D0 !important;
            border-radius: 6px !important;
            box-shadow: 3px 3px 0px #000000 !important;
            overflow: hidden !important;
        }

        [data-testid="stSidebar"] [data-baseweb="select"] *,
        [data-testid="stSidebar"] [data-baseweb="select"] > div,
        [data-testid="stSidebar"] [data-baseweb="select"] > div > div {
            background-color: transparent !important;
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            color: #FFFFFF !important;
        }

        [data-testid="stSidebar"] [data-baseweb="select"] svg {
            fill: #A7F3D0 !important;
            color: #A7F3D0 !important;
        }

        /* Sidebar Expander clean icon + text spacing */
        [data-testid="stSidebar"] [data-testid="stExpander"] summary {
            padding: 0.55rem 0.75rem !important;
            gap: 8px !important;
        }

        /* High-contrast sidebar toggle & checkbox */
        [data-testid="stSidebar"] [data-testid="stCheckbox"] label span[role="checkbox"],
        [data-testid="stSidebar"] [data-baseweb="checkbox"] > div:first-child {
            border: 2px solid #A7F3D0 !important;
            background-color: #163632 !important;
        }
        [data-testid="stSidebar"] [data-baseweb="checkbox"]:has(input:checked) > div:first-child {
            background-color: #A7F3D0 !important;
        }
        [data-testid="stSidebar"] [data-baseweb="checkbox"] > div:first-child > div {
            background-color: #FFFFFF !important;
            border: 1.5px solid #102A27 !important;
        }

        [data-testid="stSidebar"] input[type="number"],
        [data-testid="stSidebar"] input[type="text"] {
            background-color: #163632 !important;
            color: #FFFFFF !important;
            border: 2px solid #A7F3D0 !important;
            border-radius: 6px !important;
        }

        [data-testid="stSidebar"] [data-testid="stNumberInput"] > div {
            background-color: #163632 !important;
            border: 2px solid #A7F3D0 !important;
            border-radius: 6px !important;
            overflow: hidden !important;
        }

        [data-testid="stSidebar"] [data-testid="stNumberInput"] input {
            border: none !important;
        }

        [data-testid="stSidebar"] [data-testid="stExpander"] {
            background: #163632 !important;
            border: 2px solid #A7F3D0 !important;
            border-radius: 6px !important;
            box-shadow: 3px 3px 0px #000000 !important;
        }

        [data-testid="stSidebar"] [data-testid="stExpander"] summary {
            color: #A7F3D0 !important;
            font-weight: 700 !important;
            font-family: 'Comic Relief', 'Space Grotesk', sans-serif !important;
        }

        [data-testid="stSidebar"] [data-testid="stExpander"] summary svg {
            fill: #A7F3D0 !important;
            color: #A7F3D0 !important;
        }

        [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {
            color: #A7F3D0 !important;
            font-family: 'Comic Relief', 'JetBrains Mono', monospace !important;
            font-size: 0.72rem !important;
            font-weight: 700 !important;
            text-transform: uppercase !important;
            letter-spacing: 0.08em !important;
        }

        /* Main area unified selectboxes, sliders & checkboxes (remove default Streamlit red) */
        [data-testid="stMain"] [data-baseweb="select"] {
            background-color: #FFFFFF !important;
            border: 2px solid #102A27 !important;
            border-radius: 6px !important;
            box-shadow: 3px 3px 0px #102A27 !important;
            overflow: hidden !important;
        }

        [data-testid="stMain"] [data-baseweb="select"] div {
            background-color: transparent !important;
            border: none !important;
            color: #102A27 !important;
        }
        [data-testid="stMain"] [data-baseweb="select"] svg {
            fill: #102A27 !important;
            color: #102A27 !important;
        }

        [data-testid="stMain"] [data-baseweb="slider"] div[role="slider"] {
            background-color: #A7F3D0 !important;
            border: 2px solid #102A27 !important;
            box-shadow: 2px 2px 0px #102A27 !important;
        }

        /* ---- Main Area Buttons ---- */
        [data-testid="stMain"] .stButton > button,
        [data-testid="stMain"] .stDownloadButton > button,
        [data-testid="stMain"] .stFormSubmitButton > button {
            background: #A7F3D0 !important;
            color: #102A27 !important;
            border: 2.5px solid #102A27 !important;
            border-radius: 6px !important;
            box-shadow: 4px 4px 0px #102A27 !important;
            font-family: 'Comic Relief', 'Space Grotesk', sans-serif !important;
            font-weight: 800 !important;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            padding: 0.45rem 1.15rem !important;
            transition: transform 0.1s ease, box-shadow 0.1s ease !important;
        }

        [data-testid="stMain"] .stButton > button:hover,
        [data-testid="stMain"] .stDownloadButton > button:hover,
        [data-testid="stMain"] .stFormSubmitButton > button:hover {
            background: #102A27 !important;
            color: #A7F3D0 !important;
            transform: translate(-1px, -1px);
            box-shadow: 5px 5px 0px #102A27 !important;
        }

        [data-testid="stMain"] .stButton > button:hover p,
        [data-testid="stMain"] .stDownloadButton > button:hover p,
        [data-testid="stMain"] .stFormSubmitButton > button:hover p {
            color: #A7F3D0 !important;
        }

        [data-testid="stMain"] .stButton > button:active,
        [data-testid="stMain"] .stDownloadButton > button:active,
        [data-testid="stMain"] .stFormSubmitButton > button:active {
            transform: translate(2px, 2px);
            box-shadow: 2px 2px 0px #102A27 !important;
        }

        /* ---- Forms, Dataframes, Charts, Inputs ---- */
        [data-testid="stMain"] [data-testid="stForm"] {
            background: #FFFFFF !important;
            border: 2.5px solid #102A27 !important;
            border-radius: 6px !important;
            box-shadow: 4px 4px 0px #102A27 !important;
            padding: 1.35rem 1.5rem !important;
        }

        [data-testid="stMain"] [data-testid="stDataFrame"] {
            border: 2.5px solid #102A27 !important;
            border-radius: 6px !important;
            box-shadow: 4px 4px 0px #102A27 !important;
            background: #FFFFFF !important;
            overflow: hidden;
        }

        [data-testid="stMain"] [data-testid="stPlotlyChart"] {
            background: #FFFFFF !important;
            border: 2.5px solid #102A27 !important;
            border-radius: 6px !important;
            box-shadow: 4px 4px 0px #102A27 !important;
            padding: 14px 16px 14px 16px !important;
            margin-bottom: 1.25rem !important;
            box-sizing: border-box !important;
        }

        [data-testid="stMain"] [data-baseweb="select"] > div,
        [data-testid="stMain"] input[type="number"],
        [data-testid="stMain"] input[type="text"] {
            background: #FFFFFF !important;
            color: #102A27 !important;
            border: 2px solid #102A27 !important;
            border-radius: 6px !important;
        }

        [data-testid="stMain"] [data-testid="stAlert"] {
            border: 2.5px solid #102A27 !important;
            border-radius: 6px !important;
            box-shadow: 4px 4px 0px #102A27 !important;
            background: #FFFFFF !important;
            color: #102A27 !important;
        }

        /* ---- Custom Neo-Brutalist Components ---- */
        .nb-sidebar-brand {
            background: #A7F3D0;
            color: #102A27 !important;
            border: 2.5px solid #FFFFFF;
            box-shadow: 4px 4px 0px #000000;
            border-radius: 6px;
            padding: 14px 14px 12px 14px;
            margin-bottom: 14px;
        }
        .nb-sidebar-brand * { color: #102A27 !important; }
        .nb-brand-title {
            font-family: 'Comic Relief', 'Space Grotesk', sans-serif;
            font-size: 1.32rem;
            font-weight: 800;
            line-height: 1.05;
            letter-spacing: -0.02em;
            margin: 0;
        }
        .nb-brand-sub {
            font-family: 'Comic Relief', 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            font-weight: 800;
            letter-spacing: 0.14em;
            text-transform: uppercase;
            margin-top: 6px;
            display: inline-block;
            background: #102A27;
            color: #A7F3D0 !important;
            padding: 2px 8px;
            border-radius: 4px;
        }

        .nb-conn-box {
            background: #173834;
            border: 2px solid rgba(167, 243, 208, 0.45);
            border-radius: 6px;
            padding: 10px 12px;
            margin: 10px 0 14px 0;
            font-family: 'Comic Relief', 'JetBrains Mono', monospace;
            font-size: 0.74rem;
        }
        .nb-conn-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            margin-bottom: 4px;
        }
        .nb-dot {
            display: inline-block;
            width: 9px;
            height: 9px;
            border-radius: 50%;
            border: 1.5px solid #102A27;
            margin-right: 6px;
        }

        /* Hero Banner */
        .nb-hero {
            background: #FFFFFF;
            border: 3px solid #102A27;
            box-shadow: 6px 6px 0px #102A27;
            border-radius: 6px;
            padding: 22px 26px;
            margin-bottom: 22px;
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 16px;
        }
        .nb-hero-kicker {
            font-family: 'Comic Relief', 'JetBrains Mono', monospace;
            font-size: 0.75rem;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.12em;
            background: #A7F3D0;
            color: #102A27;
            border: 2px solid #102A27;
            border-radius: 4px;
            padding: 3px 10px;
            display: inline-block;
            margin-bottom: 8px;
        }
        .nb-hero-title {
            font-family: 'Comic Relief', 'Space Grotesk', sans-serif;
            font-size: clamp(1.85rem, 3.2vw, 2.85rem);
            font-weight: 800;
            line-height: 1.02;
            letter-spacing: -0.03em;
            color: #102A27;
            margin: 0;
        }
        .nb-hero-sub {
            font-family: 'Comic Relief', 'Inter', sans-serif;
            font-size: 0.98rem;
            font-weight: 600;
            color: #102A27;
            opacity: 0.82;
            margin-top: 6px;
        }
        .nb-hero-meta {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            align-items: center;
        }
        .nb-meta-pill {
            font-family: 'Comic Relief', 'JetBrains Mono', monospace;
            font-size: 0.78rem;
            font-weight: 700;
            padding: 7px 12px;
            border: 2px solid #102A27;
            box-shadow: 3px 3px 0px #102A27;
            border-radius: 4px;
            background: #F5F7F2;
            color: #102A27;
            white-space: nowrap;
        }

        /* Section Header */
        .nb-sec {
            display: flex;
            align-items: center;
            gap: 10px;
            margin: 22px 0 12px 0;
            padding-bottom: 6px;
            border-bottom: 2.5px solid #102A27;
        }
        .nb-sec-badge {
            font-family: 'Comic Relief', 'JetBrains Mono', monospace;
            font-size: 0.75rem;
            font-weight: 800;
            background: #102A27;
            color: #A7F3D0;
            padding: 3px 9px;
            border-radius: 4px;
        }
        .nb-sec-title {
            font-family: 'Comic Relief', 'Space Grotesk', sans-serif;
            font-size: 1.15rem;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.02em;
            color: #102A27;
            margin: 0;
        }
        .nb-sec-sub {
            font-size: 0.84rem;
            color: #102A27;
            opacity: 0.72;
            margin-left: auto;
            font-weight: 600;
        }

        /* Responsive KPI Grid */
        .nb-kpi-grid {
            display: grid;
            gap: 14px;
            margin-bottom: 18px;
        }
        .nb-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        .nb-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
        .nb-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
        .nb-cols-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }

        .nb-kpi-card {
            background: #FFFFFF;
            border: 2.5px solid #102A27;
            box-shadow: 4px 4px 0px #102A27;
            border-radius: 6px;
            padding: 14px 16px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            min-width: 0;
        }
        .nb-kpi-top {
            display: flex;
            align-items: flex-start;
            justify-content: space-between;
            gap: 8px;
            margin-bottom: 8px;
        }
        .nb-kpi-label {
            font-family: 'Comic Relief', 'Space Grotesk', sans-serif;
            font-size: 0.77rem;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            line-height: 1.2;
            white-space: normal;
            word-break: break-word;
        }
        .nb-status-tag {
            font-family: 'Comic Relief', 'JetBrains Mono', monospace;
            font-size: 0.66rem;
            font-weight: 800;
            padding: 2px 7px;
            border: 1.5px solid #102A27;
            border-radius: 4px;
            text-transform: uppercase;
            white-space: nowrap;
        }
        .nb-kpi-val-row {
            display: flex;
            align-items: baseline;
            gap: 6px;
            flex-wrap: wrap;
        }
        .nb-kpi-val {
            font-family: 'Comic Relief', 'JetBrains Mono', monospace;
            font-size: clamp(1.35rem, 2vw, 1.78rem);
            font-weight: 800;
            line-height: 1.1;
        }
        .nb-kpi-unit {
            font-family: 'Comic Relief', 'JetBrains Mono', monospace;
            font-size: 0.8rem;
            font-weight: 700;
            opacity: 0.78;
        }
        .nb-kpi-foot {
            margin-top: 8px;
            padding-top: 6px;
            border-top: 1.5px dashed currentColor;
            font-family: 'Comic Relief', 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            font-weight: 700;
            opacity: 0.88;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 6px;
        }

        /* Routing Banner */
        .nb-route-banner {
            border: 3px solid #102A27;
            box-shadow: 5px 5px 0px #102A27;
            border-radius: 6px;
            padding: 18px 20px;
            margin-bottom: 16px;
        }
        .nb-route-action {
            font-family: 'Comic Relief', 'Space Grotesk', sans-serif;
            font-size: 1.85rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            margin: 0;
        }

        /* 4-State Routing Matrix */
        .nb-route-matrix {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 14px;
            margin-bottom: 18px;
        }
        .nb-route-tile {
            border: 2.5px solid #102A27;
            border-radius: 6px;
            padding: 16px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            min-width: 0;
        }
        .nb-route-tile.active {
            border: 3.5px solid #102A27;
            box-shadow: 6px 6px 0px #102A27;
            transform: translate(-2px, -2px);
        }
        .nb-route-tile.inactive {
            background: #FFFFFF !important;
            color: #102A27 !important;
            opacity: 0.76;
            box-shadow: 2px 2px 0px #102A27;
        }

        /* Alert Card */
        .nb-alert {
            border: 2.5px solid #102A27;
            box-shadow: 4px 4px 0px #102A27;
            border-radius: 6px;
            padding: 12px 16px;
            margin-bottom: 10px;
            display: flex;
            align-items: flex-start;
            gap: 10px;
        }
        .nb-alert-tag {
            font-family: 'Comic Relief', 'JetBrains Mono', monospace;
            font-size: 0.7rem;
            font-weight: 800;
            padding: 2px 8px;
            border-radius: 4px;
            border: 1.5px solid #102A27;
            white-space: nowrap;
            margin-top: 2px;
        }

        /* Treatment Strategy Cards */
        .nb-treat-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 14px;
            margin-bottom: 18px;
        }
        .nb-treat-card {
            background: #FFFFFF;
            border: 2.5px solid #102A27;
            box-shadow: 4px 4px 0px #102A27;
            border-radius: 6px;
            padding: 16px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            gap: 10px;
            min-width: 0;
            overflow: hidden;
        }

        /* Notification Centre Cards & Bell */
        .nb-bell-link {
            display: inline-flex;
            align-items: center;
            gap: 5px;
            text-decoration: none !important;
            background: #A7F3D0;
            color: #102A27 !important;
            border: 2px solid #FFFFFF;
            border-radius: 6px;
            padding: 4px 8px;
            font-family: 'Comic Relief', 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            font-weight: 800;
            white-space: nowrap;
        }
        .nb-bell-link.zero {
            background: #163632;
            color: #F5F7F2 !important;
            border-color: rgba(167, 243, 208, 0.45);
        }
        .nb-notif-card {
            background: #FFFFFF;
            border: 2.5px solid #102A27;
            box-shadow: 4px 4px 0px #102A27;
            border-radius: 6px;
            padding: 14px 16px;
            margin-bottom: 10px;
            color: #102A27;
        }
        .nb-notif-card.unread {
            border-left: 8px solid #102A27;
            background: #F5F7F2;
        }
        .nb-notif-card.crit {
            border-left: 8px solid #102A27;
        }
        .nb-notif-head {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            margin-bottom: 8px;
        }
        .nb-notif-pills {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 6px;
        }
        .nb-notif-msg {
            font-family: 'Comic Relief', 'Space Grotesk', sans-serif;
            font-size: 0.98rem;
            font-weight: 800;
            color: #102A27;
            margin-bottom: 8px;
            line-height: 1.3;
        }
        .nb-notif-grid {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 8px;
            font-size: 0.8rem;
            padding-top: 8px;
            border-top: 1.5px dashed #102A27;
        }
        @media (max-width: 767px) {
            .nb-notif-grid { grid-template-columns: 1fr; }
            .nb-notif-card { padding: 12px; box-shadow: 3px 3px 0px #102A27; }
            .nb-notif-msg { font-size: 0.9rem; }
        }

        /* Prevent horizontal overflow globally across all viewports */
        html, body, [data-testid="stAppViewContainer"], .stApp, [data-testid="stMain"] {
            overflow-x: hidden !important;
            max-width: 100vw !important;
        }

        /* ---- Mobile-Only App Chrome (hidden on Tablet & Desktop >= 768px) ---- */
        .nb-mobile-bar,
        .nb-mobile-nav,
        .nb-mobile-more {
            display: none;
        }

        /* ---- Tablet Breakpoint (768px – 1023px) ---- */
        @media (min-width: 768px) and (max-width: 1023px) {
            .block-container {
                padding-left: 1.25rem !important;
                padding-right: 1.25rem !important;
            }
            .nb-cols-5, .nb-cols-4, .nb-route-matrix, .nb-treat-grid {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
            .nb-cols-3 {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
        }

        /* ---- Compact Laptop (1024px – 1180px) ---- */
        @media (min-width: 1024px) and (max-width: 1180px) {
            .nb-cols-5 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
            .nb-cols-4, .nb-route-matrix, .nb-treat-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }

        /* ---- Mobile App Breakpoint (320px – 767px) ---- */
        @media (max-width: 767px) {
            .block-container {
                padding-top: 3.3rem !important;
                padding-left: 0.75rem !important;
                padding-right: 0.75rem !important;
                padding-bottom: 5.75rem !important;
                max-width: 100% !important;
            }

            /* Mobile Compact Top Status Bar */
            .nb-mobile-bar {
                display: flex !important;
                align-items: center;
                justify-content: space-between;
                gap: 8px;
                background: #102A27;
                color: #F5F7F2;
                border: 2.5px solid #102A27;
                box-shadow: 3px 3px 0px #102A27;
                border-radius: 6px;
                padding: 10px 12px;
                margin-bottom: 12px;
            }
            .nb-mobile-bar-brand {
                font-family: 'Comic Relief', 'Space Grotesk', sans-serif;
                font-size: 0.95rem;
                font-weight: 800;
                letter-spacing: -0.01em;
                color: #A7F3D0;
                display: flex;
                align-items: center;
                gap: 6px;
            }
            .nb-mobile-bar-meta {
                font-family: 'Comic Relief', 'JetBrains Mono', monospace;
                font-size: 0.66rem;
                font-weight: 700;
                display: flex;
                align-items: center;
                gap: 6px;
            }

            /* Compact Mobile Hero */
            .nb-hero {
                padding: 14px 14px !important;
                margin-bottom: 14px !important;
                box-shadow: 4px 4px 0px #102A27 !important;
                gap: 10px !important;
            }
            .nb-hero-kicker {
                font-size: 0.65rem !important;
                padding: 2px 8px !important;
                margin-bottom: 6px !important;
            }
            .nb-hero-title {
                font-size: 1.48rem !important;
            }
            .nb-hero-sub {
                font-size: 0.84rem !important;
                margin-top: 4px !important;
            }
            .nb-hero-meta {
                gap: 6px !important;
                width: 100%;
            }
            .nb-meta-pill {
                font-size: 0.66rem !important;
                padding: 5px 8px !important;
                box-shadow: 2px 2px 0px #102A27 !important;
            }

            /* Compact Section Headers */
            .nb-sec {
                margin: 16px 0 10px 0 !important;
            }
            .nb-sec-title {
                font-size: 0.98rem !important;
            }
            .nb-sec-sub { display: none !important; }

            /* Mobile 2-Col Compact KPI Grid (1-Col on ultra-narrow <355px) */
            .nb-kpi-grid {
                gap: 10px !important;
                margin-bottom: 14px !important;
            }
            .nb-cols-5, .nb-cols-4, .nb-cols-3, .nb-cols-2 {
                grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
            }
            .nb-route-matrix, .nb-treat-grid {
                grid-template-columns: 1fr !important;
                gap: 10px !important;
            }
            .nb-kpi-card {
                padding: 11px 12px !important;
                box-shadow: 3px 3px 0px #102A27 !important;
            }
            .nb-kpi-label {
                font-size: 0.68rem !important;
            }
            .nb-kpi-val {
                font-size: 1.22rem !important;
            }
            .nb-kpi-unit {
                font-size: 0.7rem !important;
            }
            .nb-kpi-foot {
                font-size: 0.64rem !important;
                flex-wrap: wrap;
            }
            .nb-status-tag {
                font-size: 0.58rem !important;
                padding: 2px 5px !important;
            }

            /* Prominent Mobile Routing Banner & Alerts */
            .nb-route-banner {
                padding: 14px 14px !important;
                box-shadow: 4px 4px 0px #102A27 !important;
            }
            .nb-route-action {
                font-size: 1.45rem !important;
            }
            .nb-alert {
                padding: 10px 12px !important;
                box-shadow: 3px 3px 0px #102A27 !important;
                font-size: 0.82rem !important;
            }

            /* Touch-friendly Controls (44px+ tap targets) */
            [data-testid="stMain"] .stButton > button,
            [data-testid="stMain"] .stDownloadButton > button,
            [data-testid="stMain"] .stFormSubmitButton > button {
                min-height: 44px !important;
                width: 100% !important;
                font-size: 0.85rem !important;
            }
            [data-testid="stMain"] [data-baseweb="select"] {
                min-height: 44px !important;
            }
            [data-testid="stMain"] input[type="number"],
            [data-testid="stMain"] input[type="text"] {
                min-height: 42px !important;
            }
            [data-testid="stMain"] [data-baseweb="slider"] div[role="slider"] {
                width: 22px !important;
                height: 22px !important;
            }

            /* Responsive Charts & Forms on Mobile */
            [data-testid="stMain"] [data-testid="stPlotlyChart"] {
                padding: 10px 8px 10px 8px !important;
                box-shadow: 3px 3px 0px #102A27 !important;
                margin-bottom: 12px !important;
                max-width: 100% !important;
                overflow: hidden !important;
            }
            [data-testid="stMain"] [data-testid="stForm"] {
                padding: 14px 12px !important;
                box-shadow: 3px 3px 0px #102A27 !important;
            }
            [data-testid="stMain"] [data-testid="stDataFrame"] {
                box-shadow: 3px 3px 0px #102A27 !important;
                max-width: 100% !important;
            }

            /* Mobile "More Modules" Sheet */
            .nb-mobile-more {
                display: block !important;
                background: #FFFFFF;
                border: 2.5px solid #102A27;
                box-shadow: 4px 4px 0px #102A27;
                border-radius: 6px;
                padding: 14px;
                margin-bottom: 16px;
            }
            .nb-mobile-more-grid {
                display: grid;
                grid-template-columns: 1fr;
                gap: 8px;
                margin-top: 10px;
            }
            .nb-mobile-more-link {
                display: flex;
                align-items: center;
                justify-content: space-between;
                text-decoration: none !important;
                background: #F5F7F2;
                color: #102A27 !important;
                border: 2px solid #102A27;
                box-shadow: 2px 2px 0px #102A27;
                border-radius: 6px;
                padding: 12px 14px;
                font-family: 'Comic Relief', 'Space Grotesk', sans-serif;
                font-size: 0.9rem;
                font-weight: 800;
            }
            .nb-mobile-more-link.active {
                background: #A7F3D0;
            }

            /* Fixed Native-Style Mobile Bottom Navigation Bar */
            .nb-mobile-nav {
                display: grid !important;
                grid-template-columns: repeat(5, minmax(0, 1fr));
                position: fixed;
                left: 0;
                right: 0;
                bottom: 0;
                z-index: 9999;
                background: #102A27;
                border-top: 3px solid #102A27;
                padding: 6px 6px calc(6px + env(safe-area-inset-bottom, 0px)) 6px;
                gap: 5px;
                box-shadow: 0 -3px 0 #102A27;
            }
            .nb-mobile-nav a {
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                text-decoration: none !important;
                color: #F5F7F2 !important;
                background: #163632;
                border: 1.5px solid rgba(167, 243, 208, 0.28);
                border-radius: 6px;
                padding: 6px 2px;
                min-height: 48px;
                font-family: 'Comic Relief', 'Space Grotesk', sans-serif;
                font-size: 0.66rem;
                font-weight: 700;
                line-height: 1.15;
                text-align: center;
            }
            .nb-mobile-nav a .nb-m-ico {
                font-size: 1rem;
                line-height: 1;
                margin-bottom: 2px;
            }
            .nb-mobile-nav a.active {
                background: #A7F3D0 !important;
                color: #102A27 !important;
                border: 2px solid #FFFFFF !important;
                font-weight: 800 !important;
                box-shadow: 2px 2px 0px #000000;
            }
        }

        @media (max-width: 355px) {
            .nb-cols-5, .nb-cols-4, .nb-cols-3, .nb-cols-2 {
                grid-template-columns: 1fr !important;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ================= REUSABLE HTML COMPONENTS =================
def render_sidebar_brand():
    st.sidebar.markdown(
        """
        <div class="nb-sidebar-brand">
            <div class="nb-brand-title" style="display:flex;align-items:center;gap:8px;">
                <svg width="22" height="22" viewBox="0 0 24 24" fill="#102A27" xmlns="http://www.w3.org/2000/svg">
                    <path d="M12 2.2C12 2.2 5 10.1 5 15.1C5 19.0 8.1 22 12 22C15.9 22 19 19.0 19 15.1C19 10.1 12 2.2 12 2.2ZM12 19.6C9.5 19.6 7.5 17.6 7.5 15.1C7.5 13.4 8.9 10.8 12 7.0C15.1 10.8 16.5 13.4 16.5 15.1C16.5 17.6 14.5 19.6 12 19.6Z"/>
                </svg>
                <span>AQUALOOP AI</span>
            </div>
            <div class="nb-brand-sub">HYDROCORTEX</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_status(source, ts, system_name):
    dot_color = "#A7F3D0" if source == "Live ESP32" else "#FFFFFF" if source == "Historical" else "#E5E7EB"
    state_txt = "ESP32 CONNECTED" if source == "Live ESP32" else "HISTORICAL FEED" if source == "Historical" else "SIMULATION MODE"
    st.sidebar.markdown(
        f"""
        <div class="nb-conn-box">
            <div class="nb-conn-row">
                <span><span class="nb-dot" style="background:{dot_color};"></span><strong>{state_txt}</strong></span>
                <span style="color:#A7F3D0;">{_esc(system_name)}</span>
            </div>
            <div style="color:#E5E7EB;font-size:0.70rem;">UPDATED · {ts:%d %b %Y %H:%M}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_mobile_topbar(source, status_key, ts, unread_count=0):
    """Compact mobile app bar with notification bell (hidden on >=768px via CSS)."""
    st_bg, st_ink = STATUS_STYLE.get(status_key.upper(), ("#A7F3D0", "#102A27"))
    src_short = "ESP32" if source == "Live ESP32" else "HIST" if source == "Historical" else "SIM"
    bell_cls = "nb-bell-link" if unread_count > 0 else "nb-bell-link zero"
    st.markdown(
        f"""
        <div class="nb-mobile-bar">
            <div class="nb-mobile-bar-brand">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="#A7F3D0" xmlns="http://www.w3.org/2000/svg">
                    <path d="M12 2.2C12 2.2 5 10.1 5 15.1C5 19.0 8.1 22 12 22C15.9 22 19 19.0 19 15.1C19 10.1 12 2.2 12 2.2Z"/>
                </svg>
                <span>AQUALOOP AI</span>
            </div>
            <div class="nb-mobile-bar-meta">
                <span style="color:#A7F3D0;">● {src_short}</span>
                <span class="nb-status-tag" style="background:{st_bg};color:{st_ink};border-color:#FFFFFF;">{_esc(status_key)}</span>
                <a class="{bell_cls}" href="?notif=1" target="_self" aria-label="Open notifications">🔔 {unread_count}</a>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_notification_card(item):
    """Renders a single Neo-Brutalist notification card in Mint Green x Dark Forest."""
    sev = str(item.get("severity", "INFO")).upper()
    sev_bg, sev_ink = ("#102A27", "#A7F3D0") if sev == "CRITICAL" else ("#F5F7F2", "#102A27") if sev == "WARNING" else ("#A7F3D0", "#102A27")
    route = str(item.get("authorised_route", "HOLD / VERIFY"))
    r_cfg = ACTION_STYLE.get(route, ACTION_STYLE["HOLD / VERIFY"])
    unread_cls = "unread" if not item.get("is_read") else ""
    crit_cls = "crit" if sev == "CRITICAL" else ""
    read_tag = (
        "<span class='nb-status-tag' style='background:#A7F3D0;color:#102A27;'>UNREAD</span>"
        if not item.get("is_read")
        else "<span class='nb-status-tag' style='background:#E5E7EB;color:#102A27;'>READ</span>"
    )
    sr = item.get("sensor_readings") or {}
    sr_parts = []
    for k, lbl, unit in (("ph", "pH", ""), ("tds", "TDS", "mg/L"), ("turb", "Turb", "NTU"), ("temp", "Temp", "°C"), ("ec", "EC", "µS/cm")):
        val = sr.get(k)
        sr_parts.append(f"{lbl}: {'N/A' if val is None else val}{(' ' + unit) if unit and val is not None else ''}")
    sr_line = " · ".join(sr_parts)

    st.markdown(
        f"""
        <div class="nb-notif-card {unread_cls} {crit_cls}">
            <div class="nb-notif-head">
                <div class="nb-notif-pills">
                    <span class="nb-status-tag" style="background:{sev_bg};color:{sev_ink};">{_esc(sev)}</span>
                    <span class="nb-status-tag" style="background:{r_cfg['bg']};color:{r_cfg['ink']};">ROUTE: {_esc(route)}</span>
                    <span class="nb-status-tag" style="background:#FFFFFF;color:#102A27;">{_esc(item.get('category', ''))}</span>
                    <span class="nb-status-tag" style="background:#E5E7EB;color:#102A27;">{_esc(item.get('data_source', ''))}</span>
                    {read_tag}
                </div>
                <span style="font-family:'JetBrains Mono',monospace;font-size:0.72rem;font-weight:700;opacity:0.8;">
                    {_esc(item.get('event_id', ''))} · {_esc(item.get('timestamp', ''))}
                </span>
            </div>
            <div class="nb-notif-msg">{_esc(item.get('message', ''))}</div>
            <div class="nb-notif-grid">
                <div><strong>SENSORS:</strong> <span style="font-family:'JetBrains Mono',monospace;font-size:0.74rem;">{_esc(sr_line)}</span></div>
                <div><strong>VALIDATION:</strong> {_esc(item.get('validation_result', 'PASS'))}</div>
                <div><strong>SAFETY RULES:</strong> {_esc(item.get('safety_rule_result', ''))}</div>
                <div><strong>AI ANALYSIS:</strong> {_esc(item.get('ai_explanation', ''))}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_browser_notification_controls(new_event=None):
    """
    Opt-in browser Notification API control (NEVER requests permission on page load).
    Fires a browser notification when `new_event` is supplied AND permission is already granted.
    """
    payload_js = "null"
    if new_event:
        payload_js = json.dumps({
            "id": new_event.get("event_id", ""),
            "title": f"AquaLoop AI · {new_event.get('authorised_route', 'ALERT')}",
            "body": new_event.get("message", ""),
        })

    components.html(
        f"""
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;font-family:'Space Grotesk',sans-serif;">
            <button id="nb-enable-btn" style="
                background:#A7F3D0;color:#102A27;border:2.5px solid #102A27;border-radius:6px;
                box-shadow:3px 3px 0px #102A27;padding:7px 14px;font-weight:800;font-size:12px;
                text-transform:uppercase;cursor:pointer;">
                🔔 Enable Browser Notifications
            </button>
            <span id="nb-perm-status" style="font-family:'JetBrains Mono',monospace;font-size:11px;font-weight:700;color:#102A27;"></span>
        </div>
        <script>
        (function() {{
            const btn = document.getElementById('nb-enable-btn');
            const st = document.getElementById('nb-perm-status');
            function refresh() {{
                if (!('Notification' in window)) {{
                    st.textContent = 'STATUS: UNSUPPORTED IN THIS BROWSER';
                    btn.disabled = true;
                    return;
                }}
                const p = Notification.permission;
                st.textContent = 'BROWSER ALERTS: ' + p.toUpperCase();
                if (p === 'granted') {{
                    btn.textContent = '✓ Browser Notifications Enabled';
                    btn.style.background = '#102A27';
                    btn.style.color = '#A7F3D0';
                }}
            }}
            btn.addEventListener('click', function() {{
                if (!('Notification' in window)) return;
                Notification.requestPermission().then(refresh);
            }});
            refresh();
            const evt = {payload_js};
            if (evt && 'Notification' in window && Notification.permission === 'granted') {{
                const key = 'aqualoop_ntf_' + evt.id;
                if (!window.sessionStorage.getItem(key)) {{
                    window.sessionStorage.setItem(key, '1');
                    new Notification(evt.title, {{ body: evt.body }});
                }}
            }}
        }})();
        </script>
        """,
        height=54,
    )


def render_mobile_more_sheet(active_page):
    """Touch-friendly mobile drawer for modules 04, 06, 07, 08, 09 (hidden on >=768px)."""
    more_items = [
        ("04", "⊞  04 · What-If Simulator", "Test hypothetical limits & costs"),
        ("06", "⛨  06 · Treatment Comparison", "CAPEX, OPEX & recovery pathways"),
        ("07", "♻  07 · Sustainability", "Freshwater saved & water balance"),
        ("08", "⚑  08 · Alerts & Explanation", "Sensor faults & 300-row audit log"),
        ("09", "◧  09 · Consumption / WUE", "24h WUE & IT load projections"),
    ]
    links = []
    for code, title, desc in more_items:
        cls = "active" if active_page == code else ""
        links.append(
            f"<a class='nb-mobile-more-link {cls}' href='?mod={code}' target='_self'>"
            f"<div><div>{_esc(title)}</div><div style='font-family:Inter,sans-serif;font-size:0.72rem;font-weight:500;opacity:0.78;'>{_esc(desc)}</div></div>"
            f"<span>→</span></a>"
        )
    st.markdown(
        f"""
        <div class="nb-mobile-more">
            <div style="display:flex;align-items:center;justify-content:space-between;">
                <span style="font-family:'Space Grotesk',sans-serif;font-weight:800;font-size:1rem;">ALL MODULES · MORE</span>
                <span class="nb-status-tag" style="background:#A7F3D0;color:#102A27;">TAP TO OPEN</span>
            </div>
            <div class="nb-mobile-more-grid">{''.join(links)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_mobile_bottom_nav(active_page, more_open=False):
    """Fixed native-style 5-tab mobile bottom navigation (hidden on >=768px)."""
    more_codes = {"04", "06", "07", "08", "09"}
    tabs = [
        ("01", "▣", "Home", active_page == "01" and not more_open),
        ("02", "◈", "Quality", active_page == "02" and not more_open),
        ("03", "⟁", "AI", active_page == "03" and not more_open),
        ("05", "⇄", "Routing", active_page == "05" and not more_open),
        ("more", "☰", "More", more_open or active_page in more_codes),
    ]
    items_html = []
    for target, ico, label, is_active in tabs:
        cls = "active" if is_active else ""
        items_html.append(
            f"<a class='{cls}' href='?mod={target}' target='_self'>"
            f"<span class='nb-m-ico'>{ico}</span><span>{label}</span></a>"
        )
    st.markdown(f"<nav class='nb-mobile-nav' aria-label='Mobile navigation'>{''.join(items_html)}</nav>", unsafe_allow_html=True)


def render_hero_banner(title, subtitle, status_text, status_key, source, ts, system_name, kicker="HYDROCORTEX · INDUSTRIAL WATER INTELLIGENCE"):
    st_bg, st_ink = STATUS_STYLE.get(status_key.upper(), ("#A7F3D0", "#102A27"))
    st.markdown(
        f"""
        <div class="nb-hero">
            <div>
                <div class="nb-hero-kicker">{_esc(kicker)}</div>
                <h1 class="nb-hero-title">{_esc(title)}</h1>
                <div class="nb-hero-sub">{_esc(subtitle)}</div>
            </div>
            <div class="nb-hero-meta">
                <div class="nb-meta-pill" style="background:{st_bg};color:{st_ink};">● {_esc(status_text)}</div>
                <div class="nb-meta-pill" style="background:#FFFFFF;">SRC: {_esc(source.upper())}</div>
                <div class="nb-meta-pill" style="background:#F5F7F2;">LOOP: {_esc(system_name)}</div>
                <div class="nb-meta-pill" style="background:#A7F3D0;color:#102A27;">{ts:%d %b %Y · %H:%M}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_header(badge, title, subtitle=""):
    sub_html = f"<span class='nb-sec-sub'>{_esc(subtitle)}</span>" if subtitle else ""
    st.markdown(
        f"""
        <div class="nb-sec">
            <span class="nb-sec-badge">{_esc(badge)}</span>
            <h2 class="nb-sec-title">{_esc(title)}</h2>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_grid(cards_list, cols=4):
    """
    cards_list: list of dicts with keys:
      label, value, unit (opt), status (opt), trend (opt), sub (opt), bg (opt), ink (opt)
    """
    col_cls = f"nb-cols-{min(max(cols, 2), 5)}"
    html_cards = []
    for c in cards_list:
        bg = c.get("bg", "#FFFFFF")
        ink = c.get("ink", "#FFFFFF" if bg.upper() == "#102A27" else "#102A27")
        status = c.get("status", "")
        st_html = ""
        if status:
            s_bg, s_ink = STATUS_STYLE.get(status.upper(), ("#F5F7F2", "#102A27"))
            if bg.upper() == "#102A27" and s_bg.upper() == "#102A27":
                s_bg, s_ink = "#A7F3D0", "#102A27"
            st_html = f"<span class='nb-status-tag' style='background:{s_bg};color:{s_ink};'>{_esc(status)}</span>"
        unit = c.get("unit", "")
        unit_html = f"<span class='nb-kpi-unit'>{_esc(unit)}</span>" if unit else ""
        trend = c.get("trend", "")
        sub_note = c.get("sub", "")
        foot_html = ""
        if trend or sub_note:
            foot_html = f"<div class='nb-kpi-foot'><span>{_esc(trend)}</span><span>{_esc(sub_note)}</span></div>"
        html_cards.append(
            f"<div class='nb-kpi-card' style='background:{bg};color:{ink};'>"
            f"<div class='nb-kpi-top'><span class='nb-kpi-label'>{_esc(c['label'])}</span>{st_html}</div>"
            f"<div class='nb-kpi-val-row'><span class='nb-kpi-val'>{_esc(c['value'])}</span>{unit_html}</div>"
            f"{foot_html}"
            f"</div>"
        )
    st.markdown(f"<div class='nb-kpi-grid {col_cls}'>{''.join(html_cards)}</div>", unsafe_allow_html=True)


def render_routing_banner(decision, show_explanation=True):
    st_info = ACTION_STYLE.get(decision["action"], ACTION_STYLE["HOLD / VERIFY"])
    border_div = "rgba(255,255,255,0.28)" if st_info["ink"] == "#FFFFFF" else "#102A27"
    exp_html = ""
    if show_explanation:
        exp_html = (
            f"<div style='margin-top:12px;padding-top:12px;border-top:2px solid {border_div};display:grid;gap:6px;font-size:0.9rem;'>"
            f"<div><strong>PARAMETER / LIMIT:</strong> {_esc(decision['why'])}</div>"
            f"<div><strong>REJECTED ROUTES:</strong> {_esc(decision['rejected'])}</div>"
            f"<div><strong>NEXT ACTION:</strong> {_esc(decision['next'])}</div>"
            f"</div>"
        )
    st.markdown(
        f"""
        <div class="nb-route-banner" style="background:{st_info['bg']};color:{st_info['ink']};">
            <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;">
                <div>
                    <div style="font-family:'JetBrains Mono',monospace;font-size:0.72rem;font-weight:800;letter-spacing:0.1em;opacity:0.85;">ACTIVE ROUTING DECISION</div>
                    <div class="nb-route-action" style="color:{st_info['ink']};">{st_info['icon']} {_esc(decision['action'])}</div>
                </div>
                <span class="nb-status-tag" style="background:{st_info['tag_bg']};color:{st_info['tag_ink']};font-size:0.78rem;padding:4px 10px;">{st_info['tag']}</span>
            </div>
            {exp_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_routing_matrix(active_action):
    tiles = [
        ("REUSE", "Within all cooling-loop reuse limits", "Recirculate directly to cooling tower"),
        ("TREAT", "Exceeds reuse limit; recoverable & economic", "Route through Filtration / RO / Carbon / UV"),
        ("DISCHARGE", "Outside treatable range or uneconomic", "Controlled permitted blowdown release"),
        ("HOLD / VERIFY", "Sensor fault, high uncertainty, or unverified permit", "Fail-safe hold & calibrate sensors"),
    ]
    blocks = []
    for state, meaning, action_desc in tiles:
        cfg = ACTION_STYLE[state]
        is_active = state == active_action
        cls = "active" if is_active else "inactive"
        bg = cfg["bg"] if is_active else "#FFFFFF"
        ink = cfg["ink"] if is_active else "#102A27"
        dash_col = "rgba(255,255,255,0.35)" if (is_active and ink == "#FFFFFF") else "#102A27"
        badge = (
            f"<span class='nb-status-tag' style='background:{cfg['tag_bg']};color:{cfg['tag_ink']};'>ACTIVE</span>"
            if is_active
            else "<span class='nb-status-tag' style='background:#F5F7F2;color:#102A27;'>STANDBY</span>"
        )
        blocks.append(
            f"<div class='nb-route-tile {cls}' style='background:{bg};color:{ink};'>"
            f"<div style='display:flex;align-items:center;justify-content:space-between;gap:6px;margin-bottom:10px;flex-wrap:wrap;'>"
            f"<span style='font-family:Space Grotesk,sans-serif;font-weight:800;font-size:1.02rem;'>{cfg['icon']} {_esc(state)}</span>{badge}"
            f"</div>"
            f"<div style='font-size:0.84rem;font-weight:600;margin-bottom:8px;'>{_esc(meaning)}</div>"
            f"<div style='font-family:JetBrains Mono,monospace;font-size:0.73rem;opacity:0.86;border-top:1.5px dashed {dash_col};padding-top:6px;'>→ {_esc(action_desc)}</div>"
            f"</div>"
        )
    st.markdown(f"<div class='nb-route-matrix'>{''.join(blocks)}</div>", unsafe_allow_html=True)


def render_alert_box(level, title, body):
    cfg = {
        "ok": ("#A7F3D0", "#102A27", "#102A27", "#A7F3D0", "OK"),
        "warn": ("#F5F7F2", "#102A27", "#102A27", "#FFFFFF", "WARN"),
        "crit": ("#102A27", "#FFFFFF", "#A7F3D0", "#102A27", "ALERT"),
        "info": ("#FFFFFF", "#102A27", "#E5E7EB", "#102A27", "INFO"),
    }
    bg, ink, tbg, tink, tag = cfg.get(level, cfg["info"])
    st.markdown(
        f"""
        <div class="nb-alert" style="background:{bg};color:{ink};">
            <span class="nb-alert-tag" style="background:{tbg};color:{tink};">{tag}</span>
            <div style="font-size:0.88rem;line-height:1.4;">
                <strong>{_esc(title)}</strong> — {_esc(body)}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_treatment_cards(rows):
    """Structured Neo-Brutalist comparison cards for Module 06 (strict 2-color palette)."""
    header_styles = [
        ("#A7F3D0", "#102A27"),
        ("#F5F7F2", "#102A27"),
        ("#FFFFFF", "#102A27"),
        ("#102A27", "#FFFFFF"),
    ]
    blocks = []
    for i, r in enumerate(rows):
        ok_status = "PASS" if str(r["Compliance"]).startswith("Pass") else "FAIL" if r["Compliance"] == "Fail" else "INFO"
        s_bg, s_ink = STATUS_STYLE.get(ok_status, ("#E5E7EB", "#102A27"))
        h_bg, h_ink = header_styles[i % len(header_styles)]
        blocks.append(
            f"<div class='nb-treat-card'>"
            f"<div style='background:{h_bg};color:{h_ink};border:2px solid #102A27;padding:10px 12px;border-radius:4px;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:6px;'>"
            f"<strong style='font-family:Space Grotesk,sans-serif;font-size:0.9rem;line-height:1.2;'>{_esc(r['Strategy'])}</strong>"
            f"<span class='nb-status-tag' style='background:{s_bg};color:{s_ink};font-size:0.62rem;'>{_esc(r['Compliance'])}</span>"
            f"</div>"
            f"<div style='font-family:JetBrains Mono,monospace;font-size:1.35rem;font-weight:800;color:#102A27;'>₹{r['Net saving (₹ lakh/yr)']:.1f} <span style='font-size:0.75rem;font-weight:700;'>lakh/yr</span></div>"
            f"<div style='font-family:JetBrains Mono,monospace;font-size:0.75rem;color:#102A27;display:grid;gap:4px;border-top:1.5px dashed #102A27;padding-top:8px;'>"
            f"<div>ENERGY: <strong>{r['Energy (kWh/m³)']:.2f} kWh/m³</strong></div>"
            f"<div>10-YR COST: <strong>₹{r['10-year cost (₹ lakh)']:.1f} lakh</strong></div>"
            f"<div>RECOVERABLE: <strong>{r['Recoverable (L/h)']:,.0f} L/h</strong></div>"
            f"<div>AVOIDED: <strong>{r['Freshwater avoided (m³/yr)']:,.0f} m³/yr</strong></div>"
            f"</div></div>"
        )
    st.markdown(f"<div class='nb-treat-grid'>{''.join(blocks)}</div>", unsafe_allow_html=True)


# ================= NEO-BRUTALIST PLOTLY HELPERS =================
def style_plotly(fig, title="", ytitle="", height=310):
    fig.update_layout(
        title=dict(
            text=f"<b>{title.upper()}</b>" if title else "",
            font=dict(family="Comic Relief, Space Grotesk, sans-serif", size=13, color="#102A27"),
            x=0.01,
            y=0.96,
            xanchor="left",
            yanchor="top",
        ),
        height=height,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Comic Relief, JetBrains Mono, monospace", size=11, color="#102A27"),
        margin=dict(l=24, r=28, t=72 if title else 36, b=36),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.01,
            xanchor="left",
            x=0.0,
            bgcolor="#F5F7F2",
            bordercolor="#102A27",
            borderwidth=1.5,
            font=dict(size=10, color="#102A27"),
        ),
        hoverlabel=dict(bgcolor="#A7F3D0", bordercolor="#102A27", font=dict(color="#102A27", family="JetBrains Mono")),
        xaxis=dict(
            showline=True,
            linecolor="#102A27",
            linewidth=2,
            mirror=True,
            gridcolor="#E5E7EB",
            gridwidth=1,
            zeroline=False,
            automargin=True,
            tickfont=dict(color="#102A27", size=10),
        ),
        yaxis=dict(
            title=dict(text=ytitle, font=dict(family="Comic Relief, Space Grotesk, sans-serif", size=12, color="#102A27")),
            showline=True,
            linecolor="#102A27",
            linewidth=2,
            mirror=True,
            gridcolor="#E5E7EB",
            gridwidth=1,
            zeroline=False,
            automargin=True,
            tickfont=dict(color="#102A27", size=10),
        ),
    )
    return fig


def nb_line_fig(x, series, title="", ytitle="", height=310):
    fig = go.Figure()
    for i, (name, y) in enumerate(series.items()):
        s = CHART_SERIES[i % len(CHART_SERIES)]
        fig.add_trace(
            go.Scatter(
                x=x,
                y=y,
                name=name,
                mode="lines",
                line=dict(color=s["color"], width=s["width"], dash=s["dash"]),
            )
        )
    return style_plotly(fig, title=title, ytitle=ytitle, height=height)


def nb_bar_fig(x, y, title="", ytitle="", height=280, colors=None):
    bar_colors = colors or [BAR_FILLS[i % len(BAR_FILLS)] for i in range(len(x))]
    fig = go.Figure(
        go.Bar(
            x=x,
            y=y,
            marker=dict(color=bar_colors, line=dict(color="#102A27", width=2)),
        )
    )
    return style_plotly(fig, title=title, ytitle=ytitle, height=height)


def nb_gauge_fig(value, title, lo, hi, mn, mx):
    if mn is not None:
        bands = [(lo, mn, "#E5E7EB"), (mn, mx, "#A7F3D0"), (mx, hi, "#E5E7EB")]
    else:
        bands = [(lo, mx * 0.85, "#A7F3D0"), (mx * 0.85, mx, "#F5F7F2"), (mx, hi, "#E5E7EB")]
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=value,
            number={"font": {"family": "Comic Relief, JetBrains Mono, monospace", "size": 24, "color": "#102A27"}},
            title={"text": f"<b>{title}</b>", "font": {"family": "Comic Relief, Space Grotesk, sans-serif", "size": 13, "color": "#102A27"}},
            gauge={
                "axis": {"range": [lo, hi], "tickcolor": "#102A27", "tickfont": {"size": 9, "color": "#102A27"}},
                "bar": {"color": "#102A27", "thickness": 0.35},
                "bgcolor": "#FFFFFF",
                "borderwidth": 2,
                "bordercolor": "#102A27",
                "steps": [{"range": [a, b], "color": c} for a, b, c in bands],
            },
        )
    )
    fig.update_layout(
        height=205,
        paper_bgcolor="#FFFFFF",
        font=dict(color="#102A27"),
        margin=dict(l=16, r=16, t=46, b=8),
    )
    return fig
