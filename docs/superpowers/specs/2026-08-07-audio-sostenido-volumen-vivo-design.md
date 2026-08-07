# Audio sostenido + volumen en vivo (motor de stream) — Diseño

**Fecha:** 2026-08-07
**Rama:** feature/gesture-motion-recorder

## Problema

Hoy el audio es un buffer de ~0.6s con envelope ADSR, disparado con `sd.play` "al cambiar de acorde". Eso implica: (1) el acorde suena un rato y se apaga solo, no se sostiene; (2) el volumen (altura de la mano derecha) solo se lee en el disparo, no responde en vivo. Se quiere:

- **Sonido sostenido:** el acorde suena de forma continua mientras la mano izquierda mantenga un grado válido, y solo cambia/corta cuando cambia el acorde o se suelta la mano.
- **Volumen en vivo:** mover la mano derecha ajusta el volumen del acorde que ya está sonando, en tiempo real.

Ambas cosas requieren reemplazar el modelo one-shot por un **motor de stream de audio continuo**.

## Contexto: sub-proyecto D de la mano derecha (redefinido)

Originalmente era "fade por rotación". Se redefinió en el brainstorming: en vez del fade, el usuario quiere sonido sostenido + volumen en vivo. Es el sub-proyecto más grande porque reescribe la capa de reproducción.

## Decisiones tomadas

- **Stream continuo con callback:** `sd.OutputStream` con un callback que sintetiza senos continuos manteniendo la fase entre bloques (evita clicks en el empalme).
- **Suavizado anti-clicks:** rampa de ganancia hacia el volumen objetivo (mata el zipper noise al mover la mano) **y** crossfade (~50ms) entre el acorde saliente y el entrante al cambiar.
- **Cuándo suena:** mientras la mano izquierda tenga un grado válido; el volumen lo pone la altura de la mano derecha (0 si no hay mano derecha → se apaga suave). Soltar la izquierda corta el acorde.
- **Detección de cambio de acorde:** la hace `main.py` (mantiene `acorde_sonando` por nombre) y solo llama `engine.set_chord(...)` cuando el nombre cambia; el engine trata cada `set_chord` como un cambio real y hace crossfade.
- **`build_chord` se elimina:** el one-shot con ADSR ya no se usa. Se quita de `synth.py` junto con sus 2 tests. `note_frequency` se mantiene (el engine lo usa).

## Arquitectura

Módulo nuevo `audio_engine.py` que encapsula el stream. `main.py` deja de llamar `sd.play` y pasa a empujar estado al engine. `config.py` (`get_altered_*`) y `synth.py` (`note_frequency`) se reutilizan.

### AudioEngine (`audio_engine.py`)

```python
class AudioEngine:
    def __init__(self, sample_rate=44100, crossfade_ms=50, volume_ramp_ms=20): ...
    def start(self): ...          # abre y arranca el sd.OutputStream
    def stop(self): ...           # detiene y cierra el stream
    def set_chord(self, semitones):  # semitones: list[int] | None -> frecuencias objetivo + crossfade
    def set_volume(self, v): ...     # volumen objetivo (0..~0.6)
    def _callback(self, outdata, frames, time_info, status): ...
```

- Estado objetivo (escrito por el hilo de video, leído por el de audio), protegido con `threading.Lock` corto: `_target_freqs` (list) y `_target_volume` (float).
- Estado del callback (solo hilo de audio): fases de los osciladores del acorde actual y del saliente, `gain` actual, peso del crossfade.
- `set_chord(semitones)` convierte semitonos → Hz con `note_frequency` (de `synth.py`), y marca que hay un acorde nuevo (el actual pasa a "saliente" para el crossfade).
- `set_chord(None)` o lista vacía → frecuencias objetivo vacías → el acorde se apaga (crossfade + volumen).

### El callback (corre en el hilo de audio)

Debe ser liviano: lee el estado objetivo con un lock corto y hace solo aritmética numpy. Por bloque de `frames` muestras:

1. Avanza la fase de cada oscilador del acorde actual (`fase += 2π·f/sr` por muestra) y genera `sin(fase)`; guarda la fase final para el próximo bloque (continuidad → sin clicks).
2. Si hay acorde saliente (crossfade activo), hace lo mismo con sus osciladores y su fase.
3. Mezcla: `salida = mezcla_actual · peso_in + mezcla_saliente · peso_out`, con `peso_in` 0→1 y `peso_out` 1→0 avanzando ~50ms; cuando `peso_out` llega a 0 descarta el saliente.
4. Aplica la ganancia suavizada: `gain` se mueve hacia `target_volume` con una rampa corta (~20ms) por muestra/bloque.
5. Divide por el nº de notas para no clippear y escribe en `outdata`.

## Lógica de bloque pura y testeable

Para poder testear sin abrir un stream real ni depender de dispositivo de audio, la síntesis del bloque se extrae a una **función pura** (en `audio_engine.py`), que el callback invoca:

```python
def render_block(freqs, phases, gain, target_volume, frames, sample_rate,
                 out_freqs=None, out_phases=None, crossfade_weight=1.0, ...):
    """Devuelve (bloque, nuevas_phases, nuevo_gain, ...) sin tocar sounddevice.
    Aritmética pura: osciladores por fase + rampa de gain + mezcla de crossfade.
    """
```

(La firma exacta se define en el plan; el punto es que toda la aritmética vive en una función sin I/O.)

## Orquestación (`main.py`)

- **Setup:** crear `engine = AudioEngine()` y `engine.start()` antes del loop (dentro del `with HandLandmarker...`), envuelto en `try/except`: si no hay dispositivo de audio, avisar por consola y seguir sin audio (el engine queda en modo no-op).
- **Salida:** después del `while`, junto a `vc.release()`, llamar `engine.stop()`.
- **En el disparo:**

```python
        if grado_actual:
            acorde = get_altered_chord_name(CHROMATIC[tonic_index], grado_actual, alteraciones)
            texto_label = f"Nota Actual: {grado_actual} - {acorde}"
            if acorde != acorde_sonando:
                semitonos = get_altered_semitones(CHROMATIC[tonic_index], grado_actual, alteraciones)
                engine.set_chord(semitonos)
                acorde_sonando = acorde
        else:
            texto_label = "Nota Actual: Ninguna"
            if acorde_sonando is not None:
                engine.set_chord(None)
                acorde_sonando = None
```

- **Volumen en vivo:** cada frame (después del bloque anterior), `engine.set_volume(volumen_actual)`. Así mover la mano derecha ajusta el volumen aunque el acorde no cambie. Reemplaza el `amplitude=volumen_actual` que iba en `build_chord`.
- **Imports:** agregar `from audio_engine import AudioEngine`; quitar `from synth import build_chord`.

## Manejo de "sin audio"

- Si abrir el `sd.OutputStream` falla (no hay dispositivo), `engine.start()` lanza; `main.py` lo captura, imprime un aviso, y el engine queda marcado como inactivo. `set_chord`/`set_volume`/`stop` se vuelven no-ops. El resto de la app (video, banners, detección) funciona igual.

## Testing

Tests puros de la lógica de bloque (`render_block`), sin cámara ni stream real:

- **Continuidad de fase:** dos bloques consecutivos con la misma frecuencia empalman sin salto (fase final del bloque 1 == fase inicial del bloque 2, módulo 2π).
- **Rampa de ganancia:** partiendo de `gain=0` con `target_volume=0.5`, tras N bloques el gain se acerca a 0.5 de forma monótona sin pasarse.
- **No clip:** el bloque generado con un acorde de 3–4 notas a volumen máximo tiene `max(abs) <= 1.0`.
- **Crossfade:** con el peso del saliente yendo 1→0, el aporte del acorde saliente decae a 0 en ~crossfade_ms.
- **Acorde vacío / silencio:** `render_block` con `freqs=[]` (o target_volume 0) produce silencio (bloque de ceros) sin error.

Lo que NO se testea automático: abrir el `sd.OutputStream` real y escuchar. Verificación manual con cámara + audio.

## Manejo de errores

- Sin dispositivo de audio: cubierto por el `try/except` del setup del engine.
- Grado inválido: `get_altered_*` devuelven `None`; la guarda `if grado_actual` ya evita el caso.
- El callback nunca debe lanzar (rompería el stream): opera solo con aritmética numpy sobre estado ya validado; si el acorde objetivo está vacío, produce silencio.

## Fuera de alcance

- El fade por rotación original (descartado).
- Formas de onda distintas del seno, o timbre configurable.
- Polifonía entre acordes más allá del crossfade de transición (no se acumulan acordes).
- Latencia/tamaño de bloque configurable por el usuario (se usan los defaults de sounddevice).
