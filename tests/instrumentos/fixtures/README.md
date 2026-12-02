# Fixtures de instrumentos

**Todo lo de esta carpeta es inventado.** No proviene de ninguna persona ni de
ninguna sesión de prueba: sirve solo para comprobar los scripts.

- `usabilidad_ejemplo.csv`: tres participantes ficticios (U01–U03) con el formato
  de `evaluation/usabilidad/analizar.py`. Se reconstruyó a partir de las aserciones
  de `tests/instrumentos/test_usabilidad.py`, porque el ejemplo original nunca se
  versionó (`*.csv` está ignorado salvo `tests/**/fixtures/*.csv`). Cálculo a mano:
  - SUS (Brooke): ítems impares aportan `x − 1`, pares `5 − x`, suma × 2,5.
    U01 = (3+4+3+4+3 + 3+4+3+3+4) × 2,5 = 34 × 2,5 = **85,0**;
    U02 = (2×5 + 2×5) × 2,5 = **50,0**; U03 = (4×5 + 4×5) × 2,5 = **100,0**.
  - Media = 235 / 3 = **78,3** → «Buena» (72,6 ≤ x < 85, Bangor et al., 2009).
    s = 25,66; IC 95 % con t(2) = 4,30: 78,3 ± 63,7 → (14,6; 142,0). Con n = 3 el
    intervalo es enorme y supera 100: es un ejemplo, no una estimación.
  - T1: éxito 1, 1, 1 → 1,0; tiempos 80, 95, 140 → mediana **95**.
  - T3: éxito 1, 0,5, 0 → sin ayuda 1/3 = 0,33; total 2/3 = **0,67**.

Los resultados reales de la prueba de usabilidad no se versionan
(`docs/validacion/usabilidad.md`).
