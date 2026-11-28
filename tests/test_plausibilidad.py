# -*- coding: utf-8 -*-
"""Reglas de coherencia clínica del paciente."""
import reglas_plausibilidad as R


def test_imc_incoherente_es_error():
    p = {"demografia": {"peso_kg": 70, "talla_cm": 170, "imc": 40}}
    inc = R.revisar(p)
    assert any(sev == "error" and campo == "demografia.imc" for sev, campo, _ in inc)


def test_lactante_pesado_es_error():
    p = {"demografia": {"edad_anios": 0.5, "peso_kg": 20}}
    inc = R.revisar(p)
    assert any(sev == "error" and campo == "demografia.peso_kg" for sev, campo, _ in inc)


def test_reversion_sin_bloqueo_es_error():
    p = {"anestesia": {"reversion_bnm": "sugammadex", "bloqueo_neuromuscular": False}}
    inc = R.revisar(p)
    assert any(sev == "error" for sev, *_ in inc)


def test_paciente_coherente_es_valido():
    p = {"demografia": {"edad_anios": 40, "peso_kg": 70, "talla_cm": 170,
                        "imc": 24.2, "grupo_etario": "adulto"}}
    valido, _ = R.es_valido(p)
    assert valido is True


def test_grupo_etario():
    assert R.grupo_etario(40) == "adulto"
    assert R.grupo_etario(70) == "anciano"
