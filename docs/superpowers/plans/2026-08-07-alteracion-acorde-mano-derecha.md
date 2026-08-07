# Alteración del acorde con la mano derecha — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Usar los dedos de la mano derecha para alterar el acorde: índice agrega séptima (según calidad), meñique fuerza tríada menor, pulgar baja una octava; el nombre y el sonido reflejan la alteración.

**Architecture:** `config.py` agrega `SEVENTHS`, `get_altered_semitones` y `get_altered_chord_name` (paralelas a `get_chord_semitones`/`get_chord`), aplicando las alteraciones en orden fijo: calidad → séptima → octava abajo. `main.py` lee los dedos de la mano derecha en un dict `alteraciones` y usa las funciones alteradas en el disparo del acorde.

**Tech Stack:** Python 3.12, OpenCV, MediaPipe, numpy, sounddevice, pytest.

---

## File Structure

- `config.py` (modificar): agregar `SEVENTHS`, `get_altered_semitones`, `get_altered_chord_name`. No tocar `get_chord`, `get_chord_semitones`, `INTERVALS` ni otros símbolos.
- `main.py` (modificar): import de las funciones alteradas, estado `alteraciones` por frame, lectura de dedos en la rama de la mano derecha, y uso de las funciones alteradas en el disparo.
- `tests/test_config.py` (modificar): tests de las dos funciones alteradas.

Contexto existente en `config.py`:

- `CHROMATIC`, `MAJOR_STEPS = [0,2,4,5,7,9,11]`, `MAJOR_QUALITIES = ["","m","m","","","m","dim"]`, `ROMAN_DEGREES = ["I".."VII"]`.
- `INTERVALS = {"": [0,4,7], "m": [0,3,7], "dim": [0,3,6]}`.
- `get_chord_semitones(tonic, degree)` devuelve `[root+s for s in INTERVALS[quality]]`.

Contexto existente en `main.py`:

- La mano derecha (`handedness_label == "Right"`) hoy solo hace `volumen_actual = height_to_volume(hand_landmarks[0].y)`.
- `get_finger_position(hand_landmarks, handedness_label)` (de `hand_utils`) devuelve la tupla `(pulgar, índice, medio, anular, meñique)`.
- El disparo hoy usa `get_chord(...)` para el nombre y `get_chord_semitones(...)` para el sonido.

---

## Task 1: get_altered_semitones en config.py (TDD)

**Files:**

- Modify: `config.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Escribir los tests que fallan**

Actualizar la línea de import de `tests/test_config.py`. Hoy es:

```python
from config import NOTES, ROMAN_DEGREES, get_chord, get_chord_semitones
```

Cambiarla por:

```python
from config import (
    NOTES,
    ROMAN_DEGREES,
    get_chord,
    get_chord_semitones,
    get_altered_semitones,
)
```

Agregar estos tests al final de `tests/test_config.py`:

```python
NO_ALT = {"septima": False, "menor": False, "octava_abajo": False}


def test_altered_semitones_no_alterations_matches_base():
    assert get_altered_semitones("C", "I", NO_ALT) == get_chord_semitones("C", "I")
    assert get_altered_semitones("C", "II", NO_ALT) == get_chord_semitones("C", "II")


def test_altered_semitones_seventh_by_quality():
    # C mayor I (mayor) -> séptima mayor +11
    assert get_altered_semitones(
        "C", "I", {"septima": True, "menor": False, "octava_abajo": False}
    ) == [0, 4, 7, 11]
    # C mayor II (Dm, menor) -> séptima menor +10
    assert get_altered_semitones(
        "C", "II", {"septima": True, "menor": False, "octava_abajo": False}
    ) == [2, 5, 9, 12]
    # C mayor VII (Bdim) -> séptima disminuida +9
    assert get_altered_semitones(
        "C", "VII", {"septima": True, "menor": False, "octava_abajo": False}
    ) == [11, 14, 17, 20]


def test_altered_semitones_forced_minor():
    assert get_altered_semitones(
        "C", "I", {"septima": False, "menor": True, "octava_abajo": False}
    ) == [0, 3, 7]


def test_altered_semitones_octave_down():
    assert get_altered_semitones(
        "C", "I", {"septima": False, "menor": False, "octava_abajo": True}
    ) == [-12, -8, -5]


def test_altered_semitones_minor_plus_seventh_uses_forced_quality():
    # menor forzado -> séptima menor (+10), no la mayor del grado I
    assert get_altered_semitones(
        "C", "I", {"septima": True, "menor": True, "octava_abajo": False}
    ) == [0, 3, 7, 10]


def test_altered_semitones_unknown_degree_returns_none():
    assert get_altered_semitones("C", "VIII", NO_ALT) is None
```

- [ ] **Step 2: Correr los tests para verificar que fallan**

Run: `.venv/bin/python -m pytest tests/test_config.py -q`
Expected: FAIL con `ImportError: cannot import name 'get_altered_semitones'`.

- [ ] **Step 3: Implementar en config.py**

Agregar al final de `config.py`:

```python
# Séptima a agregar según la calidad efectiva de la tríada
SEVENTHS = {"": 11, "m": 10, "dim": 9}


def _effective_quality(degree_index, alteraciones):
    """Calidad efectiva del acorde: 'm' si el meñique fuerza menor, si no la
    calidad diatónica del grado."""
    if alteraciones["menor"]:
        return "m"
    return MAJOR_QUALITIES[degree_index]


def get_altered_semitones(tonic, degree, alteraciones):
    """Semitonos del acorde con las alteraciones de la mano derecha aplicadas,
    o None si el grado es inválido.

    Orden: calidad (menor forzado) -> séptima -> octava abajo.
    """
    if degree not in ROMAN_DEGREES:
        return None
    i = ROMAN_DEGREES.index(degree)
    root_index = (CHROMATIC.index(tonic) + MAJOR_STEPS[i]) % 12
    quality = _effective_quality(i, alteraciones)
    notas = [root_index + s for s in INTERVALS[quality]]
    if alteraciones["septima"]:
        notas.append(root_index + SEVENTHS[quality])
    if alteraciones["octava_abajo"]:
        notas = [n - 12 for n in notas]
    return notas
```

- [ ] **Step 4: Correr los tests para verificar que pasan**

Run: `.venv/bin/python -m pytest tests/test_config.py -q`
Expected: PASS (todos los tests de test_config.py pasan).

- [ ] **Step 5: Commit**

```bash
git add config.py tests/test_config.py
git commit -m "feat: add get_altered_semitones for right-hand chord alterations"
```

Terminá el mensaje con una línea en blanco y luego:
`Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>`

---

## Task 2: get_altered_chord_name en config.py (TDD)

**Files:**

- Modify: `config.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Escribir los tests que fallan**

Actualizar la línea de import de `tests/test_config.py`, que ahora es:

```python
from config import (
    NOTES,
    ROMAN_DEGREES,
    get_chord,
    get_chord_semitones,
    get_altered_semitones,
)
```

Agregar `get_altered_chord_name` a la lista de imports:

```python
from config import (
    NOTES,
    ROMAN_DEGREES,
    get_chord,
    get_chord_semitones,
    get_altered_semitones,
    get_altered_chord_name,
)
```

Agregar estos tests al final de `tests/test_config.py`:

```python
def test_altered_chord_name_no_alterations():
    assert get_altered_chord_name("C", "I", NO_ALT) == "C"
    assert get_altered_chord_name("C", "II", NO_ALT) == "Dm"


def test_altered_chord_name_seventh():
    assert get_altered_chord_name(
        "C", "I", {"septima": True, "menor": False, "octava_abajo": False}
    ) == "C7"
    assert get_altered_chord_name(
        "C", "VII", {"septima": True, "menor": False, "octava_abajo": False}
    ) == "Bdim7"


def test_altered_chord_name_forced_minor():
    assert get_altered_chord_name(
        "C", "I", {"septima": False, "menor": True, "octava_abajo": False}
    ) == "Cm"


def test_altered_chord_name_minor_plus_seventh():
    assert get_altered_chord_name(
        "C", "I", {"septima": True, "menor": True, "octava_abajo": False}
    ) == "Cm7"


def test_altered_chord_name_octave_down_does_not_change_name():
    assert get_altered_chord_name(
        "C", "I", {"septima": False, "menor": False, "octava_abajo": True}
    ) == "C"


def test_altered_chord_name_unknown_degree_returns_none():
    assert get_altered_chord_name("C", "VIII", NO_ALT) is None
```

- [ ] **Step 2: Correr los tests para verificar que fallan**

Run: `.venv/bin/python -m pytest tests/test_config.py -q`
Expected: FAIL con `ImportError: cannot import name 'get_altered_chord_name'`.

- [ ] **Step 3: Implementar en config.py**

Agregar al final de `config.py` (usa el helper `_effective_quality` de la tarea anterior):

```python
def get_altered_chord_name(tonic, degree, alteraciones):
    """Nombre del acorde alterado para el banner, o None si el grado es inválido.

    Ej: get_altered_chord_name("C", "I", {"septima": True, "menor": True,
    "octava_abajo": False}) -> "Cm7". La octava abajo no cambia el nombre.
    """
    if degree not in ROMAN_DEGREES:
        return None
    i = ROMAN_DEGREES.index(degree)
    root_index = (CHROMATIC.index(tonic) + MAJOR_STEPS[i]) % 12
    quality = _effective_quality(i, alteraciones)
    sufijo = quality
    if alteraciones["septima"]:
        sufijo = sufijo + "7"
    return f"{CHROMATIC[root_index]}{sufijo}"
```

- [ ] **Step 4: Correr los tests para verificar que pasan**

Run: `.venv/bin/python -m pytest tests/test_config.py -q`
Expected: PASS (todos los tests de test_config.py pasan).

- [ ] **Step 5: Commit**

```bash
git add config.py tests/test_config.py
git commit -m "feat: add get_altered_chord_name for altered chord banner text"
```

Terminá el mensaje con una línea en blanco y luego:
`Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>`

---

## Task 3: Leer los dedos de la mano derecha y usar las funciones alteradas en main.py

**Files:**

- Modify: `main.py`

READ `main.py` primero. El loop está dentro de `with HandLandmarker.create_from_options(options) as landmarker:`; init pre-loop 4 espacios, cuerpo del loop 8 espacios, interior del `for idx, hand_landmarks in enumerate(...)` 16 espacios. Verificar la indentación real antes de editar.

- [ ] **Step 1: Actualizar el import de config**

La línea de import de config, que hoy es:

```python
from config import CHROMATIC, HAND_CONNECTIONS, get_note, get_chord, get_chord_semitones
```

cambiarla por:

```python
from config import (
    CHROMATIC,
    HAND_CONNECTIONS,
    get_note,
    get_chord,
    get_chord_semitones,
    get_altered_chord_name,
    get_altered_semitones,
)
```

(`get_chord` y `get_chord_semitones` quedan importados aunque ya no se usen en el disparo; no los elimines en esta tarea para mantener el diff acotado.)

- [ ] **Step 2: Inicializar el estado alteraciones por frame**

La línea que hoy inicializa el volumen por frame es `volumen_actual = 0.0` (8 espacios, junto a `grado_actual = None`). Agregar en la línea siguiente, misma indentación:

```python
        alteraciones = {"septima": False, "menor": False, "octava_abajo": False}
```

- [ ] **Step 3: Leer los dedos en la rama de la mano derecha**

El bloque actual de la mano derecha es:

```python
                elif handedness_label == "Right":
                    volumen_actual = height_to_volume(hand_landmarks[0].y)
```

Reemplazarlo por:

```python
                elif handedness_label == "Right":
                    volumen_actual = height_to_volume(hand_landmarks[0].y)
                    dedos_der = get_finger_position(hand_landmarks, handedness_label)
                    alteraciones = {
                        "septima": dedos_der[1] == 1,
                        "menor": dedos_der[4] == 1,
                        "octava_abajo": dedos_der[0] == 1,
                    }
```

- [ ] **Step 4: Usar las funciones alteradas en el disparo**

El bloque actual del disparo es:

```python
        if grado_actual:
            acorde = get_chord(CHROMATIC[tonic_index], grado_actual)
            texto_label = f"Nota Actual: {grado_actual} - {acorde}"
            if acorde != acorde_sonando:
                semitonos = get_chord_semitones(CHROMATIC[tonic_index], grado_actual)
                try:
                    sd.play(
                        build_chord(semitonos, amplitude=volumen_actual),
                        samplerate=44100,
                    )
                except Exception as e:
                    print(f"Audio no disponible: {e}")
                acorde_sonando = acorde
        else:
            texto_label = "Nota Actual: Ninguna"
            acorde_sonando = None
```

Reemplazar las dos llamadas (`get_chord` → `get_altered_chord_name`, `get_chord_semitones` → `get_altered_semitones`), pasando `alteraciones`:

```python
        if grado_actual:
            acorde = get_altered_chord_name(
                CHROMATIC[tonic_index], grado_actual, alteraciones
            )
            texto_label = f"Nota Actual: {grado_actual} - {acorde}"
            if acorde != acorde_sonando:
                semitonos = get_altered_semitones(
                    CHROMATIC[tonic_index], grado_actual, alteraciones
                )
                try:
                    sd.play(
                        build_chord(semitonos, amplitude=volumen_actual),
                        samplerate=44100,
                    )
                except Exception as e:
                    print(f"Audio no disponible: {e}")
                acorde_sonando = acorde
        else:
            texto_label = "Nota Actual: Ninguna"
            acorde_sonando = None
```

- [ ] **Step 5: Verificar que main.py es válido y que los tests siguen pasando**

Run: `.venv/bin/python -c "import ast; ast.parse(open('main.py').read()); print('ok')"`
Expected: imprime `ok`.

Run: `.venv/bin/python -m pytest -q`
Expected: PASS (todos los tests de config, synth y hand_utils pasan).

- [ ] **Step 6: Verificación manual con cámara y audio**

Run: `.venv/bin/python main.py`
Expected:

- Con la mano izquierda en el grado I (C mayor) y la mano derecha presente arriba (para tener volumen), suena `C` y el banner muestra `Nota Actual: I - C`.
- Levantar el índice de la mano derecha cambia el banner a `I - C7` y re-dispara el acorde con la séptima.
- Levantar el meñique cambia a `I - Cm` (tríada menor) y re-dispara.
- Índice + meñique juntos → `I - Cm7`.
- Levantar el pulgar baja el acorde una octava (mismo nombre `I - C`, sonido más grave); combinado con los otros dedos, baja el acorde alterado.
- Bajar los dedos vuelve al acorde diatónico.
- `ESC` cierra la ventana.

- [ ] **Step 7: Commit**

```bash
git add main.py
git commit -m "feat: alter chord with right hand fingers"
```

Terminá el mensaje con una línea en blanco y luego:
`Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>`

---

## Notas de verificación final

- Tests puros: `.venv/bin/python -m pytest -q` (Tasks 1-2, y re-corrida en Task 3).
- El wiring de los dedos + la UI del nombre alterado se validan manualmente en el Task 3, Step 6, porque requieren cámara + audio.
