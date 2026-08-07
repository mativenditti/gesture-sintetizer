# Escalas mayores configurables — Diseño

**Fecha:** 2026-08-06
**Rama:** feature/gesture-motion-recorder

## Problema

Hoy el sintetizador mapea gestos de mano a **grados musicales** romanos (I–VII) definidos en `config.py` (`NOTES`). La escala C mayor está implícita: nunca se traduce el grado a una nota o acorde concreto. Queremos:

1. Soportar las 12 escalas mayores (una por cada tónica cromática).
2. Poder elegir la escala activa desde la ventana de OpenCV.
3. Que cada grado se muestre como el **acorde (tríada)** correspondiente a la escala activa, junto al número romano.

## Decisiones tomadas

- **Grado → acorde (tríada)**, no nota suelta. En modo mayor las calidades son fijas: I, IV, V mayores; ii, iii, vi menores; vii° disminuido.
- **Control por teclado** `[` y `]` para ciclar la tónica (OpenCV no tiene dropdown nativo; los botones dependen del backend Qt, poco confiable).
- **Notación solo con sostenidos** (C#, F#…), usando el cromático simple sin re-ortografía enarmónica. Esto implica que grados que teóricamente serían E#/B# se muestran como F/C (ej. en F# mayor, el grado VII es `Fdim`, no `E#dim`).
- **Sin audio** en este alcance: solo se muestra en pantalla. La síntesis de sonido queda fuera.

## Modelo musical (en `config.py`)

Se agrega la teoría necesaria:

- `CHROMATIC = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]` — las 12 tónicas.
- `MAJOR_STEPS = [0, 2, 4, 5, 7, 9, 11]` — semitonos desde la tónica para los grados I–VII.
- `MAJOR_QUALITIES = ["", "m", "m", "", "", "m", "dim"]` — calidad de la tríada de cada grado (I, IV, V mayores; ii, iii, vi menores; vii° dim).
- `NOTES` se mantiene igual: gesto → grado romano. La escala solo cambia cómo se traduce el grado, no el mapeo de la mano.

## Traducción grado → acorde

Función pura en `config.py`:

```python
def get_chord(tonic, degree):
    """Devuelve el nombre del acorde (tríada) para una tónica y un grado romano.
    Ej: get_chord("G", "II") -> "Am"; get_chord("G", "VII") -> "F#dim".
    """
```

- Mapea el grado romano (`"I"`…`"VII"`) a un índice 0–6.
- `nota = CHROMATIC[(CHROMATIC.index(tonic) + MAJOR_STEPS[i]) % 12]`.
- `calidad = MAJOR_QUALITIES[i]`.
- Devuelve `f"{nota}{calidad}"`.
- `get_note` (gesto → grado) queda intacto; `get_chord` es la capa nueva encima.

Ejemplos esperados en G mayor:

| Grado | Acorde |
|-------|--------|
| I     | G      |
| II    | Am     |
| III   | Bm     |
| IV    | C      |
| V     | D      |
| VI    | Em     |
| VII   | F#dim  |

## Estado de escala + control por teclado (en `main.py`)

- Variable `tonic_index` (0–11), inicia en `0` = C mayor.
- En el bloque de `cv2.waitKey` existente, además de `ESC` (salir):
  - `[` → `tonic_index = (tonic_index - 1) % 12`
  - `]` → `tonic_index = (tonic_index + 1) % 12`
- La tónica activa es `CHROMATIC[tonic_index]`.

## UI en pantalla

- **Banner de nota** (existente, centrado arriba): cuando hay grado detectado, muestra grado + acorde, ej. `Nota Actual: II - Am`. Si no hay grado, `Ninguna`.
- **Banner de escala** (nuevo, esquina inferior izquierda): `Escala: G mayor`, para saber siempre cuál está activa y recordar que `[` `]` la cambian.

## Testing

- Tests unitarios de `get_chord` — puros, sin cámara ni OpenCV. Cubrir al menos C mayor, G mayor y una tónica con sostenidos (F#), verificando notas y calidades de los 7 grados.
- La parte de OpenCV (teclado + banners) se valida manualmente corriendo la app.

## Fuera de alcance

- Síntesis / reproducción de audio.
- Escalas menores u otros modos.
- Notación teórica correcta con bemoles / re-ortografía enarmónica.
- Elegir escala por gestos de la otra mano.
