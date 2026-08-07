# Audio base: que el acorde suene con el synth — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reproducir con el synth el acorde que selecciona la mano izquierda, disparándolo una vez cada vez que el acorde cambia, sin bloquear el loop de video.

**Architecture:** Tres capas. `config.py` agrega `get_chord_semitones` (tríada en semitonos, paralela a `get_chord`). `synth.py` agrega `note_frequency` y `build_chord` (funciones puras que arman el buffer del acorde con senos + envelope ADSR). `main.py` detecta el cambio de acorde y llama `sd.play(...)` sin `sd.wait()`, envuelto en try/except.

**Tech Stack:** Python 3.12, numpy, sounddevice, OpenCV, pytest.

---

## File Structure

- `config.py` (modificar): agregar `INTERVALS` y `get_chord_semitones`. No tocar `get_chord`, `NOTES`, etc.
- `synth.py` (modificar): agregar `note_frequency` y `build_chord`. No tocar las funciones existentes ni el bloque `if __name__ == "__main__"`.
- `main.py` (modificar): imports de audio, estado `acorde_sonando`, disparo al cambiar de acorde.
- `tests/test_config.py` (modificar): tests de `get_chord_semitones`.
- `tests/test_synth.py` (crear): tests de `note_frequency` y `build_chord`.

Contexto de datos existente en `config.py` (ya implementado en el sub-proyecto anterior):

- `CHROMATIC = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]`
- `MAJOR_STEPS = [0, 2, 4, 5, 7, 9, 11]`
- `MAJOR_QUALITIES = ["", "m", "m", "", "", "m", "dim"]`
- `ROMAN_DEGREES = ["I","II","III","IV","V","VI","VII"]`
- `get_chord(tonic, degree)` devuelve un string tipo `"Am"`.

Contexto de `synth.py` (ya existente): `sine_tone(frequency=440, duration=1.0, amplitude=0.5, sample_rate=44100)` devuelve un np.array; `apply_envelope(sound, adsr, sample_rate=44100)` con `adsr = [attack_s, decay_s, sustain_level, release_s]`.

---

## Task 1: get_chord_semitones en config.py (TDD)

**Files:**

- Modify: `config.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Escribir los tests que fallan**

Agregar al final de `tests/test_config.py`. Primero, actualizar la línea de import que hoy es `from config import NOTES, ROMAN_DEGREES, get_chord` para que incluya `get_chord_semitones`:

```python
from config import NOTES, ROMAN_DEGREES, get_chord, get_chord_semitones
```

Y agregar estos tests al final del archivo:

```python
def test_chord_semitones_c_major():
    # C mayor: I = C (mayor) -> [0,4,7]; II = Dm -> [2,5,9]; VII = Bdim -> [11,14,17]
    assert get_chord_semitones("C", "I") == [0, 4, 7]
    assert get_chord_semitones("C", "II") == [2, 5, 9]
    assert get_chord_semitones("C", "VII") == [11, 14, 17]


def test_chord_semitones_g_major():
    # G mayor: I = G -> raíz 7, mayor -> [7,11,14]; II = Am -> raíz 9, menor -> [9,12,16]
    assert get_chord_semitones("G", "I") == [7, 11, 14]
    assert get_chord_semitones("G", "II") == [9, 12, 16]


def test_chord_semitones_unknown_degree_returns_none():
    assert get_chord_semitones("C", "VIII") is None
```

- [ ] **Step 2: Correr los tests para verificar que fallan**

Run: `.venv/bin/python -m pytest tests/test_config.py -q`
Expected: FAIL con `ImportError: cannot import name 'get_chord_semitones'`.

- [ ] **Step 3: Implementar en config.py**

Agregar al final de `config.py`:

```python
# Semitonos de la tríada según la calidad del acorde
INTERVALS = {"": [0, 4, 7], "m": [0, 3, 7], "dim": [0, 3, 6]}


def get_chord_semitones(tonic, degree):
    """Devuelve los 3 semitonos absolutos (desde C) de la tríada del acorde,
    o None si el grado no es válido.

    Ej: get_chord_semitones("C", "II") -> [2, 5, 9] (Dm = D, F, A).
    """
    if degree not in ROMAN_DEGREES:
        return None
    i = ROMAN_DEGREES.index(degree)
    root_index = (CHROMATIC.index(tonic) + MAJOR_STEPS[i]) % 12
    quality = MAJOR_QUALITIES[i]
    return [root_index + s for s in INTERVALS[quality]]
```

- [ ] **Step 4: Correr los tests para verificar que pasan**

Run: `.venv/bin/python -m pytest tests/test_config.py -q`
Expected: PASS (todos los tests de test_config.py pasan).

- [ ] **Step 5: Commit**

```bash
git add config.py tests/test_config.py
git commit -m "feat: add get_chord_semitones for chord triad semitones"
```

Recordá terminar el mensaje de commit con una línea en blanco y luego:
`Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>`

---

## Task 2: note_frequency en synth.py (TDD)

**Files:**

- Modify: `synth.py`
- Test: `tests/test_synth.py`

- [ ] **Step 1: Escribir el test que falla**

Crear `tests/test_synth.py` con este contenido:

```python
import pytest

from synth import note_frequency


def test_a_is_440():
    assert note_frequency(9) == pytest.approx(440.0)


def test_a_one_octave_up_is_880():
    assert note_frequency(21) == pytest.approx(880.0)


def test_c_is_261_63():
    assert note_frequency(0) == pytest.approx(261.63, abs=0.01)
```

- [ ] **Step 2: Correr el test para verificar que falla**

Run: `.venv/bin/python -m pytest tests/test_synth.py -q`
Expected: FAIL con `ImportError: cannot import name 'note_frequency'`.

- [ ] **Step 3: Implementar en synth.py**

Agregar a `synth.py` (después de `sine_tone`, antes de `apply_envelope` está bien; el orden no importa mientras quede a nivel de módulo):

```python
def note_frequency(semitone):
    """Convierte un semitono absoluto (desde C) a frecuencia en Hz.

    A (semitono 9) -> 440 Hz. C (semitono 0) -> ~261.63 Hz.
    """
    return 440.0 * 2 ** ((semitone - 9) / 12)
```

- [ ] **Step 4: Correr el test para verificar que pasa**

Run: `.venv/bin/python -m pytest tests/test_synth.py -q`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add synth.py tests/test_synth.py
git commit -m "feat: add note_frequency to convert semitone to Hz"
```

Recordá el trailer `Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>` (línea en blanco antes).

---

## Task 3: build_chord en synth.py (TDD)

**Files:**

- Modify: `synth.py`
- Test: `tests/test_synth.py`

- [ ] **Step 1: Escribir los tests que fallan**

Actualizar el import de `tests/test_synth.py` (hoy `from synth import note_frequency`) a:

```python
from synth import note_frequency, build_chord
```

Y agregar estos tests al final de `tests/test_synth.py`:

```python
def test_build_chord_buffer_length():
    buffer = build_chord([0, 4, 7], duration=0.6, sample_rate=44100)
    assert len(buffer) == int(0.6 * 44100)


def test_build_chord_does_not_clip():
    buffer = build_chord([0, 4, 7], duration=0.6, amplitude=0.4, sample_rate=44100)
    assert abs(buffer).max() <= 1.0
```

- [ ] **Step 2: Correr los tests para verificar que fallan**

Run: `.venv/bin/python -m pytest tests/test_synth.py -q`
Expected: FAIL con `ImportError: cannot import name 'build_chord'`.

- [ ] **Step 3: Implementar en synth.py**

Agregar a `synth.py` (a nivel de módulo, después de `note_frequency` y `apply_envelope`, ya que usa ambas más `sine_tone`):

```python
def build_chord(semitones, duration=0.6, amplitude=0.4, sample_rate=44100):
    """Construye el buffer de audio de un acorde (tríada) a partir de una lista
    de semitonos absolutos. Suma un sine_tone por nota (amplitud repartida) y
    aplica un envelope ADSR suave para evitar clicks.
    """
    per_note_amplitude = amplitude / len(semitones)
    mix = sum(
        sine_tone(note_frequency(s), duration, per_note_amplitude, sample_rate)
        for s in semitones
    )
    return apply_envelope(mix, [0.05, 0.1, 0.7, 0.15], sample_rate)
```

- [ ] **Step 4: Correr los tests para verificar que pasan**

Run: `.venv/bin/python -m pytest tests/test_synth.py -q`
Expected: PASS (5 passed).

- [ ] **Step 5: Commit**

```bash
git add synth.py tests/test_synth.py
git commit -m "feat: add build_chord to synthesize a triad buffer"
```

Recordá el trailer `Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>` (línea en blanco antes).

---

## Task 4: Disparar el audio desde main.py

**Files:**

- Modify: `main.py`

READ `main.py` primero. El loop está dentro de un bloque `with HandLandmarker.create_from_options(options) as landmarker:`, así que el código de inicialización pre-loop va con 4 espacios y el cuerpo del loop con 8 espacios. Verificar la indentación real antes de editar.

- [ ] **Step 1: Agregar los imports de audio**

En `main.py`, en la zona de imports de arriba del archivo:

- Junto a los otros `import` de librerías (después de `import cv2`), agregar:

```python
import sounddevice as sd
```

- La línea de import de config, que hoy es:

```python
from config import CHROMATIC, HAND_CONNECTIONS, get_note, get_chord
```

cambiarla por:

```python
from config import CHROMATIC, HAND_CONNECTIONS, get_note, get_chord, get_chord_semitones
```

- Y agregar el import del synth (debajo del import de hand_utils o de config, a nivel de módulo):

```python
from synth import build_chord
```

- [ ] **Step 2: Inicializar el estado `acorde_sonando`**

Justo donde ya se inicializa `tonic_index = 0  # 0 = C mayor` (antes del `while True:`, indentación 4 espacios), agregar en la línea siguiente:

```python
    acorde_sonando = None
```

- [ ] **Step 3: Disparar el audio al cambiar de acorde**

El bloque actual del banner superior es:

```python
        if grado_actual:
            acorde = get_chord(CHROMATIC[tonic_index], grado_actual)
            texto_label = f"Nota Actual: {grado_actual} - {acorde}"
        else:
            texto_label = "Nota Actual: Ninguna"
```

Reemplazarlo por:

```python
        if grado_actual:
            acorde = get_chord(CHROMATIC[tonic_index], grado_actual)
            texto_label = f"Nota Actual: {grado_actual} - {acorde}"
            if acorde != acorde_sonando:
                semitonos = get_chord_semitones(CHROMATIC[tonic_index], grado_actual)
                try:
                    sd.play(build_chord(semitonos), samplerate=44100)
                except Exception as e:
                    print(f"Audio no disponible: {e}")
                acorde_sonando = acorde
        else:
            texto_label = "Nota Actual: Ninguna"
            acorde_sonando = None
```

- [ ] **Step 4: Verificar que main.py es válido y que los tests siguen pasando**

Run: `.venv/bin/python -c "import ast; ast.parse(open('main.py').read()); print('ok')"`
Expected: imprime `ok`.

Run: `.venv/bin/python -m pytest -q`
Expected: PASS (todos los tests de config y synth pasan; main.py no tiene tests automáticos).

- [ ] **Step 5: Verificación manual con cámara y audio**

Run: `.venv/bin/python main.py`
Expected:

- Al hacer con la mano izquierda el gesto del grado I en C mayor, suena el acorde de C (Do mayor) una vez y el banner muestra `Nota Actual: I - C`.
- Mantener el mismo gesto NO re-dispara el sonido (suena una sola vez).
- Cambiar a otro grado (ej. IV) dispara el acorde nuevo y corta el anterior.
- Soltar la mano y volver a hacer el mismo grado vuelve a sonar.
- Cambiar la escala con `[`/`]` mientras se mantiene el gesto dispara el nuevo acorde.
- Si no hay dispositivo de audio, la app no se cae: sigue el video y aparece `Audio no disponible: ...` en consola.
- `ESC` cierra la ventana.

- [ ] **Step 6: Commit**

```bash
git add main.py
git commit -m "feat: play the detected chord when it changes"
```

Recordá el trailer `Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>` (línea en blanco antes).

---

## Notas de verificación final

- Tests puros: `.venv/bin/python -m pytest -q` (Tasks 1-3, y re-corrida en Task 4).
- La reproducción real de audio se valida manualmente en Task 4, Step 5, porque requiere cámara + dispositivo de audio.
