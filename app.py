"""Seismic Fragility Report — Streamlit app."""

import streamlit as st
import os
import base64
from models import load_material_model, load_height_model, predict, _material_labels, _height_labels
from fragility import geocode_address, fetch_streetview, streetview_available, all_damage_states, damage_probability
from site_effects import get_site_info
from fragility import effective_pga

# ---------- Page config ----------
st.set_page_config(
    page_title="Fragility",
    layout="centered",
    initial_sidebar_state="collapsed",
)


@st.cache_data
def _load_logo_b64():
    logo_path = os.path.join(os.path.dirname(__file__), "logo.png")
    with open(logo_path, "rb") as f:
        return base64.b64encode(f.read()).decode()


LOGO_B64 = _load_logo_b64()

# ---------- Custom styling ----------
st.markdown("""
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Marcellus+SC&family=Fraunces:opsz,wght@9..144,300;9..144,500;9..144,700&family=JetBrains+Mono:wght@400;500&family=Inter:wght@300;400;500&display=swap" rel="stylesheet">

<style>
/* Reset default streamlit chrome */
#MainMenu, footer, header {visibility: hidden;}
.block-container {padding-top: 3rem; padding-bottom: 4rem; max-width: 720px;}

/* Font stack */
html, body, [class*="css"], .stMarkdown, .stTextInput, .stButton {
    font-family: 'Inter', -apple-system, sans-serif;
    font-weight: 300;
    letter-spacing: -0.005em;
}

/* Logo mark */
.logo-wrap {
    text-align: center;
    margin-bottom: 1rem;
}
.logo-wrap img {
    width: 240px;
    height: auto;
}

.subtitle {
    font-family: 'Inter', sans-serif;
    font-weight: 300;
    font-size: 1rem;
    color: #8A7D6B;
    text-align: center;
    margin-bottom: 3rem;
    letter-spacing: 0.02em;
}

/* Mono for numbers */
.mono {
    font-family: 'JetBrains Mono', monospace;
    font-weight: 500;
    letter-spacing: -0.02em;
}

/* Prediction card */
.prediction-card {
    padding: 1.5rem 0;
    border-top: 1px solid #EDE4D4;
    border-bottom: 1px solid #EDE4D4;
    margin: 1.5rem 0;
}
.prediction-label {
    font-family: 'Marcellus SC', serif;
    font-weight: 400;
    font-size: 0.8rem;
    letter-spacing: 0.08em;
    color: #A79B89;
    margin-bottom: 0.5rem;
}
.prediction-value {
    font-family: 'Fraunces', serif;
    font-weight: 500;
    font-size: 2rem;
    color: #241A12;
    line-height: 1;
}
.prediction-confidence {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.85rem;
    color: #8A7D6B;
    margin-top: 0.35rem;
}

/* Risk bar */
.risk-row {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    padding: 0.75rem 0;
    border-bottom: 1px solid #F2ECE0;
}
.risk-label {
    font-family: 'Inter', sans-serif;
    font-weight: 400;
    font-size: 0.95rem;
    color: #4A3F32;
}
.risk-value {
    font-family: 'JetBrains Mono', monospace;
    font-weight: 500;
    font-size: 1.1rem;
}

/* Section heading — small-caps Roman inscriptional style */
.section {
    font-family: 'Marcellus SC', serif;
    font-weight: 400;
    font-size: 0.85rem;
    letter-spacing: 0.1em;
    color: #8A7D6B;
    margin-top: 3rem;
    margin-bottom: 1rem;
}

/* Input */
.stTextInput input {
    font-family: 'Inter', sans-serif;
    font-weight: 300;
    font-size: 1rem;
    padding: 0.75rem 1rem;
    border: 1px solid #E3D9C6;
    border-radius: 0;
    background: #FAF6EF;
}

/* Button */
.stButton button {
    font-family: 'Inter', sans-serif;
    font-weight: 400;
    font-size: 0.9rem;
    letter-spacing: 0.02em;
    padding: 0.75rem 2rem;
    border-radius: 0;
    border: 1px solid #A85838;
    background: #A85838;
    color: white;
}
.stButton button:hover {
    background: white;
    color: #A85838;
}

/* Slider */
.stSlider label {font-family: 'Inter', sans-serif; font-weight: 300; font-size: 0.9rem; color: #8A7D6B;}

/* Footer */
.footer {
    margin-top: 4rem;
    padding-top: 1.5rem;
    border-top: 1px solid #EDE4D4;
    font-family: 'Inter', sans-serif;
    font-weight: 300;
    font-size: 0.75rem;
    color: #A79B89;
    letter-spacing: 0.02em;
    line-height: 1.6;
}
</style>
""", unsafe_allow_html=True)

# ---------- Header ----------
st.markdown(f'<div class="logo-wrap"><img src="data:image/png;base64,{LOGO_B64}"></div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Seismic risk report from a street-view image.</div>', unsafe_allow_html=True)

# ---------- API key ----------
try:
    API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY") or st.secrets.get("GOOGLE_MAPS_API_KEY", None)
except FileNotFoundError:
    API_KEY = None
if not API_KEY:
    st.error("Missing GOOGLE_MAPS_API_KEY. Set the environment variable or add it to .streamlit/secrets.toml before running.")
    st.stop()

# ---------- Load models (cached so it doesn't reload each interaction) ----------
@st.cache_resource
def get_models():
    return load_material_model(), load_height_model()

material_model, height_model = get_models()

# ---------- Input ----------
address = st.text_input(
    "",
    placeholder="Enter an address",
    label_visibility="collapsed"
)

# Preset demo addresses (for reliable demos)
with st.expander("Try a demo address"):
    demo_addresses = [
        "Avenida da Igreja 42, Lisbon",
        "Rua Coronel Marques Leitão, Lisbon",
        "Avenida de Roma 12, Lisbon",
    ]
    for d in demo_addresses:
        if st.button(d, key=d):
            address = d
            st.session_state["addr"] = d

# ---------- Scenario slider ----------
st.markdown('<div class="section">Earthquake scenario</div>', unsafe_allow_html=True)
pga = st.slider(
    "Peak ground acceleration (g)",
    min_value=0.05, max_value=0.60, value=0.20, step=0.01,
    help="0.2g ≈ design-basis Lisbon event. Higher = stronger shaking."
)

# ---------- Analysis ----------
if address:
    with st.spinner("Locating address..."):
        geo = geocode_address(address, API_KEY)

    if not geo:
        st.error("Address not found. Try a more specific query.")
        st.stop()

    lat, lon, formatted = geo
    st.markdown(f'<div class="section">Location</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="mono" style="font-size:0.9rem; color:#8A7D6B;">{formatted}</div>', unsafe_allow_html=True)

    # Look up soil / site amplification
    with st.spinner("Looking up site conditions..."):
        site = get_site_info(lat, lon)

    st.markdown('<div class="section">Ground conditions</div>', unsafe_allow_html=True)
    st.markdown(f"""
    <div style="display: flex; justify-content: space-between; padding: 0.75rem 0; border-bottom: 1px solid #f0f0f0;">
        <span class="risk-label">Site class</span>
        <span class="risk-value mono">{site['class']}</span>
    </div>
    <div style="display: flex; justify-content: space-between; padding: 0.75rem 0; border-bottom: 1px solid #f0f0f0;">
        <span class="risk-label">{site['description']}</span>
        <span class="risk-value mono">Vs30 = {site['vs30']:.0f} m/s</span>
    </div>
    <div style="display: flex; justify-content: space-between; padding: 0.75rem 0; border-bottom: 1px solid #f0f0f0;">
        <span class="risk-label">Amplification factor</span>
        <span class="risk-value mono">×{site['amplification']:.2f}</span>
    </div>
    <div style="font-family: 'Inter', sans-serif; font-size: 0.75rem; color: #999; margin-top: 0.5rem; font-style: italic;">Source: {site['source']}</div>
    """, unsafe_allow_html=True)

    if not streetview_available(lat, lon, API_KEY):
        st.error("No Street View coverage at this location.")
        st.stop()

    with st.spinner("Fetching Street View..."):
        img = fetch_streetview(lat, lon, API_KEY, size="640x400")

    if img is None:
        st.error("Could not fetch Street View image.")
        st.stop()

    st.markdown('<div class="section">Street view</div>', unsafe_allow_html=True)
    st.image(img, width="stretch")

    # Run models
    with st.spinner("Analyzing structure..."):
        material_pred, material_conf, material_probs = predict(material_model, img, _material_labels)
        height_pred, height_conf, height_probs = predict(height_model, img, _height_labels)
        sub_class = f"{material_pred}-{height_pred}"

    # Prediction display
    col1, col2 = st.columns(2)
    with col1:
        st.markdown('<div class="prediction-label">Material</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="prediction-value">{material_pred}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="prediction-confidence">{material_conf*100:.0f}% confidence</div>', unsafe_allow_html=True)
    with col2:
        st.markdown('<div class="prediction-label">Height</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="prediction-value">{height_pred}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="prediction-confidence">{height_conf*100:.0f}% confidence</div>', unsafe_allow_html=True)

    # Damage probabilities
    effective = effective_pga(pga, site['amplification'])
    dmg = all_damage_states(sub_class, effective)
    st.markdown(f'<div class="section">Damage probability at effective PGA = {effective:.2f}g <span style="text-transform: none; letter-spacing: 0; font-weight: 300; color: #ccc;">(base {pga:.2f}g × site {site["amplification"]:.2f})</span></div>', unsafe_allow_html=True)


    def risk_color(p):
        if p < 0.25: return "#4F7A6E"
        elif p < 0.50: return "#8C6A2C"
        elif p < 0.75: return "#A85838"
        else: return "#7A3521"

    for ds in ['Slight', 'Moderate', 'Extensive', 'Complete']:
        p = dmg[ds]
        color = risk_color(p)
        st.markdown(f"""
        <div class="risk-row">
            <span class="risk-label">{ds} damage or worse</span>
            <span class="risk-value" style="color: {color};">{p*100:.0f}%</span>
        </div>
        """, unsafe_allow_html=True)

    # Interpretation
    p_mod = dmg['Moderate']
    if p_mod < 0.30:
        message = "This building is relatively resilient to a shaking event at this intensity."
    elif p_mod < 0.50:
        message = "This building faces meaningful risk. Consider structural evaluation."
    else:
        message = "This building is highly vulnerable at this shaking intensity."

    st.markdown(f'<div style="margin-top:2rem; font-family: Fraunces, serif; font-style: italic; font-size: 1.1rem; color: #4A3F32; line-height: 1.5;">{message}</div>', unsafe_allow_html=True)

# ---------- Footer ----------
st.markdown("""
<div class="footer">
Predictions from ResNet-50 classifiers trained on the GEM Alvalade dataset (Lisbon).<br>
Fragility parameters: HAZUS-MH MR5 Earthquake Model Technical Manual (FEMA, 2003).<br>
Research prototype. Not a substitute for professional structural engineering assessment.
</div>
""", unsafe_allow_html=True)