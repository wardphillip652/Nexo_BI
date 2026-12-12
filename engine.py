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
SEMILLA = 9

CHANNELS = ["Tienda física", "WhatsApp", "Tienda web"]
METHODS = ["Yape", "Plin", "Efectivo", "Transferencia", "Tarjeta"]
ACQ = ["Referidos", "Instagram", "Gremios", "TikTok"]
# Cómo se sabe el canal: cada canal deja una huella al registrarse el prospecto en el CRM.
CAPTURA = {
    "Referidos": "Código de referido del cliente que recomienda",
    "Instagram": "Enlace con UTM (utm_source=instagram)",
    "Gremios": "Código de convenio del gremio",
    "TikTok": "Enlace con UTM (utm_source=tiktok)",
}
# Categorías de ticket (soporte) y motivos de baja (CRM): permiten llegar a la causa principal.
CATEGORIAS = ["Facturación electrónica", "Configuración de pagos", "Capacitación de uso",
              "Inventario y stock", "Acceso y usuarios"]
MOTIVOS_BAJA = ["No logró usar el ERP (onboarding)", "Precio alto frente al uso",
                "Fallas de facturación electrónica", "Cerró o pausó su negocio", "No registrado"]
ZONES = ["San Juan de Lurigancho", "Los Olivos", "Comas", "San Martín de Porres", "Ate",
         "Santiago de Surco", "San Miguel", "Cercado de Lima", "La Victoria", "Villa El Salvador"]
PRODUCTS = [
    ("Cuaderno A4 cuadriculado 100 h", 6.50),
    ("Lápices grafito x 12", 9.90),
    ("Mochila escolar", 79.90),
    ("Cartuchera doble", 15.90),
    ("Plumones x 12", 18.50),
    ("Papel bond A4 x 500", 22.00),
    ("Colores x 24", 24.90),
    ("Goma en barra 40 g", 4.50),
]
# Planes de suscripción: precio mensual y costo directo (nube, OSE de facturación, pasarela y soporte).
PLANES = {"Básico": (49, 24), "Plus": (79, 38), "Pro": (99, 46)}

INGRESO_PYME = 64   # ingreso promedio supuesto (mezcla de planes: base S/ 49 + adicionales)
COSTO_PYME = 32     # costo directo promedio supuesto por PYME facturada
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
    alta TEXT, prueba TEXT, activacion TEXT, conversion TEXT, baja TEXT, captura TEXT, motivo_baja TEXT,
    plan TEXT);
CREATE TABLE oltp_producto(id INTEGER PRIMARY KEY, nombre TEXT, precio REAL);
CREATE TABLE oltp_stock(pyme INTEGER, producto INTEGER, stock INTEGER, PRIMARY KEY(pyme, producto));
CREATE TABLE oltp_pedido(id INTEGER PRIMARY KEY, pyme INTEGER REFERENCES oltp_pyme(id), fecha TEXT,
    canal TEXT, producto INTEGER REFERENCES oltp_producto(id), cantidad INTEGER, monto REAL, zona TEXT,
    estado TEXT, pago TEXT, metodo TEXT, despacho TEXT, entrega TEXT, limite TEXT);
CREATE TABLE oltp_ticket(id INTEGER PRIMARY KEY, pyme INTEGER, fecha TEXT, minutos REAL, fcr INTEGER,
    categoria TEXT);
CREATE TABLE oltp_encuesta(id INTEGER PRIMARY KEY, pyme INTEGER, fecha TEXT, puntuacion INTEGER);
CREATE TABLE oltp_facturacion(pyme INTEGER, mes TEXT, ingreso REAL, costo REAL, PRIMARY KEY(pyme, mes));
CREATE TABLE oltp_marketing(mes TEXT, canal TEXT, costo REAL, PRIMARY KEY(mes, canal));
CREATE TABLE cambios(seq INTEGER PRIMARY KEY AUTOINCREMENT, tipo TEXT, entidad TEXT, fecha TEXT, accion TEXT);

-- Data Warehouse (dimensiones y hechos)
CREATE TABLE dim_tiempo(fecha TEXT PRIMARY KEY, mes TEXT, anio INTEGER, temporada TEXT);
CREATE TABLE dim_pyme(id INTEGER PRIMARY KEY, nombre TEXT, rubro TEXT, distrito TEXT, canal_captacion TEXT,
    captura TEXT, plan TEXT);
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
    activacion TEXT, conversion TEXT, baja TEXT, motivo_baja TEXT);
CREATE TABLE fact_finanzas(pyme INTEGER REFERENCES dim_pyme(id), mes TEXT, ingreso REAL, costo REAL,
    PRIMARY KEY(pyme, mes));
CREATE TABLE fact_marketing(mes TEXT, canal TEXT, costo REAL, PRIMARY KEY(mes, canal));
CREATE TABLE fact_tickets(id INTEGER PRIMARY KEY, pyme INTEGER, fecha TEXT, minutos REAL, fcr INTEGER,
    categoria TEXT);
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
    """Crea la base de la sesión con seis meses cerrados más el mes en curso y ejecuta la carga inicial."""
    ref = ref or today()
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    for i, (name, price) in enumerate(PRODUCTS, 1):
        db.execute("INSERT INTO oltp_producto VALUES (?, ?, ?)", (i, name, price))
    _simular(db, ref)
    db.commit()
    etl(db)
    return db


# Perfiles de canal: prospectos por mes, probabilidad de iniciar prueba, de activarse y de pagar.
_PERFIL = {
    "Referidos": dict(leads=5.0, prueba=0.88, activa=0.82, paga=0.78),
    "Instagram": dict(leads=11.0, prueba=0.72, activa=0.40, paga=0.62),
    "Gremios": dict(leads=6.0, prueba=0.90, activa=0.76, paga=0.72),
    "TikTok": dict(leads=8.0, prueba=0.68, activa=0.60, paga=0.62),
}
_NOMBRES = ["Santa Rosa", "El Estudiante", "San Martín", "Mi Cole", "Los Andes", "El Saber", "Nueva Era",
            "Arcoíris", "San Judas Tadeo", "La Económica", "Los Pinos", "Mundo Escolar", "El Cuaderno", "Sol de Oro",
            "La Estrella", "Las Flores", "San Pedro", "El Progreso", "Corazón de Jesús", "Virgen de Fátima",
            "El Lápiz", "Don Bosco", "Mi Barrio", "La Familia", "Señor de Luren", "Kantu", "Inti", "El Pionero",
            "San Antonio", "La Amistad", "Mis Útiles", "El Triunfo", "Santa Ana", "Los Ángeles", "Pachacútec",
            "El Maestro", "Nuevo Horizonte", "La Unión", "San Felipe", "Chasqui", "Las Palmeras", "El Recreo",
            "Rayito de Sol", "Santa Isabel", "Mi Escuelita", "El Buen Pastor", "San Carlos", "La Colmena",
            "Wiracocha", "El Ingenio", "Sagrado Corazón", "Puerto Rico", "Machu Picchu", "Las Lomas"]
_MAS_NOMBRES = ["Doña Rosa", "Don Lucho", "Hermanos Quispe", "Mamani", "Familia Huamán", "Doña Carmencita", "Don Julio",
                "Rojas", "Los Hermanos Flores", "Señora Juana", "Tía Meche", "Mi Estrella", "Huancayo", "Ayacucho",
                "Cusco", "Arequipa", "El Norteño", "La Norteñita", "Santa Clara", "San Benito", "Las Américas",
                "El Sol Naciente", "La Esquina", "La Cuadra", "El Paradero", "Mercado Central", "Plaza Norte", "Zárate",
                "Canto Grande", "Mangomarca", "Pro", "Collique", "Huaycán", "El Agustino", "Tahuantinsuyo",
                "Condevilla", "Palao", "Zapallal", "La Molina Vieja", "Vista Alegre", "Mi Perú", "Kusi", "Illari",
                "Sumaq", "Tika", "Pukllay", "Yachay", "Willay", "Ñawi", "Allin", "Ccori", "Wayra", "Rimay",
                "El Aprendiz", "El Alumno", "El Escolar", "La Mochila", "El Crayón", "El Borrador", "La Regla",
                "El Compás", "La Pizarra", "El Pupitre", "La Tiza", "Papelito", "Los Útiles", "Nuevo Amanecer",
                "Buena Vista", "Bella Luz", "La Primavera", "El Olivar", "Los Jazmines", "Las Gardenias", "Las Orquídeas",
                "Santa Teresita", "San Martín de Porres", "Santo Domingo", "Santa Mónica", "San José", "San Lucas",
                "San Mateo", "Jesús Nazareno", "Cruz de Motupe", "Señor de los Milagros", "Virgen de la Puerta",
                "Virgen de Chapi", "Santa Rita", "San Francisco"]
_TIPO_RUBRO = {"Librería": ["Librería", "Librería y Bazar"], "Bazar": ["Bazar"], "Papelería": ["Papelería"],
               "Comercio": ["Comercial", "Distribuidora", "Inversiones"]}
_TIPOS = [("Librería", "Librería"), ("Bazar", "Bazar"), ("Papelería", "Papelería"),
          ("Librería y Bazar", "Librería"), ("Comercial", "Comercio"), ("Distribuidora", "Comercio")]
_SUFIJOS = ["", "", "", " E.I.R.L.", " S.A.C."]


def _lognorm(rng: random.Random, mediana: float, sigma: float) -> float:
    return mediana * pow(2.718281828, rng.gauss(0, sigma))


def _poisson(rng: random.Random, lam: float) -> int:
    n, p, limite = 0, 1.0, pow(2.718281828, -lam)
    while True:
        p *= rng.random()
        if p <= limite:
            return n
        n += 1


def _simular(db: sqlite3.Connection, ref: date) -> None:
    """Simula la operación de la startup desde su lanzamiento (hace seis meses).

    El azar se consume siempre en el mismo orden y los eventos posteriores al corte se descartan al
    insertar, de modo que los meses cerrados dan las mismas cifras en cualquier día de la demo.
    """
    rng = random.Random(SEMILLA)
    meses = [month(k, ref) for k in range(-6, 1)]

    def dia(mes: str, u: float) -> date:
        last = calendar.monthrange(int(mes[:4]), int(mes[5:]))[1]
        return date.fromisoformat(f"{mes}-{1 + int(u * last):02d}")

    def ok(d: date | None) -> str | None:
        return str(d) if d and d <= ref else None

    usados: set[str] = set()
    # Nombres comerciales: generador aparte para no alterar la simulación; cada nombre base se usa
    # una sola vez por rubro, así no se repiten negocios parecidos.
    rn = random.Random(SEMILLA + 7)
    pool = {r: rn.sample(_NOMBRES + _MAS_NOMBRES, len(_NOMBRES + _MAS_NOMBRES)) for r in _TIPO_RUBRO}

    def nombre() -> tuple[str, str]:
        while True:  # mismo consumo de azar que la versión original (reproducibilidad de las cifras)
            tipo, rubro = _TIPOS[rng.randrange(len(_TIPOS))]
            base = _NOMBRES[rng.randrange(len(_NOMBRES))]
            suf = _SUFIJOS[rng.randrange(len(_SUFIJOS))]
            n = f"{tipo} {base}{suf}"
            if n not in usados:
                usados.add(n)
                tipos = _TIPO_RUBRO[rubro]
                legal = rn.choice(["", "", "", " E.I.R.L.", " S.A.C."])
                return f"{tipos[rn.randrange(len(tipos))]} {pool[rubro].pop()}{legal}", rubro

    # 1) CRM: prospectos por canal con crecimiento mensual.
    clientes = []
    pid = 0
    for k, mes in enumerate(meses):
        crecimiento = 1 + 0.12 * k
        for canal in ACQ:
            perfil = _PERFIL[canal]
            for _ in range(_poisson(rng, perfil["leads"] * crecimiento)):
                pid += 1
                alta = dia(mes, rng.random())
                u = [rng.random() for _ in range(6)]
                prueba = alta + timedelta(days=int(u[0] * 3)) if u[1] < perfil["prueba"] else None
                act = conv = None
                if prueba and u[2] < perfil["activa"]:
                    espera = int(_lognorm(rng, 3, 0.75))  # la mayoría se activa en la primera semana
                    act = prueba + timedelta(days=min(espera, 13))
                    if u[3] < perfil["paga"]:
                        conv = prueba + timedelta(days=14 + int(u[4] * 4))  # fin de la prueba de 14 días
                plan = "Básico" if u[5] < 0.56 else "Plus" if u[5] < 0.86 else "Pro"
                n, rubro = nombre()
                clientes.append(dict(id=pid, nombre=n, rubro=rubro, distrito=ZONES[rng.randrange(len(ZONES))],
                                     canal=canal, alta=alta, prueba=prueba, act=act, conv=conv, plan=plan,
                                     uso=_lognorm(rng, 1.0, 0.55), baja=None, motivo=None))
    # Cliente representativo del Design Thinking: Carmen (primer cliente, plan Plus, uso intenso).
    carmen = clientes[0]
    inicio = date.fromisoformat(f"{meses[0]}-03")
    carmen.update(nombre="Librería de Carmen", rubro="Librería", distrito="San Martín de Porres",
                  canal="Gremios", alta=inicio, prueba=inicio, act=inicio + timedelta(days=1),
                  conv=inicio + timedelta(days=14), plan="Plus", uso=2.2)

    # 2) Operación mensual: facturación, uso (muestra de pedidos), soporte, NPS y bajas.
    tickets, encuestas, facturas, pedidos = [], [], [], []
    for k, mes in enumerate(meses):
        ini = date.fromisoformat(f"{mes}-01")
        activos = [c for c in clientes if c["conv"] and c["conv"].strftime("%Y-%m") <= mes and not c["baja"]]
        for c in activos:
            precio, costo = PLANES[c["plan"]]
            facturas.append((c["id"], mes, precio, costo))
            nuevo = (ini - c["conv"]).days < 60
            # Soporte: los clientes nuevos abren más tickets.
            mal_facturacion = False
            for _ in range(_poisson(rng, 0.45 + (0.55 if nuevo else 0))):
                r = rng.random()
                cat = (CATEGORIAS[0] if r < 0.30 else CATEGORIAS[1] if r < 0.42 else
                       CATEGORIAS[2] if r < 0.67 else CATEGORIAS[3] if r < 0.85 else CATEGORIAS[4])
                if cat == CATEGORIAS[2] and not nuevo and rng.random() < 0.5:
                    cat = CATEGORIAS[3]
                p_fcr = {CATEGORIAS[0]: 0.52, CATEGORIAS[1]: 0.55, CATEGORIAS[2]: 0.93,
                         CATEGORIAS[3]: 0.90, CATEGORIAS[4]: 0.96}[cat]
                fcr = int(rng.random() < p_fcr)
                minutos = round(_lognorm(rng, 13, 0.6) * (1.5 if cat == CATEGORIAS[0] else 1), 1)
                tickets.append((c["id"], dia(mes, rng.random()), round(min(minutos, 180), 1), fcr, cat))
                if cat == CATEGORIAS[0] and not fcr:
                    mal_facturacion = True
            # NPS: encuesta mensual con ~40 % de respuesta.
            if rng.random() < 0.55:
                nota = rng.gauss(8.4, 1.2) + (0.6 if c["uso"] > 1.3 else 0) - (2.8 if mal_facturacion else 0)
                encuestas.append((c["id"], dia(mes, 0.6 + 0.4 * rng.random()), max(0, min(10, round(nota)))))
            # Uso del ERP: muestra de pedidos (telemetría), menor en clientes que se van a ir.
            riesgo = (0.03 + (0.06 if c["uso"] < 0.65 else 0) + (0.02 if c["plan"] == "Básico" else 0)
                      + (0.10 if mal_facturacion else 0))
            se_va = (ini - c["conv"]).days >= 25 and rng.random() < riesgo and c is not carmen
            n_ped = _poisson(rng, 6 * c["uso"] * (0.35 if se_va else 1))
            for _ in range(n_ped):
                pedidos.append((c["id"], dia(mes, rng.random()), rng.random()))
            if se_va:
                c["baja"] = dia(mes, 0.3 + 0.7 * rng.random())
                r = rng.random()
                if mal_facturacion and r < 0.75:
                    c["motivo"] = MOTIVOS_BAJA[2]
                elif c["uso"] < 0.65 and r < 0.8:
                    c["motivo"] = MOTIVOS_BAJA[0]
                elif c["plan"] == "Básico" and r < 0.7:
                    c["motivo"] = MOTIVOS_BAJA[1]
                else:
                    c["motivo"] = MOTIVOS_BAJA[3] if r < 0.9 else MOTIVOS_BAJA[0]
        mk = {"Referidos": 60 + 40 * sum(1 for c in clientes if c["canal"] == "Referidos" and c["conv"]
                                         and c["conv"].strftime("%Y-%m") == mes),  # bono por referido
              "Instagram": round(_lognorm(rng, 950 * (1 + 0.08 * k), 0.12)),
              "Gremios": 450,  # convenio mensual con la asociación de libreros
              "TikTok": round(_lognorm(rng, 380 * (1 + 0.08 * k), 0.15))}
        for canal in ACQ:
            db.execute("INSERT INTO oltp_marketing VALUES (?, ?, ?)", (mes, canal, mk[canal]))

    for c in clientes:
        if c["alta"] > ref:
            continue
        baja = ok(c["baja"]) if ok(c["conv"]) else None
        db.execute("INSERT INTO oltp_pyme VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   (c["id"], c["nombre"], c["rubro"], c["distrito"], c["canal"], str(c["alta"]), ok(c["prueba"]),
                    ok(c["act"]), ok(c["conv"]), baja, CAPTURA[c["canal"]], c["motivo"] if baja else None,
                    c["plan"]))
        for p in range(1, len(PRODUCTS) + 1):
            db.execute("INSERT INTO oltp_stock VALUES (?, ?, ?)", (c["id"], p, 200))
        change(db, "crm", c["id"])
    convertidos = {c["id"] for c in clientes if ok(c["conv"])}
    for f in facturas:
        if f[0] in convertidos:
            db.execute("INSERT INTO oltp_facturacion VALUES (?, ?, ?, ?)", f)
    for t in tickets:
        if t[1] <= ref and t[0] in convertidos:
            db.execute("INSERT INTO oltp_ticket(pyme, fecha, minutos, fcr, categoria) VALUES (?, ?, ?, ?, ?)",
                       (t[0], str(t[1]), t[2], t[3], t[4]))
    for e_ in encuestas:
        if e_[1] <= ref and e_[0] in convertidos:
            db.execute("INSERT INTO oltp_encuesta(pyme, fecha, puntuacion) VALUES (?, ?, ?)",
                       (e_[0], str(e_[1]), e_[2]))

    # 3) Pedidos del ERP (telemetría): pagados antes del despacho gracias al candado.
    oid = 0

    def pedido(pyme: int, d: date, u: float, idx: int, hoy: bool = False) -> None:
        nonlocal oid
        oid += 1
        r = random.Random(SEMILLA * 100003 + oid)  # independiente del flujo principal
        p = r.randrange(len(PRODUCTS)) + 1
        q = 1 + int(r.random() ** 2 * 6)
        monto = round(PRODUCTS[p - 1][1] * q, 2)
        stamp = datetime.combine(d, datetime.min.time()).replace(hour=8 + int(u * 12), minute=int(u * 997) % 60)
        if hoy:
            pagado = idx % 8 != 0
            enviado = pagado and idx % 4 != 0
            entregado = enviado and idx % 3 != 0
        else:
            pagado = r.random() > 0.03          # 3 % abandonados sin pago
            enviado = entregado = pagado
        canal = CHANNELS[0] if r.random() < 0.6 else CHANNELS[1] if r.random() < 0.75 else CHANNELS[2]
        x = r.random()
        metodo = METHODS[0] if x < 0.45 else METHODS[1] if x < 0.6 else METHODS[2] if x < 0.85 else \
            METHODS[3] if x < 0.95 else METHODS[4]
        pago = (stamp + timedelta(seconds=round(_lognorm(r, 24, 0.35)))) if pagado else None
        despacho = (pago + timedelta(minutes=15 + int(r.random() * 60))) if enviado else None
        entrega = (despacho + timedelta(minutes=int(_lognorm(r, 110, 0.5)))) if entregado else None
        estado = "Entregado" if entregado else "En ruta" if enviado else "Pagado" if pagado else "Pendiente"
        db.execute("INSERT INTO oltp_pedido VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   (oid, pyme, stamp.isoformat(), canal, p, q, monto, ZONES[r.randrange(len(ZONES))], estado,
                    pago.isoformat() if pago else None, metodo if pagado else None,
                    despacho.isoformat() if despacho else None, entrega.isoformat() if entrega else None,
                    (stamp + timedelta(hours=4)).isoformat()))
        change(db, "pedido", oid)

    for pyme, d, u in sorted(pedidos, key=lambda x: (x[1], x[0])):
        if d < ref and str(d) >= (scalar(db, "SELECT conversion FROM oltp_pyme WHERE id = ?", (pyme,)) or "9999"):
            pedido(pyme, d, u, 0)
    for j in range(40):  # pedidos del día de la librería de Carmen (módulo ERP auxiliar)
        pedido(1, ref, (j + 0.5) / 40, j, hoy=True)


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
            db.execute("INSERT OR REPLACE INTO dim_pyme VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (p["id"], p["nombre"], p["rubro"], p["distrito"], p["canal"], p["captura"], p["plan"]))
            db.execute("INSERT OR REPLACE INTO fact_crm VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (p["id"], p["alta"], p["prueba"], p["activacion"], p["conversion"], p["baja"],
                        p["motivo_baja"] or ("No registrado" if p["baja"] else None)))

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


def lead(db, name: str, channel: str, zone: str, captura: str | None = None, plan: str = "Básico") -> int:
    """Registra un prospecto. El canal se conoce por la huella del registro (UTM, código de
    referido o de gremio); si no hay huella, por la pregunta «¿Cómo nos conociste?»."""
    if not name or not name.strip():
        raise ValueError("Ingresa un nombre.")
    with db:
        pid = db.execute(
            "INSERT INTO oltp_pyme(nombre, rubro, distrito, canal, alta, captura, plan) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name.strip(), "Librería", zone, channel, str(today()),
             captura or CAPTURA.get(channel, "Formulario «¿Cómo nos conociste?»"), plan),
        ).lastrowid
        for p in range(1, len(PRODUCTS) + 1):
            db.execute("INSERT INTO oltp_stock VALUES (?, ?, ?)", (pid, p, 100))
        change(db, "crm", pid, "Nuevo prospecto")
    return pid


def crm_action(db, pid: int, action: str, motivo: str | None = None) -> None:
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
            precio, costo = PLANES.get(p["plan"] or "Básico", PLANES["Básico"])
            db.execute("INSERT OR REPLACE INTO oltp_facturacion VALUES (?, ?, ?, ?)", (pid, month(), precio, costo))
        elif action == "Cancelar suscripción" and p["conversion"] and not p["baja"]:
            field = "baja"  # la facturación del mes ya devengada se conserva
            db.execute("UPDATE oltp_pyme SET motivo_baja = ? WHERE id = ?", (motivo or "No registrado", pid))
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


def ultimo_cerrado(ref: date | None = None) -> str:
    """Último mes cerrado: el que se usa por defecto para reportar."""
    return month(-1, ref)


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
    # Activación: pruebas iniciadas en el mes que ya cumplieron 7 días (maduras).
    corte7 = str(date.fromisoformat(end) - timedelta(days=7))
    maduras = [c for c in trial if c["prueba"] <= corte7]
    within7 = [c for c in maduras if c["activacion"] and c["activacion"] <= end and
               (date.fromisoformat(c["activacion"]) - date.fromisoformat(c["prueba"])).days <= 7]
    # Conversión: pruebas cuyo periodo de 14 días terminó en el mes y que pagaron.
    fin_prueba = [c for c in crm if c["prueba"] and
                  start <= str(date.fromisoformat(c["prueba"]) + timedelta(days=14)) <= end]
    pagan = [c for c in fin_prueba if c["conversion"] and c["conversion"] <= str(
        date.fromisoformat(c["prueba"]) + timedelta(days=21))]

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
        "activacion": None if not maduras else 100 * len(within7) / len(maduras),
        "conversion": None if not fin_prueba else 100 * len(pagan) / len(fin_prueba),
        "pruebas_maduras": len(maduras), "pruebas_finalizadas": len(fin_prueba),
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
    """PYMEs con la prueba de 14 días aún vigente que no se activaron en `dias` días (onboarding)."""
    ref = ref or today()
    limite = str(ref - timedelta(days=dias))
    vigente = str(ref - timedelta(days=14))
    return rows(db, "SELECT p.id, p.nombre, p.canal_captacion AS canal, c.prueba, "
                    "CAST(julianday(?) - julianday(c.prueba) AS INTEGER) AS dias_en_prueba "
                    "FROM fact_crm c JOIN dim_pyme p ON p.id = c.pyme "
                    "WHERE c.prueba IS NOT NULL AND c.activacion IS NULL AND c.baja IS NULL AND c.prueba <= ? "
                    "AND c.prueba >= ? ORDER BY c.prueba DESC", (str(ref), limite, vigente))


def activados_sin_pago(db, ref: date | None = None) -> list[dict]:
    """PYMEs activadas cuya prueba terminó hace poco (≤ 21 días) y todavía no pagan: seguimiento comercial."""
    ref = ref or today()
    return rows(db, "SELECT p.id, p.nombre, p.canal_captacion AS canal, c.prueba, c.activacion "
                    "FROM fact_crm c JOIN dim_pyme p ON p.id = c.pyme "
                    "WHERE c.activacion IS NOT NULL AND c.conversion IS NULL AND c.baja IS NULL "
                    "AND c.prueba >= ? ORDER BY c.activacion DESC", (str(ref - timedelta(days=21)),))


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
    activos_sin_pago = activados_sin_pago(db, ref)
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

    margen_unit = (k["margen"] / k["facturadas"]) if k["facturadas"] else (INGRESO_PYME - COSTO_PYME)
    equilibrio = -(-COSTO_FIJO // round(margen_unit))
    faltan = max(0, equilibrio - k["facturadas"])
    if faltan:
        ritmo = (f" Al ritmo neto del mes (+{k['altas_netas']} PYMEs) tomaría unos "
                 f"{-(-faltan // k['altas_netas'])} meses." if k["altas_netas"] > 0 else
                 " El crecimiento neto del mes no es positivo.")
        add("Alta" if k["resultado"] < 0 else "Media", "O3 Rentabilidad", "Finanzas", "Punto de equilibrio",
            f"{k['facturadas']} PYMEs facturadas; con un margen de {_soles(margen_unit)} por PYME se necesitan "
            f"{equilibrio} para cubrir {_soles(COSTO_FIJO)} de costo fijo (resultado del mes "
            f"{_soles(k['resultado'])}).{ritmo}",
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


# ---------------------------------------------------------------------------
# Diagnóstico drill-down: del KPI que no gusta a la causa principal
# ---------------------------------------------------------------------------
DIAGNOSTICOS = ["CAC por canal", "Activación ≤ 7 días", "Churn mensual", "NPS", "FCR (soporte)"]


def _pareto(items: list[str]) -> list[dict]:
    """Cuenta causas y las ordena de mayor a menor con su % acumulado (principio 80/20)."""
    cont: dict[str, int] = {}
    for it in items:
        cont[it] = cont.get(it, 0) + 1
    total = sum(cont.values())
    acum, out = 0, []
    for causa, n in sorted(cont.items(), key=lambda x: (-x[1], x[0])):
        acum += n
        out.append({"causa": causa, "casos": n, "pct": round(100 * n / total, 1),
                    "pct_acumulado": round(100 * acum / total, 1)})
    return out


def diagnostico(db, indicador: str, mes: str | None = None, ref: date | None = None,
                historico: bool = False) -> dict:
    """Baja de nivel en cuatro pasos: KPI vs meta → desglose por dimensión → registros
    concretos (PYME, ticket, prospecto) → causa principal (Pareto) y acción.

    `historico=True` usa los seis meses del DW para tener casos suficientes.
    """
    ref = ref or today()
    k = kpis(db, mes, ref)
    m0 = date.fromisoformat(k["inicio"])
    desde = month(-5, m0) + "-01" if historico else k["inicio"]  # seis meses que terminan en el mes elegido
    hasta = k["fin"]
    out = {"indicador": indicador, "mes": k["mes"], "alcance": f"6 meses hasta {k['mes']}" if historico else k["mes"],
           "valor": None, "meta": None, "formato": "", "cumple": None, "dimension": "", "desglose": [],
           "foco": None, "foco_texto": "", "registros": [], "causas": [], "causa_principal": None,
           "accion": "", "responsable": ""}

    if indicador == "CAC por canal":
        out.update(valor=k["cac"], meta=METAS["cac"], formato="soles", dimension="Canal de captación",
                   responsable="Comercial")
        crm = rows(db, "SELECT c.*, p.nombre, p.canal_captacion AS canal, p.captura FROM fact_crm c "
                       "JOIN dim_pyme p ON p.id = c.pyme WHERE c.alta BETWEEN ? AND ?", (desde, hasta))
        gasto = {r["canal"]: r["g"] for r in rows(
            db, "SELECT canal, SUM(costo) AS g FROM fact_marketing WHERE mes BETWEEN ? AND ? GROUP BY canal",
            (desde[:7], hasta[:7]))}
        for c in ACQ:
            g = [x for x in crm if x["canal"] == c]
            n = {"prospectos": len(g), "pruebas": sum(bool(x["prueba"]) for x in g),
                 "activados": sum(bool(x["activacion"]) for x in g),
                 "pagos": sum(bool(x["conversion"]) for x in g)}
            out["desglose"].append({"canal": c, "gasto": gasto.get(c, 0), **n,
                                    "cac": _ratio(gasto.get(c, 0), n["pagos"])})
        peor = max(out["desglose"], key=lambda r: (r["cac"] is None, r["cac"] or 0, r["gasto"]))
        out["foco"] = peor["canal"]
        etapas = [("prospectos", "pruebas", "No inició la prueba"),
                  ("pruebas", "activados", "Inició prueba pero no se activó (onboarding)"),
                  ("activados", "pagos", "Se activó pero no pagó (cierre comercial)")]
        fugas = []
        for x in [x for x in crm if x["canal"] == peor["canal"]]:
            etapa = ("Convertido a pago" if x["conversion"] else
                     "Inició prueba pero no se activó (onboarding)" if x["prueba"] and not x["activacion"] else
                     "Se activó pero no pagó (cierre comercial)" if x["activacion"] else "No inició la prueba")
            out["registros"].append({"id": x["pyme"], "pyme": x["nombre"], "alta": x["alta"],
                                     "captura": x["captura"], "etapa_alcanzada": etapa})
            if etapa != "Convertido a pago":
                fugas.append(etapa)
        out["causas"] = _pareto(fugas)
        cac_txt = "sin clientes de pago (CAC no calculable)" if peor["cac"] is None else f"CAC {_soles(peor['cac'])}"
        out["foco_texto"] = (f"{peor['canal']}: {_soles(peor['gasto'])} invertidos, {peor['prospectos']} prospectos, "
                             f"{peor['activados']} activados y {peor['pagos']} pagos → {cac_txt}.")
        if out["causas"]:
            out["causa_principal"] = out["causas"][0]["causa"]
            out["accion"] = {
                "Inició prueba pero no se activó (onboarding)":
                    f"Antes de cortar {peor['canal']}, acompañar la primera venta en el ERP de sus prospectos "
                    "(llamada o video de 15 min) y medir si se activan; si no mejora en 30 días, reasignar el gasto.",
                "Se activó pero no pagó (cierre comercial)":
                    f"Seguimiento comercial a los activados de {peor['canal']} con oferta de primer mes.",
                "No inició la prueba":
                    f"Revisar el mensaje y la landing de {peor['canal']}: atrae registros que no prueban el ERP.",
            }[out["causa_principal"]]

    elif indicador == "Activación ≤ 7 días":
        out.update(valor=k["activacion"], meta=METAS["activacion"], formato="%", dimension="Canal de captación",
                   responsable="Producto / Soporte")
        crm = rows(db, "SELECT c.*, p.nombre, p.canal_captacion AS canal, p.rubro FROM fact_crm c "
                       "JOIN dim_pyme p ON p.id = c.pyme WHERE c.prueba BETWEEN ? AND ? AND c.prueba <= ?",
                   (desde, hasta, str(ref - timedelta(days=7))))
        for c in ACQ:
            g = [x for x in crm if x["canal"] == c]
            ok = [x for x in g if x["activacion"] and
                  (date.fromisoformat(x["activacion"]) - date.fromisoformat(x["prueba"])).days <= 7]
            out["desglose"].append({"canal": c, "pruebas_maduras": len(g), "activadas_7d": len(ok),
                                    "activacion_pct": _ratio(100 * len(ok), len(g))})
        peor = min([d for d in out["desglose"] if d["pruebas_maduras"]] or out["desglose"],
                   key=lambda r: r["activacion_pct"] if r["activacion_pct"] is not None else 101)
        out["foco"] = peor["canal"]
        out["foco_texto"] = (f"{peor['canal']}: {peor['activadas_7d']} de {peor['pruebas_maduras']} pruebas se "
                             f"activaron en 7 días.")
        sin = [x for x in crm if not x["activacion"]]
        for x in sin:
            out["registros"].append({"id": x["pyme"], "pyme": x["nombre"], "canal": x["canal"], "prueba": x["prueba"],
                                     "dias_en_prueba": (ref - date.fromisoformat(x["prueba"])).days})
        out["causas"] = _pareto([x["canal"] for x in sin])
        if out["causas"]:
            out["causa_principal"] = out["causas"][0]["causa"]
            out["accion"] = (f"Las pruebas sin activar se concentran en el canal {out['causa_principal']}: revisar qué "
                             "promete ese canal y darle un onboarding guiado (primera venta acompañada).")

    elif indicador == "Churn mensual":
        out.update(valor=k["churn"], meta=METAS["churn"], formato="%", dimension="Canal y rubro",
                   responsable="Comercial / CRM")
        bajas = rows(db, "SELECT c.*, p.nombre, p.canal_captacion AS canal, p.rubro FROM fact_crm c "
                         "JOIN dim_pyme p ON p.id = c.pyme WHERE c.baja BETWEEN ? AND ?", (desde, hasta))
        for c in ACQ:
            out["desglose"].append({"canal": c, "bajas": sum(x["canal"] == c for x in bajas)})
        for x in bajas:
            antes = str(date.fromisoformat(x["baja"]) - timedelta(days=30))
            ult = scalar(db, "SELECT MAX(fecha) FROM fact_pedidos WHERE pyme = ? AND fecha <= ?", (x["pyme"], x["baja"]))
            nps = scalar(db, "SELECT puntuacion FROM fact_encuestas WHERE pyme = ? AND fecha <= ? "
                             "ORDER BY fecha DESC, id DESC LIMIT 1", (x["pyme"], x["baja"]))
            tk = scalar(db, "SELECT COUNT(*) FROM fact_tickets WHERE pyme = ? AND fcr = 0 AND fecha <= ?",
                        (x["pyme"], x["baja"]))
            out["registros"].append({
                "id": x["pyme"], "pyme": x["nombre"], "canal": x["canal"], "rubro": x["rubro"], "baja": x["baja"],
                "motivo_baja": x["motivo_baja"] or "No registrado", "ultimo_pedido": (ult or "—")[:10],
                "sin_uso_30d": "Sí" if not ult or ult[:10] < antes else "No", "ultimo_nps": nps,
                "tickets_no_resueltos": tk})
        out["causas"] = _pareto([r["motivo_baja"] for r in out["registros"]])
        if out["desglose"] and bajas:
            top = max(out["desglose"], key=lambda r: r["bajas"])
            out["foco"] = top["canal"]
            out["foco_texto"] = f"{len(bajas)} bajas en el periodo; el canal con más bajas es {top['canal']} ({top['bajas']})."
        if out["causas"]:
            out["causa_principal"] = out["causas"][0]["causa"]
            out["accion"] = {
                "No logró usar el ERP (onboarding)": "Onboarding guiado en los primeros 30 días y alerta cuando un "
                                                     "cliente pase 14 días sin registrar pedidos.",
                "Precio alto frente al uso": "Ofrecer un plan de entrada o adicionales por uso a clientes con poca "
                                             "actividad antes de su renovación.",
                "Fallas de facturación electrónica": "Priorizar la corrección de facturación electrónica en el "
                                                     "backlog y avisar a los clientes afectados.",
                "Cerró o pausó su negocio": "Ofrecer pausa de suscripción en lugar de baja.",
            }.get(out["causa_principal"], "Registrar el motivo de cada baja en el CRM para poder diagnosticar.")

    elif indicador == "NPS":
        out.update(valor=k["nps"], meta=METAS["nps"], formato="pts", dimension="Último ticket del cliente",
                   responsable="Soporte / Producto")
        enc = rows(db, "SELECT e.*, p.nombre, p.canal_captacion AS canal FROM fact_encuestas e "
                       "JOIN dim_pyme p ON p.id = e.pyme WHERE e.fecha BETWEEN ? AND ?", (desde, hasta))
        for x in enc:  # tema del último ticket del cliente antes de responder la encuesta
            x["ultimo_ticket"] = scalar(db, "SELECT categoria FROM fact_tickets WHERE pyme = ? AND fecha <= ? "
                                            "ORDER BY fecha DESC, id DESC LIMIT 1", (x["pyme"], x["fecha"])) or "Sin ticket"
        for c in CATEGORIAS + ["Sin ticket"]:
            g = [x["puntuacion"] for x in enc if x["ultimo_ticket"] == c]
            out["desglose"].append({"ultimo_ticket": c, "encuestas": len(g), "detractores": sum(s <= 6 for s in g),
                                    "nps": (100 * (sum(s >= 9 for s in g) - sum(s <= 6 for s in g)) / len(g))
                                    if g else None})
        con = [d for d in out["desglose"] if d["nps"] is not None and d["encuestas"] >= 5]
        if con:
            peor = min(con, key=lambda r: r["nps"])
            out["foco"] = peor["ultimo_ticket"]
            out["foco_texto"] = (f"Clientes cuyo último ticket fue «{peor['ultimo_ticket']}»: NPS {peor['nps']:.0f} "
                                 f"({peor['detractores']} detractores en {peor['encuestas']} encuestas).")
        for x in [x for x in enc if x["puntuacion"] <= 6]:
            out["registros"].append({"id": x["pyme"], "pyme": x["nombre"], "canal": x["canal"], "fecha": x["fecha"],
                                     "puntuacion": x["puntuacion"], "ultimo_ticket": x["ultimo_ticket"]})
        out["causas"] = _pareto([r["ultimo_ticket"] for r in out["registros"]])
        if out["causas"]:
            out["causa_principal"] = out["causas"][0]["causa"]
            out["accion"] = (f"La mayoría de detractores tuvo un ticket de «{out['causa_principal']}»: llamarlos en 48 h "
                             "y llevar ese tema al primer lugar del backlog de producto.")

    elif indicador == "FCR (soporte)":
        out.update(valor=k["fcr"], meta=METAS["fcr"], formato="%", dimension="Categoría del ticket",
                   responsable="Soporte")
        tk = rows(db, "SELECT t.*, p.nombre FROM fact_tickets t JOIN dim_pyme p ON p.id = t.pyme "
                      "WHERE t.fecha BETWEEN ? AND ?", (desde, hasta))
        for c in CATEGORIAS:
            g = [x for x in tk if x["categoria"] == c]
            out["desglose"].append({"categoria": c, "tickets": len(g), "no_resueltos": sum(not x["fcr"] for x in g),
                                    "fcr_pct": _ratio(100 * sum(x["fcr"] for x in g), len(g)),
                                    "minutos_promedio": _ratio(sum(x["minutos"] for x in g), len(g))})
        con = [d for d in out["desglose"] if d["tickets"]]
        if con:
            peor = max(con, key=lambda r: (r["no_resueltos"], -r["fcr_pct"]))  # mayor impacto en volumen
            out["foco"] = peor["categoria"]
            out["foco_texto"] = (f"«{peor['categoria']}»: FCR {peor['fcr_pct']:.0f} % "
                                 f"({peor['no_resueltos']} de {peor['tickets']} tickets requirieron recontacto).")
        mal = [x for x in tk if not x["fcr"]]
        for x in mal:
            out["registros"].append({"ticket": x["id"], "pyme": x["nombre"], "fecha": x["fecha"],
                                     "categoria": x["categoria"], "minutos": x["minutos"]})
        out["causas"] = _pareto([x["categoria"] for x in mal])
        if out["causas"]:
            out["causa_principal"] = out["causas"][0]["causa"]
            out["accion"] = (f"Crear una guía paso a paso y un responsable de segundo nivel para «{out['causa_principal']}»; "
                             "medir el FCR de esa categoría la semana siguiente.")
    else:
        raise ValueError("Indicador no soportado para diagnóstico.")

    v, m = out["valor"], out["meta"]
    if v is not None:
        menor_mejor = indicador in ("CAC por canal", "Churn mensual")
        out["cumple"] = v <= m if menor_mejor else v >= m
    return out
