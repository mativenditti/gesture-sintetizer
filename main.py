# main.py
import threading
import time
import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

# --- IMPORTACIONES DE NUESTROS MÓDULOS ---
from config import (
    CHROMATIC,
    HAND_CONNECTIONS,
    get_note,
    get_altered_chord_name,
    get_altered_semitones,
)
from hand_utils import get_corrected_handedness, get_finger_position, height_to_volume
from audio_engine import AudioEngine

# --- Configuración de MediaPipe Tasks ---
BaseOptions = mp.tasks.BaseOptions
HandLandmarker = mp.tasks.vision.HandLandmarker
HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions
HandLandmarkerResult = mp.tasks.vision.HandLandmarkerResult
VisionRunningMode = mp.tasks.vision.RunningMode

model_path = "./hand_landmarker.task"

result_lock = threading.Lock()
latest_detection_result = None


def on_detection_result(
    result: HandLandmarkerResult, output_image: mp.Image, timestamp_ms: int
):
    global latest_detection_result
    with result_lock:
        latest_detection_result = result


options = HandLandmarkerOptions(
    base_options=BaseOptions(model_asset_path=model_path),
    running_mode=VisionRunningMode.LIVE_STREAM,
    num_hands=2,
    result_callback=on_detection_result,
)

with HandLandmarker.create_from_options(options) as landmarker:
    vc = cv2.VideoCapture(0)

    if not vc.isOpened():
        print("Error: No se pudo abrir la cámara")
        exit()

    tonic_index = 0  # 0 = C mayor
    acorde_sonando = None

    engine = AudioEngine()
    try:
        engine.start()
    except Exception as e:
        print(f"Audio no disponible: {e}")

    try:
        while True:
            rval, frame = vc.read()
            if not rval:
                break

            frame = cv2.flip(frame, 1)
            h, w, _ = frame.shape

            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

            frame_timestamp_ms = int(time.time_ns() / 1_000_000)
            landmarker.detect_async(mp_image, frame_timestamp_ms)

            current_result = None
            with result_lock:
                current_result = latest_detection_result

            grado_actual = None
            volumen_actual = 0.0
            alteraciones = {"septima": False, "toggle_calidad": False, "octava_abajo": False}

            # DIBUJO Y DETECCIÓN
            if current_result and current_result.hand_landmarks:
                for idx, hand_landmarks in enumerate(
                    current_result.hand_landmarks
                ):

                    handedness_label = get_corrected_handedness(
                        current_result, idx
                    )
                    estado_dedos = get_finger_position(
                        hand_landmarks, handedness_label
                    )

                    if handedness_label == "Left":
                        grado_detectado = get_note(estado_dedos)
                        if grado_detectado:
                            grado_actual = grado_detectado
                    elif handedness_label == "Right":
                        volumen_actual = height_to_volume(hand_landmarks[0].y)
                        alteraciones = {
                            "septima": estado_dedos[1] == 1,
                            "toggle_calidad": estado_dedos[4] == 1,
                            "octava_abajo": estado_dedos[0] == 1,
                        }

                    # Convertir coordenadas a píxeles
                    points = [
                        (int(lm.x * w), int(lm.y * h)) for lm in hand_landmarks
                    ]

                    # Dibujar esqueleto y puntos
                    for start_idx, end_idx in HAND_CONNECTIONS:
                        cv2.line(
                            frame,
                            points[start_idx],
                            points[end_idx],
                            (0, 255, 0),
                            2,
                        )

                    for cx, cy in points:
                        cv2.circle(frame, (cx, cy), 5, (0, 0, 255), -1)

                    # Etiqueta sobre la mano
                    cv2.putText(
                        frame,
                        f"Mano: {handedness_label}",
                        (points[0][0] - 50, points[0][1] - 20),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (255, 255, 255),
                        2,
                    )

            # --- BANNER SUPERIOR ---
            if grado_actual:
                acorde = get_altered_chord_name(
                    CHROMATIC[tonic_index], grado_actual, alteraciones
                )
                texto_label = f"Nota Actual: {grado_actual} - {acorde}"
                if acorde != acorde_sonando:
                    semitonos = get_altered_semitones(
                        CHROMATIC[tonic_index], grado_actual, alteraciones
                    )
                    engine.set_chord(semitonos)
                    acorde_sonando = acorde
            else:
                texto_label = "Nota Actual: Ninguna"
                if acorde_sonando is not None:
                    engine.set_chord(None)
                    acorde_sonando = None
            engine.set_volume(volumen_actual)
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 1.2
            thickness = 3

            (text_w, text_h), _ = cv2.getTextSize(
                texto_label, font, font_scale, thickness
            )
            text_x = int((w - text_w) / 2)
            text_y = 50

            overlay = frame.copy()
            padding = 15
            cv2.rectangle(
                overlay,
                (text_x - padding, text_y - text_h - padding),
                (text_x + text_w + padding, text_y + padding),
                (0, 0, 0),
                -1,
            )
            cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)

            cv2.putText(
                frame,
                texto_label,
                (text_x, text_y),
                font,
                font_scale,
                (0, 255, 255),
                thickness,
            )

            # --- BANNER DE ESCALA (esquina inferior izquierda) ---
            vol_texto = f"{volumen_actual:.2f}" if volumen_actual > 0.0 else "--"
            escala_label = (
                f"Escala: {CHROMATIC[tonic_index]} mayor  ([ ] cambia)  |  Vol: {vol_texto}"
            )
            cv2.putText(
                frame,
                escala_label,
                (20, h - 20),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 255),
                2,
            )

            cv2.imshow("Hand Tracking Stream - Gestos Musicales", frame)

            key = cv2.waitKey(1) & 0xFF
            if key == 27:  # ESC
                break
            elif key == ord("["):
                tonic_index = (tonic_index - 1) % 12
            elif key == ord("]"):
                tonic_index = (tonic_index + 1) % 12
    finally:
        vc.release()
        cv2.destroyAllWindows()
        engine.stop()
