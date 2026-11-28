#!/usr/bin/env python3
"""
Descarga masiva (prioridad: recall) de literatura de anestesia desde PubMed / PMC,
separada por diseño de estudio: casos clínicos, cohortes y casos-control.

Solo usa la biblioteca estándar de Python (3.8+). No hace scraping de editoriales:
- Metadatos + resumen de TODOS los PMID (PubMed efetch).
- Texto completo JATS-XML SOLO de los artículos del PMC Open Access subset.
  El resto queda listado en sin_texto_completo.csv para una eventual minería
  con acceso institucional (art. 67 RDL 24/2021), que se haría aparte.

Uso:
  python descargar_anestesia.py --solo-contar              # 1) ver cuántos hay
  python descargar_anestesia.py                            # 2) descargar (pregunta antes)
  python descargar_anestesia.py --nivel nucleo --si        # sin preguntar, solo núcleo
  python descargar_anestesia.py --tipos casos_clinicos --sin-texto-completo

Recomendado: API key gratuita de NCBI (10 peticiones/s en vez de 3):
  set NCBI_API_KEY=tu_clave        (Windows)
  export NCBI_API_KEY=tu_clave     (Linux/Mac)
Y tu email:  --email tu@correo   (NCBI lo pide para contactar si hay problemas)

Se puede interrumpir y relanzar: retoma donde lo dejó.
"""

import argparse
import calendar
import csv
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
TOOL = "dataset_syn_anestesia"

# ---------------------------------------------------------------------------
# 1. CONCEPTO "ANESTESIA"
# ---------------------------------------------------------------------------
# Núcleo: términos específicos de anestesia (alta precisión relativa).
ANEST_MESH_NUCLEO = [
    '"Anesthesia and Analgesia"[mh]',        # explota: todas las anestesias + analgesia
    '"Anesthesiology"[mh]',
    '"Anesthetics"[mh]',                     # explota: generales, locales, inhalados, IV
    '"Anesthesia Department, Hospital"[mh]',
    '"Anesthetists"[mh]',
    '"Nurse Anesthetists"[mh]',
    '"Nerve Block"[mh]',
    '"Airway Management"[mh]',               # incluye intubación
    '"Intubation, Intratracheal"[mh]',
    '"Laryngeal Masks"[mh]',
    '"Neuromuscular Blockade"[mh]',
    '"Neuromuscular Blocking Agents"[mh]',
    '"Malignant Hyperthermia"[mh]',
    '"Anesthesia Recovery Period"[mh]',
    '"Delayed Emergence from Anesthesia"[mh]',
    '"Emergence Delirium"[mh]',
    '"Intraoperative Awareness"[mh]',
    '"Postoperative Nausea and Vomiting"[mh]',
    '"Monitoring, Intraoperative"[mh]',
    '"Conscious Sedation"[mh]',
    '"Deep Sedation"[mh]',
]
ANEST_TIAB_NUCLEO = [
    "anesth*[tiab]", "anaesth*[tiab]",
    '"nerve block"[tiab]', '"nerve blocks"[tiab]', '"nerve blockade"[tiab]',
    '"plexus block"[tiab]', '"plane block"[tiab]', '"regional block"[tiab]',
    "epidural*[tiab]", "neuraxial[tiab]", '"spinal block"[tiab]',
    '"caudal block"[tiab]',
    "intubat*[tiab]", "extubat*[tiab]", '"airway management"[tiab]',
    '"difficult airway"[tiab]', '"laryngeal mask"[tiab]', "videolaryngoscop*[tiab]",
    '"neuromuscular block"[tiab]', '"neuromuscular blockade"[tiab]',
    '"residual paralysis"[tiab]', '"residual neuromuscular"[tiab]',
    '"malignant hyperthermia"[tiab]', '"emergence delirium"[tiab]',
    '"emergence agitation"[tiab]', '"postoperative nausea"[tiab]', "PONV[tiab]",
    '"intraoperative awareness"[tiab]', '"awareness with recall"[tiab]',
    "propofol[tiab]", "sevoflurane[tiab]", "desflurane[tiab]", "isoflurane[tiab]",
    '"nitrous oxide"[tiab]', "ketamine[tiab]", "etomidate[tiab]", "thiopental[tiab]",
    "dexmedetomidine[tiab]", "remifentanil[tiab]", "sufentanil[tiab]",
    "alfentanil[tiab]", "rocuronium[tiab]", "vecuronium[tiab]", "cisatracurium[tiab]",
    "atracurium[tiab]", "succinylcholine[tiab]", "suxamethonium[tiab]",
    "sugammadex[tiab]", "bupivacaine[tiab]", "levobupivacaine[tiab]",
    "ropivacaine[tiab]", "lidocaine[tiab]", "lignocaine[tiab]", "mepivacaine[tiab]",
    "chloroprocaine[tiab]", "dantrolene[tiab]",
]
# Ampliado: añade lo perioperatorio. Mucho más volumen y ruido quirúrgico.
ANEST_MESH_AMPLIADO = [
    '"Perioperative Care"[mh]',
    '"Intraoperative Complications"[mh]',
    '"Intraoperative Care"[mh]',
    '"Laryngoscopy"[mh]',
    '"Hypnotics and Sedatives"[mh]',
    '"Neuromuscular Nondepolarizing Agents"[mh]',
    '"Cholinesterase Inhibitors"[mh] AND (reversal[tiab] OR neuromuscular[tiab])',
]
ANEST_TIAB_AMPLIADO = [
    "perioperative[tiab]", "intraoperative[tiab]", "intra-operative[tiab]",
    "peri-operative[tiab]", "sedation[tiab]", "laryngoscop*[tiab]",
    "neostigmine[tiab]", '"post-anesthesia care"[tiab]', "PACU[tiab]",
    '"recovery room"[tiab]', "intrathecal[tiab]",
]

# ---------------------------------------------------------------------------
# 2. FILTROS DE DISEÑO DE ESTUDIO (orientados a recall)
# ---------------------------------------------------------------------------
DISENOS = {
    "casos_clinicos": [
        '"Case Reports"[pt]',
        '"case report"[tiab]', '"case reports"[tiab]', '"case presentation"[tiab]',
        '"case series"[tiab]', '"we report a"[tiab]', '"we present a"[tiab]',
        '"we describe a"[tiab]', '"we report the case"[tiab]',
        '"year-old"[tiab] AND case[ti]',
    ],
    "casos_control": [
        '"Case-Control Studies"[mh:noexp]',   # noexp: el árbol incluye Retrospective Studies
        '"Matched-Pair Analysis"[mh]',
        '"case-control"[tiab]', '"case control"[tiab]', '"nested case"[tiab]',
        '"matched controls"[tiab]', '"matched control"[tiab]',
        '"control subjects"[tiab] AND matched[tiab]',
    ],
    "cohortes": [
        '"Cohort Studies"[mh]',               # explota: longitudinal, prospectivo, retrospectivo, follow-up
        '"Observational Study"[pt]',
        '"Registries"[mh]',
        "cohort*[tiab]", "retrospective*[tiab]", "prospective*[tiab]",
        "registry[tiab]", "registries[tiab]", '"longitudinal study"[tiab]',
        '"follow-up study"[tiab]', '"database study"[tiab]', "propensity[tiab]",
        '"observational study"[tiab]', '"National Surgical Quality Improvement"[tiab]',
        "NSQIP[tiab]", '"Multicenter Perioperative Outcomes Group"[tiab]', "MPOG[tiab]",
    ],
}
# Exclusiones por diseño (sin perder recall en lo que interesa)
EXCLUSIONES_DISENO = {
    "casos_clinicos": "",
    "casos_control": "",
    # Los ensayos aleatorizados mencionan 'prospective': se excluyen de cohortes.
    "cohortes": ' NOT ("Randomized Controlled Trial"[pt] OR "Case Reports"[pt])',
}
EXCLUSION_GLOBAL = (
    ' NOT ("Animals"[mh] NOT "Humans"[mh])'          # solo animales
    ' NOT ("Review"[pt] OR "Systematic Review"[pt] OR "Meta-Analysis"[pt]'
    ' OR "Editorial"[pt] OR "Comment"[pt] OR "Letter"[pt] NOT "Case Reports"[pt])'
)
FILTRO_OA = ' AND "pubmed pmc open access"[filter]'

# Prioridad si un artículo cae en varios diseños: se guarda en UNA carpeta
# (la primera de esta lista) y en manifiesto.csv quedan todas sus etiquetas.
PRIORIDAD = ["casos_clinicos", "casos_control", "cohortes"]


def bloque_anestesia(nivel):
    mesh = ANEST_MESH_NUCLEO + (ANEST_MESH_AMPLIADO if nivel == "ampliado" else [])
    tiab = ANEST_TIAB_NUCLEO + (ANEST_TIAB_AMPLIADO if nivel == "ampliado" else [])
    return "(" + " OR ".join("(" + t + ")" if " AND " in t else t for t in mesh + tiab) + ")"


def bloque_diseno(tipo):
    return "(" + " OR ".join("(" + t + ")" if " AND " in t else t for t in DISENOS[tipo]) + ")"


def construir_query(tipo, nivel):
    return (bloque_anestesia(nivel) + " AND " + bloque_diseno(tipo)
            + EXCLUSIONES_DISENO[tipo] + EXCLUSION_GLOBAL)


# ---------------------------------------------------------------------------
# 3. CLIENTE E-UTILITIES
# ---------------------------------------------------------------------------
class EUtils:
    def __init__(self, email, api_key):
        self.email = email
        self.api_key = api_key
        self.pausa = 0.11 if api_key else 0.35
        self._ultima = 0.0

    def _peticion(self, endpoint, params, intentos=8):
        params = dict(params, tool=TOOL)
        if self.email:
            params["email"] = self.email
        if self.api_key:
            params["api_key"] = self.api_key
        data = urllib.parse.urlencode(params).encode()
        for i in range(intentos):
            espera = self.pausa - (time.time() - self._ultima)
            if espera > 0:
                time.sleep(espera)
            self._ultima = time.time()
            try:
                req = urllib.request.Request(EUTILS + endpoint, data=data)  # POST: queries largas
                with urllib.request.urlopen(req, timeout=120) as r:
                    return r.read()
            except (OSError, http.client.HTTPException) as e:  # incluye 502, DNS, cortes e IncompleteRead
                t = min(60, 2 ** i * 2)
                print(f"    aviso: {endpoint} falló ({e}); reintento en {t}s", file=sys.stderr)
                time.sleep(t)
        raise RuntimeError(f"{endpoint} falló tras {intentos} intentos")

    def contar(self, query, fecha_ini=None, fecha_fin=None):
        p = {"db": "pubmed", "term": query, "retmax": 0, "retmode": "json"}
        if fecha_ini:
            p.update(datetype="pdat", mindate=fecha_ini, maxdate=fecha_fin)
        return int(json.loads(self._peticion("esearch.fcgi", p))["esearchresult"]["count"])

    def pmids(self, query, fecha_ini, fecha_fin):
        p = {"db": "pubmed", "term": query, "retmax": 10000, "retmode": "json",
             "datetype": "pdat", "mindate": fecha_ini, "maxdate": fecha_fin}
        return json.loads(self._peticion("esearch.fcgi", p))["esearchresult"]["idlist"]

    def efetch(self, db, ids):
        return self._peticion("efetch.fcgi", {"db": db, "id": ",".join(ids), "retmode": "xml"})


def pmids_completos(eu, query, desde=1800, hasta=None):
    """ESearch devuelve como máximo 10.000 IDs: se trocea por año y, si hace falta, por mes/día."""
    hasta = hasta or datetime.now().year + 1
    todos = set()

    def rango(ini, fin):
        n = eu.contar(query, ini, fin)
        if n == 0:
            return
        if n < 9999:
            todos.update(eu.pmids(query, ini, fin))
            print(f"    {ini}..{fin}: {n:,}")
            return
        partes = ini.split("/")
        if ini != fin and len(partes) == 1:          # rango de años -> años sueltos
            for a in range(int(ini), int(fin) + 1):
                rango(str(a), str(a))
        elif len(partes) == 1:                       # año -> meses
            for m in range(1, 13):
                rango(f"{ini}/{m:02d}", f"{ini}/{m:02d}")
        elif len(partes) == 2:                       # mes -> días
            a, m = int(partes[0]), int(partes[1])
            for d in range(1, calendar.monthrange(a, m)[1] + 1):
                rango(f"{ini}/{d:02d}", f"{ini}/{d:02d}")
        else:
            print(f"    AVISO: {ini} tiene {n:,} (>9999) en un solo día; se toman 9999", file=sys.stderr)
            todos.update(eu.pmids(query, ini, fin))

    rango(str(desde), "1979")                        # bloque histórico
    for a in range(1980, hasta + 1):
        rango(str(a), str(a))
    # Registros sin fecha de publicación válida no caen en ningún rango: se avisa.
    total = eu.contar(query)
    if total > len(todos):
        print(f"    aviso: {total - len(todos):,} registros sin fecha pdat recuperable", file=sys.stderr)
    return todos


# ---------------------------------------------------------------------------
# 4. PARSEO DE PUBMED XML
# ---------------------------------------------------------------------------
def texto(el):
    return "".join(el.itertext()).strip() if el is not None else ""


def parsear_pubmed(xml_bytes):
    raiz = ET.fromstring(xml_bytes)
    for art in raiz.findall(".//PubmedArticle"):
        mc = art.find("MedlineCitation")
        a = mc.find("Article")
        ids = {i.get("IdType"): (i.text or "") for i in art.findall(".//PubmedData/ArticleIdList/ArticleId")}
        abstract = "\n".join(
            ((t.get("Label") + ": ") if t.get("Label") else "") + texto(t)
            for t in a.findall("Abstract/AbstractText"))
        anio = (mc.findtext("Article/Journal/JournalIssue/PubDate/Year")
                or (mc.findtext("Article/Journal/JournalIssue/PubDate/MedlineDate") or "")[:4])
        yield {
            "pmid": mc.findtext("PMID"),
            "pmcid": ids.get("pmc", ""),
            "doi": ids.get("doi", ""),
            "titulo": texto(a.find("ArticleTitle")),
            "resumen": abstract,
            "revista": a.findtext("Journal/Title") or "",
            "anio": anio,
            "idioma": [l.text for l in a.findall("Language")],
            "tipos_publicacion": [texto(p) for p in a.findall("PublicationTypeList/PublicationType")],
            "mesh": [
                texto(m.find("DescriptorName")) + ("*" if m.find("DescriptorName").get("MajorTopicYN") == "Y" else "")
                for m in mc.findall("MeshHeadingList/MeshHeading")],
            "palabras_clave": [texto(k) for k in mc.findall("KeywordList/Keyword")],
        }


# ---------------------------------------------------------------------------
# 5. FLUJO PRINCIPAL
# ---------------------------------------------------------------------------
def guardar_lista(ruta, ids):
    with open(ruta, "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(ids, key=int)))


def leer_lista(ruta):
    if not os.path.exists(ruta):
        return None
    with open(ruta, encoding="utf-8") as f:
        return {l.strip() for l in f if l.strip()}


def escribir_txt_busqueda(base, nivel, queries, conteos):
    ruta = os.path.join(base, "busqueda_palabras_clave_y_mesh.txt")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(f"Estrategia de búsqueda — generada {datetime.now():%Y-%m-%d %H:%M}\n")
        f.write(f"Base: PubMed (E-utilities). Nivel del concepto anestesia: {nivel}\n")
        f.write("Prioridad: recall. Sin límite de idioma ni de fecha.\n\n")
        f.write("== CONCEPTO ANESTESIA ==\nMeSH (núcleo):\n")
        f.writelines(f"  {m}\n" for m in ANEST_MESH_NUCLEO)
        f.write("Texto libre [tiab] (núcleo):\n")
        f.writelines(f"  {t}\n" for t in ANEST_TIAB_NUCLEO)
        if nivel == "ampliado":
            f.write("MeSH (ampliado, perioperatorio):\n")
            f.writelines(f"  {m}\n" for m in ANEST_MESH_AMPLIADO)
            f.write("Texto libre [tiab] (ampliado):\n")
            f.writelines(f"  {t}\n" for t in ANEST_TIAB_AMPLIADO)
        f.write("\n== DISEÑOS DE ESTUDIO ==\n")
        for tipo, terms in DISENOS.items():
            f.write(f"{tipo}:\n")
            f.writelines(f"  {t}\n" for t in terms)
            if EXCLUSIONES_DISENO[tipo]:
                f.write(f"  exclusión específica:{EXCLUSIONES_DISENO[tipo]}\n")
        f.write(f"\n== EXCLUSIÓN GLOBAL ==\n {EXCLUSION_GLOBAL.strip()}\n")
        f.write(f"\n== TEXTO COMPLETO ==\nSolo PMC Open Access subset:{FILTRO_OA}\n")
        f.write("\nNotas:\n"
                " - Case-Control Studies con [mh:noexp] porque su árbol MeSH incluye Retrospective Studies,\n"
                "   lo que mezclaría cohortes retrospectivas con casos-control.\n"
                " - Cohortes excluye RCT y Case Reports (muchos RCT dicen 'prospective').\n"
                f" - Un artículo en varios diseños va a una sola carpeta según la prioridad {PRIORIDAD};\n"
                "   manifiesto.csv conserva todas sus etiquetas.\n")
        f.write("\n== QUERIES EXACTAS Y CONTEOS ==\n")
        for tipo, q in queries.items():
            f.write(f"\n[{tipo}] total={conteos.get(tipo, {}).get('total', '?')} "
                    f"open_access={conteos.get(tipo, {}).get('oa', '?')}\n{q}\n")
    return ruta


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--salida", default=os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"))
    ap.add_argument("--nivel", choices=["nucleo", "ampliado"], default="ampliado")
    ap.add_argument("--tipos", nargs="+", choices=PRIORIDAD, default=PRIORIDAD)
    ap.add_argument("--email", default=os.environ.get("NCBI_EMAIL", ""))
    ap.add_argument("--api-key", default=os.environ.get("NCBI_API_KEY", ""))
    ap.add_argument("--solo-contar", action="store_true")
    ap.add_argument("--sin-texto-completo", action="store_true")
    ap.add_argument("--si", action="store_true", help="no pedir confirmación")
    args = ap.parse_args()

    eu = EUtils(args.email, args.api_key)
    base = os.path.abspath(args.salida)
    trabajo = os.path.join(base, "_trabajo")
    os.makedirs(trabajo, exist_ok=True)

    queries = {t: construir_query(t, args.nivel) for t in args.tipos}
    conteos = {}
    print(f"Nivel: {args.nivel}. Contando en PubMed...")
    for t, q in queries.items():
        conteos[t] = {"total": eu.contar(q), "oa": eu.contar(q + FILTRO_OA)}
        print(f"  {t:16s} total={conteos[t]['total']:>9,}  con texto completo OA={conteos[t]['oa']:>8,}")
    ruta_txt = escribir_txt_busqueda(base, args.nivel, queries, conteos)
    print(f"Estrategia guardada en {ruta_txt}")
    if args.solo_contar:
        return
    n_oa = sum(c["oa"] for c in conteos.values())
    print(f"\nEstimación: ~{n_oa * 0.15 / 1024:.1f} GB de XML de texto completo (≈150 KB/artículo).")
    if not args.si and input("¿Continuar con la descarga? [s/N] ").strip().lower() not in ("s", "si", "sí", "y"):
        return

    # 5.1 PMIDs por diseño (con caché)
    pmids, pmids_oa = {}, {}
    for t, q in queries.items():
        for etiqueta, qq, destino in ((t, q, pmids), (t + "_oa", q + FILTRO_OA, pmids_oa)):
            ruta = os.path.join(trabajo, f"pmids_{etiqueta}.txt")
            ids = leer_lista(ruta)
            if ids is None:
                print(f"\nRecuperando PMIDs: {etiqueta}")
                ids = pmids_completos(eu, qq)
                guardar_lista(ruta, ids)
            destino[t] = ids
            print(f"  {etiqueta}: {len(ids):,} PMIDs")

    # 5.2 asignación a carpeta por prioridad
    asignado = {}
    for t in PRIORIDAD:
        for p in pmids.get(t, ()):
            asignado.setdefault(p, t)
    oa_global = set().union(*pmids_oa.values()) if pmids_oa else set()
    etiquetas = {}
    for t, ids in pmids.items():
        for p in ids:
            etiquetas.setdefault(p, []).append(t)

    # 5.3 metadatos + resumen (JSONL por carpeta)
    for t in args.tipos:
        os.makedirs(os.path.join(base, t, "texto_completo_xml"), exist_ok=True)
    hechos = leer_lista(os.path.join(trabajo, "metadatos_hechos.txt")) or set()
    pendientes = sorted((p for p in asignado if p not in hechos), key=int)
    print(f"\nMetadatos: {len(hechos):,} ya descargados, {len(pendientes):,} pendientes")
    salidas = {t: open(os.path.join(base, t, "metadatos.jsonl"), "a", encoding="utf-8") for t in args.tipos}
    pmcid_de = {}
    ruta_pmcid = os.path.join(trabajo, "pmid_pmcid.tsv")
    if os.path.exists(ruta_pmcid):
        with open(ruta_pmcid, encoding="utf-8") as f:
            pmcid_de = dict(l.rstrip("\n").split("\t") for l in f if "\t" in l)
    with open(os.path.join(trabajo, "metadatos_hechos.txt"), "a", encoding="utf-8") as fh, \
            open(ruta_pmcid, "a", encoding="utf-8") as fpm:
        for i in range(0, len(pendientes), 200):
            lote = pendientes[i:i + 200]
            try:
                registros = list(parsear_pubmed(eu.efetch("pubmed", lote)))
            except (RuntimeError, ET.ParseError) as e:
                print(f"\n  aviso: lote {i} falló ({e}); se reintentará en la próxima ejecución", file=sys.stderr)
                continue
            for reg in registros:
                p = reg["pmid"]
                reg["disenos"] = etiquetas.get(p, [])
                reg["open_access"] = p in oa_global
                salidas[asignado[p]].write(json.dumps(reg, ensure_ascii=False) + "\n")
                if reg["pmcid"]:
                    pmcid_de[p] = reg["pmcid"]
                    fpm.write(f"{p}\t{reg['pmcid']}\n")
            fh.write("\n".join(lote) + "\n")
            fh.flush()
            print(f"  metadatos {min(i + 200, len(pendientes)):,}/{len(pendientes):,}", end="\r")
    for s in salidas.values():
        s.close()
    print()

    # 5.4 texto completo OA (JATS XML)
    if not args.sin_texto_completo:
        cola = []
        for p in sorted(oa_global & set(asignado), key=int):
            pmc = pmcid_de.get(p)
            if not pmc:
                continue
            destino = os.path.join(base, asignado[p], "texto_completo_xml", f"{pmc}.xml")
            if not os.path.exists(destino):
                cola.append((pmc, destino))
        print(f"Texto completo OA pendiente: {len(cola):,}")
        for i in range(0, len(cola), 50):
            lote = cola[i:i + 50]
            try:
                raiz = ET.fromstring(eu.efetch("pmc", [c[0].replace("PMC", "") for c in lote]))
            except (RuntimeError, ET.ParseError) as e:
                print(f"\n  aviso: lote {i} falló ({e}); se reintentará en la próxima ejecución", file=sys.stderr)
                continue
            por_id = {}
            for art in raiz.findall("article"):
                for aid in art.findall(".//article-meta/article-id"):
                    if aid.get("pub-id-type") in ("pmc", "pmcid", "pmcaid"):
                        v = aid.text or ""
                        por_id["PMC" + v.replace("PMC", "")] = art
            for pmc, destino in lote:
                art = por_id.get(pmc)
                if art is not None:
                    with open(destino, "wb") as f:
                        f.write(ET.tostring(art, encoding="utf-8"))
            print(f"  texto completo {min(i + 50, len(cola)):,}/{len(cola):,}", end="\r")
        print()

    # 5.5 manifiesto y lista de los que no tienen texto completo
    with open(os.path.join(base, "manifiesto.csv"), "w", newline="", encoding="utf-8") as f, \
            open(os.path.join(base, "sin_texto_completo.csv"), "w", newline="", encoding="utf-8") as g:
        w, wg = csv.writer(f), csv.writer(g)
        w.writerow(["pmid", "pmcid", "carpeta", "disenos", "open_access", "xml_descargado"])
        wg.writerow(["pmid", "pmcid", "carpeta"])
        for p in sorted(asignado, key=int):
            pmc = pmcid_de.get(p, "")
            xml = bool(pmc) and os.path.exists(os.path.join(base, asignado[p], "texto_completo_xml", f"{pmc}.xml"))
            w.writerow([p, pmc, asignado[p], ";".join(etiquetas.get(p, [])), p in oa_global, xml])
            if not xml:
                wg.writerow([p, pmc, asignado[p]])
    print("\nHecho. Revisa manifiesto.csv, sin_texto_completo.csv y busqueda_palabras_clave_y_mesh.txt")


if __name__ == "__main__":
    main()
