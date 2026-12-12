"""Nexo BI · BI interno de una startup SaaS que vende un ERP ligero a PYMEs.

Ejecutar:  python -m streamlit run app.py
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import engine as e

st.set_page_config(page_title="Nexo BI", page_icon="📊", layout="wide", initial_sidebar_state="expanded")

# ---------------------------------------------------------------------------
# Paleta y estilos
# ---------------------------------------------------------------------------
GUINDA, TEAL, ORO, TINTA, GRIS = "#7A1E2C", "#2A7A6A", "#C59A3D", "#1F2328", "#6B7280"
ESTADO = {"ok": ("En meta", "#1E7B5A", "#E4F3EC"), "warn": ("Bajo la meta", "#8A5A00", "#FDF1DA"),
          "bad": ("Crítico", "#B42335", "#FBE4E7"), "na": ("Sin datos", "#6B7280", "#EEF0F2")}

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stButton button, .stSelectbox, .stRadio {font-family:'IBM Plex Sans', sans-serif;}
.block-container {padding-top:2.2rem; max-width:1320px}
[data-testid="stSidebar"] {background:#F2F3F5; border-right:1px solid #E3E5E8}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap:.3rem}
[data-testid="stSidebar"] .stButton button {justify-content:flex-start; border-radius:8px; padding:6px 10px;
    min-height:0; font-weight:500}
[data-testid="stSidebar"] .stButton button div {justify-content:flex-start}
[data-testid="stSidebar"] .stButton button[kind="primary"] {background:#7A1E2C; border-color:#7A1E2C}
[data-testid="stSidebar"] .stButton button[kind="tertiary"] {color:#1F2328}
[data-testid="stSidebar"] .stButton button[kind="tertiary"]:hover {background:#E6E8EB; color:#7A1E2C}
.grupo {font-size:12px; color:#6B7280; margin:18px 0 0 4px; padding-bottom:14px; font-weight:600}
.marca {font-size:22px; font-weight:700; color:#7A1E2C; letter-spacing:-.3px; margin-bottom:0}
.marca-sub {font-size:13px; color:#6B7280; margin-top:-2px}
.cab {display:flex; justify-content:space-between; align-items:flex-end; gap:16px;
      border-bottom:1px solid #E3E5E8; padding-bottom:12px; margin-bottom:18px}
.cab h1 {font-size:30px; font-weight:700; color:#1F2328; margin:0; letter-spacing:-.5px; padding:0}
.cab p {color:#4B5563; margin:4px 0 0; font-size:15px; max-width:760px}
.cab .mes {white-space:nowrap; font-size:13px; color:#7A1E2C; background:#F6E9EB; border-radius:20px;
      padding:5px 12px; font-weight:600}
.titular {font-size:18px; color:#1F2328; line-height:1.5; margin:2px 0 18px; max-width:900px}
.titular b {color:#7A1E2C}
.kpi {border:1px solid #E3E5E8; border-radius:10px; padding:14px 16px 12px; background:#fff; min-height:128px}
.kpi .k-lab {font-size:13px; color:#4B5563; font-weight:500}
.kpi .k-val {font-size:28px; font-weight:700; letter-spacing:-.6px; font-variant-numeric:tabular-nums;
      margin:4px 0 6px; line-height:1.1}
.kpi .k-pie {font-size:12.5px; color:#6B7280; display:flex; gap:8px; align-items:center; flex-wrap:wrap}
.chip {display:inline-block; border-radius:20px; padding:1px 9px; font-size:12px; font-weight:600}
.delta {font-size:12.5px; font-variant-numeric:tabular-nums}
.barra {height:8px; background:#EEF0F2; border-radius:8px; overflow:hidden; margin:8px 0 4px}
.barra div {height:100%; background:#7A1E2C}
.alerta {border:1px solid #E3E5E8; border-radius:10px; padding:12px 14px; margin-bottom:10px; background:#fff}
.alerta .a-top {display:flex; gap:8px; align-items:center; font-size:13px; color:#6B7280}
.alerta .a-ind {font-weight:600; color:#1F2328; font-size:15px; margin:4px 0 2px}
.alerta .a-hal {color:#4B5563; font-size:14px}
.alerta .a-acc {color:#1F2328; font-size:14px; margin-top:6px}
.paso {display:flex; gap:12px; align-items:center; margin:26px 0 10px}
.paso .n {width:30px; height:30px; border-radius:50%; background:#7A1E2C; color:#fff; display:flex;
      align-items:center; justify-content:center; font-weight:700; font-size:15px; flex:none}
.paso .t {font-size:19px; font-weight:600; color:#1F2328}
.paso .s {font-size:13px; color:#6B7280}
.flujo {display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin:6px 0 8px}
.flujo div {border:1px solid #E3E5E8; border-radius:10px; padding:12px 14px; background:#fff}
.flujo b {color:#7A1E2C; display:block; margin-bottom:4px}
.flujo span {font-size:13.5px; color:#4B5563}
.causa {border-radius:10px; padding:14px 16px; background:#FBE4E7; color:#6E1220; font-size:15px}
.accion {border-radius:10px; padding:14px 16px; background:#E4F3EC; color:#134D38; font-size:15px}
.pie {color:#6B7280; font-size:12.5px; margin-top:30px; border-top:1px solid #E3E5E8; padding-top:10px}
[data-testid="stMetric"] {border:1px solid #E3E5E8; border-radius:10px; padding:12px 14px; background:#fff}
@media (max-width: 900px) {.flujo {grid-template-columns:1fr 1fr} .cab {flex-direction:column; align-items:flex-start}}
</style>
""",
    unsafe_allow_html=True,
)

if "db" not in st.session_state:
    st.session_state.db = e.make_db()
db = st.session_state.db

# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
MESES = {"01": "enero", "02": "febrero", "03": "marzo", "04": "abril", "05": "mayo", "06": "junio", "07": "julio",
         "08": "agosto", "09": "septiembre", "10": "octubre", "11": "noviembre", "12": "diciembre"}


def mes_largo(m: str) -> str:
    return f"{MESES[m[5:]]} {m[:4]}"


def mes_corto(m: str) -> str:
    return MESES[m[5:]][:3].capitalize()


def df(sql: str, args: tuple = ()) -> pd.DataFrame:
    return pd.read_sql_query(sql, db, params=args)


def money(n, dec: int = 0) -> str:
    if n is None or pd.isna(n):
        return "—"
    txt = f"S/ {abs(n):,.{dec}f}"
    return f"−{txt}" if n < 0 else txt


def pct(n, d=None) -> str:
    if d is not None:
        return f"{100 * n / d:.1f} %" if d else "—"
    return "—" if n is None else f"{n:.1f} %"


def num(n, unit: str = "") -> str:
    return "—" if n is None else f"{n:.1f}{unit}"


NOMBRES = {
    "id": "ID", "pyme": "PYME", "nombre": "Nombre", "fcr_pct": "FCR %", "minutos_promedio": "Minutos promedio",
    "no_resueltos": "Con recontacto", "activacion_pct": "Activación %", "pruebas_maduras": "Pruebas maduras",
    "activadas_7d": "Activadas ≤ 7 d", "ultimo_ticket": "Último ticket", "ultimo_pedido": "Último pedido",
    "ultimo_nps": "Último NPS", "motivo_baja": "Motivo de baja", "sin_uso_30d": "Sin uso 30 d",
    "tickets_no_resueltos": "Tickets sin resolver", "etapa_alcanzada": "Etapa alcanzada", "dias_en_prueba": "Días en prueba",
    "activacion": "Activación", "conversion": "Conversión", "cac": "CAC (S/)", "gasto": "Gasto (S/)",
    "nps": "NPS", "puntuacion": "Puntuación", "canal": "Canal", "categoria": "Categoría", "captura": "Captura del canal",
    "plan": "Plan", "alta": "Alta", "prueba": "Prueba", "baja": "Baja", "distrito": "Distrito", "rubro": "Rubro",
    "pct": "%", "pct_acumulado": "% acumulado", "causa": "Causa", "casos": "Casos", "accion": "Acción sugerida",
    "riesgo": "Riesgo", "puntaje": "Puntaje", "motivos": "Señales", "etapa": "Etapa",
}


def table(data: pd.DataFrame, raw: bool = False, height: int | None = None) -> None:
    """Tabla con encabezados legibles, decimales redondeados y vacíos como «—»."""
    if not raw and not data.empty:
        data = data.copy()
        def celda(v):
            if v is None or (isinstance(v, float) and pd.isna(v)):
                return "—"
            if isinstance(v, float):
                return f"{v:,.0f}" if v.is_integer() else f"{v:,.1f}"
            return str(v)

        for c in data.columns:
            if pd.api.types.is_float_dtype(data[c]):
                data[c] = data[c].round(1)
            if data[c].isna().any() or data[c].dtype == object:
                data[c] = data[c].map(celda)
        data.columns = [NOMBRES.get(c, c[:1].upper() + c[1:].replace("_", " ")) if c.islower() or "_" in c else c
                        for c in data.columns]
    kw = {"height": height} if height else {}
    st.dataframe(data, width="stretch", hide_index=True, **kw)


def download(data: pd.DataFrame, name: str, label: str = "Descargar CSV") -> None:
    st.download_button(label, data.to_csv(index=False).encode("utf-8-sig"), name, "text/csv", key=f"dl_{name}")


def action(fn, *args, ok: str = "Registrado en el sistema transaccional") -> None:
    """Ejecuta una operación OLTP y muestra el resultado tras recargar."""
    try:
        result = fn(*args)
        ref = f" (#{result})" if isinstance(result, int) else ""
        st.session_state.flash = f"{ok}{ref}. Ejecuta el ETL para verlo en el BI."
        st.rerun()
    except (ValueError, e.sqlite3.Error) as ex:
        st.error(str(ex))


def figura(fig, h: int = 300):
    fig.update_layout(height=h, margin=dict(l=8, r=8, t=78, b=8), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(family="IBM Plex Sans, sans-serif", size=12.5,
                                                              color=TINTA),
                      title_font=dict(size=15), title_y=.97, title_yanchor="top",
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, title_text=""),
                      hoverlabel=dict(font_family="IBM Plex Sans"))
    fig.update_xaxes(showgrid=False, linecolor="#D1D5DB", title_text="")
    fig.update_yaxes(gridcolor="#EEF0F2", zeroline=False, title_font=dict(size=12, color=GRIS))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def cabecera(titulo: str, sub: str, mes: str | None = None) -> None:
    chip = ""
    if mes:
        estado = "en curso" if mes == e.month() else "mes cerrado"
        chip = f'<span class="mes">{mes_largo(mes).capitalize()} · {estado}</span>'
    st.markdown(f'<div class="cab"><div><h1>{titulo}</h1><p>{sub}</p></div>{chip}</div>', unsafe_allow_html=True)


def paso(n: int, titulo: str, sub: str = "") -> None:
    st.markdown(f'<div class="paso"><div class="n">{n}</div><div><div class="t">{titulo}</div>'
                f'<div class="s">{sub}</div></div></div>', unsafe_allow_html=True)


def estado(valor, meta, base=None, menor_mejor: bool = False) -> str:
    if valor is None:
        return "na"
    cumple = valor <= meta if menor_mejor else valor >= meta
    if cumple:
        return "ok"
    if base is not None and (valor > base if menor_mejor else valor < base):
        return "bad"
    return "warn"


def kpi(col, etiqueta: str, valor: str, meta: str | None = None, est: str | None = None,
        delta: str | None = None, delta_bueno: bool | None = None, extra: str = "") -> None:
    color = ESTADO[est][1] if est else TINTA
    chip = (f'<span class="chip" style="color:{ESTADO[est][1]};background:{ESTADO[est][2]}">{ESTADO[est][0]}</span>'
            if est else "")
    meta_txt = f"<span>Meta {meta}</span>" if meta else ""
    d = ""
    if delta:
        c = "#1E7B5A" if delta_bueno else "#B42335" if delta_bueno is False else GRIS
        d = f'<span class="delta" style="color:{c}">{delta}</span>'
    col.markdown(f'<div class="kpi"><div class="k-lab">{etiqueta}</div><div class="k-val" style="color:{color}">'
                 f'{valor}</div>{extra}<div class="k-pie">{chip}{meta_txt}{d}</div></div>', unsafe_allow_html=True)


def variacion(actual, previo, fmt, menor_mejor: bool = False):
    """Texto y signo de la variación frente al mes anterior."""
    if actual is None or previo is None:
        return None, None
    dif = actual - previo
    if abs(dif) < 1e-9:
        return "= vs mes anterior", None
    flecha = "▲" if dif > 0 else "▼"
    return f"{flecha} {fmt(abs(dif))} vs mes ant.", (dif < 0) if menor_mejor else (dif > 0)


PRIORIDAD_COLOR = {"Alta": ESTADO["bad"], "Media": ESTADO["warn"], "Baja": ("Baja", "#3D3F7A", "#E6E7F5"),
                   "En meta": ESTADO["ok"], "Sin datos": ESTADO["na"]}


def prioridad_chip(p: str) -> str:
    _, c, bg = PRIORIDAD_COLOR[p]
    return f'<span class="chip" style="color:{c};background:{bg}">{p}</span>'


def alerta(r: dict, con_hallazgo: bool = True) -> None:
    hal = f'<div class="a-hal">{r["hallazgo"]}</div>' if con_hallazgo else ""
    st.markdown(f'<div class="alerta"><div class="a-top">{prioridad_chip(r["prioridad"])}<span>{r["objetivo"]}'
                f' · {r["responsable"]}</span></div><div class="a-ind">{r["indicador"]}</div>{hal}'
                f'<div class="a-acc">→ {r["recomendacion"]}</div></div>', unsafe_allow_html=True)


def serie(meses: list[str]) -> pd.DataFrame:
    return pd.DataFrame([e.kpis(db, m) for m in meses])


# ---------------------------------------------------------------------------
# Navegación: ordenada como el recorrido de la demo
# ---------------------------------------------------------------------------
NAV = [
    ("Presentar", [("resumen", "Resumen ejecutivo", ":material/space_dashboard:")]),
    ("Analizar", [("tablero", "Tablero de la startup", ":material/monitoring:"),
                  ("recomendaciones", "Recomendaciones", ":material/task_alt:"),
                  ("diagnostico", "Diagnóstico drill-down", ":material/troubleshoot:")]),
    ("Datos", [("crm", "CRM y captación", ":material/contacts:"),
               ("etl", "ETL y Data Warehouse", ":material/database:"),
               ("modelo", "Modelo, fuentes y técnicas", ":material/schema:")]),
    ("Producto (auxiliar)", [("erp", "ERP de la PYME", ":material/point_of_sale:"),
                             ("bi_pyme", "BI de la PYME", ":material/storefront:")]),
]
PAGINAS = [k for _, items in NAV for k, _, _ in items]
st.session_state.setdefault("page", "resumen")
if st.session_state.page not in PAGINAS:
    st.session_state.page = "resumen"

MESES_OPC = [e.month(i) for i in range(-6, 1)]
st.session_state.setdefault("mes", e.ultimo_cerrado())

with st.sidebar:
    st.markdown('<p class="marca">Nexo BI</p><p class="marca-sub">Gestión interna de la startup</p>',
                unsafe_allow_html=True)
    for grupo, items in NAV:
        st.markdown(f'<div class="grupo">{grupo}</div>', unsafe_allow_html=True)
        for clave, etiqueta, icono in items:
            st.button(etiqueta, key=f"nav_{clave}", icon=icono, width="stretch",
                      type="primary" if st.session_state.page == clave else "tertiary",
                      on_click=lambda c=clave: st.session_state.update(page=c))
    st.divider()
    st.selectbox("Mes de análisis", MESES_OPC, key="mes",
                 format_func=lambda m: mes_largo(m).capitalize() + (" (en curso)" if m == e.month() else ""))
    pend = e.pending(db)
    st.caption(f"Cambios pendientes de ETL: **{pend}**" if pend else "Data Warehouse al día")
    if st.button("Reiniciar demo", icon=":material/restart_alt:", help="Repone los datos ficticios."):
        db.close()
        st.session_state.db = e.make_db()
        st.rerun()
    st.caption("Datos ficticios con comportamiento realista. Prototipo académico UNI-FIIS.")

page, MES = st.session_state.page, st.session_state.mes
if "flash" in st.session_state:
    st.toast(st.session_state.pop("flash"), icon=":material/check_circle:")


# ---------------------------------------------------------------------------
# Resumen ejecutivo
# ---------------------------------------------------------------------------
def pagina_resumen() -> None:
    k = e.kpis(db, MES)
    prev = e.kpis(db, e.month(-1, pd.Timestamp(MES + "-15").date())) if MES != MESES_OPC[0] else None
    recs = e.recomendaciones(db, MES)
    altas = [r for r in recs if r["prioridad"] == "Alta"]
    margen_u = k["margen"] / k["facturadas"] if k["facturadas"] else 0
    equilibrio = -(-e.COSTO_FIJO // round(margen_u)) if margen_u else None

    cabecera("Resumen ejecutivo", "Cómo va el negocio este mes y qué hay que atender primero.", MES)
    st.markdown(
        f'<p class="titular">En {mes_largo(MES)} facturamos <b>{money(k["ingreso"])}</b> a <b>{k["facturadas"]} '
        f'PYMEs</b>, con {money(k["margen"])} de margen directo. El sistema detecta <b>{len(altas)} '
        f'{"alerta" if len(altas) == 1 else "alertas"} de prioridad alta</b>.</p>', unsafe_allow_html=True)

    c = st.columns(4)
    dv, db_ = variacion(k["ingreso"], prev and prev["ingreso"], money)
    kpi(c[0], "Ingreso SaaS", money(k["ingreso"]), delta=dv, delta_bueno=db_)
    dv, db_ = variacion(k["margen"], prev and prev["margen"], money)
    kpi(c[1], f"Margen directo ({money(margen_u)} por PYME)", money(k["margen"]), delta=dv, delta_bueno=db_)
    dv, db_ = variacion(k["facturadas"], prev and prev["facturadas"], lambda x: f"{x:.0f}")
    kpi(c[2], "PYMEs facturadas", f'{k["facturadas"]}', delta=dv, delta_bueno=db_)
    avance = min(100, 100 * k["facturadas"] / equilibrio) if equilibrio else 0
    kpi(c[3], "Camino al equilibrio", f'{k["facturadas"]} / {equilibrio or "—"}',
        extra=f'<div class="barra"><div style="width:{avance:.0f}%"></div></div>'
              f'<div class="k-pie">Faltan {max(0, (equilibrio or 0) - k["facturadas"])} PYMEs</div>')

    st.markdown("#### Semáforo de indicadores")
    c = st.columns(6)
    m = e.METAS
    kpi(c[0], "CAC", money(k["cac"]), f"≤ {money(m['cac'])}", estado(k["cac"], m["cac"], e.BASES["cac"], True))
    kpi(c[1], "Activación ≤ 7 días", pct(k["activacion"]), f"{m['activacion']} %",
        estado(k["activacion"], m["activacion"], e.BASES["activacion"]))
    kpi(c[2], "Conversión a pago", pct(k["conversion"]), f"≥ {m['conversion']} %",
        estado(k["conversion"], m["conversion"]))
    kpi(c[3], "Churn mensual", pct(k["churn"]), f"≤ {m['churn']} %",
        estado(k["churn"], m["churn"], e.BASES["churn"], True))
    kpi(c[4], "NPS", num(k["nps"]), f"{m['nps']}", estado(k["nps"], m["nps"], e.BASES["nps"]))
    kpi(c[5], "FCR soporte", pct(k["fcr"]), f"≥ {m['fcr']} %", estado(k["fcr"], m["fcr"], e.BASES["fcr"]))

    st.write("")
    izq, der = st.columns([1.05, 1])
    with izq:
        st.markdown("#### Qué atender primero")
        for r in [r for r in recs if r["prioridad"] in ("Alta", "Media")][:3]:
            alerta(r)
        a, b = st.columns(2)
        a.button("Ver todas las recomendaciones", width="stretch", on_click=lambda: st.session_state.update(
            page="recomendaciones"))
        b.button("Buscar la causa (drill-down)", type="primary", width="stretch",
                 on_click=lambda: st.session_state.update(page="diagnostico"))
    with der:
        hist = serie([x for x in MESES_OPC if x <= MES])
        hist["Mes"] = hist["mes"].map(mes_corto)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=hist["Mes"], y=hist["ingreso"], name="Ingreso SaaS", mode="lines+markers",
                                 line=dict(color=GUINDA, width=3)))
        fig.add_trace(go.Scatter(x=hist["Mes"], y=hist["margen"], name="Margen directo", mode="lines+markers",
                                 line=dict(color=TEAL, width=3)))
        fig.update_layout(title="Ingreso y margen por mes (S/)")
        figura(fig, 300)
        riesgo = [r for r in e.cuentas_en_riesgo(db) if r["riesgo"] == "Alto"]
        st.markdown(f"#### Clientes a llamar esta semana ({len(riesgo)})")
        if riesgo:
            table(pd.DataFrame(riesgo)[["pyme", "canal", "motivos"]].head(5))
        else:
            st.caption("Ningún cliente de pago muestra señales de riesgo alto.")

    st.markdown("#### Cómo trabaja el sistema")
    st.markdown(
        '<div class="flujo">'
        '<div><b>1. Examina</b><span>CRM, facturación, marketing, soporte y uso del ERP.</span></div>'
        '<div><b>2. Integra</b><span>ETL incremental al Data Warehouse, sin duplicar.</span></div>'
        '<div><b>3. Mide</b><span>Cada KPI contra su meta y su línea base.</span></div>'
        '<div><b>4. Recomienda</b><span>Acción, responsable y causa principal (drill-down).</span></div>'
        '</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Tablero de la startup
# ---------------------------------------------------------------------------
def pagina_tablero() -> None:
    k = e.kpis(db, MES)
    cabecera("Tablero de la startup", "Finanzas, captación, retención y calidad del servicio en un solo lugar.", MES)
    if k["parcial"]:
        st.info(f"Mes en curso: datos hasta el {k['fin']}. Para comparar, elige un mes cerrado en el menú.")
    hist = serie([x for x in MESES_OPC if x <= MES])
    hist["Mes"] = hist["mes"].map(mes_corto)
    t1, t2, t3, t4 = st.tabs(["Finanzas", "Captación", "Retención", "Calidad"])

    with t1:
        c = st.columns(4)
        margen_u = k["margen"] / k["facturadas"] if k["facturadas"] else None
        kpi(c[0], "Ingreso SaaS", money(k["ingreso"]))
        kpi(c[1], "Margen directo", money(k["margen"]), extra=f'<div class="k-pie">{money(margen_u)} por PYME</div>')
        kpi(c[2], "Resultado tras fijos", money(k["resultado"]), est="bad" if k["resultado"] < 0 else "ok")
        kpi(c[3], "LTV / CAC", "—" if k["ltv_cac"] is None else f"{k['ltv_cac']:.2f}", f"{e.METAS['ltv_cac']:.1f}",
            estado(k["ltv_cac"], e.METAS["ltv_cac"], e.BASES["ltv_cac"]))
        st.write("")
        a, b = st.columns([1.4, 1])
        with a:
            fig = go.Figure()
            fig.add_bar(x=hist["Mes"], y=hist["ingreso"], name="Ingreso SaaS", marker_color=GUINDA)
            fig.add_bar(x=hist["Mes"], y=hist["margen"], name="Margen directo", marker_color=TEAL)
            fig.add_hline(y=e.COSTO_FIJO, line_dash="dot", line_color=GRIS,
                          annotation_text=f"Costos fijos {money(e.COSTO_FIJO)}", annotation_position="top left")
            fig.update_layout(title="Ingreso y margen frente a los costos fijos (S/)", barmode="group")
            figura(fig, 340)
        with b:
            planes = df("SELECT p.plan, COUNT(*) AS pymes, SUM(f.ingreso) AS ingreso FROM fact_finanzas f "
                        "JOIN dim_pyme p ON p.id = f.pyme WHERE f.mes = ? GROUP BY p.plan", (MES,))
            fig = px.pie(planes, names="plan", values="ingreso", hole=.55, title="Ingreso por plan",
                         color="plan", color_discrete_map={"Básico": "#C9A0A7", "Plus": GUINDA, "Pro": TEAL})
            fig.update_traces(textinfo="label+percent")
            fig.update_layout(showlegend=False)
            figura(fig, 340)
        st.caption(f"Costo fijo mensual supuesto {money(e.COSTO_FIJO)}. LTV = margen por PYME ÷ churn mensual; "
                   "CAC solo incluye marketing.")

    with t2:
        c = st.columns(4)
        kpi(c[0], "Nuevas PYMEs de pago", f"{k['conversiones']}")
        kpi(c[1], "CAC del mes", money(k["cac"]), f"≤ {money(e.METAS['cac'])}",
            estado(k["cac"], e.METAS["cac"], e.BASES["cac"], True))
        kpi(c[2], "Activación ≤ 7 días", pct(k["activacion"]), f"{e.METAS['activacion']} %",
            estado(k["activacion"], e.METAS["activacion"], e.BASES["activacion"]))
        kpi(c[3], "Conversión a pago", pct(k["conversion"]), f"≥ {e.METAS['conversion']} %",
            estado(k["conversion"], e.METAS["conversion"]))
        canales = pd.DataFrame(k["canales"])
        st.write("")
        a, b = st.columns([1.2, 1])
        with a:
            canales["CAC"] = canales["cac"]
            canales["color"] = canales["cac"].apply(lambda v: "Sin pagos" if pd.isna(v) else
                                                    ("Sobre la meta" if v > e.METAS["cac"] else "En meta"))
            canales["CAC_plot"] = canales["cac"].fillna(canales["costo"])
            fig = px.bar(canales, x="canal", y="CAC_plot", color="color", text=canales.apply(
                lambda r: "sin pagos" if pd.isna(r["cac"]) else f"S/ {r['cac']:,.0f}", axis=1),
                color_discrete_map={"En meta": TEAL, "Sobre la meta": ORO, "Sin pagos": "#B42335"},
                title="CAC por canal del mes (S/; si no hubo pagos, gasto total)")
            fig.add_hline(y=e.METAS["cac"], line_dash="dot", line_color=GRIS, annotation_text="Meta S/ 200",
                          annotation_position="top left")
            fig.update_traces(textposition="outside", cliponaxis=False)
            fig.update_yaxes(title_text="S/")
            figura(fig, 340)
        with b:
            funnel = pd.DataFrame({"Etapa": ["Prospectos", "Iniciaron prueba", "Se activaron", "Pagaron"],
                                   "PYMEs": [k["prospectos"], k["pruebas"], k["activados"], k["pagados"]]})
            fig = px.funnel(funnel, x="PYMEs", y="Etapa", color_discrete_sequence=[GUINDA],
                            title="Embudo de los prospectos del mes")
            figura(fig, 340)
        det = canales[["canal", "costo", "nuevas_pymes", "cac"]].rename(
            columns={"costo": "Inversión (S/)", "nuevas_pymes": "Nuevas PYMEs de pago"})
        table(det)

    with t3:
        c = st.columns(4)
        kpi(c[0], "Churn mensual", pct(k["churn"]), f"≤ {e.METAS['churn']} %",
            estado(k["churn"], e.METAS["churn"], e.BASES["churn"], True),
            extra=f'<div class="k-pie">{k["bajas"]} bajas de {k["base_inicio"]} clientes</div>')
        kpi(c[1], "NPS", num(k["nps"]), f"{e.METAS['nps']}", estado(k["nps"], e.METAS["nps"], e.BASES["nps"]),
            extra=f'<div class="k-pie">{k["encuestas"]} encuestas</div>')
        riesgo = pd.DataFrame(e.cuentas_en_riesgo(db))
        altos = int((riesgo.riesgo == "Alto").sum()) if not riesgo.empty else 0
        kpi(c[2], "Cuentas en riesgo alto", f"{altos}", est="bad" if altos else "ok")
        kpi(c[3], "PYMEs activas al cierre", f"{k['activas']}")
        st.write("")
        a, b = st.columns(2)
        with a:
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=hist["Mes"], y=hist["churn"], mode="lines+markers", name="Churn %",
                                     line=dict(color=GUINDA, width=3)))
            fig.add_hline(y=e.METAS["churn"], line_dash="dot", line_color=GRIS, annotation_text="Meta 4 %")
            fig.update_layout(title="Churn mensual (%)", showlegend=False)
            figura(fig)
        with b:
            motivos = df("SELECT COALESCE(motivo_baja, 'No registrado') AS motivo, COUNT(*) AS bajas FROM fact_crm "
                         "WHERE baja IS NOT NULL AND baja <= ? GROUP BY 1 ORDER BY 2", (k["fin"],))
            fig = px.bar(motivos, x="bajas", y="motivo", orientation="h", color_discrete_sequence=[GUINDA],
                         title="Motivos de baja acumulados")
            fig.update_yaxes(title_text="")
            figura(fig)

    with t4:
        c = st.columns(4)
        kpi(c[0], "FCR", pct(k["fcr"]), f"≥ {e.METAS['fcr']} %", estado(k["fcr"], e.METAS["fcr"], e.BASES["fcr"]),
            extra=f'<div class="k-pie">{k["tickets"]} tickets</div>')
        kpi(c[1], "Primera respuesta", num(k["respuesta_min"], " min"), f"< {e.METAS['respuesta_min']} min",
            estado(k["respuesta_min"], e.METAS["respuesta_min"] + 1e-9, None, True))
        val = e.scalar(db, "SELECT AVG(seg_validacion) FROM vw_pedidos WHERE mes = ?", (MES,))
        kpi(c[2], "Validación de pago", num(val, " s"), "< 30 s", estado(val, 30, None, True))
        kpi(c[3], "Despachos sin pago", f"{k['despachos_sin_pago']}", "0",
            "ok" if k["despachos_sin_pago"] == 0 else "bad")
        st.write("")
        a, b = st.columns(2)
        with a:
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=hist["Mes"], y=hist["fcr"], mode="lines+markers", name="FCR %",
                                     line=dict(color=GUINDA, width=3)))
            fig.add_hline(y=e.METAS["fcr"], line_dash="dot", line_color=GRIS, annotation_text="Meta 80 %")
            fig.update_layout(title="Resolución al primer contacto (%)", showlegend=False)
            figura(fig)
        with b:
            cat = df("SELECT categoria, COUNT(*) AS tickets, SUM(1 - fcr) AS recontacto FROM fact_tickets "
                     "WHERE substr(fecha, 1, 7) = ? GROUP BY categoria ORDER BY tickets", (MES,))
            fig = go.Figure()
            fig.add_bar(y=cat["categoria"], x=cat["tickets"] - cat["recontacto"], orientation="h",
                        name="Resueltos al primer contacto", marker_color=TEAL)
            fig.add_bar(y=cat["categoria"], x=cat["recontacto"], orientation="h", name="Con recontacto",
                        marker_color="#B42335")
            fig.update_layout(barmode="stack", title="Tickets del mes por tema")
            figura(fig)


# ---------------------------------------------------------------------------
# Recomendaciones
# ---------------------------------------------------------------------------
def pagina_recomendaciones() -> None:
    cabecera("Recomendaciones", "Qué encontró el sistema, qué propone hacer y quién es responsable.", MES)
    recs = e.recomendaciones(db, MES)
    if e.pending(db):
        st.warning(f"Hay {e.pending(db)} cambios aún no cargados. Ejecuta el ETL para incluirlos.")
    c = st.columns(4)
    for col, p in zip(c, ["Alta", "Media", "Baja", "En meta"]):
        n = sum(r["prioridad"] == p for r in recs)
        _, color, _ = PRIORIDAD_COLOR[p]
        col.markdown(f'<div class="kpi"><div class="k-lab">Prioridad {p.lower()}</div>'
                     f'<div class="k-val" style="color:{color}">{n}</div></div>', unsafe_allow_html=True)
    st.write("")
    t1, t2, t3 = st.tabs(["Acciones por prioridad", "Clientes a contactar", "Pruebas y activaciones"])
    with t1:
        filtro = st.pills("Mostrar", e.PRIORIDADES, default=["Alta", "Media", "Baja"], selection_mode="multi",
                          key="rec_filtro")
        a, b = st.columns(2)
        sel = [r for r in recs if r["prioridad"] in (filtro or [])]
        for i, r in enumerate(sel):
            with (a if i % 2 == 0 else b):
                alerta(r)
        with st.expander("¿Cómo decide el sistema?"):
            st.markdown(
                "- **Examina** el Data Warehouse: CRM, facturación, marketing, soporte, encuestas y uso del ERP.\n"
                "- **Compara** cada KPI del mes con su meta a 12 meses y con su línea base.\n"
                "- **Prioriza**: *alta* si está peor que la línea base o pone en riesgo el negocio; *media* si no "
                "alcanza la meta; *en meta* si la cumple.\n"
                "- **Propone** la acción, el área responsable y los clientes sobre los que actuar.\n\n"
                "Son reglas transparentes, no un modelo entrenado. La predicción de bajas es una fase futura.")
        download(pd.DataFrame(recs), f"recomendaciones_{MES}.csv")
    with t2:
        riesgo = pd.DataFrame(e.cuentas_en_riesgo(db))
        if riesgo.empty:
            st.success("No hay clientes de pago con señales de riesgo.")
        else:
            nivel = st.segmented_control("Riesgo", ["Alto", "Medio", "Todos"], default="Alto", key="rec_riesgo")
            vista = riesgo if nivel in (None, "Todos") else riesgo[riesgo.riesgo == nivel]
            table(vista[["pyme", "rubro", "canal", "riesgo", "puntaje", "motivos", "ultimo_pedido", "accion"]])
            download(vista, "clientes_en_riesgo.csv")
            st.caption("Puntaje por reglas: sin pedidos en 30 días (+3), NPS detractor (+2) o pasivo (+1), ticket sin "
                       "resolver al primer contacto en 90 días (+1), cliente con menos de 60 días (+1). Alto ≥ 4.")
    with t3:
        a, b = st.columns(2)
        with a:
            st.markdown("**Pruebas sin activar después de 7 días**")
            est = pd.DataFrame(e.pruebas_estancadas(db))
            if est.empty:
                st.success("Ninguna prueba vigente está estancada.")
            else:
                table(est[["nombre", "canal", "prueba", "dias_en_prueba"]])
            st.caption("Acción: acompañar la primera venta en el ERP.")
        with b:
            st.markdown("**Activadas que aún no pagan**")
            sp = pd.DataFrame(e.activados_sin_pago(db))
            if sp.empty:
                st.success("Todas las PYMEs activadas ya pagan.")
            else:
                table(sp[["nombre", "canal", "activacion"]])
            st.caption("Acción: seguimiento comercial con oferta de primer mes.")


# ---------------------------------------------------------------------------
# Diagnóstico drill-down
# ---------------------------------------------------------------------------
def pagina_diagnostico() -> None:
    cabecera("Diagnóstico drill-down",
             "Cuando un indicador no gusta, bajamos de nivel hasta el cliente, el ticket o el prospecto concreto.", MES)
    a, b = st.columns([3, 1.2])
    with a:
        ind = st.segmented_control("Indicador a investigar", e.DIAGNOSTICOS, default="FCR (soporte)", key="diag_ind")
    with b:
        alcance = st.segmented_control("Casos a revisar", ["6 meses", "Solo el mes"], default="6 meses",
                                       key="diag_alc", help="El mes puede tener pocos casos; seis meses dan una causa "
                                                            "más confiable.")
    ind = ind or "FCR (soporte)"
    d = e.diagnostico(db, ind, MES, historico=alcance != "Solo el mes")

    def fmt(v):
        if v is None:
            return "—"
        return money(v) if d["formato"] == "soles" else pct(v) if d["formato"] == "%" else f"{v:.1f}"

    paso(1, "El indicador frente a su meta", f"{ind} en {mes_largo(MES)}")
    menor = ind in ("CAC por canal", "Churn mensual")
    est = "na" if d["cumple"] is None else "ok" if d["cumple"] else "warn"
    c = st.columns(3)
    kpi(c[0], ind, fmt(d["valor"]), est=est)
    kpi(c[1], "Meta a 12 meses", ("≤ " if menor else "≥ ") + fmt(d["meta"]))
    kpi(c[2], "Casos analizados", f"{len(d['registros'])}", extra=f'<div class="k-pie">{d["alcance"]}</div>')
    if d["cumple"]:
        st.caption("El promedio está en meta, pero el desglose puede esconder un segmento con problemas.")

    paso(2, f"Desglose por {d['dimension'].lower()}", d["foco_texto"])
    des = pd.DataFrame(d["desglose"])
    if des.empty:
        st.info("No hay datos en este alcance.")
    else:
        dim = des.columns[0]
        metrica = {"CAC por canal": "cac", "Activación ≤ 7 días": "activacion_pct", "Churn mensual": "bajas",
                   "NPS": "nps", "FCR (soporte)": "fcr_pct"}[ind]
        izq, der = st.columns([1, 1.15])
        with izq:
            g = des.copy()
            g["foco"] = g[dim].eq(d["foco"]).map({True: "Foco", False: "Resto"})
            fig = px.bar(g, x=metrica, y=dim, orientation="h", color="foco",
                         color_discrete_map={"Foco": GUINDA, "Resto": "#C9CDD3"},
                         title=NOMBRES.get(metrica, metrica).replace(" %", " (%)"))
            fig.update_layout(showlegend=False)
            fig.update_yaxes(title_text="", categoryorder="total ascending")
            figura(fig, 290)
        with der:
            table(des)

    paso(3, "Registros concretos", "Los clientes, prospectos o tickets sobre los que se puede actuar.")
    reg = pd.DataFrame(d["registros"])
    if reg.empty:
        st.success("No hay casos que revisar en este alcance.")
    else:
        table(reg, height=260)
        download(reg, f"drilldown_{ind.split()[0].lower()}_{MES}.csv", "Descargar casos")

    paso(4, "Causa principal", "Pareto: pocas causas explican la mayoría de los casos.")
    cau = pd.DataFrame(d["causas"])
    if cau.empty:
        st.info("Sin causas registradas en este alcance.")
    else:
        izq, der = st.columns([1.6, 1])
        with izq:
            fig = go.Figure()
            fig.add_bar(x=cau["causa"], y=cau["casos"], marker_color=[GUINDA] + ["#C9CDD3"] * (len(cau) - 1),
                        name="Casos", text=cau["casos"], textposition="outside")
            fig.add_trace(go.Scatter(x=cau["causa"], y=cau["pct_acumulado"], yaxis="y2", mode="lines+markers",
                                     name="% acumulado", line=dict(color=ORO, width=2)))
            fig.update_layout(title="Casos por causa y porcentaje acumulado", showlegend=False,
                              yaxis=dict(range=[0, cau["casos"].max() * 1.25]),
                              yaxis2=dict(overlaying="y", side="right", range=[0, 110], showgrid=False,
                                          ticksuffix=" %", tickvals=[0, 25, 50, 75, 100]))
            figura(fig, 320)
        with der:
            total = int(cau["casos"].sum())
            top = d["causas"][0]
            st.markdown(f'<div class="causa"><b>Causa principal:</b> {d["causa_principal"]}<br>'
                        f'{top["casos"]} de {total} casos ({top["pct"]:.0f} %).</div>', unsafe_allow_html=True)
            st.write("")
            paso_txt = f"<b>Acción:</b> {d['accion']}<br><b>Responsable:</b> {d['responsable']}" if d["accion"] else ""
            if paso_txt:
                st.markdown(f'<div class="accion">{paso_txt}</div>', unsafe_allow_html=True)
            st.caption("Después de actuar, se vuelve a medir el mismo KPI y segmento. La causa principal indica "
                       "dónde mirar primero; no prueba causalidad.")


# ---------------------------------------------------------------------------
# CRM y captación
# ---------------------------------------------------------------------------
def pagina_crm() -> None:
    cabecera("CRM y captación", "El ciclo de cada cliente: prospecto, prueba, activación, pago o baja.")
    cli = df("SELECT id, nombre, distrito, canal, plan, captura, alta, prueba, activacion, conversion, baja, "
             "motivo_baja FROM oltp_pyme ORDER BY id DESC")
    cli["etapa"] = cli.apply(lambda r: "Baja" if pd.notna(r["baja"]) else "Cliente" if pd.notna(r["conversion"])
                             else "Activado" if pd.notna(r["activacion"]) else "En prueba" if pd.notna(r["prueba"])
                             else "Prospecto", axis=1)
    c = st.columns(5)
    for col, et in zip(c, ["Prospecto", "En prueba", "Activado", "Cliente", "Baja"]):
        kpi(col, et if et != "Cliente" else "Clientes de pago", f"{int((cli.etapa == et).sum())}")
    st.write("")
    t1, t2, t3 = st.tabs(["Cartera", "Registrar prospecto", "Actualizar etapa"])
    with t1:
        a, b = st.columns(2)
        f_et = a.multiselect("Etapa", ["Prospecto", "En prueba", "Activado", "Cliente", "Baja"], key="crm_etapa",
                             placeholder="Todas las etapas")
        f_ca = b.multiselect("Canal", e.ACQ, key="crm_canal", placeholder="Todos los canales")
        v = cli
        if f_et:
            v = v[v.etapa.isin(f_et)]
        if f_ca:
            v = v[v.canal.isin(f_ca)]
        table(v[["id", "nombre", "distrito", "canal", "plan", "etapa", "alta", "conversion", "baja", "motivo_baja"]],
              height=420)
        download(v, "crm_cartera.csv")
    with t2:
        a, b = st.columns([1, 1])
        with a:
            with st.form("lead", clear_on_submit=True):
                name = st.text_input("Nombre comercial de la PYME", key="lead_nombre",
                                     placeholder="Ej.: Librería Santa Rosa")
                channel = st.selectbox("¿Cómo nos conoció?", e.ACQ)
                zone = st.selectbox("Distrito", e.ZONES)
                plan = st.selectbox("Plan de interés", list(e.PLANES),
                                    format_func=lambda p: f"{p} · S/ {e.PLANES[p][0]} al mes")
                submit = st.form_submit_button("Registrar prospecto", type="primary")
            if submit:
                action(e.lead, db, name, channel, zone, e.CAPTURA[channel], plan, ok="Prospecto registrado")
        with b:
            st.markdown("**Así sabemos el canal de cada prospecto**")
            table(pd.DataFrame([[k, v] for k, v in e.CAPTURA.items()], columns=["Canal", "Huella al registrarse"]))
            st.caption("Si no hay huella, se usa la respuesta a «¿Cómo nos conoció?». El CRM guarda el canal del "
                       "primer contacto y con él se calcula el CAC por canal.")
    with t3:
        lookup = dict(zip(cli.id, cli.nombre + " · " + cli.etapa))
        a, b = st.columns(2)
        pid = a.selectbox("Cliente", list(lookup), format_func=lambda i: f"#{i} · {lookup[i]}", key="crm_pid")
        etapa = b.selectbox("Nueva etapa", ["Iniciar prueba", "Activar", "Convertir a pago", "Cancelar suscripción"],
                            key="crm_accion")
        motivo = None
        if etapa == "Cancelar suscripción":
            motivo = st.selectbox("Motivo de baja (lo usa el diagnóstico)", e.MOTIVOS_BAJA[:-1])
        if st.button("Guardar etapa", type="primary"):
            action(e.crm_action, db, int(pid), etapa, motivo, ok="Etapa guardada")
        st.caption("Planes: Básico S/ 49, Plus S/ 79 y Pro S/ 99 al mes. Una baja conserva lo ya facturado.")


# ---------------------------------------------------------------------------
# ETL y Data Warehouse
# ---------------------------------------------------------------------------
def pagina_etl() -> None:
    cabecera("ETL y Data Warehouse", "Cómo llegan los datos de los sistemas de origen al BI, sin duplicarse.")
    pend = e.pending(db)
    st.markdown(
        '<div class="flujo">'
        f'<div><b>1. Extraer</b><span>{pend} cambios nuevos en la bitácora desde la última carga.</span></div>'
        '<div><b>2. Transformar</b><span>Valida claves, fechas e importes; calcula métricas del pedido.</span></div>'
        '<div><b>3. Cargar</b><span>Dimensiones primero, luego hechos; upsert por clave.</span></div>'
        '<div><b>4. Conciliar</b><span>Compara conteos y montos entre origen y Data Warehouse.</span></div>'
        '</div>', unsafe_allow_html=True)
    c = st.columns(4)
    kpi(c[0], "Pedidos en origen", f"{e.scalar(db, 'SELECT COUNT(*) FROM oltp_pedido'):,}")
    kpi(c[1], "Pedidos en el DW", f"{e.scalar(db, 'SELECT COUNT(*) FROM fact_pedidos'):,}")
    kpi(c[2], "Cambios pendientes", f"{pend}", est="warn" if pend else None,
        extra="" if pend else '<div class="k-pie">Data Warehouse al día</div>')
    kpi(c[3], "Eventos históricos", f"{e.scalar(db, 'SELECT COUNT(*) FROM fact_eventos'):,}")
    st.write("")
    if st.button("Ejecutar carga incremental", type="primary", icon=":material/sync:"):
        try:
            r = e.etl(db)
            st.session_state.flash = (f"Carga completada: {r['eventos']} cambios y {r['pedidos']} pedidos; "
                                      "conciliación correcta")
            st.rerun()
        except Exception as ex:  # el ETL revierte la transacción completa
            st.error(f"La carga falló y se revirtió completa: {ex}")
    st.caption("En producción: uso del ERP cada 15 min; CRM, facturación, marketing y soporte cada día; cierre "
               "financiero mensual. Historial acumulable de tres años. En la demo la carga es manual.")
    st.markdown("#### Bitácora de cargas")
    logs = df("SELECT id, replace(substr(fecha, 1, 16), 'T', ' ') AS fecha, modo, desde, hasta, eventos, pedidos, "
              "finanzas, crm FROM etl_log ORDER BY id DESC")
    table(logs.rename(columns={"desde": "Desde cambio", "hasta": "Hasta cambio", "finanzas": "Filas de finanzas",
                               "crm": "PYMEs en CRM"}))
    with st.expander("Explorar tablas del origen y del Data Warehouse"):
        names = [r["name"] for r in e.rows(db, "SELECT name FROM sqlite_master WHERE type = 'table' AND "
                                               "(name LIKE 'oltp_%' OR name LIKE 'dim_%' OR name LIKE 'fact_%' "
                                               "OR name = 'cambios') ORDER BY name")]
        t = st.selectbox("Tabla", names, index=names.index("fact_finanzas"))
        data = df(f'SELECT * FROM "{t}"')
        st.caption(f"{len(data):,} registros; se muestran los primeros 200.")
        table(data.head(200), raw=True)
        download(data, f"{t}.csv")
        st.download_button("Exportar base SQLite", db.serialize(), "nexo_bi.sqlite", "application/octet-stream")


# ---------------------------------------------------------------------------
# Modelo, fuentes y técnicas
# ---------------------------------------------------------------------------
def pagina_modelo() -> None:
    cabecera("Modelo, fuentes y técnicas", "La estructura del Data Warehouse, de dónde sale cada dato y cómo se analiza.")
    t1, t2, t3, t4 = st.tabs(["Modelo dimensional", "Fuentes y captura", "Técnicas", "Referencias"])
    with t1:
        st.graphviz_chart(
            """digraph {
            graph [rankdir=LR bgcolor="transparent" nodesep=.35 ranksep=.8];
            node [shape=box style="rounded,filled" fillcolor="#FFFFFF" color="#C9CDD3" fontname="Helvetica" fontsize=11];
            edge [color="#9CA3AF" arrowsize=.6];
            PYME [label="dim_pyme\\nrubro · distrito · plan · canal" fillcolor="#F6E9EB" color="#7A1E2C"];
            Tiempo [label="dim_tiempo\\nfecha · mes · temporada" fillcolor="#F6E9EB" color="#7A1E2C"];
            Canal [label="dim_canal_captacion" fillcolor="#F6E9EB" color="#7A1E2C"];
            fin [label="fact_finanzas\\nPYME × mes\\ningreso · costo"]; crm [label="fact_crm\\nhitos por PYME"];
            mk [label="fact_marketing\\ncanal × mes\\ngasto"]; tk [label="fact_tickets\\ncategoría · minutos · FCR"];
            en [label="fact_encuestas\\npuntuación NPS"]; pe [label="fact_pedidos\\nuso del ERP · candado"];
            PYME -> fin; Tiempo -> fin; PYME -> crm; Canal -> mk; Tiempo -> mk; PYME -> tk; PYME -> en;
            PYME -> pe; Tiempo -> pe;
            }"""
        )
        table(pd.DataFrame([
            ["fact_finanzas", "PYME × mes", "Ingreso SaaS, costo directo", "PYME, mes"],
            ["fact_crm", "PYME (hitos)", "Alta, prueba, activación, conversión, baja, motivo", "PYME, fechas"],
            ["fact_marketing", "Canal × mes", "Gasto de marketing", "Canal, mes"],
            ["fact_tickets / fact_encuestas", "Ticket / respuesta", "Categoría, minutos, FCR / puntuación", "PYME, fecha"],
            ["fact_pedidos", "Pedido (muestra de uso)", "Monto, validación de pago, despacho sin pago",
             "PYME, fecha, canal, pago, zona, estado"],
            ["fact_eventos", "Evento de origen", "Secuencia, fecha, tipo, acción", "Entidad, fecha"],
        ], columns=["Hechos", "Grano", "Medidas", "Dimensiones"]))
        st.caption("Las tasas se recalculan desde sus numeradores y denominadores; los hechos se agregan por "
                   "dimensiones comunes antes de cruzarse.")
    with t2:
        table(pd.DataFrame([
            ["CRM propio", "Prospecto, prueba, activación, pago, baja y motivo; canal y plan",
             "Embudo, conversión, churn y clientes en riesgo", "Diaria"],
            ["Facturación SaaS", "Ingreso y costo directo por PYME y mes", "Ingresos, margen, LTV y equilibrio",
             "Diaria; cierre mensual"],
            ["Marketing", "Inversión por canal y mes", "CAC por canal", "Diaria"],
            ["Soporte y encuestas", "Ticket con categoría, minutos, FCR y NPS", "Calidad de atención y causas",
             "Diaria"],
            ["ERP (uso)", "Pedidos, validación de pago y despacho", "Adopción y cumplimiento del candado",
             "Cada 15 min"],
        ], columns=["Fuente", "Qué aporta", "Para qué se usa", "Frecuencia"]))
        table(pd.DataFrame([
            ["Instagram / TikTok", "Enlace con UTM en el anuncio", "La página de registro guarda la UTM"],
            ["Referidos", "Código del cliente que recomienda", "Se ingresa al registrarse"],
            ["Gremios", "Código de convenio", "Se ingresa al registrarse"],
            ["Sin huella", "Pregunta «¿Cómo nos conoció?»", "Respaldo obligatorio"],
        ], columns=["Canal", "Cómo se captura", "Cómo llega al CRM"]))
    with t3:
        table(pd.DataFrame([
            ["Descriptiva", "¿Qué pasó?", "KPIs, evolución y embudo", "En el prototipo"],
            ["Diagnóstica", "¿Por qué?", "Drill-down por canal y categoría; Pareto de causas", "En el prototipo"],
            ["Prescriptiva", "¿Qué hacer?", "Reglas que proponen acción, responsable y clientes", "En el prototipo"],
            ["Predictiva", "¿Qué pasará?", "Regresión logística de bajas; pronóstico de ingresos", "Fase futura"],
        ], columns=["Técnica", "Pregunta", "Aplicación", "Estado"]))
        st.caption("Prototipo: Python, SQLite en memoria, Pandas, Plotly y Streamlit. Producción propuesta: "
                   "Pentaho o Python, PostgreSQL y Power BI.")
    with t4:
        table(pd.DataFrame([
            ["Bernabeu (2010). HEFESTO", "Los cuatro pasos: requerimientos, OLTP, modelo lógico y ETL"],
            ["Forero-Castañeda y Sánchez-García (2021). Kimball", "Modelo en estrella y dimensiones compartidas"],
            ["Chapman et al. (2000). CRISP-DM", "Plan del futuro modelo de predicción de bajas"],
            ["Perales-Domínguez et al. (2024)", "Comparar metodologías y justificar HEFESTO"],
            ["UNI-FIIS (s. f.). Caso HEFESTO", "Ejemplo de clase"],
            ["Loza Sánchez et al. (2026)", "Precios, supuestos, canales y metas del modelo de negocio"],
        ], columns=["Referencia", "Para qué se usó"]))


# ---------------------------------------------------------------------------
# Producto (auxiliar): ERP y BI de la PYME
# ---------------------------------------------------------------------------
def pagina_erp() -> None:
    cabecera("ERP de la PYME", "Módulo auxiliar: genera los datos de uso que examina el BI. Prueba el candado de pago.")
    pymes = e.rows(db, "SELECT id, nombre FROM oltp_pyme WHERE conversion IS NOT NULL AND baja IS NULL ORDER BY id")
    lookup = {p["id"]: p["nombre"] for p in pymes}
    pid = st.selectbox("PYME", list(lookup), format_func=lookup.get)
    tab1, tab2, tab3 = st.tabs(["Registrar pedido", "Gestionar pedido", "Inventario"])
    with tab1:
        products = e.rows(db, "SELECT * FROM oltp_producto")
        labels = {p["id"]: f"{p['nombre']} · {money(p['precio'], 2)}" for p in products}
        with st.form("neworder"):
            product = st.selectbox("Producto", list(labels), format_func=labels.get)
            qty = st.number_input("Cantidad", 1, 100, 1)
            canal = st.selectbox("Canal de venta", e.CHANNELS)
            zona = st.selectbox("Distrito de entrega", e.ZONES)
            submit = st.form_submit_button("Registrar pedido", type="primary")
        if submit:
            action(e.create_order, db, pid, product, int(qty), canal, zona, ok="Pedido registrado")
    with tab2:
        orders = df("SELECT o.id, o.fecha, p.nombre AS producto, o.cantidad, o.monto, o.estado, o.metodo, o.pago, "
                    "o.despacho FROM oltp_pedido o JOIN oltp_producto p ON p.id = o.producto "
                    "WHERE pyme = ? ORDER BY o.id DESC", (pid,))
        table(orders.head(50))
        if len(orders):
            estados = dict(zip(orders.id, orders.estado))
            oid = st.selectbox("Pedido", list(estados), format_func=lambda n: f"#{n} · {estados[n]}")
            method = st.selectbox("Método de pago", e.METHODS)
            a, b, c = st.columns(3)
            if a.button("Confirmar pago íntegro", type="primary"):
                action(e.order_action, db, pid, int(oid), "Pagar", method, ok="Pago confirmado")
            if b.button("Despachar"):
                action(e.order_action, db, pid, int(oid), "Despachar", method, ok="Pedido despachado")
            if c.button("Marcar entregado"):
                action(e.order_action, db, pid, int(oid), "Entregar", method, ok="Pedido entregado")
            s = e.rows(db, "SELECT estado, pago, despacho FROM oltp_pedido WHERE id = ?", (int(oid),))[0]
            st.caption(f"Estado: {s['estado']} · Pago: {s['pago'] or 'pendiente'} · Despacho: {s['despacho'] or 'no'}")
    with tab3:
        table(df("SELECT p.nombre AS producto, s.stock, p.precio FROM oltp_stock s "
                 "JOIN oltp_producto p ON p.id = s.producto WHERE s.pyme = ?", (pid,)))


def pagina_bi_pyme() -> None:
    cabecera("BI de la PYME", "Lo que ve cada cliente de su propio negocio. No es parte del BI interno de la startup.")
    ps = e.rows(db, "SELECT id, nombre FROM dim_pyme WHERE id IN (SELECT DISTINCT pyme FROM fact_pedidos) ORDER BY id")
    lookup = {x["id"]: x["nombre"] for x in ps}
    pid = st.selectbox("PYME", list(lookup), format_func=lookup.get)
    period = st.segmented_control("Periodo", ["Hoy", "Mes actual", "Todo el histórico"], default="Todo el histórico",
                                  key="pyme_periodo")
    d = df("SELECT * FROM vw_pedidos WHERE pyme = ?", (pid,))
    if period == "Hoy":
        d = d[d.fecha == str(e.today())]
    elif period == "Mes actual":
        d = d[d.mes == e.month()]
    c = st.columns(4)
    kpi(c[0], "Pedidos", f"{len(d)}")
    kpi(c[1], "Monto vendido", money(d.monto.sum(), 2))
    kpi(c[2], "Cobrado", money(d.cobrado.sum(), 2))
    kpi(c[3], "Despachos sin pago", f"{int(d.despacho_sin_pago.sum())}", est="ok" if d.despacho_sin_pago.sum() == 0
        else "bad")
    if not d.empty:
        a, b = st.columns(2)
        with a:
            g = d.groupby("producto", as_index=False).cantidad.sum().sort_values("cantidad")
            fig = px.bar(g, x="cantidad", y="producto", orientation="h", color_discrete_sequence=[GUINDA],
                         title="Unidades por producto")
            fig.update_yaxes(title_text="")
            figura(fig)
        with b:
            g = d.groupby("medio_pago").size().reset_index(name="Pedidos")
            fig = px.pie(g, names="medio_pago", values="Pedidos", hole=.55, title="Medios de pago",
                         color_discrete_sequence=[GUINDA, TEAL, ORO, "#C9A0A7", "#9CA3AF"])
            figura(fig)
        table(d[["id", "fecha", "producto", "cantidad", "canal_venta", "medio_pago", "estado_pedido", "monto"]],
              height=300)


RUTAS = {"resumen": pagina_resumen, "tablero": pagina_tablero, "recomendaciones": pagina_recomendaciones,
         "diagnostico": pagina_diagnostico, "crm": pagina_crm, "etl": pagina_etl, "modelo": pagina_modelo,
         "erp": pagina_erp, "bi_pyme": pagina_bi_pyme}
RUTAS[page]()
st.markdown('<div class="pie">SI-085 Aplicaciones de Negocios Electrónicos, UNI-FIIS. Prototipo académico con datos '
            'ficticios.</div>', unsafe_allow_html=True)
