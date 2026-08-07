# Volumen con la mano derecha — Diseño

**Fecha:** 2026-08-06
**Rama:** feature/gesture-motion-recorder

## Problema

La mano izquierda selecciona el grado/acorde y el audio base ya lo reproduce con `sd.play(build_chord(...))`. La mano derecha se detecta pero no se usa. Este sub-proyecto usa la **altura** de la mano derecha para controlar el **volumen** del acorde.

## Contexto: sub-proyecto B de la mano derecha

Es el primer control de la mano derecha (sub-proyecto B de la descomposición). Sienta el andamiaje de "leer un parámetro de la mano derecha en el loop", que reusarán los siguientes:

- **C — Alteración del acorde** (un dedo modifica mayor/menor/7ª).
- **D — Fade por rotación de la mano.**

## Decisiones tomadas

- **Gesto:** altura (coordenada `y`) de la mano derecha. Arriba = fuerte, abajo = suave. En MediaPipe `y` va de 0 (arriba) a 1 (abajo).
- **Landmark:** la muñeca (`hand_landmarks[0]`), estable.
- **Cuándo aplica:** el volumen se lee en el momento del disparo del acorde (disparo "al cambiar de acorde"). Mover la mano derecha no cambia un acorde que ya está sonando; recién aplica al siguiente.
- **Sin mano derecha:** volumen `0.0` (silencio). Se fuerza a usar las dos manos para que suene.
- **Mapeo:** banda útil `y ∈ [0.1, 0.9]` → volumen `[0.05, 0.6]`, con recorte fuera de la banda. Con mano derecha presente el piso es `0.05` (bajito pero audible); el silencio total solo ocurre sin mano derecha.

## Arquitectura

- **`hand_utils.py`** — capa de utilidades de mano. Se agrega `height_to_volume(y)`, función pura que convierte la altura en volumen. Testeable sin cámara ni audio.
- **`main.py`** — orquestación. Captura la altura de la mano derecha en el loop, muestra el nivel, y pasa el volumen a `build_chord` en el disparo.

## Función pura (`hand_utils.py`)

```python
def height_to_volume(y):
    """Convierte la altura (coordenada y de MediaPipe, 0=arriba, 1=abajo) en un
    volumen. Banda útil y en [0.1, 0.9] mapeada linealmente a [0.05, 0.6];
    fuera de la banda se recorta. Arriba = fuerte, abajo = suave.
    """
```

Lógica:

- `t = (0.9 - y) / (0.9 - 0.1)` (altura invertida, normalizada en la banda).
- Recortar `t` a `[0, 1]`: `t = max(0.0, min(1.0, t))`.
- `volumen = 0.05 + t * (0.6 - 0.05)`.

Valores esperados:

| y | volumen |
|------|---------|
| 0.1 (arriba, tope banda) | 0.6 |
| 0.9 (abajo, piso banda) | 0.05 |
| 0.5 (centro) | ~0.325 |
| 0.0 (fuera, muy arriba) | 0.6 (recorte) |
| 1.0 (fuera, muy abajo) | 0.05 (recorte) |

## Orquestación (`main.py`)

Import: agregar `height_to_volume` al import de `hand_utils` (hoy `from hand_utils import get_corrected_handedness, get_finger_position`).

Estado por frame: junto a `grado_actual = None`, agregar:

```python
        volumen_actual = 0.0
```

En el loop de manos, agregar una rama para la mano derecha en paralelo a la de la izquierda:

```python
                if handedness_label == "Left":
                    grado_detectado = get_note(estado_dedos)
                    if grado_detectado:
                        grado_actual = grado_detectado
                elif handedness_label == "Right":
                    volumen_actual = height_to_volume(hand_landmarks[0].y)
```

En el disparo del acorde, pasar el volumen a `build_chord`:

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

Comportamiento:

- Sin mano derecha, `volumen_actual` queda en `0.0` → el acorde se dispara a amplitud 0 (silencio).
- Con la mano derecha arriba suena fuerte; abajo, suave.
- El volumen aplica al **próximo** disparo, no a un acorde que ya suena.

## UI en pantalla

Al banner de escala (esquina inferior izquierda) se le agrega el nivel de volumen. El texto pasa de:

```
Escala: C mayor  ([ ] cambia)
```

a:

```
Escala: C mayor  ([ ] cambia)  |  Vol: 0.32
```

- Con mano derecha presente: `Vol: {volumen_actual:.2f}`.
- Sin mano derecha (`volumen_actual == 0.0`): `Vol: --` (mudo).

Es una sola línea de texto en el `cv2.putText` que ya dibuja el banner de escala; no se agrega un widget nuevo.

## Testing

Tests puros, sin cámara ni audio: `hand_utils.height_to_volume`:

- `y=0.1` → 0.6 (tope banda).
- `y=0.9` → 0.05 (piso banda).
- `y=0.5` → ~0.325 (centro, con `pytest.approx`).
- `y=0.0` → 0.6 (recorte arriba).
- `y=1.0` → 0.05 (recorte abajo).

El wiring de la mano derecha y la UI se validan manualmente corriendo la app.

## Manejo de errores

- El wiring no agrega rutas de fallo nuevas: `hand_landmarks[0]` siempre existe cuando MediaPipe reporta una mano (21 landmarks).
- El fallo de audio ya está cubierto por el `try/except` del disparo (audio base).
- El caso sin mano derecha se refleja en la UI (`Vol: --`) y produce silencio.

## Fuera de alcance

- Volumen en tiempo real sobre un acorde que ya está sonando (requiere stream con ganancia dinámica; se acerca al sub-proyecto D — fade).
- Otros controles de la mano derecha: alteración de acorde (C) y fade por rotación (D).
- Suavizado/filtrado del ruido de detección de la altura (se usa el valor crudo del frame en el disparo).
