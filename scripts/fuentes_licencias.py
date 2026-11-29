# -*- coding: utf-8 -*-
"""Manifiesto de procedencia y licencias de los artículos que alimentan el dataset.

Para cada artículo que aportó pacientes:
  - reales (case reports): source_pmcid en salida/casos_extraidos_geo.jsonl
  - sintéticos (cohortes/casos-control): una ficha por artículo en salida/fichas/
extrae del XML JATS descargado: ids, título, autores y la LICENCIA concreta
(Creative Commons: BY / BY-SA / BY-NC / BY-NC-SA / BY-ND / BY-NC-ND / CC0 / otra),
y clasifica la redistribuibilidad (permisiva / no_comercial / sin_derivados / desconocida).

Salida:
  results/fuentes/manifiesto.jsonl      (un artículo por línea)
  results/fuentes/resumen_licencias.json (recuentos por categoría, rol y diseño)

Uso:
  .venv/Scripts/python.exe -I scripts/fuentes_licencias.py
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(RAIZ, "data")
SALIDA = os.path.join(RAIZ, "salida")
OUT = os.path.join(RAIZ, "results", "fuentes")
DISENOS = ["casos_clinicos", "casos_control", "cohortes"]

CC = re.compile(r"creativecommons\.org/(?:licenses|publicdomain)/([a-z0-9-]+)", re.I)
CAT = {  # código CC -> (etiqueta, redistribuibilidad)
    "by": ("CC-BY", "permisiva"), "by-sa": ("CC-BY-SA", "permisiva"),
    "zero": ("CC0", "permisiva"), "mark": ("PD", "permisiva"),
    "by-nc": ("CC-BY-NC", "no_comercial"), "by-nc-sa": ("CC-BY-NC-SA", "no_comercial"),
    "by-nd": ("CC-BY-ND", "sin_derivados"), "by-nc-nd": ("CC-BY-NC-ND", "sin_derivados"),
}


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def indice_xml():
    """pmcid -> (diseno, ruta_xml)."""
    idx = {}
    for d in DISENOS:
        carp = os.path.join(DATA, d, "texto_completo_xml")
        if not os.path.isdir(carp):
            continue
        for fn in os.listdir(carp):
            if fn.endswith(".xml"):
                idx[fn[:-4]] = (d, os.path.join(carp, fn))
    return idx


def meta_por_diseno():
    """pmcid -> {titulo, revista, anio, open_access} desde metadatos.jsonl."""
    m = {}
    for d in DISENOS:
        ruta = os.path.join(DATA, d, "metadatos.jsonl")
        if not os.path.exists(ruta):
            continue
        for ln in open(ruta, encoding="utf-8"):
            ln = ln.strip()
            if not ln:
                continue
            r = json.loads(ln)
            pid = r.get("pmcid")
            if pid:
                m[pid] = {"titulo": r.get("titulo"), "revista": r.get("revista"),
                          "anio": r.get("anio"), "open_access": r.get("open_access")}
    return m


def parse_front(ruta):
    """Devuelve (autores[list], licencia_url, license_type, copyright) del <article-meta>."""
    autores, lic_url, lic_type, copyr = [], None, None, None
    try:
        for _, el in ET.iterparse(ruta, events=("end",)):
            t = _local(el.tag)
            if t == "contrib":
                sur = giv = None
                for c in el.iter():
                    lt = _local(c.tag)
                    if lt == "surname":
                        sur = (c.text or "").strip()
                    elif lt == "given-names":
                        giv = (c.text or "").strip()
                if sur:
                    ini = "".join(w[0] for w in (giv or "").split() if w)
                    autores.append(f"{sur} {ini}".strip())
            elif t == "permissions":
                txt = " ".join((x or "") for x in el.itertext())
                hrefs = " ".join(v for c in el.iter() for k, v in c.attrib.items()
                                 if k.endswith("href"))
                mm = CC.search(txt + " " + hrefs)
                if mm:
                    lic_url = mm.group(0)
                for c in el.iter():
                    if _local(c.tag) == "license":
                        lic_type = c.attrib.get("license-type") or lic_type
                    if _local(c.tag) == "copyright-statement" and c.text:
                        copyr = c.text.strip()[:200]
            elif t == "article-meta":
                break   # ya pasamos autores y permisos; no leer el <body>
    except ET.ParseError:
        pass
    return autores, lic_url, lic_type, copyr


def categoria(lic_url, lic_type):
    if lic_url:
        m = CC.search(lic_url)
        if m:
            code = m.group(1).lower()
            if code in CAT:
                return CAT[code]
            if "nd" in code and "nc" in code:
                return ("CC-" + code.upper(), "sin_derivados")
            if "nd" in code:
                return ("CC-" + code.upper(), "sin_derivados")
            if "nc" in code:
                return ("CC-" + code.upper(), "no_comercial")
            return ("CC-" + code.upper(), "permisiva")
    return (lic_type or "desconocida", "desconocida")


def main():
    os.makedirs(OUT, exist_ok=True)
    print("Indexando XML...", flush=True)
    idx = indice_xml()
    print(f"  {len(idx):,} XML indexados", flush=True)
    meta = meta_por_diseno()

    # contribuyentes
    real_cnt = Counter()
    for ln in open(os.path.join(SALIDA, "casos_extraidos_geo.jsonl"), encoding="utf-8"):
        ln = ln.strip()
        if ln:
            pid = json.loads(ln).get("procedencia", {}).get("source_pmcid")
            if pid:
                real_cnt[pid] += 1
    synth = {fn[:-5] for fn in os.listdir(os.path.join(SALIDA, "fichas"))
             if fn.endswith(".json")} if os.path.isdir(os.path.join(SALIDA, "fichas")) else set()
    contribs = set(real_cnt) | synth
    print(f"  reales={len(real_cnt):,} art., sintéticos(fichas)={len(synth):,}, "
          f"unión={len(contribs):,}", flush=True)

    res = defaultdict(lambda: Counter())  # (ambito) -> Counter(categoria)
    redistrib = defaultdict(Counter)       # (ambito) -> Counter(redistribuibilidad)
    sin_xml = 0
    fman = open(os.path.join(OUT, "manifiesto.jsonl"), "w", encoding="utf-8")
    hechos = 0
    for pmcid in contribs:
        rol = []
        if pmcid in real_cnt:
            rol.append("real")
        if pmcid in synth:
            rol.append("sintetico")
        ent = idx.get(pmcid)
        if not ent:
            sin_xml += 1
            continue
        diseno, ruta = ent
        autores, lic_url, lic_type, copyr = parse_front(ruta)
        etiqueta, redis = categoria(lic_url, lic_type)
        md = meta.get(pmcid, {})
        fman.write(json.dumps({
            "pmcid": pmcid, "diseno": diseno, "rol": rol,
            "n_pacientes_reales": real_cnt.get(pmcid, 0),
            "titulo": md.get("titulo"), "revista": md.get("revista"), "anio": md.get("anio"),
            "autores": autores, "licencia": etiqueta, "licencia_url": lic_url,
            "redistribuibilidad": redis, "copyright": copyr,
        }, ensure_ascii=False) + "\n")
        for amb in ["TOTAL", diseno] + [f"rol:{r}" for r in rol]:
            res[amb][etiqueta] += 1
            redistrib[amb][redis] += 1
        hechos += 1
        if hechos % 20000 == 0:
            print(f"  {hechos:,} artículos procesados...", flush=True)
    fman.close()

    resumen = {
        "n_articulos": hechos, "sin_xml": sin_xml,
        "licencias": {a: dict(c.most_common()) for a, c in res.items()},
        "redistribuibilidad": {a: dict(c.most_common()) for a, c in redistrib.items()},
    }
    with open(os.path.join(OUT, "resumen_licencias.json"), "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2)

    print(f"\nArtículos con XML: {hechos:,} (sin XML: {sin_xml})")
    print("\nLicencias (TOTAL):")
    for k, v in res["TOTAL"].most_common():
        print(f"  {v:7,}  {k}")
    print("\nRedistribuibilidad (TOTAL):")
    for k, v in redistrib["TOTAL"].most_common():
        print(f"  {v:7,}  {k}")
    print("\nRedistribuibilidad por rol:")
    for r in ("rol:real", "rol:sintetico"):
        print(f"  {r}: {dict(redistrib[r].most_common())}")
    print(f"\n-> {OUT}")


if __name__ == "__main__":
    main()
