# Alteración del acorde con la mano derecha — Diseño

**Fecha:** 2026-08-07
**Rama:** feature/gesture-motion-recorder

## Problema

La mano derecha ya controla el volumen (altura de la muñeca). Este sub-proyecto usa los **dedos** de la mano derecha para **alterar el acorde** que toca la mano izquierda: cambiar su calidad, agregar séptima o bajarlo una octava. El nombre en el banner y el sonido deben reflejar la alteración de forma consistente.

## Contexto: sub-proyecto C de la mano derecha

Es el segundo control de la mano derecha (sub-proyecto C). Convive con el volumen (B): la altura de la muñeca sigue siendo el volumen, los dedos son las alteraciones. Queda pendiente el sub-proyecto D (fade por rotación).

## Decisiones tomadas

Mapeo de dedos de la mano derecha (además de la altura = volumen):

- **Índice** → agrega **séptima**, según la calidad efectiva del acorde.
- **Meñique** → fuerza **tríada menor** `[0, 3, 7]`, sin importar la calidad original del grado.
- **Pulgar** → baja el acorde **una octava** (−12 semitonos a todas las notas).

Reglas de teoría:

- **Séptima según calidad efectiva:** mayor → +11, menor → +10, dim → +9 (acorde disminuido completo, dim7).
- **Orden de aplicación fijo:** primero la calidad (el meñique puede forzarla a menor), luego la séptima (que usa la calidad ya forzada), luego la octava abajo. Ej: C con meñique+índice → `Cm7` (séptima menor +10, no +11).
- **Nombre del acorde:** raíz + sufijo de calidad + `"7"` si hay séptima. Sufijos: mayor → `""` (con 7ª → `"7"`), menor → `"m"` (con 7ª → `"m7"`), dim → `"dim"` (con 7ª → `"dim7"`). La octava abajo NO cambia el nombre (misma nota, más grave).

## Arquitectura

- **`config.py`** — capa musical. Se agregan `SEVENTHS`, `get_altered_semitones` y `get_altered_chord_name`, paralelas a `get_chord_semitones`/`get_chord`. Puras y testeables.
- **`main.py`** — orquestación. Lee los dedos de la mano derecha en el loop, arma un dict de alteraciones, y usa las funciones alteradas en el disparo.

## Representación de las alteraciones

La mano derecha produce un dict de flags:

```python
alteraciones = {"septima": bool, "menor": bool, "octava_abajo": bool}
```

`main.py` lo arma con `get_finger_position`, que devuelve la tupla `(pulgar, índice, medio, anular, meñique)`:

- `septima` = índice levantado → `dedos[1] == 1`
- `menor` = meñique levantado → `dedos[4] == 1`
- `octava_abajo` = pulgar levantado → `dedos[0] == 1`

Los dedos son independientes de la altura de la muñeca, así que volumen y alteraciones conviven en la misma mano.

## Capa musical (`config.py`)

```python
# Séptima a agregar según la calidad efectiva de la tríada
SEVENTHS = {"": 11, "m": 10, "dim": 9}


def get_altered_semitones(tonic, degree, alteraciones):
    """Semitonos del acorde con las alteraciones de la mano derecha aplicadas,
    o None si el grado es inválido.
    Orden: calidad (menor forzado) -> séptima -> octava abajo.
    """


def get_altered_chord_name(tonic, degree, alteraciones):
    """Nombre del acorde alterado para el banner, o None si el grado es inválido.
    Ej: get_altered_chord_name("C", "I", {"septima": True, "menor": True, "octava_abajo": False}) -> "Cm7".
    """
```

**Lógica compartida:**

- Si `degree not in ROMAN_DEGREES` → `None`.
- `i = ROMAN_DEGREES.index(degree)`; `root_index = (CHROMATIC.index(tonic) + MAJOR_STEPS[i]) % 12`.
- **Calidad efectiva:** `"m"` si `alteraciones["menor"]`, si no `MAJOR_QUALITIES[i]`.

**`get_altered_semitones`:**

- Tríada base: `notas = [root_index + s for s in INTERVALS[calidad_efectiva]]`.
- Séptima: si `alteraciones["septima"]`, `notas.append(root_index + SEVENTHS[calidad_efectiva])`.
- Octava abajo: si `alteraciones["octava_abajo"]`, `notas = [n - 12 for n in notas]`.
- Devuelve `notas`.

**`get_altered_chord_name`:**

- `nota = CHROMATIC[root_index]`.
- `sufijo = calidad_efectiva` (`""`, `"m"` o `"dim"`).
- Si `alteraciones["septima"]`: `sufijo = sufijo + "7"`.
- Devuelve `f"{nota}{sufijo}"`. La octava abajo no altera el nombre.

`get_chord` y `get_chord_semitones` originales quedan intactos.

Ejemplos (C mayor, grado I = C, calidad mayor):

| Alteraciones | Nombre | Semitonos |
|--------------|--------|-----------|
| ninguna | C | [0, 4, 7] |
| séptima | C7 | [0, 4, 7, 11] |
| menor | Cm | [0, 3, 7] |
| menor + séptima | Cm7 | [0, 3, 7, 10] |
| octava abajo | C | [-12, -8, -5] |

Ejemplo grado VII de C mayor (Bdim, root_index 11):

| Alteraciones | Nombre | Semitonos |
|--------------|--------|-----------|
| ninguna | Bdim | [11, 14, 17] |
| séptima | Bdim7 | [11, 14, 17, 20] |

## Orquestación (`main.py`)

Estado por frame (junto a `volumen_actual = 0.0`):

```python
        alteraciones = {"septima": False, "menor": False, "octava_abajo": False}
```

En la rama de la mano derecha, además del volumen, leer los dedos:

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

En el disparo, usar las funciones alteradas:

```python
        if grado_actual:
            acorde = get_altered_chord_name(CHROMATIC[tonic_index], grado_actual, alteraciones)
            texto_label = f"Nota Actual: {grado_actual} - {acorde}"
            if acorde != acorde_sonando:
                semitonos = get_altered_semitones(CHROMATIC[tonic_index], grado_actual, alteraciones)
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

Import: agregar `get_altered_chord_name, get_altered_semitones` al import de config.

Comportamiento del disparo "al cambiar": como `acorde` ahora incluye la alteración (`C` vs `Cm7`), levantar o bajar un dedo cambia el nombre del acorde y **re-dispara** el sonido con la alteración aplicada — alterar en vivo con los dedos vuelve a disparar.

## UI en pantalla

Sin UI nueva: el banner superior ya muestra `grado - acorde`, y `acorde` ahora refleja la alteración (ej. `II - Am7`, `I - Cm`). El banner de escala/volumen queda igual.

## Testing

Tests puros, sin cámara ni audio.

`config.get_altered_semitones`:

- Sin alteraciones (todo False) == `get_chord_semitones` para el mismo grado (C mayor I → `[0, 4, 7]`).
- Solo séptima: C (mayor) → `[0, 4, 7, 11]`; grado II Dm (menor) → `[2, 5, 9, 12]`; grado VII Bdim → `[11, 14, 17, 20]`.
- Solo menor: C → `[0, 3, 7]`.
- Solo octava abajo: C → `[-12, -8, -5]`.
- Menor + séptima: C → `[0, 3, 7, 10]` (séptima menor por calidad forzada).
- Grado inválido (`"VIII"`) → `None`.

`config.get_altered_chord_name`:

- C sin nada → `"C"`; C+menor → `"Cm"`; C+séptima → `"C7"`; C+menor+séptima → `"Cm7"`.
- Grado VII Bdim + séptima → `"Bdim7"`.
- Octava abajo no cambia el nombre: C+octava → `"C"`.
- Grado inválido → `None`.

El wiring de los dedos y la UI se validan manualmente corriendo la app.

## Manejo de errores

- Grado inválido: ambas funciones devuelven `None`; la guarda `if grado_actual` en `main.py` ya evita disparar sin grado.
- El fallo de audio ya está cubierto por el `try/except` del disparo.
- `get_finger_position` y `hand_landmarks` siempre están disponibles cuando MediaPipe reporta la mano.

## Fuera de alcance

- El sub-proyecto D (fade por rotación).
- Otras alteraciones no mapeadas (novena, mayor forzado, inversiones).
- Notación de jazz precisa (`maj7`): se usa el sufijo simple `7`/`m7`/`dim7`.
- Suavizado del ruido de detección de dedos (se usa el valor crudo del frame en el disparo).
