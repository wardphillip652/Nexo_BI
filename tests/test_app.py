"""Prueba de humo de la interfaz: todas las páginas cargan sin excepciones y el flujo CRM → ETL funciona."""
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")
PAGINAS = ["resumen", "tablero", "recomendaciones", "diagnostico", "crm", "etl", "modelo", "erp", "bi_pyme"]


class TestApp(unittest.TestCase):
    def setUp(self):
        self.at = AppTest.from_file(APP, default_timeout=90)
        self.at.run()

    def assert_clean(self):
        self.assertFalse(self.at.exception, [x.value for x in self.at.exception])

    def go(self, page):
        self.at.session_state["page"] = page
        self.at.run()
        self.assert_clean()

    def test_all_pages_render(self):
        self.assert_clean()
        for page in PAGINAS:
            with self.subTest(page=page):
                self.go(page)

    def test_all_months_and_diagnostics(self):
        import engine as e
        for mes in [e.month(i) for i in range(-6, 1)]:
            self.at.session_state["mes"] = mes
            for page in ("resumen", "tablero", "recomendaciones"):
                with self.subTest(mes=mes, page=page):
                    self.go(page)
        for ind in e.DIAGNOSTICOS:
            for alc in ("6 meses", "Solo el mes"):
                with self.subTest(ind=ind, alc=alc):
                    self.at.session_state["diag_ind"] = ind
                    self.at.session_state["diag_alc"] = alc
                    self.go("diagnostico")

    def test_crm_etl_flow(self):
        self.go("crm")
        self.at.text_input(key="lead_nombre").input("Librería Demo")
        next(b for b in self.at.button if b.label == "Registrar prospecto").click()
        self.at.run()
        self.assert_clean()
        self.assertGreater(len(self.at.toast), 0)
        self.go("etl")
        next(b for b in self.at.button if b.label == "Ejecutar carga incremental").click()
        self.at.run()
        self.assert_clean()
        self.assertTrue(any("Carga completada" in t.value for t in self.at.toast))


if __name__ == "__main__":
    unittest.main()
