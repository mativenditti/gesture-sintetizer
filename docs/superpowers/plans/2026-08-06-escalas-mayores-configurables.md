# Escalas mayores configurables — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Traducir los grados romanos (I–VII) al acorde correspondiente de cualquiera de las 12 escalas mayores, elegible en vivo desde la ventana de OpenCV con las teclas `[` y `]`.

**Architecture:** La teoría musical (cromático, pasos de escala mayor, calidades de tríada) y la función pura `get_chord(tonic, degree)` viven en `config.py`. `main.py` mantiene una variable de estado `tonic_index`, la cicla con `[`/`]` en el bloque de teclado existente, y dibuja dos banners: el de nota (grado + acorde) y uno nuevo con la escala activa.

**Tech Stack:** Python 3.12, OpenCV (`opencv-python`), pytest (a instalar).

---

## File Structure

- `config.py` (modificar): agregar `CHROMATIC`, `MAJOR_STEPS`, `MAJOR_QUALITIES` y la función `get_chord`. `NOTES` y `get_note` quedan intactos.
- `main.py` (modificar): estado `tonic_index`, teclado `[`/`]`, banner de escala, y el banner de nota pasa a mostrar `grado - acorde`.
- `tests/test_config.py` (crear): tests unitarios puros de `get_chord`.
- `requirements.txt` (modificar): agregar `pytest` para poder correr los tests.

Nota: `synth.py` es un módulo de audio experimental independiente; este plan no lo toca.

---

## Task 1: Instalar pytest y preparar carpeta de tests

**Files:**

- Modify: `requirements.txt`
- Create: `tests/__init__.py`

- [ ] **Step 1: Agregar pytest a requirements.txt**

Dejar el archivo así:

```
mediapipe
opencv-python
numpy
sounddevice
pytest
```

- [ ] **Step 2: Instalar pytest en el venv**

Run: `.venv/bin/python -m pip install pytest`
Expected: termina con `Successfully installed pytest-...`

- [ ] **Step 3: Crear el paquete de tests**

Crear `tests/__init__.py` vacío (archivo sin contenido).

- [ ] **Step 4: Verificar que pytest corre**

Run: `.venv/bin/python -m pytest -q`
Expected: `no tests ran` (0 tests, sin errores de import).

- [ ] **Step 5: Commit**

```bash
git add requirements.txt tests/__init__.py
git commit -m "chore: add pytest and tests package"
```

---

## Task 2: Constantes musicales en config.py

**Files:**

- Modify: `config.py`

- [ ] **Step 1: Agregar las constantes al final de config.py**

Agregar después de la definición de `NOTES` (antes o después de `HAND_CONNECTIONS`, da igual), estas tres constantes:

```python
# Las 12 tónicas cromáticas (notación con sostenidos)
CHROMATIC = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Semitonos desde la tónica para los grados I..VII de la escala mayor
MAJOR_STEPS = [0, 2, 4, 5, 7, 9, 11]

# Calidad de la tríada de cada grado en modo mayor
# I, IV, V mayores; ii, iii, vi menores; vii° disminuido
MAJOR_QUALITIES = ["", "m", "m", "", "", "m", "dim"]
```

- [ ] **Step 2: Verificar que config.py sigue importando**

Run: `.venv/bin/python -c "import config; print(config.CHROMATIC, config.MAJOR_STEPS, config.MAJOR_QUALITIES)"`
Expected: imprime las tres listas sin errores.

- [ ] **Step 3: Commit**

```bash
git add config.py
git commit -m "feat: add major scale music theory constants"
```

---

## Task 3: Función get_chord (TDD)

**Files:**

- Modify: `config.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Escribir el test que falla**

Crear `tests/test_config.py` con este contenido:

```python
from config import get_chord


def test_c_major_all_degrees():
    expected = {
        "I": "C",
        "II": "Dm",
        "III": "Em",
        "IV": "F",
        "V": "G",
        "VI": "Am",
        "VII": "Bdim",
    }
    for degree, chord in expected.items():
        assert get_chord("C", degree) == chord


def test_g_major_all_degrees():
    expected = {
        "I": "G",
        "II": "Am",
        "III": "Bm",
        "IV": "C",
        "V": "D",
        "VI": "Em",
        "VII": "F#dim",
    }
    for degree, chord in expected.items():
        assert get_chord("G", degree) == chord


def test_f_sharp_major_wraps_around():
    # F# mayor: el grado VII cae en F (notación solo sostenidos, sin re-ortografía enarmónica)
    expected = {
        "I": "F#",
        "II": "G#m",
        "III": "A#m",
        "IV": "B",
        "V": "C#",
        "VI": "D#m",
        "VII": "Fdim",
    }
    for degree, chord in expected.items():
        assert get_chord("F#", degree) == chord


def test_unknown_degree_returns_none():
    assert get_chord("C", "VIII") is None
    assert get_chord("C", "X") is None
```

- [ ] **Step 2: Correr el test para verificar que falla**

Run: `.venv/bin/python -m pytest tests/test_config.py -q`
Expected: FAIL con `ImportError: cannot import name 'get_chord'`.

- [ ] **Step 3: Implementar get_chord en config.py**

Agregar al final de `config.py`:

```python
# Grados romanos en orden, para mapear a índice 0..6
ROMAN_DEGREES = ["I", "II", "III", "IV", "V", "VI", "VII"]


def get_chord(tonic, degree):
    """Devuelve el nombre del acorde (tríada) para una tónica y un grado romano.

    Ej: get_chord("G", "II") -> "Am"; get_chord("G", "VII") -> "F#dim".
    Devuelve None si el grado no es válido.
    """
    if degree not in ROMAN_DEGREES:
        return None
    i = ROMAN_DEGREES.index(degree)
    root_index = (CHROMATIC.index(tonic) + MAJOR_STEPS[i]) % 12
    note = CHROMATIC[root_index]
    quality = MAJOR_QUALITIES[i]
    return f"{note}{quality}"
```

- [ ] **Step 4: Correr el test para verificar que pasa**

Run: `.venv/bin/python -m pytest tests/test_config.py -q`
Expected: PASS (4 passed).

- [ ] **Step 5: Commit**

```bash
git add config.py tests/test_config.py
git commit -m "feat: add get_chord to translate degrees to major-scale chords"
```

---

## Task 4: Estado de escala + control por teclado en main.py

**Files:**

- Modify: `main.py`

- [ ] **Step 1: Importar las constantes y get_chord**

En `main.py`, cambiar la línea de import de `config` (actualmente `from config import HAND_CONNECTIONS, get_note`) por:

```python
from config import CHROMATIC, HAND_CONNECTIONS, get_note, get_chord
```

- [ ] **Step 2: Inicializar tonic_index antes del loop**

Justo antes de `while True:` (después de `if not vc.isOpened(): ... exit()`), agregar:

```python
    tonic_index = 0  # 0 = C mayor
```

- [ ] **Step 3: Manejar las teclas [ y ] en el bloque de teclado**

Reemplazar el bloque final de teclado, que hoy es:

```python
        if cv2.waitKey(1) & 0xFF == 27:
            break
```

por:

```python
        key = cv2.waitKey(1) & 0xFF
        if key == 27:  # ESC
            break
        elif key == ord("["):
            tonic_index = (tonic_index - 1) % 12
        elif key == ord("]"):
            tonic_index = (tonic_index + 1) % 12
```

- [ ] **Step 4: Verificar que main.py sigue siendo válido**

Run: `.venv/bin/python -c "import ast; ast.parse(open('main.py').read()); print('ok')"`
Expected: imprime `ok` (sin SyntaxError).

- [ ] **Step 5: Commit**

```bash
git add main.py
git commit -m "feat: add scale state and [ ] key control to cycle tonic"
```

---

## Task 5: Banner de nota con grado + acorde

**Files:**

- Modify: `main.py`

- [ ] **Step 1: Guardar el grado detectado además del texto**

En el bloque de detección, la asignación actual dentro del `if handedness_label == "Left":` es:

```python
                if handedness_label == "Left":
                    nota_detectada = get_note(estado_dedos)
                    if nota_detectada:
                        nota_actual = nota_detectada
```

Reemplazarla por (guardamos el grado romano detectado en una variable aparte):

```python
                if handedness_label == "Left":
                    grado_detectado = get_note(estado_dedos)
                    if grado_detectado:
                        grado_actual = grado_detectado
```

- [ ] **Step 2: Inicializar grado_actual por frame**

La línea `nota_actual = "Ninguna"` (justo antes del `if current_result and ...`) reemplazarla por:

```python
        grado_actual = None
```

- [ ] **Step 3: Construir el texto del banner con grado + acorde**

La línea del banner que hoy es:

```python
        texto_label = f"Nota Actual: {nota_actual}"
```

reemplazarla por:

```python
        if grado_actual:
            acorde = get_chord(CHROMATIC[tonic_index], grado_actual)
            texto_label = f"Nota Actual: {grado_actual} - {acorde}"
        else:
            texto_label = "Nota Actual: Ninguna"
```

- [ ] **Step 4: Verificar que main.py sigue siendo válido**

Run: `.venv/bin/python -c "import ast; ast.parse(open('main.py').read()); print('ok')"`
Expected: imprime `ok`.

- [ ] **Step 5: Commit**

```bash
git add main.py
git commit -m "feat: show degree and chord in the note banner"
```

---

## Task 6: Banner de escala activa

**Files:**

- Modify: `main.py`

- [ ] **Step 1: Dibujar el banner de escala en la esquina inferior izquierda**

Agregar, después del bloque del banner superior (después del `cv2.putText(...)` que dibuja `texto_label`) y antes de `cv2.imshow(...)`:

```python
        # --- BANNER DE ESCALA (esquina inferior izquierda) ---
        escala_label = f"Escala: {CHROMATIC[tonic_index]} mayor  ([ ] cambia)"
        cv2.putText(
            frame,
            escala_label,
            (20, h - 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 255),
            2,
        )
```

- [ ] **Step 2: Verificar que main.py sigue siendo válido**

Run: `.venv/bin/python -c "import ast; ast.parse(open('main.py').read()); print('ok')"`
Expected: imprime `ok`.

- [ ] **Step 3: Correr toda la suite de tests**

Run: `.venv/bin/python -m pytest -q`
Expected: PASS (4 passed) — los cambios de UI no rompen los tests de `get_chord`.

- [ ] **Step 4: Verificación manual con cámara**

Run: `.venv/bin/python main.py`
Expected:

- Aparece el banner inferior `Escala: C mayor  ([ ] cambia)`.
- Con la mano izquierda haciendo el gesto del grado I, el banner superior muestra `Nota Actual: I - C`.
- Al presionar `]`, el banner inferior pasa a `Escala: C# mayor ...` y el mismo gesto I muestra `Nota Actual: I - C#`.
- Al presionar `[` vuelve a la tónica anterior.
- `ESC` cierra la ventana.

- [ ] **Step 5: Commit**

```bash
git add main.py
git commit -m "feat: show active scale banner in OpenCV window"
```

---

## Notas de verificación final

- Tests puros: `.venv/bin/python -m pytest -q` (Tasks 1, 3, 6).
- La parte de OpenCV (teclado + banners) se valida manualmente en el Task 6, Step 4, porque requiere cámara.
