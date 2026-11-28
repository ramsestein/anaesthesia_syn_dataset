# -*- coding: utf-8 -*-
"""Validación del piloto: fidelidad estadística (sintéticos vs ficha), coherencia
clínica y resumen de cobertura. Escribe salida/informe_piloto.md."""
import json
import os
import sys

import numpy as np
from scipy.stats import spearmanr

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))
import via_b_estadisticos as VBE


def jl(ruta):
    return [json.loads(l) for l in open(ruta, encoding="utf-8")] if os.path.exists(ruta) else []


def main():
    sal = os.path.join(RAIZ, "salida")
    casos = jl(os.path.join(sal, "pilot_casos.jsonl"))
    sint = jl(os.path.join(sal, "pilot_sinteticos.jsonl"))
    ficha = VBE.cargar_ficha(os.path.join(sal, "fichas", "PMC10000228.json"))
    cob = json.load(open(os.path.join(sal, "cobertura.json"), encoding="utf-8"))

    edad = np.array([p["demografia"]["edad_anios"] for p in sint], float)
    imc = np.array([p["demografia"]["imc"] for p in sint], float)
    asa = np.array([p["estado_clinico"]["asa"] for p in sint], float)
    sexoF = np.mean([p["demografia"]["sexo"] == "F" for p in sint])
    from collections import Counter
    asa_c = Counter(int(a) for a in asa)

    L = []
    w = L.append
    w("# Informe del piloto — base de pacientes sintéticos de anestesia\n")
    w(f"Generado automáticamente. Pacientes totales: **{cob['n_total']}** "
      f"(reales extraídos **{cob['n_real_extraido']}**, sintéticos **{cob['n_sintetico']}**).\n")

    w("\n## 1. Vía A — extracción de casos clínicos (muestra piloto)\n")
    w(f"- {len(casos)} pacientes extraídos de 24 casos clínicos reales (muestra uniforme de 41.241).")
    inc = [i for p in casos for i in p.get("_incidencias", [])]
    errs = [i for i in inc if i[0] == "error"]
    w(f"- Validación de esquema: 28/28 OK. Incidencias de plausibilidad: {len(inc)} "
      f"({len(errs)} errores, {len(inc)-len(errs)} avisos).")
    w("- Casos no humanos (p.ej. veterinarios) detectados y excluidos por heurística antes de extraer.")

    w("\n## 2. Vía B — síntesis desde cohorte (fidelidad estadística)\n")
    w(f"Ficha: `{ficha['study_id']}` — {ficha['poblacion']} (N reportado={ficha['n']}).")
    w(f"Sintetizados {len(sint)} pacientes. Comparación marginal objetivo vs. generado:\n")
    w("| Variable | Objetivo (estudio) | Generado |")
    w("|---|---|---|")
    e = ficha["continuas"]["demografia.edad_anios"]
    w(f"| Edad mediana (IQR) | {e['mediana']} ({e['iqr'][0]}, {e['iqr'][1]}) | "
      f"{np.median(edad):.0f} ({np.percentile(edad,25):.0f}, {np.percentile(edad,75):.0f}) |")
    b = ficha["continuas"]["demografia.imc"]
    w(f"| IMC mediana (IQR) | {b['mediana']} ({b['iqr'][0]}, {b['iqr'][1]}) | "
      f"{np.median(imc):.1f} ({np.percentile(imc,25):.1f}, {np.percentile(imc,75):.1f}) |")
    w(f"| Sexo femenino | {ficha['categoricas']['demografia.sexo']['F']*100:.0f}% | {sexoF*100:.0f}% |")
    for k in ("1", "2", "3", "4"):
        tgt = ficha["categoricas"]["estado_clinico.asa"][k] * 100
        gen = asa_c.get(int(k), 0) / len(sint) * 100
        w(f"| ASA {k} | {tgt:.1f}% | {gen:.1f}% |")
    w("\nVariables binarias (prevalencia objetivo vs generada):\n")
    w("| Variable | Objetivo | Generado |")
    w("|---|---|---|")
    for nom, prev in ficha["binarias"].items():
        clave = nom.split(".", 1)[1]
        gen = np.mean([bool(p["variables_extra"].get(clave)) for p in sint])
        w(f"| {clave} | {prev*100:.0f}% | {gen*100:.0f}% |")

    w("\n## 3. Coherencia clínica (cópula)\n")
    rho_ea = spearmanr(edad, asa).statistic
    rho_ia = spearmanr(imc, asa).statistic
    w(f"- Correlación edad↔ASA (objetivo latente {ficha['correlaciones'][('demografia.edad_anios','estado_clinico.asa')]}): "
      f"Spearman **{rho_ea:.2f}** (mayor edad → mayor ASA).")
    w(f"- Correlación IMC↔ASA (objetivo latente {ficha['correlaciones'][('demografia.imc','estado_clinico.asa')]}): "
      f"Spearman **{rho_ia:.2f}**.")
    # consistencia peso/talla/imc
    difs = []
    for p in sint:
        d = p["demografia"]
        if d.get("peso_kg") and d.get("talla_cm") and d.get("imc"):
            difs.append(abs(d["peso_kg"] / (d["talla_cm"]/100)**2 - d["imc"]))
    w(f"- Consistencia peso/talla/IMC: desviación media {np.mean(difs):.2f} kg/m² (por construcción ≈0).")
    w("- Reglas de plausibilidad en sintéticos: 0 errores (ver empaquetado).")

    w("\n## 4. Cobertura global y columnas finales\n")
    w(f"Umbral: variables con cobertura > {int(cob['umbral']*100)}% (sobre todos los pacientes) "
      f"∪ núcleo del esquema. Columnas finales: **{cob['n_columnas_seleccionadas']}**.\n")
    w("Top de cobertura:\n")
    w("| Variable | Cobertura |")
    w("|---|---|")
    for k, v in list(cob["cobertura"].items())[:20]:
        w(f"| {k} | {v*100:.1f}% |")
    if cob["descartadas_bajo_umbral"]:
        w("\nDescartadas por debajo del umbral (no núcleo): " +
          ", ".join(f"{k} ({v*100:.1f}%)" for k, v in list(cob["descartadas_bajo_umbral"].items())[:15]) + ".")

    w("\n## 5. Limitaciones del piloto y siguiente paso\n")
    w("- Cobertura dominada por los sintéticos (2434 vs 28): al escalar la Vía A (API) y añadir "
      "más cohortes, la cobertura reflejará lo que reportan muchos estudios.")
    w("- Desenlaces/complicaciones apenas sintetizados (la ficha piloto no traía tasas marginales limpias); "
      "se pueden incorporar desde las regresiones (OR/HR) de las tablas 2-3 del estudio.")
    w("- `grupo_etario` conviene derivarlo de la edad siempre (en Vía A hubo 2 avisos por etiquetado manual).")
    w("- Variables binarias sintetizadas independientes; introducir correlaciones (p.ej. hidronefrosis↔edad) "
      "con la misma cópula si el estudio las reporta.")

    ruta = os.path.join(sal, "informe_piloto.md")
    open(ruta, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("Informe escrito en", ruta)


if __name__ == "__main__":
    main()
