# Indicador visual de octava abajo — Diseño

**Fecha:** 2026-08-07
**Rama:** feature/gesture-motion-recorder

## Problema

El pulgar de la mano derecha baja el acorde una octava (sub-proyecto C). El sonido cambia (−12 semitonos), pero el banner muestra el mismo nombre (`I - C`), así que no hay feedback visual de que el pulgar está activo. `get_altered_chord_name` hoy ignora `octava_abajo` a propósito.

## Decisión

Agregar el sufijo `" (8vb)"` (notación musical de "una octava abajo") al nombre del acorde cuando el pulgar está activo. Ej: `C` → `C (8vb)`, `Cm7` → `Cm7 (8vb)`.

Efecto secundario deseable: como el nombre ahora cambia con el pulgar, levantar/bajar el pulgar cambia `acorde` y por lo tanto **re-dispara** el sonido (antes el pulgar solo no redisparaba, porque no cambiaba el nombre).

## Cambio

Solo `config.py`, en `get_altered_chord_name`: al final, si `alteraciones.get("octava_abajo", False)`, agregar `" (8vb)"` al string devuelto.

```python
    nombre = f"{CHROMATIC[root_index]}{sufijo}"
    if alteraciones.get("octava_abajo", False):
        nombre = nombre + " (8vb)"
    return nombre
```

- `get_altered_semitones` no cambia (los semitonos ya bajan −12).
- `main.py` no cambia: ya usa `get_altered_chord_name` para el banner y compara el nombre para el retrigger.

## Testing

Actualizar el test existente que hoy afirma que la octava no cambia el nombre, para que espere el sufijo, y agregar un caso combinado:

- `get_altered_chord_name("C", "I", {"septima": False, "menor": False, "octava_abajo": True})` → `"C (8vb)"` (antes esperaba `"C"`).
- Caso combinado: `get_altered_chord_name("C", "I", {"septima": True, "menor": True, "octava_abajo": True})` → `"Cm7 (8vb)"`.

## Fuera de alcance

- Cambiar la notación del sufijo (se usa `(8vb)`).
- El sub-proyecto D (fade por rotación).
