"""Nexo BI · Prototipo de Business Intelligence interno para una startup SaaS (ERP ligero para PYMEs).

Ejecutar:  python -m streamlit run app.py
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

import engine as e

PRIMARY = "#873245"
ACCENT = "#D8B67D"

st.set_page_config(page_title="Nexo BI | BI interno de la startup", page_icon="📊", layout="wide")

if "db" not in st.session_state:
    st.session_state.db = e.make_db()
db = st.session_state.db

st.markdown(
    """
<style>
[data-testid="stSidebar"] {background:#f5eee5}
[data-testid="stMetric"] {border:1px solid #e7ded2;border-radius:12px;padding:14px;background:#fffcf8}
[data-testid="stMetricLabel"] {color:#6c5d55}
.hero {background:#702333;color:white;border-radius:14px;padding:23px 28px;margin-bottom:18px}
.hero h1 {margin:0;color:white;font-size:2rem}
.hero p {margin:7px 0 0;color:#f3e3ce}
.eyebrow {font-size:11px;letter-spacing:2px;color:#e9c88e;font-weight:700}
.pill {display:inline-block;padding:2px 10px;border-radius:999px;font-size:12px;font-weight:700;margin-right:6px}
.p-Alta {background:#f8d7da;color:#842029}
.p-Media {background:#fff3cd;color:#7a5a00}
.p-Baja {background:#e2e3f3;color:#3d3f7a}
.p-En-meta {background:#d1e7dd;color:#0f5132}
.p-Sin-datos {background:#e9ecef;color:#495057}
.tag {color:#6c5d55;font-size:13px}
</style>
""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Utilidades de presentación
# ---------------------------------------------------------------------------
def df(sql: str, args: tuple = ()) -> pd.DataFrame:
    return pd.read_sql_query(sql, db, params=args)


def money(n) -> str:
    if n is None or pd.isna(n):
        return "—"
    return f"−S/ {abs(n):,.2f}" if n < 0 else f"S/ {n:,.2f}"


def pct(n, d=None) -> str:
    if d is not None:
        return f"{100 * n / d:.1f}%" if d else "—"
    return "—" if n is None else f"{n:.1f}%"


def num(n, unit: str = "") -> str:
    return "—" if n is None else f"{n:.1f}{unit}"


def metric_row(items) -> None:
    for col, (label, value) in zip(st.columns(len(items)), items):
        col.metric(label, value)


def hero(title: str, sub: str) -> None:
    st.markdown(
        f'<div class="hero"><div class="eyebrow">NEXO BI · UNI / FIIS · PROTOTIPO ACADÉMICO</div>'
        f"<h1>{title}</h1><p>{sub}</p></div>",
        unsafe_allow_html=True,
    )


def style_fig(fig, height: int = 310):
    fig.update_layout(height=height, margin=dict(l=12, r=12, t=55, b=15), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(size=12), title_font_size=16)
    return fig


def bar(data: pd.DataFrame, x: str, y: str, title: str) -> None:
    if data.empty:
        st.info("No hay datos para este filtro.")
        return
    fig = px.bar(data, x=x, y=y, title=title, color_discrete_sequence=[PRIMARY])
    st.plotly_chart(style_fig(fig), width="stretch")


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
}


def table(data: pd.DataFrame, raw: bool = False) -> None:
    """Tabla con encabezados legibles, decimales redondeados y vacíos como «—»."""
    if not raw and not data.empty:
        data = data.copy()
        for c in data.columns:
            if pd.api.types.is_float_dtype(data[c]):
                data[c] = data[c].round(1)
        data = data.astype(object).where(data.notna(), "—")
        data.columns = [NOMBRES.get(c, c[:1].upper() + c[1:].replace("_", " ")) if c.islower() or "_" in c else c
                        for c in data.columns]
    st.dataframe(data, width="stretch", hide_index=True)


def download(data: pd.DataFrame, name: str) -> None:
    st.download_button("Descargar CSV", data.to_csv(index=False).encode("utf-8-sig"), name, "text/csv", key=name)


def pill(prioridad: str) -> str:
    return f'<span class="pill p-{prioridad.replace(" ", "-")}">{prioridad}</span>'


def action(fn, *args) -> None:
    """Ejecuta una operación OLTP y muestra el resultado tras recargar."""
    try:
        result = fn(*args)
        ref = f": #{result}" if isinstance(result, int) else ""
        st.session_state.flash = f"Operación registrada en OLTP{ref}. Ejecuta el ETL para actualizar el BI."
        st.rerun()
    except (ValueError, e.sqlite3.Error) as ex:
        st.error(str(ex))


def estado(valor, meta, menor_es_mejor: bool = False) -> str:
    if valor is None:
        return "Sin datos"
    ok = valor <= meta if menor_es_mejor else valor >= meta
    return "✅ En meta" if ok else "⚠️ Bajo meta" if not menor_es_mejor else "⚠️ Sobre meta"


def month_selector(key: str) -> str:
    months = [e.month(i) for i in range(-6, 1)]
    return st.selectbox("Mes de análisis", months, index=len(months) - 2, key=key,
                        format_func=lambda m: f"{m} (en curso)" if m == e.month() else m)


# ---------------------------------------------------------------------------
# Navegación
# ---------------------------------------------------------------------------
PAGES = [
    "Inicio",
    "BI de la startup",
    "Recomendaciones",
    "Diagnóstico (drill-down)",
    "CRM transaccional",
    "ETL y Data Warehouse",
    "Modelo y técnicas",
    "Fuentes y referencias",
    "ERP de la PYME (auxiliar)",
    "BI de la PYME (auxiliar)",
]

with st.sidebar:
    st.markdown("## Nexo BI")
    st.caption("BI interno de la startup · ERP ligero para PYMEs")
    page = st.radio("Módulos", PAGES, key="page")
    st.divider()
    st.caption("Datos ficticios · sesión de demostración")
    st.metric("Cambios pendientes de ETL", e.pending(db))
    last = e.rows(db, "SELECT * FROM etl_log ORDER BY id DESC LIMIT 1")[0]
    st.caption("Última carga: " + last["fecha"].replace("T", " "))
    if st.button("Reiniciar demo", help="Borra los cambios de esta sesión y repone los datos ficticios."):
        db.close()
        st.session_state.db = e.make_db()
        st.rerun()

if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))


# ---------------------------------------------------------------------------
# Inicio
# ---------------------------------------------------------------------------
if page == "Inicio":
    hero("De los datos a las decisiones",
         "BI interno para dirigir la captación, retención, rentabilidad y calidad del servicio SaaS.")

    st.subheader("¿Qué hace el sistema?")
    st.write(
        "Nexo BI **examina** los datos de cinco fuentes de la startup, los **integra** en un Data Warehouse, "
        "**mide** los indicadores del negocio contra sus metas y **recomienda** acciones concretas, "
        "con prioridad y responsable."
    )
    steps = [
        ("1 · Examina", "CRM, facturación SaaS, marketing, soporte/encuestas y telemetría del ERP."),
        ("2 · Integra", "ETL incremental: valida, concilia y carga dimensiones y hechos sin duplicar."),
        ("3 · Mide", "CAC, activación, conversión, churn, NPS, FCR, margen, LTV/CAC y punto de equilibrio."),
        ("4 · Recomienda", "Compara cada KPI con su meta, baja al detalle (drill-down) hasta la causa principal "
                           "y propone qué hacer, quién y a qué clientes."),
    ]
    for col, (title, text) in zip(st.columns(4), steps):
        with col.container(border=True):
            st.markdown(f"**{title}**")
            st.write(text)

    mc = e.ultimo_cerrado()
    recs = e.recomendaciones(db, mc)
    k = e.kpis(db, mc)
    st.caption(f"Resumen del último mes cerrado: {mc}.")
    metric_row([
        ("PYMEs facturadas", k["facturadas"]),
        ("Ingreso SaaS", money(k["ingreso"])),
        ("Acciones de prioridad alta", sum(r["prioridad"] == "Alta" for r in recs)),
        ("Cambios pendientes de ETL", e.pending(db)),
    ])

    st.subheader("Lo que el sistema recomienda hoy")
    for r in [r for r in recs if r["prioridad"] in ("Alta", "Media")][:4]:
        st.markdown(f"{pill(r['prioridad'])} **{r['indicador']}** — {r['recomendacion']} "
                    f"<span class='tag'>({r['responsable']})</span>", unsafe_allow_html=True)
    st.caption("Detalle completo, evidencia y clientes a contactar en el módulo **Recomendaciones**.")

    st.subheader("Cuatro objetivos del BI interno")
    cols = st.columns(2)
    objetivos = [
        ("O1 · Captación y activación", "Reducir CAC y mejorar conversión y onboarding."),
        ("O2 · Retención", "Reducir churn y mejorar NPS y LTV."),
        ("O3 · Rentabilidad", "Controlar ingresos SaaS, margen y punto de equilibrio."),
        ("O4 · Calidad del servicio", "Medir adopción, soporte y cumplimiento del candado de pago."),
    ]
    for i, (a, b) in enumerate(objetivos):
        with cols[i % 2].container(border=True):
            st.markdown(f"**{a}**")
            st.write(b)

    st.subheader("Recorrido de demostración")
    st.markdown(
        "1. Abre **BI de la startup** en el mes en curso y anota altas, conversión e ingresos.\n"
        "2. En **CRM transaccional** registra una PYME ficticia: iniciar prueba → activar → convertir a pago.\n"
        "3. Observa los **cambios pendientes**: el BI todavía no cambia (OLTP ≠ Data Warehouse).\n"
        "4. En **ETL y Data Warehouse** ejecuta la carga incremental; repítela para comprobar que no duplica.\n"
        "5. Vuelve al **BI de la startup** y a **Recomendaciones** para ver los indicadores y acciones actualizados."
    )
    st.info("El ERP es el producto que vendemos; sus ventas no son ingresos de la startup. "
            "Los módulos de ERP y BI de la PYME son auxiliares: aportan telemetría de uso y calidad.")


# ---------------------------------------------------------------------------
# BI de la startup
# ---------------------------------------------------------------------------
elif page == "BI de la startup":
    hero("BI interno · Startup", "Ingresos SaaS, captación, retención, rentabilidad y calidad del servicio.")
    m = month_selector("bi_mes")
    k = e.kpis(db, m)
    if k["parcial"]:
        st.caption(f"Mes en curso: corte parcial al {k['fin']}.")

    metric_row([("Ingresos SaaS", money(k["ingreso"])), ("Margen directo", money(k["margen"])),
                ("PYMEs activas al corte", k["activas"]), ("Churn del mes", pct(k["churn"]))])
    metric_row([("CAC marketing", money(k["cac"])), ("LTV estimado", money(k["ltv"])),
                ("LTV / CAC", "—" if k["ltv_cac"] is None else f"{k['ltv_cac']:.2f}"),
                ("Resultado tras fijo (*)", money(k["resultado"]))])
    st.caption(f"(*) S/ {e.COSTO_FIJO:,} de costo fijo mensual ilustrativo. CAC solo considera marketing. "
               "LTV = margen mensual por PYME facturada / churn; no se estima si el churn es cero.")

    st.subheader("Indicadores frente a metas a 12 meses")
    metas = pd.DataFrame([
        ["CAC", money(k["cac"]), f"S/ {e.METAS['cac']}", estado(k["cac"], e.METAS["cac"], True)],
        ["Activación ≤ 7 días", pct(k["activacion"]), f"{e.METAS['activacion']}%",
         estado(k["activacion"], e.METAS["activacion"])],
        ["Conversión a pago", pct(k["conversion"]), f"≥ {e.METAS['conversion']}%",
         estado(k["conversion"], e.METAS["conversion"])],
        ["Churn mensual", pct(k["churn"]), f"≤ {e.METAS['churn']}%", estado(k["churn"], e.METAS["churn"], True)],
        ["NPS", num(k["nps"]), str(e.METAS["nps"]), estado(k["nps"], e.METAS["nps"])],
        ["LTV / CAC", "—" if k["ltv_cac"] is None else f"{k['ltv_cac']:.2f}", f"{e.METAS['ltv_cac']:.1f}",
         estado(k["ltv_cac"], e.METAS["ltv_cac"])],
        ["FCR", pct(k["fcr"]), f"{e.METAS['fcr']}%", estado(k["fcr"], e.METAS["fcr"])],
        ["Primera respuesta", num(k["respuesta_min"], " min"), f"< {e.METAS['respuesta_min']} min",
         estado(k["respuesta_min"], e.METAS["respuesta_min"], True)],
        ["Despachos sin pago (histórico)", str(k["despachos_sin_pago"]), "0",
         estado(k["despachos_sin_pago"], 0, True)],
    ], columns=["Indicador", "Valor", "Meta", "Estado"])
    table(metas)
    st.caption("Metas referenciales del modelo de negocio; los valores provienen de datos sintéticos.")

    a, b = st.columns(2)
    with a:
        monthly = df("SELECT mes, SUM(ingreso) AS Ingresos, SUM(ingreso - costo) AS Margen "
                     "FROM fact_finanzas GROUP BY mes ORDER BY mes")
        fig = px.line(monthly, x="mes", y=["Ingresos", "Margen"], markers=True,
                      title="Evolución de ingresos SaaS y margen", color_discrete_sequence=[PRIMARY, ACCENT])
        fig.update_layout(legend_title_text="", yaxis_title="S/")
        st.plotly_chart(style_fig(fig), width="stretch")
    with b:
        canales = pd.DataFrame(k["canales"])
        bar(canales.rename(columns={"nuevas_pymes": "conversiones"}), "canal", "conversiones",
            "Nuevas PYMEs de pago por canal")

    st.subheader("CRM · Embudo de la cohorte captada en el mes")
    metric_row([("Prospectos", k["prospectos"]), ("Pruebas", k["pruebas"]),
                ("Activación ≤ 7 días (*)", pct(k["activacion"])), ("Conversión acumulada", pct(k["conversion"]))])
    funnel = pd.DataFrame({"Etapa": ["Prospectos", "Pruebas", "Activados", "Pagados"],
                           "PYMEs": [k["prospectos"], k["pruebas"], k["activados"], k["pagados"]]})
    fig = px.funnel(funnel, x="PYMEs", y="Etapa", color_discrete_sequence=[PRIMARY])
    st.plotly_chart(style_fig(fig, 280).update_layout(margin=dict(t=10)), width="stretch")
    st.caption("(*) Cohorte observada hasta el corte; pruebas recientes aún pueden activarse. "
               "La activación se registra en CRM como proxy del primer pedido.")

    st.subheader("Satisfacción y soporte")
    metric_row([("NPS", num(k["nps"])), ("FCR", pct(k["fcr"])),
                ("Primera respuesta", num(k["respuesta_min"], " min")), ("Tickets del mes", k["tickets"])])

    st.subheader("Detalle comercial por canal")
    detalle = canales.rename(columns={"costo": "inversión", "nuevas_pymes": "nuevas PYMEs", "cac": "CAC"}).round(2)
    table(detalle)
    download(detalle, "captacion.csv")


# ---------------------------------------------------------------------------
# Recomendaciones
# ---------------------------------------------------------------------------
elif page == "Recomendaciones":
    hero("Recomendaciones", "Qué examina el sistema, qué encontró y qué acción propone a cada área.")
    with st.expander("¿Cómo se generan las recomendaciones?", expanded=False):
        st.markdown(
            "1. **Examina** el Data Warehouse (no el OLTP): CRM, facturación, marketing, soporte, encuestas "
            "y pedidos del ERP como evidencia de uso.\n"
            "2. **Calcula** los KPI del mes seleccionado y los **compara** con las metas a 12 meses y su línea base.\n"
            "3. **Asigna prioridad**: *Alta* si está peor que la línea base o pone en riesgo el negocio; "
            "*Media* si no alcanza la meta; *En meta* si la cumple.\n"
            "4. **Propone** una acción, el área responsable y la lista de clientes sobre los que actuar.\n\n"
            "Son reglas de negocio transparentes (analítica prescriptiva básica). No hay un modelo predictivo "
            "entrenado: la predicción de churn queda como fase futura (CRISP-DM)."
        )
    m = month_selector("rec_mes")
    recs = e.recomendaciones(db, m)
    k = e.kpis(db, m)
    if e.pending(db):
        st.warning(f"Hay {e.pending(db)} cambios en OLTP aún no cargados. Ejecuta el ETL para incluirlos.")

    counts = {p: sum(r["prioridad"] == p for r in recs) for p in e.PRIORIDADES}
    metric_row([("Prioridad alta", counts["Alta"]), ("Prioridad media", counts["Media"]),
                ("Prioridad baja", counts["Baja"]), ("En meta", counts["En meta"])])

    filtro = st.multiselect("Mostrar prioridades", e.PRIORIDADES, default=["Alta", "Media", "Baja"])
    for r in [r for r in recs if r["prioridad"] in filtro]:
        with st.container(border=True):
            st.markdown(f"{pill(r['prioridad'])} <span class='tag'>{r['objetivo']} · {r['area']} · "
                        f"Responsable: {r['responsable']}</span>", unsafe_allow_html=True)
            st.markdown(f"**{r['indicador']}** — {r['hallazgo']}")
            st.markdown(f"➡️ **Recomendación:** {r['recomendacion']}")

    st.subheader("Clientes a contactar (riesgo de abandono)")
    riesgo = pd.DataFrame(e.cuentas_en_riesgo(db))
    if riesgo.empty:
        st.success("No hay clientes de pago con señales de riesgo.")
    else:
        nivel = st.radio("Nivel de riesgo", ["Alto", "Medio", "Todos"], horizontal=True)
        vista = riesgo if nivel == "Todos" else riesgo[riesgo.riesgo == nivel]
        vista = vista[["pyme", "rubro", "canal", "riesgo", "puntaje", "motivos", "ultimo_pedido", "accion"]]
        table(vista.rename(columns={"ultimo_pedido": "último pedido", "accion": "acción sugerida"}))
        download(vista, "clientes_en_riesgo.csv")
        st.caption("Puntaje por reglas: sin pedidos en 30 días (+3), NPS detractor (+2) o pasivo (+1), "
                   "ticket no resuelto al primer contacto en 90 días (+1), cliente con menos de 60 días (+1). "
                   "Riesgo alto ≥ 4.")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Pruebas estancadas (> 7 días)")
        estancadas = pd.DataFrame(e.pruebas_estancadas(db))
        if estancadas.empty:
            st.success("No hay pruebas estancadas.")
        else:
            table(estancadas[["nombre", "canal", "prueba", "dias_en_prueba"]])
            st.caption("Acción: acompañar la primera venta en el ERP (onboarding).")
    with c2:
        st.subheader("Activadas sin pago")
        sin_pago = pd.DataFrame(e.activados_sin_pago(db))
        if sin_pago.empty:
            st.success("Todas las PYMEs activadas ya pagan.")
        else:
            table(sin_pago[["nombre", "canal", "activacion"]])
            st.caption("Acción: seguimiento comercial con oferta de primer mes.")

    download(pd.DataFrame(recs), f"recomendaciones_{m}.csv")


# ---------------------------------------------------------------------------
# Diagnóstico drill-down
# ---------------------------------------------------------------------------
elif page == "Diagnóstico (drill-down)":
    hero("Diagnóstico · del KPI a la causa principal",
         "Cuando un indicador no gusta, el BI baja de nivel hasta el cliente, el ticket o el prospecto concreto.")
    st.markdown("**Ruta del análisis:** ① KPI frente a su meta → ② desglose por dimensión (canal, categoría) → "
                "③ registros concretos → ④ causa principal (Pareto) → ⑤ acción y responsable.")
    c1, c2, c3 = st.columns([2, 1, 1])
    ind = c1.selectbox("Indicador que no gusta", e.DIAGNOSTICOS, index=e.DIAGNOSTICOS.index("FCR (soporte)"),
                       key="diag_ind")
    with c2:
        m = month_selector("diag_mes")
    alcance = c3.radio("Casos a revisar", ["6 meses hasta el mes elegido", "Solo el mes"], key="diag_alc",
                       help="El mes puede tener pocos casos; seis meses dan una causa más confiable.")
    d = e.diagnostico(db, ind, m, historico=alcance != "Solo el mes")

    def fmt(v):
        if v is None:
            return "—"
        return money(v) if d["formato"] == "soles" else f"{v:.1f} %" if d["formato"] == "%" else f"{v:.1f}"

    st.subheader("① KPI frente a la meta")
    estado_txt = "Sin datos" if d["cumple"] is None else "✅ En meta" if d["cumple"] else "⚠️ Fuera de meta"
    metric_row([(f"{ind} · {d['mes']}", fmt(d["valor"])), ("Meta a 12 meses", fmt(d["meta"])), ("Estado", estado_txt)])
    if d["cumple"]:
        st.info("El promedio está en meta, pero el desglose puede esconder un segmento con problemas.")

    st.subheader(f"② Desglose por {d['dimension'].lower()} · {d['alcance']}")
    des = pd.DataFrame(d["desglose"])
    if des.empty:
        st.info("No hay datos en este alcance.")
    else:
        table(des)
        if d["foco_texto"]:
            st.warning(f"**Foco:** {d['foco_texto']}")

    st.subheader("③ Registros concretos")
    reg = pd.DataFrame(d["registros"])
    if reg.empty:
        st.success("No hay casos que revisar en este alcance.")
    else:
        st.caption(f"{len(reg)} casos: clientes, prospectos o tickets sobre los que se puede actuar.")
        table(reg)
        download(reg, f"drilldown_{ind.split()[0].lower()}_{d['mes']}.csv")

    st.subheader("④ Causa principal (Pareto)")
    cau = pd.DataFrame(d["causas"])
    if cau.empty:
        st.info("Sin causas registradas.")
    else:
        fig = px.bar(cau, x="causa", y="casos", text="pct", title="Casos por causa (% del total)",
                     color_discrete_sequence=[PRIMARY])
        fig.update_traces(texttemplate="%{text:.0f} %", textposition="outside")
        st.plotly_chart(style_fig(fig), width="stretch")
        st.error(f"**Causa principal:** {d['causa_principal']} "
                 f"({d['causas'][0]['casos']} de {sum(c['casos'] for c in d['causas'])} casos).")

    st.subheader("⑤ Acción recomendada")
    if d["accion"]:
        st.success(f"➡️ {d['accion']}  \n**Responsable:** {d['responsable']}. "
                   "Después de actuar, volver a medir el mismo KPI y segmento para comprobar el efecto.")
    st.caption("Reglas transparentes sobre el Data Warehouse; no es un modelo entrenado. La causa principal indica "
               "dónde mirar primero, no prueba causalidad.")


# ---------------------------------------------------------------------------
# CRM transaccional
# ---------------------------------------------------------------------------
elif page == "CRM transaccional":
    hero("CRM · Nuestra startup", "Registra prospectos y su ciclo: prueba, activación, pago y cancelación.")
    with st.form("lead"):
        name = st.text_input("Nombre de la PYME")
        channel = st.selectbox("Canal de captación (¿Cómo nos conociste?)", e.ACQ)
        zone = st.selectbox("Distrito", e.ZONES)
        plan = st.selectbox("Plan de interés", list(e.PLANES),
                            format_func=lambda p: f"{p} · S/ {e.PLANES[p][0]} al mes")
        st.caption("En producción el canal llega solo: UTM del enlace (Instagram, TikTok), código de referido o "
                   "código de convenio del gremio. La pregunta del formulario es el respaldo si no hay huella.")
        submit = st.form_submit_button("Registrar prospecto", type="primary")
    if submit:
        action(e.lead, db, name, channel, zone, e.CAPTURA[channel], plan)

    clientes = df("SELECT id, nombre, distrito, canal, plan, captura, alta, prueba, activacion, conversion, baja, motivo_baja "
                  "FROM oltp_pyme ORDER BY id DESC")
    table(clientes)
    lookup = dict(zip(clientes.id, clientes.nombre))
    c1, c2 = st.columns(2)
    pid = c1.selectbox("Cliente", list(lookup), format_func=lambda i: f"#{i} · {lookup[i]}")
    etapa = c2.selectbox("Acción", ["Iniciar prueba", "Activar", "Convertir a pago", "Cancelar suscripción"])
    motivo = None
    if etapa == "Cancelar suscripción":
        motivo = st.selectbox("Motivo de baja (necesario para el diagnóstico)", e.MOTIVOS_BAJA)
    if st.button("Registrar etapa", type="primary"):
        action(e.crm_action, db, int(pid), etapa, motivo)
    st.caption("Planes: Básico S/ 49, Plus S/ 79 y Pro S/ 99 al mes; el costo directo (nube, facturación "
               "electrónica, pasarela y soporte) es S/ 24, S/ 38 y S/ 46. Una baja conserva los ingresos ya devengados.")


# ---------------------------------------------------------------------------
# ETL y Data Warehouse
# ---------------------------------------------------------------------------
elif page == "ETL y Data Warehouse":
    hero("Integración · ETL", "Extracción, transformación, carga y conciliación de las fuentes OLTP.")
    metric_row([("Pedidos OLTP", e.scalar(db, "SELECT COUNT(*) FROM oltp_pedido")),
                ("Pedidos DW", e.scalar(db, "SELECT COUNT(*) FROM fact_pedidos")),
                ("Cambios pendientes", e.pending(db)),
                ("Eventos históricos DW", e.scalar(db, "SELECT COUNT(*) FROM fact_eventos"))])
    st.write("**Extracción:** bitácora de cambios → **Transformación:** claves, importes, fechas y métricas → "
             "**Carga:** dimensiones y hechos → **Validación:** conciliación de conteos y montos.")
    if st.button("Ejecutar ETL incremental ahora", type="primary"):
        try:
            r = e.etl(db)
            st.session_state.flash = (f"Carga completada: {r['eventos']} cambios procesados y {r['pedidos']} "
                                      "pedidos actualizados; conciliación correcta.")
            st.rerun()
        except Exception as ex:  # el ETL revierte la transacción completa
            st.error(f"Error en ETL; transacción revertida: {ex}")
    st.info("Frecuencia propuesta en producción: telemetría del ERP cada 15 min; CRM, facturación, marketing y "
            "soporte diario; cierre financiero mensual. En la demo la ejecución es manual para mostrar el "
            "antes y el después.")

    st.subheader("Bitácora de cargas")
    logs = df("SELECT * FROM etl_log ORDER BY id DESC")
    table(logs)
    download(logs, "etl_log.csv")

    st.subheader("Explorador de tablas")
    names = [r["name"] for r in e.rows(db, "SELECT name FROM sqlite_master WHERE type = 'table' AND "
                                           "(name LIKE 'oltp_%' OR name LIKE 'dim_%' OR name LIKE 'fact_%' "
                                           "OR name = 'cambios') ORDER BY name")]
    t = st.selectbox("Tabla física", names, index=names.index("fact_pedidos"))
    data = df(f'SELECT * FROM "{t}"')
    st.caption(f"{len(data)} registros · vista de las primeras 200 filas")
    table(data.head(200), raw=True)
    download(data, f"{t}.csv")
    st.download_button("Exportar base SQLite completa", db.serialize(), "nexo_bi.sqlite", "application/octet-stream")
    st.caption("Historial acumulable: eventos por secuencia, cortes financieros por PYME y mes, y hechos por pedido. "
               "En producción se propone conservar tres años, sujeto a privacidad y capacidad.")


# ---------------------------------------------------------------------------
# Modelo y técnicas
# ---------------------------------------------------------------------------
elif page == "Modelo y técnicas":
    hero("Modelo dimensional y técnicas", "HEFESTO · Data Mart financiero prioritario y modelo ampliado.")
    st.graphviz_chart(
        """digraph {
        graph [rankdir=LR bgcolor="transparent"];
        node [shape=box style="rounded,filled" fillcolor="#F4E8D7" color="#873245" fontname="Helvetica"];
        fact [label="FACT_FINANZAS\\n1 fila por PYME y mes\\nIngreso SaaS · Costo directo · Margen" fillcolor="#D8B67D"];
        PYME -> fact; Tiempo -> fact;
        crm [label="FACT_CRM\\nhitos por PYME"]; mk [label="FACT_MARKETING\\ncanal × mes"];
        PYME -> crm; Canal_captacion -> mk; Tiempo -> mk;
        }"""
    )
    st.markdown("**Grano del Data Mart prioritario:** una PYME por mes. Las tasas se recalculan desde sus "
                "numeradores y denominadores; los hechos se agregan por dimensiones comunes antes de cruzarse.")
    table(pd.DataFrame([
        ["FACT_FINANZAS", "PYME × mes", "Ingreso SaaS, costo directo", "PYME, mes"],
        ["FACT_CRM", "PYME (hitos acumulativos)", "Alta, prueba, activación, conversión, baja", "PYME, fechas"],
        ["FACT_MARKETING", "Canal × mes", "Gasto de marketing", "Canal, mes"],
        ["FACT_TICKETS / ENCUESTAS", "Ticket / respuesta", "Minutos, FCR / puntuación NPS", "PYME, fecha"],
        ["FACT_PEDIDOS", "Pedido (proxy de uso)", "Cantidad, bandera sin pago, tiempo de validación",
         "PYME, fecha, canal, pago, zona, estado"],
        ["FACT_EVENTOS", "Evento de origen", "Secuencia, fecha, tipo, acción", "Entidad, fecha"],
    ], columns=["Hechos", "Granularidad", "Medidas / variables", "Dimensiones"]))

    st.subheader("Técnicas de análisis")
    table(pd.DataFrame([
        ["Descriptiva", "¿Qué pasó?", "KPIs, evolución y embudo", "Implementada"],
        ["Diagnóstica", "¿Por qué?", "Comparación por canal, cohorte y metas", "Implementada"],
        ["Prescriptiva", "¿Qué hacer?", "Recomendaciones por reglas y clientes a contactar", "Implementada (reglas)"],
        ["Predictiva", "¿Qué ocurrirá?", "Regresión logística de churn; pronóstico de ingresos", "Fase futura (CRISP-DM)"],
    ], columns=["Técnica", "Pregunta", "Aplicación", "Estado"]))
    st.caption("Prototipo: Python + SQLite en memoria + Pandas + Plotly + Streamlit. Producción propuesta: "
               "Pentaho/Python + PostgreSQL + Power BI.")


# ---------------------------------------------------------------------------
# Fuentes y referencias
# ---------------------------------------------------------------------------
elif page == "Fuentes y referencias":
    hero("Fuentes y referencias", "De dónde salen los datos y para qué se usó cada referencia.")
    st.subheader("Fuentes de datos que examina el sistema")
    table(pd.DataFrame([
        ["CRM propio", "Altas, prueba, activación, conversión, baja, canal y rubro",
         "Embudo, conversión, churn y clientes en riesgo", "Diaria"],
        ["Facturación SaaS", "Ingreso y costo directo por PYME y mes",
         "Ingresos, margen, LTV y punto de equilibrio", "Diaria; cierre mensual"],
        ["Marketing", "Inversión por canal y mes", "CAC por canal y reasignación de presupuesto", "Diaria"],
        ["Soporte y encuestas", "Tickets, minutos de respuesta, FCR y puntuación NPS",
         "Calidad de atención, satisfacción y detractores a contactar", "Diaria"],
        ["ERP / telemetría", "Pedidos por PYME, fechas y bandera de despacho sin pago",
         "Uso del producto (adopción) y cumplimiento del candado", "Cada 15 min (propuesto)"],
    ], columns=["Fuente", "Qué datos aporta", "Para qué se usa", "Frecuencia"]))
    st.caption("En el prototipo todas las fuentes son simuladas con datos sintéticos (semilla 85).")

    st.subheader("¿Cómo se captura la información? (y cómo sabemos el canal)")
    table(pd.DataFrame([
        ["Instagram / TikTok", "Enlace con UTM (utm_source, utm_campaign) en el anuncio o la bio",
         "La landing lee la UTM y la guarda en el registro del prospecto"],
        ["Referidos", "Código de referido del cliente que recomienda", "Se ingresa al registrarse; vincula a ambos"],
        ["Gremios", "Código de convenio del gremio", "Se ingresa al registrarse; aplica el descuento del convenio"],
        ["Sin huella", "Pregunta obligatoria «¿Cómo nos conociste?»", "Respaldo cuando no hay UTM ni código"],
        ["Facturación SaaS", "Cobro de la suscripción (pasarela y comprobante)", "Exportación diaria por API/CSV"],
        ["Soporte y NPS", "Ticket en la mesa de ayuda (con categoría) y encuesta dentro del ERP",
         "API diaria; la categoría permite llegar a la causa"],
        ["ERP / telemetría", "Eventos de uso que el propio ERP registra (pedido, pago, despacho)",
         "Bitácora de cambios leída cada 15 min"],
    ], columns=["Fuente / canal", "Cómo se captura", "Cómo llega al BI"]))
    st.caption("Atribución al primer contacto: el canal del primer registro queda fijo en el CRM y alimenta "
               "dim_canal_captacion; así el CAC y la conversión se calculan por canal.")

    st.subheader("Referencias bibliográficas y su uso")
    table(pd.DataFrame([
        ["Bernabeu (2010). HEFESTO v2.0", "Metodología principal: guía los 4 pasos (requerimientos, OLTP, "
         "modelo lógico y ETL)."],
        ["Forero-Castañeda y Sánchez-García (2021). Kimball", "Diseño en estrella y dimensiones compartidas "
         "para integrar los Data Marts."],
        ["Chapman et al. (2000). CRISP-DM 1.0", "Plan de la fase futura: modelo de predicción de churn."],
        ["Perales-Domínguez et al. (2024)", "Comparar metodologías de BI y justificar la elección de HEFESTO."],
        ["UNI-FIIS (s. f.). Caso HEFESTO en una pyme", "Material del curso usado como ejemplo de aplicación."],
        ["Loza Sánchez et al. (2026a, b, c). Avances del curso", "Modelo de negocio: precios, supuestos "
         "(S/ 64 y S/ 32), canales y metas de los KPI."],
    ], columns=["Referencia", "Para qué se usó"]))


# ---------------------------------------------------------------------------
# Módulos auxiliares: ERP y BI de la PYME (telemetría del producto)
# ---------------------------------------------------------------------------
elif page == "ERP de la PYME (auxiliar)":
    hero("ERP ligero · Operaciones de la PYME", "Registra un pedido, confirma su pago y prueba el candado de despacho.")
    st.caption("Módulo auxiliar: genera la telemetría de uso y calidad que examina el BI interno.")
    pymes = e.rows(db, "SELECT id, nombre FROM oltp_pyme WHERE conversion IS NOT NULL AND baja IS NULL ORDER BY id")
    lookup = {p["id"]: p["nombre"] for p in pymes}
    pid = st.selectbox("PYME activa", list(lookup), format_func=lookup.get)
    tab1, tab2, tab3 = st.tabs(["Registrar pedido", "Gestionar pedido", "Inventario"])
    with tab1:
        products = e.rows(db, "SELECT * FROM oltp_producto")
        labels = {p["id"]: f"{p['nombre']} · {money(p['precio'])}" for p in products}
        with st.form("neworder"):
            product = st.selectbox("Producto", list(labels), format_func=labels.get)
            qty = st.number_input("Cantidad", 1, 100, 1)
            canal = st.selectbox("Canal", e.CHANNELS)
            zona = st.selectbox("Distrito de entrega", e.ZONES)
            submit = st.form_submit_button("Registrar pedido", type="primary")
        if submit:
            action(e.create_order, db, pid, product, int(qty), canal, zona)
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
                action(e.order_action, db, pid, int(oid), "Pagar", method)
            if b.button("Despachar"):
                action(e.order_action, db, pid, int(oid), "Despachar", method)
            if c.button("Marcar entregado"):
                action(e.order_action, db, pid, int(oid), "Entregar", method)
            s = e.rows(db, "SELECT estado, pago, despacho FROM oltp_pedido WHERE id = ?", (int(oid),))[0]
            st.write(f"Estado actual: **{s['estado']}**")
            st.caption(f"Pago confirmado: {s['pago'] or 'No'} | Despacho: {s['despacho'] or 'No'}")
    with tab3:
        table(df("SELECT p.nombre AS producto, s.stock, p.precio FROM oltp_stock s "
                 "JOIN oltp_producto p ON p.id = s.producto WHERE s.pyme = ?", (pid,)))
        st.caption("El stock se reserva al registrar el pedido. Reposición y devoluciones no se incluyen.")

elif page == "BI de la PYME (auxiliar)":
    hero("Mi negocio · BI operativo de la PYME", "Vista aislada por PYME: pedidos, cobros y entregas.")
    st.caption("Valor agregado para el cliente; no forma parte del BI interno de la startup.")
    ps = e.rows(db, "SELECT id, nombre FROM dim_pyme ORDER BY id")
    lookup = {x["id"]: x["nombre"] for x in ps}
    pid = st.selectbox("PYME (rol simulado)", list(lookup), format_func=lookup.get)
    period = st.radio("Periodo", ["Hoy", "Mes actual", "Todo el histórico"], horizontal=True)
    d = df("SELECT * FROM vw_pedidos WHERE pyme = ?", (pid,))
    if period == "Hoy":
        d = d[d.fecha == str(e.today())]
    elif period == "Mes actual":
        d = d[d.mes == e.month()]
    metric_row([("Pedidos", len(d)), ("Monto cobrado", money(d.cobrado.sum())),
                ("Despachos sin pago", int(d.despacho_sin_pago.sum()))])
    metric_row([("Monto vendido", money(d.monto.sum())),
                ("Entregas puntuales", pct(d.entrega_a_tiempo.sum(), d.entregado.sum())),
                ("Validación promedio", f"{d.seg_validacion.mean():.1f} s" if d.seg_validacion.notna().any() else "—")])
    a, b = st.columns(2)
    with a:
        bar(d.groupby("estado_pedido").size().reset_index(name="Pedidos"), "estado_pedido", "Pedidos",
            "Estado de pedidos")
    with b:
        bar(d.groupby("producto", as_index=False).cantidad.sum(), "producto", "cantidad", "Unidades por producto")
    st.subheader("Detalle analítico")
    out = d[["id", "fecha", "producto", "cantidad", "canal_venta", "medio_pago", "estado_pedido", "monto", "cobrado"]]
    table(out)
    download(out, "pedidos_bi.csv")

st.divider()
st.caption("SI-085 · Aplicaciones de Negocios Electrónicos · UNI-FIIS | Prototipo académico · datos sintéticos")
