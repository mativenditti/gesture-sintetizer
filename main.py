import time
import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import threading

# --- Configuración de MediaPipe Tasks ---
BaseOptions = mp.tasks.BaseOptions
HandLandmarker = mp.tasks.vision.HandLandmarker
HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions
HandLandmarkerResult = mp.tasks.vision.HandLandmarkerResult
VisionRunningMode = mp.tasks.vision.RunningMode

model_path = './hand_landmarker.task'

# Estructura de conexiones de la mano (qué punto se une con cuál)
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),           # Pulgar
    (0, 5), (5, 6), (6, 7), (7, 8),           # Índice
    (5, 9), (9, 10), (10, 11), (11, 12),      # Medio
    (9, 13), (13, 14), (14, 15), (15, 16),    # Anular
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20) # Meñique y Palma
]

result_lock = threading.Lock()
latest_detection_result = None

def on_detection_result(result: HandLandmarkerResult, output_image: mp.Image, timestamp_ms: int):
    global latest_detection_result
    with result_lock:
        latest_detection_result = result

options = HandLandmarkerOptions(
    base_options=BaseOptions(model_asset_path=model_path),
    running_mode=VisionRunningMode.LIVE_STREAM,
    num_hands=2,
    result_callback=on_detection_result
)

with HandLandmarker.create_from_options(options) as landmarker:
    vc = cv2.VideoCapture(0)

    if not vc.isOpened():
        print("Error: No se pudo abrir la cámara")
        exit()

    while True:
        rval, frame = vc.read()
        if not rval:
            break

        frame = cv2.flip(frame, 1)
        h, w, _ = frame.shape  # Dimensiones del frame

        # Conversión a RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

        # Enviar a procesar
        frame_timestamp_ms = int(time.time_ns() / 1_000_000)
        landmarker.detect_async(mp_image, frame_timestamp_ms)

        # Leer resultados guardados por el callback
        current_result = None
        with result_lock:
            current_result = latest_detection_result

        # DIBUJAR PUNTOS Y LÍNEAS
        if current_result and current_result.hand_landmarks:
            for hand_landmarks in current_result.hand_landmarks:
                # 1. Convertir coordenadas normalizadas a píxeles
                points = []
                for lm in hand_landmarks:
                    cx, cy = int(lm.x * w), int(lm.y * h)
                    points.append((cx, cy))

                # 2. Dibujar las líneas de conexión
                for start_idx, end_idx in HAND_CONNECTIONS:
                    cv2.line(frame, points[start_idx], points[end_idx], (0, 255, 0), 2)

                # 3. Dibujar los puntos (landmarks)
                for cx, cy in points:
                    cv2.circle(frame, (cx, cy), 5, (0, 0, 255), -1)

        cv2.imshow("Hand Tracking Stream", frame)

        if cv2.waitKey(1) & 0xFF == 27:
            break

    vc.release()
    cv2.destroyAllWindows()