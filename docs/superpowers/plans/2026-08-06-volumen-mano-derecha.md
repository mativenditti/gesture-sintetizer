# Volumen con la mano derecha — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Usar la altura de la mano derecha para controlar el volumen del acorde: arriba = fuerte, abajo = suave; sin mano derecha = silencio.

**Architecture:** Una función pura `height_to_volume(y)` en `hand_utils.py` mapea la coordenada `y` de MediaPipe a un volumen. `main.py` lee la altura de la muñeca de la mano derecha en el loop, la muestra en el banner de escala, y pasa el volumen a `build_chord(..., amplitude=...)` en el disparo del acorde.

**Tech Stack:** Python 3.12, OpenCV, MediaPipe, numpy, sounddevice, pytest.

---

## File Structure

- `hand_utils.py` (modificar): agregar `height_to_volume(y)`. No tocar `get_finger_position` ni `get_corrected_handedness`.
- `main.py` (modificar): import de `height_to_volume`, estado `volumen_actual` por frame, rama `elif "Right"`, volumen en el disparo, y `Vol:` en el banner de escala.
- `tests/test_hand_utils.py` (crear): tests de `height_to_volume`.

Contexto existente:

- `hand_utils.py` ya define `get_finger_position(hand_landmarks, handedness_label)` y `get_corrected_handedness(current_result, idx)`.
- `main.py`: el loop recorre las manos; hoy solo la izquierda (`handedness_label == "Left"`) fija `grado_actual`. El disparo del acorde ya usa `build_chord(semitonos)` (amplitud por defecto 0.4). El banner de escala dibuja `escala_label = f"Escala: {CHROMATIC[tonic_index]} mayor  ([ ] cambia)"`.
- `build_chord(semitones, duration=0.6, amplitude=0.4, sample_rate=44100)` en `synth.py`.
- MediaPipe: `hand_landmarks[0]` es la muñeca; `.y` va de 0 (arriba) a 1 (abajo).

---

## Task 1: height_to_volume en hand_utils.py (TDD)

**Files:**

- Modify: `hand_utils.py`
- Test: `tests/test_hand_utils.py`

- [ ] **Step 1: Escribir los tests que fallan**

Crear `tests/test_hand_utils.py` con este contenido:

```python
import pytest

from hand_utils import height_to_volume


def test_top_of_band_is_max_volume():
    assert height_to_volume(0.1) == pytest.approx(0.6)


def test_bottom_of_band_is_min_volume():
    assert height_to_volume(0.9) == pytest.approx(0.05)


def test_center_is_mid_volume():
    assert height_to_volume(0.5) == pytest.approx(0.325)


def test_above_band_clamps_to_max():
    assert height_to_volume(0.0) == pytest.approx(0.6)


def test_below_band_clamps_to_min():
    assert height_to_volume(1.0) == pytest.approx(0.05)
```

- [ ] **Step 2: Correr los tests para verificar que fallan**

Run: `.venv/bin/python -m pytest tests/test_hand_utils.py -q`
Expected: FAIL con `ImportError: cannot import name 'height_to_volume'`.

- [ ] **Step 3: Implementar en hand_utils.py**

Agregar al final de `hand_utils.py`:

```python
def height_to_volume(y):
    """Convierte la altura (coordenada y de MediaPipe, 0=arriba, 1=abajo) en un
    volumen. Banda útil y en [0.1, 0.9] mapeada linealmente a [0.05, 0.6];
    fuera de la banda se recorta. Arriba = fuerte, abajo = suave.
    """
    t = (0.9 - y) / (0.9 - 0.1)
    t = max(0.0, min(1.0, t))
    return 0.05 + t * (0.6 - 0.05)
```

- [ ] **Step 4: Correr los tests para verificar que pasan**

Run: `.venv/bin/python -m pytest tests/test_hand_utils.py -q`
Expected: PASS (5 passed).

- [ ] **Step 5: Commit**

```bash
git add hand_utils.py tests/test_hand_utils.py
git commit -m "feat: add height_to_volume to map hand height to volume"
```

Terminá el mensaje con una línea en blanco y luego:
`Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>`

---

## Task 2: Leer la mano derecha y aplicar el volumen en main.py

**Files:**

- Modify: `main.py`

READ `main.py` primero. El loop está dentro de `with HandLandmarker.create_from_options(options) as landmarker:`; la inicialización pre-loop va con 4 espacios, el cuerpo del loop con 8 espacios, y el interior del `for ... in enumerate(current_result.hand_landmarks)` con 16 espacios. Verificar la indentación real antes de editar.

- [ ] **Step 1: Importar height_to_volume**

La línea de import de hand_utils, que hoy es:

```python
from hand_utils import get_corrected_handedness, get_finger_position
```

cambiarla por:

```python
from hand_utils import get_corrected_handedness, get_finger_position, height_to_volume
```

- [ ] **Step 2: Inicializar volumen_actual por frame**

La línea que hoy inicializa el grado por frame es `grado_actual = None` (8 espacios, justo antes del `if current_result and current_result.hand_landmarks:`). Agregar en la línea siguiente, con la misma indentación:

```python
        volumen_actual = 0.0
```

- [ ] **Step 3: Agregar la rama de la mano derecha**

El bloque actual de detección dentro del `for` de manos es:

```python
                if handedness_label == "Left":
                    grado_detectado = get_note(estado_dedos)
                    if grado_detectado:
                        grado_actual = grado_detectado
```

Reemplazarlo por:

```python
                if handedness_label == "Left":
                    grado_detectado = get_note(estado_dedos)
                    if grado_detectado:
                        grado_actual = grado_detectado
                elif handedness_label == "Right":
                    volumen_actual = height_to_volume(hand_landmarks[0].y)
```

- [ ] **Step 4: Pasar el volumen al disparo del acorde**

El bloque actual del disparo es:

```python
            if acorde != acorde_sonando:
                semitonos = get_chord_semitones(CHROMATIC[tonic_index], grado_actual)
                try:
                    sd.play(build_chord(semitonos), samplerate=44100)
                except Exception as e:
                    print(f"Audio no disponible: {e}")
                acorde_sonando = acorde
```

Reemplazar la llamada a `sd.play(...)` para pasar la amplitud:

```python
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
```

- [ ] **Step 5: Mostrar el volumen en el banner de escala**

El banner de escala hoy es:

```python
        # --- BANNER DE ESCALA (esquina inferior izquierda) ---
        escala_label = f"Escala: {CHROMATIC[tonic_index]} mayor  ([ ] cambia)"
```

Reemplazar esas dos líneas por:

```python
        # --- BANNER DE ESCALA (esquina inferior izquierda) ---
        vol_texto = f"{volumen_actual:.2f}" if volumen_actual > 0.0 else "--"
        escala_label = (
            f"Escala: {CHROMATIC[tonic_index]} mayor  ([ ] cambia)  |  Vol: {vol_texto}"
        )
```

- [ ] **Step 6: Verificar que main.py es válido y que los tests siguen pasando**

Run: `.venv/bin/python -c "import ast; ast.parse(open('main.py').read()); print('ok')"`
Expected: imprime `ok`.

Run: `.venv/bin/python -m pytest -q`
Expected: PASS (todos los tests de config, synth y hand_utils pasan).

- [ ] **Step 7: Verificación manual con cámara y audio**

Run: `.venv/bin/python main.py`
Expected:

- Con solo la mano izquierda haciendo un gesto de grado, el banner muestra `Vol: --` y NO se escucha el acorde (silencio).
- Al agregar la mano derecha arriba del frame, el banner muestra un `Vol:` alto (cerca de 0.60) y el acorde suena fuerte.
- Bajar la mano derecha reduce el `Vol:` mostrado (hacia 0.05) y el próximo acorde suena más suave.
- El volumen aplica al próximo acorde: mover la mano derecha mientras se mantiene el mismo gesto NO cambia el acorde que ya sonó; cambiar de grado dispara con el volumen nuevo.
- `ESC` cierra la ventana.

- [ ] **Step 8: Commit**

```bash
git add main.py
git commit -m "feat: control chord volume with right hand height"
```

Terminá el mensaje con una línea en blanco y luego:
`Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>`

---

## Notas de verificación final

- Tests puros: `.venv/bin/python -m pytest -q` (Task 1, y re-corrida en Task 2).
- El wiring de la mano derecha + la UI se validan manualmente en el Task 2, Step 7, porque requieren cámara + audio.
