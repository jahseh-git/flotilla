"""Control de Flotilla — app para administrar camionetas y choferes.

Roles:
  - admin:  ve y controla todas las camionetas, choferes, cuotas, pagos y fallas.
  - chofer: ve solo la camioneta que tiene asignada, su saldo, registra pagos y reporta fallas.

Datos guardados en Supabase. Llaves en Streamlit > Settings > Secrets:
  SUPABASE_URL = "https://xxxx.supabase.co"
  SUPABASE_KEY = "llave service_role (secreta)"
"""

import hashlib
import hmac
import os
import uuid
from datetime import date, timedelta

import pandas as pd
import streamlit as st
from supabase import create_client

st.set_page_config(page_title="Mi Flotilla", page_icon="🚐", layout="wide")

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
</style>
""", unsafe_allow_html=True)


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
def money(x) -> str:
    return f"${float(x or 0):,.2f}"


def lunes(d: date) -> date:
    return d - timedelta(days=d.weekday())


def mas_un_mes(d: date) -> date:
    import calendar
    y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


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


def usuarios(rol=None):
    query = q("usuarios").select("id,usuario,nombre,rol,activo").order("nombre")
    if rol:
        query = query.eq("rol", rol)
    return rows(query.execute())


def camionetas():
    return rows(q("camionetas").select("*").order("nombre").execute())


def saldo_chofer(chofer_id) -> float:
    cargos = rows(q("cargos").select("monto").eq("chofer_id", chofer_id).execute())
    pagos = rows(
        q("pagos").select("monto").eq("chofer_id", chofer_id).eq("estado", "aprobado").execute()
    )
    return sum(float(c["monto"]) for c in cargos) - sum(float(p["monto"]) for p in pagos)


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
        usuario = st.text_input("Usuario").strip().lower()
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


def pantalla_login():
    st.title("🚐 Mi Flotilla")
    intentos = st.session_state.get("intentos", 0)
    if intentos >= 5:
        st.error("Demasiados intentos. Cierra y vuelve a abrir la página.")
        return
    with st.form("login"):
        usuario = st.text_input("Usuario").strip().lower()
        pw = st.text_input("Contraseña", type="password")
        if st.form_submit_button("Entrar", type="primary"):
            r = rows(q("usuarios").select("*").eq("usuario", usuario).execute())
            if r and r[0]["activo"] and check_pw(pw, r[0]["password_hash"]):
                u = r[0]
                st.session_state.user = {k: u[k] for k in ("id", "usuario", "nombre", "rol")}
                st.session_state.intentos = 0
                st.rerun()
            else:
                st.session_state.intentos = intentos + 1
                st.error("Usuario o contraseña incorrectos.")


# ---------------------------------------------------------------- vistas admin
def admin_resumen():
    st.header("📊 Resumen")
    cams = camionetas()
    choferes = {u["id"]: u["nombre"] for u in usuarios("chofer")}
    pend = rows(q("pagos").select("id").eq("estado", "pendiente").execute())
    fallas = rows(q("fallas").select("id").eq("estado", "abierta").execute())

    a, b, c = st.columns(3)
    a.metric("Camionetas", len(cams))
    b.metric("Pagos por aprobar", len(pend))
    c.metric("Fallas abiertas", len(fallas))

    st.subheader("Camionetas")
    for cam in cams:
        chofer_id = cam.get("chofer_id")
        with st.container(border=True):
            col1, col2 = st.columns([2, 1])
            col1.markdown(f"**{cam['nombre']}** · {cam.get('placas') or 'sin placas'}")
            col1.caption(f"Chofer: {choferes.get(chofer_id, '— sin asignar —')}")
            if chofer_id:
                s = saldo_chofer(chofer_id)
                col2.metric("Debe" if s > 0 else "Saldo", money(abs(s)))
            for al in alertas_camioneta(cam):
                st.warning(al)


def admin_camionetas():
    st.header("🚐 Camionetas")
    choferes = usuarios("chofer")
    opciones = {"— sin asignar —": None} | {u["nombre"]: u["id"] for u in choferes if u["activo"]}

    with st.expander("➕ Agregar camioneta"):
        with st.form("nueva_cam", clear_on_submit=True):
            nombre = st.text_input("Nombre (ej. Camioneta 1)")
            placas = st.text_input("Placas")
            cuota = st.number_input("Cuota semanal", min_value=0.0, step=100.0)
            aceite = st.date_input("Último cambio de aceite", value=date.today(), format="DD/MM/YYYY")
            if st.form_submit_button("Guardar") and nombre:
                q("camionetas").insert(
                    {"nombre": nombre, "placas": placas, "cuota_semanal": cuota,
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
                cuota = c1.number_input("Cuota semanal", value=float(cam["cuota_semanal"]), step=100.0)
                placas = c2.text_input("Placas", value=cam.get("placas") or "")
                aceite_actual = date.fromisoformat(cam["fecha_ultimo_aceite"]) if cam.get("fecha_ultimo_aceite") else None
                aceite = st.date_input("Último cambio de aceite", value=aceite_actual, format="DD/MM/YYYY")
                if aceite:
                    st.caption(f"Siguiente cambio: {mas_un_mes(aceite):%d/%m/%Y}")
                verif_actual = date.fromisoformat(cam["proxima_verificacion"]) if cam.get("proxima_verificacion") else None
                verif = st.date_input("Próxima verificación", value=verif_actual, format="DD/MM/YYYY")
                if st.form_submit_button("Guardar cambios", type="primary"):
                    q("camionetas").update(
                        {"chofer_id": opciones[chofer], "cuota_semanal": cuota, "placas": placas,
                         "fecha_ultimo_aceite": aceite.isoformat() if aceite else None,
                         "proxima_verificacion": verif.isoformat() if verif else None}
                    ).eq("id", cam["id"]).execute()
                    st.success("Guardado.")
                    st.rerun()
            if st.button("🛢️ Registrar cambio de aceite hoy", key=f"aceite_{cam['id']}"):
                q("camionetas").update({"fecha_ultimo_aceite": date.today().isoformat()}).eq("id", cam["id"]).execute()
                st.rerun()


def admin_cuotas():
    st.header("🗓️ Cuotas semanales")
    sem = lunes(st.date_input("Semana (cualquier día)", value=date.today(), format="DD/MM/YYYY"))
    st.caption(f"Semana del lunes {sem:%d/%m/%Y}")
    cams = [c for c in camionetas() if c.get("chofer_id") and float(c["cuota_semanal"]) > 0]
    ya = {r["camioneta_id"] for r in rows(q("cargos").select("camioneta_id").eq("semana", sem.isoformat()).execute())}
    faltan = [c for c in cams if c["id"] not in ya]
    st.write(f"Ya cobradas: {len(ya)} · Por cobrar: {len(faltan)}")
    if faltan and st.button(f"Cargar cuota de esta semana a {len(faltan)} choferes", type="primary"):
        q("cargos").insert(
            [{"chofer_id": c["chofer_id"], "camioneta_id": c["id"], "semana": sem.isoformat(),
              "monto": c["cuota_semanal"]} for c in faltan]
        ).execute()
        st.success("Cuotas cargadas.")
        st.rerun()

    st.subheader("Estado de cuenta por chofer")
    data = []
    for u in usuarios("chofer"):
        data.append({"Chofer": u["nombre"], "Saldo (debe)": money(saldo_chofer(u["id"]))})
    if data:
        st.dataframe(pd.DataFrame(data), hide_index=True, use_container_width=True)


def admin_pagos():
    st.header("💵 Pagos")
    nombres = {u["id"]: u["nombre"] for u in usuarios()}
    cams = {c["id"]: c["nombre"] for c in camionetas()}

    pend = rows(q("pagos").select("*").eq("estado", "pendiente").order("creado").execute())
    st.subheader(f"Por aprobar ({len(pend)})")
    for p in pend:
        with st.container(border=True):
            st.markdown(f"**{nombres.get(p['chofer_id'], '?')}** · {money(p['monto'])} · {p['fecha']} · {cams.get(p['camioneta_id'], '')}")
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

    with st.expander("➕ Registrar pago en efectivo (lo capturo yo)"):
        choferes = {u["nombre"]: u["id"] for u in usuarios("chofer")}
        if choferes:
            with st.form("pago_admin", clear_on_submit=True):
                quien = st.selectbox("Chofer", list(choferes))
                monto = st.number_input("Monto", min_value=0.0, step=100.0)
                nota = st.text_input("Nota")
                if st.form_submit_button("Guardar") and monto > 0:
                    cam = next((c["id"] for c in camionetas() if c.get("chofer_id") == choferes[quien]), None)
                    q("pagos").insert({"chofer_id": choferes[quien], "camioneta_id": cam, "monto": monto,
                                       "nota": nota, "estado": "aprobado"}).execute()
                    st.success("Pago registrado.")
                    st.rerun()

    st.subheader("Historial")
    hist = rows(q("pagos").select("*").neq("estado", "pendiente").order("creado", desc=True).limit(200).execute())
    if hist:
        st.dataframe(pd.DataFrame([{
            "Fecha": p["fecha"], "Chofer": nombres.get(p["chofer_id"], "?"),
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
            usuario = st.text_input("Usuario (para entrar)").strip().lower()
            pw = st.text_input("Contraseña", type="password")
            rol = st.selectbox("Tipo", ["chofer", "admin"],
                               format_func=lambda r: "Chofer" if r == "chofer" else "Administrador")
            if st.form_submit_button("Crear"):
                if not (nombre and usuario and len(pw) >= 6):
                    st.error("Llena todo (contraseña mínimo 6 caracteres).")
                elif rows(q("usuarios").select("id").eq("usuario", usuario).execute()):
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
                nueva = st.text_input("Nueva contraseña", type="password")
                if st.form_submit_button("Cambiar contraseña") and len(nueva) >= 6:
                    q("usuarios").update({"password_hash": hash_pw(nueva)}).eq("id", u["id"]).execute()
                    st.success("Contraseña cambiada.")
            if u["id"] != yo:
                txt = "Desactivar acceso" if u["activo"] else "Reactivar acceso"
                if st.button(txt, key=f"act_{u['id']}"):
                    q("usuarios").update({"activo": not u["activo"]}).eq("id", u["id"]).execute()
                    st.rerun()


# ---------------------------------------------------------------- vistas chofer
def chofer_inicio(user):
    st.header(f"Hola, {user['nombre'].split()[0]} 👋")
    cam = rows(q("camionetas").select("*").eq("chofer_id", user["id"]).execute())
    saldo = saldo_chofer(user["id"])
    st.metric("Debes" if saldo > 0 else "Saldo a favor", money(abs(saldo)))
    if cam:
        c = cam[0]
        with st.container(border=True):
            st.markdown(f"**{c['nombre']}** · {c.get('placas') or ''}")
            st.caption(f"Cuota semanal: {money(c['cuota_semanal'])}")
            for al in alertas_camioneta(c):
                st.warning(al)
    else:
        st.info("No tienes camioneta asignada por ahora.")

    st.subheader("Mis movimientos")
    cargos = rows(q("cargos").select("semana,monto").eq("chofer_id", user["id"]).execute())
    pagos = rows(q("pagos").select("fecha,monto,estado").eq("chofer_id", user["id"]).execute())
    movs = [{"Fecha": c["semana"], "Concepto": "Cuota semanal", "Monto": money(c["monto"]), "Estado": ""} for c in cargos]
    movs += [{"Fecha": p["fecha"], "Concepto": "Pago", "Monto": money(p["monto"]), "Estado": p["estado"]} for p in pagos]
    if movs:
        df = pd.DataFrame(movs).sort_values("Fecha", ascending=False)
        st.dataframe(df, hide_index=True, use_container_width=True)
    else:
        st.caption("Sin movimientos todavía.")


def chofer_pago(user):
    st.header("💵 Registrar pago")
    cam = rows(q("camionetas").select("id").eq("chofer_id", user["id"]).execute())
    with st.form("pago", clear_on_submit=True):
        monto = st.number_input("Monto", min_value=0.0, step=100.0)
        fecha = st.date_input("Fecha del pago", value=date.today(), format="DD/MM/YYYY")
        foto = st.file_uploader("Foto del comprobante", type=["jpg", "jpeg", "png", "webp"])
        nota = st.text_input("Nota (opcional)")
        if st.form_submit_button("Enviar pago", type="primary"):
            if monto <= 0:
                st.error("Pon el monto.")
            elif foto is None:
                st.error("Sube la foto del comprobante.")
            else:
                path = subir_foto(foto, "pagos")
                q("pagos").insert({"chofer_id": user["id"], "camioneta_id": cam[0]["id"] if cam else None,
                                   "monto": monto, "fecha": fecha.isoformat(), "foto_path": path,
                                   "nota": nota}).execute()
                st.success("Pago enviado. Queda pendiente hasta que lo aprueben.")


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


# ---------------------------------------------------------------- main
def main():
    if not rows(q("usuarios").select("id").limit(1).execute()):
        pantalla_setup()
        return
    user = st.session_state.get("user")
    if not user:
        pantalla_login()
        return

    # vuelve a validar que el usuario siga activo
    u = rows(q("usuarios").select("activo,rol").eq("id", user["id"]).execute())
    if not u or not u[0]["activo"]:
        st.session_state.clear()
        st.rerun()
    user["rol"] = u[0]["rol"]

    with st.sidebar:
        st.markdown(f"**{user['nombre']}**")
        st.caption("Administrador" if user["rol"] == "admin" else "Chofer")
        if user["rol"] == "admin":
            paginas = {"Resumen": admin_resumen, "Camionetas": admin_camionetas,
                       "Cuotas": admin_cuotas, "Pagos": admin_pagos,
                       "Fallas": admin_fallas, "Usuarios": admin_usuarios}
            pagina = st.radio("Menú", list(paginas))
        else:
            paginas = {"Mi camioneta": chofer_inicio, "Registrar pago": chofer_pago,
                       "Reportar falla": chofer_falla}
            pagina = st.radio("Menú", list(paginas))
        if st.button("Cerrar sesión"):
            st.session_state.clear()
            st.rerun()

    fn = paginas[pagina]
    if user["rol"] == "chofer":
        fn(user)
    else:
        fn()


main()
