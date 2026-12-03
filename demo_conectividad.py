#!/usr/bin/env python3
"""
Entry point delgado para demo_conectividad.

Este script permanece en la raíz del proyecto para compatibilidad
hacia atrás y para permitir ejecución directa con:
    python demo_conectividad.py --benchmark
    python demo_conectividad.py --diagnostico
    etc.

Delega toda la lógica al paquete src/demo_conectividad.
"""

import sys
import os

# Asegurar que src/ esté en el path para importar el paquete
SRC_DIR = os.path.join(os.path.dirname(__file__), "src")
sys.path.insert(0, SRC_DIR)

from demo_conectividad.cli import main

if __name__ == "__main__":
    main()