# -*- coding: utf-8 -*-
"""País y año del estudio de origen, extraídos del XML JATS (sin LLM, gratis).

- País: elemento <country> (texto o atributo ISO country="xx"); si no, el último
  segmento de una <aff> (p.ej. "..., Beijing, China"). Canónico en inglés.
- Año: menor <year> plausible dentro de los <pub-date>.

CLI: construye salida/geo_lookup.json = {PMCID: {"pais":..., "anio":...}} barriendo
las carpetas de XML (cohortes, casos_control, casos_clinicos). Rápido (regex sobre
bytes), pensado para ~115k ficheros.
"""
import glob
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# canónico (inglés) <- sinónimos en minúscula
_CANON = {
    "China": ["china", "p.r. china", "pr china", "people's republic of china", "mainland china"],
    "USA": ["usa", "u.s.a.", "united states", "united states of america", "u.s.", "america"],
    "South Korea": ["south korea", "korea", "republic of korea", "korea, republic of"],
    "Japan": ["japan"], "United Kingdom": ["united kingdom", "uk", "u.k.", "england", "scotland", "wales", "northern ireland", "great britain"],
    "Germany": ["germany", "deutschland"], "Italy": ["italy", "italia"], "India": ["india"],
    "Turkey": ["turkey", "türkiye", "turkiye"], "Iran": ["iran", "islamic republic of iran"],
    "Brazil": ["brazil", "brasil"], "France": ["france"], "Spain": ["spain", "españa", "espana"],
    "Canada": ["canada"], "Australia": ["australia"], "Netherlands": ["netherlands", "the netherlands"],
    "Egypt": ["egypt"], "Taiwan": ["taiwan"], "Saudi Arabia": ["saudi arabia", "kingdom of saudi arabia"],
    "Poland": ["poland"], "Greece": ["greece"], "Switzerland": ["switzerland"], "Sweden": ["sweden"],
    "Belgium": ["belgium"], "Austria": ["austria"], "Denmark": ["denmark"], "Norway": ["norway"],
    "Israel": ["israel"], "Thailand": ["thailand"], "Singapore": ["singapore"], "Mexico": ["mexico", "méxico"],
    "Russia": ["russia", "russian federation"], "Portugal": ["portugal"], "Ireland": ["ireland"],
    "Finland": ["finland"], "Pakistan": ["pakistan"], "Malaysia": ["malaysia"], "Indonesia": ["indonesia"],
    "Vietnam": ["vietnam", "viet nam"], "Nigeria": ["nigeria"], "South Africa": ["south africa"],
    "Colombia": ["colombia"], "Argentina": ["argentina"], "Chile": ["chile"],
    "Czech Republic": ["czech republic", "czechia"], "Hungary": ["hungary"], "Romania": ["romania"],
    "Jordan": ["jordan"], "Lebanon": ["lebanon"], "Iraq": ["iraq"], "Morocco": ["morocco"],
    "Tunisia": ["tunisia"], "New Zealand": ["new zealand"], "Ukraine": ["ukraine"], "Croatia": ["croatia"],
    "Serbia": ["serbia"], "Slovenia": ["slovenia"], "Qatar": ["qatar"],
    "United Arab Emirates": ["united arab emirates", "uae"], "Kuwait": ["kuwait"], "Oman": ["oman"],
    "Bangladesh": ["bangladesh"], "Sri Lanka": ["sri lanka"], "Nepal": ["nepal"],
    "Philippines": ["philippines"], "Ethiopia": ["ethiopia"], "Kenya": ["kenya"], "Ghana": ["ghana"],
}
_ISO = {
    "cn": "China", "us": "USA", "kr": "South Korea", "jp": "Japan", "gb": "United Kingdom",
    "de": "Germany", "it": "Italy", "in": "India", "tr": "Turkey", "ir": "Iran", "br": "Brazil",
    "fr": "France", "es": "Spain", "ca": "Canada", "au": "Australia", "nl": "Netherlands",
    "eg": "Egypt", "tw": "Taiwan", "sa": "Saudi Arabia", "pl": "Poland", "gr": "Greece",
    "ch": "Switzerland", "se": "Sweden", "be": "Belgium", "at": "Austria", "dk": "Denmark",
    "no": "Norway", "il": "Israel", "th": "Thailand", "sg": "Singapore", "mx": "Mexico",
    "ru": "Russia", "pt": "Portugal", "ie": "Ireland", "fi": "Finland", "pk": "Pakistan",
    "my": "Malaysia", "id": "Indonesia", "vn": "Vietnam", "ng": "Nigeria", "za": "South Africa",
    "co": "Colombia", "ar": "Argentina", "cl": "Chile", "cz": "Czech Republic", "hu": "Hungary",
    "ro": "Romania", "jo": "Jordan", "lb": "Lebanon", "iq": "Iraq", "ma": "Morocco", "tn": "Tunisia",
    "nz": "New Zealand", "ua": "Ukraine", "hr": "Croatia", "rs": "Serbia", "si": "Slovenia",
    "qa": "Qatar", "ae": "United Arab Emirates", "kw": "Kuwait", "om": "Oman", "bd": "Bangladesh",
    "lk": "Sri Lanka", "np": "Nepal", "ph": "Philippines", "et": "Ethiopia", "ke": "Kenya", "gh": "Ghana",
}
_SIN2CANON = {}
for canon, sins in _CANON.items():
    for s in sins:
        _SIN2CANON[s] = canon

_RE_COUNTRY = re.compile(rb"<country\b([^>]*)>(.*?)</country>", re.S | re.I)
_RE_AFF = re.compile(rb"<aff\b[^>]*>(.*?)</aff>", re.S | re.I)
_RE_PUBDATE = re.compile(rb"<pub-date\b[^>]*>(.*?)</pub-date>", re.S | re.I)
_RE_YEAR = re.compile(rb"<year\b[^>]*>\s*(\d{4})\s*</year>", re.I)
_RE_TAGS = re.compile(rb"<[^>]+>")
_RE_ISOATTR = re.compile(rb'country\s*=\s*"([a-zA-Z]{2})"')


def _limpiar(b):
    return re.sub(r"\s+", " ", _RE_TAGS.sub(b" ", b).decode("utf-8", "ignore")).strip()


def _canon_de_texto(txt):
    t = txt.strip().lower().strip(".")
    if t in _SIN2CANON:
        return _SIN2CANON[t]
    for s, canon in _SIN2CANON.items():
        if re.search(r"\b" + re.escape(s) + r"\b", t):
            return canon
    return None


def _pais_de_aff(aff_txt):
    # el país suele ser el último segmento tras coma/; (ignorando códigos postales)
    segs = [s.strip() for s in re.split(r"[,;]", aff_txt) if s.strip()]
    for seg in reversed(segs[-3:]):
        limpio = re.sub(r"[\d]+", " ", seg).strip()
        c = _canon_de_texto(limpio)
        if c:
            return c
    return None


def pais_anio(raw):
    """(pais|None, anio|None) desde los bytes de un XML JATS."""
    pais = None
    # 1) elemento <country>
    for attr, inner in _RE_COUNTRY.findall(raw):
        txt = _limpiar(inner)
        c = _canon_de_texto(txt) if txt else None
        if not c:
            iso = _RE_ISOATTR.search(attr)
            if iso:
                c = _ISO.get(iso.group(1).decode("ascii", "ignore").lower())
        if c:
            pais = c
            break
    # 2) fallback: afiliaciones
    if pais is None:
        for aff in _RE_AFF.findall(raw):
            c = _pais_de_aff(_limpiar(aff))
            if c:
                pais = c
                break
    # año: menor <year> plausible dentro de <pub-date>
    anios = []
    for pd in _RE_PUBDATE.findall(raw):
        for y in _RE_YEAR.findall(pd):
            yi = int(y)
            if 1950 <= yi <= 2035:
                anios.append(yi)
    anio = min(anios) if anios else None
    return pais, anio


def construir_lookup(carpetas, destino):
    lookup = {}
    con_pais = con_anio = total = 0
    for carp in carpetas:
        fs = glob.glob(os.path.join(carp, "*.xml"))
        for ruta in fs:
            pmc = os.path.splitext(os.path.basename(ruta))[0]
            try:
                with open(ruta, "rb") as f:
                    raw = f.read()
            except Exception:
                continue
            pais, anio = pais_anio(raw)
            lookup[pmc] = {"pais": pais, "anio": anio}
            total += 1
            con_pais += pais is not None
            con_anio += anio is not None
            if total % 10000 == 0:
                print(f"  {total} xml... (pais {con_pais}, anio {con_anio})", flush=True)
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(lookup, f, ensure_ascii=False)
    print(f"Lookup: {total} estudios | con país {con_pais} ({100*con_pais/max(total,1):.1f}%) | "
          f"con año {con_anio} ({100*con_anio/max(total,1):.1f}%) -> {destino}", flush=True)
    return lookup


def main():
    carpetas = [
        os.path.join(RAIZ, "data", "cohortes", "texto_completo_xml"),
        os.path.join(RAIZ, "data", "casos_control", "texto_completo_xml"),
        os.path.join(RAIZ, "data", "casos_clinicos", "texto_completo_xml"),
    ]
    destino = os.path.join(RAIZ, "salida", "geo_lookup.json")
    construir_lookup(carpetas, destino)


if __name__ == "__main__":
    main()
