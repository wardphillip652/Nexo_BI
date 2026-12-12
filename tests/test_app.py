"""Prueba de humo de la interfaz: todas las páginas cargan sin excepciones."""
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


class TestApp(unittest.TestCase):
    def setUp(self):
        self.at = AppTest.from_file(APP, default_timeout=60)
        self.at.run()

    def assert_clean(self):
        self.assertFalse(self.at.exception, [x.value for x in self.at.exception])

    def go(self, page):
        self.at.sidebar.radio(key="page").set_value(page)
        self.at.run()
        self.assert_clean()

    def test_all_pages_render(self):
        self.assert_clean()
        for page in self.at.sidebar.radio(key="page").options:
            with self.subTest(page=page):
                self.go(page)

    def test_crm_etl_flow(self):
        self.go("CRM transaccional")
        self.at.text_input[0].input("Librería Demo")
        self.at.button[0].click()  # botón del formulario
        self.at.run()
        self.assert_clean()
        self.assertTrue(any("OLTP" in s.value for s in self.at.success))
        self.go("ETL y Data Warehouse")
        self.at.button[0].click()
        self.at.run()
        self.assert_clean()
        self.assertTrue(any("Carga completada" in s.value for s in self.at.success))

    def test_recommendations_page(self):
        self.go("Recomendaciones")
        self.assertTrue(any("Recomendación" in m.value for m in self.at.markdown))


if __name__ == "__main__":
    unittest.main()
