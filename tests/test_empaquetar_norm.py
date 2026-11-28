# -*- coding: utf-8 -*-
"""Interpretación y fusión de valores extra del empaquetado normalizado."""
import empaquetar_norm as E


def test_interp():
    assert E.interp("sí") == ("bool", True)
    assert E.interp("no") == ("bool", False)
    assert E.interp("3.5") == ("num", 3.5)
    assert E.interp("3,5") == ("num", 3.5)       # admite coma decimal
    assert E.interp(True) == ("bool", True)
    assert E.interp(12) == ("num", 12.0)
    assert E.interp([]) == (None, None)
    assert E.interp(["algo"]) == ("bool", True)
    assert E.interp("") == (None, None)
    assert E.interp("no_reportado") == (None, None)
    assert E.interp("hipertensa") == ("str", "hipertensa")


def test_merge_or_booleano_y_canonizacion():
    ve = {"HTA": "sí", "hipertensión arterial": "no", "diabetes mellitus": True}
    m = E.merge_extras(ve)
    assert m["hipertension"] == ("bool", True)     # OR de sí/no
    assert m["diabetes_mellitus"] == ("bool", True)


def test_merge_media_numerica():
    m = E.merge_extras({"mallampati": 2, "Mallampati": 4})
    assert m["mallampati"] == ("num", 3.0)
