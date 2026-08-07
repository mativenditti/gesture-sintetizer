# Meñique como toggle mayor↔menor — Diseño

**Fecha:** 2026-08-07
**Rama:** feature/gesture-motion-recorder

## Problema

Hoy el meñique de la mano derecha **fuerza** el acorde a menor (`_effective_quality` devuelve `"m"` cuando está levantado). Eso impide convertir a mayor un grado que ya es menor diatónicamente (ii, iii, vi): no hay forma de pasar de menor a mayor. Se quiere que el meñique sea un **toggle** que invierte la calidad diatónica.

## Decisión

Con el meñique levantado, la calidad se invierte según esta tabla (calidad diatónica → resultante):

| Grado (calidad diatónica) | Con toggle |
|---------------------------|------------|
| I, IV, V (mayor `""`) | menor `"m"` |
| ii, iii, vi (menor `"m"`) | mayor `""` |
| vii° (dim `"dim"`) | mayor `""` |

Regla única: **si la calidad diatónica es menor → mayor; en cualquier otro caso (mayor o dim) → menor.**

Además, la flag del dict se **renombra** de `"menor"` a `"toggle_calidad"`, porque ya no significa "forzar menor" sino "togglear calidad". El disparador sigue siendo el meñique (`estado_dedos[4]`).

## Cambios

### `config.py`

`_effective_quality` pasa de forzar menor a togglear:

```python
def _effective_quality(degree_index, alteraciones):
    """Calidad efectiva del acorde. Con el toggle del meñique, invierte la
    calidad diatónica: menor -> mayor; mayor o dim -> menor."""
    quality = MAJOR_QUALITIES[degree_index]
    if alteraciones.get("toggle_calidad", False):
        return "" if quality == "m" else "m"
    return quality
```

`get_altered_semitones` y `get_altered_chord_name` ya derivan de `_effective_quality`, así que sonido y nombre quedan consistentes sin más cambios. (Ambas funciones solo usan la clave `"septima"` y `"octava_abajo"` directamente; la clave de calidad la consume `_effective_quality`.)

### `main.py`

El dict `alteraciones` usa la clave `"toggle_calidad"` en lugar de `"menor"`, tanto en el init por frame como en la rama de la mano derecha:

```python
        alteraciones = {"septima": False, "toggle_calidad": False, "octava_abajo": False}
```

```python
                    alteraciones = {
                        "septima": estado_dedos[1] == 1,
                        "toggle_calidad": estado_dedos[4] == 1,
                        "octava_abajo": estado_dedos[0] == 1,
                    }
```

### `tests/test_config.py`

- Renombrar la clave `"menor"` → `"toggle_calidad"` en todos los dicts de test.
- Actualizar las expectativas afectadas por el nuevo comportamiento y agregar los casos que antes no existían:
  - Grado mayor con toggle (C, grado I) → menor: `get_altered_semitones("C", "I", {toggle})` = `[0,3,7]`, nombre `"Cm"` (igual que antes — el toggle sobre mayor da menor).
  - Grado menor con toggle (grado II = Dm) → **mayor**: semitonos `[2,6,9]` (D mayor), nombre `"D"`. (NUEVO comportamiento; antes daba Dm.)
  - Grado dim con toggle (grado VII = Bdim) → **mayor**: semitonos `[11,15,18]` (B mayor), nombre `"B"`. (NUEVO.)
  - Toggle + séptima sobre grado menor (Dm) → mayor con séptima mayor: la séptima usa la calidad ya toggleada (mayor → +11), semitonos `[2,6,9,13]`, nombre `"D7"`.

## Ejemplos de referencia

Escala C mayor:

| Grado | Sin toggle | Con toggle (nombre) | Con toggle (semitonos) |
|-------|-----------|---------------------|------------------------|
| I (C) | C | Cm | [0,3,7] |
| II (Dm) | Dm | D | [2,6,9] |
| VII (Bdim) | Bdim | B | [11,15,18] |

## Testing

Tests puros de `config` (sin cámara). Cubrir: mayor→menor, menor→mayor, dim→mayor, y toggle+séptima sobre un grado menor (verifica que la séptima usa la calidad toggleada). El wiring de `main.py` (clave renombrada) se valida con `ast.parse` + la corrida de tests, y a mano con cámara.

## Fuera de alcance

- Cambiar los otros mapeos de la mano derecha (índice=séptima, pulgar=octava abajo) — quedan igual.
- Un indicador visual específico del toggle (el nombre del acorde ya refleja la calidad resultante, ej. `II - D`).
