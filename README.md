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

- **Canales:** "Referidos invirtió S/ 461 sin nuevas PYMEs de pago → reasignar hacia TikTok (CAC S/ 51)".
- **Punto de equilibrio:** "59 PYMEs facturadas; se necesitan 250 para cubrir S/ 8,000 de costo fijo".
- **Retención:** lista de clientes en riesgo (sin pedidos en 30 días, NPS detractor, ticket no resuelto) con la acción sugerida.
- **Calidad:** "0 despachos sin pago: el candado del ERP cumple la propuesta de valor".

Las recomendaciones usan reglas de negocio transparentes (analítica prescriptiva básica). No hay un modelo predictivo entrenado; la predicción de churn queda como fase futura (CRISP-DM).

## Módulos

| Módulo | Contenido |
|---|---|
| Inicio | Qué hace el sistema, recomendaciones principales y guía de demostración |
| BI de la startup | Ingresos SaaS, margen, CAC, churn, LTV/CAC, embudo, NPS, FCR y comparación con metas |
| Recomendaciones | Hallazgos, acciones, responsables, clientes en riesgo, pruebas estancadas y activadas sin pago |
| CRM transaccional | Prospectos, prueba, activación, conversión y cancelación |
| ETL y Data Warehouse | Carga incremental, conciliación, bitácora, explorador de tablas y exportación |
| Modelo y técnicas | Esquema en estrella, granularidad y técnicas de análisis |
| Fuentes y referencias | Para qué se usa cada fuente de datos y cada referencia bibliográfica |
| ERP / BI de la PYME (auxiliares) | Pedidos con candado de pago; generan la telemetría de uso que examina el BI |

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

Son 100 % ficticios (semilla 85): 120 PYMEs, seis meses de historia, 760 pedidos, 204 registros financieros, 127 tickets y 127 encuestas. La app genera los datos en memoria al abrir cada sesión, con fechas relativas al día actual (hora de Lima), y los cambios se pierden al reiniciar. La carpeta `data/` guarda un corte en CSV para inspección, más `recomendaciones.csv` y `manifest.json`. Para regenerarlo usa `python export_data.py`.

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
