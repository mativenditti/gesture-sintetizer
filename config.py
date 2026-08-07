# Mapeo de gestos a grados musicales
# Formato de tupla: (Pulgar, Índice, Medio, Anular, Meñique)
NOTES = {
    (0, 1, 0, 0, 0): "I",
    (0, 1, 1, 0, 0): "II",
    (0, 1, 1, 1, 0): "III",
    (0, 1, 1, 1, 1): "IV",
    (1, 1, 1, 1, 1): "V",
    (0, 1, 0, 0, 1): "VI",
    (1, 1, 0, 0, 1): "VII",
}

# Las 12 tónicas cromáticas (notación con sostenidos)
CHROMATIC = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Semitonos desde la tónica para los grados I..VII de la escala mayor
MAJOR_STEPS = [0, 2, 4, 5, 7, 9, 11]

# Calidad de la tríada de cada grado en modo mayor
# I, IV, V mayores; ii, iii, vi menores; vii° disminuido
MAJOR_QUALITIES = ["", "m", "m", "", "", "m", "dim"]

# Conexiones entre landmarks para dibujar el esqueleto
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),             # Pulgar
    (0, 5), (5, 6), (6, 7), (7, 8),             # Índice
    (5, 9), (9, 10), (10, 11), (11, 12),        # Medio
    (9, 13), (13, 14), (14, 15), (15, 16),      # Anular
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20)  # Meñique y Palma
]


def get_note(finger_position):
    """Devuelve el grado musical según la tupla de dedos levantados."""
    return NOTES.get(finger_position, None)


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


# Semitonos de la tríada según la calidad del acorde
INTERVALS = {"": [0, 4, 7], "m": [0, 3, 7], "dim": [0, 3, 6]}


def get_chord_semitones(tonic, degree):
    """Devuelve los 3 semitonos absolutos (desde C) de la tríada del acorde,
    o None si el grado no es válido.

    Ej: get_chord_semitones("C", "II") -> [2, 5, 9] (Dm = D, F, A).
    """
    if degree not in ROMAN_DEGREES:
        return None
    i = ROMAN_DEGREES.index(degree)
    root_index = (CHROMATIC.index(tonic) + MAJOR_STEPS[i]) % 12
    quality = MAJOR_QUALITIES[i]
    return [root_index + s for s in INTERVALS[quality]]


# Séptima a agregar según la calidad efectiva de la tríada
SEVENTHS = {"": 11, "m": 10, "dim": 9}


def _effective_quality(degree_index, alteraciones):
    """Calidad efectiva del acorde. Con el toggle del meñique, invierte la
    calidad diatónica: menor o dim -> mayor; mayor -> menor."""
    quality = MAJOR_QUALITIES[degree_index]
    if alteraciones.get("toggle_calidad", False):
        return "m" if quality == "" else ""
    return quality


def get_altered_semitones(tonic, degree, alteraciones):
    """Semitonos del acorde con las alteraciones de la mano derecha aplicadas,
    o None si el grado es inválido.

    Orden: calidad (toggle mayor/menor) -> séptima -> octava abajo.
    """
    if degree not in ROMAN_DEGREES:
        return None
    i = ROMAN_DEGREES.index(degree)
    root_index = (CHROMATIC.index(tonic) + MAJOR_STEPS[i]) % 12
    quality = _effective_quality(i, alteraciones)
    notas = [root_index + s for s in INTERVALS[quality]]
    if alteraciones.get("septima", False):
        notas.append(root_index + SEVENTHS[quality])
    if alteraciones.get("octava_abajo", False):
        notas = [n - 12 for n in notas]
    return notas


def get_altered_chord_name(tonic, degree, alteraciones):
    """Nombre del acorde alterado para el banner, o None si el grado es inválido.

    Ej: get_altered_chord_name("C", "I", {"septima": True, "toggle_calidad": True,
    "octava_abajo": False}) -> "Cm7". La octava abajo agrega el sufijo " (8vb)".
    """
    if degree not in ROMAN_DEGREES:
        return None
    i = ROMAN_DEGREES.index(degree)
    root_index = (CHROMATIC.index(tonic) + MAJOR_STEPS[i]) % 12
    quality = _effective_quality(i, alteraciones)
    sufijo = quality
    if alteraciones.get("septima", False):
        sufijo = sufijo + "7"
    nombre = f"{CHROMATIC[root_index]}{sufijo}"
    if alteraciones.get("octava_abajo", False):
        nombre = nombre + " (8vb)"
    return nombre