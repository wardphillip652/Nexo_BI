# Diseño y diccionario funcional

## Objetivos y orígenes

| Objetivo | Fuente simulada | Variables | Métrica |
|---|---|---|---|
| Captación | CRM, marketing | alta, prueba, activación, conversión, canal, costo | CAC, conversión, activación |
| Retención | CRM, encuestas, soporte | baja, antigüedad, puntuación, FCR | churn, NPS, LTV |
| Rentabilidad SaaS | facturación | mes, PYME, ingreso, costo | margen, ingresos, LTV/CAC |
| Propuesta de valor | ERP, pago, logística | pedido, fecha, pago, despacho, entrega, límite | pedidos, cobros, candado, puntualidad |

## Tablas y granularidad

`oltp_pyme`: una PYME; id, nombre, rubro, distrito, canal, huella de captura (UTM o código), fechas de ciclo y motivo de baja. `oltp_producto`: producto y precio. `oltp_stock`: PYME/producto y stock disponible. `oltp_pedido`: un pedido de un producto, cantidad, monto, canal, zona, estado, pago confirmado, método, despacho, entrega y plazo. Pago/logística se simulan como campos de pedido, no sistemas externos. `oltp_facturacion`: PYME/mes, ingreso y costo directo. `oltp_marketing`: mes/canal, costo. `oltp_ticket`: ticket, respuesta en minutos, resolución al primer contacto (0/1) y categoría (causa). `oltp_encuesta`: encuesta, puntuación 0–10. `cambios`: secuencia, tipo, entidad, fecha y acción.

Dimensiones: `dim_tiempo` (fecha, mes, año, temporada), `dim_pyme` (id, nombre, rubro, distrito, captación), `dim_canal`, `dim_pago`, `dim_zona`, `dim_estado` (id y nombre). `fact_pedidos` usa las seis dimensiones, más producto, cantidad, monto, cobrado, segundos de validación, flag de despacho sin pago, flag puntual y flag entregado. `fact_crm`: PYME y fechas de ciclo. `fact_finanzas`: PYME/mes, ingreso y costo. `fact_marketing`, `fact_tickets`, `fact_encuestas` mantienen el grano de origen. `fact_eventos`: cambio por secuencia; bitácora `etl_log`: ejecución, corte de secuencia, conteos.

## Cálculo de indicadores

- CAC marketing: gasto de marketing del mes / conversiones del mes; no incluye costos de personal.
- Activación: pruebas de la cohorte que se activaron en 7 días / pruebas de la cohorte observadas al corte. En demo el CRM registra una activación manual como aproximación al primer pedido.
- Conversión: pruebas de la cohorte convertidas al corte / pruebas observadas.
- Churn: bajas del mes entre clientes activos al inicio / clientes activos al inicio.
- LTV: margen directo promedio por PYME facturada / churn mensual, indefinido si churn es cero o no existe base. LTV/CAC: LTV / CAC.
- Ingreso SaaS: S/64 por cliente facturado (S/49 plan base + S/15 adicionales ilustrativos). Costo directo: S/32. Costo fijo mensual simulado: S/8,000. No se confunden ingresos de la startup con ventas de las PYMEs.
- NPS: porcentaje puntuaciones 9–10 menos porcentaje 0–6. FCR: tickets resueltos al primer contacto / tickets.
- Cobrado: importe completo si hay pago confirmado. Despacho sin pago: despacho sin confirmación anterior o simultánea. Puntualidad: entregas antes o en plazo / entregas realizadas. Validación: segundos entre registro y confirmación (proxy por no existir recepción del pago independiente).

## ETL

Se crea una carga completa al iniciar. Se extraen cambios posteriores a la última secuencia procesada; se normalizan fechas y dimensiones; se calculan medidas y se actualiza por clave de pedido. Las tablas de CRM, marketing, finanzas, encuestas y soporte se reconcilian por clave completa por su pequeño tamaño. Cada evento se conserva por secuencia. La carga valida cantidad de pedidos e importe total contra OLTP y revierte ante error. Los hechos de pedido representan el estado más reciente; no se guardan versiones completas de cada modificación. En producción se propone histórico de tres años con políticas de privacidad, cargas cada 15 minutos para operación y diarias para fuentes estratégicas. En demo solo hay carga manual y el historial es temporal en memoria. Las fechas usan la hora de Lima (UTC−5).

## Recomendaciones (analítica prescriptiva por reglas)

El sistema examina solo el Data Warehouse, calcula los KPI del mes y los compara con las metas a 12 meses (Tabla 5) y su línea base. Cada recomendación tiene prioridad, objetivo, área, indicador, hallazgo con evidencia numérica, acción y responsable.

| Indicador | Regla | Acción propuesta |
|---|---|---|
| CAC por canal | Canal con gasto y sin conversiones (Alta; Media si el mes está en curso). Canal con CAC > S/ 200 (Media) | Reasignar presupuesto al canal de menor CAC |
| Activación ≤ 7 días | < 40 % Alta; < 75 % Media | Acompañar la primera venta de las pruebas estancadas |
| Conversión a pago | < 60 % Media; activadas sin pago, Baja | Seguimiento comercial con oferta de primer mes |
| Churn mensual | > 8 % Alta; > 4 % Media | Contactar cuentas de riesgo alto y registrar motivo de baja |
| NPS | < 20 Alta; < 50 Media | Llamar a detractores en 48 h; pedir referidos a promotores |
| LTV/CAC | < 1 Alta; < 3 Media; < 4 Baja | Frenar o escalar inversión según el valor |
| Punto de equilibrio | PYMEs facturadas < S/ 8,000 / S/ 32 = 250 | Crecer por canales baratos y reducir churn antes de bajar precios |
| FCR y primera respuesta | FCR < 50 % Alta; < 80 % o > 15 min Media | Guías rápidas y refuerzo del turno de mayor demanda |
| Despachos sin pago | > 0 Alta | Revisar la regla de candado y auditar pedidos |
| PYMEs sin uso | Clientes de pago sin pedidos en 30 días | Capacitación de uso |

Clientes en riesgo (puntaje por reglas): sin pedidos en 30 días +3, último NPS detractor +2 o pasivo +1, ticket no resuelto al primer contacto en 90 días +1, cliente con menos de 60 días +1. Riesgo alto ≥ 4, medio 2–3. No es una probabilidad estimada.

## Técnicas

Descriptiva: KPIs y series temporales. Diagnóstica: comparación por canales, cohortes y metas. Prescriptiva: recomendaciones por reglas y listas de clientes a contactar (implementada). Predictiva futura: regresión logística para churn y pronóstico de ingresos con CRISP-DM. No se han entrenado modelos con los datos sintéticos.

## Fuentes y referencias: para qué se usó cada una

| Referencia | Uso |
|---|---|
| Bernabeu (2010), HEFESTO | Metodología principal: requerimientos, OLTP, modelo lógico y ETL |
| Forero-Castañeda y Sánchez-García (2021), Kimball | Esquema en estrella y dimensiones compartidas entre Data Marts |
| Chapman et al. (2000), CRISP-DM | Plan de la fase futura de predicción de churn |
| Perales-Domínguez et al. (2024) | Comparar metodologías de BI y justificar HEFESTO |
| UNI-FIIS (s. f.), caso HEFESTO en una pyme | Ejemplo de aplicación del curso |
| Loza Sánchez et al. (2026a, b, c) | Modelo de negocio: precios, supuestos S/ 64 y S/ 32, canales y metas |


## Diagnóstico drill-down

`engine.diagnostico(db, indicador, mes, historico)` baja en cuatro niveles: KPI frente a meta → desglose por dimensión (canal de captación o categoría de ticket) → registros concretos (prospectos, clientes dados de baja, detractores, tickets) → Pareto de causas con la causa principal y la acción. Indicadores: CAC por canal, activación ≤ 7 días, churn, NPS y FCR.
