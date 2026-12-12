# Nexo BI · BI interno para una startup SaaS

**Prototipo académico · UNI – FIIS · SI-085 Aplicaciones de Negocios Electrónicos**

La startup vende un ERP ligero por suscripción a PYMEs. Nexo BI es su **Business Intelligence interno**: examina los datos del propio negocio, mide si la captación, la retención y la rentabilidad van bien y **recomienda qué hacer**.

## ¿Qué hace el sistema?

| Paso | Qué hace | Detalle |
|---|---|---|
| 1. Examina | Lee cinco fuentes | CRM, facturación SaaS, marketing, soporte/encuestas y telemetría del ERP |
| 2. Integra | ETL incremental | Valida, concilia y carga un Data Warehouse en estrella, sin duplicar |
| 3. Mide | Calcula los KPI | CAC, activación, conversión, churn, NPS, FCR, margen, LTV/CAC y punto de equilibrio |
| 4. Recomienda | Compara con las metas | Prioriza (alta, media, baja, en meta), propone la acción, el responsable y los clientes a contactar |

Ejemplos de recomendaciones que genera con los datos de demostración:

- **Canales:** "Instagram: S/ 1,290 invertidos sin nuevas PYMEs de pago → reasignar hacia Referidos (CAC S/ 49)".
- **Punto de equilibrio:** "71 PYMEs facturadas; con un margen de S/ 35 por PYME se necesitan 229 para cubrir S/ 8,000 de costo fijo".
- **Retención:** lista de clientes en riesgo (sin pedidos en 30 días, NPS detractor, ticket no resuelto) con la acción sugerida.
- **Calidad:** "0 despachos sin pago: el candado del ERP cumple la propuesta de valor".

**Drill-down a la causa principal** (datos de demostración, 6 meses hasta noviembre de 2026):

| KPI que no gusta (nov.) | Desglose | Registros concretos | Causa principal |
|---|---|---|---|
| FCR 72,9 % (meta 80 %) | Categoría de ticket | 36 tickets con recontacto | Facturación electrónica (23 de 36) |
| NPS 28,9 (meta 50) | Último ticket del cliente | 11 detractores | Facturación electrónica (5 de 11) |
| Instagram sin pagos en noviembre | Canal → etapa del embudo | 84 prospectos de Instagram | No se activan o no inician la prueba (59 de 69) |
| Churn 5,4 % (meta ≤ 4 %) | Motivo de baja | 7 bajas con señales previas | No logró usar el ERP (4 de 7) |

**¿Cómo sabemos el canal?** Cada prospecto deja una huella al registrarse: UTM del enlace (Instagram, TikTok), código de referido o código del gremio; si no hay huella, la pregunta «¿Cómo nos conociste?». El CRM guarda el canal del primer contacto.

Las recomendaciones usan reglas de negocio transparentes (analítica prescriptiva básica). No hay un modelo predictivo entrenado; la predicción de churn queda como fase futura (CRISP-DM).

## Módulos (en el orden de la demo)

| Grupo | Módulo | Qué muestra |
|---|---|---|
| Presentar | Resumen ejecutivo | Titular del mes, ingreso, margen, camino al equilibrio, semáforo de 6 KPIs, alertas prioritarias y clientes a llamar |
| Analizar | Tablero de la startup | Pestañas de finanzas, captación, retención y calidad con gráficos frente a metas |
| Analizar | Recomendaciones | Acciones por prioridad y responsable, clientes en riesgo, pruebas estancadas y activadas sin pago |
| Analizar | Diagnóstico drill-down | KPI vs meta → desglose → registros concretos → Pareto con la causa principal → acción |
| Datos | CRM y captación | Cartera por etapa, registro de prospectos con canal y plan, cambio de etapa y motivo de baja |
| Datos | ETL y Data Warehouse | Flujo de la carga, conciliación, bitácora y explorador de tablas |
| Datos | Modelo, fuentes y técnicas | Modelo dimensional, fuentes y captura, técnicas y referencias |
| Producto (auxiliar) | ERP y BI de la PYME | Pedidos con candado de pago: generan la telemetría que examina el BI |

El mes de análisis se elige una sola vez en el menú lateral (por defecto, el último mes cerrado).

## Ejecutar en tu computadora

Requisitos: Python 3.11 o superior (probado en 3.12 y 3.14).

```bash
python -m venv .venv
# Windows PowerShell:  .\.venv\Scripts\Activate.ps1
# Linux / macOS:       source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Abre http://localhost:8501. No necesitas base de datos, usuarios, contraseñas ni API keys.

## Publicar en Streamlit Community Cloud

GitHub solo guarda el código; la app se ejecuta en Streamlit Community Cloud (no en GitHub Pages).

1. Sube a GitHub el **contenido** de esta carpeta (no el ZIP). `app.py` y `requirements.txt` deben quedar en la raíz del repositorio, junto con las carpetas `.streamlit` y `.github`.
2. Entra a https://share.streamlit.io con tu cuenta de GitHub → **Create app** → repositorio existente.
3. Elige el repositorio, rama `main` y archivo `app.py`.
4. En **Advanced settings** puedes elegir Python 3.12 (recomendado). Con 3.14 también funciona.
5. Pulsa **Deploy**.

Si una app ya desplegada falló, basta con subir esta versión y pulsar **Reboot app**. Para cambiar la versión de Python hay que borrar la app y desplegarla de nuevo; Streamlit Cloud ignora `runtime.txt`.

### Causa del error anterior

`requirements.txt` fijaba `pandas==2.2.3`, que no es compatible con Python 3.14, la versión que Streamlit Community Cloud usa por defecto. La app se caía con *Segmentation fault* al abrir el BI. Ahora las dependencias usan rangos compatibles (`pandas>=2.3.3`, `streamlit>=1.50`) y la integración continua prueba Python 3.12 y 3.14.

## Pruebas

```bash
python -m unittest discover -s tests -v
```

Cubren la carga inicial, el candado de pago, el aislamiento por PYME, el stock, el ETL idempotente, el ciclo CRM, los KPI, las recomendaciones, las fechas límite y la carga de todas las páginas de la interfaz. GitHub Actions las ejecuta en cada push.

## Datos

Son 100 % ficticios pero con comportamiento realista (semilla 9): la startup lanzó hace seis meses y suma unos 270 prospectos de librerías, bazares y papelerías de 10 distritos de Lima, tres planes (Básico S/ 49, Plus S/ 79 y Pro S/ 99), canales con distinto desempeño (Referidos barato, Instagram caro y con baja activación), bajas con motivo, tickets por categoría y encuestas NPS. Al corte de noviembre de 2026: 71 PYMEs facturadas, S/ 4,749 de ingreso SaaS, ~1,400 pedidos de muestra (telemetría), 182 tickets y 114 encuestas en seis meses. Los meses cerrados dan siempre las mismas cifras; la app genera los datos en memoria al abrir cada sesión, con fechas relativas al día actual (hora de Lima), y los cambios se pierden al reiniciar. Los nombres de negocios son inventados. La carpeta `data/` guarda un corte en CSV para inspección, más `recomendaciones.csv` y `manifest.json`. Para regenerarlo usa `python export_data.py`.

## Arquitectura

```mermaid
flowchart LR
  CRM[CRM de la startup] --> ETL[ETL Python]
  FAC[Facturación SaaS] --> ETL
  MKT[Marketing] --> ETL
  SOP[Soporte y encuestas] --> ETL
  ERP[ERP: telemetría de uso] --> ETL
  ETL --> DW[(Data Warehouse)]
  DW --> BI[BI de la startup]
  DW --> REC[Recomendaciones]
```

Metodología HEFESTO (requerimientos → OLTP → modelo lógico → ETL), con Kimball para integrar los Data Marts. En producción se propone Pentaho/Python, PostgreSQL y Power BI; el prototipo usa Python, SQLite en memoria, Pandas, Plotly y Streamlit para no depender de infraestructura ni licencias. Las fórmulas y los límites están en [docs/DISENO.md](docs/DISENO.md).

## Estructura

```
app.py              Interfaz Streamlit
engine.py           OLTP simulado, ETL, KPI y recomendaciones
export_data.py      Exporta el corte de datos a data/
tests/              Pruebas del motor y de la interfaz
docs/DISENO.md      Diccionario de datos, fórmulas y reglas
data/               Corte de datos sintéticos (CSV)
.streamlit/         Tema visual
.github/workflows/  Pruebas automáticas
```

## Alcance académico

No es software productivo: roles simulados sin autenticación, sin pagos reales, ETL manual y sin modelos predictivos entrenados. No incluye devoluciones, pagos parciales ni varias líneas por pedido.
