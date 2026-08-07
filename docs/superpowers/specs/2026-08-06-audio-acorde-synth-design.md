# Audio base: que el acorde suene con el synth — Diseño

**Fecha:** 2026-08-06
**Rama:** feature/gesture-motion-recorder

## Problema

Hoy la mano izquierda selecciona un grado I–VII de la escala mayor activa y `get_chord` devuelve el nombre del acorde (ej. `"Am"`), que se muestra en el banner. No suena nada. Este sub-proyecto hace que ese acorde **suene** usando el synth ya existente (`synth.py`), sin bloquear el loop de video.

## Contexto: descomposición del pedido más grande

El pedido original es más amplio: agregar controles con la **mano derecha** (alterar el acorde, controlar volumen, y un fade al girar la mano). Se decidió descomponerlo en sub-proyectos independientes, construidos en orden de dependencia. Este spec cubre solo el **sub-proyecto A (audio base)**, que es la base de todos los demás.

Sub-proyectos futuros (fuera de este spec, cada uno con su propio spec → plan):

- **B — Volumen con mano derecha.**
- **C — Alteración del acorde** (un dedo de la derecha modifica mayor/menor/7ª).
- **D — Fade por rotación de la mano.**

## Decisiones tomadas

- **Disparo "al cambiar de acorde":** el sonido se dispara una sola vez cada vez que el acorde detectado cambia respecto al anterior. No re-dispara mientras el acorde sea el mismo, aunque el gesto se detecte ~30 veces por segundo.
- **Timbre:** tríada de tres senos (`sine_tone`) sumados, con `apply_envelope` (ADSR) para evitar clicks. Duración fija (~0.6 s).
- **Acorde → frecuencias por cálculo:** la tríada se construye por semitonos (mayor `[0,4,7]`, menor `[0,3,7]`, disminuido `[0,3,6]`) y cada semitono se convierte a Hz con `f = 440 * 2 ** ((semitono - 9) / 12)`. Sin tablas de frecuencias.
- **Reproducción sin bloquear:** `sd.play(buffer, samplerate=44100)` sin `sd.wait()`. Un acorde nuevo pisa automáticamente al anterior. Sin threads.
- **Notación:** se mantiene la notación cromática solo con sostenidos ya usada por `get_chord` (ver spec de escalas mayores).

## Arquitectura (3 capas)

- **`config.py` — capa musical.** Además de `get_chord` (nombre para mostrar), una función paralela `get_chord_semitones` que devuelve los semitonos de la tríada, para que la capa de audio no tenga que re-parsear el string del acorde.
- **`synth.py` — capa de sonido.** Funciones puras que pasan de semitonos a un buffer de audio del acorde. No reproducen (no tocan `sounddevice`).
- **`main.py` — orquestación.** Detecta el cambio de acorde en el loop y dispara la reproducción sin bloquear.

## Capa musical (`config.py`)

Agregar:

```python
# Semitonos de la tríada según la calidad del acorde
INTERVALS = {"": [0, 4, 7], "m": [0, 3, 7], "dim": [0, 3, 6]}


def get_chord_semitones(tonic, degree):
    """Devuelve los 3 semitonos absolutos (desde C) de la tríada del acorde,
    o None si el grado no es válido.
    Ej: get_chord_semitones("C", "II") -> [2, 5, 9] (Dm = D, F, A).
    """
```

- Reusa la misma aritmética que `get_chord`: `i = ROMAN_DEGREES.index(degree)`, `root_index = (CHROMATIC.index(tonic) + MAJOR_STEPS[i]) % 12`, `quality = MAJOR_QUALITIES[i]`.
- Devuelve `[root_index + s for s in INTERVALS[quality]]`.
- Devuelve `None` si `degree not in ROMAN_DEGREES`.
- `get_chord` (string) queda intacto.

Nota: los semitonos pueden superar 11 (ej. quinta de Bdim = 6+... o tríadas con raíz alta + intervalo), lo cual es intencional — representan notas por encima de C en la misma octava base, y la conversión a Hz lo maneja de forma continua.

## Capa de sonido (`synth.py`)

Agregar dos funciones puras (devuelven arrays de numpy, no reproducen):

```python
def note_frequency(semitone):
    """Convierte un semitono absoluto (desde C) a frecuencia en Hz.
    A (semitono 9) -> 440 Hz. C (semitono 0) -> ~261.63 Hz.
    """
    return 440.0 * 2 ** ((semitone - 9) / 12)


def build_chord(semitones, duration=0.6, amplitude=0.4, sample_rate=44100):
    """Construye el buffer de audio de un acorde (tríada) a partir de una lista
    de semitonos. Suma un sine_tone por nota (amplitud repartida) y aplica un
    envelope ADSR suave para evitar clicks.
    """
```

- `note_frequency`: `440.0 * 2 ** ((semitone - 9) / 12)`.
- `build_chord`:
  - Para cada semitono: `sine_tone(note_frequency(s), duration, amplitude / len(semitones), sample_rate)`.
  - Suma las ondas.
  - Aplica `apply_envelope(mezcla, [0.05, 0.1, 0.7, 0.15], sample_rate)`.
  - Devuelve el buffer resultante.
- Repartir la amplitud entre las notas (`amplitude / len(semitones)`) evita clipping al sumar.

## Orquestación (`main.py`)

Imports nuevos:

```python
import sounddevice as sd
from config import get_chord_semitones
from synth import build_chord
```

Estado nuevo antes del `while True:`:

```python
    acorde_sonando = None
```

En el bloque del banner superior, donde hoy se calcula `acorde` cuando hay `grado_actual`:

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

Comportamiento:

- Solo dispara cuando `acorde != acorde_sonando` → una vez por cambio, no cada frame.
- Al soltar la mano (`grado_actual is None`), `acorde_sonando = None` rearma el disparo, así repetir el mismo acorde vuelve a sonar.
- Cambiar la escala con `[`/`]` mientras se mantiene el gesto cambia el nombre del acorde → re-dispara (deseable).
- `sd.play` sin `sd.wait` no bloquea el video; el `try/except` evita que un fallo de audio tumbe el loop.

## Testing

Tests puros, sin cámara ni reproducción real:

- `config.get_chord_semitones`:
  - C mayor: I → `[0,4,7]`, II → `[2,5,9]`, VII → `[11,14,17]` (Bdim: B=11, +3, +6).
  - Grado inválido (`"VIII"`) → `None`.
- `synth.note_frequency`:
  - semitono 9 → 440.0.
  - semitono 21 → 880.0 (una octava arriba de A).
  - semitono 0 → ~261.63 (tolerancia con `pytest.approx`).
- `synth.build_chord`:
  - longitud del buffer == `int(0.6 * 44100)`.
  - `max(abs(buffer)) <= 1.0` (no clippea).

La reproducción real (`sd.play`) se valida manualmente corriendo la app.

## Manejo de errores

- Grado inválido: ya cubierto por la guarda `if grado_actual`.
- Sin dispositivo de audio: `sd.play` puede lanzar excepción; se envuelve en `try/except` en `main.py` para que el loop de video siga (solo se pierde el sonido, con un mensaje por consola).

## Fuera de alcance

- Controles de la mano derecha (volumen, alteración de acorde, fade) — sub-proyectos B, C, D.
- Sonido sostenido / streaming continuo (se eligió disparo "al cambiar").
- Elección de forma de onda / timbre AM-FM (se usa tríada de senos + ADSR fijo).
- Afinación configurable o distintas octavas por acorde.
