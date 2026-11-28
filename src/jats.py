# -*- coding: utf-8 -*-
"""Parser JATS-XML (PMC) -> estructura limpia.

Devuelve metadatos, secciones del cuerpo (título + texto, sin front-matter de
revista/autores) y tablas (caption + filas). Solo stdlib. Pensado para leerse
con `python -I` y recibiendo rutas como argumento (los XML son datos externos).
"""
import re
import sys
import xml.etree.ElementTree as ET


def _localname(tag):
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _strip_ns(root):
    for el in root.iter():
        el.tag = _localname(el.tag)
    return root


def _text(el):
    if el is None:
        return ""
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip()


def _get_ids(art):
    ids = {}
    for aid in art.findall(".//article-meta/article-id"):
        t = aid.get("pub-id-type", "")
        ids[t] = (aid.text or "").strip()
    pmc = ids.get("pmcid") or ids.get("pmc") or ids.get("pmcaid") or ""
    return {
        "pmid": ids.get("pmid", ""),
        "pmcid": ("PMC" + pmc.replace("PMC", "")) if pmc else "",
        "doi": ids.get("doi", ""),
    }


def _seccion(sec, nivel=1):
    """Devuelve lista de (titulo, texto, nivel) recorriendo <sec> anidadas."""
    out = []
    titulo = ""
    tnode = sec.find("title")
    if tnode is not None:
        titulo = _text(tnode)
    partes = []
    for hijo in sec:
        tag = hijo.tag
        if tag == "title":
            continue
        if tag == "sec":
            out += _seccion(hijo, nivel + 1)
        elif tag in ("p", "list", "statement", "disp-quote"):
            partes.append(_text(hijo))
    texto = re.sub(r"\s+\n", "\n", "\n".join(x for x in partes if x)).strip()
    out.insert(0, {"titulo": titulo, "texto": texto, "nivel": nivel})
    return out


def _tabla(tw):
    cap = ""
    cnode = tw.find("caption")
    if cnode is not None:
        cap = _text(cnode)
    label = _text(tw.find("label")) if tw.find("label") is not None else ""
    filas = []
    for tr in tw.findall(".//tr"):
        celdas = []
        for c in tr:
            if _localname(c.tag) in ("td", "th"):
                celdas.append(_text(c))
        if celdas:
            filas.append(celdas)
    return {"label": label, "caption": cap, "filas": filas}


def parsear(ruta):
    with open(ruta, "rb") as f:
        raw = f.read()
    root = _strip_ns(ET.fromstring(raw))
    art = root if root.tag == "article" else (root.find(".//article") or root)

    meta = _get_ids(art)
    meta["titulo"] = _text(art.find(".//article-meta/title-group/article-title"))
    meta["revista"] = _text(art.find(".//journal-meta//journal-title"))
    yr = art.find(".//article-meta/pub-date/year")
    meta["anio"] = _text(yr) if yr is not None else ""

    # resumen
    abst = art.find(".//article-meta/abstract")
    meta["resumen"] = _text(abst) if abst is not None else ""

    # cuerpo: secciones
    body = art.find("body")
    secciones = []
    if body is not None:
        for sec in body.findall("sec"):
            secciones += _seccion(sec)
        # párrafos sueltos fuera de <sec>
        sueltos = [_text(p) for p in body.findall("p")]
        if any(sueltos):
            secciones.insert(0, {"titulo": "", "texto": "\n".join(x for x in sueltos if x), "nivel": 1})

    # tablas (cuerpo y back)
    tablas = [_tabla(tw) for tw in art.findall(".//table-wrap")]

    return {"meta": meta, "secciones": secciones, "tablas": tablas}


_LAB_ANIMAL = re.compile(r"\b(murine|rodents?|rats?|mouse|mice|zebrafish|macaques?|primates?|porcine|piglets?|ovine|caprine|canine model|feline model)\b", re.I)
_PET_FARM = re.compile(r"\b(cats?|kittens?|feline|dogs?|canine|puppy|puppies|horses?|mares?|foals?|equine|cows?|calf|calves|bovine|sheep|lambs?|goats?|rabbits?)\b", re.I)
_VET_CTX = re.compile(r"\b(neutered|spayed|breed|bodyweight|owner|veterinar\w+|siamese|labrador|dachshund|retriever|thoroughbred|client-owned)\b", re.I)


def pista_no_humano(parsed):
    """Heurística rápida de caso no humano (veterinario/animal). (es_no_humano, señales).

    _LAB_ANIMAL (rata/ratón/...) se busca SOLO en el TÍTULO: en abstract y cuerpo
    aparece a menudo en antecedentes o citas de casos HUMANOS y daba falsos
    positivos (pacientes reales descartados). Es un pre-filtro conservador para
    ahorrar llamadas en los animales obvios; la red de seguridad es el propio LLM,
    que devuelve [] si el sujeto no es humano. Mascotas/granja se buscan en
    título+abstract+inicio del cuerpo pero exigen contexto veterinario (dueño,
    raza, castrado...), señal que un caso humano no trae."""
    titulo = parsed["meta"].get("titulo", "").lower()
    cabecera = titulo + " " + parsed["meta"].get("resumen", "").lower()
    cuerpo = texto_cuerpo(parsed, 1800).lower()
    texto_pet = cabecera + " " + cuerpo
    hits = set(m.group(0) for m in _LAB_ANIMAL.finditer(titulo))
    pet = set(m.group(0) for m in _PET_FARM.finditer(texto_pet))
    vet = _VET_CTX.search(texto_pet) is not None
    es_no_humano = bool(hits) or (bool(pet) and vet)
    return es_no_humano, sorted(hits | (pet if vet else set()))


def texto_cuerpo(parsed, max_chars=20000):
    """Texto plano del cuerpo para extracción por LLM (sin tablas, sin referencias)."""
    piezas = []
    for s in parsed["secciones"]:
        t = (s["titulo"] or "").lower()
        if any(k in t for k in ("reference", "bibliography", "acknowled", "conflict",
                                 "author contribution", "funding", "data availability",
                                 "supplementary", "consent")):
            continue
        cab = ("#" * s["nivel"] + " " + s["titulo"]).strip()
        piezas.append((cab + "\n" + s["texto"]).strip())
    txt = "\n\n".join(p for p in piezas if p).strip()
    return txt[:max_chars]


if __name__ == "__main__":
    for ruta in sys.argv[1:]:
        p = parsear(ruta)
        print("=" * 70)
        print("PMCID:", p["meta"]["pmcid"], "| PMID:", p["meta"]["pmid"], "|", p["meta"]["anio"])
        print("TÍTULO:", p["meta"]["titulo"][:120])
        print("SECCIONES:", [s["titulo"][:30] for s in p["secciones"] if s["titulo"]][:12])
        print("Nº TABLAS:", len(p["tablas"]))
        cuerpo = texto_cuerpo(p)
        print("CUERPO (300 chars):", cuerpo[:300].replace("\n", " "))
