# Meñique como toggle mayor↔menor — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que el meñique de la mano derecha togglee la calidad del acorde (menor→mayor; mayor/dim→menor) en vez de forzar siempre menor, y renombrar la flag `menor` a `toggle_calidad`.

**Architecture:** El toggle vive en `_effective_quality` (config.py), del que ya derivan `get_altered_semitones` y `get_altered_chord_name`, así que sonido y nombre quedan consistentes cambiando una sola función. La flag del dict `alteraciones` se renombra de `menor` a `toggle_calidad` en config (lectura), main.py (escritura) y los tests.

**Tech Stack:** Python 3.12, pytest, OpenCV/MediaPipe (solo main.py).

---

## File Structure

- `config.py` (modificar): `_effective_quality` pasa a togglear; lee `alteraciones.get("toggle_calidad", False)`.
- `main.py` (modificar): el dict `alteraciones` usa la clave `"toggle_calidad"` (init por frame + rama de la mano derecha).
- `tests/test_config.py` (modificar): renombrar la clave en los dicts existentes; actualizar/añadir tests del nuevo comportamiento.

Contexto existente en `config.py`:

- `MAJOR_QUALITIES = ["", "m", "m", "", "", "m", "dim"]` (grados I..VII).
- `INTERVALS = {"": [0,4,7], "m": [0,3,7], "dim": [0,3,6]}`.
- `_effective_quality(degree_index, alteraciones)` hoy: `return "m" if alteraciones.get("menor", False) else MAJOR_QUALITIES[degree_index]`.
- `get_altered_semitones` / `get_altered_chord_name` usan `_effective_quality` para la calidad y `alteraciones.get("septima"/"octava_abajo", False)` directamente. NO leen la clave de calidad directamente.

Contexto en `main.py`:

- Init por frame: `alteraciones = {"septima": False, "menor": False, "octava_abajo": False}`.
- Rama derecha: `alteraciones = {"septima": estado_dedos[1] == 1, "menor": estado_dedos[4] == 1, "octava_abajo": estado_dedos[0] == 1}`.

---

## Task 1: Toggle en _effective_quality + rename de la clave (TDD)

**Files:**

- Modify: `config.py`
- Test: `tests/test_config.py`

Este cambio es atómico: la lógica del toggle y el rename de la clave `menor`→`toggle_calidad` deben ir juntos, porque los tests que hoy usan `"menor": True` sobre el grado I (mayor) siguen esperando menor, y solo cambia el nombre de la clave; los tests de comportamiento nuevo (grado menor/dim) se agregan.

- [ ] **Step 1: Actualizar los tests (rename + nuevo comportamiento)**

En `tests/test_config.py`:

(a) Renombrar la clave `"menor"` a `"toggle_calidad"` en TODOS los dicts del archivo. Hay un `NO_ALT` y varios dicts inline. Reemplazar cada `"menor": False` por `"toggle_calidad": False` y cada `"menor": True` por `"toggle_calidad": True`. (Usar reemplazo global de `"menor":` por `"toggle_calidad":` — solo aparece como clave de dict, no como valor.)

(b) Actualizar el comentario de `test_altered_semitones_minor_plus_seventh_uses_forced_quality` y el de `test_altered_semitones_all_flags_combined` si mencionan "menor forzado" — cambiar a "toggle a menor" (son grados I, mayores, así que el toggle da menor; las expectativas NO cambian).

(c) Agregar estos tests NUEVOS al final del archivo (cubren el comportamiento que antes no existía: grado menor→mayor, grado dim→mayor, y toggle+séptima sobre un grado menor):

```python
def test_altered_semitones_toggle_minor_grade_to_major():
    # C mayor grado II es Dm (menor); con toggle -> D mayor.
    assert get_altered_semitones(
        "C", "II", {"septima": False, "toggle_calidad": True, "octava_abajo": False}
    ) == [2, 6, 9]


def test_altered_semitones_toggle_dim_grade_to_major():
    # C mayor grado VII es Bdim; con toggle -> B mayor.
    assert get_altered_semitones(
        "C", "VII", {"septima": False, "toggle_calidad": True, "octava_abajo": False}
    ) == [11, 15, 18]


def test_altered_semitones_toggle_minor_grade_with_seventh_uses_major():
    # Grado II (Dm) con toggle -> mayor, y la séptima usa la calidad toggleada
    # (séptima mayor +11): D, F#, A, C#.
    assert get_altered_semitones(
        "C", "II", {"septima": True, "toggle_calidad": True, "octava_abajo": False}
    ) == [2, 6, 9, 13]


def test_altered_chord_name_toggle_minor_grade_to_major():
    assert get_altered_chord_name(
        "C", "II", {"septima": False, "toggle_calidad": True, "octava_abajo": False}
    ) == "D"


def test_altered_chord_name_toggle_dim_grade_to_major():
    assert get_altered_chord_name(
        "C", "VII", {"septima": False, "toggle_calidad": True, "octava_abajo": False}
    ) == "B"


def test_altered_chord_name_toggle_minor_grade_with_seventh():
    assert get_altered_chord_name(
        "C", "II", {"septima": True, "toggle_calidad": True, "octava_abajo": False}
    ) == "D7"
```

- [ ] **Step 2: Correr los tests para verificar que fallan**

Run: `.venv/bin/python -m pytest tests/test_config.py -q`
Expected: FAIL. Los tests renombrados fallan porque `_effective_quality` aún lee `"menor"` (así que `toggle_calidad` no tiene efecto y, p.ej., `test_altered_semitones_forced_minor` sobre grado I espera `[0,3,7]` pero obtiene `[0,4,7]`); los nuevos tests de grado menor/dim también fallan.

- [ ] **Step 3: Implementar el toggle en config.py**

En `config.py`, reemplazar `_effective_quality`, que hoy es:

```python
def _effective_quality(degree_index, alteraciones):
    """Calidad efectiva del acorde: 'm' si el meñique fuerza menor, si no la
    calidad diatónica del grado."""
    if alteraciones.get("menor", False):
        return "m"
    return MAJOR_QUALITIES[degree_index]
```

por:

```python
def _effective_quality(degree_index, alteraciones):
    """Calidad efectiva del acorde. Con el toggle del meñique, invierte la
    calidad diatónica: menor -> mayor; mayor o dim -> menor."""
    quality = MAJOR_QUALITIES[degree_index]
    if alteraciones.get("toggle_calidad", False):
        return "" if quality == "m" else "m"
    return quality
```

- [ ] **Step 4: Correr los tests para verificar que pasan**

Run: `.venv/bin/python -m pytest tests/test_config.py -q`
Expected: PASS (todos los tests de test_config.py, incluidos los 6 nuevos).

- [ ] **Step 5: Commit**

```bash
git add config.py tests/test_config.py
git commit -m "feat: menique togglea mayor/menor en vez de forzar menor"
```

Terminá el mensaje con una línea en blanco y luego:
`Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>`

---

## Task 2: Renombrar la clave en main.py

**Files:**

- Modify: `main.py`

READ `main.py` primero para confirmar la indentación real (init por frame a 8 espacios; el dict de la rama derecha dentro del `for`, a 20 espacios el contenido).

- [ ] **Step 1: Renombrar la clave en el init por frame**

La línea actual (8 espacios) es:

```python
        alteraciones = {"septima": False, "menor": False, "octava_abajo": False}
```

Cambiarla por:

```python
        alteraciones = {"septima": False, "toggle_calidad": False, "octava_abajo": False}
```

- [ ] **Step 2: Renombrar la clave en la rama de la mano derecha**

El bloque actual es:

```python
                    alteraciones = {
                        "septima": estado_dedos[1] == 1,
                        "menor": estado_dedos[4] == 1,
                        "octava_abajo": estado_dedos[0] == 1,
                    }
```

Cambiarlo por:

```python
                    alteraciones = {
                        "septima": estado_dedos[1] == 1,
                        "toggle_calidad": estado_dedos[4] == 1,
                        "octava_abajo": estado_dedos[0] == 1,
                    }
```

- [ ] **Step 3: Verificar validez, que no queda la clave vieja, y correr la suite**

Run: `.venv/bin/python -c "import ast; ast.parse(open('main.py').read()); print('ok')"`
Expected: imprime `ok`.

Run: `grep -n '"menor"' main.py`
Expected: SIN resultados (la clave vieja ya no aparece en main.py).

Run: `.venv/bin/python -m pytest -q`
Expected: PASS (config, synth, audio_engine, hand_utils).

- [ ] **Step 4: Verificación manual con cámara y audio**

Run: `.venv/bin/python main.py`
Expected:

- Con la mano izquierda en el grado I (C mayor) y la derecha presente, levantar el meñique cambia el banner a `I - Cm` y suena menor (igual que antes: mayor→menor).
- Con la mano izquierda en el grado II (Dm) y el meñique levantado, el banner ahora muestra `II - D` y suena MAYOR (antes mostraba `II - Dm`). Este es el comportamiento nuevo: menor→mayor.
- Con el grado VII (Bdim) y el meñique, el banner muestra `VII - B` (mayor).
- Bajar el meñique vuelve a la calidad diatónica del grado.
- El índice (séptima) y el pulgar (octava abajo) siguen funcionando como antes, combinables con el meñique.
- `ESC` cierra la ventana.

- [ ] **Step 5: Commit**

```bash
git add main.py
git commit -m "refactor: renombrar flag menor a toggle_calidad en main.py"
```

Terminá el mensaje con el trailer `Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>` (línea en blanco antes).

---

## Notas de verificación final

- Tests puros: `.venv/bin/python -m pytest -q` (Task 1 cubre el toggle; Task 2 re-corre la suite tras el rename).
- El comportamiento con cámara + audio se valida manualmente en Task 2, Step 4.
- Orden importante: Task 1 (config + tests) antes que Task 2 (main.py), porque tras Task 1 los tests ya pasan con la clave nueva; main.py todavía escribe `"menor"` entre Task 1 y Task 2, pero como main.py no tiene tests automáticos, la suite queda verde en el medio. La app en vivo recién queda coherente tras Task 2.
