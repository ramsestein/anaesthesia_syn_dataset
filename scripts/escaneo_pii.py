# -*- coding: utf-8 -*-
"""Escaneo de PII sobre los CASOS REALES extraídos (item 7).

El único análisis de privacidad con sentido aquí es comprobar que los pacientes
reales extraídos de los case reports no arrastran identificadores directos en texto
libre; los pacientes sintéticos se generan de estadísticos agregados y no necesitan
este escaneo. Se recorren todas las columnas de texto de las filas `real_extraido`
(incluido el texto libre de comorbilidades y el bolsón `variables_extra_json`) y se
buscan patrones de identificador directo.

El informe NO reproduce PII: solo cuenta coincidencias por detector y muestra
ejemplos con los fragmentos detectados ENMASCARADOS (sustituidos por su tipo).

Uso:
  .venv/Scripts/python.exe -I scripts/escaneo_pii.py --dataset dataset_permisivo \
      --out results/permisivo/privacidad
"""
import argparse
import json
import os
import re

import pyarrow.parquet as pq

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Campos de procedencia que son metadatos de PUBLICACIÓN (artículo/autoría), no PII
# del paciente; se excluyen del escaneo de texto.
EXCLUIR = {"source_pmid", "source_pmcid", "source_study_id", "source_country",
           "patient_id", "especie", "record_type", "source_design", "source_year"}

MESES = (r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|"
         r"ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic)")
DETECTORES = {
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", re.I),
    "url": re.compile(r"https?://\S+", re.I),
    "telefono": re.compile(r"(?<!\d)(?:\+\d{1,3}[ -]?)?(?:\(\d{2,4}\)[ -]?)?\d{3,4}[ -]\d{3,4}(?!\d)"),
    "fecha_completa": re.compile(
        r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b" + MESES + r"[a-z]*\.?\s+\d{1,2},?\s+\d{4}\b", re.I),
    "id_largo": re.compile(r"\b\d{6,}\b"),
    "nombre_con_titulo": re.compile(r"\b(?:Mr|Mrs|Ms|Dr|Prof)\.?\s+[A-Z][a-z]+\b"),
}
MAX_EJEMPLOS = 6


def _enmascarar(texto, start, end, tipo):
    """Ventana de ~30 car. alrededor, con TODO patrón detectado sustituido por su tipo."""
    a, b = max(0, start - 25), min(len(texto), end + 25)
    frag = texto[a:b]
    for t, rx in DETECTORES.items():
        frag = rx.sub(f"<{t.upper()}>", frag)
    return ("…" if a > 0 else "") + frag.strip() + ("…" if b < len(texto) else "")


def _textos(valor, campo):
    """Genera (campo, texto) de un valor: strings directos y strings dentro de JSON."""
    if valor is None:
        return
    if isinstance(valor, str):
        s = valor.strip()
        if not s:
            return
        # intentar parsear variables_extra_json / listas serializadas
        if campo.endswith("variables_extra_json") or (s[:1] in "[{" and s[-1:] in "]}"):
            try:
                yield from _walk(json.loads(s), campo)
                return
            except (json.JSONDecodeError, ValueError):
                pass
        yield campo, s


def _walk(obj, campo):
    if isinstance(obj, str):
        if obj.strip():
            yield campo, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _walk(v, f"{campo}.{k}")
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk(v, campo)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(RAIZ, "dataset"))
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    ds = args.dataset if os.path.isabs(args.dataset) else os.path.join(RAIZ, args.dataset)
    parquet = os.path.join(ds, "pacientes.parquet")
    out = args.out or os.path.join(RAIZ, "results",
                                   os.path.basename(ds).replace("dataset_", "") or "full",
                                   "privacidad")
    os.makedirs(out, exist_ok=True)

    sch = pq.ParquetFile(parquet).schema_arrow
    str_cols = [sch.field(i).name for i in range(len(sch.names))
                if str(sch.field(i).type) == "string" and sch.field(i).name not in EXCLUIR]
    cols = ["record_type", "demografia.edad_anios"] + str_cols
    print(f"Columnas de texto escaneadas: {len(str_cols)}", flush=True)

    pf = pq.ParquetFile(parquet)
    conteo = {t: 0 for t in DETECTORES}
    campos_hit = {t: {} for t in DETECTORES}       # tipo -> {campo: n}
    ejemplos = {t: [] for t in DETECTORES}
    n_real = 0; n_chars = 0; edad_ge90 = 0
    for b in pf.iter_batches(batch_size=50000, columns=cols):
        d = b.to_pydict()
        for i in range(len(d["record_type"])):
            if d["record_type"][i] != "real_extraido":
                continue
            n_real += 1
            e = d["demografia.edad_anios"][i]
            if e is not None and e >= 90:
                edad_ge90 += 1
            for c in str_cols:
                for campo, texto in _textos(d[c][i], c):
                    n_chars += len(texto)
                    for t, rx in DETECTORES.items():
                        for m in rx.finditer(texto):
                            conteo[t] += 1
                            campos_hit[t][campo] = campos_hit[t].get(campo, 0) + 1
                            if len(ejemplos[t]) < MAX_EJEMPLOS:
                                ejemplos[t].append({"campo": campo,
                                                    "fragmento_enmascarado": _enmascarar(texto, m.start(), m.end(), t)})
    res = {
        "base": os.path.basename(ds), "n_reales_escaneados": n_real,
        "n_caracteres_texto": n_chars, "edad_ge_90": edad_ge90,
        "detectores": {t: {"coincidencias": conteo[t],
                           "campos": dict(sorted(campos_hit[t].items(), key=lambda x: -x[1])),
                           "ejemplos_enmascarados": ejemplos[t]}
                       for t in DETECTORES},
    }
    with open(os.path.join(out, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)

    L = [f"# Escaneo de PII — casos reales extraídos ({res['base']})\n",
         f"Se escanean **{n_real:,}** pacientes reales (`real_extraido`) y {n_chars:,} caracteres "
         f"de texto en {len(str_cols)} columnas de texto, incluido el bolsón "
         "`variables_extra_json`. Los sintéticos no se escanean (se generan de agregados).\n".replace(",", "."),
         "Los identificadores de artículo/autoría (PMID, PMCID, país) son metadatos de publicación, "
         "no PII del paciente, y se excluyen del escaneo.\n",
         "| Detector | Coincidencias | Campos afectados |\n|---|---:|---|"]
    for t in DETECTORES:
        campos = ", ".join(f"`{c}` ({n})" for c, n in list(res["detectores"][t]["campos"].items())[:4])
        L.append(f"| {t} | {conteo[t]:,} | {campos or '—'} |".replace(",", "."))
    L.append(f"\nPacientes con edad ≥90 (cuasi-identificador): **{edad_ge90:,}**".replace(",", ".") +
             f" ({edad_ge90/max(n_real,1)*100:.1f}% de los reales).\n")
    hay = any(conteo[t] for t in ("email", "url", "telefono", "nombre_con_titulo"))
    L.append("## Lectura\n")
    if not hay:
        L.append("No se detectan **identificadores directos** (email, URL, teléfono, nombre con "
                 "título) en el texto de los casos reales. ")
    else:
        L.append("**Atención**: se detectan posibles identificadores directos; revisar los campos "
                 "indicados antes de publicar. ")
    L.append("Las coincidencias de `fecha_completa` e `id_largo` son en su mayoría dosis, cifras "
             "de laboratorio, años o números de referencia bibliográfica, no identificadores de "
             "paciente; se listan ejemplos enmascarados en `metrics.json` para revisión manual. La "
             "extracción por LLM volcó el texto a un esquema estructurado, de modo que el único "
             "texto libre residual es clínico (p. ej. `estado_clinico.comorbilidades_texto_libre`).\n")
    with open(os.path.join(out, "INFORME.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("Conteos:", {t: conteo[t] for t in DETECTORES}, "edad>=90:", edad_ge90, flush=True)
    print("->", out, flush=True)


if __name__ == "__main__":
    main()
