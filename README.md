# gesture-sintetizer

Sintetizador musical controlado con gestos de las manos. Usa la cámara web para detectar tus manos en tiempo real (MediaPipe) y traducir la posición de los dedos en acordes de una escala mayor, que se sintetizan y reproducen como audio continuo.

- **Mano izquierda** → elige el grado de la escala (el acorde que suena).
- **Mano derecha** → controla el volumen (altura de la mano) y aplica alteraciones al acorde (séptima, mayor/menor, octava abajo).
- **Teclado** → cambia la tonalidad y sale del programa.

## Cómo funciona

El proyecto conecta tres etapas: **visión → mapeo musical → síntesis de audio**.

1. **Captura y detección** (`main.py` + MediaPipe): se abre la cámara con OpenCV, se espeja la imagen (`cv2.flip`) y cada frame se envía al modelo `hand_landmarker.task` en modo *live stream*. MediaPipe devuelve los 21 landmarks de cada mano.
2. **Lectura de gestos** (`hand_utils.py`): a partir de los landmarks se determina qué dedos están levantados (tupla de 5 valores 0/1), se corrige la lateralidad (por el espejado) y se convierte la altura de la mano en volumen.
3. **Mapeo musical** (`config.py`): la tupla de dedos de la mano izquierda se traduce a un grado romano (I..VII); el grado se combina con la tónica actual para calcular el nombre del acorde y sus semitonos absolutos, aplicando las alteraciones de la mano derecha.
4. **Síntesis** (`audio_engine.py` + `synth.py`): un `AudioEngine` mantiene un stream de audio continuo (`sounddevice`). `main.py` le empuja el acorde (lista de semitonos) y el volumen; el callback de audio sintetiza en tiempo real sumando senos, con rampa de volumen y crossfade entre acordes para evitar clicks.

El bucle principal también dibuja el esqueleto de las manos y un banner con el acorde actual y la tonalidad sobre el video.

### Mapeo de dedos a grados (mano izquierda)

El formato es `(Pulgar, Índice, Medio, Anular, Meñique)`, donde `1` = dedo levantado.

| Gesto             | Grado |
|-------------------|-------|
| `(0,1,0,0,0)`     | I     |
| `(0,1,1,0,0)`     | II    |
| `(0,1,1,1,0)`     | III   |
| `(0,1,1,1,1)`     | IV    |
| `(1,1,1,1,1)`     | V     |
| `(0,1,0,0,1)`     | VI    |
| `(1,1,0,0,1)`     | VII   |

La calidad de cada tríada sigue la escala mayor diatónica: I, IV y V mayores; ii, iii y vi menores; vii° disminuido.

### Alteraciones (mano derecha)

Los dedos de la mano derecha modifican el acorde que toca la izquierda:

- **Índice levantado** → agrega la **séptima** al acorde.
- **Meñique levantado** → **togglea la calidad**: mayor pasa a menor y menor/disminuido pasa a mayor.
- **Pulgar levantado** → baja el acorde una **octava** (sufijo `(8vb)` en el banner).

Además, la **altura de la mano derecha** controla el volumen: arriba = fuerte, abajo = suave.

## Requisitos

- Python 3.10+ (probado con 3.12).
- Una cámara web.
- Salida de audio.

Dependencias (ver `requirements.txt`):

- `mediapipe`
- `opencv-python`
- `numpy`
- `sounddevice`
- `pytest` (solo para tests)

## Instalación

```bash
# Crear y activar un entorno virtual
python3 -m venv .venv
source .venv/bin/activate   # en macOS/Linux

# Instalar dependencias
pip install -r requirements.txt
```

El modelo `hand_landmarker.task` ya está incluido en el repositorio, así que no hace falta descargarlo.

## Uso

Con el entorno virtual activado:

```bash
python main.py
```

Se abre una ventana con el video de la cámara. Controles:

- **Mano izquierda**: hacé el gesto de un grado (ver tabla) para que suene el acorde.
- **Mano derecha**: subila/bajala para el volumen; levantá índice/meñique/pulgar para alterar el acorde.
- **`[`** : baja la tonalidad un semitono.
- **`]`** : sube la tonalidad un semitono.
- **`ESC`** : cierra el programa.

La tonalidad por defecto es **C mayor**. El banner inferior muestra la tonalidad actual y el volumen; el banner superior muestra el grado y el nombre del acorde que suena.

## Estructura del proyecto

- `main.py` — bucle principal: cámara, detección, dibujo, banners y control por teclado.
- `hand_utils.py` — lectura de dedos, corrección de lateralidad y cálculo de volumen.
- `config.py` — mapeo de gestos a grados y teoría musical (acordes, semitonos, alteraciones).
- `audio_engine.py` — motor de audio en stream continuo con crossfade y rampa de volumen.
- `synth.py` — funciones de síntesis (senos, ADSR, AM/FM, conversión semitono→frecuencia).
- `hand_landmarker.task` — modelo de MediaPipe para detección de manos.
- `tests/` — tests unitarios de los módulos.

## Tests

```bash
pytest
```
