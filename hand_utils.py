# hand_utils.py

def get_finger_position(hand_landmarks, handedness_label="Left"):
    """
    Evalúa qué dedos están levantados (1) o doblados (0).
    Soporta imagen espejada (cv2.flip).
    """
    lm = hand_landmarks
    fingers = []

    # 1. PULGAR (Ajustado para el frame espejado por cv2.flip)
    if handedness_label == "Left":
        thumb = 1 if lm[4].x > lm[2].x else 0
    else:
        thumb = 1 if lm[4].x < lm[2].x else 0
    fingers.append(thumb)

    # 2. ÍNDICE, MEDIO, ANULAR, MEÑIQUE
    tips = [8, 12, 16, 20]
    pip_joints = [6, 10, 14, 18]

    for tip, pip in zip(tips, pip_joints):
        if lm[tip].y < lm[pip].y:
            fingers.append(1)  # Levantado
        else:
            fingers.append(0)  # Doblado

    return tuple(fingers)


def get_corrected_handedness(current_result, idx):
    """
    Invierte la etiqueta devuelta por MediaPipe para adaptarla al cv2.flip.
    """
    if current_result.handedness and idx < len(current_result.handedness):
        raw_label = current_result.handedness[idx][0].category_name
        return "Right" if raw_label == "Left" else "Left"
    return "Left"