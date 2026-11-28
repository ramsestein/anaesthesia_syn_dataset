# -*- coding: utf-8 -*-
"""Aplanado y detección de presencia del catálogo de variables."""
import catalogo_variables as cat


def test_presente():
    assert cat._presente("x") is True
    assert cat._presente(0) is True            # 0 es un valor informado
    assert cat._presente(None) is False
    assert cat._presente("") is False
    assert cat._presente("no_reportado") is False
    assert cat._presente([]) is False
    assert cat._presente(["a"]) is True


def test_aplanar_con_extra():
    p = {
        "demografia": {"edad_anios": 40, "sexo": "M"},
        "estado_clinico": {"asa": 3},
        "variables_extra": {"HTA": "sí"},
    }
    plano = cat.aplanar(p)
    assert plano["demografia.edad_anios"] == 40
    assert plano["demografia.sexo"] == "M"
    assert plano["estado_clinico.asa"] == 3
    assert plano["extra.HTA"] == "sí"


def test_aplanar_sin_extra():
    p = {"demografia": {"edad_anios": 40}, "variables_extra": {"HTA": "sí"}}
    plano = cat.aplanar(p, incluir_extra=False)
    assert "extra.HTA" not in plano
    assert plano["demografia.edad_anios"] == 40


def test_cobertura():
    ps = [
        {"demografia": {"edad_anios": 40}},
        {"demografia": {"edad_anios": None}},
    ]
    cob = cat.cobertura(ps, incluir_extra=False)
    assert cob["demografia.edad_anios"] == 0.5
