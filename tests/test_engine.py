"""Pruebas del motor: carga, candado, ETL idempotente, CRM, KPIs y recomendaciones."""
import unittest
from datetime import date

import engine as e


class TestPrototype(unittest.TestCase):
    def setUp(self):
        self.db = e.make_db()

    def tearDown(self):
        self.db.close()

    def n(self, table):
        return e.scalar(self.db, f"SELECT COUNT(*) FROM {table}")

    def test_initial_load(self):
        self.assertGreater(self.n("oltp_pyme"), 200)
        self.assertEqual(self.n("oltp_pyme"), self.n("fact_crm"))
        self.assertEqual(self.n("oltp_pedido"), self.n("fact_pedidos"))
        self.assertEqual(e.pending(self.db), 0)
        self.assertEqual(e.scalar(self.db, "SELECT SUM(despacho_sin_pago) FROM fact_pedidos"), 0)

    def test_erp_etl(self):
        before = self.n("fact_pedidos")
        oid = e.create_order(self.db, 1, 1, 2, e.CHANNELS[0], e.ZONES[0])
        self.assertEqual(self.n("fact_pedidos"), before)  # el BI no cambia antes del ETL
        with self.assertRaisesRegex(ValueError, "Candado"):
            e.order_action(self.db, 1, oid, "Despachar")
        with self.assertRaises(ValueError):
            e.order_action(self.db, 2, oid, "Pagar")  # aislamiento por PYME
        for step in ("Pagar", "Despachar", "Entregar"):
            e.order_action(self.db, 1, oid, step)
        self.assertEqual(e.pending(self.db), 4)
        self.assertEqual(e.etl(self.db)["pedidos"], 1)
        self.assertEqual(self.n("fact_pedidos"), before + 1)
        r = e.rows(self.db, "SELECT * FROM fact_pedidos WHERE id = ?", (oid,))[0]
        self.assertEqual((r["monto"], r["cobrado"], r["despacho_sin_pago"], r["entregado"]), (13, 13, 0, 1))
        events = self.n("fact_eventos")
        self.assertEqual(e.etl(self.db)["eventos"], 0)  # idempotente
        self.assertEqual(self.n("fact_eventos"), events)
        self.assertEqual(self.n("fact_pedidos"), before + 1)

    def test_crm(self):
        base = self.n("fact_crm")
        pid = e.lead(self.db, "Librería de prueba", e.ACQ[0], e.ZONES[0])
        self.assertEqual(self.n("fact_crm"), base)
        with self.assertRaises(ValueError):
            e.crm_action(self.db, pid, "Convertir a pago")
        for step in ("Iniciar prueba", "Activar", "Convertir a pago"):
            e.crm_action(self.db, pid, step)
        e.etl(self.db)
        self.assertEqual(self.n("fact_crm"), base + 1)
        self.assertEqual(e.scalar(self.db, "SELECT ingreso FROM fact_finanzas WHERE pyme = ?", (pid,)), 49)
        e.crm_action(self.db, pid, "Cancelar suscripción")
        e.etl(self.db)
        self.assertIsNotNone(e.scalar(self.db, "SELECT baja FROM fact_crm WHERE pyme = ?", (pid,)))
        self.assertEqual(e.scalar(self.db, "SELECT ingreso FROM fact_finanzas WHERE pyme = ?", (pid,)), 49)

    def test_stock(self):
        with self.assertRaises(ValueError):
            e.create_order(self.db, 1, 1, 101, e.CHANNELS[0], e.ZONES[0])
        for _ in range(2):
            e.create_order(self.db, 1, 1, 100, e.CHANNELS[0], e.ZONES[0])
        with self.assertRaisesRegex(ValueError, "Stock"):
            e.create_order(self.db, 1, 1, 1, e.CHANNELS[0], e.ZONES[0])

    def test_kpis_match_finance_facts(self):
        k = e.kpis(self.db)
        self.assertEqual(k["ingreso"], e.scalar(self.db, "SELECT SUM(ingreso) FROM fact_finanzas WHERE mes = ?",
                                                (e.month(),)))
        self.assertEqual(k["margen"], e.scalar(self.db, "SELECT SUM(ingreso - costo) FROM fact_finanzas WHERE mes = ?",
                                               (e.month(),)))

    def test_recommendations(self):
        recs = e.recomendaciones(self.db)
        self.assertTrue(recs)
        for r in recs:
            self.assertIn(r["prioridad"], e.PRIORIDADES)
            self.assertTrue(r["recomendacion"] and r["responsable"] and r["hallazgo"])
        order = [e.PRIORIDADES.index(r["prioridad"]) for r in recs]
        self.assertEqual(order, sorted(order))  # ordenadas por prioridad
        self.assertTrue(any(r["indicador"] == "Punto de equilibrio" for r in recs))

    def test_recommendations_react_to_etl(self):
        """Un despacho sin pago en el DW genera una alerta de prioridad alta."""
        self.db.execute("UPDATE fact_pedidos SET despacho_sin_pago = 1 WHERE id = 1")
        rec = [r for r in e.recomendaciones(self.db) if r["indicador"] == "Despachos sin pago"][0]
        self.assertEqual(rec["prioridad"], "Alta")

    def test_risk_accounts(self):
        risk = e.cuentas_en_riesgo(self.db)
        self.assertTrue(all(r["puntaje"] > 0 and r["accion"] for r in risk))
        self.assertEqual([r["puntaje"] for r in risk], sorted((r["puntaje"] for r in risk), reverse=True))

    def test_month_boundaries(self):
        """El generador funciona en fechas límite (inicio de mes, fin de año, bisiesto)."""
        for ref in (date(2026, 3, 1), date(2026, 12, 31), date(2028, 2, 29)):
            db = e.make_db(ref)
            try:
                self.assertEqual(e.pending(db), 0)
                e.recomendaciones(db, ref=ref)
            finally:
                db.close()


    def test_diagnostico_drilldown(self):
        for ind in e.DIAGNOSTICOS:
            d = e.diagnostico(self.db, ind, historico=True)
            self.assertTrue(d["desglose"], ind)
            if d["causas"]:
                self.assertEqual(d["causas"][-1]["pct_acumulado"], 100.0)
                self.assertTrue(d["accion"], ind)
        fcr = e.diagnostico(self.db, "FCR (soporte)", historico=True)
        self.assertEqual(fcr["causa_principal"], "Facturación electrónica")
        cac = e.diagnostico(self.db, "CAC por canal", historico=True)
        self.assertEqual(cac["foco"], "Instagram")
        with self.assertRaises(ValueError):
            e.diagnostico(self.db, "Inexistente")

    def test_captura_y_motivo_baja(self):
        pid = e.lead(self.db, "Librería UTM", "TikTok", e.ZONES[0])
        for step in ("Iniciar prueba", "Activar", "Convertir a pago"):
            e.crm_action(self.db, pid, step)
        e.crm_action(self.db, pid, "Cancelar suscripción", e.MOTIVOS_BAJA[1])
        e.etl(self.db)
        self.assertIn("utm_source=tiktok", e.scalar(self.db, "SELECT captura FROM dim_pyme WHERE id = ?", (pid,)))
        self.assertEqual(e.scalar(self.db, "SELECT motivo_baja FROM fact_crm WHERE pyme = ?", (pid,)),
                         e.MOTIVOS_BAJA[1])


if __name__ == "__main__":
    unittest.main()
