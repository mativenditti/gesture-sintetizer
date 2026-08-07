# Audio sostenido + volumen en vivo (motor de stream) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reemplazar el audio one-shot por un motor de stream continuo que sostiene el acorde mientras la mano izquierda mantiene un grado, ajusta el volumen en vivo con la mano derecha, y suaviza los cambios (rampa de ganancia + crossfade de acordes).

**Architecture:** Una función pura `render_block` (osciladores por fase + rampa de ganancia + crossfade) sintetiza cada bloque de audio sin tocar sounddevice, y se testea aislada. Una clase `AudioEngine` en `audio_engine.py` abre un `sd.OutputStream`, mantiene el estado de osciladores entre bloques, y expone `set_chord`/`set_volume`/`start`/`stop`. `main.py` deja de usar `sd.play`/`build_chord` y empuja estado al engine.

**Tech Stack:** Python 3.12, numpy, sounddevice, OpenCV, MediaPipe, pytest, threading.

---

## File Structure

- `audio_engine.py` (crear): función pura `render_block` + clase `AudioEngine`. Única responsabilidad: producir audio continuo a partir de un acorde y un volumen objetivo.
- `synth.py` (modificar): eliminar `build_chord` (ya no se usa). Mantener `note_frequency`, `sine_tone`, `apply_envelope`, etc.
- `main.py` (modificar): crear/arrancar/detener el engine; `set_chord` al cambiar, `set_volume` cada frame; quitar el uso de `build_chord`/`sd.play`.
- `tests/test_audio_engine.py` (crear): tests puros de `render_block`.
- `tests/test_synth.py` (modificar): quitar los 2 tests de `build_chord`.

Contexto existente:

- `synth.py` tiene `note_frequency(semitone)` → Hz (se reutiliza), y `build_chord(...)` (se elimina).
- `config.py` tiene `get_altered_chord_name` / `get_altered_semitones`.
- `main.py`: el disparo hoy hace `sd.play(build_chord(semitonos, amplitude=volumen_actual), samplerate=44100)` dentro de `if acorde != acorde_sonando:`; usa `import sounddevice as sd` y `from synth import build_chord`.
- Patrón de concurrencia ya presente en `main.py`: `result_lock = threading.Lock()` protegiendo `latest_detection_result`.

---

## Task 1: render_block — osciladores por fase (TDD)

**Files:**

- Create: `audio_engine.py`
- Test: `tests/test_audio_engine.py`

Esta tarea implementa el núcleo: generar un bloque de senos sumados manteniendo la fase, con ganancia constante (sin rampa ni crossfade todavía — se agregan en las tareas siguientes).

- [ ] **Step 1: Escribir los tests que fallan**

Crear `tests/test_audio_engine.py`:

```python
import numpy as np
import pytest

from audio_engine import render_block


def test_render_block_length_and_type():
    block, phases = render_block([440.0], [0.0], gain=1.0, frames=100, sample_rate=44100)
    assert len(block) == 100
    assert len(phases) == 1


def test_render_block_empty_freqs_is_silence():
    block, phases = render_block([], [], gain=1.0, frames=100, sample_rate=44100)
    assert np.all(block == 0.0)
    assert phases == []


def test_render_block_phase_continuity():
    # Dos bloques consecutivos con la misma frecuencia deben empalmar:
    # la fase devuelta por el primero es la fase inicial del segundo.
    freqs = [440.0]
    block1, phases1 = render_block(freqs, [0.0], gain=1.0, frames=64, sample_rate=44100)
    block2, phases2 = render_block(freqs, phases1, gain=1.0, frames=64, sample_rate=44100)
    # La primera muestra del bloque 2 es sin(phases1[0]); reconstruimos y comparamos.
    expected_first = np.sin(phases1[0])
    assert block2[0] == pytest.approx(expected_first, abs=1e-6)


def test_render_block_does_not_clip():
    block, _ = render_block(
        [261.63, 329.63, 392.0], [0.0, 0.0, 0.0], gain=1.0, frames=512, sample_rate=44100
    )
    assert np.abs(block).max() <= 1.0
```

- [ ] **Step 2: Correr los tests para verificar que fallan**

Run: `.venv/bin/python -m pytest tests/test_audio_engine.py -q`
Expected: FAIL con `ImportError: cannot import name 'render_block'`.

- [ ] **Step 3: Implementar render_block en audio_engine.py**

Crear `audio_engine.py`:

```python
import numpy as np


def render_block(freqs, phases, gain, frames, sample_rate):
    """Sintetiza un bloque de `frames` muestras sumando un seno por frecuencia,
    manteniendo la fase entre bloques.

    Devuelve (block, new_phases):
    - block: np.ndarray de `frames` muestras (float), amplitud repartida entre
      las notas y escalada por `gain`.
    - new_phases: lista de fases finales (una por frecuencia) para el próximo bloque.

    Con `freqs` vacío devuelve silencio (ceros) y fases vacías.
    """
    block = np.zeros(frames, dtype=np.float64)
    if not freqs:
        return block, []

    new_phases = []
    n = len(freqs)
    for f, ph in zip(freqs, phases):
        # ángulos por muestra: ph + 2π f t, con t = 1..frames muestras
        t = np.arange(1, frames + 1)
        angles = ph + 2.0 * np.pi * f * t / sample_rate
        block += np.sin(angles)
        new_phases.append(float(angles[-1] % (2.0 * np.pi)))

    block *= gain / n
    return block, new_phases
```

- [ ] **Step 4: Correr los tests para verificar que pasan**

Run: `.venv/bin/python -m pytest tests/test_audio_engine.py -q`
Expected: PASS (4 passed).

- [ ] **Step 5: Commit**

```bash
git add audio_engine.py tests/test_audio_engine.py
git commit -m "feat: add render_block with phase-continuous oscillators"
```

Terminá el mensaje con una línea en blanco y luego:
`Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>`

---

## Task 2: Rampa de ganancia y crossfade en render_block (TDD)

**Files:**

- Modify: `audio_engine.py`
- Test: `tests/test_audio_engine.py`

Se extiende `render_block` para (a) rampar la ganancia desde `gain` hacia `target_gain` a lo largo del bloque, y (b) mezclar un acorde saliente con un peso de crossfade que decae. Devuelve además el gain final alcanzado.

- [ ] **Step 1: Escribir los tests que fallan**

Agregar a `tests/test_audio_engine.py`:

```python
def test_render_block_gain_ramp_moves_toward_target():
    # Partiendo de gain 0 hacia target 1.0, el gain final sube pero no se pasa.
    _, _, gain_out = render_block_v2(
        [440.0], [0.0], gain=0.0, target_gain=1.0, frames=64, sample_rate=44100,
        ramp_per_block=0.5,
    )
    assert 0.0 < gain_out <= 1.0


def test_render_block_gain_ramp_reaches_target_eventually():
    gain = 0.0
    phases = [0.0]
    for _ in range(50):
        _, phases, gain = render_block_v2(
            [440.0], phases, gain=gain, target_gain=0.5, frames=64, sample_rate=44100,
            ramp_per_block=0.5,
        )
    assert gain == pytest.approx(0.5, abs=1e-3)


def test_render_block_crossfade_outgoing_decays():
    # Con acorde saliente y peso que decae, su aporte tiende a 0.
    block, _, _ = render_block_v2(
        [], [], gain=1.0, target_gain=1.0, frames=128, sample_rate=44100,
        out_freqs=[440.0], out_phases=[0.0], out_weight=0.0,
    )
    # out_weight 0 => el saliente no aporta; con freqs actuales vacías => silencio.
    assert np.abs(block).max() == pytest.approx(0.0, abs=1e-9)
```

- [ ] **Step 2: Correr los tests para verificar que fallan**

Run: `.venv/bin/python -m pytest tests/test_audio_engine.py -q`
Expected: FAIL con `NameError`/`ImportError` sobre `render_block_v2`.

- [ ] **Step 3: Implementar render_block_v2 en audio_engine.py**

Nota: mantener `render_block` (Task 1) como el sintetizador base de un solo acorde, y construir `render_block_v2` encima para gain-ramp + crossfade. Agregar a `audio_engine.py`:

```python
def render_block_v2(
    freqs,
    phases,
    gain,
    target_gain,
    frames,
    sample_rate,
    ramp_per_block=0.5,
    out_freqs=None,
    out_phases=None,
    out_weight=0.0,
):
    """Sintetiza un bloque con rampa de ganancia y crossfade opcional.

    - Rampa: el gain se mueve hacia target_gain una fracción `ramp_per_block`
      del faltante por bloque; el bloque usa el gain final alcanzado.
    - Crossfade: si hay `out_freqs` (acorde saliente), se mezcla su bloque
      escalado por `out_weight` (0..1). El acorde actual usa peso 1.

    Devuelve (block, new_phases, gain_out). `new_phases` corresponde al acorde
    actual (`freqs`). Las fases del saliente no se devuelven (el saliente se
    descarta cuando out_weight llega a 0, gestionado por el AudioEngine).
    """
    gain_out = gain + (target_gain - gain) * ramp_per_block
    block, new_phases = render_block(freqs, phases, gain_out, frames, sample_rate)
    if out_freqs:
        out_block, _ = render_block(out_freqs, out_phases, gain_out, frames, sample_rate)
        block = block + out_block * out_weight
    return block, new_phases, gain_out
```

- [ ] **Step 4: Correr los tests para verificar que pasan**

Run: `.venv/bin/python -m pytest tests/test_audio_engine.py -q`
Expected: PASS (7 passed).

- [ ] **Step 5: Commit**

```bash
git add audio_engine.py tests/test_audio_engine.py
git commit -m "feat: add gain ramp and crossfade to block rendering"
```

Terminá el mensaje con el trailer `Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>` (línea en blanco antes).

---

## Task 3: Clase AudioEngine (stream + estado compartido)

**Files:**

- Modify: `audio_engine.py`

Esta tarea envuelve la lógica pura en un `sd.OutputStream`. No hay tests automáticos del stream real (requiere dispositivo); la lógica ya está cubierta por Tasks 1-2. Se valida con un smoke test de import + instanciación sin arrancar el stream.

- [ ] **Step 1: Implementar la clase AudioEngine**

Agregar a `audio_engine.py` (arriba, junto al import de numpy, agregar `import threading` y `import sounddevice as sd`):

```python
class AudioEngine:
    """Motor de audio de stream continuo. main.py empuja estado con
    set_chord/set_volume; el callback sintetiza en tiempo real."""

    def __init__(self, sample_rate=44100, crossfade_ms=50, volume_ramp_ms=20):
        self.sample_rate = sample_rate
        self._lock = threading.Lock()
        # estado objetivo (escrito por video)
        self._target_freqs = []
        self._target_volume = 0.0
        # estado del callback (solo hilo de audio)
        self._phases = []
        self._gain = 0.0
        self._out_freqs = []
        self._out_phases = []
        self._out_weight = 0.0
        # cuánto decae el crossfade por bloque (aprox blocksize/crossfade)
        self._crossfade_decay = 0.2
        self._ramp_per_block = 0.5
        self._stream = None
        self._active = False

    def start(self):
        self._stream = sd.OutputStream(
            samplerate=self.sample_rate,
            channels=1,
            callback=self._callback,
        )
        self._stream.start()
        self._active = True

    def stop(self):
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        self._active = False

    def set_chord(self, semitones):
        from synth import note_frequency

        freqs = []
        if semitones:
            freqs = [note_frequency(s) for s in semitones]
        with self._lock:
            self._target_freqs = freqs

    def set_volume(self, v):
        with self._lock:
            self._target_volume = float(v)

    def _callback(self, outdata, frames, time_info, status):
        with self._lock:
            target_freqs = list(self._target_freqs)
            target_volume = self._target_volume

        # ¿cambió el acorde? -> iniciar crossfade
        if target_freqs != self._current_freqs():
            self._out_freqs = self._cur_freqs
            self._out_phases = self._phases
            self._out_weight = 1.0
            self._cur_freqs = target_freqs
            self._phases = [0.0] * len(target_freqs)

        block, self._phases, self._gain = render_block_v2(
            self._cur_freqs,
            self._phases,
            self._gain,
            target_volume,
            frames,
            self.sample_rate,
            ramp_per_block=self._ramp_per_block,
            out_freqs=self._out_freqs,
            out_phases=self._out_phases,
            out_weight=self._out_weight,
        )
        # decae el crossfade
        if self._out_weight > 0.0:
            self._out_weight = max(0.0, self._out_weight - self._crossfade_decay)
            if self._out_weight == 0.0:
                self._out_freqs = []
                self._out_phases = []

        outdata[:, 0] = block

    # helpers de estado del acorde actual del callback
    _cur_freqs = []

    def _current_freqs(self):
        return self._cur_freqs
```

Nota de implementación para el que la escribe: `_cur_freqs` arranca como lista vacía (atributo de clase que se sombrea con la primera asignación de instancia en el callback). Si preferís, inicializá `self._cur_freqs = []` en `__init__` en vez del atributo de clase — es más claro. Ajustá según criterio, manteniendo el comportamiento: el callback compara el acorde objetivo con el actual y dispara crossfade al cambiar.

- [ ] **Step 2: Smoke test de import e instanciación**

Run: `.venv/bin/python -c "from audio_engine import AudioEngine; e = AudioEngine(); e.set_chord([0,4,7]); e.set_volume(0.3); print('engine ok')"`
Expected: imprime `engine ok` (sin arrancar el stream; solo instancia y setea estado).

- [ ] **Step 3: Correr toda la suite (no debe romper nada)**

Run: `.venv/bin/python -m pytest -q`
Expected: PASS (los tests de render_block + el resto siguen verdes).

- [ ] **Step 4: Commit**

```bash
git add audio_engine.py
git commit -m "feat: add AudioEngine wrapping a continuous output stream"
```

Terminá el mensaje con el trailer `Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>` (línea en blanco antes).

---

## Task 4: Eliminar build_chord de synth.py y sus tests

**Files:**

- Modify: `synth.py`
- Modify: `tests/test_synth.py`

- [ ] **Step 1: Quitar los tests de build_chord**

En `tests/test_synth.py`, cambiar el import (hoy `from synth import note_frequency, build_chord`) a:

```python
from synth import note_frequency
```

y eliminar las dos funciones de test `test_build_chord_buffer_length` y `test_build_chord_does_not_clip`.

- [ ] **Step 2: Quitar build_chord de synth.py**

Eliminar de `synth.py` la función `build_chord` completa (la que empieza con `def build_chord(semitones, duration=0.6, amplitude=0.4, sample_rate=44100):` y su docstring/cuerpo). No tocar `note_frequency`, `sine_tone`, `apply_envelope`, `am_synthesis`, `fm_synthesis`, las demos ni el bloque `if __name__ == "__main__"`.

- [ ] **Step 3: Verificar que synth.py importa y que no quedan referencias**

Run: `.venv/bin/python -c "import synth; print('synth ok')"`
Expected: imprime `synth ok`.

Run: `grep -rn "build_chord" .  --include=*.py`
Expected: SIN resultados (ninguna referencia a build_chord en código Python).

- [ ] **Step 4: Correr toda la suite**

Run: `.venv/bin/python -m pytest -q`
Expected: PASS (los tests de build_chord ya no existen; el resto pasa).

- [ ] **Step 5: Commit**

```bash
git add synth.py tests/test_synth.py
git commit -m "refactor: remove unused build_chord one-shot synthesis"
```

Terminá el mensaje con el trailer `Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>` (línea en blanco antes).

---

## Task 5: Wiring del engine en main.py

**Files:**

- Modify: `main.py`

READ `main.py` primero. El loop está dentro de `with HandLandmarker.create_from_options(options) as landmarker:`. Verificar indentación real (init pre-loop 4 espacios, cuerpo del loop 8 espacios).

- [ ] **Step 1: Actualizar imports**

- Quitar la línea `from synth import build_chord`.
- Agregar `from audio_engine import AudioEngine`.
- `import sounddevice as sd` ya no se usa directamente en main.py; quitarlo también (el engine lo encapsula).

(Confirmar con grep en el Step 6 que no queda uso de `sd.` ni `build_chord` en main.py.)

- [ ] **Step 2: Crear y arrancar el engine antes del loop**

Donde hoy se inicializa `tonic_index = 0  # 0 = C mayor` y `acorde_sonando = None` (4 espacios, antes del `while True:`), agregar la creación del engine con manejo de "sin audio":

```python
    engine = AudioEngine()
    try:
        engine.start()
    except Exception as e:
        print(f"Audio no disponible: {e}")
```

(Si `start()` falla, el engine queda instanciado pero inactivo; sus `set_chord`/`set_volume` siguen siendo seguros de llamar porque solo escriben estado, y `stop()` es no-op si el stream es None.)

- [ ] **Step 3: Reemplazar el disparo one-shot por el engine**

El bloque actual del disparo es:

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

Reemplazarlo por:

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
                engine.set_chord(semitonos)
                acorde_sonando = acorde
        else:
            texto_label = "Nota Actual: Ninguna"
            if acorde_sonando is not None:
                engine.set_chord(None)
                acorde_sonando = None
        engine.set_volume(volumen_actual)
```

(La línea `engine.set_volume(volumen_actual)` va al final, con 8 espacios, fuera del if/else, para aplicar volumen en vivo cada frame.)

- [ ] **Step 4: Detener el engine al salir**

Donde hoy está el cierre (después del `while`, junto a `vc.release()` y `cv2.destroyAllWindows()`), agregar:

```python
    engine.stop()
```

(misma indentación de 4 espacios que `vc.release()`).

- [ ] **Step 5: Verificar validez y tests**

Run: `.venv/bin/python -c "import ast; ast.parse(open('main.py').read()); print('ok')"`
Expected: imprime `ok`.

Run: `.venv/bin/python -m pytest -q`
Expected: PASS (config, synth, audio_engine).

- [ ] **Step 6: Verificar que no quedan referencias viejas**

Run: `grep -n "sd\.\|build_chord" main.py`
Expected: SIN resultados (ni `sd.` ni `build_chord` en main.py).

- [ ] **Step 7: Verificación manual con cámara y audio**

Run: `.venv/bin/python main.py`
Expected:

- Con la mano izquierda en un grado (y la derecha arriba para tener volumen), el acorde suena de forma **sostenida** (no se apaga solo a los ~0.6s).
- Mover la mano derecha arriba/abajo cambia el volumen **en vivo** del acorde que ya está sonando.
- Cambiar de grado hace una transición suave (crossfade) al acorde nuevo, sin click fuerte.
- Soltar la mano izquierda corta el acorde (se apaga suave).
- Sin mano derecha, el volumen tiende a 0 (silencio suave).
- Si no hay dispositivo de audio, la app no se cae: sigue el video y aparece `Audio no disponible: ...` en consola.
- `ESC` cierra la ventana y el stream se cierra limpio.

- [ ] **Step 8: Commit**

```bash
git add main.py
git commit -m "feat: use continuous audio engine for sustained chord and live volume"
```

Terminá el mensaje con el trailer `Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>` (línea en blanco antes).

---

## Notas de verificación final

- Tests puros: `.venv/bin/python -m pytest -q` (Tasks 1-2 cubren render_block; Tasks 3-5 re-corren la suite).
- El stream de audio real + la respuesta en vivo se validan manualmente en el Task 5, Step 7, porque requieren cámara + dispositivo de audio.
- El callback de audio corre en un hilo aparte; toda su lógica de síntesis está en `render_block`/`render_block_v2`, que sí están testeadas de forma aislada.
