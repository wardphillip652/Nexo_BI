"""Motor de Nexo BI: OLTP simulado, Data Warehouse, ETL incremental,
indicadores y recomendaciones.

Todo ocurre en una base SQLite en memoria por sesión (biblioteca estándar).
Los importes están en soles y los datos son 100 % ficticios.
"""
from __future__ import annotations

import calendar
import random
import sqlite3
from datetime import date, datetime, timedelta, timezone

# ---------------------------------------------------------------------------
# Parámetros del escenario
# ---------------------------------------------------------------------------
LIMA = timezone(timedelta(hours=-5), "America/Lima")  # Perú no usa horario de verano
SEMILLA = 85

CHANNELS = ["Tienda física", "Tienda web"]
METHODS = ["Yape", "Transferencia", "Efectivo"]
ACQ = ["Referidos", "Instagram", "Gremios", "TikTok"]
ZONES = ["Lima", "San Miguel", "Los Olivos", "San Isidro", "Surco"]
PRODUCTS = [
    ("Cuaderno A4", 12.5),
    ("Pack de lápices", 8),
    ("Mochila escolar", 65),
    ("Cartuchera", 18),
    ("Plumones", 15),
]

INGRESO_PYME = 64   # plan base S/ 49 + adicionales (supuesto del modelo de negocio)
COSTO_PYME = 32     # costo directo mensual por PYME facturada
COSTO_FIJO = 8000   # costo fijo mensual ilustrativo de la startup

# Metas a 12 meses (Tabla 5 del documento). Los porcentajes se expresan en %.
METAS = {
    "cac": 200, "activacion": 75, "conversion": 60, "churn": 4, "nps": 50,
    "ltv": 800, "ltv_cac": 4.0, "fcr": 80, "respuesta_min": 15, "despachos_sin_pago": 0,
}
# Línea base referencial (Tabla 5): sirve para graduar la prioridad.
BASES = {"cac": 300, "activacion": 40, "churn": 8, "nps": 20, "ltv_cac": 1.3, "fcr": 50}


# ---------------------------------------------------------------------------
# Utilidades de fecha y SQL
# ---------------------------------------------------------------------------
def now_dt() -> datetime:
    """Hora local de Lima sin zona (formato homogéneo para SQLite)."""
    return datetime.now(LIMA).replace(tzinfo=None, microsecond=0)


def now() -> str:
    return now_dt().isoformat(timespec="seconds")


def today() -> date:
    return now_dt().date()


def month(offset: int = 0, ref: date | None = None) -> str:
    """Mes 'AAAA-MM' desplazado `offset` meses respecto de `ref` (hoy por defecto)."""
    ref = ref or today()
    n = ref.year * 12 + ref.month - 1 + offset
    return f"{n // 12:04d}-{n % 12 + 1:02d}"


def month_bounds(mes: str, ref: date | None = None) -> tuple[str, str]:
    """Inicio y fin observables del mes; el mes en curso termina en la fecha de corte."""
    ref = ref or today()
    if mes == month(0, ref):
        return f"{mes}-01", str(ref)
    last = calendar.monthrange(int(mes[:4]), int(mes[5:]))[1]
    return f"{mes}-01", f"{mes}-{last:02d}"


def rows(db: sqlite3.Connection, sql: str, args: tuple = ()) -> list[dict]:
    return [dict(r) for r in db.execute(sql, args)]


def scalar(db: sqlite3.Connection, sql: str, args: tuple = ()):
    row = db.execute(sql, args).fetchone()
    return row[0] if row else None


def change(db: sqlite3.Connection, kind: str, entity, accion: str = "Importación") -> None:
    """Registra un cambio en la bitácora OLTP que luego lee el ETL incremental."""
    db.execute(
        "INSERT INTO cambios(tipo, entidad, fecha, accion) VALUES (?, ?, ?, ?)",
        (kind, str(entity), now(), accion),
    )


def _ratio(n: float, d: float) -> float | None:
    return n / d if d else None


# ---------------------------------------------------------------------------
# Esquema: OLTP + Data Warehouse
# ---------------------------------------------------------------------------
SCHEMA = """
PRAGMA foreign_keys = ON;
-- Sistemas transaccionales (OLTP)
CREATE TABLE oltp_pyme(id INTEGER PRIMARY KEY, nombre TEXT, rubro TEXT, distrito TEXT, canal TEXT,
    alta TEXT, prueba TEXT, activacion TEXT, conversion TEXT, baja TEXT);
CREATE TABLE oltp_producto(id INTEGER PRIMARY KEY, nombre TEXT, precio REAL);
CREATE TABLE oltp_stock(pyme INTEGER, producto INTEGER, stock INTEGER, PRIMARY KEY(pyme, producto));
CREATE TABLE oltp_pedido(id INTEGER PRIMARY KEY, pyme INTEGER REFERENCES oltp_pyme(id), fecha TEXT,
    canal TEXT, producto INTEGER REFERENCES oltp_producto(id), cantidad INTEGER, monto REAL, zona TEXT,
    estado TEXT, pago TEXT, metodo TEXT, despacho TEXT, entrega TEXT, limite TEXT);
CREATE TABLE oltp_ticket(id INTEGER PRIMARY KEY, pyme INTEGER, fecha TEXT, minutos REAL, fcr INTEGER);
CREATE TABLE oltp_encuesta(id INTEGER PRIMARY KEY, pyme INTEGER, fecha TEXT, puntuacion INTEGER);
CREATE TABLE oltp_facturacion(pyme INTEGER, mes TEXT, ingreso REAL, costo REAL, PRIMARY KEY(pyme, mes));
CREATE TABLE oltp_marketing(mes TEXT, canal TEXT, costo REAL, PRIMARY KEY(mes, canal));
CREATE TABLE cambios(seq INTEGER PRIMARY KEY AUTOINCREMENT, tipo TEXT, entidad TEXT, fecha TEXT, accion TEXT);

-- Data Warehouse (dimensiones y hechos)
CREATE TABLE dim_tiempo(fecha TEXT PRIMARY KEY, mes TEXT, anio INTEGER, temporada TEXT);
CREATE TABLE dim_pyme(id INTEGER PRIMARY KEY, nombre TEXT, rubro TEXT, distrito TEXT, canal_captacion TEXT);
CREATE TABLE dim_canal(id INTEGER PRIMARY KEY, nombre TEXT UNIQUE);
CREATE TABLE dim_pago(id INTEGER PRIMARY KEY, nombre TEXT UNIQUE);
CREATE TABLE dim_zona(id INTEGER PRIMARY KEY, nombre TEXT UNIQUE);
CREATE TABLE dim_estado(id INTEGER PRIMARY KEY, nombre TEXT UNIQUE);
CREATE TABLE fact_pedidos(id INTEGER PRIMARY KEY, fecha TEXT REFERENCES dim_tiempo(fecha),
    pyme INTEGER REFERENCES dim_pyme(id), canal INTEGER REFERENCES dim_canal(id),
    metodo INTEGER REFERENCES dim_pago(id), zona INTEGER REFERENCES dim_zona(id),
    estado INTEGER REFERENCES dim_estado(id), producto TEXT, cantidad INTEGER, monto REAL, cobrado REAL,
    seg_validacion REAL, despacho_sin_pago INTEGER, entrega_a_tiempo INTEGER, entregado INTEGER);
CREATE TABLE fact_crm(pyme INTEGER PRIMARY KEY REFERENCES dim_pyme(id), alta TEXT, prueba TEXT,
    activacion TEXT, conversion TEXT, baja TEXT);
CREATE TABLE fact_finanzas(pyme INTEGER REFERENCES dim_pyme(id), mes TEXT, ingreso REAL, costo REAL,
    PRIMARY KEY(pyme, mes));
CREATE TABLE fact_marketing(mes TEXT, canal TEXT, costo REAL, PRIMARY KEY(mes, canal));
CREATE TABLE fact_tickets(id INTEGER PRIMARY KEY, pyme INTEGER, fecha TEXT, minutos REAL, fcr INTEGER);
CREATE TABLE fact_encuestas(id INTEGER PRIMARY KEY, pyme INTEGER, fecha TEXT, puntuacion INTEGER);
CREATE TABLE fact_eventos(seq INTEGER PRIMARY KEY, tipo TEXT, entidad TEXT, fecha TEXT, accion TEXT);
CREATE TABLE etl_log(id INTEGER PRIMARY KEY, fecha TEXT, modo TEXT, desde INTEGER, hasta INTEGER,
    eventos INTEGER, pedidos INTEGER, finanzas INTEGER, crm INTEGER);
CREATE VIEW vw_pedidos AS
    SELECT f.*, p.nombre AS empresa, c.nombre AS canal_venta, m.nombre AS medio_pago,
           z.nombre AS distrito, e.nombre AS estado_pedido, t.mes
    FROM fact_pedidos f
    JOIN dim_pyme p ON p.id = f.pyme
    JOIN dim_canal c ON c.id = f.canal
    JOIN dim_pago m ON m.id = f.metodo
    JOIN dim_zona z ON z.id = f.zona
    JOIN dim_estado e ON e.id = f.estado
    JOIN dim_tiempo t ON t.fecha = f.fecha;
"""


# ---------------------------------------------------------------------------
# Generación de datos sintéticos
# ---------------------------------------------------------------------------
def make_db(ref: date | None = None) -> sqlite3.Connection:
    """Crea la base de la sesión, genera seis meses de datos y ejecuta la carga inicial."""
    ref = ref or today()
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    rng = random.Random(SEMILLA)

    for i, (name, price) in enumerate(PRODUCTS, 1):
        db.execute("INSERT INTO oltp_producto VALUES (?, ?, ?)", (i, name, price))

    # CRM: seis cohortes mensuales de 20 PYMEs con prueba, activación, conversión y baja.
    for i in range(1, 121):
        off = -5 + (i - 1) // 20
        m = month(off, ref)
        day = 1 + ((i - 1) % 7)
        if off == 0:
            day = min(day, ref.day)
        alta = date.fromisoformat(f"{m}-{day:02d}")
        prueba = alta if i % 5 != 0 else None
        act = alta + timedelta(days=2) if prueba and i % 4 != 0 and alta + timedelta(days=2) <= ref else None
        conv = alta + timedelta(days=4) if act and i % 7 != 0 and alta + timedelta(days=4) <= ref else None
        baja = alta + timedelta(days=45) if conv and i % 17 == 0 and alta + timedelta(days=45) <= ref else None
        if i == 1:  # cliente representativo
            prueba = act = conv = alta
            baja = None
        name = "Librería de Carmen" if i == 1 else f"PYME {i:03d}"
        rubro = "Librería" if i == 1 or i % 3 == 0 else ["Bazar", "Papelería", "Comercio"][i % 3]
        db.execute(
            "INSERT INTO oltp_pyme VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (i, name, rubro, ZONES[i % 5], ACQ[i % 4], str(alta),
             str(prueba) if prueba else None, str(act) if act else None,
             str(conv) if conv else None, str(baja) if baja else None),
        )
        for p in range(1, 6):
            db.execute("INSERT INTO oltp_stock VALUES (?, ?, ?)", (i, p, 200))
        if conv:  # facturación SaaS mientras la suscripción está vigente
            for k in range(-5, 1):
                mm = month(k, ref)
                if conv.strftime("%Y-%m") <= mm and (not baja or baja.strftime("%Y-%m") > mm):
                    db.execute("INSERT INTO oltp_facturacion VALUES (?, ?, ?, ?)",
                               (i, mm, INGRESO_PYME, COSTO_PYME))
        change(db, "crm", i)

    for k in range(-5, 1):
        mm = month(k, ref)
        for c in ACQ:
            db.execute("INSERT INTO oltp_marketing VALUES (?, ?, ?)", (mm, c, rng.randint(150, 500)))

    # ERP: pedidos históricos y 40 pedidos del día para la librería representativa.
    oid = 0

    def add_seed(pyme: int, d: date, idx: int) -> None:
        nonlocal oid
        oid += 1
        p = rng.randint(1, 5)
        q = rng.randint(1, 4)
        amount = round(PRODUCTS[p - 1][1] * q, 2)
        stamp = datetime.combine(d, datetime.min.time()).replace(hour=9, minute=idx % 60)
        paid = idx % 10 != 0
        sent = paid and idx % 5 != 0
        delivered = sent and idx % 4 != 0
        if d == ref:
            delivered = sent and idx % 3 != 0
        payment = (stamp + timedelta(seconds=15 + idx % 35)).isoformat() if paid else None
        dispatch = (stamp + timedelta(minutes=30)).isoformat() if sent else None
        delivery = (stamp + timedelta(hours=2 if idx % 9 else 5)).isoformat() if delivered else None
        state = "Entregado" if delivered else "En ruta" if sent else "Pagado" if paid else "Pendiente"
        db.execute(
            "INSERT INTO oltp_pedido VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (oid, pyme, stamp.isoformat(), CHANNELS[idx % 2], p, q, amount, ZONES[idx % 5], state,
             payment, METHODS[idx % 3] if paid else None, dispatch, delivery,
             (stamp + timedelta(hours=4)).isoformat()),
        )
        change(db, "pedido", oid)

    for k in range(-5, 1):
        mm = month(k, ref)
        last = ref.day if k == 0 else calendar.monthrange(int(mm[:4]), int(mm[5:]))[1]
        for j in range(120):
            d = date.fromisoformat(f"{mm}-{1 + j % last:02d}")
            eligible = rows(db, "SELECT id FROM oltp_pyme WHERE conversion <= ? AND (baja IS NULL OR baja > ?)",
                            (str(d), str(d)))
            if eligible:
                add_seed(eligible[j % len(eligible)]["id"], d, j)
        # Soporte y encuestas NPS del mes.
        eligible = rows(db, "SELECT id FROM oltp_pyme WHERE conversion <= ?", (f"{mm}-{last:02d}",))
        for j in range(min(24, len(eligible))):
            pid = eligible[j]["id"]
            d = f"{mm}-{min(last, 10):02d}"
            db.execute("INSERT INTO oltp_ticket(pyme, fecha, minutos, fcr) VALUES (?, ?, ?, ?)",
                       (pid, d, rng.randint(5, 50), int(j % 5 != 0)))
            db.execute("INSERT INTO oltp_encuesta(pyme, fecha, puntuacion) VALUES (?, ?, ?)",
                       (pid, d, [9, 10, 8, 9, 6][j % 5]))
    for j in range(40):
        add_seed(1, ref, j)

    db.commit()
    etl(db)
    return db


# ---------------------------------------------------------------------------
# ETL incremental
# ---------------------------------------------------------------------------
def dim(db: sqlite3.Connection, table: str, value: str) -> int:
    db.execute(f"INSERT OR IGNORE INTO {table}(nombre) VALUES (?)", (value,))
    return scalar(db, f"SELECT id FROM {table} WHERE nombre = ?", (value,))


def etl(db: sqlite3.Connection) -> dict:
    """Extrae los cambios posteriores a la última marca de agua, transforma y carga.

    Es idempotente: repetir la carga sin cambios no duplica hechos ni eventos.
    Ante cualquier error revierte la transacción completa.
    """
    last = scalar(db, "SELECT COALESCE(MAX(hasta), 0) FROM etl_log")
    end = scalar(db, "SELECT COALESCE(MAX(seq), 0) FROM cambios")
    events = rows(db, "SELECT * FROM cambios WHERE seq > ? AND seq <= ? ORDER BY seq", (last, end))
    initial = scalar(db, "SELECT COUNT(*) FROM etl_log") == 0
    try:
        # 1) Dimensión PYME y hechos CRM (tabla pequeña: se reconcilia por clave).
        pymes = rows(db, "SELECT * FROM oltp_pyme")
        for p in pymes:
            db.execute("INSERT OR REPLACE INTO dim_pyme VALUES (?, ?, ?, ?, ?)",
                       (p["id"], p["nombre"], p["rubro"], p["distrito"], p["canal"]))
            db.execute("INSERT OR REPLACE INTO fact_crm VALUES (?, ?, ?, ?, ?, ?)",
                       (p["id"], p["alta"], p["prueba"], p["activacion"], p["conversion"], p["baja"]))

        # 2) Pedidos: solo los que cambiaron (o todos en la carga inicial).
        ids = {int(e["entidad"]) for e in events if e["tipo"] == "pedido"}
        if initial:
            ids = {r["id"] for r in rows(db, "SELECT id FROM oltp_pedido")}
        for oid in sorted(ids):
            p = rows(db, "SELECT o.*, p.nombre AS producto_nombre FROM oltp_pedido o "
                         "JOIN oltp_producto p ON o.producto = p.id WHERE o.id = ?", (oid,))[0]
            dt = p["fecha"][:10]
            db.execute("INSERT OR IGNORE INTO dim_tiempo VALUES (?, ?, ?, ?)",
                       (dt, dt[:7], int(dt[:4]),
                        "Campaña escolar" if dt[5:7] in ("01", "02", "03") else "Regular"))
            keys = [
                dim(db, "dim_canal", p["canal"]),
                dim(db, "dim_pago", p["metodo"] or "Sin confirmar"),
                dim(db, "dim_zona", p["zona"]),
                dim(db, "dim_estado", p["estado"]),
            ]
            seconds = ((datetime.fromisoformat(p["pago"]) - datetime.fromisoformat(p["fecha"])).total_seconds()
                       if p["pago"] else None)
            unpaid_dispatch = int(bool(p["despacho"] and (not p["pago"] or p["pago"] > p["despacho"])))
            on_time = int(bool(p["entrega"] and p["entrega"] <= p["limite"]))
            db.execute(
                "INSERT OR REPLACE INTO fact_pedidos VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (oid, dt, p["pyme"], *keys, p["producto_nombre"], p["cantidad"], p["monto"],
                 p["monto"] if p["pago"] else 0, seconds, unpaid_dispatch, on_time, int(bool(p["entrega"]))),
            )

        # 3) Finanzas, marketing, soporte y encuestas: consolidación por clave (sin duplicados).
        for target, source in [("fact_finanzas", "oltp_facturacion"), ("fact_marketing", "oltp_marketing"),
                               ("fact_tickets", "oltp_ticket"), ("fact_encuestas", "oltp_encuesta")]:
            db.execute(f"INSERT OR REPLACE INTO {target} SELECT * FROM {source}")
        db.executemany("INSERT OR IGNORE INTO fact_eventos VALUES (?, ?, ?, ?, ?)",
                       [(e["seq"], e["tipo"], e["entidad"], e["fecha"], e["accion"]) for e in events])

        # 4) Conciliación OLTP vs DW: conteo y monto total de pedidos.
        if scalar(db, "SELECT COUNT(*) FROM fact_pedidos") != scalar(db, "SELECT COUNT(*) FROM oltp_pedido"):
            raise RuntimeError("Conciliación fallida: el conteo de pedidos no coincide.")
        diff = abs(scalar(db, "SELECT COALESCE(SUM(monto), 0) FROM fact_pedidos")
                   - scalar(db, "SELECT COALESCE(SUM(monto), 0) FROM oltp_pedido"))
        if diff >= 0.001:
            raise RuntimeError("Conciliación fallida: el monto total de pedidos no coincide.")

        db.execute(
            "INSERT INTO etl_log(fecha, modo, desde, hasta, eventos, pedidos, finanzas, crm) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (now(), "Inicial" if initial else "Incremental", last, end, len(events), len(ids),
             scalar(db, "SELECT COUNT(*) FROM fact_finanzas"), len(pymes)),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return rows(db, "SELECT * FROM etl_log ORDER BY id DESC LIMIT 1")[0]


def pending(db: sqlite3.Connection) -> int:
    """Cambios OLTP que aún no llegan al Data Warehouse."""
    return scalar(db, "SELECT COUNT(*) FROM cambios WHERE seq > (SELECT COALESCE(MAX(hasta), 0) FROM etl_log)")


# ---------------------------------------------------------------------------
# Operaciones transaccionales (ERP y CRM)
# ---------------------------------------------------------------------------
def create_order(db, pyme: int, product: int, qty: int, channel: str, zone: str) -> int:
    if not 1 <= qty <= 100:
        raise ValueError("Cantidad inválida: debe estar entre 1 y 100.")
    stock = scalar(db, "SELECT stock FROM oltp_stock WHERE pyme = ? AND producto = ?", (pyme, product))
    if stock is None or stock < qty:
        raise ValueError("Stock insuficiente.")
    price = scalar(db, "SELECT precio FROM oltp_producto WHERE id = ?", (product,))
    t = now_dt()
    with db:
        oid = db.execute(
            "INSERT INTO oltp_pedido(pyme, fecha, canal, producto, cantidad, monto, zona, estado, limite) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (pyme, t.isoformat(), channel, product, qty, round(price * qty, 2), zone, "Pendiente",
             (t + timedelta(hours=4)).isoformat()),
        ).lastrowid
        db.execute("UPDATE oltp_stock SET stock = stock - ? WHERE pyme = ? AND producto = ?", (qty, pyme, product))
        change(db, "pedido", oid, "Registrar")
    return oid


def order_action(db, pyme: int, oid: int, action: str, method: str = "Yape") -> None:
    found = rows(db, "SELECT * FROM oltp_pedido WHERE id = ? AND pyme = ?", (oid, pyme))
    if not found:
        raise ValueError("Pedido no encontrado para esta PYME.")
    p = found[0]
    stamp = now()
    with db:
        if action == "Pagar":
            if p["pago"]:
                raise ValueError("El pedido ya está pagado.")
            db.execute("UPDATE oltp_pedido SET pago = ?, metodo = ?, estado = 'Pagado' WHERE id = ?",
                       (stamp, method, oid))
        elif action == "Despachar":
            if not p["pago"]:
                raise ValueError("Candado de pago: confirma el pago íntegro antes de despachar.")
            if p["despacho"]:
                raise ValueError("El pedido ya fue despachado.")
            db.execute("UPDATE oltp_pedido SET despacho = ?, estado = 'En ruta' WHERE id = ?", (stamp, oid))
        elif action == "Entregar":
            if not p["despacho"] or p["entrega"]:
                raise ValueError("El pedido debe estar en ruta y no haber sido entregado.")
            db.execute("UPDATE oltp_pedido SET entrega = ?, estado = 'Entregado' WHERE id = ?", (stamp, oid))
        else:
            raise ValueError("Acción inválida.")
        change(db, "pedido", oid, action)


def lead(db, name: str, channel: str, zone: str) -> int:
    if not name or not name.strip():
        raise ValueError("Ingresa un nombre.")
    with db:
        pid = db.execute(
            "INSERT INTO oltp_pyme(nombre, rubro, distrito, canal, alta) VALUES (?, ?, ?, ?, ?)",
            (name.strip(), "Librería", zone, channel, str(today())),
        ).lastrowid
        for p in range(1, 6):
            db.execute("INSERT INTO oltp_stock VALUES (?, ?, ?)", (pid, p, 100))
        change(db, "crm", pid, "Nuevo prospecto")
    return pid


def crm_action(db, pid: int, action: str) -> None:
    found = rows(db, "SELECT * FROM oltp_pyme WHERE id = ?", (pid,))
    if not found:
        raise ValueError("Cliente no encontrado.")
    p = found[0]
    dt = str(today())
    with db:
        if action == "Iniciar prueba" and not p["prueba"]:
            field = "prueba"
        elif action == "Activar" and p["prueba"] and not p["activacion"]:
            field = "activacion"
        elif action == "Convertir a pago" and p["activacion"] and not p["conversion"]:
            field = "conversion"
            db.execute("INSERT OR REPLACE INTO oltp_facturacion VALUES (?, ?, ?, ?)",
                       (pid, month(), INGRESO_PYME, COSTO_PYME))
        elif action == "Cancelar suscripción" and p["conversion"] and not p["baja"]:
            field = "baja"  # la facturación del mes ya devengada se conserva
        else:
            raise ValueError("Acción incompatible con la etapa actual del cliente.")
        db.execute(f"UPDATE oltp_pyme SET {field} = ? WHERE id = ?", (dt, pid))
        change(db, "crm", pid, action)


# ---------------------------------------------------------------------------
# Indicadores del BI interno (se calculan solo desde el Data Warehouse)
# ---------------------------------------------------------------------------
def _d(value) -> str:
    """Fecha ausente = muy en el futuro, para comparar cadenas ISO."""
    return value or "9999-12-31"


def kpis(db, mes: str | None = None, ref: date | None = None) -> dict:
    """Calcula los KPI de la startup para un mes a partir del Data Warehouse."""
    ref = ref or today()
    mes = mes or month(0, ref)
    start, end = month_bounds(mes, ref)

    fin = rows(db, "SELECT COUNT(*) AS n, COALESCE(SUM(ingreso), 0) AS ingreso, COALESCE(SUM(costo), 0) AS costo "
                   "FROM fact_finanzas WHERE mes = ?", (mes,))[0]
    crm = rows(db, "SELECT c.*, p.nombre, p.rubro, p.canal_captacion AS canal FROM fact_crm c "
                   "JOIN dim_pyme p ON p.id = c.pyme WHERE c.alta <= ?", (end,))
    cohort = [c for c in crm if c["alta"].startswith(mes)]
    converted = [c for c in crm if (c["conversion"] or "").startswith(mes)]
    before = [c for c in crm if _d(c["conversion"]) < start and _d(c["baja"]) >= start]
    lost = [c for c in before if (c["baja"] or "").startswith(mes)]
    active = [c for c in crm if _d(c["conversion"]) <= end and _d(c["baja"]) > end]

    trial = [c for c in cohort if _d(c["prueba"]) <= end]
    activated = [c for c in trial if _d(c["activacion"]) <= end]
    paid = [c for c in trial if _d(c["conversion"]) <= end]
    within7 = [c for c in activated
               if (date.fromisoformat(c["activacion"]) - date.fromisoformat(c["prueba"])).days <= 7]

    mk = rows(db, "SELECT canal, costo FROM fact_marketing WHERE mes = ?", (mes,))
    mk_total = sum(r["costo"] for r in mk)
    canales = []
    for r in mk:
        n = sum(1 for c in converted if c["canal"] == r["canal"])
        canales.append({"canal": r["canal"], "costo": r["costo"], "nuevas_pymes": n,
                        "cac": _ratio(r["costo"], n)})

    cac = _ratio(mk_total, len(converted))
    churn = _ratio(len(lost), len(before))
    margen_unit = _ratio(fin["ingreso"] - fin["costo"], fin["n"]) or 0
    ltv = margen_unit / churn if churn else None
    ltv_cac = ltv / cac if ltv and cac else None

    tickets = rows(db, "SELECT minutos, fcr FROM fact_tickets WHERE substr(fecha, 1, 7) = ?", (mes,))
    survey = [r["puntuacion"] for r in rows(db, "SELECT puntuacion FROM fact_encuestas "
                                                "WHERE substr(fecha, 1, 7) = ?", (mes,))]
    nps = (100 * (sum(s >= 9 for s in survey) - sum(s <= 6 for s in survey)) / len(survey)) if survey else None
    fcr = _ratio(sum(t["fcr"] for t in tickets), len(tickets))
    respuesta = _ratio(sum(t["minutos"] for t in tickets), len(tickets))

    sin_pago_mes = scalar(db, "SELECT COALESCE(SUM(despacho_sin_pago), 0) FROM fact_pedidos "
                              "WHERE fecha BETWEEN ? AND ?", (start, end))
    sin_pago_total = scalar(db, "SELECT COALESCE(SUM(despacho_sin_pago), 0) FROM fact_pedidos")

    return {
        "mes": mes, "inicio": start, "fin": end, "parcial": mes == month(0, ref),
        "ingreso": fin["ingreso"], "costo": fin["costo"], "margen": fin["ingreso"] - fin["costo"],
        "facturadas": fin["n"], "resultado": fin["ingreso"] - fin["costo"] - COSTO_FIJO,
        "activas": len(active), "base_inicio": len(before), "bajas": len(lost),
        "conversiones": len(converted), "altas_netas": len(converted) - len(lost),
        "churn": None if churn is None else 100 * churn,
        "cac": cac, "marketing": mk_total, "ltv": ltv, "ltv_cac": ltv_cac,
        "prospectos": len(cohort), "pruebas": len(trial), "activados": len(activated), "pagados": len(paid),
        "activacion": None if not trial else 100 * len(within7) / len(trial),
        "conversion": None if not trial else 100 * len(paid) / len(trial),
        "nps": nps, "encuestas": len(survey), "fcr": None if fcr is None else 100 * fcr,
        "respuesta_min": respuesta, "tickets": len(tickets),
        "despachos_sin_pago_mes": sin_pago_mes, "despachos_sin_pago": sin_pago_total,
        "canales": canales,
    }


# ---------------------------------------------------------------------------
# Recomendaciones (analítica prescriptiva basada en reglas transparentes)
# ---------------------------------------------------------------------------
PRIORIDADES = ["Alta", "Media", "Baja", "En meta", "Sin datos"]


def _soles(n: float) -> str:
    return f"−S/ {abs(n):,.0f}" if n < 0 else f"S/ {n:,.0f}"


def pruebas_estancadas(db, ref: date | None = None, dias: int = 7) -> list[dict]:
    """PYMEs en prueba que no se activaron en `dias` días (onboarding)."""
    ref = ref or today()
    limite = str(ref - timedelta(days=dias))
    return rows(db, "SELECT p.id, p.nombre, p.canal_captacion AS canal, c.prueba, "
                    "CAST(julianday(?) - julianday(c.prueba) AS INTEGER) AS dias_en_prueba "
                    "FROM fact_crm c JOIN dim_pyme p ON p.id = c.pyme "
                    "WHERE c.prueba IS NOT NULL AND c.activacion IS NULL AND c.baja IS NULL AND c.prueba <= ? "
                    "ORDER BY c.prueba DESC", (str(ref), limite))


def activados_sin_pago(db) -> list[dict]:
    """PYMEs que usan el ERP pero todavía no pagan (seguimiento comercial)."""
    return rows(db, "SELECT p.id, p.nombre, p.canal_captacion AS canal, c.activacion "
                    "FROM fact_crm c JOIN dim_pyme p ON p.id = c.pyme "
                    "WHERE c.activacion IS NOT NULL AND c.conversion IS NULL AND c.baja IS NULL "
                    "ORDER BY c.activacion DESC")


def cuentas_en_riesgo(db, ref: date | None = None) -> list[dict]:
    """Prioriza clientes de pago con señales de abandono (puntaje por reglas, no modelo entrenado).

    Señales: sin pedidos en 30 días (+3), último NPS detractor (+2) o pasivo (+1),
    ticket no resuelto al primer contacto en 90 días (+1), cliente con menos de 60 días (+1).
    """
    ref = ref or today()
    d30, d60, d90 = (str(ref - timedelta(days=n)) for n in (30, 60, 90))
    clientes = rows(db, "SELECT p.id, p.nombre, p.rubro, p.canal_captacion AS canal, c.conversion "
                        "FROM fact_crm c JOIN dim_pyme p ON p.id = c.pyme "
                        "WHERE c.conversion IS NOT NULL AND c.conversion <= ? AND c.baja IS NULL", (str(ref),))
    result = []
    for c in clientes:
        ultimo_pedido = scalar(db, "SELECT MAX(fecha) FROM fact_pedidos WHERE pyme = ?", (c["id"],))
        nps = scalar(db, "SELECT puntuacion FROM fact_encuestas WHERE pyme = ? ORDER BY fecha DESC, id DESC LIMIT 1",
                     (c["id"],))
        tickets_mal = scalar(db, "SELECT COUNT(*) FROM fact_tickets WHERE pyme = ? AND fcr = 0 AND fecha >= ?",
                             (c["id"], d90))
        score, motivos = 0, []
        if not ultimo_pedido or ultimo_pedido < d30:
            score += 3
            motivos.append("sin pedidos en 30 días")
        if nps is not None and nps <= 6:
            score += 2
            motivos.append(f"NPS detractor ({nps})")
        elif nps is not None and nps <= 8:
            score += 1
            motivos.append(f"NPS pasivo ({nps})")
        if tickets_mal:
            score += 1
            motivos.append("ticket no resuelto al primer contacto")
        if c["conversion"] >= d60:
            score += 1
            motivos.append("cliente nuevo (< 60 días)")
        if score == 0:
            continue
        if "sin pedidos en 30 días" in motivos:
            accion = "Llamada de reactivación y capacitación de uso del ERP"
        elif any(m.startswith("NPS detractor") for m in motivos):
            accion = "Contacto de éxito del cliente para conocer y resolver su queja"
        elif tickets_mal:
            accion = "Revisar el ticket pendiente con soporte de segundo nivel"
        else:
            accion = "Seguimiento preventivo de onboarding"
        result.append({
            "id": c["id"], "pyme": c["nombre"], "rubro": c["rubro"], "canal": c["canal"],
            "ultimo_pedido": ultimo_pedido[:10] if ultimo_pedido else "—",
            "ultimo_nps": nps, "puntaje": score,
            "riesgo": "Alto" if score >= 4 else "Medio" if score >= 2 else "Bajo",
            "motivos": ", ".join(motivos), "accion": accion,
        })
    result.sort(key=lambda r: (-r["puntaje"], r["id"]))
    return result


def recomendaciones(db, mes: str | None = None, ref: date | None = None) -> list[dict]:
    """Examina el Data Warehouse, compara cada KPI con su meta y propone una acción con responsable."""
    ref = ref or today()
    k = kpis(db, mes, ref)
    recs: list[dict] = []

    def add(prioridad, objetivo, area, indicador, hallazgo, recomendacion, responsable):
        recs.append({"prioridad": prioridad, "objetivo": objetivo, "area": area, "indicador": indicador,
                     "hallazgo": hallazgo, "recomendacion": recomendacion, "responsable": responsable})

    # O1 · Captación: eficiencia de canales.
    canales = [c for c in k["canales"] if c["costo"] > 0]
    sin_conv = [c for c in canales if c["nuevas_pymes"] == 0]
    con_conv = sorted([c for c in canales if c["nuevas_pymes"]], key=lambda c: c["cac"])
    mejor = con_conv[0] if con_conv else None
    if not canales:
        add("Sin datos", "O1 Captación", "Canales", "CAC por canal",
            "No hay gasto de marketing registrado en el mes.", "Registrar la inversión por canal.", "Comercial")
    elif sin_conv:
        nombres = ", ".join(c["canal"] for c in sin_conv)
        gasto = sum(c["costo"] for c in sin_conv)
        destino = f" hacia {mejor['canal']} (CAC {_soles(mejor['cac'])})" if mejor else ""
        corte = f" (mes en curso, corte al {k['fin']})" if k["parcial"] else ""
        add("Media" if k["parcial"] else "Alta", "O1 Captación", "Canales", "CAC por canal",
            f"{nombres}: {_soles(gasto)} invertidos sin nuevas PYMEs de pago{corte}.",
            f"Pausar o reducir la inversión en {nombres} y reasignarla{destino}.", "Comercial")
    else:
        peor = con_conv[-1]
        if peor["cac"] > METAS["cac"]:
            add("Media", "O1 Captación", "Canales", "CAC por canal",
                f"{peor['canal']} tiene el CAC más alto ({_soles(peor['cac'])}); "
                f"{mejor['canal']} el más bajo ({_soles(mejor['cac'])}). Meta: {_soles(METAS['cac'])}.",
                f"Mover parte del presupuesto de {peor['canal']} a {mejor['canal']} y revisar el mensaje de "
                f"{peor['canal']}.", "Comercial")
        else:
            add("En meta", "O1 Captación", "Canales", "CAC por canal",
                f"Todos los canales tienen CAC ≤ {_soles(METAS['cac'])}.",
                "Mantener la mezcla de canales y escalar gradualmente el de menor CAC.", "Comercial")

    # O1 · Activación (onboarding).
    estancadas = pruebas_estancadas(db, ref)
    if k["activacion"] is None:
        add("Sin datos", "O1 Captación", "Onboarding", "Activación ≤ 7 días",
            "No hay pruebas iniciadas en la cohorte del mes.",
            f"Revisar las {len(estancadas)} pruebas estancadas de meses anteriores." if estancadas
            else "Sin acción.", "Producto")
    elif k["activacion"] < METAS["activacion"]:
        add("Alta" if k["activacion"] < BASES["activacion"] else "Media", "O1 Captación", "Onboarding",
            "Activación ≤ 7 días",
            f"Activación {k['activacion']:.0f} % (meta {METAS['activacion']} %). "
            f"{len(estancadas)} PYMEs llevan más de 7 días en prueba sin activarse.",
            "Acompañar la primera venta en el ERP (llamada o video de 15 min) a las pruebas estancadas.",
            "Producto / Soporte")
    else:
        add("En meta", "O1 Captación", "Onboarding", "Activación ≤ 7 días",
            f"Activación {k['activacion']:.0f} % (meta {METAS['activacion']} %).",
            "Mantener el proceso de onboarding actual.", "Producto")

    # O1 · Conversión a pago.
    activos_sin_pago = activados_sin_pago(db)
    if k["conversion"] is not None and k["conversion"] < METAS["conversion"]:
        add("Media", "O1 Captación", "Ventas", "Conversión a pago",
            f"Conversión de la cohorte {k['conversion']:.0f} % (meta {METAS['conversion']} %). "
            f"{len(activos_sin_pago)} PYMEs usan el ERP pero no pagan.",
            "Seguimiento comercial a las PYMEs activadas sin pago con una oferta de primer mes.", "Comercial")
    elif activos_sin_pago:
        add("Baja", "O1 Captación", "Ventas", "Conversión a pago",
            f"{len(activos_sin_pago)} PYMEs activadas todavía no pagan.",
            "Incluirlas en la agenda comercial de la semana.", "Comercial")

    # O2 · Retención.
    riesgo = cuentas_en_riesgo(db, ref)
    altos = [r for r in riesgo if r["riesgo"] == "Alto"]
    if k["churn"] is None:
        add("Sin datos", "O2 Retención", "Clientes", "Churn mensual",
            "No hay clientes al inicio del mes para calcular churn.", "Sin acción.", "Comercial / CRM")
    else:
        prioridad = ("Alta" if k["churn"] > BASES["churn"] else "Media" if k["churn"] > METAS["churn"]
                     else "En meta")
        add(prioridad, "O2 Retención", "Clientes", "Churn mensual",
            f"Churn {k['churn']:.1f} % (meta ≤ {METAS['churn']} %): {k['bajas']} bajas de {k['base_inicio']} "
            f"clientes. {len(altos)} cuentas activas con riesgo alto.",
            "Contactar primero las cuentas de riesgo alto y registrar el motivo de cada baja en el CRM."
            if prioridad != "En meta" else "Mantener el seguimiento mensual de cuentas en riesgo.",
            "Comercial / CRM")

    # O2 · Satisfacción.
    if k["nps"] is None:
        add("Sin datos", "O2 Retención", "Satisfacción", "NPS", "No hay encuestas en el mes.",
            "Enviar la encuesta NPS a los clientes activos.", "Soporte")
    else:
        prioridad = "Alta" if k["nps"] < BASES["nps"] else "Media" if k["nps"] < METAS["nps"] else "En meta"
        add(prioridad, "O2 Retención", "Satisfacción", "NPS",
            f"NPS {k['nps']:.1f} con {k['encuestas']} encuestas (meta {METAS['nps']}).",
            "Llamar a los detractores (0–6) en 48 h y llevar sus causas al backlog de producto."
            if prioridad != "En meta" else "Pedir referidos a los promotores (9–10).", "Soporte / Producto")

    # O3 · Rentabilidad.
    if k["ltv_cac"] is None:
        add("Sin datos", "O3 Rentabilidad", "Finanzas", "LTV/CAC",
            "LTV/CAC no estimable en el mes (churn cero o sin conversiones).",
            "Evaluar con un periodo más largo antes de decidir inversión.", "Finanzas")
    else:
        v = k["ltv_cac"]
        prioridad = "Alta" if v < 1 else "Media" if v < 3 else "Baja" if v < METAS["ltv_cac"] else "En meta"
        texto = {"Alta": "Cada cliente cuesta más de lo que aporta: congelar el aumento de inversión y revisar precio y costo directo.",
                 "Media": "No escalar la inversión hasta superar 3,0; priorizar retención y canales baratos.",
                 "Baja": "Cerca de la meta: escalar solo los canales con CAC bajo.",
                 "En meta": "Hay margen para escalar la captación de forma controlada."}[prioridad]
        add(prioridad, "O3 Rentabilidad", "Finanzas", "LTV/CAC",
            f"LTV/CAC {v:.2f} (meta {METAS['ltv_cac']:.1f}); LTV {_soles(k['ltv'])}, CAC {_soles(k['cac'])}.",
            texto, "Dirección / Finanzas")

    equilibrio = COSTO_FIJO // (INGRESO_PYME - COSTO_PYME)
    faltan = max(0, equilibrio - k["facturadas"])
    if faltan:
        ritmo = (f" Al ritmo neto del mes (+{k['altas_netas']} PYMEs) tomaría unos "
                 f"{-(-faltan // k['altas_netas'])} meses." if k["altas_netas"] > 0 else
                 " El crecimiento neto del mes no es positivo.")
        add("Alta" if k["resultado"] < 0 else "Media", "O3 Rentabilidad", "Finanzas", "Punto de equilibrio",
            f"{k['facturadas']} PYMEs facturadas; se necesitan {equilibrio} para cubrir "
            f"{_soles(COSTO_FIJO)} de costo fijo (resultado del mes {_soles(k['resultado'])}).{ritmo}",
            "Crecer por los canales de menor CAC, reducir churn y revisar costos fijos antes de bajar precios.",
            "Dirección / Finanzas")
    else:
        add("En meta", "O3 Rentabilidad", "Finanzas", "Punto de equilibrio",
            f"{k['facturadas']} PYMEs facturadas superan el equilibrio de {equilibrio}.",
            "Reinvertir el excedente en producto y captación eficiente.", "Dirección / Finanzas")

    # O4 · Calidad del servicio.
    if k["fcr"] is None:
        add("Sin datos", "O4 Calidad", "Soporte", "FCR y primera respuesta", "No hay tickets en el mes.",
            "Sin acción.", "Soporte")
    else:
        lento = k["respuesta_min"] is not None and k["respuesta_min"] > METAS["respuesta_min"]
        prioridad = ("Alta" if k["fcr"] < BASES["fcr"] else "Media" if k["fcr"] < METAS["fcr"] or lento
                     else "En meta")
        add(prioridad, "O4 Calidad", "Soporte", "FCR y primera respuesta",
            f"FCR {k['fcr']:.1f} % (meta {METAS['fcr']} %); primera respuesta {k['respuesta_min']:.0f} min "
            f"(meta < {METAS['respuesta_min']} min) en {k['tickets']} tickets.",
            "Crear guías rápidas para las consultas repetidas y reforzar el turno de mayor demanda."
            if prioridad != "En meta" else "Mantener los tiempos actuales.", "Soporte")

    if k["despachos_sin_pago"] > METAS["despachos_sin_pago"]:
        add("Alta", "O4 Calidad", "Producto", "Despachos sin pago",
            f"{k['despachos_sin_pago']} despachos sin cobro íntegro previo en el histórico del DW.",
            "Revisar la regla de candado del ERP y auditar los pedidos afectados.", "Producto")
    else:
        add("En meta", "O4 Calidad", "Producto", "Despachos sin pago",
            "0 despachos sin cobro previo: el candado del ERP cumple la propuesta de valor.",
            "Mantener la regla de bloqueo y su prueba automática.", "Producto")

    sin_uso = [r for r in riesgo if "sin pedidos en 30 días" in r["motivos"]]
    if sin_uso:
        add("Media", "O4 Calidad", "Adopción", "PYMEs sin uso",
            f"{len(sin_uso)} clientes de pago no registraron pedidos en los últimos 30 días.",
            "Ofrecer capacitación de uso: un cliente que no usa el ERP es el próximo en cancelar.",
            "Producto / Soporte")

    recs.sort(key=lambda r: PRIORIDADES.index(r["prioridad"]))
    return recs
