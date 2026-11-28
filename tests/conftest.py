# -*- coding: utf-8 -*-
"""Pone src/, esquema/ y scripts/ en sys.path para que pytest importe los módulos."""
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("src", "esquema", "scripts"):
    ruta = os.path.join(RAIZ, d)
    if ruta not in sys.path:
        sys.path.insert(0, ruta)
