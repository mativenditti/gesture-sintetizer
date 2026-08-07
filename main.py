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

# Mapeo de gestos a notas (Grados I al VII)
# Formato: (Pulgar, Índice, Medio, Anular, Meñique)
NOTES = {
    (0, 1, 0, 0, 0): "I",
    (0, 1, 1, 0, 0): "II",
    (0, 1, 1, 1, 0): "III",
    (0, 1, 1, 1, 1): "IV",
    (1, 1, 1, 1, 1): "V",
    (0, 1, 0, 0, 1): "VI",
    (1, 1, 0, 0, 1): "VII",
}

def get_note(finger_position):
    return NOTES.get(finger_position, None)

def get_finger_position(hand_landmarks, handedness_label="Left"):
    lm = hand_landmarks
    fingers = []

    # 1. PULGAR (Ajustado para el frame espejado por cv2.flip)
    if handedness_label == "Left":
        # En imagen espejada, el pulgar izquierdo abierto va hacia la derecha (mayor X)
        thumb = 1 if lm[4].x > lm[2].x else 0
    else:
        # En imagen espejada, el pulgar derecho abierto va hacia la izquierda (menor X)
        thumb = 1 if lm[4].x < lm[2].x else 0
    fingers.append(thumb)

    # 2. ÍNDICE, MEDIO, ANULAR, MEÑIQUE (El eje Y no se afecta por el flip horizontal)
    tips = [8, 12, 16, 20]
    pip_joints = [6, 10, 14, 18]

    for tip, pip in zip(tips, pip_joints):
        if lm[tip].y < lm[pip].y:
            fingers.append(1)  # Levantado
        else:
            fingers.append(0)  # Doblado

    return tuple(fingers)

# Estructura de conexiones de la mano para dibujar
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),             # Pulgar
    (0, 5), (5, 6), (6, 7), (7, 8),             # Índice
    (5, 9), (9, 10), (10, 11), (11, 12),        # Medio
    (9, 13), (13, 14), (14, 15), (15, 16),      # Anular
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20)  # Meñique y Palma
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

        # Espejamos la cámara para una experiencia más natural
        frame = cv2.flip(frame, 1)
        h, w, _ = frame.shape

        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

        frame_timestamp_ms = int(time.time_ns() / 1_000_000)
        landmarker.detect_async(mp_image, frame_timestamp_ms)

        current_result = None
        with result_lock:
            current_result = latest_detection_result

        nota_actual = "Ninguna"

        # DIBUJO Y DETECCIÓN
        if current_result and current_result.hand_landmarks:
            for idx, hand_landmarks in enumerate(current_result.hand_landmarks):

                # Invertimos la etiqueta devuelta por MediaPipe para adaptarla al cv2.flip
                if current_result.handedness and idx < len(current_result.handedness):
                    raw_label = current_result.handedness[idx][0].category_name
                    handedness_label = "Right" if raw_label == "Left" else "Left"
                else:
                    handedness_label = "Left"

                estado_dedos = get_finger_position(hand_landmarks, handedness_label)

                # Si detectamos la mano izquierda visual, actualizamos la nota
                if handedness_label == "Left":
                    nota_detectada = get_note(estado_dedos)
                    if nota_detectada:
                        nota_actual = nota_detectada

                # Dibujar esqueleto y puntos
                points = []
                for lm in hand_landmarks:
                    cx, cy = int(lm.x * w), int(lm.y * h)
                    points.append((cx, cy))

                for start_idx, end_idx in HAND_CONNECTIONS:
                    cv2.line(frame, points[start_idx], points[end_idx], (0, 255, 0), 2)

                for cx, cy in points:
                    cv2.circle(frame, (cx, cy), 5, (0, 0, 255), -1)

                # Etiqueta sobre la mano en pantalla
                cv2.putText(
                    frame,
                    f"Mano: {handedness_label}",
                    (points[0][0] - 50, points[0][1] - 20),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2
                )

        # --- DIBUJAR BANNER DE NOTA ACTUAL (ARRIBA CENTRADO) ---
        texto_label = nota_actual
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 1.2
        thickness = 3

        (text_w, text_h), baseline = cv2.getTextSize(texto_label, font, font_scale, thickness)
        text_x = int((w - text_w) / 2)
        text_y = 50

        # Fondo semi-transparente
        overlay = frame.copy()
        padding = 15
        cv2.rectangle(
            overlay,
            (text_x - padding, text_y - text_h - padding),
            (text_x + text_w + padding, text_y + padding),
            (0, 0, 0),
            -1
        )
        cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)

        # Texto de la nota actual
        cv2.putText(
            frame,
            texto_label,
            (text_x, text_y),
            font,
            font_scale,
            (0, 255, 255),
            thickness
        )

        cv2.imshow("Hand Tracking Stream - Gestos Musicales", frame)

        if cv2.waitKey(1) & 0xFF == 27:  # Presionar ESC para salir
            break

    vc.release()
    cv2.destroyAllWindows()