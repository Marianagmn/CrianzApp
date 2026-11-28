import sys
from pathlib import Path

# El paquete `design/` vive en la raíz del repositorio, fuera de `src/`.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
