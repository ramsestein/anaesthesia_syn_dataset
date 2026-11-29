# -*- coding: utf-8 -*-
"""Finaliza una base en INGLÉS (docs + metadatos). No toca el parquet ni el esquema.

Para la base indicada:
  - README.md en inglés (desde cobertura_norm.json + esquema del parquet).
  - coverage.json (claves en inglés) a partir de cobertura_norm.json; elimina este.
  - tablas/tables_manifest.json (claves en inglés) desde manifiesto_tablas.json; lo elimina.
Los nombres de columnas/tablas y los valores de datos se mantienen (opción A).

Uso:
  .venv/Scripts/python.exe -I scripts/finalizar_base_en.py --dataset dataset_permisivo
"""
import argparse
import json
import os

import pyarrow.parquet as pq

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIPO_EN = {"bool": "boolean", "double": "numeric", "int64": "integer", "string": "text"}
META = ["patient_id", "record_type", "source_design", "source_country", "source_pmid",
        "source_pmcid", "source_study_id", "source_year", "especie", "variables_extra_json"]
SECC = [("demografia", "Demographics"), ("cirugia", "Surgery"),
        ("estado_clinico", "Clinical status"), ("anestesia", "Anaesthesia"),
        ("intra_postop", "Intra/postoperative")]
GLOSARIO = [("demografia", "demographics"), ("cirugia", "surgery"),
            ("estado_clinico", "clinical status"), ("anestesia", "anaesthesia"),
            ("intra_postop", "intra/postoperative"),
            ("extra.*", "comorbidities, drugs, procedures and outcomes"),
            ("variables_extra_json", "full original per-patient bag (JSON)")]


def mil(n):
    return f"{n:,}"


def pct(x):
    return f"{x*100:.2f}%"


def readme_en(ds, cob, tipos):
    n = cob["n_total"]
    nr, ns = cob["n_real_extraido"], cob["n_sintetico"]
    dis = cob.get("por_source_design", {})
    cov = cob["cobertura"]
    core = [c for c in cov if not c.startswith("extra.")]
    extra = [c for c in cov if c.startswith("extra.")]

    def row(c):
        t = TIPO_EN.get(tipos.get(c, ""), tipos.get(c, "?"))
        return f"| `{c}` | {t} | {pct(cov[c])} | {mil(round(cov[c]*n))} |"

    L = ["# Synthetic anaesthesia patient dataset",
         "",
         f"**{mil(n)} patients** · **{len(tipos)} columns** · **Parquet** (`pacientes.parquet`).",
         ""]
    if cob.get("licencia"):
        L += [f"License: **{cob['licencia']}** (see `LICENSE`). Integrity: `SHA256SUMS.txt`.", ""]
    L += ["Surgical/anaesthesia patients built from open-access clinical literature "
          "(case reports, cohorts and case-control studies) and expanded by Gaussian-copula "
          "synthesis. Each row is one operation/patient.",
          "",
          "> **Identifiers are in Spanish** (column names and categorical values were kept as "
          "produced). Section prefixes: " +
          "; ".join(f"`{k}` = {v}" for k, v in GLOSARIO) + ".",
          "",
          "## Composition",
          "",
          "| Origin (`source_design`) | Type | Patients | % |",
          "|---|---|---:|---:|"]
    for d, tipo in [("cohortes", "synthetic"), ("casos_control", "synthetic"),
                    ("casos_clinicos", "**real (extracted)**")]:
        c = dis.get(d, 0)
        if c:
            L.append(f"| `{d}` | {tipo} | {mil(c)} | {pct(c/n)} |")
    L += [f"| **Total** | | **{mil(n)}** | 100% |",
          "",
          f"- Real, extracted from case reports (`record_type = real_extraido`): **{mil(nr)}**.",
          f"- Synthetic (`record_type = sintetico`): **{mil(ns)}**.",
          "",
          "## Column structure",
          "",
          f"{len(tipos)} columns = {len(META)} metadata/provenance + "
          f"{len(core)} core + {len(extra)} normalized clinical (`extra.*`) + "
          "`variables_extra_json` (full original bag).",
          "",
          "- Provenance per patient: `source_pmcid` links each patient to its source article; "
          "authors and license per article are in `license_audit.jsonl`.",
          "",
          "## Coverage",
          "",
          f"A variable becomes its own column when present in more than "
          f"**{cob['umbral']*100:.1f}%** of patients; everything else stays inside "
          "`variables_extra_json`. Core columns are always kept. Full machine-readable "
          "coverage in `coverage.json`.",
          ""]
    for pref, tit in SECC:
        cs = [c for c in core if c.split(".")[0] == pref]
        if not cs:
            continue
        L += [f"### {tit}", "", "| Column | Type | Coverage | Records |", "|---|---|---:|---:|"]
        L += [row(c) for c in sorted(cs, key=lambda x: -cov[x])]
        L.append("")
    L += ["## Normalized clinical columns `extra.*` (coverage)", "",
          f"{len(extra)} canonical concepts, ordered by coverage.", "",
          "| Column | Type | Coverage | Records |", "|---|---|---:|---:|"]
    L += [row(c) for c in extra]
    L += ["",
          "## Validation",
          "",
          "Validated by transfer learning (train-on-synthetic, test-on-real) against INSPIRE "
          "and against a combined surgical cohort (MIMIC-IV + eICU): a model trained only on "
          "the synthetic data retains ~90% of the within-real ceiling. See the project "
          "repository (`results/`).",
          "",
          "## Files",
          "",
          "`pacientes.parquet` (data) · `tablas/` (thematic tables joined by `pid`) · "
          "`coverage.json` · `license_audit.jsonl` (per-article provenance/authors/license) · "
          "`LICENSE` · `SHA256SUMS.txt`.",
          "",
          "## Usage",
          "",
          "```python",
          "import pyarrow.parquet as pq",
          "pf = pq.ParquetFile('pacientes.parquet')",
          "for batch in pf.iter_batches(batch_size=200_000,",
          "                             columns=['estado_clinico.asa', 'extra.diabetes_mellitus']):",
          "    df = batch.to_pandas()",
          "    ...",
          "```",
          ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    args = ap.parse_args()
    ds = args.dataset if os.path.isabs(args.dataset) else os.path.join(RAIZ, args.dataset)

    cob = json.load(open(os.path.join(ds, "cobertura_norm.json"), encoding="utf-8"))
    sch = pq.ParquetFile(os.path.join(ds, "pacientes.parquet")).schema_arrow
    tipos = {sch.field(i).name: str(sch.field(i).type) for i in range(len(sch.names))}

    # README en inglés
    with open(os.path.join(ds, "README.md"), "w", encoding="utf-8") as f:
        f.write(readme_en(ds, cob, tipos))

    # coverage.json (claves en inglés)
    cov_en = {
        "license": cob.get("licencia"),
        "n_total": cob["n_total"],
        "n_real_extracted": cob["n_real_extraido"],
        "n_synthetic": cob["n_sintetico"],
        "by_source_design": cob.get("por_source_design", {}),
        "threshold": cob["umbral"],
        "normalized": cob.get("normalizado", True),
        "coverage": cob["cobertura"],
    }
    with open(os.path.join(ds, "coverage.json"), "w", encoding="utf-8") as f:
        json.dump(cov_en, f, ensure_ascii=False, indent=2)
    if os.path.exists(os.path.join(ds, "cobertura_norm.json")):
        os.remove(os.path.join(ds, "cobertura_norm.json"))

    # tables manifest (claves en inglés)
    tm_ruta = os.path.join(ds, "tablas", "manifiesto_tablas.json")
    if os.path.exists(tm_ruta):
        tm = json.load(open(tm_ruta, encoding="utf-8"))
        tm_en = {
            "join_key": tm.get("clave_union"),
            "note": tm.get("nota"),
            "n_rows": tm.get("n_filas"),
            "source": tm.get("fuente"),
            "tables": {t: {"file": v.get("fichero"), "columns": v.get("columnas")}
                       for t, v in tm.get("tablas", {}).items()},
        }
        with open(os.path.join(ds, "tablas", "tables_manifest.json"), "w", encoding="utf-8") as f:
            json.dump(tm_en, f, ensure_ascii=False, indent=2)
        os.remove(tm_ruta)

    print(f"{os.path.basename(ds)}: README.md (EN), coverage.json, tablas/tables_manifest.json "
          "escritos; metadatos en español eliminados.")


if __name__ == "__main__":
    main()
