"""Control de Flotilla — app para administrar camionetas y choferes.

Roles:
  - admin:  ve y controla todas las camionetas, choferes, cuotas, pagos y fallas.
  - chofer: ve solo la camioneta que tiene asignada, su saldo, registra pagos y reporta fallas.

Datos guardados en Supabase. Llaves en Streamlit > Settings > Secrets:
  SUPABASE_URL = "https://xxxx.supabase.co"
  SUPABASE_KEY = "llave service_role (secreta)"
"""

import functools
import hashlib
import unicodedata
from html import escape as esc
import hmac
import os
import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from supabase import create_client

st.set_page_config(page_title="Camionetas", page_icon="🚐", layout="wide")

st.markdown("""
<style>
.stApp { background: radial-gradient(circle at 15% 0%, #1d2b55 0%, #0E1424 55%); }
h1, h2, h1 span, h2 span, [data-testid="stHeading"] h1, [data-testid="stHeading"] h2 { background: linear-gradient(90deg,#FF7A1A,#FFC046); -webkit-background-clip:text;
         -webkit-text-fill-color:transparent; font-weight:800 !important; }
[data-testid="stSidebar"] { background: linear-gradient(180deg,#1a2550,#0E1424); }
[data-testid="stMetric"], [data-testid="metric-container"], .stMetric { background: linear-gradient(135deg,#22305c,#18213A);
    border:1px solid #2f3f72; border-radius:16px; padding:14px 18px;
    box-shadow:0 6px 18px rgba(0,0,0,.35); }
[data-testid="stMetricValue"], [data-testid="stMetricValue"] div { color:#FFC046; font-weight:800; }
[data-testid="stVerticalBlockBorderWrapper"] { border-radius:16px !important; border-color:#2f3f72 !important;
    background:rgba(34,48,92,.35); }
.stButton > button, .stFormSubmitButton > button { border-radius:12px; font-weight:700;
    transition:transform .1s; }
.stButton > button:hover, .stFormSubmitButton > button:hover { transform:translateY(-1px); }
[data-testid="stExpander"] { border-radius:14px; border-color:#2f3f72; background:rgba(24,33,58,.6); }
[data-testid="stAlert"] { border-radius:12px; }
.hero { background: linear-gradient(120deg,#FF7A1A 0%,#ff4d6d 50%,#6a5cff 100%); border-radius:24px;
  padding:38px 40px; margin-bottom:26px; box-shadow:0 18px 40px rgba(255,90,60,.25); }
.hero.small { padding:26px 32px; }
.hero-badge { display:inline-block; background:rgba(255,255,255,.18); color:#fff; font-weight:700;
  font-size:.75rem; letter-spacing:.12em; padding:6px 12px; border-radius:999px; }
.hero-title { color:#fff; font-size:3rem; font-weight:900; line-height:1.1; margin:12px 0 6px; }
.hero.small .hero-title { font-size:2.1rem; }
.hero-sub { color:rgba(255,255,255,.9); font-size:1.1rem; max-width:640px; }
.feat-grid { display:grid; grid-template-columns:1fr 1fr; gap:14px; }
.feat { display:flex; gap:12px; background:rgba(34,48,92,.55); border:1px solid #2f3f72; border-radius:18px;
  padding:16px; transition:transform .15s; }
.feat:hover { transform:translateY(-3px); border-color:#FF7A1A; }
.feat-ico { font-size:1.7rem; background:linear-gradient(135deg,#FF7A1A,#FFC046); border-radius:12px;
  min-width:48px; height:48px; display:flex; align-items:center; justify-content:center; }
.feat b { display:block; color:#fff; } .feat span { color:#aab4d4; font-size:.9rem; }
.login-title { font-size:1.6rem; font-weight:800; color:#fff; } .login-sub { color:#aab4d4; margin-bottom:8px; }
[data-testid="stForm"] { background:rgba(24,33,58,.85); border:1px solid #2f3f72 !important; border-radius:20px;
  padding:22px; box-shadow:0 12px 30px rgba(0,0,0,.35); }
.footer { text-align:center; color:#6f7ba3; margin-top:40px; font-size:.85rem; }
.tgrid { display:grid; grid-template-columns:repeat(auto-fill,minmax(300px,1fr)); gap:16px; }
.tcard { background:linear-gradient(160deg,#22305c,#151d35); border:1px solid #2f3f72; border-radius:18px;
  padding:18px; box-shadow:0 8px 22px rgba(0,0,0,.3); transition:transform .15s; }
.tcard:hover { transform:translateY(-3px); border-color:#FF7A1A; }
.tc-head { display:flex; justify-content:space-between; align-items:center; }
.tc-name { font-weight:800; font-size:1.15rem; color:#fff; }
.tc-plate { display:inline-block; margin:8px 0 12px; background:#FFC046; color:#1b1b1b; font-weight:800;
  font-family:monospace; padding:3px 10px; border-radius:6px; letter-spacing:.08em; }
.tc-row { display:flex; justify-content:space-between; color:#c9d2ea; margin-bottom:8px; }
.tc-row b { color:#FFC046; }
.tc-alert { background:rgba(255,193,70,.12); border-left:3px solid #FFC046; color:#ffd98a; padding:6px 10px;
  border-radius:8px; font-size:.88rem; margin-top:6px; }
.pill { font-size:.75rem; font-weight:800; padding:4px 10px; border-radius:999px; }
.pill.ok { background:rgba(46,204,113,.18); color:#5ef0a0; } .pill.warn { background:rgba(255,193,70,.18); color:#FFC046; }
.pill.bad { background:rgba(255,77,109,.2); color:#ff8095; }
@media (max-width:700px) { .feat-grid { grid-template-columns:1fr; } .hero-title { font-size:2.2rem; } }

/* ---------- animaciones ---------- */
@keyframes fadeUp { from { opacity:0; transform:translateY(18px); } to { opacity:1; transform:none; } }
@keyframes gradMove { 0%{background-position:0% 50%} 50%{background-position:100% 50%} 100%{background-position:0% 50%} }
@keyframes drive { 0%{transform:translateX(-30px)} 50%{transform:translateX(30px) translateY(-2px)} 100%{transform:translateX(-30px)} }
@keyframes pulse { 0%,100%{box-shadow:0 0 0 0 rgba(255,77,109,.55)} 50%{box-shadow:0 0 0 8px rgba(255,77,109,0)} }
@keyframes shine { from{left:-60%} to{left:130%} }
@keyframes float { 0%,100%{transform:translateY(0)} 50%{transform:translateY(-6px)} }
.hero { background-size:220% 220% !important; animation:gradMove 9s ease infinite, fadeUp .6s ease both; position:relative; overflow:hidden; }
.hero::after { content:"🚐"; position:absolute; right:40px; bottom:18px; font-size:3.2rem; animation:drive 6s ease-in-out infinite; opacity:.9; }
.feat, .tcard, [data-testid="stMetric"], [data-testid="stForm"], [data-testid="stExpander"] { animation:fadeUp .55s ease both; }
.feat:nth-child(2), .tcard:nth-child(2) { animation-delay:.08s } .feat:nth-child(3), .tcard:nth-child(3) { animation-delay:.16s }
.feat:nth-child(4), .tcard:nth-child(4) { animation-delay:.24s } .tcard:nth-child(5) { animation-delay:.32s }
.tcard:nth-child(6) { animation-delay:.4s } .tcard:nth-child(7) { animation-delay:.48s }
.feat-ico { animation:float 3s ease-in-out infinite; }
.pill.bad { animation:pulse 1.6s infinite; }
.stButton > button, .stFormSubmitButton > button { position:relative; overflow:hidden; }
.stButton > button[kind="primary"]::after, .stFormSubmitButton > button[kind="primaryFormSubmit"]::after {
  content:""; position:absolute; top:0; left:-60%; width:40%; height:100%;
  background:linear-gradient(120deg,transparent,rgba(255,255,255,.45),transparent); animation:shine 2.8s infinite; }
.tcard:hover, .feat:hover { box-shadow:0 14px 30px rgba(255,122,26,.25); }
@keyframes soloFade { from { opacity:0 } to { opacity:1 } }
@media (max-width:700px) {  /* en celular: solo animaciones de entrada, sin efectos continuos */
  .hero, .feat-ico, .stButton > button::after, .stFormSubmitButton > button::after, .hero::after {
    animation:fadeUp .4s ease both !important; }
  .hero { background-size:100% 100% !important; } .hero::after { display:none; }
  .tcard, .feat { box-shadow:none !important; } }

/* ---------- celular ---------- */
.topbar { font-size:.95rem; color:#c9d2ea; }
.st-key-nav [data-testid="stButtonGroup"] { flex-wrap:wrap; gap:6px; }
.st-key-nav button { border-radius:999px !important; padding:6px 14px !important; font-weight:700; }
.st-key-nav button[aria-checked="true"], .st-key-nav button[kind="pillsActive"] {
  background:linear-gradient(135deg,#FF7A1A,#ff4d6d) !important; color:#fff !important; border:none !important; }
@media (max-width:700px) {
  [data-testid="stMain"] .block-container { padding:1rem .7rem 5rem !important; }
  .hero { padding:22px 20px !important; border-radius:18px; margin-bottom:16px; }
  .hero-title { font-size:1.8rem !important; } .hero.small .hero-title { font-size:1.5rem !important; }
  .hero-sub { font-size:.95rem; }
  h1 { font-size:1.6rem !important; } h2 { font-size:1.35rem !important; } h3 { font-size:1.15rem !important; }
  input, textarea, select { font-size:16px !important; }  /* evita el zoom automático en iPhone */
  .stButton > button, .stFormSubmitButton > button, [data-testid="stLinkButton"] a { min-height:48px; font-size:1rem; }
  [data-testid="stMetric"] { padding:10px 12px !important; }
  [data-testid="stMetricValue"] { font-size:1.4rem !important; }
  .st-key-nav button { padding:8px 12px !important; font-size:.9rem; }
  .tgrid { grid-template-columns:1fr; }
  [data-testid="stDataFrame"] { font-size:.85rem; }
  .st-key-cal button { min-height:42px; } .st-key-cal button p { font-size:.8rem; }
}

.st-key-tiles-admin [data-testid="stHorizontalBlock"], .st-key-tiles-chofer [data-testid="stHorizontalBlock"],
.st-key-top [data-testid="stHorizontalBlock"] { flex-wrap:nowrap !important; gap:10px !important; }
[class*="st-key-tiles-"] [data-testid="stColumn"], .st-key-top [data-testid="stColumn"] { min-width:0 !important; }
[class*="st-key-tiles-"] button { min-height:96px !important; border-radius:18px !important;
  background:linear-gradient(145deg,#22305c,#18213A) !important; border:1px solid #2f3f72 !important;
  box-shadow:0 6px 16px rgba(0,0,0,.25); }
[class*="st-key-tiles-"] button p { font-size:1rem !important; font-weight:800; line-height:1.25; white-space:pre-line; }
[class*="st-key-tiles-"] button:active { transform:scale(.97); }
@media (max-width:700px) {
  [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"] { display:none !important; }
  .st-key-nav { position:fixed; left:0; right:0; bottom:0; z-index:1000; padding:8px 8px calc(8px + env(safe-area-inset-bottom));
    background:rgba(14,20,36,.96); backdrop-filter:blur(8px); border-top:1px solid #2f3f72; }
  .st-key-nav [data-testid="stButtonGroup"] { flex-wrap:nowrap !important; overflow-x:auto; scrollbar-width:none; }
  .st-key-nav [data-testid="stButtonGroup"]::-webkit-scrollbar { display:none; }
  .st-key-nav button { white-space:nowrap; flex:0 0 auto; }
  [data-testid="stMain"] .block-container { padding-bottom:7rem !important; }
  [class*="st-key-tiles-"] button { min-height:84px !important; }
}

/* sin el ícono de enlace/copiar que sale al pasar sobre los títulos */
[data-testid="stHeaderActionElements"], [data-testid="stHeadingWithActionElements"] a[href^="#"],
.stMarkdown h1 a, .stMarkdown h2 a, .stMarkdown h3 a, .stMarkdown h4 a, a.anchor-link { display:none !important; }

/* ---------- transición entre secciones ---------- */
@keyframes pageIn { from { opacity:0; translate:24px 0; } to { opacity:1; translate:0 0; } }
[class*="st-key-pg-"] { animation:pageIn .4s cubic-bezier(.2,.8,.2,1); }
/* lo de la sección anterior se desvanece en vez de mezclarse con la nueva */
[data-stale="true"], .stale-element { opacity:0 !important; transition:opacity .15s ease .25s !important; }
.st-key-burbuja [data-stale="true"], .st-key-burbuja.stale-element, .st-key-nav [data-stale="true"], .st-key-top [data-stale="true"], [data-testid="stSidebar"] [data-stale="true"],
.st-key-nav.stale-element, .st-key-top .stale-element, [data-testid="stSidebar"] .stale-element { opacity:1 !important; }

/* oculta la barra de Streamlit (Share, estrella, lápiz, GitHub, menú) */
header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"], #MainMenu, footer { display:none !important; }
[data-testid="stMain"] .block-container { padding-top:1.2rem !important; padding-bottom:8rem !important; }
/* asegura que siempre se pueda desplazar hasta abajo */
[data-testid="stMain"], section.main { overflow-y:auto !important; }

[data-testid="stChatMessage"] { border-radius:16px; animation:fadeUp .3s ease both; }
@media (max-width:700px) { [data-testid="stChatInput"] { margin-bottom:64px; } }

/* listón de la fecha especial */
.fiesta-msg { color:#fff; font-weight:800; text-align:center; border-radius:14px; padding:8px 12px; margin:6px 0 10px;
  text-shadow:0 1px 4px rgba(0,0,0,.6); animation:fadeUp .6s ease both; }
/* ---------- burbuja del asistente ---------- */
.st-key-burbuja { position:fixed !important; right:22px; bottom:84px; z-index:1002; width:auto !important; }
.st-key-burbuja [data-testid="stPopover"] > div > button, .st-key-burbuja button[data-testid="stPopoverButton"],
.st-key-burbuja [data-testid="stPopover"] button {
  width:62px !important; height:62px !important; border-radius:50% !important; padding:0 !important;
  background:linear-gradient(135deg,#FF7A1A,#ff4d6d) !important; color:#fff !important; border:none !important;
  box-shadow:0 10px 26px rgba(255,90,60,.45) !important; animation:float 3s ease-in-out infinite; }
.st-key-burbuja [data-testid="stPopover"] button p { font-size:1.8rem !important; }
.st-key-burbuja [data-testid="stPopover"] button svg { display:none; }
[data-testid="stPopoverBody"] { width:min(400px, 92vw) !important; max-height:72vh; overflow-y:auto;
  border-radius:20px !important; }
@media (max-width:700px) { .st-key-burbuja { right:14px; bottom:86px; } }

/* ---------- anillo de progreso semanal ---------- */
.tarjeta-saldo { display:flex; align-items:center; justify-content:space-between; gap:16px;
  background:linear-gradient(145deg,#22305c,#18213A); border:1px solid #2f3f72; border-radius:20px; padding:18px 22px;
  box-shadow:0 8px 22px rgba(0,0,0,.3); animation:fadeUp .5s ease both; }
.ts-titulo { color:#c9d2ea; font-size:.95rem; } .ts-monto { color:#FFC046; font-size:2.3rem; font-weight:800; line-height:1.15; }
.ts-sub { color:#aab4d4; font-size:.85rem; margin-top:4px; } .anillo-pend { color:#ffd98a; font-size:.8rem; margin-top:2px; }
.anillo { position:relative; width:118px; height:118px; flex:0 0 118px; }
.anillo svg { width:100%; height:100%; transform:rotate(-90deg); }
.anillo circle { fill:none; stroke-width:10; stroke-linecap:round; }
.anillo .pista { stroke:rgba(255,255,255,.08); }
.anillo .pend { stroke:rgba(255,192,70,.3); }
.anillo .prog { animation:llenar 1.4s cubic-bezier(.2,.8,.2,1) both; filter:drop-shadow(0 0 6px rgba(255,160,60,.55)); }
@keyframes llenar { from { stroke-dashoffset:var(--circ); } to { stroke-dashoffset:var(--fin); } }
.anillo-centro { position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; }
.anillo-centro b { color:#fff; font-size:1.5rem; font-weight:800; } .anillo-centro span { color:#aab4d4; font-size:.72rem; }
@media (max-width:700px) { .ts-monto { font-size:1.8rem; } .anillo { width:96px; height:96px; flex-basis:96px; } }

/* ---------- pago de hoy ---------- */
.st-key-pago-hoy { margin-top:14px; margin-bottom:6px; }
.hoy-caja { display:flex; gap:12px; align-items:center; background:rgba(255,122,26,.10); border:1px solid rgba(255,122,26,.35);
  border-radius:16px; padding:12px 16px; color:#c9d2ea; animation:fadeUp .5s ease both; }
.hoy-caja b { display:block; color:#fff; } .hoy-caja.ok { background:rgba(46,204,113,.10); border-color:rgba(46,204,113,.4); }
.hoy-caja.descanso { background:rgba(120,135,180,.12); border-color:rgba(120,135,180,.35); }
.hoy-ico { font-size:1.8rem; }
.pago-ok { background:linear-gradient(135deg,#1f9d58,#2ecc71); color:#fff; border-radius:18px; padding:16px 18px;
  display:flex; gap:14px; align-items:center; margin-bottom:12px; animation:fadeUp .4s ease both; }
.pago-ok .chk { font-size:2.2rem; }

.leyenda-g { display:flex; gap:16px; font-size:.82rem; color:#aab4d4; margin:-6px 0 12px 6px; }
.leyenda-g span::before { content:""; display:inline-block; width:10px; height:10px; border-radius:3px; margin-right:6px; background:var(--c); }

.reloj-ligero { background:#18213A; border:1px solid #2f3f72; border-radius:16px; padding:12px; text-align:center; color:#c9d2ea; }
.reloj-ligero b { font-size:1.6rem; color:#fff; }

/* ---------- cuadritos de aguinaldo ---------- */
[class*="st-key-agu-2"] button { min-height:110px !important; border-radius:18px !important;
  background:linear-gradient(145deg,#22305c,#18213A) !important; border:1px solid #2f3f72 !important;
  transition:transform .15s, box-shadow .15s; }
[class*="st-key-agu-2"] button:hover { transform:translateY(-3px); border-color:#2e7d32 !important;
  box-shadow:0 10px 22px rgba(46,125,50,.25); }
[class*="st-key-agu-2"] button p { white-space:pre-line; line-height:1.3; font-size:.95rem; }
[class*="st-key-agu-2"] button p:first-child { font-weight:800; font-size:1.1rem; }
[class*="st-key-agu-2"][class*="-sel"] button { background:linear-gradient(135deg,#c62828,#2e7d32) !important;
  border-color:transparent !important; box-shadow:0 10px 24px rgba(198,40,40,.35); color:#fff !important; }

/* ---------- mini calendario de cobro ---------- */
[class*="st-key-sem-"] [data-testid="stHorizontalBlock"] { flex-wrap:nowrap !important; gap:5px !important; }
[class*="st-key-sem-"] [data-testid="stColumn"] { min-width:0 !important; flex:1 1 0 !important; width:auto !important; }
[class*="st-key-dia-"] button { min-height:66px !important; padding:2px !important; border-radius:12px !important;
  border:1px solid rgba(255,255,255,.08) !important; background:rgba(120,135,180,.15) !important; }
[class*="st-key-dia-"] button p { white-space:pre-line; line-height:1.15; font-size:.8rem; margin:0; }
[class*="st-key-dia-"] button:hover:not(:disabled) { transform:translateY(-2px); border-color:#FF7A1A !important; }
[class*="st-key-dia-"][class*="-pagado"] button { background:#1f9d58 !important; color:#fff !important; }
[class*="st-key-dia-"][class*="-debe"] button { background:rgba(214,69,93,.22) !important; border-color:rgba(214,69,93,.6) !important; }
[class*="st-key-dia-"][class*="-pend"] button { background:rgba(224,161,6,.3) !important; border-color:#e0a106 !important; }
[class*="st-key-dia-"][class*="-descanso"] button { opacity:.55; border-style:dashed !important; }
[class*="st-key-dia-"][class*="-futuro"] button, [class*="st-key-dia-"][class*="-fuera"] button { opacity:.35; }
[class*="st-key-dia-"][class*="-hoy"] button { box-shadow:0 0 0 2px #FFC046 inset !important; }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------- hora, saludo y tema
MX = ZoneInfo("America/Mexico_City")


def ahora():
    return datetime.now(MX)


def saludo() -> str:
    h = ahora().hour
    if 5 <= h < 12:
        return "Buenos días ☀️"
    if 12 <= h < 19:
        return "Buenas tardes 🌤️"
    return "Buenas noches 🌙"


if "oscuro" not in st.session_state:  # siempre inicia en modo oscuro; cada quien lo cambia con 🌙
    st.session_state.oscuro = True


def modo_ligero() -> bool:
    """Modo ligero para señal débil: sin Tierra 3D, sin adornos ni animaciones. Se activa con el botón ⚡ o con ?ligero=1."""
    if "ligero" not in st.session_state:
        try:
            st.session_state.ligero = st.query_params.get("ligero") == "1"
        except Exception:
            st.session_state.ligero = False
    return st.session_state.ligero


def boton_tema():
    st.toggle("🌙 Modo oscuro", key="oscuro")


def reloj(alto=200):
    if modo_ligero():
        st.markdown(f"<div class='reloj-ligero'><b>{ahora():%I:%M %p}</b><br>"
                    f"{DIAS[ahora().weekday()]} {ahora():%d/%m/%Y}</div>", unsafe_allow_html=True)
        return
    _reloj_3d(alto)


def _reloj_3d(alto=200):
    """Reloj con la Tierra real (fotos de la NASA) iluminada como en este momento: de día se ve México
    con luz del sol; de noche, las luces de las ciudades. Cambia poco a poco con la hora real."""
    components.html("""
<div id="esc" style="position:relative;height:190px;border-radius:22px;overflow:hidden;background:#000;
  font-family:-apple-system,'Segoe UI',sans-serif;box-shadow:0 10px 26px rgba(0,0,0,.45)">
  <canvas id="cielo" style="position:absolute;inset:0;width:100%;height:100%"></canvas>
  <div id="gl" style="position:absolute;inset:0"></div>
  <div id="visita" style="position:absolute;left:-60px;top:40px;font-size:26px;opacity:0;pointer-events:none;
    filter:drop-shadow(0 0 8px rgba(120,255,160,.7))"></div>
  <div style="position:absolute;left:0;right:0;top:14px;display:flex;flex-direction:column;align-items:center;
    color:#fff;text-shadow:0 2px 12px rgba(0,0,0,.8);pointer-events:none">
    <div id="h" style="font-size:2.1rem;font-weight:700;letter-spacing:.01em;white-space:nowrap"></div>
    <div id="f" style="font-size:.85rem;opacity:.9;text-transform:capitalize"></div>
    <div id="fase" style="font-size:.75rem;opacity:.85;margin-top:2px"></div>
  </div>
</div>
<script type="module">
const Z={timeZone:'America/Mexico_City'};
function texto(){const d=new Date();
 document.getElementById('h').textContent=d.toLocaleTimeString('es-MX',{...Z,hour:'2-digit',minute:'2-digit',second:'2-digit'});
 document.getElementById('f').textContent=d.toLocaleDateString('es-MX',{...Z,weekday:'long',day:'numeric',month:'long'});}
texto();setInterval(texto,1000);

// ---- cielo vivo: estrellas que titilan, estrellas fugaces y visitas sorpresa
(function(){
 const cv=document.getElementById('cielo'), cx=cv.getContext('2d'), esc=document.getElementById('esc');
 function tam(){cv.width=esc.clientWidth*2;cv.height=esc.clientHeight*2}tam();
 const est=[...Array(110)].map(()=>({x:Math.random(),y:Math.random()*.75,r:Math.random()*1.6+.4,
   f:Math.random()*6.28,v:.6+Math.random()*2.2,b:.3+Math.random()*.7}));
 let fugaz=null, proxFugaz=performance.now()+2500;
 function cuadro(t){
  cx.clearRect(0,0,cv.width,cv.height);
  for(const e of est){const a=e.b*(.35+.65*(.5+.5*Math.sin(t/1000*e.v+e.f)));
   cx.globalAlpha=a;cx.fillStyle='#fff';cx.beginPath();cx.arc(e.x*cv.width,e.y*cv.height,e.r,0,6.28);cx.fill();
   if(e.r>1.6&&a>.8){cx.globalAlpha=a*.35;cx.fillRect(e.x*cv.width-6,e.y*cv.height-.5,12,1);cx.fillRect(e.x*cv.width-.5,e.y*cv.height-6,1,12)}}
  if(!fugaz&&t>proxFugaz){fugaz={x:Math.random()*cv.width*.7,y:Math.random()*cv.height*.3,vx:9+Math.random()*6,vy:3+Math.random()*3,vida:1}}
  if(fugaz){const f=fugaz;f.x+=f.vx;f.y+=f.vy;f.vida-=.018;
   const g=cx.createLinearGradient(f.x,f.y,f.x-f.vx*9,f.y-f.vy*9);g.addColorStop(0,'rgba(255,255,255,'+f.vida+')');g.addColorStop(1,'rgba(255,255,255,0)');
   cx.globalAlpha=1;cx.strokeStyle=g;cx.lineWidth=2.2;cx.beginPath();cx.moveTo(f.x,f.y);cx.lineTo(f.x-f.vx*9,f.y-f.vy*9);cx.stroke();
   if(f.vida<=0||f.x>cv.width){fugaz=null;proxFugaz=t+4000+Math.random()*7000}}
  cx.globalAlpha=1;requestAnimationFrame(cuadro);}
 requestAnimationFrame(cuadro);
 // visitas: ovni, cohete, satélite o un marciano saludando
 const v=document.getElementById('visita');
 function visita(){
  const quien=['🛸','🛸','👽','🚀','🛰️'][Math.floor(Math.random()*5)], W=esc.clientWidth, izq=Math.random()<.5;
  v.textContent=quien;v.style.top=(18+Math.random()*50)+'px';
  const ida=izq?[-60,W+60]:[W+60,-60], volteo=izq?1:-1;
  v.animate([{transform:`translateX(${ida[0]}px) translateY(0) scaleX(${quien==='🚀'?volteo:1})`,opacity:0},
   {opacity:1,offset:.1},
   {transform:`translateX(${(ida[0]+ida[1])/2}px) translateY(${quien==='👽'?-14:-8}px) rotate(${quien==='🛸'?8:0}deg) scaleX(${quien==='🚀'?volteo:1})`},
   {opacity:1,offset:.9},
   {transform:`translateX(${ida[1]}px) translateY(0) scaleX(${quien==='🚀'?volteo:1})`,opacity:0}],
   {duration:quien==='🛰️'?14000:7000+Math.random()*3000,easing:'ease-in-out'});
  setTimeout(visita,18000+Math.random()*22000);}
 setTimeout(visita,5000);
})();

const BASE='https://cdn.jsdelivr.net/gh/mrdoob/three.js@r160/examples/textures/planets/';
try{
 const red=navigator.connection||{};
 if(red.saveData||['slow-2g','2g','3g'].includes(red.effectiveType)) throw 'señal débil: sin 3D';  // no descarga la Tierra
 const THREE=await import('https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js');
 const cont=document.getElementById('gl'), W=cont.clientWidth, H=cont.clientHeight;
 const ren=new THREE.WebGLRenderer({antialias:true,alpha:true});ren.setClearColor(0x000000,0);
 ren.setPixelRatio(Math.min(devicePixelRatio,2));ren.setSize(W,H);cont.appendChild(ren.domElement);
 const scene=new THREE.Scene(), cam=new THREE.PerspectiveCamera(32,W/H,.1,100);
 cam.position.set(0,0,3.2);
 const tl=new THREE.TextureLoader();
 const dia=tl.load(BASE+'earth_atmos_2048.jpg'), noche=tl.load(BASE+'earth_lights_2048.png'),
       nubes=tl.load(BASE+'earth_clouds_1024.png');
 [dia,noche,nubes].forEach(t=>{t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=8});


 const sol=new THREE.Vector3(1,0,0);
 const solLocal=new THREE.Vector3(1,0,0);
 const mat=new THREE.ShaderMaterial({uniforms:{dia:{value:dia},noche:{value:noche},nubes:{value:nubes},sol:{value:solLocal},t:{value:0}},
  vertexShader:`varying vec2 vUv;varying vec3 vN;varying vec3 vP;varying vec3 vL;void main(){vUv=uv;vL=normal;vN=normalize(mat3(modelMatrix)*normal);
   vP=(modelMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*viewMatrix*vec4(vP,1.);}`,
  fragmentShader:`uniform sampler2D dia,noche,nubes;uniform vec3 sol;uniform float t;varying vec2 vUv;varying vec3 vN;varying vec3 vP;varying vec3 vL;
   void main(){vec3 n=normalize(vN);float l=dot(normalize(vL),normalize(sol));
    float mezcla=smoothstep(-.12,.18,l);
    vec3 d=texture2D(dia,vUv).rgb*1.45; d=mix(d,d*vec3(.85,1.05,1.35),.35);
    float c=texture2D(nubes,vUv+vec2(t,0.)).r;
    d=mix(d,vec3(1.),c*.6)*(.08+1.05*max(l,0.));
    vec3 nn=texture2D(noche,vUv).rgb*vec3(1.,.82,.55)*1.6*(1.-c*.7);
    vec3 col=mix(nn,d,mezcla);
    vec3 v=normalize(cameraPosition-vP); float fr=pow(1.-max(dot(v,n),0.),3.);
    col+=vec3(.35,.6,1.)*fr*(.25+.9*smoothstep(-.3,.6,l));
    col+=vec3(1.,.45,.2)*fr*.6*smoothstep(.25,0.,abs(l));
    gl_FragColor=vec4(col,1.);}`});
 const tierra=new THREE.Mesh(new THREE.SphereGeometry(1,96,96),mat);
 // atmósfera
 const atm=new THREE.Mesh(new THREE.SphereGeometry(1.06,64,64),new THREE.ShaderMaterial({transparent:true,side:THREE.BackSide,
  blending:THREE.AdditiveBlending,depthWrite:false,uniforms:{sol:{value:sol}},
  vertexShader:`varying vec3 vN;varying vec3 vP;void main(){vN=normalize(mat3(modelMatrix)*normal);vP=(modelMatrix*vec4(position,1.)).xyz;
   gl_Position=projectionMatrix*viewMatrix*vec4(vP,1.);}`,
  fragmentShader:`uniform vec3 sol;varying vec3 vN;varying vec3 vP;void main(){vec3 n=normalize(vN);vec3 v=normalize(cameraPosition-vP);
   float i=pow(.72-dot(v,n),3.5);float luz=.25+.9*smoothstep(-.4,.5,dot(-n,normalize(sol))*-1.);
   gl_FragColor=vec4(vec3(.3,.6,1.)*i*luz*2.2,1.);}`}));
 const grupo=new THREE.Group();grupo.add(tierra);grupo.add(atm);scene.add(grupo);
 // Tierra abajo, como horizonte; México de frente (lat 19.4, lon -99.1)
 grupo.position.set(0,-1.02,0);
 const LAT=19.4*Math.PI/180;
 tierra.rotation.set(0,0,0);
 const giro=new THREE.Group();scene.remove(grupo);giro.add(grupo);scene.add(giro);
 tierra.rotation.y=0.157; grupo.rotation.x=-0.22;  // deja a México en la parte de arriba del horizonte

 function posSol(){ // punto subsolar real según la hora UTC y el día del año
  const d=new Date(), utc=d.getUTCHours()+d.getUTCMinutes()/60+d.getUTCSeconds()/3600;
  const doy=Math.floor((d-new Date(Date.UTC(d.getUTCFullYear(),0,0)))/864e5);
  const dec=-23.44*Math.cos(2*Math.PI*(doy+10)/365)*Math.PI/180, lon=(12-utc)*15*Math.PI/180;
  solLocal.set(Math.cos(dec)*Math.cos(lon),Math.sin(dec),-Math.cos(dec)*Math.sin(lon)).normalize();
  const la=19.4*Math.PI/180, lo=-99.1*Math.PI/180;
  const mx=new THREE.Vector3(Math.cos(la)*Math.cos(lo),Math.sin(la),-Math.cos(la)*Math.sin(lo));
  const k=mx.dot(solLocal), am=new Date().toLocaleString('en-US',{...Z,hour:'numeric',hour12:false})<12;
  document.getElementById('fase').textContent=k>.12?'☀️ De día en México':k>-.12?(am?'🌅 Amaneciendo en México':'🌇 Atardeciendo en México'):'🌙 De noche en México';}
 posSol();setInterval(posSol,15000);

 const reloj0=performance.now();
 (function anim(){const s=(performance.now()-reloj0)/1000;
  mat.uniforms.t.value=s*.0015;                    // nubes avanzando despacio
  giro.rotation.y=Math.sin(s*.05)*.04; cam.position.x=Math.sin(s*.03)*.05; cam.lookAt(0,0,0);
  scene.updateMatrixWorld(true);
  sol.copy(solLocal).applyMatrix3(new THREE.Matrix3().setFromMatrix4(tierra.matrixWorld)).normalize();
  ren.render(scene,cam);requestAnimationFrame(anim);})();
}catch(e){ // si el teléfono no soporta 3D, queda un cielo sencillo
 document.getElementById('esc').style.background='linear-gradient(180deg,#0b1430,#1e3a8a)';}
</script>""", height=alto)


if not st.session_state.oscuro:
    st.markdown("""
<style>
.stApp { background: radial-gradient(circle at 15% 0%, #ffe9d6 0%, #f6f7fb 55%) !important; color:#1c2440; }
[data-testid="stSidebar"] { background: linear-gradient(180deg,#ffffff,#eef1f8) !important; }
[data-testid="stSidebar"] *, [data-testid="stWidgetLabel"] *, [data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li, [data-testid="stCaptionContainer"], .stApp label { color:#1c2440 !important; }
input, textarea, [data-baseweb="select"] > div, [data-baseweb="input"] { background:#ffffff !important; color:#1c2440 !important; }
[data-testid="stForm"], [data-testid="stExpander"], [data-testid="stVerticalBlockBorderWrapper"] {
  background:#ffffff !important; border-color:#e2e6f0 !important; box-shadow:0 8px 22px rgba(30,40,80,.08); }
[data-testid="stMetric"], [data-testid="metric-container"], .stMetric { background:#ffffff !important;
  border-color:#e2e6f0 !important; box-shadow:0 8px 22px rgba(30,40,80,.08) !important; }
[data-testid="stMetricLabel"] * { color:#55607f !important; }
[data-testid="stMetricValue"], [data-testid="stMetricValue"] div { color:#e8650a !important; }
.feat, .tcard { background:#ffffff !important; border-color:#e2e6f0 !important; box-shadow:0 8px 22px rgba(30,40,80,.08); }
.feat b, .tc-name, .login-title { color:#1c2440 !important; }
.feat span, .login-sub, .tc-row { color:#55607f !important; }
.tc-row b { color:#e8650a !important; }
.tc-alert { color:#8a5a00 !important; }
.footer { color:#8a93b0; }
.topbar { color:#1c2440 !important; }
.hoy-caja { color:#55607f !important; } .hoy-caja b { color:#1c2440 !important; }
.tarjeta-saldo { background:#ffffff !important; border-color:#e2e6f0 !important; box-shadow:0 8px 22px rgba(30,40,80,.08) !important; }
.ts-titulo, .anillo-centro b { color:#1c2440 !important; } .ts-monto { color:#e8650a !important; }
.ts-sub, .anillo-centro span { color:#55607f !important; } .anillo .pista { stroke:rgba(30,40,80,.08) !important; }
[class*="st-key-tiles-"] button { background:#ffffff !important; border-color:#e2e6f0 !important; color:#1c2440 !important;
  box-shadow:0 6px 16px rgba(30,40,80,.08); }
@media (max-width:700px) { .st-key-nav { background:rgba(255,255,255,.97) !important; border-top-color:#e2e6f0 !important; } }
</style>""", unsafe_allow_html=True)


# ---------------------------------------------------------------- conexión
@st.cache_resource
def get_db():
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])


db = get_db()
BUCKET = "fotos"


def q(table):
    return db.table(table)


def rows(resp):
    return resp.data or []


# ---------------------------------------------------------------- contraseñas
def hash_pw(pw: str) -> str:
    salt = os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 200_000)
    return salt.hex() + "$" + h.hex()


def check_pw(pw: str, stored: str) -> bool:
    try:
        salt_hex, h_hex = stored.split("$")
        h = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt_hex), 200_000)
        return hmac.compare_digest(h.hex(), h_hex)
    except Exception:
        return False


# ---------------------------------------------------------------- utilidades
def norm_usuario(txt: str) -> str:
    """'José ' -> 'jose': sin acentos, sin mayúsculas, sin espacios."""
    t = unicodedata.normalize("NFKD", txt or "")
    t = "".join(c for c in t if not unicodedata.combining(c))
    return t.lower().replace(" ", "").strip()


def money(x) -> str:
    return f"${float(x or 0):,.2f}"


def lunes(d: date) -> date:
    return d - timedelta(days=d.weekday())


def mas_un_mes(d: date) -> date:
    import calendar
    y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


INICIO = date(2026, 12, 7)         # arranque del conteo: lunes 7 de diciembre de 2026
# Semanas de lunes a domingo, numeradas por año: la Semana 1 de cada año empieza el 1 de enero
# (aunque sea corta) y la Semana 2 el primer lunes de enero. Al final del año la última semana
# termina el 31 de diciembre. Internamente cada tramo tiene un número consecutivo desde INICIO.


def _lunes(d: date) -> date:
    return d - timedelta(days=d.weekday())


def inicio_tramo(d: date) -> date:
    """Primer día del tramo de semana al que pertenece d."""
    lu = _lunes(d)
    return lu if lu.year == d.year else date(d.year, 1, 1)


def fin_tramo(ini: date) -> date:
    return min(_lunes(ini) + timedelta(days=6), date(ini.year, 12, 31))


@functools.lru_cache(maxsize=None)
def _tramos_hasta(n: int) -> tuple:
    out, d = [], INICIO
    while len(out) < n:
        out.append(d)
        d = fin_tramo(d) + timedelta(days=1)
    return tuple(out)


def semana_num(d: date) -> int:
    """Número consecutivo interno del tramo (1 = semana del 7 de diciembre de 2026)."""
    if d < INICIO:
        return 1
    ini = inicio_tramo(d)
    lunes_cnt = (_lunes(ini) - INICIO).days // 7 + 1
    eneros = sum(1 for y in range(INICIO.year + 1, ini.year + 1) if date(y, 1, 1).weekday() != 0)
    return lunes_cnt + eneros


def inicio_semana(n: int) -> date:
    return _tramos_hasta(max(1, n))[-1]


def numero_visible(n: int) -> int:
    """Número de semana del año como lo ve la gente (Semana 1 = la del 1 de enero)."""
    ini = inicio_semana(n)
    return (_lunes(ini) - _lunes(date(ini.year, 1, 1))).days // 7 + 1


def nombre_semana(n: int) -> str:
    return f"Semana {numero_visible(n)}"


def etiqueta_semana(n: int) -> str:
    ini = inicio_semana(n)
    return f"{nombre_semana(n)} · {ini:%d/%m} al {fin_tramo(ini):%d/%m/%Y}"


def semana_actual() -> int:
    return semana_num(ahora().date())


def lista_semanas() -> list:
    """Semanas desde la actual hacia atrás (la más reciente primero)."""
    return list(range(semana_actual(), 0, -1))


def selector_semana(label="Semana", key=None) -> int:
    return st.selectbox(label, lista_semanas(), format_func=etiqueta_semana, key=key)


def subir_foto(archivo, carpeta: str):
    if archivo is None:
        return None
    ext = os.path.splitext(archivo.name)[1].lower() or ".jpg"
    path = f"{carpeta}/{uuid.uuid4().hex}{ext}"
    db.storage.from_(BUCKET).upload(
        path, archivo.getvalue(), {"content-type": archivo.type or "image/jpeg"}
    )
    return path


def ver_foto(path, ancho=250):
    if not path:
        return
    try:
        r = db.storage.from_(BUCKET).create_signed_url(path, 3600)
        url = r.get("signedURL") or r.get("signedUrl")
        if url:
            st.image(url, width=ancho)
    except Exception:
        st.caption("No se pudo cargar la foto.")


_memo = {}  # se reinicia en cada carga de página: menos consultas, datos siempre frescos


def _cache(clave, fn):
    if clave not in _memo:
        _memo[clave] = fn()
    return _memo[clave]


def usuarios(rol=None):
    todos = _cache("usuarios", lambda: rows(
        q("usuarios").select("id,usuario,nombre,rol,activo").order("nombre").execute()))
    return [u for u in todos if not rol or u["rol"] == rol]


def camionetas():
    return _cache("camionetas", lambda: rows(q("camionetas").select("*").order("nombre").execute()))


def _saldos() -> dict:
    """Saldo por chofer con cierre semanal (domingo):
    - lo que quedó debiendo en semanas pasadas se acumula,
    - el saldo a favor NO pasa a la siguiente semana (se reinicia cada lunes)."""
    def calc():
        sem_actual = inicio_semana(semana_actual()).isoformat()
        por = {}  # chofer -> semana -> [cuota, pagado]
        for c in rows(q("cargos").select("chofer_id,semana,monto").execute()):
            por.setdefault(c["chofer_id"], {}).setdefault(c["semana"], [0.0, 0.0])[0] += float(c["monto"])
        for p in rows(q("pagos").select("chofer_id,semana,fecha,monto").eq("estado", "aprobado").execute()):
            k = p.get("semana") or inicio_semana(semana_num(date.fromisoformat(p["fecha"]))).isoformat()
            por.setdefault(p["chofer_id"], {}).setdefault(k, [0.0, 0.0])[1] += float(p["monto"])
        out = {}
        for chofer, semanas in por.items():
            total = 0.0
            for k, (cuota, pagado) in semanas.items():
                if k < sem_actual:
                    total += max(0.0, cuota - pagado)       # deuda pasada sí cuenta
                elif k == sem_actual:
                    total += cuota - pagado                  # semana en curso (puede quedar a favor)
            out[chofer] = total
        return out
    return _cache("saldos", calc)


def saldo_chofer(chofer_id) -> float:
    return _saldos().get(chofer_id, 0.0)


def semana_cumplida(chofer_id, n: int) -> bool:
    """True si la semana n tuvo cuota y quedó pagada completa a más tardar el domingo."""
    lunes = inicio_semana(n)
    domingo = fin_tramo(lunes).isoformat()
    cuota = sum(float(c["monto"]) for c in rows(q("cargos").select("monto")
                .eq("chofer_id", chofer_id).eq("semana", lunes.isoformat()).execute()))
    if cuota <= 0:
        return False
    pagado = sum(float(p["monto"]) for p in rows(q("pagos").select("monto,fecha")
                 .eq("chofer_id", chofer_id).eq("semana", lunes.isoformat()).eq("estado", "aprobado").execute())
                 if p["fecha"] <= domingo)
    return pagado >= cuota


def alertas_camioneta(c) -> list:
    out = []
    if c.get("fecha_ultimo_aceite"):
        toca = mas_un_mes(date.fromisoformat(c["fecha_ultimo_aceite"]))
        dias = (toca - date.today()).days
        if dias < 0:
            out.append(f"🛢️ Cambio de aceite VENCIDO desde el {toca:%d/%m/%Y}")
        elif dias <= 7:
            out.append(f"🛢️ Cambio de aceite el {toca:%d/%m/%Y} (en {dias} días)")
    else:
        out.append("🛢️ Falta registrar la fecha del último cambio de aceite")
    if c.get("proxima_verificacion"):
        dias = (date.fromisoformat(c["proxima_verificacion"]) - date.today()).days
        if dias < 0:
            out.append(f"📋 Verificación VENCIDA hace {-dias} días")
        elif dias <= 30:
            out.append(f"📋 Verificación en {dias} días")
    return out


# ---------------------------------------------------------------- login
def pantalla_setup():
    st.title("🚐 Configuración inicial")
    st.write("Crea tu cuenta de administrador principal.")
    with st.form("setup"):
        nombre = st.text_input("Tu nombre")
        usuario = norm_usuario(st.text_input("Usuario"))
        pw = st.text_input("Contraseña", type="password")
        pw2 = st.text_input("Repite la contraseña", type="password")
        if st.form_submit_button("Crear administrador", type="primary"):
            if not (nombre and usuario and pw):
                st.error("Llena todos los campos.")
            elif pw != pw2:
                st.error("Las contraseñas no coinciden.")
            elif len(pw) < 8:
                st.error("Usa al menos 8 caracteres.")
            else:
                q("usuarios").insert(
                    {"nombre": nombre, "usuario": usuario, "password_hash": hash_pw(pw), "rol": "admin"}
                ).execute()
                st.success("Listo. Ahora inicia sesión.")
                st.rerun()


MAX_INTENTOS = 5
BLOQUEO_MIN = 15
INACTIVIDAD_MIN = 30


def intentar_login(usuario: str, pw: str):
    usuario = norm_usuario(usuario)
    r = rows(q("usuarios").select("*").execute())  # pocos usuarios: se comparan ya normalizados
    u = next((x for x in r if norm_usuario(x["usuario"]) == usuario), None)
    ahora_utc = datetime.now(ZoneInfo("UTC"))
    if u and u.get("bloqueado_hasta"):
        hasta = datetime.fromisoformat(u["bloqueado_hasta"].replace("Z", "+00:00"))
        if hasta > ahora_utc:
            mins = int((hasta - ahora_utc).total_seconds() // 60) + 1
            st.error(f"Usuario bloqueado por varios intentos fallidos. Intenta en {mins} min.")
            return
    if u and u["activo"] and check_pw(pw, u["password_hash"]):
        try:
            q("usuarios").update({"intentos_fallidos": 0, "bloqueado_hasta": None}).eq("id", u["id"]).execute()
        except Exception:
            pass
        st.session_state.user = {k: u[k] for k in ("id", "usuario", "nombre", "rol")}
        st.session_state.ultima_actividad = ahora_utc.timestamp()
        st.rerun()
    if u:
        fallos = int(u.get("intentos_fallidos") or 0) + 1
        cambio = {"intentos_fallidos": fallos}
        if fallos >= MAX_INTENTOS:
            cambio = {"intentos_fallidos": 0,
                      "bloqueado_hasta": (ahora_utc + timedelta(minutes=BLOQUEO_MIN)).isoformat()}
        try:
            q("usuarios").update(cambio).eq("id", u["id"]).execute()
        except Exception:
            pass
    st.error("Usuario o contraseña incorrectos.")


def pantalla_login():
    arriba_izq, arriba_der = st.columns([3, 1])
    with arriba_der:
        boton_tema()
        modo_ligero()
        st.toggle("⚡ Poca señal", key="ligero", help="Carga más rápido: sin animaciones ni Tierra 3D")
    st.markdown(f"""
<div class="hero">
  <div class="hero-badge">🚐 {saludo().upper()}</div>
  <div class="hero-title">Camionetas</div>
  <div class="hero-sub">Tu camioneta, tus pagos semanales y el mantenimiento, todo en un solo lugar.</div>
</div>
""", unsafe_allow_html=True)

    izq, der = st.columns([1.15, 1], gap="large")
    with izq:
        st.markdown("""
<div class="feat-grid">
  <div class="feat"><div class="feat-ico">💵</div><div><b>Pagos semanales</b><span>Registra tu pago de cada semana.</span></div></div>
  <div class="feat"><div class="feat-ico">📊</div><div><b>Saldo al día</b><span>Consulta tu cuota semanal y tus movimientos.</span></div></div>
  <div class="feat"><div class="feat-ico">🛢️</div><div><b>Aceite y verificación</b><span>Avisos antes de que se venzan.</span></div></div>
  <div class="feat"><div class="feat-ico">🔧</div><div><b>Reporte de fallas</b><span>Avisa de cualquier problema, con foto.</span></div></div>
</div>
""", unsafe_allow_html=True)
    with der:
        reloj()
        st.markdown('<div class="login-title">Iniciar sesión</div>'
                    '<div class="login-sub">Entra con el usuario que te dieron</div>',
                    unsafe_allow_html=True)
        if st.session_state.pop("expirada", False):
            st.info("Tu sesión se cerró por inactividad. Vuelve a entrar.")
        with st.form("login"):
            usuario = st.text_input("👤 Usuario", autocomplete="off")
            pw = st.text_input("🔒 Contraseña", type="password", autocomplete="new-password")
            if st.form_submit_button("Entrar  →", type="primary", use_container_width=True):
                intentar_login(usuario, pw)
    st.markdown('<div class="footer">🚐 Camionetas · Control de flotilla</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------- vistas admin
def ir(pagina: str):
    st.session_state.ir_a = pagina  # se aplica al menú al inicio de la siguiente carga
    st.session_state.pop("cal_dia", None)
    st.rerun()


def accesos(items, key):
    """Botones grandes de acceso rápido, 2 por fila (también en celular)."""
    with st.container(key=f"tiles-{key}"):
        for i in range(0, len(items), 2):
            cols = st.columns(2)
            for j, (col, (icono, texto, destino)) in enumerate(zip(cols, items[i:i + 2])):
                if col.button(f"{icono}\n\n{texto}", key=f"t-{key}-{i + j}", use_container_width=True):
                    ir(destino)


def admin_resumen():
    nombre = st.session_state.user["nombre"].split()[0]
    st.markdown(f'''<div class="hero small"><div class="hero-badge">PANEL DE ADMINISTRADOR</div>
<div class="hero-title">{saludo()}, {esc(nombre)}</div>
<div class="hero-sub">{nombre_semana(semana_actual())} · Así va tu flotilla hoy</div></div>''', unsafe_allow_html=True)
    cams = camionetas()
    choferes = {u["id"]: u["nombre"] for u in usuarios("chofer")}
    pend = rows(q("pagos").select("id").eq("estado", "pendiente").execute())
    fallas = rows(q("fallas").select("id").eq("estado", "abierta").execute())
    saldos = {cid: saldo_chofer(cid) for cid in {c["chofer_id"] for c in cams if c.get("chofer_id")}}
    por_cobrar = sum(v for v in saldos.values() if v > 0)

    accesos([("💵", "Registrar pago", "💵 Pagos"),
             ("✅", f"Aprobar pagos ({len(pend)})", "💵 Pagos"),
             ("🔧", f"Fallas ({len(fallas)})", "🔧 Fallas"),
             ("🗂️", "Documentos", "🗂️ Documentos"), ("🤖", "Asistente", "🤖 Asistente"),
             ("🚐", "Camionetas", "🚐 Camionetas")], "admin")

    # cuota de HOY: suma de las camionetas con chofer que trabajan hoy (las que descansan no entregan)
    hoy = ahora().date()
    trabajan = [c for c in cams if c.get("chofer_id") and float(c.get("cuota_diaria") or 0) > 0
                and not es_descanso(hoy, descansos_de(c["id"]))]
    descansan = [c for c in cams if c.get("chofer_id") and es_descanso(hoy, descansos_de(c["id"]))]
    cobrar_hoy = sum(float(c["cuota_diaria"]) for c in trabajan)

    a, b, c, d = st.columns(4)
    a.metric("🚐 Camionetas", len(cams))
    b.metric(f"💰 Por cobrar hoy ({DIAS[hoy.weekday()]})", money(cobrar_hoy))
    c.metric("🧾 Pagos por aprobar", len(pend))
    d.metric("🔧 Fallas abiertas", len(fallas))
    with st.expander(f"💰 Detalle de hoy: {len(trabajan)} trabajan · {len(descansan)} descansan"
                     + (f" · adeudo acumulado {money(por_cobrar)}" if por_cobrar > 0 else "")):
        for c in trabajan:
            st.write(f"🚐 **{c['nombre']}** · {choferes.get(c['chofer_id'], '')} · {money(c['cuota_diaria'])}")
        for c in descansan:
            st.write(f"😴 ~~{c['nombre']}~~ · {choferes.get(c['chofer_id'], '')} · descansa hoy")
        st.caption(f"Total a cobrar hoy: {money(cobrar_hoy)}. "
                   f"Adeudo acumulado de semanas y días anteriores: {money(por_cobrar)}.")

    st.subheader("Tus camionetas")
    if not cams:
        st.info("Todavía no tienes camionetas. Agrégalas en el menú **Camionetas**.")
        return
    tarjetas = []
    for cam in cams:
        cid = cam.get("chofer_id")
        alertas = alertas_camioneta(cam)
        saldo = saldos.get(cid, 0) if cid else 0
        if alertas and any("VENCID" in x for x in alertas):
            estado, clase = "Atención", "bad"
        elif alertas or saldo > 0:
            estado, clase = "Pendiente", "warn"
        else:
            estado, clase = "Al corriente", "ok"
        alert_html = "".join(f'<div class="tc-alert">{esc(x)}</div>' for x in alertas)
        saldo_txt = (f"Debe {money(saldo)}" if saldo > 0 else "Sin adeudo") if cid else "—"
        tarjetas.append(f'''<div class="tcard"><div class="tc-head"><div class="tc-name">🚐 {esc(cam["nombre"])}</div>
<span class="pill {clase}">{estado}</span></div>
<div class="tc-plate">{esc(cam.get("placas") or "sin placas")}</div>
<div class="tc-row"><span>👤 {esc(choferes.get(cid, "Sin chofer asignado"))}</span><b>{saldo_txt}</b></div>
{alert_html}</div>''')
    st.markdown('<div class="tgrid">' + "".join(tarjetas) + "</div>", unsafe_allow_html=True)


def admin_camionetas():
    st.header("🚐 Camionetas")
    choferes = usuarios("chofer")
    opciones = {"— sin asignar —": None} | {u["nombre"]: u["id"] for u in choferes if u["activo"]}

    with st.expander("➕ Agregar camioneta"):
        with st.form("nueva_cam", clear_on_submit=True):
            nombre = st.text_input("Nombre (ej. Camioneta 1)")
            placas = st.text_input("Placas")
            cuota = st.number_input("💵 Cuota por día", min_value=0.0, step=50.0)
            aceite = st.date_input("Último cambio de aceite", value=date.today(), format="DD/MM/YYYY")
            if st.form_submit_button("Guardar") and nombre:
                q("camionetas").insert(
                    {"nombre": nombre, "placas": placas, "cuota_diaria": cuota,
                     "fecha_ultimo_aceite": aceite.isoformat()}
                ).execute()
                st.success("Camioneta agregada.")
                st.rerun()

    for cam in camionetas():
        with st.expander(f"{cam['nombre']} · {cam.get('placas') or ''}"):
            with st.form(f"cam_{cam['id']}"):
                actual = next((n for n, i in opciones.items() if i == cam.get("chofer_id")), "— sin asignar —")
                chofer = st.selectbox("Chofer asignado", list(opciones), index=list(opciones).index(actual))
                c1, c2 = st.columns(2)
                cuota = c1.number_input("💵 Cuota por día", value=float(cam.get("cuota_diaria") or 0), step=50.0)
                c1.caption(f"≈ {money((cam.get('cuota_diaria') or 0) * (7 - len(descansos_de(cam['id']))))} por semana")
                placas = c2.text_input("Placas", value=cam.get("placas") or "")
                aceite_actual = date.fromisoformat(cam["fecha_ultimo_aceite"]) if cam.get("fecha_ultimo_aceite") else None
                aceite = st.date_input("Último cambio de aceite", value=aceite_actual, format="DD/MM/YYYY")
                if aceite:
                    st.caption(f"Siguiente cambio: {mas_un_mes(aceite):%d/%m/%Y}")
                verif_actual = date.fromisoformat(cam["proxima_verificacion"]) if cam.get("proxima_verificacion") else None
                verif = st.date_input("Próxima verificación", value=verif_actual, format="DD/MM/YYYY")
                if st.form_submit_button("Guardar cambios", type="primary"):
                    cambio_chofer = opciones[chofer] != cam.get("chofer_id")
                    q("camionetas").update(
                        {"chofer_id": opciones[chofer], "cuota_diaria": cuota, "placas": placas,
                         **({"asignado_desde": max(ahora().date(), INICIO).isoformat()} if cambio_chofer else {}),
                         "fecha_ultimo_aceite": aceite.isoformat() if aceite else None,
                         "proxima_verificacion": verif.isoformat() if verif else None}
                    ).eq("id", cam["id"]).execute()
                    st.session_state.pop("cargos_al", None)
                    st.success("Guardado.")
                    st.rerun()
            if st.button("🛢️ Registrar cambio de aceite hoy", key=f"aceite_{cam['id']}"):
                q("camionetas").update({"fecha_ultimo_aceite": date.today().isoformat()}).eq("id", cam["id"]).execute()
                st.rerun()



def url_firmada(path):
    try:
        r = db.storage.from_(BUCKET).create_signed_url(path, 3600)
        return r.get("signedURL") or r.get("signedUrl")
    except Exception:
        return None


TIPOS_DOC = ["pdf", "jpg", "jpeg", "png", "webp"]


def subir_documento(archivo, carpeta, tabla, campo, fila_id, nombre):
    hechos = st.session_state.setdefault("docs_subidos", set())
    if archivo is None or archivo.file_id in hechos:
        return
    ext = os.path.splitext(archivo.name)[1].lower() or ".pdf"
    tipo = "application/pdf" if ext == ".pdf" else (archivo.type or "image/jpeg")
    with st.spinner("Subiendo..."):
        path = f"{carpeta}/{fila_id}/{uuid.uuid4().hex}{ext}"
        db.storage.from_(BUCKET).upload(path, archivo.getvalue(), {"content-type": tipo})
        q(tabla).update({campo: path}).eq("id", fila_id).execute()
    hechos.add(archivo.file_id)
    st.toast(f"{nombre} guardada ✅")
    st.rerun()


@st.cache_data(ttl=3600, show_spinner=False)
def _bytes_documento(path: str) -> bytes:
    return db.storage.from_(BUCKET).download(path)


@st.cache_data(ttl=3600, show_spinner=False)
def _paginas_pdf(path: str, max_paginas: int = 12) -> list:
    import fitz  # PyMuPDF
    doc = fitz.open(stream=_bytes_documento(path), filetype="pdf")
    return [doc[i].get_pixmap(dpi=110).tobytes("png") for i in range(min(len(doc), max_paginas))]


def ver_documento(path: str, nombre: str, key: str):
    """Muestra el documento dentro de la misma página (PDF convertido a imágenes).
    En modo ligero primero ofrece descargarlo (pesa menos) y solo lo dibuja si se pide."""
    if modo_ligero():
        try:
            datos = _bytes_documento(path)
            ext = os.path.splitext(path)[1] or ".pdf"
            st.download_button("⬇️ Descargar al teléfono", datos, file_name=f"{nombre}{ext}",
                               mime="application/pdf" if ext == ".pdf" else "image/jpeg",
                               use_container_width=True, type="primary", key=f"dl_l_{key}")
            st.caption("Una vez descargado, lo puedes abrir aunque no tengas señal.")
            if not st.button("👁️ Verlo aquí (usa más datos)", key=f"ver_l_{key}", use_container_width=True):
                return
        except Exception:
            st.error("No se pudo descargar. Intenta de nuevo cuando tengas un poco más de señal.")
            return
    try:
        with st.spinner("Abriendo..."):
            if path.lower().endswith(".pdf"):
                for img in _paginas_pdf(path):
                    st.image(img, use_container_width=True)
                datos, tipo, ext = _bytes_documento(path), "application/pdf", ".pdf"
            else:
                datos = _bytes_documento(path)
                st.image(datos, use_container_width=True)
                tipo, ext = "image/jpeg", os.path.splitext(path)[1]
        st.download_button("⬇️ Descargar", datos, file_name=f"{nombre}{ext}", mime=tipo,
                           use_container_width=True, key=f"dl_{key}")
    except Exception:
        st.error("No se pudo abrir el documento. Intenta de nuevo en un momento.")


def bloque_documento(titulo, icono, path, key, carpeta, tabla, campo, fila_id):
    st.markdown(f"**{icono} {titulo}**")
    if path:
        st.success("✅ Cargada")
        with st.expander("👁️ Ver"):
            ver_documento(path, titulo, key)
    else:
        st.warning("⚠️ Falta subirla")
    arch = st.file_uploader(("📤 Reemplazar" if path else "📤 Subir") + " (PDF o foto)",
                            type=TIPOS_DOC, key=key)
    subir_documento(arch, carpeta, tabla, campo, fila_id, titulo)


def admin_documentos():
    st.header("🗂️ Documentación")
    st.caption("Sube los documentos en PDF o foto. Cada chofer verá los suyos en «Mis documentos».")
    tab_cam, tab_chof = st.tabs(["🚐 Camionetas", "👤 Choferes"])

    with tab_cam:
        cams = camionetas()
        if not cams:
            st.info("Primero agrega tus camionetas en el menú Camionetas.")
        choferes = {u["id"]: u["nombre"] for u in usuarios("chofer")}
        cols = st.columns(2)
        for i, cam in enumerate(cams):
            with cols[i % 2]:
                with st.container(border=True):
                    st.markdown(f"### 🚐 {cam['nombre']}")
                    st.caption(f"{cam.get('placas') or 'sin placas'} · 👤 {choferes.get(cam.get('chofer_id'), 'Sin chofer')}")
                    bloque_documento("Póliza de seguro", "📄", cam.get("poliza_path"), f"pol_{cam['id']}",
                                     "polizas", "camionetas", "poliza_path", cam["id"])
                    st.divider()
                    bloque_documento("Tarjeta de circulación", "🪪", cam.get("tarjeta_path"), f"tar_{cam['id']}",
                                     "tarjetas", "camionetas", "tarjeta_path", cam["id"])

    with tab_chof:
        lista = rows(q("usuarios").select("id,nombre,usuario,licencia_path").eq("rol", "chofer").order("nombre").execute())
        if not lista:
            st.info("Todavía no hay choferes. Créalos en el menú Usuarios.")
        cols = st.columns(2)
        for i, u in enumerate(lista):
            with cols[i % 2]:
                with st.container(border=True):
                    st.markdown(f"### 👤 {u['nombre']}")
                    bloque_documento("Licencia de manejo", "🪪", u.get("licencia_path"), f"lic_{u['id']}",
                                     "licencias", "usuarios", "licencia_path", u["id"])


def admin_graficas():
    import altair as alt
    st.header("📈 Gráficas de pagos")
    vista = st.segmented_control("Ver por", ["Diario", "Semanal", "Mensual"], default="Semanal",
                                 key="graf_vista", label_visibility="collapsed") or "Semanal"
    hoy = ahora().date()
    cargos = pd.DataFrame(rows(q("cargos").select("chofer_id,fecha,monto").execute()))
    pagos = pd.DataFrame(rows(q("pagos").select("chofer_id,fecha,monto").eq("estado", "aprobado").execute()))
    if cargos.empty and pagos.empty:
        st.info("Todavía no hay cuotas ni pagos para graficar.")
        return
    for df in (cargos, pagos):
        if not df.empty:
            df["fecha"] = pd.to_datetime(df["fecha"]).dt.date
            df["monto"] = df["monto"].astype(float)

    def periodo(d):
        if vista == "Diario":
            return d
        if vista == "Semanal":
            return inicio_semana(semana_num(d))
        return date(d.year, d.month, 1)

    def etiqueta(p):
        if vista == "Diario":
            return f"{DIAS[p.weekday()][:3]} {p:%d/%m}"
        if vista == "Semanal":
            return nombre_semana(semana_num(p)).replace("Semana ", "Sem ")
        return f"{MESES[p.month - 1][:3]} {p.year}"

    # últimos periodos (no muy lleno)
    if vista == "Diario":
        periodos = [hoy - timedelta(days=i) for i in range(13, -1, -1)]
    elif vista == "Semanal":
        n = semana_actual()
        periodos = [inicio_semana(k) for k in range(max(1, n - 7), n + 1)]
    else:
        periodos, d = [], date(hoy.year, hoy.month, 1)
        for _ in range(6):
            periodos.insert(0, d)
            d = date(d.year - 1, 12, 1) if d.month == 1 else date(d.year, d.month - 1, 1)
    periodos = [p for p in periodos if p >= periodo(INICIO)]

    def sumar(df):
        if df.empty:
            return {}
        return df.assign(p=df["fecha"].map(periodo)).groupby("p")["monto"].sum().to_dict()
    meta, cobr = sumar(cargos), sumar(pagos)
    datos = pd.DataFrame([{"Periodo": etiqueta(p), "orden": i, "Cuota": meta.get(p, 0.0), "Cobrado": cobr.get(p, 0.0)}
                          for i, p in enumerate(periodos)])
    datos["Avance"] = (datos["Cobrado"] / datos["Cuota"].where(datos["Cuota"] > 0)).fillna(0).clip(upper=9.99)

    # números clave del periodo actual
    act = datos.iloc[-1] if not datos.empty else None
    tot_c, tot_m = datos["Cobrado"].sum(), datos["Cuota"].sum()
    a, b, c = st.columns(3)
    if act is not None:
        a.metric(f"Cobrado · {act['Periodo']}", money(act["Cobrado"]))
        b.metric("Cuota de ese periodo", money(act["Cuota"]))
    c.metric("Cumplimiento (lo mostrado)", f"{(tot_c / tot_m * 100) if tot_m else 0:.0f}%")

    tinta = "#c9d2ea" if st.session_state.get("oscuro", True) else "#55607f"
    base = alt.Chart(datos).encode(
        x=alt.X("Periodo:N", sort=alt.SortField("orden"), title=None, axis=alt.Axis(labelAngle=0, labelColor=tinta,
                                                                               domain=False, ticks=False)))
    fondo = base.mark_bar(color="#3a4775", opacity=.55, cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=26).encode(
        y=alt.Y("Cuota:Q", title=None, axis=alt.Axis(format="$,.0f", labelColor=tinta, grid=True,
                                                     gridColor="rgba(255,255,255,.06)", domain=False, ticks=False)),
        tooltip=[alt.Tooltip("Periodo:N"), alt.Tooltip("Cuota:Q", format="$,.2f"),
                 alt.Tooltip("Cobrado:Q", format="$,.2f"), alt.Tooltip("Avance:Q", format=".0%")])
    barras = base.mark_bar(color="#FF7A1A", cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=16).encode(
        y="Cobrado:Q",
        tooltip=[alt.Tooltip("Periodo:N"), alt.Tooltip("Cobrado:Q", format="$,.2f"),
                 alt.Tooltip("Cuota:Q", format="$,.2f"), alt.Tooltip("Avance:Q", format=".0%")])
    graf = (fondo + barras).properties(height=280, background="transparent").configure_view(stroke=None)
    st.altair_chart(graf, use_container_width=True)
    st.markdown("<div class='leyenda-g'><span style='--c:#FF7A1A'>Cobrado</span>"
                "<span style='--c:#3a4775'>Cuota que tocaba</span></div>", unsafe_allow_html=True)

    # cumplimiento por chofer del periodo actual (barras horizontales)
    if periodos:
        p0 = periodos[-1]
        nom = {u["id"]: u["nombre"] for u in usuarios("chofer")}
        def por_chofer(df):
            if df.empty:
                return {}
            return df[df["fecha"].map(periodo) == p0].groupby("chofer_id")["monto"].sum().to_dict()
        mc, pc = por_chofer(cargos), por_chofer(pagos)
        con_camioneta = {c["chofer_id"] for c in camionetas() if c.get("chofer_id")}
        filas = [{"Chofer": nom[k].split()[0], "Cumplimiento": min(pc.get(k, 0) / mc[k], 1.0) if mc.get(k) else 0.0,
                  "Cobrado": pc.get(k, 0), "Cuota": mc.get(k, 0)}
                 for k in nom if k in con_camioneta or k in mc or k in pc]
        if filas:
            st.subheader(f"Por chofer · {etiqueta(p0)}")
            dfc = pd.DataFrame(filas).sort_values("Cumplimiento", ascending=False)
            ch = alt.Chart(dfc).mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4, size=14).encode(
                y=alt.Y("Chofer:N", sort="-x", title=None, axis=alt.Axis(labelColor=tinta, domain=False, ticks=False)),
                x=alt.X("Cumplimiento:Q", scale=alt.Scale(domain=[0, 1]), title=None,
                        axis=alt.Axis(format="%", labelColor=tinta, grid=True, gridColor="rgba(255,255,255,.06)",
                                      domain=False, ticks=False)),
                color=alt.condition("datum.Cumplimiento >= 1", alt.value("#2ecc71"), alt.value("#FF7A1A")),
                tooltip=[alt.Tooltip("Chofer:N"), alt.Tooltip("Cumplimiento:Q", format=".0%"),
                         alt.Tooltip("Cobrado:Q", format="$,.2f"), alt.Tooltip("Cuota:Q", format="$,.2f")])
            st.altair_chart(ch.properties(height=max(120, 34 * len(dfc)), background="transparent")
                            .configure_view(stroke=None), use_container_width=True)
            st.caption("Verde = completó su cuota del periodo · Naranja = le falta.")
    with st.expander("Ver como tabla"):
        st.dataframe(datos[["Periodo", "Cuota", "Cobrado", "Avance"]].style.format(
            {"Cuota": "${:,.2f}", "Cobrado": "${:,.2f}", "Avance": "{:.0%}"}), hide_index=True, use_container_width=True)


def admin_cuotas():
    st.header("🗓️ Calendario semanal")
    st.caption("Semanas de lunes a domingo, numeradas por año. La Semana 1 de cada año empieza el 1 de enero.")
    n = selector_semana(key="sem_cuotas")
    sem = inicio_semana(n)

    st.caption("La cuota se carga sola cada día trabajado (sin contar los días de descanso de cada camioneta).")

    nombres = {u["id"]: u["nombre"] for u in usuarios("chofer")}
    cargos = rows(q("cargos").select("*").eq("semana", sem.isoformat()).execute())
    pagos = rows(q("pagos").select("chofer_id,monto").eq("semana", sem.isoformat()).eq("estado", "aprobado").execute())
    pagado = {}
    for p in pagos:
        pagado[p["chofer_id"]] = pagado.get(p["chofer_id"], 0) + float(p["monto"])
    cam_nom = {c["id"]: c["nombre"] for c in camionetas()}

    agrupado = {}
    for c in cargos:
        g = agrupado.setdefault(c["chofer_id"], {"cuota": 0.0, "dias": 0, "cam": c["camioneta_id"]})
        g["cuota"] += float(c["monto"])
        g["dias"] += 1
    tabla = []
    for chofer_id, g in agrupado.items():
        cuota, pag = g["cuota"], pagado.get(chofer_id, 0)
        falta = max(0, cuota - pag)
        tabla.append({"Chofer": nombres.get(chofer_id, "?"), "Camioneta": cam_nom.get(g["cam"], ""),
                      "Días": g["dias"], "Cuota": money(cuota), "Pagado": money(pag), "Falta": money(falta),
                      "Estado": "✅ Pagada" if falta == 0 else ("🟡 Parcial" if pag > 0 else "⏳ Pendiente")})
    if tabla:
        st.subheader(nombre_semana(n))
        st.dataframe(pd.DataFrame(tabla), hide_index=True, use_container_width=True)
    else:
        st.info("Esta semana todavía no tiene días cobrados.")

    st.subheader("Saldo total por chofer")
    data = [{"Chofer": u["nombre"], "Debe en total": money(saldo_chofer(u["id"]))} for u in usuarios("chofer")]
    if data:
        st.dataframe(pd.DataFrame(data), hide_index=True, use_container_width=True)


def tira_semana(u, cam, n):
    """7 cuadritos (lun-dom) de la semana. Toca un día para marcarlo pagado con la cuota de la camioneta;
    vuelve a tocarlo para deshacer. ⏳ = el chofer lo registró y espera tu aprobación (tócalo para aprobar)."""
    cid, ini = u["id"], inicio_semana(n)
    fin, hoy = fin_tramo(ini), ahora().date()
    cuota = float(cam.get("cuota_diaria") or 0)
    desc, libres = descansos_de(cam["id"]), dias_aguinaldo(cid)
    pagos = rows(q("pagos").select("id,fecha,monto,estado").eq("chofer_id", cid)
                 .gte("fecha", ini.isoformat()).lte("fecha", fin.isoformat()).execute())
    lunes = _lunes(ini)
    with st.container(key=f"sem-{cid}"):
        cols = st.columns(7)
        for i, col in enumerate(cols):
            d = lunes + timedelta(days=i)
            del_dia = [p for p in pagos if p["fecha"] == d.isoformat()]
            aprob = sum(float(p["monto"]) for p in del_dia if p["estado"] == "aprobado")
            pend = [p for p in del_dia if p["estado"] == "pendiente"]
            if d < ini or d > fin:
                estado, icono, activo = "fuera", "·", False
            elif es_descanso(d, desc) or d in libres:
                estado, icono, activo = "descanso", "😴" if d not in libres else "🎁", False
            elif aprob >= cuota > 0:
                estado, icono, activo = "pagado", "✅", True
            elif pend:
                estado, icono, activo = "pend", "⏳", True
            elif d > hoy:
                estado, icono, activo = "futuro", "", False
            else:
                estado, icono, activo = "debe", "", True
            etiqueta = f"{'LMMJVSD'[i]}\n\n{d.day}\n\n{icono}"
            with col.container(key=f"dia-{cid}-{d.isoformat()}-{estado}{'-hoy' if d == hoy else ''}"):
                if st.button(etiqueta, key=f"d_{cid}_{d.isoformat()}", disabled=not activo or cuota <= 0,
                             use_container_width=True):
                    if estado == "pagado":  # deshacer: borra lo que se registró ese día
                        for p in del_dia:
                            if p["estado"] == "aprobado":
                                q("pagos").delete().eq("id", p["id"]).execute()
                        st.toast(f"↩️ Se quitó el pago del {DIAS[i]} {d.day}")
                    elif estado == "pend":
                        for p in pend:
                            q("pagos").update({"estado": "aprobado"}).eq("id", p["id"]).execute()
                        st.toast(f"✅ Aprobado el pago del {DIAS[i]} {d.day}")
                    else:
                        q("pagos").insert({"chofer_id": cid, "camioneta_id": cam["id"], "monto": cuota - aprob,
                                           "fecha": d.isoformat(), "semana": ini.isoformat(),
                                           "estado": "aprobado"}).execute()
                        st.session_state.pago_admin_ok = (f"{money(cuota - aprob)} de {u['nombre']} · "
                                                          f"{DIAS[i]} {d.day}")
                    st.rerun()
    st.caption(f"Toca un día para marcarlo pagado ({money(cuota)}). Tócalo otra vez para deshacer.")


def admin_pagos():
    st.header("💵 Pagos")
    nombres = {u["id"]: u["nombre"] for u in usuarios()}
    cams = {c["id"]: c["nombre"] for c in camionetas()}
    ok = st.session_state.pop("pago_admin_ok", None)
    if ok:
        st.markdown(f'<div class="pago-ok"><div class="chk">✅</div><div><b>¡Pago guardado!</b>{esc(ok)}</div></div>',
                    unsafe_allow_html=True)
    # ---- cobro rápido: una tarjeta por chofer con lo que debe esta semana
    n = semana_actual()
    lunes = inicio_semana(n).isoformat()
    cuota_sem, pagado_sem = {}, {}
    for c in rows(q("cargos").select("chofer_id,monto").eq("semana", lunes).execute()):
        cuota_sem[c["chofer_id"]] = cuota_sem.get(c["chofer_id"], 0) + float(c["monto"])
    for p in rows(q("pagos").select("chofer_id,monto").eq("semana", lunes).eq("estado", "aprobado").execute()):
        pagado_sem[p["chofer_id"]] = pagado_sem.get(p["chofer_id"], 0) + float(p["monto"])
    cam_de = {c["chofer_id"]: c for c in camionetas() if c.get("chofer_id")}
    choferes = [u for u in usuarios("chofer") if u["activo"]]

    st.subheader(f"💵 Cobrar · {etiqueta_semana(n)}")
    buscar = st.text_input("🔎 Buscar chofer", placeholder="Escribe el nombre...", label_visibility="collapsed")
    if buscar:
        b_ = norm_usuario(buscar)
        choferes = [u for u in choferes if b_ in norm_usuario(u["nombre"])]
    if not choferes:
        st.info("No hay choferes que coincidan.")
    cols = st.columns(2)
    for i, u in enumerate(choferes):
        cid = u["id"]
        cuota, pag = cuota_sem.get(cid, 0.0), pagado_sem.get(cid, 0.0)
        falta = max(0.0, cuota - pag)
        cam = cam_de.get(cid)
        if cuota > 0 and falta == 0:
            pill = '<span class="pill ok">✅ Pagado</span>'
        elif pag > 0:
            pill = '<span class="pill warn">🟡 Parcial</span>'
        elif cuota > 0:
            pill = '<span class="pill bad">⏳ Debe</span>'
        else:
            pill = '<span class="pill">Sin cuota aún</span>'
        with cols[i % 2]:
            with st.container(border=True):
                st.markdown(f'''<div class="tc-head"><div class="tc-name">👤 {esc(u["nombre"])}</div>{pill}</div>
<div class="tc-row"><span>🚐 {esc(cam["nombre"]) if cam else "Sin camioneta"}</span>
<span>Cuota {money(cuota)} · Pagó {money(pag)}</span></div>
<div class="tc-row"><span>Le falta esta semana</span><b>{money(falta)}</b></div>''', unsafe_allow_html=True)
                # ---- mini calendario de la semana: un toque = día pagado con su cuota
                if cam:
                    tira_semana(u, cam, n)
                if falta > 0:
                    if st.button(f"✅ Cobrar todo lo que falta ({money(falta)})", key=f"cobrar_{cid}", type="primary",
                                 use_container_width=True):
                        q("pagos").insert({"chofer_id": cid, "camioneta_id": cam["id"] if cam else None,
                                           "monto": falta, "fecha": ahora().date().isoformat(),
                                           "semana": lunes, "estado": "aprobado"}).execute()
                        st.session_state.pago_admin_ok = f"{money(falta)} de {u['nombre']} · {nombre_semana(n)}"
                        st.rerun()
                with st.expander("✏️ Otra cantidad"):
                    c1, c2 = st.columns([3, 2], vertical_alignment="bottom")
                    otro = c1.number_input("Cantidad", min_value=0.0, step=100.0, key=f"otro_{cid}")
                    if c2.button("Registrar", key=f"reg_otro_{cid}", use_container_width=True):
                        if otro <= 0:
                            st.error("Pon la cantidad.")
                        else:
                            q("pagos").insert({"chofer_id": cid, "camioneta_id": cam["id"] if cam else None,
                                               "monto": otro, "fecha": ahora().date().isoformat(),
                                               "semana": lunes, "estado": "aprobado"}).execute()
                            st.session_state.pago_admin_ok = f"{money(otro)} de {u['nombre']} · {nombre_semana(n)}"
                            st.rerun()

    with st.expander("📅 Registrar un pago de otra semana"):
        choferes_d = {u["nombre"]: u["id"] for u in usuarios("chofer")}
        if choferes_d:
            with st.form("pago_admin", clear_on_submit=True):
                quien = st.selectbox("Chofer", list(choferes_d))
                n = selector_semana("Semana que paga", key="sem_pago_admin")
                monto = st.number_input("Monto", min_value=0.0, step=100.0)
                nota = st.text_input("Nota")
                if st.form_submit_button("✅ Guardar pago", type="primary", use_container_width=True) and monto > 0:
                    cam = next((c["id"] for c in camionetas() if c.get("chofer_id") == choferes_d[quien]), None)
                    q("pagos").insert({"chofer_id": choferes_d[quien], "camioneta_id": cam, "monto": monto,
                                       "semana": inicio_semana(n).isoformat(),
                                       "nota": nota, "estado": "aprobado"}).execute()
                    st.session_state.pago_admin_ok = f"{money(monto)} de {quien} · {nombre_semana(n)}"
                    st.rerun()


    pend = rows(q("pagos").select("*").eq("estado", "pendiente").order("creado").execute())
    st.subheader(f"Por aprobar ({len(pend)})")
    for p in pend:
        with st.container(border=True):
            sem_txt = nombre_semana(semana_num(date.fromisoformat(p['semana'] or p['fecha'])))
            st.markdown(f"**{nombres.get(p['chofer_id'], '?')}** · {money(p['monto'])} · {sem_txt} · {cams.get(p['camioneta_id'], '')}")
            if p.get("nota"):
                st.caption(p["nota"])
            ver_foto(p.get("foto_path"))
            c1, c2 = st.columns(2)
            if c1.button("✅ Aprobar", key=f"ap_{p['id']}"):
                q("pagos").update({"estado": "aprobado"}).eq("id", p["id"]).execute()
                st.rerun()
            if c2.button("❌ Rechazar", key=f"re_{p['id']}"):
                q("pagos").update({"estado": "rechazado"}).eq("id", p["id"]).execute()
                st.rerun()

    st.subheader("Historial")
    hist = rows(q("pagos").select("*").neq("estado", "pendiente").order("creado", desc=True).limit(200).execute())
    if hist:
        st.dataframe(pd.DataFrame([{
            "Fecha": p["fecha"],
            "Semana": nombre_semana(semana_num(date.fromisoformat(p['semana'] or p['fecha']))),
            "Chofer": nombres.get(p["chofer_id"], "?"),
            "Camioneta": cams.get(p["camioneta_id"], ""), "Monto": money(p["monto"]),
            "Estado": p["estado"], "Nota": p.get("nota") or ""} for p in hist]),
            hide_index=True, use_container_width=True)


def admin_fallas():
    st.header("🔧 Fallas reportadas")
    nombres = {u["id"]: u["nombre"] for u in usuarios()}
    cams = {c["id"]: c["nombre"] for c in camionetas()}
    ver = st.radio("Mostrar", ["abierta", "resuelta"], horizontal=True,
                   format_func=lambda x: "Abiertas" if x == "abierta" else "Resueltas")
    lista = rows(q("fallas").select("*").eq("estado", ver).order("creado", desc=True).execute())
    if not lista:
        st.info("No hay fallas.")
    for f in lista:
        with st.container(border=True):
            st.markdown(f"**{cams.get(f['camioneta_id'], '?')}** · {nombres.get(f['chofer_id'], '?')} · {f['creado'][:10]}")
            st.write(f["descripcion"])
            ver_foto(f.get("foto_path"))
            if ver == "abierta" and st.button("Marcar como resuelta", key=f"f_{f['id']}"):
                q("fallas").update({"estado": "resuelta"}).eq("id", f["id"]).execute()
                st.rerun()


def admin_usuarios():
    st.header("👥 Usuarios")
    with st.expander("➕ Crear usuario"):
        with st.form("nuevo_usuario", clear_on_submit=True):
            nombre = st.text_input("Nombre completo")
            usuario = norm_usuario(st.text_input("Usuario (para entrar)", autocomplete="off"))
            st.caption("No importan mayúsculas ni acentos: 'José' y 'jose' entran igual.")
            pw = st.text_input("Contraseña", type="password", autocomplete="new-password")
            rol = st.selectbox("Tipo", ["chofer", "admin"],
                               format_func=lambda r: "Chofer" if r == "chofer" else "Administrador")
            if st.form_submit_button("Crear"):
                if not (nombre and usuario and len(pw) >= 8):
                    st.error("Llena todo (contraseña mínimo 8 caracteres).")
                elif any(norm_usuario(x["usuario"]) == usuario for x in usuarios()):
                    st.error("Ese usuario ya existe.")
                else:
                    q("usuarios").insert({"nombre": nombre, "usuario": usuario,
                                          "password_hash": hash_pw(pw), "rol": rol}).execute()
                    st.success(f"Usuario creado: {usuario}")
                    st.rerun()

    yo = st.session_state.user["id"]
    for u in usuarios():
        etiqueta = "👑 Admin" if u["rol"] == "admin" else "🚐 Chofer"
        estado = "" if u["activo"] else " · ⛔ desactivado"
        with st.expander(f"{u['nombre']} ({u['usuario']}) · {etiqueta}{estado}"):
            with st.form(f"pw_{u['id']}", clear_on_submit=True):
                nueva = st.text_input("Nueva contraseña", type="password", autocomplete="new-password")
                if st.form_submit_button("Cambiar contraseña") and len(nueva) >= 8:
                    q("usuarios").update({"password_hash": hash_pw(nueva)}).eq("id", u["id"]).execute()
                    st.success("Contraseña cambiada.")
            if u["id"] != yo:
                txt = "Desactivar acceso" if u["activo"] else "Reactivar acceso"
                if st.button(txt, key=f"act_{u['id']}"):
                    q("usuarios").update({"activo": not u["activo"]}).eq("id", u["id"]).execute()
                    st.rerun()


# ---------------------------------------------------------------- vistas chofer
def chofer_inicio(user):
    st.header(f"{saludo()}, {user['nombre'].split()[0]}")
    ok = st.session_state.pop("pago_ok", None)
    if ok:
        st.markdown(f'''<div class="pago-ok"><div class="chk">✅</div><div><b>¡Pago guardado!</b>
{money(ok["monto"])} · {date.fromisoformat(ok["fecha"]):%d/%m/%Y}<br>
<small>Queda pendiente hasta que lo confirme el administrador.</small></div></div>''', unsafe_allow_html=True)
    st.caption(etiqueta_semana(semana_actual()))
    cam = rows(q("camionetas").select("*").eq("chofer_id", user["id"]).execute())
    saldo = saldo_chofer(user["id"])
    n_ant = semana_actual() - 1
    if n_ant >= 1 and semana_cumplida(user["id"], n_ant):
        st.markdown(f'''<div class="pago-ok"><div class="chk">🎉</div><div><b>¡Felicidades! Pagaste a tiempo</b>
Cumpliste completa la {nombre_semana(n_ant)}. ¡Sigue así! 💪</div></div>''', unsafe_allow_html=True)
        if not st.session_state.get("festejo_visto"):
            st.balloons()
            st.session_state.festejo_visto = True
    # ---- tarjeta de saldo con anillo de progreso de la semana
    n = semana_actual()
    lunes = inicio_semana(n)
    total_dias, cuota_dia = 0, 0.0
    if cam:
        cuota_dia = float(cam[0].get("cuota_diaria") or 0)
        desc = descansos_de(cam[0]["id"])
        total_dias = sum(1 for i in range((fin_tramo(lunes) - lunes).days + 1) if (lunes + timedelta(days=i)) >= INICIO
                         and not es_descanso(lunes + timedelta(days=i), desc))
    meta = total_dias * cuota_dia
    e = estado_semanas(user["id"]).get(lunes.isoformat()) or {"pagado": 0, "pendiente": 0}
    pagado, pendiente = float(e["pagado"]), float(e["pendiente"])
    pct = min(1.0, pagado / meta) if meta else 0.0
    pct_pend = min(1.0 - pct, pendiente / meta) if meta else 0.0
    dias_cubiertos = min(total_dias, int(pagado // cuota_dia)) if cuota_dia else 0
    R, CIRC = 46, 2 * 3.14159 * 46
    color = "#2ecc71" if pct >= 1 else "#FFC046"
    titulo = "Llevas abonado esta semana"
    extra = f"<div class='anillo-pend'>+{money(pendiente)} por confirmar</div>" if pendiente > 0 else ""
    st.markdown(f"""
<div class="tarjeta-saldo">
  <div><div class="ts-titulo">{titulo}</div><div class="ts-monto">{money(pagado)}</div>{extra}</div>
  <div class="anillo" title="Progreso de la semana">
    <svg viewBox="0 0 110 110">
      <defs><linearGradient id="gA" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#FF7A1A"/><stop offset="1" stop-color="{color}"/></linearGradient></defs>
      <circle cx="55" cy="55" r="{R}" class="pista"/>
      <circle cx="55" cy="55" r="{R}" class="pend" stroke-dasharray="{CIRC * (pct + pct_pend):.1f} {CIRC:.1f}"/>
      <circle cx="55" cy="55" r="{R}" class="prog" stroke="url(#gA)"
        style="--fin:{CIRC * (1 - pct):.1f};--circ:{CIRC:.1f}" stroke-dasharray="{CIRC:.1f}" stroke-dashoffset="{CIRC * (1 - pct):.1f}"/>
    </svg>
    <div class="anillo-centro"><b>{int(round(pct * 100))}%</b><span>{dias_cubiertos} de {total_dias} días</span></div>
  </div>
</div>""", unsafe_allow_html=True)
    # ---- pago de HOY en un toque (justo debajo del anillo)
    import random
    hoy = ahora().date()
    rnd = random.Random(hoy.toordinal() + user["id"])
    with st.container(key="pago-hoy"):
        if not cam:
            st.info("No tienes camioneta asignada por ahora.")
        elif hoy in dias_aguinaldo(user["id"]):
            st.markdown("""<div class="hoy-caja ok"><div class="hoy-ico">🎁</div><div><b>Esta semana es de aguinaldo</b>
No entregas cuenta. ¡Felices fiestas! 🎄</div></div>""", unsafe_allow_html=True)
        elif es_descanso(hoy, descansos_de(cam[0]["id"])):
            st.markdown(f"""<div class="hoy-caja descanso"><div class="hoy-ico">😴</div><div><b>Hoy es tu día de descanso</b>
{rnd.choice(["Por hoy puedes despreocuparte, disfruta tu día 😎", "Recarga pilas, mañana seguimos 💪",
             "Hoy no hay cuenta que entregar. ¡Descansa!", "Aprovecha para estar con los tuyos 🏡"])}</div></div>""",
                        unsafe_allow_html=True)
        else:
            hoy_pagos = [p for p in rows(q("pagos").select("monto,estado,fecha").eq("chofer_id", user["id"])
                                         .eq("fecha", hoy.isoformat()).execute()) if p["estado"] != "rechazado"]
            if pct >= 1:
                st.markdown(f"""<div class="hoy-caja ok"><div class="hoy-ico">🏆</div><div><b>¡Ya cubriste toda tu semana!</b>
{rnd.choice(["Vas al 100%, así da gusto 👏", "Semana completa, ¡crack! 🔥", "Nada pendiente por ahora. ¡Bien hecho!"])}</div></div>""",
                            unsafe_allow_html=True)
            elif hoy_pagos:
                total = sum(float(p["monto"]) for p in hoy_pagos)
                st.markdown(f"""<div class="hoy-caja ok"><div class="hoy-ico">✅</div><div><b>Ya registraste tu pago de hoy: {money(total)}</b>
{rnd.choice(["¡Vas al día! 💪", "Excelente, sigue así 🚐", "Listo por hoy. ¡Buen camino!"])}</div></div>""",
                            unsafe_allow_html=True)
            else:
                monto_hoy = float(cam[0].get("cuota_diaria") or 0)
                st.markdown(f"""<div class="hoy-caja"><div class="hoy-ico">💵</div><div><b>Cuenta de hoy ({DIAS[hoy.weekday()]}): {money(monto_hoy)}</b>
{rnd.choice(["Un toque y listo 👇", "Regístrala aquí mismo 👇", "Mantén tu semana al día 👇"])}</div></div>""",
                            unsafe_allow_html=True)
                if monto_hoy > 0 and st.button(f"💵 Pagar hoy {money(monto_hoy)}", type="primary",
                                               use_container_width=True, key="pagar_hoy"):
                    registrar_pago(user, cam[0]["id"], monto_hoy, hoy)
    st.caption("Cada domingo se cierra la semana: el saldo a favor se reinicia y lo pendiente se acumula.")
    accesos([("💵", "Pagar", "📅 Mis pagos"), ("📄", "Mi póliza", "🗂️ Documentos"),
             ("🔧", "Reportar falla", "🔧 Reportar falla"), ("🪪", "Mi licencia", "🗂️ Documentos"),
             ("🤖", "Pregúntale al asistente", "🤖 Asistente"), ("📅", "Mi calendario", "📅 Mis pagos")], "chofer")
    if cam:
        c = cam[0]
        with st.container(border=True):
            st.markdown(f"**{c['nombre']}** · {c.get('placas') or ''}")
            st.caption(f"Cuota por día: {money(c.get('cuota_diaria') or 0)} · descansa: "
                       + ", ".join(DIAS[d] for d in sorted(descansos_de(c['id']))))
            for al in alertas_camioneta(c):
                st.warning(al)
    else:
        st.info("No tienes camioneta asignada por ahora.")

    st.subheader("Mis movimientos")
    cargos = rows(q("cargos").select("semana,fecha,monto").eq("chofer_id", user["id"]).execute())
    pagos = rows(q("pagos").select("fecha,semana,monto,estado").eq("chofer_id", user["id"]).execute())
    movs = [{"Semana": semana_num(date.fromisoformat(c["semana"])),
             "Concepto": f"Cuota del {date.fromisoformat(c['fecha']):%d/%m}" if c.get("fecha") else "Cuota",
             "Monto": money(c["monto"]), "Estado": ""} for c in cargos]
    movs += [{"Semana": semana_num(date.fromisoformat(p["semana"] or p["fecha"])), "Concepto": "Pago",
              "Monto": money(p["monto"]), "Estado": p["estado"]} for p in pagos]
    if movs:
        df = pd.DataFrame(movs).sort_values("Semana", ascending=False)
        df["Semana"] = df["Semana"].map(nombre_semana)
        st.dataframe(df, hide_index=True, use_container_width=True)
    else:
        st.caption("Sin movimientos todavía.")


DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
         "Septiembre", "Octubre", "Noviembre", "Diciembre"]

CSS_CALENDARIO = """
<style>
.st-key-cal [data-testid="stHorizontalBlock"] { flex-wrap:nowrap !important; gap:4px !important; }
.st-key-cal [data-testid="stColumn"], .st-key-cal [data-testid="column"] { min-width:0 !important; flex:1 1 0 !important; width:auto !important; }
.st-key-cal button { width:100%; min-height:48px; padding:2px !important; border-radius:12px !important;
  font-weight:700; border:1px solid rgba(255,255,255,.08) !important; }
.st-key-cal button p { font-size:.95rem; }
[class*="st-key-d-"][class*="-pagada"] button { background:#1f9d58 !important; color:#fff !important; }
[class*="st-key-d-"][class*="-parcial"] button { background:#e0a106 !important; color:#1b1b1b !important; }
[class*="st-key-d-"][class*="-debe"] button { background:#d6455d !important; color:#fff !important; }
[class*="st-key-d-"][class*="-sin"] button { background:rgba(120,135,180,.18) !important; }
[class*="st-key-d-"][class*="-descanso"] button { background:rgba(80,90,120,.35) !important; color:#8a93b0 !important;
  border-style:dashed !important; }
[class*="st-key-d-"][class*="-sel"] button { outline:3px solid #FFC046 !important; transform:scale(1.04); }
[class*="st-key-d-"][class*="-hoy"] button { box-shadow:0 0 0 2px #fff inset; }
.cal-dias { display:grid; grid-template-columns:repeat(7,1fr); gap:4px; text-align:center;
  font-weight:800; color:#aab4d4; font-size:.8rem; margin:6px 0 2px; }
.cal-leyenda { display:flex; flex-wrap:wrap; gap:10px; font-size:.8rem; margin-top:8px; color:#aab4d4; }
.pago-ok { background:linear-gradient(135deg,#1f9d58,#2ecc71); color:#fff; border-radius:18px; padding:18px 20px;
  display:flex; gap:14px; align-items:center; animation:fadeUp .4s ease both; box-shadow:0 10px 24px rgba(31,157,88,.35); margin-bottom:12px; }
.pago-ok .chk { font-size:2.6rem; background:rgba(255,255,255,.2); border-radius:50%; width:64px; height:64px;
  display:flex; align-items:center; justify-content:center; animation:pop .5s ease; }
.pago-ok b { font-size:1.2rem; display:block; }
@keyframes pop { 0%{transform:scale(.3)} 70%{transform:scale(1.15)} 100%{transform:scale(1)} }
.cal-leyenda span::before { content:""; display:inline-block; width:10px; height:10px; border-radius:3px;
  margin-right:5px; background:var(--c); }
</style>
"""


def descansos_de(cam_id) -> set:
    """Días de la semana que descansa la camioneta (0=lunes ... 6=domingo). Por defecto: domingo."""
    cam = next((c for c in camionetas() if c["id"] == cam_id), None)
    txt = (cam or {}).get("dias_descanso")
    if txt is None or txt == "":
        return {6}
    return {int(x) for x in str(txt).split(",") if x.strip().isdigit()}


def es_descanso(dia: date, dias: set) -> bool:
    return dia.weekday() in dias


def registrar_pago(user, cam_id, monto, dia):
    n = semana_num(dia)
    q("pagos").insert({"chofer_id": user["id"], "camioneta_id": cam_id, "monto": monto,
                       "fecha": dia.isoformat(), "semana": inicio_semana(n).isoformat()}).execute()
    st.session_state.pago_ok = {"monto": monto, "fecha": dia.isoformat(), "semana": n}
    st.session_state.pop("cal_dia", None)
    st.rerun()


def generar_cargos():
    """Crea la cuota de cada día trabajado (lun-sáb, sin descansos) hasta hoy. Se puede correr las veces que sea."""
    hoy = ahora().date()
    if hoy < INICIO:
        return
    nuevos = []
    for cam in camionetas():
        diaria = float(cam.get("cuota_diaria") or 0)
        if not cam.get("chofer_id") or diaria <= 0:
            continue
        asig = date.fromisoformat(cam["asignado_desde"]) if cam.get("asignado_desde") else INICIO
        if asig > hoy:  # fecha a futuro (quedó del arranque anterior en enero): se cobra desde el inicio
            asig = INICIO
        desde = max(INICIO, asig)
        ya = {r["fecha"] for r in rows(q("cargos").select("fecha").eq("camioneta_id", cam["id"])
                                       .gte("fecha", desde.isoformat()).execute())}
        extras = descansos_de(cam["id"])
        libres = dias_aguinaldo(cam["chofer_id"])
        d = desde
        while d <= hoy:
            if not es_descanso(d, extras) and d.isoformat() not in ya and d not in libres:
                nuevos.append({"chofer_id": cam["chofer_id"], "camioneta_id": cam["id"], "fecha": d.isoformat(),
                               "semana": inicio_semana(semana_num(d)).isoformat(), "monto": diaria})
            d += timedelta(days=1)
    if nuevos:
        q("cargos").upsert(nuevos, on_conflict="camioneta_id,fecha", ignore_duplicates=True).execute()
        _memo.pop("saldos", None)


def estado_semanas(chofer_id) -> dict:
    """{lunes_iso: {'cuota','pagado','pendiente','pagos':[...]}}"""
    out = {}
    for c in rows(q("cargos").select("semana,monto").eq("chofer_id", chofer_id).execute()):
        out.setdefault(c["semana"], {"cuota": 0, "pagado": 0, "pendiente": 0, "pagos": []})["cuota"] += float(c["monto"])
    for p in rows(q("pagos").select("semana,fecha,monto,estado").eq("chofer_id", chofer_id).execute()):
        k = p.get("semana") or inicio_semana(semana_num(date.fromisoformat(p["fecha"]))).isoformat()
        e = out.setdefault(k, {"cuota": 0, "pagado": 0, "pendiente": 0, "pagos": []})
        e["pagos"].append(p)
        if p["estado"] == "aprobado":
            e["pagado"] += float(p["monto"])
        elif p["estado"] == "pendiente":
            e["pendiente"] += float(p["monto"])
    return out


def clase_semana(e) -> str:
    if not e or e["cuota"] <= 0:
        return "sin"
    if e["pagado"] >= e["cuota"]:
        return "pagada"
    return "parcial" if e["pagado"] > 0 else "debe"


def chofer_pago(user):
    st.markdown(CSS_CALENDARIO, unsafe_allow_html=True)
    st.header("📅 Mis pagos")
    hoy = ahora().date()
    cam = rows(q("camionetas").select("id").eq("chofer_id", user["id"]).execute())
    cam_id = cam[0]["id"] if cam else None
    extras = descansos_de(cam_id)
    semanas = estado_semanas(user["id"])

    # ---- confirmación del último pago
    ok = st.session_state.pop("pago_ok", None)
    if ok:
        st.markdown(f'''<div class="pago-ok"><div class="chk">✅</div><div><b>¡Pago guardado!</b>
{money(ok["monto"])} · {date.fromisoformat(ok["fecha"]):%d/%m/%Y} · {nombre_semana(ok["semana"])}<br>
<small>Queda pendiente hasta que lo confirme el administrador.</small></div></div>''', unsafe_allow_html=True)

    # ---- registro rápido
    n0 = semana_num(max(hoy, INICIO))
    e0 = semanas.get(inicio_semana(n0).isoformat()) or {"cuota": 0, "pagado": 0, "pendiente": 0, "pagos": []}
    falta0 = max(0.0, e0["cuota"] - e0["pagado"] - e0["pendiente"])
    with st.container(border=True):
        st.markdown(f"### 💵 Pago rápido · {nombre_semana(n0)}")
        if hoy < INICIO:
            st.caption(f"Los pagos empiezan a contar desde el {INICIO:%d/%m/%Y}.")
        elif es_descanso(hoy, extras):
            st.caption("Hoy es día de descanso 😴. Puedes elegir otro día en el calendario.")
        else:
            st.caption(f"Te falta {money(falta0)} esta semana.")
            m = st.number_input("¿Cuánto entregaste hoy?", min_value=0.0, step=100.0, value=float(falta0), key="m_rapido")
            if st.button("✅ Registrar pago de hoy", type="primary", use_container_width=True, key="b_rapido"):
                if m <= 0:
                    st.error("Pon el monto.")
                else:
                    registrar_pago(user, cam_id, m, hoy)

    # ---- calendario
    if "cal_mes" not in st.session_state:
        base = max(hoy, INICIO)
        st.session_state.cal_mes = (base.year, base.month)
    anio, mes = st.session_state.cal_mes
    sel = st.session_state.get("cal_dia")

    c1, c2, c3 = st.columns([1, 3, 1])
    if c1.button("◀", use_container_width=True, disabled=(anio, mes) <= (INICIO.year, INICIO.month)):
        st.session_state.cal_mes = (anio - 1, 12) if mes == 1 else (anio, mes - 1)
        st.rerun()
    c2.markdown(f"<h3 style='text-align:center;margin:0'>{MESES[mes - 1]} {anio}</h3>", unsafe_allow_html=True)
    if c3.button("▶", use_container_width=True):
        st.session_state.cal_mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)
        st.rerun()

    import calendar
    with st.container(key="cal"):
        st.markdown('<div class="cal-dias">' + "".join(f"<div>{d}</div>" for d in "LMMJVSD") + "</div>",
                    unsafe_allow_html=True)
        for semana in calendar.Calendar(firstweekday=0).monthdatescalendar(anio, mes):
            cols = st.columns(7)
            for col, dia in zip(cols, semana):
                if dia.month != mes:
                    col.markdown("&nbsp;", unsafe_allow_html=True)
                    continue
                descanso = es_descanso(dia, extras)
                e = semanas.get(inicio_semana(semana_num(dia)).isoformat())
                if descanso:
                    clase = "descanso"
                else:
                    clase = clase_semana(e) if dia >= INICIO else "sin"
                pago_ese_dia = e and any(p["fecha"] == dia.isoformat() for p in e["pagos"])
                extra = ("-sel" if sel == dia.isoformat() else "") + ("-hoy" if dia == hoy else "")
                etiqueta = f"{dia.day}" + (" 😴" if descanso else "") + (" 💵" if pago_ese_dia else "")
                with col.container(key=f"d-{dia.isoformat()}-{clase}{extra}"):
                    if st.button(etiqueta, key=f"b{dia.isoformat()}", disabled=dia < INICIO or descanso,
                                 use_container_width=True):
                        st.session_state.cal_dia = dia.isoformat()
                        st.rerun()
        st.markdown('<div class="cal-leyenda"><span style="--c:#1f9d58">Pagada</span>'
                    '<span style="--c:#e0a106">Parcial</span><span style="--c:#d6455d">Debes</span>'
                    '<span style="--c:rgba(120,135,180,.5)">Sin cuota</span><span>😴 = descanso</span>'
                    '<span>💵 = pago ese día</span></div>', unsafe_allow_html=True)

    if not sel:
        st.caption("👆 Toca un día para ver esa semana o registrar un pago de otro día.")
        return
    dia = date.fromisoformat(sel)
    n = semana_num(dia)
    e = semanas.get(inicio_semana(n).isoformat()) or {"cuota": 0, "pagado": 0, "pendiente": 0, "pagos": []}
    falta = max(0.0, e["cuota"] - e["pagado"])

    with st.container(border=True):
        st.markdown(f"### {etiqueta_semana(n)}")
        if n < semana_actual() and semana_cumplida(user["id"], n):
            st.success("🎉 ¡Semana pagada completa y a tiempo!")
        a, b, c = st.columns(3)
        a.metric("Cuota", money(e["cuota"]))
        b.metric("Pagado", money(e["pagado"]))
        c.metric("Falta", money(falta))
        for p in sorted(e["pagos"], key=lambda x: x["fecha"]):
            icono = {"aprobado": "✅ confirmado", "pendiente": "⏳ por confirmar", "rechazado": "❌ rechazado"}.get(p["estado"], "")
            st.write(f"{date.fromisoformat(p['fecha']):%d/%m} · {money(p['monto'])} · {icono}")
        monto = st.number_input(f"Monto entregado el {dia:%d/%m}", min_value=0.0, step=100.0,
                                value=float(max(falta - e["pendiente"], 0)), key=f"monto_{sel}")
        if st.button(f"✅ Registrar pago del {dia:%d/%m}", type="primary", use_container_width=True, key=f"reg_{sel}"):
            if monto <= 0:
                st.error("Pon el monto.")
            else:
                registrar_pago(user, cam_id, monto, dia)


def admin_descansos():
    st.header("😴 Días de descanso")
    st.caption("Elige qué día de la semana descansa cada camioneta. Ese día no se cobra cuota, todo el año.")
    cams = camionetas()
    if not cams:
        st.info("Primero agrega tus camionetas.")
        return
    cols = st.columns(2)
    for i, cam in enumerate(cams):
        with cols[i % 2]:
            with st.container(border=True):
                st.markdown(f"### 🚐 {cam['nombre']}")
                actuales = sorted(descansos_de(cam["id"]))
                elegidos = st.multiselect("Descansa los días", list(range(7)), default=actuales,
                                          format_func=lambda d: DIAS[d], key=f"desc_{cam['id']}")
                if sorted(elegidos) != actuales:
                    if st.button("💾 Guardar", key=f"gdesc_{cam['id']}", type="primary", use_container_width=True):
                        q("camionetas").update({"dias_descanso": ",".join(str(d) for d in sorted(elegidos))}) \
                            .eq("id", cam["id"]).execute()
                        # quita cobros ya hechos en días que ahora son descanso
                        for c in rows(q("cargos").select("id,fecha").eq("camioneta_id", cam["id"]).execute()):
                            if c.get("fecha") and date.fromisoformat(c["fecha"]).weekday() in elegidos:
                                q("cargos").delete().eq("id", c["id"]).execute()
                        st.session_state.pop("cargos_al", None)  # recalcula los días que ahora sí se trabajan
                        st.toast(f"✅ Descansos de {cam['nombre']} guardados")
                        st.rerun()
                else:
                    st.caption("Descansa: " + (", ".join(DIAS[d] for d in actuales) or "ningún día"))


def mostrar_documento(titulo, icono, path, nota=None):
    with st.container(border=True):
        st.markdown(f"#### {icono} {titulo}")
        if not path:
            st.caption("Todavía no está cargado.")
            return
        if nota:
            st.caption(nota)
        with st.expander(f"👁️ Ver {titulo.lower()}"):
            ver_documento(path, titulo, f"ch_{titulo}")


def chofer_documentos(user):
    st.header("🗂️ Mis documentos")
    cam = rows(q("camionetas").select("nombre,placas,poliza_path,tarjeta_path").eq("chofer_id", user["id"]).execute())
    lic = rows(q("usuarios").select("licencia_path").eq("id", user["id"]).execute())
    if cam:
        c = cam[0]
        st.caption(f"Camioneta {c['nombre']} · {c.get('placas') or ''}")
        mostrar_documento("Póliza de seguro", "📄", c.get("poliza_path"),
                          "En caso de accidente, llama al número de la aseguradora que aparece en la póliza.")
        mostrar_documento("Tarjeta de circulación", "🪪", c.get("tarjeta_path"))
    else:
        st.info("No tienes camioneta asignada por ahora.")
    lic_path = lic[0].get("licencia_path") if lic else None
    mostrar_documento("Licencia de manejo", "🪪", lic_path)
    with st.container(border=True):
        st.markdown("**📤 " + ("Actualizar mi licencia" if lic_path else "Subir mi licencia") + "**")
        st.caption("Tómale una foto clara o sube el PDF.")
        arch = st.file_uploader("Licencia (PDF o foto)", type=TIPOS_DOC, key="lic_chofer",
                                label_visibility="collapsed")
        subir_documento(arch, "licencias", "usuarios", "licencia_path", user["id"], "Licencia")


def chofer_falla(user):
    st.header("🔧 Reportar falla")
    cam = rows(q("camionetas").select("id").eq("chofer_id", user["id"]).execute())
    if not cam:
        st.info("No tienes camioneta asignada.")
        return
    with st.form("falla", clear_on_submit=True):
        desc = st.text_area("¿Qué falla tiene la camioneta?")
        foto = st.file_uploader("Foto (opcional)", type=["jpg", "jpeg", "png", "webp"])
        if st.form_submit_button("Enviar reporte", type="primary") and desc.strip():
            path = subir_foto(foto, "fallas")
            q("fallas").insert({"camioneta_id": cam[0]["id"], "chofer_id": user["id"],
                                "descripcion": desc.strip(), "foto_path": path}).execute()
            st.success("Reporte enviado.")


# ---------------------------------------------------------------- asistente con IA (Gemini)
MODELOS_IA = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-flash-latest", "gemini-flash-lite-latest"]


def _modelos():
    try:
        propio = st.secrets.get("GEMINI_MODEL")  # opcional: forzar un modelo desde Secrets
    except Exception:
        propio = None
    return ([propio] if propio else []) + MODELOS_IA


def _buscar_chofer(nombre: str):
    """Devuelve (usuario, error). Busca sin importar acentos ni mayúsculas."""
    n = norm_usuario(nombre or "")
    if not n:
        return None, "Falta el nombre del chofer."
    cands = [u for u in usuarios("chofer") if n in norm_usuario(u["nombre"]) or n == norm_usuario(u["usuario"])]
    if not cands:
        return None, f"No encontré ningún chofer que se llame '{nombre}'."
    if len(cands) > 1:
        return None, "Hay varios choferes con ese nombre: " + ", ".join(u["nombre"] for u in cands) + ". ¿Cuál?"
    return cands[0], None


def _buscar_camioneta(nombre: str):
    n = norm_usuario(nombre or "")
    cands = [c for c in camionetas() if n and (n in norm_usuario(c["nombre"]) or n in norm_usuario(c.get("placas") or ""))]
    if not cands:
        return None, f"No encontré la camioneta '{nombre}'."
    if len(cands) > 1:
        return None, "Hay varias camionetas que coinciden: " + ", ".join(c["nombre"] for c in cands) + ". ¿Cuál?"
    return cands[0], None


def _estado_semana(chofer_id) -> dict:
    n = semana_actual()
    e = estado_semanas(chofer_id).get(inicio_semana(n).isoformat()) or {"cuota": 0, "pagado": 0, "pendiente": 0}
    return {"semana": etiqueta_semana(n), "cuota_acumulada": e["cuota"], "pagado_confirmado": e["pagado"],
            "pendiente_por_confirmar": e["pendiente"], "falta": max(0.0, e["cuota"] - e["pagado"]),
            "saldo_total_que_debe": round(saldo_chofer(chofer_id), 2)}


def _herramientas(rol: str) -> list:
    return [{k: v for k, v in h.items() if not (k == "parameters" and not v["properties"])}
            for h in _herramientas_base(rol)]


def _herramientas_base(rol: str) -> list:
    S = lambda **p: {"type": "OBJECT", "properties": p}
    txt = lambda d: {"type": "STRING", "description": d}
    num = lambda d: {"type": "NUMBER", "description": d}
    comunes = [
        {"name": "ir_a_seccion", "description": "Lleva al usuario a una sección de la app.",
         "parameters": S(seccion=txt("Nombre de la sección, por ejemplo: pagos, documentos, fallas, resumen, camionetas"))},
    ]
    if rol == "chofer":
        return comunes + [
            {"name": "mi_informacion", "description": "Datos del chofer: su camioneta, cuota por día, días de descanso, "
             "avisos de aceite/verificación, estado de la semana y qué documentos tiene cargados.", "parameters": S()},
            {"name": "registrar_pago", "description": "Registra un pago en efectivo del chofer (queda por confirmar por el administrador).",
             "parameters": S(monto=num("Cantidad en pesos"))},
            {"name": "reportar_falla", "description": "Reporta una falla de la camioneta del chofer.",
             "parameters": S(descripcion=txt("Qué le pasa a la camioneta"))},
        ]
    return comunes + [
        {"name": "resumen_flotilla", "description": "Resumen de todas las camionetas: chofer, lo que debe cada uno, "
         "avisos, pagos por aprobar y fallas abiertas.", "parameters": S()},
        {"name": "estado_chofer", "description": "Cuánto lleva, pagó y debe un chofer esta semana.",
         "parameters": S(chofer=txt("Nombre del chofer"))},
        {"name": "pagos_por_aprobar", "description": "Lista los pagos que registraron los choferes y esperan aprobación.",
         "parameters": S()},
        {"name": "registrar_pago", "description": "Registra un pago en efectivo que entregó un chofer (queda aprobado).",
         "parameters": S(chofer=txt("Nombre del chofer"), monto=num("Cantidad en pesos"))},
        {"name": "aprobar_pagos", "description": "Aprueba los pagos pendientes de un chofer, o de todos si no se indica chofer.",
         "parameters": S(chofer=txt("Nombre del chofer (opcional)"))},
        {"name": "registrar_cambio_aceite", "description": "Marca que hoy se le hizo el cambio de aceite a una camioneta.",
         "parameters": S(camioneta=txt("Nombre o placas de la camioneta"))},
        {"name": "reportar_falla", "description": "Registra una falla de una camioneta.",
         "parameters": S(camioneta=txt("Nombre o placas"), descripcion=txt("Qué le pasa"))},
        {"name": "listar_usuarios", "description": "Lista todos los usuarios (choferes y administradores) con su usuario "
         "de acceso, tipo, si está activo y su camioneta.", "parameters": S()},
        {"name": "info_camioneta", "description": "Todo sobre una camioneta: chofer, cuota por día, días de descanso, "
         "próximo aceite y verificación, documentos cargados.", "parameters": S(camioneta=txt("Nombre o placas"))},
        {"name": "estado_semana", "description": "Tabla de una semana: por chofer cuota, pagado y falta. "
         "Sin número = semana actual.", "parameters": S(semana=num("Número de semana (opcional)"))},
        {"name": "historial_pagos", "description": "Últimos pagos registrados, opcionalmente de un chofer.",
         "parameters": S(chofer=txt("Nombre del chofer (opcional)"))},
        {"name": "cambiar_contrasena", "description": "Cambia la contraseña de un usuario. La app genera una nueva "
         "contraseña sencilla y se la muestra solo al administrador.", "parameters": S(usuario=txt("Nombre o usuario"))},
        {"name": "crear_usuario", "description": "Crea un usuario nuevo con contraseña generada por la app.",
         "parameters": S(nombre=txt("Nombre completo"), tipo=txt("chofer o administrador"))},
        {"name": "activar_usuario", "description": "Quita o devuelve el acceso a un usuario.",
         "parameters": S(usuario=txt("Nombre o usuario"), activo={"type": "BOOLEAN", "description": "true = dar acceso, false = quitar acceso"})},
        {"name": "asignar_chofer", "description": "Asigna un chofer a una camioneta (o la deja sin chofer con 'ninguno').",
         "parameters": S(camioneta=txt("Nombre o placas"), chofer=txt("Nombre del chofer o 'ninguno'"))},
        {"name": "cambiar_cuota", "description": "Cambia la cuota por día de una camioneta.",
         "parameters": S(camioneta=txt("Nombre o placas"), monto=num("Cuota por día en pesos"))},
        {"name": "cambiar_descansos", "description": "Cambia los días de la semana que descansa una camioneta.",
         "parameters": S(camioneta=txt("Nombre o placas"),
                         dias={"type": "ARRAY", "items": {"type": "STRING"}, "description": "Ej. ['domingo','jueves']"})},
    ]


ACCIONES_CON_CONFIRMACION = {"registrar_pago", "aprobar_pagos", "registrar_cambio_aceite", "reportar_falla",
                             "cambiar_contrasena", "crear_usuario", "activar_usuario", "asignar_chofer",
                             "cambiar_cuota", "cambiar_descansos"}


def _buscar_usuario(nombre: str):
    n = norm_usuario(nombre or "")
    cands = [u for u in usuarios() if n and (n in norm_usuario(u["nombre"]) or n == norm_usuario(u["usuario"]))]
    if not cands:
        return None, f"No encontré al usuario '{nombre}'."
    exactos = [u for u in cands if n == norm_usuario(u["usuario"])]
    if len(exactos) == 1:
        return exactos[0], None
    if len(cands) > 1:
        return None, "Hay varios usuarios que coinciden: " + ", ".join(f"{u['nombre']} ({u['usuario']})" for u in cands)
    return cands[0], None


def _contrasena_nueva() -> str:
    import secrets
    palabras = ["casa", "perro", "mesa", "llave", "arbol", "playa", "fresa", "gato", "nube", "lago", "flor", "tigre"]
    return secrets.choice(palabras) + str(secrets.randbelow(9000) + 1000)


def _ejecutar_lectura(user, nombre, args) -> dict:
    if nombre == "ir_a_seccion":
        destino = norm_usuario(args.get("seccion", ""))
        for op in st.session_state.get("opciones_menu", []):
            if destino and destino in norm_usuario(op):
                st.session_state.ir_a_pendiente = op
                return {"ok": True, "mensaje": f"Abriendo {op}"}
        return {"ok": False, "error": "No existe esa sección."}
    if nombre == "mi_informacion":
        cam = rows(q("camionetas").select("*").eq("chofer_id", user["id"]).execute())
        lic = rows(q("usuarios").select("licencia_path").eq("id", user["id"]).execute())
        info = {"nombre": user["nombre"], "estado_semana": _estado_semana(user["id"]),
                "licencia_cargada": bool(lic and lic[0].get("licencia_path"))}
        if cam:
            c = cam[0]
            info.update({"camioneta": c["nombre"], "placas": c.get("placas"), "cuota_por_dia": c.get("cuota_diaria"),
                         "dias_descanso": [DIAS[d] for d in sorted(descansos_de(c["id"]))],
                         "avisos": alertas_camioneta(c), "poliza_cargada": bool(c.get("poliza_path")),
                         "tarjeta_circulacion_cargada": bool(c.get("tarjeta_path"))})
        else:
            info["camioneta"] = None
        return info
    if nombre == "resumen_flotilla":
        chof = {u["id"]: u["nombre"] for u in usuarios("chofer")}
        return {"semana": etiqueta_semana(semana_actual()),
                "camionetas": [{"camioneta": c["nombre"], "placas": c.get("placas"),
                                "chofer": chof.get(c.get("chofer_id")), "cuota_por_dia": c.get("cuota_diaria"),
                                "debe": round(saldo_chofer(c["chofer_id"]), 2) if c.get("chofer_id") else None,
                                "avisos": alertas_camioneta(c)} for c in camionetas()],
                "pagos_por_aprobar": len(rows(q("pagos").select("id").eq("estado", "pendiente").execute())),
                "fallas_abiertas": [f["descripcion"] for f in rows(q("fallas").select("descripcion").eq("estado", "abierta").execute())]}
    if nombre == "estado_chofer":
        u, err = _buscar_chofer(args.get("chofer"))
        return {"error": err} if err else {"chofer": u["nombre"], **_estado_semana(u["id"])}
    if user["rol"] != "admin":
        return {"error": "Acción no disponible."}
    if nombre == "listar_usuarios":
        cam_de = {c["chofer_id"]: c["nombre"] for c in camionetas() if c.get("chofer_id")}
        return {"usuarios": [{"nombre": u["nombre"], "usuario_de_acceso": u["usuario"],
                              "tipo": "administrador" if u["rol"] == "admin" else "chofer", "activo": u["activo"],
                              "camioneta": cam_de.get(u["id"])} for u in usuarios()]}
    if nombre == "info_camioneta":
        c, err = _buscar_camioneta(args.get("camioneta"))
        if err:
            return {"error": err}
        chof = {u["id"]: u["nombre"] for u in usuarios()}
        prox_aceite = (mas_un_mes(date.fromisoformat(c["fecha_ultimo_aceite"])).isoformat()
                       if c.get("fecha_ultimo_aceite") else None)
        return {"camioneta": c["nombre"], "placas": c.get("placas"), "chofer": chof.get(c.get("chofer_id")),
                "cuota_por_dia": c.get("cuota_diaria"), "dias_descanso": [DIAS[d] for d in sorted(descansos_de(c["id"]))],
                "ultimo_aceite": c.get("fecha_ultimo_aceite"), "proximo_aceite": prox_aceite,
                "proxima_verificacion": c.get("proxima_verificacion"), "avisos": alertas_camioneta(c),
                "poliza_cargada": bool(c.get("poliza_path")), "tarjeta_cargada": bool(c.get("tarjeta_path"))}
    if nombre == "estado_semana":
        n = semana_actual()
        if args.get("semana"):  # el usuario dice el número del año (ej. 50); se busca el tramo más reciente con ese número
            n = next((k for k in range(semana_actual(), 0, -1) if numero_visible(k) == int(args["semana"])), n)
        lunes = inicio_semana(n).isoformat()
        chof = {u["id"]: u["nombre"] for u in usuarios()}
        tabla = {}
        for c in rows(q("cargos").select("chofer_id,monto").eq("semana", lunes).execute()):
            tabla.setdefault(c["chofer_id"], [0.0, 0.0])[0] += float(c["monto"])
        for p in rows(q("pagos").select("chofer_id,monto").eq("semana", lunes).eq("estado", "aprobado").execute()):
            tabla.setdefault(p["chofer_id"], [0.0, 0.0])[1] += float(p["monto"])
        return {"semana": etiqueta_semana(n), "choferes": [
            {"chofer": chof.get(k), "cuota": v[0], "pagado": v[1], "falta": max(0.0, v[0] - v[1])} for k, v in tabla.items()]}
    if nombre == "historial_pagos":
        qq = q("pagos").select("*").order("creado", desc=True).limit(40)
        if args.get("chofer"):
            u, err = _buscar_chofer(args["chofer"])
            if err:
                return {"error": err}
            qq = qq.eq("chofer_id", u["id"])
        chof = {u["id"]: u["nombre"] for u in usuarios()}
        return {"pagos": [{"chofer": chof.get(p["chofer_id"]), "monto": p["monto"], "fecha": p["fecha"],
                           "semana": semana_num(date.fromisoformat(p["semana"] or p["fecha"])), "estado": p["estado"]}
                          for p in rows(qq.execute())]}
    if nombre == "pagos_por_aprobar":
        chof = {u["id"]: u["nombre"] for u in usuarios("chofer")}
        return {"pagos": [{"chofer": chof.get(p["chofer_id"]), "monto": p["monto"], "fecha": p["fecha"]}
                          for p in rows(q("pagos").select("*").eq("estado", "pendiente").execute())]}
    return {"error": "Acción no disponible."}


def _preparar_accion(user, nombre, args) -> dict:
    """Valida y deja la acción esperando que el usuario toque Confirmar."""
    es_admin = user["rol"] == "admin"
    acc = {"nombre": nombre}
    if nombre == "registrar_pago":
        monto = float(args.get("monto") or 0)
        if monto <= 0:
            return {"error": "Falta la cantidad del pago."}
        if es_admin:
            u, err = _buscar_chofer(args.get("chofer"))
            if err:
                return {"error": err}
            acc.update(chofer_id=u["id"], monto=monto, texto=f"Registrar pago de {money(monto)} de {u['nombre']} (aprobado)")
        else:
            acc.update(chofer_id=user["id"], monto=monto, texto=f"Registrar tu pago de {money(monto)} de hoy")
    elif nombre == "aprobar_pagos":
        if not es_admin:
            return {"error": "Solo el administrador puede aprobar pagos."}
        cid, quien = None, "todos los choferes"
        if args.get("chofer"):
            u, err = _buscar_chofer(args["chofer"])
            if err:
                return {"error": err}
            cid, quien = u["id"], u["nombre"]
        qq = q("pagos").select("id,monto").eq("estado", "pendiente")
        if cid:
            qq = qq.eq("chofer_id", cid)
        pend = rows(qq.execute())
        if not pend:
            return {"error": "No hay pagos pendientes."}
        acc.update(ids=[p["id"] for p in pend],
                   texto=f"Aprobar {len(pend)} pago(s) de {quien} por {money(sum(float(p['monto']) for p in pend))}")
    elif nombre == "registrar_cambio_aceite":
        if not es_admin:
            return {"error": "Solo el administrador puede hacer esto."}
        c, err = _buscar_camioneta(args.get("camioneta"))
        if err:
            return {"error": err}
        acc.update(cam_id=c["id"], texto=f"Registrar cambio de aceite de hoy a {c['nombre']}")
    elif nombre == "reportar_falla":
        desc = (args.get("descripcion") or "").strip()
        if not desc:
            return {"error": "Falta describir la falla."}
        if es_admin:
            c, err = _buscar_camioneta(args.get("camioneta"))
            if err:
                return {"error": err}
            cam_id, chofer_id, nom = c["id"], c.get("chofer_id"), c["nombre"]
        else:
            cam = rows(q("camionetas").select("id,nombre").eq("chofer_id", user["id"]).execute())
            if not cam:
                return {"error": "No tienes camioneta asignada."}
            cam_id, chofer_id, nom = cam[0]["id"], user["id"], cam[0]["nombre"]
        acc.update(cam_id=cam_id, chofer_id=chofer_id, descripcion=desc, texto=f"Reportar falla de {nom}: {desc}")
    elif not es_admin:
        return {"error": "Eso solo lo puede hacer un administrador."}
    elif nombre == "cambiar_contrasena":
        u, err = _buscar_usuario(args.get("usuario"))
        if err:
            return {"error": err}
        acc.update(uid=u["id"], quien=u["nombre"], usuario=u["usuario"],
                   texto=f"Cambiar la contraseña de {u['nombre']} ({u['usuario']}) por una nueva")
    elif nombre == "crear_usuario":
        nom = (args.get("nombre") or "").strip()
        if not nom:
            return {"error": "Falta el nombre completo."}
        rol = "admin" if "admin" in norm_usuario(args.get("tipo") or "") else "chofer"
        base = norm_usuario(nom.split()[0])
        existentes = {norm_usuario(u["usuario"]) for u in usuarios()}
        usuario, k = base, 2
        while usuario in existentes:
            usuario, k = f"{base}{k}", k + 1
        acc.update(nombre_nuevo=nom, rol=rol, usuario=usuario,
                   texto=f"Crear {('administrador' if rol == 'admin' else 'chofer')} {nom} con usuario «{usuario}»")
    elif nombre == "activar_usuario":
        u, err = _buscar_usuario(args.get("usuario"))
        if err:
            return {"error": err}
        if u["id"] == user["id"]:
            return {"error": "No puedes quitarte el acceso a ti mismo."}
        activo = bool(args.get("activo"))
        acc.update(uid=u["id"], activo=activo,
                   texto=f"{'Dar' if activo else 'Quitar'} acceso a {u['nombre']}")
    elif nombre == "asignar_chofer":
        c, err = _buscar_camioneta(args.get("camioneta"))
        if err:
            return {"error": err}
        if norm_usuario(args.get("chofer") or "") in ("", "ninguno", "nadie", "sinchofer"):
            acc.update(cam_id=c["id"], chofer_id=None, texto=f"Dejar {c['nombre']} sin chofer")
        else:
            u, err = _buscar_chofer(args.get("chofer"))
            if err:
                return {"error": err}
            acc.update(cam_id=c["id"], chofer_id=u["id"], texto=f"Asignar {c['nombre']} a {u['nombre']}")
    elif nombre == "cambiar_cuota":
        c, err = _buscar_camioneta(args.get("camioneta"))
        if err:
            return {"error": err}
        monto = float(args.get("monto") or 0)
        if monto <= 0:
            return {"error": "Falta la cuota por día."}
        acc.update(cam_id=c["id"], monto=monto, texto=f"Cambiar la cuota de {c['nombre']} a {money(monto)} por día")
    elif nombre == "cambiar_descansos":
        c, err = _buscar_camioneta(args.get("camioneta"))
        if err:
            return {"error": err}
        nums = sorted({i for d in (args.get("dias") or []) for i, nd in enumerate(DIAS)
                       if norm_usuario(nd) == norm_usuario(d)})
        if not nums:
            return {"error": "No entendí los días de descanso."}
        acc.update(cam_id=c["id"], dias=nums,
                   texto=f"Poner de descanso a {c['nombre']}: " + ", ".join(DIAS[d] for d in nums))
    st.session_state.accion_ia = acc
    return {"ok": True, "estado": "Esperando que el usuario toque Confirmar en pantalla.", "accion": acc["texto"]}


def _confirmar_accion(user, acc):
    hoy = ahora().date()
    if acc["nombre"] == "registrar_pago":
        cam = next((c for c in camionetas() if c.get("chofer_id") == acc["chofer_id"]), None)
        q("pagos").insert({"chofer_id": acc["chofer_id"], "camioneta_id": cam["id"] if cam else None,
                           "monto": acc["monto"], "fecha": hoy.isoformat(),
                           "semana": inicio_semana(semana_num(hoy)).isoformat(),
                           **({"estado": "aprobado"} if user["rol"] == "admin" else {})}).execute()
    elif acc["nombre"] == "aprobar_pagos":
        for pid in acc["ids"]:
            q("pagos").update({"estado": "aprobado"}).eq("id", pid).execute()
    elif acc["nombre"] == "registrar_cambio_aceite":
        q("camionetas").update({"fecha_ultimo_aceite": hoy.isoformat()}).eq("id", acc["cam_id"]).execute()
    elif acc["nombre"] == "reportar_falla":
        q("fallas").insert({"camioneta_id": acc["cam_id"], "chofer_id": acc.get("chofer_id"),
                            "descripcion": acc["descripcion"]}).execute()
    elif acc["nombre"] == "cambiar_contrasena":
        pw = _contrasena_nueva()
        q("usuarios").update({"password_hash": hash_pw(pw), "intentos_fallidos": 0, "bloqueado_hasta": None}) \
            .eq("id", acc["uid"]).execute()
        return f"🔑 Nueva contraseña de {acc['quien']}: usuario «{acc['usuario']}» · contraseña **{pw}**"
    elif acc["nombre"] == "crear_usuario":
        pw = _contrasena_nueva()
        q("usuarios").insert({"nombre": acc["nombre_nuevo"], "usuario": acc["usuario"],
                              "password_hash": hash_pw(pw), "rol": acc["rol"]}).execute()
        return f"🔑 Usuario «{acc['usuario']}» · contraseña **{pw}**"
    elif acc["nombre"] == "activar_usuario":
        q("usuarios").update({"activo": acc["activo"]}).eq("id", acc["uid"]).execute()
    elif acc["nombre"] == "asignar_chofer":
        q("camionetas").update({"chofer_id": acc["chofer_id"],
                                "asignado_desde": max(hoy, INICIO).isoformat()}).eq("id", acc["cam_id"]).execute()
        st.session_state.pop("cargos_al", None)
    elif acc["nombre"] == "cambiar_cuota":
        q("camionetas").update({"cuota_diaria": acc["monto"]}).eq("id", acc["cam_id"]).execute()
    elif acc["nombre"] == "cambiar_descansos":
        q("camionetas").update({"dias_descanso": ",".join(str(d) for d in acc["dias"])}).eq("id", acc["cam_id"]).execute()
        for c in rows(q("cargos").select("id,fecha").eq("camioneta_id", acc["cam_id"]).execute()):
            if c.get("fecha") and date.fromisoformat(c["fecha"]).weekday() in acc["dias"]:
                q("cargos").delete().eq("id", c["id"]).execute()
        st.session_state.pop("cargos_al", None)
    return None


def _instrucciones(user) -> str:
    es_admin = user["rol"] == "admin"
    base = f"""Eres el asistente inteligente de la app "Camionetas", que administra una flotilla de camionetas en México.
Hoy es {DIAS[ahora().weekday()]} {ahora():%d/%m/%Y %H:%M} (hora de México), {etiqueta_semana(semana_actual())}.
Hablas con {user['nombre']}, que es {'ADMINISTRADOR' if es_admin else 'CHOFER'}.

Cómo responder:
- Español mexicano, claro y amable. Respuestas cortas para preguntas simples; para preguntas complejas, razona paso a paso,
  consulta varias herramientas si hace falta y da una respuesta ordenada (listas o tablas en markdown).
- NUNCA inventes datos: usa siempre las herramientas. Montos en pesos con formato $1,234.00.
- Si algo es ambiguo o falta un dato (monto, chofer, camioneta), pregunta antes de actuar.
- Para cualquier cambio usa la herramienta correspondiente: la app mostrará un botón "Confirmar"; dile al usuario que lo confirme.
- Nunca pidas ni repitas contraseñas en el chat.

Reglas del negocio:
- Cada camioneta paga una cuota POR DÍA trabajado; sus días de descanso (por defecto domingo) no se cobran.
- Las cuotas se cargan solas cada día. La semana va de lunes a domingo; las semanas se numeran por año (la Semana 1 empieza el 1 de enero, aunque sea corta; la Semana 2 el primer lunes). El sistema arrancó el lunes {INICIO:%d/%m/%Y}.
- Cada domingo cierra la semana: el saldo a favor se reinicia y lo que se quedó debiendo se acumula.
- Los pagos que registra un chofer quedan "pendientes" hasta que un administrador los aprueba; los que registra un administrador quedan aprobados.
- El cambio de aceite toca un mes después del último; la verificación tiene su fecha propia.
- Documentos: póliza y tarjeta de circulación son por camioneta (las sube el administrador); la licencia es del chofer.
"""
    if es_admin:
        base += """
Eres el asistente de un ADMINISTRADOR: tienes acceso a toda la flotilla y puedes ayudarle a administrar la página:
consultar quién debe y cuánto, revisar semanas, historial de pagos, usuarios y camionetas; registrar y aprobar pagos;
crear usuarios, cambiar contraseñas (la app genera una nueva y solo se la muestra al administrador), dar o quitar acceso;
asignar choferes, cambiar cuotas y días de descanso; registrar cambio de aceite y fallas.
Sé proactivo: si ves adeudos, pagos por aprobar, documentos faltantes o avisos vencidos, menciónalos y sugiere qué hacer.
Guía de secciones: Resumen (vista general), Camionetas (datos de cada unidad), Pagos (cobrar y aprobar), Cuotas (tabla
por semana), Documentos (subir póliza/tarjeta/licencia), Descansos (día de descanso por camioneta), Fallas, Usuarios.
"""
    else:
        base += """
Eres el asistente de un CHOFER: solo puedes ver y hacer cosas de SU cuenta y SU camioneta. Si pregunta por otros
choferes, por la administración o pide cambiar contraseñas, cuotas o asignaciones, explícale con amabilidad que eso
lo hace el administrador. Puedes: decirle cuánto debe y su estado de la semana, sus días de descanso, avisos de aceite y
verificación, registrar un pago (queda por aprobar) y reportar fallas. Si pregunta qué hacer en un accidente, dile que
abra su póliza en Documentos y llame a la aseguradora; si hay heridos, que llame al 911.
Secciones del chofer: Mi camioneta, Mis pagos (calendario y pago rápido), Documentos, Reportar falla.
"""
    return base


def _clave_ia():
    try:
        return st.secrets.get("GEMINI_API_KEY")
    except Exception:
        return None


@st.cache_resource(show_spinner=False)
def _cliente_ia(clave: str):
    from google import genai
    from google.genai import types
    # se crea una sola vez; cada llamada se corta a los 20 s para no quedarse "pensando"
    return genai.Client(api_key=clave, http_options=types.HttpOptions(timeout=20000))


def _contexto_rapido(user) -> str:
    """Datos que casi siempre se necesitan, ya incluidos para ahorrar idas y vueltas a la IA."""
    import json
    try:
        datos = (_ejecutar_lectura(user, "resumen_flotilla", {}) if user["rol"] == "admin"
                 else _ejecutar_lectura(user, "mi_informacion", {}))
        return "\nDatos actuales (úsalos directamente si bastan para responder):\n" + json.dumps(datos, ensure_ascii=False, default=str)
    except Exception:
        return ""


def _responder(user, pregunta: str):
    """Manda la pregunta a Gemini (con herramientas) y guarda la respuesta en el historial."""
    from google.genai import types
    hist = st.session_state.setdefault("chat_ia", [])
    hist.append({"rol": "user", "texto": pregunta})
    client = _cliente_ia(_clave_ia())
    comun = dict(system_instruction=_instrucciones(user) + _contexto_rapido(user),
                 tools=[types.Tool(function_declarations=_herramientas(user["rol"]))],
                 automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                 temperature=0.3, max_output_tokens=1200)
    configs = []
    try:  # sin "pensar" de más: responde mucho más rápido
        configs.append(types.GenerateContentConfig(**comun, thinking_config=types.ThinkingConfig(thinking_budget=0)))
    except Exception:
        pass
    configs.append(types.GenerateContentConfig(**comun))
    contents = [types.Content(role="user" if m["rol"] == "user" else "model",
                              parts=[types.Part.from_text(text=m["texto"])]) for m in hist[-12:] if not m.get("local")]
    respuesta = "Perdón, no pude responder. Intenta de nuevo en un momento."
    preferido = st.session_state.get("ia_combo")  # recuerda el modelo/config que funcionó

    import time
    limite = time.time() + 45  # tiempo máximo total para responder
    errores = []

    def llamar():
        combos = [(m, i) for m in _modelos() for i in range(len(configs))]
        if preferido in combos:
            combos.remove(preferido)
            combos.insert(0, preferido)
        for m, i in combos:
            if time.time() > limite:
                errores.append("se tardó demasiado")
                return None
            try:
                r = client.models.generate_content(model=m, contents=contents, config=configs[i])
                st.session_state.ia_combo = (m, i)
                return r
            except Exception as e:
                txt = str(e)
                errores.append(f"{m}: {txt[:160]}")
                if "API_KEY" in txt.upper() or "PERMISSION" in txt.upper():
                    return None  # llave mala: no tiene caso seguir intentando
        return None

    try:
        for _ in range(6):
            resp = llamar()
            if resp is None:
                break
            llamadas = resp.function_calls or []
            if not llamadas:
                respuesta = resp.text or respuesta
                break
            contents.append(resp.candidates[0].content)
            partes = []
            for fc in llamadas:
                args = dict(fc.args or {})
                try:
                    res = (_preparar_accion(user, fc.name, args) if fc.name in ACCIONES_CON_CONFIRMACION
                           else _ejecutar_lectura(user, fc.name, args))
                except Exception:
                    res = {"error": "No se pudo consultar."}
                partes.append(types.Part.from_function_response(name=fc.name, response={"resultado": res}))
            contents.append(types.Content(role="user", parts=partes))
    except Exception as e:
        errores.append(str(e)[:160])
    if respuesta.startswith("Perdón") and errores:
        ultimo = errores[-1].upper()
        if "API_KEY" in ultimo or "PERMISSION" in ultimo:
            respuesta = "⚠️ La llave de Gemini no es válida. Revisa GEMINI_API_KEY en los Secrets de Streamlit."
        elif "429" in ultimo or "RESOURCE_EXHAUSTED" in ultimo or "QUOTA" in ultimo:
            respuesta = "⏳ Se alcanzó el límite gratis de Gemini por ahora. Intenta en un minuto."
        elif "TARDÓ" in ultimo or "TIMEOUT" in ultimo or "DEADLINE" in ultimo:
            respuesta = "⌛ Google tardó demasiado en responder. Intenta de nuevo."
        if user["rol"] == "admin":
            respuesta += "\n\n_Detalle técnico: " + errores[-1].replace("_", " ").replace("*", " ") + "_"
    hist.append({"rol": "model", "texto": respuesta})


def _mensajes(hist, ultimos=None):
    for m in (hist[-ultimos:] if ultimos else hist):
        with st.chat_message("user" if m["rol"] == "user" else "assistant", avatar="👤" if m["rol"] == "user" else "🤖"):
            st.markdown(m["texto"])


def _confirmacion(user, key):
    acc = st.session_state.get("accion_ia")
    if not acc:
        return
    hist = st.session_state.setdefault("chat_ia", [])
    with st.container(border=True):
        st.markdown(f"**¿Confirmas?** {acc['texto']}")
        c1, c2 = st.columns(2)
        if c1.button("✅ Confirmar", type="primary", use_container_width=True, key=f"ia_ok_{key}"):
            try:
                extra = _confirmar_accion(user, acc)
                hist.append({"rol": "model", "texto": f"✅ Listo: {acc['texto']}."})
                if extra:  # contraseñas: solo se muestran aquí, no se mandan a la IA
                    hist.append({"rol": "model", "texto": extra + "\n\n_Anótala y dásela; no se volverá a mostrar._",
                                 "local": True})
                st.toast("✅ Hecho")
            except Exception:
                hist.append({"rol": "model", "texto": "❌ No se pudo guardar. Intenta de nuevo."})
            st.session_state.accion_ia = None
            st.rerun()
        if c2.button("❌ Cancelar", use_container_width=True, key=f"ia_no_{key}"):
            hist.append({"rol": "model", "texto": "Cancelado, no hice ningún cambio."})
            st.session_state.accion_ia = None
            st.rerun()


def _despues_de_responder():
    destino = st.session_state.pop("ir_a_pendiente", None)
    if destino:
        ir(destino)
    st.rerun()


def _ejemplos(user):
    return ("“¿Quién me debe esta semana?”, “Mauricio me dio 700”, “Aprueba los pagos pendientes”"
            if user["rol"] == "admin" else "“¿Cuánto debo?”, “Registra que pagué 500”, “La camioneta hace un ruido raro”")


def pagina_asistente(user=None):
    user = user or st.session_state.user
    st.header("🤖 Asistente")
    if not _clave_ia():
        st.warning("El asistente aún no está activado.")
        if user["rol"] == "admin":
            st.caption("Agrega GEMINI_API_KEY en los Secrets de Streamlit para activarlo.")
        return
    hist = st.session_state.setdefault("chat_ia", [])
    if not hist:
        st.caption(f"Pregúntame o pídeme algo. Por ejemplo: {_ejemplos(user)}")
    _mensajes(hist)
    _confirmacion(user, "pag")
    pregunta = st.chat_input("Escribe aquí...")
    if hist and st.button("🧹 Nueva conversación", key="ia_reset"):
        st.session_state.chat_ia, st.session_state.accion_ia = [], None
        st.rerun()
    if pregunta:
        with st.spinner("Pensando..."):
            _responder(user, pregunta)
        _despues_de_responder()


def burbuja_asistente(user):
    """Botón flotante redondo 🤖 que abre el chat desde cualquier sección."""
    if not _clave_ia() or st.session_state.get("pagina") == "🤖 Asistente":
        return
    hist = st.session_state.setdefault("chat_ia", [])
    with st.container(key="burbuja"):
        with st.popover("🤖", use_container_width=False):
            st.markdown("**🤖 Asistente**")
            if not hist:
                st.caption(f"Pregúntame o pídeme algo. Por ejemplo: {_ejemplos(user)}")
            _mensajes(hist, ultimos=8)
            _confirmacion(user, "bur")
            with st.form("form_burbuja", clear_on_submit=True, border=False):
                c1, c2 = st.columns([5, 1], vertical_alignment="bottom")
                texto = c1.text_input("Mensaje", placeholder="Escribe aquí...", label_visibility="collapsed")
                enviar = c2.form_submit_button("➤", type="primary", use_container_width=True)
            if enviar and texto.strip():
                with st.spinner("Pensando..."):
                    _responder(user, texto.strip())
                _despues_de_responder()
            if hist and st.button("🧹 Nueva conversación", key="ia_reset_bur", use_container_width=True):
                st.session_state.chat_ia, st.session_state.accion_ia = [], None
                st.rerun()


# ---------------------------------------------------------------- aguinaldo (solo diciembre y enero)
def temporada_aguinaldo(d: date = None):
    """Año de la temporada (dic de ese año + ene del siguiente) o None fuera de temporada."""
    d = d or ahora().date()
    if d.month == 12:
        return d.year
    if d.month == 1:
        return d.year - 1
    return None


def _aguinaldo(chofer_id, anio):
    r = rows(q("aguinaldos").select("*").eq("chofer_id", chofer_id).eq("anio", anio).execute())
    return r[0] if r else None


def semanas_elegidas(reg) -> list:
    return [date.fromisoformat(x) for x in (reg.get("elegidas") or "").split(",") if x]


def dias_aguinaldo(chofer_id) -> set:
    """Días que no se cobran por ser semanas de aguinaldo elegidas (de cualquier temporada)."""
    def calc():
        out = {}
        try:
            for r in rows(q("aguinaldos").select("chofer_id,elegidas").execute()):
                for ini in semanas_elegidas(r):
                    d = ini
                    while d <= fin_tramo(ini):
                        out.setdefault(r["chofer_id"], set()).add(d)
                        d += timedelta(days=1)
        except Exception:
            pass
        return out
    return _cache("aguinaldos", calc).get(chofer_id, set())


def semanas_de_temporada(anio, desde: date) -> list:
    """Tramos de semana de diciembre del año y enero del siguiente que aún no terminan."""
    out, d = [], max(date(anio, 12, 1), INICIO)
    while d <= date(anio + 1, 1, 31):
        ini = inicio_tramo(d)
        if fin_tramo(ini) >= desde and ini not in out and ini >= INICIO:
            out.append(ini)
        d = fin_tramo(ini) + timedelta(days=1)
    return out


def admin_aguinaldo():
    anio = temporada_aguinaldo()
    st.header("🎁 Aguinaldo")
    if anio is None:
        st.info("El aguinaldo solo se configura en diciembre y enero.")
        return
    st.caption(f"Temporada {anio}-{anio + 1}. Decide cuántas semanas sin entregar cuenta le tocan a cada chofer; "
               "él elegirá cuáles en su perfil.")
    for u in [u for u in usuarios("chofer") if u["activo"]]:
        reg = _aguinaldo(u["id"], anio)
        actual = int(reg["semanas"]) if reg else 0
        elegidas = semanas_elegidas(reg) if reg else []
        with st.container(border=True):
            c1, c2 = st.columns([2, 3], vertical_alignment="center")
            c1.markdown(f"**👤 {u['nombre']}**")
            nuevo = c2.segmented_control("Semanas", [0, 1, 2], default=actual, key=f"agu_{u['id']}",
                                         format_func=lambda x: "No le toca" if x == 0 else f"{x} semana{'s' if x > 1 else ''}",
                                         label_visibility="collapsed")
            if elegidas:
                st.caption("Eligió: " + ", ".join(etiqueta_semana(semana_num(x)) for x in elegidas))
            if nuevo is not None and nuevo != actual:
                guardar = {"chofer_id": u["id"], "anio": anio, "semanas": nuevo,
                           "elegidas": ",".join(x.isoformat() for x in elegidas[:nuevo])}
                if reg:
                    q("aguinaldos").update(guardar).eq("id", reg["id"]).execute()
                else:
                    q("aguinaldos").insert(guardar).execute()
                st.toast(f"✅ Aguinaldo de {u['nombre']}: {nuevo} semana(s)")
                st.session_state.pop("cargos_al", None)
                st.rerun()
            if elegidas and st.button("↩️ Quitarle las semanas elegidas", key=f"agu_reset_{u['id']}"):
                q("aguinaldos").update({"elegidas": ""}).eq("id", reg["id"]).execute()
                st.session_state.pop("cargos_al", None)
                st.rerun()


def chofer_aguinaldo(user):
    anio = temporada_aguinaldo()
    st.header("🎁 Mi aguinaldo")
    reg = _aguinaldo(user["id"], anio) if anio else None
    if not reg or int(reg["semanas"]) == 0:
        st.info("Por ahora no tienes semanas de aguinaldo asignadas.")
        return
    total = int(reg["semanas"])
    elegidas = semanas_elegidas(reg)
    st.markdown(f"""<div class="pago-ok" style="background:linear-gradient(135deg,#c62828,#2e7d32)"><div class="chk">🎁</div>
<div><b>¡Tienes {total} semana{'s' if total > 1 else ''} de aguinaldo!</b>
Esas semanas no entregas cuenta. {('Ya elegiste ' + str(len(elegidas)) + '.') if elegidas else 'Elige cuál' + ('es' if total > 1 else '') + ' quieres.'}</div></div>""",
                unsafe_allow_html=True)
    for x in elegidas:
        st.success(f"✅ {etiqueta_semana(semana_num(x))}")
    faltan = total - len(elegidas)
    if faltan <= 0:
        st.caption("Si quieres cambiar tus semanas, pídeselo al administrador.")
        return
    hoy = ahora().date()
    opciones = [w for w in semanas_de_temporada(anio, hoy) if w not in elegidas and w >= inicio_tramo(hoy)]
    if not opciones:
        st.warning("Ya no quedan semanas disponibles en esta temporada.")
        return
    st.markdown(f"**¿Qué semana{'s' if faltan > 1 else ''} quieres?** Toca para elegir "
                f"(te falta{'n' if faltan > 1 else ''} {faltan})")
    elegidas_ui = st.session_state.setdefault("agu_ui", [])
    cols = st.columns(3)
    for i, w in enumerate(opciones):
        fin = fin_tramo(w)
        marcada = w.isoformat() in elegidas_ui
        corta = (fin - w).days < 6
        texto = (f"{'✅' if marcada else '🎁'} {nombre_semana(semana_num(w))}\n\n"
                 f"{w.day} {MESES[w.month - 1][:3].lower()} – {fin.day} {MESES[fin.month - 1][:3].lower()}"
                 + ("\n\n(semana corta)" if corta else ""))
        with cols[i % 3].container(key=f"agu-{w.isoformat()}{'-sel' if marcada else ''}"):
            if st.button(texto, key=f"agu_b_{w.isoformat()}", use_container_width=True):
                if marcada:
                    elegidas_ui.remove(w.isoformat())
                elif len(elegidas_ui) < faltan:
                    elegidas_ui.append(w.isoformat())
                else:
                    st.toast(f"Solo puedes elegir {faltan}.")
                st.rerun()
    sel = [date.fromisoformat(x) for x in elegidas_ui if date.fromisoformat(x) in opciones]
    if len(sel) > faltan:
        st.warning(f"Solo puedes elegir {faltan}.")
    elif sel and st.button(f"✅ Confirmar {len(sel)} semana{'s' if len(sel) > 1 else ''}", type="primary",
                           use_container_width=True):
        nuevas = elegidas + sorted(sel)
        q("aguinaldos").update({"elegidas": ",".join(x.isoformat() for x in nuevas)}).eq("id", reg["id"]).execute()
        for w in sel:  # si ya se había cobrado algún día de esa semana, se quita
            q("cargos").delete().eq("chofer_id", user["id"]).gte("fecha", w.isoformat()) \
                .lte("fecha", fin_tramo(w).isoformat()).execute()
        st.session_state.agu_ui = []
        st.balloons()
        st.toast("🎁 ¡Listo! Disfruta tu aguinaldo")
        st.rerun()


# ---------------------------------------------------------------- decoraciones por temporada
FIESTAS = {
    "navidad":       {"msg": "🎄 ¡Felices fiestas!", "caen": ["❄️", "❅", "❆"], "colores": ["#c62828", "#2e7d32", "#f9a825"], "papel": False},
    "anonuevo":      {"msg": "🎆 ¡Feliz Año Nuevo!", "caen": ["🎉", "✨", "🎊"], "colores": ["#f9a825", "#ffffff", "#ff4d6d"], "papel": False},
    "reyes":         {"msg": "👑 ¡Feliz Día de Reyes! Hoy hay rosca", "caen": ["👑", "✨"], "colores": ["#f9a825", "#6a1b9a", "#c62828"], "papel": False},
    "candelaria":    {"msg": "🫔 Día de la Candelaria: ¿a quién le tocó el muñeco?", "caen": ["🫔"], "colores": ["#f9a825", "#8d6e63", "#2e7d32"], "papel": False},
    "sanvalentin":   {"msg": "💘 ¡Feliz día del amor y la amistad!", "caen": ["💖", "💕", "❤️"], "colores": ["#e91e63", "#ff80ab", "#ffffff"], "papel": False},
    "bandera":       {"msg": "🇲🇽 Día de la Bandera", "caen": ["🇲🇽"], "colores": ["#006847", "#ffffff", "#ce1126"], "papel": True},
    "trabajo":       {"msg": "🛠️ ¡Feliz Día del Trabajo!", "caen": ["🛠️"], "colores": ["#f9a825", "#1565c0", "#ffffff"], "papel": False},
    "nino":          {"msg": "🎈 ¡Feliz Día del Niño!", "caen": ["🎈", "🪁"], "colores": ["#29b6f6", "#ffca28", "#ef5350"], "papel": False},
    "madres":        {"msg": "🌷 ¡Feliz Día de las Madres!", "caen": ["🌷", "🌸", "💐"], "colores": ["#ec407a", "#ffffff", "#ab47bc"], "papel": True},
    "patrio":        {"msg": "🇲🇽 Mes patrio", "caen": [], "colores": ["#006847", "#ffffff", "#ce1126"], "papel": True},
    "independencia": {"msg": "🇲🇽 ¡Viva México! Feliz Día de la Independencia", "caen": ["🇲🇽", "🎉"], "colores": ["#006847", "#ffffff", "#ce1126"], "papel": True},
    "muertos":       {"msg": "💀🌼 Día de Muertos", "caen": ["🌼", "🏵️"], "colores": ["#ff6f00", "#8e24aa", "#e91e63", "#00acc1", "#fdd835"], "papel": True},
    "revolucion":    {"msg": "🎖️ Aniversario de la Revolución Mexicana", "caen": [], "colores": ["#006847", "#ffffff", "#ce1126"], "papel": True},
    "guadalupe":     {"msg": "🌹 Día de la Virgen de Guadalupe", "caen": ["🌹"], "colores": ["#c62828", "#2e7d32", "#f9a825"], "papel": False},
}


def fiesta_de_hoy(d: date):
    m, dd = d.month, d.day
    if (m, dd) in [(12, 31), (1, 1)]:
        return "anonuevo"
    if (m, dd) == (1, 6):
        return "reyes"
    if (m, dd) == (2, 2):
        return "candelaria"
    if (m, dd) == (2, 14):
        return "sanvalentin"
    if (m, dd) == (2, 24):
        return "bandera"
    if (m, dd) == (4, 30):
        return "nino"
    if (m, dd) == (5, 1):
        return "trabajo"
    if (m, dd) == (5, 10):
        return "madres"
    if m == 9 and dd in (15, 16):
        return "independencia"
    if m == 9:
        return "patrio"
    if (m == 10 and dd == 31) or (m == 11 and dd <= 2):
        return "muertos"
    if (m, dd) == (11, 20):
        return "revolucion"
    if (m, dd) == (12, 12):
        return "guadalupe"
    if (m == 12) or (m == 1 and dd <= 5):
        return "navidad"
    return None


def decoraciones():
    """Adornos según la fecha (hora de México). Para probar: agrega ?fiesta=independencia al link.
    Se dibujan directo en la página (no dentro de una sección) para que queden fijos arriba y caigan por toda la pantalla."""
    import json
    if modo_ligero():
        return
    try:
        clave = st.query_params.get("fiesta") or fiesta_de_hoy(ahora().date())
    except Exception:
        clave = fiesta_de_hoy(ahora().date())
    f = FIESTAS.get(clave)
    if f:
        franja = "linear-gradient(90deg," + ",".join(f["colores"]) + ")"
        st.markdown(f'<div class="fiesta-msg" style="background:{franja}">{f["msg"]}</div>', unsafe_allow_html=True)
    luces = clave in ("navidad", "anonuevo", "reyes", "guadalupe")
    cfg = json.dumps({"activo": bool(f), "luces": luces, "papel": bool(f and f["papel"]),
                      "colores": f["colores"] if f else [], "caen": f["caen"] if f else [],
                      "nieve": clave == "navidad"})
    components.html("""
<script>
(function(){
const C=""" + cfg + """;
const P=window.parent, D=P.document;
const viejo=D.getElementById('deco-fiesta'); if(viejo) viejo.remove();
if(P.__decoAnim) P.cancelAnimationFrame(P.__decoAnim);
if(!C.activo) return;
const raiz=D.createElement('div'); raiz.id='deco-fiesta';
const css=D.createElement('style');
css.textContent=`
#deco-fiesta{position:fixed;inset:0;pointer-events:none;z-index:999990}
#deco-fiesta .luces{position:absolute;top:0;left:0;right:0;height:46px}
#deco-fiesta .luces svg{position:absolute;top:0;left:0;width:100%;height:46px}
#deco-fiesta .foco{position:absolute;width:12px;height:18px;border-radius:50% 50% 50% 50%/60% 60% 40% 40%;
  transform:translateX(-50%);animation:prende 1.6s ease-in-out infinite}
#deco-fiesta .foco::before{content:"";position:absolute;top:-5px;left:3px;width:6px;height:6px;background:#3a3a3a;border-radius:2px}
@keyframes prende{0%,100%{opacity:1;filter:brightness(1.25);box-shadow:0 0 10px 4px var(--c),0 0 22px 8px var(--c)}
 50%{opacity:.35;filter:brightness(.6);box-shadow:none}}
#deco-fiesta .papel{position:absolute;top:0;left:0;right:0;height:30px;display:flex;filter:drop-shadow(0 3px 4px rgba(0,0,0,.35))}
#deco-fiesta .papel span{flex:1;margin:0 1px;clip-path:polygon(0 0,100% 0,100% 70%,80% 100%,60% 72%,40% 100%,20% 72%,0 100%);
  transform-origin:top;animation:ondea 3s ease-in-out infinite}
#deco-fiesta .papel span:nth-child(odd){animation-delay:.5s}
@keyframes ondea{0%,100%{transform:rotate(-3deg)}50%{transform:rotate(3deg)}}
#deco-fiesta canvas{position:absolute;top:0;left:0;width:100%;height:130px;
  -webkit-mask-image:linear-gradient(#000 55%,transparent);mask-image:linear-gradient(#000 55%,transparent)}
#deco-fiesta{bottom:auto !important;height:130px}
[data-testid="stMain"] .block-container{padding-top:3rem !important}`;
raiz.appendChild(css);
const W=P.innerWidth, movil=W<700;

if(C.luces){ // series navideñas que prenden y apagan
  const l=D.createElement('div'); l.className='luces';
  const n=Math.max(10,Math.round(W/46)); let path='M0 6';
  for(let i=0;i<n;i++){const x0=i*W/n,x1=(i+1)*W/n; path+=` Q ${(x0+x1)/2} 30 ${x1} 6`;}
  l.innerHTML=`<svg viewBox="0 0 ${W} 46" preserveAspectRatio="none"><path d="${path}" stroke="#1d3b1d" stroke-width="2.2" fill="none"/></svg>`;
  const cols=['#ff3b3b','#ffd23f','#3bd16f','#3ba7ff','#ff6ef2','#ff8c1a'];
  for(let i=0;i<n;i++){const f=D.createElement('div');f.className='foco';
    const c=cols[i%cols.length];f.style.background=c;f.style.setProperty('--c',c);
    f.style.left=((i+.5)*100/n)+'%';f.style.top='22px';f.style.animationDelay=((i%3)*.53)+'s';l.appendChild(f);}
  raiz.appendChild(l);
} else if(C.papel){ // papel picado
  const p=D.createElement('div');p.className='papel';
  for(let i=0;i<(movil?18:40);i++){const s=D.createElement('span');s.style.background=C.colores[i%C.colores.length];p.appendChild(s);}
  raiz.appendChild(p);
}

if(C.nieve||C.caen.length){ // nieve o cosas cayendo
  const cv=D.createElement('canvas');raiz.appendChild(cv);
  const ctx=cv.getContext('2d');
  function tam(){cv.width=P.innerWidth;cv.height=130}tam();P.addEventListener('resize',tam);
  const N=C.nieve?(movil?25:60):(movil?6:14);
  const p=[...Array(N)].map(()=>({x:Math.random()*cv.width,y:Math.random()*cv.height,r:C.nieve?1+Math.random()*2.5:12+Math.random()*8,
    v:C.nieve?.25+Math.random()*.6:.3+Math.random()*.6,o:Math.random()*6.28,e:C.caen[Math.floor(Math.random()*C.caen.length)]}));
  function cuadro(){ctx.clearRect(0,0,cv.width,cv.height);
    for(const q of p){q.y+=q.v;q.o+=.01;q.x+=Math.sin(q.o)*.6;
      if(q.y>cv.height+20){q.y=-20;q.x=Math.random()*cv.width}
      if(C.nieve){ctx.beginPath();ctx.fillStyle='rgba(255,255,255,.85)';ctx.arc(q.x,q.y,q.r,0,6.28);ctx.fill()}
      else{ctx.font=q.r+'px serif';ctx.globalAlpha=.85;ctx.fillText(q.e,q.x,q.y);ctx.globalAlpha=1}}
    P.__decoAnim=P.requestAnimationFrame(cuadro);}
  cuadro();
}
D.body.appendChild(raiz);
})();
</script>""", height=0)


# ---------------------------------------------------------------- main
def main():
    if modo_ligero():
        st.markdown("""<style>*,*::before,*::after{animation:none !important;transition:none !important}
.hero::after,.st-key-burbuja [data-stale]{display:none}</style>""", unsafe_allow_html=True)
    decoraciones()
    if not rows(q("usuarios").select("id").limit(1).execute()):
        pantalla_setup()
        return
    user = st.session_state.get("user")
    if not user:
        pantalla_login()
        return

    # cierra la sesión tras 30 minutos sin actividad
    ahora_ts = datetime.now(ZoneInfo("UTC")).timestamp()
    if ahora_ts - st.session_state.get("ultima_actividad", ahora_ts) > INACTIVIDAD_MIN * 60:
        st.session_state.clear()
        st.session_state.expirada = True
        st.rerun()
    st.session_state.ultima_actividad = ahora_ts

    # genera las cuotas diarias pendientes (una vez por sesión al día)
    import time as _t
    if _t.time() - float(st.session_state.get("cargos_ts", 0)) > 300 or "cargos_al" not in st.session_state:
        try:  # revisa cada 5 minutos que estén cargadas las cuotas de los días que ya pasaron
            generar_cargos()
            st.session_state.cargos_al = ahora().date().isoformat()
            st.session_state.cargos_ts = _t.time()
        except Exception:
            pass

    # vuelve a validar que el usuario siga activo
    u = rows(q("usuarios").select("activo,rol").eq("id", user["id"]).execute())
    if not u or not u[0]["activo"]:
        st.session_state.clear()
        st.rerun()
    user["rol"] = u[0]["rol"]

    if user["rol"] == "admin":
        paginas = {"📊 Resumen": admin_resumen, "🚐 Camionetas": admin_camionetas,
                   "💵 Pagos": admin_pagos, "📈 Gráficas": admin_graficas, "🗓️ Cuotas": admin_cuotas,
                   "🗂️ Documentos": admin_documentos, "😴 Descansos": admin_descansos,
                   "🔧 Fallas": admin_fallas, "👥 Usuarios": admin_usuarios, "🤖 Asistente": pagina_asistente}
        if temporada_aguinaldo():
            paginas["🎁 Aguinaldo"] = admin_aguinaldo
    else:
        paginas = {"🚐 Mi camioneta": chofer_inicio, "📅 Mis pagos": chofer_pago,
                   "🗂️ Documentos": chofer_documentos, "🔧 Reportar falla": chofer_falla,
                   "🤖 Asistente": pagina_asistente}
        if temporada_aguinaldo():
            try:
                reg = _aguinaldo(user["id"], temporada_aguinaldo())
                if reg and int(reg["semanas"]) > 0:
                    paginas = {**dict(list(paginas.items())[:1]), "🎁 Aguinaldo": chofer_aguinaldo,
                               **dict(list(paginas.items())[1:])}
            except Exception:
                pass

    with st.sidebar:
        reloj()
        st.markdown(f"**{user['nombre']}**")
        st.caption("Administrador" if user["rol"] == "admin" else "Chofer")

    # barra superior: usuario + salir (visible también en celular)
    with st.container(key="top"):
        t1, tl, t0, t2 = st.columns([3, 1, 1, 1.3], vertical_alignment="center")
    t1.markdown(f"<div class='topbar'>👤 <b>{esc(user['nombre'].split()[0])}</b> · "
                f"{ahora():%H:%M}</div>", unsafe_allow_html=True)
    modo_ligero()
    with tl:
        st.toggle("⚡", key="ligero", help="Modo ligero: para cuando hay poca señal")
    with t0:
        st.toggle("🌙", key="oscuro")
    if t2.button("Salir", use_container_width=True, key="salir"):
        st.session_state.clear()
        st.rerun()

    # menú en botones arriba: cómodo para el dedo en el celular
    opciones = list(paginas)
    st.session_state.opciones_menu = opciones
    destino = st.session_state.pop("ir_a", None)
    if destino in opciones:
        st.session_state.pagina = destino
        st.session_state.nav_pills = destino  # mueve también el botón resaltado del menú
    if st.session_state.get("pagina") not in opciones:
        st.session_state.pagina = opciones[0]
    with st.container(key="nav"):
        if st.session_state.get("nav_pills") not in opciones:
            st.session_state.nav_pills = st.session_state.pagina
        elegido = st.pills("Menú", opciones, label_visibility="collapsed", key="nav_pills")
    if elegido and elegido != st.session_state.pagina:
        st.session_state.pagina = elegido
        st.session_state.pop("cal_dia", None)
    pagina = st.session_state.pagina

    fn = paginas[pagina]
    # cada sección vive en su propio contenedor: al cambiar de sección entra con animación
    with st.container(key=f"pg-{user['rol']}-{opciones.index(pagina)}"):
        if user["rol"] == "chofer":
            fn(user)
        else:
            fn()
    burbuja_asistente(user)

main()
