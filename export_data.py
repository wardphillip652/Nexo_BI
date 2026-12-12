"""Regenera el corte de datos sintéticos en data/ (CSV + manifest.json).

Uso:  python export_data.py
"""
import csv
import json
from pathlib import Path

import engine


def main() -> None:
    db = engine.make_db()
    root = Path(__file__).resolve().parent / "data"
    root.mkdir(exist_ok=True)
    names = [r["name"] for r in engine.rows(
        db, "SELECT name FROM sqlite_master WHERE type = 'table' AND (name LIKE 'oltp_%' OR name LIKE 'dim_%' "
            "OR name LIKE 'fact_%' OR name IN ('cambios', 'etl_log')) ORDER BY name")]
    counts = {}
    for table in names:
        cur = db.execute(f'SELECT * FROM "{table}"')
        data = cur.fetchall()
        counts[table] = len(data)
        with (root / f"{table}.csv").open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([c[0] for c in cur.description])
            writer.writerows(data)
    recs = engine.recomendaciones(db)
    with (root / "recomendaciones.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(recs[0]))
        writer.writeheader()
        writer.writerows(recs)
    manifest = {"datos": "sintéticos", "semilla": engine.SEMILLA, "fecha_corte": str(engine.today()),
                "registros": counts, "recomendaciones": len(recs)}
    (root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    db.close()
    print(f"Corte exportado en {root} ({len(names)} tablas, {len(recs)} recomendaciones).")


if __name__ == "__main__":
    main()
