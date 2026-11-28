# -*- coding: utf-8 -*-
"""Runner de tests sin dependencias (no requiere pytest).

Uso:  .venv/Scripts/python.exe -I tests/run_tests.py
Descubre test_*.py en este directorio, ejecuta sus funciones test_* y resume.
pytest también funciona (conftest.py prepara sys.path).
"""
import importlib
import os
import sys
import traceback

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AQUI = os.path.join(RAIZ, "tests")
for d in ("src", "esquema", "scripts", "tests"):
    ruta = os.path.join(RAIZ, d)
    if ruta not in sys.path:
        sys.path.insert(0, ruta)


def main():
    modulos = sorted(f[:-3] for f in os.listdir(AQUI)
                     if f.startswith("test_") and f.endswith(".py"))
    ok = fallos = 0
    for nombre in modulos:
        mod = importlib.import_module(nombre)
        for attr in sorted(dir(mod)):
            if not attr.startswith("test_"):
                continue
            fn = getattr(mod, attr)
            if not callable(fn):
                continue
            try:
                fn()
                ok += 1
                print(f"  PASS  {nombre}.{attr}")
            except Exception:
                fallos += 1
                print(f"  FAIL  {nombre}.{attr}")
                traceback.print_exc()
    print(f"\n{ok} pasados, {fallos} fallidos")
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
