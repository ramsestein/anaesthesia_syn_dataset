# -*- coding: utf-8 -*-
"""Canonización de sinónimos de variables_extra."""
import normalizar_extra as NE


def test_sinonimos_se_fusionan():
    assert NE.canonizar("HTA") == "hipertension"
    assert NE.canonizar("hipertensión arterial") == "hipertension"
    assert NE.canonizar("DM2") == "diabetes_mellitus"
    assert NE.canonizar("diabetes mellitus tipo 2") == "diabetes_mellitus"
    assert NE.canonizar("SAHOS") == "saos"
    assert NE.canonizar("transfusión de hematíes") == "transfusion"
    assert NE.canonizar("hemodialisis") == "terapia_reemplazo_renal"
    assert NE.canonizar("ERC") == "insuf_renal_cronica"


def test_conceptos_distintos_no_se_fusionan():
    assert NE.canonizar("hipertension pulmonar") == "hipertension_pulmonar"
    assert NE.canonizar("insuficiencia renal aguda") == "lesion_renal_aguda"
    assert NE.canonizar("insuficiencia renal cronica") == "insuf_renal_cronica"


def test_sin_regla_queda_en_snake_case():
    assert NE.canonizar("Mi Variable Rara") == "mi_variable_rara"


def test_ausentes_devuelven_none():
    assert NE.canonizar("no_reportado") is None
    assert NE.canonizar("") is None
