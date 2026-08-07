from config import NOTES, ROMAN_DEGREES, get_chord, get_chord_semitones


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


def test_all_gesture_degrees_are_translatable():
    # Todo grado producido por un gesto debe ser un grado válido para get_chord,
    # así el banner nunca muestra "grado - None".
    assert set(NOTES.values()) <= set(ROMAN_DEGREES)


def test_chord_semitones_c_major():
    # C mayor: I = C (mayor) -> [0,4,7]; II = Dm -> [2,5,9]; VII = Bdim -> [11,14,17]
    assert get_chord_semitones("C", "I") == [0, 4, 7]
    assert get_chord_semitones("C", "II") == [2, 5, 9]
    assert get_chord_semitones("C", "VII") == [11, 14, 17]


def test_chord_semitones_g_major():
    # G mayor: I = G -> raíz 7, mayor -> [7,11,14]; II = Am -> raíz 9, menor -> [9,12,16]
    assert get_chord_semitones("G", "I") == [7, 11, 14]
    assert get_chord_semitones("G", "II") == [9, 12, 16]


def test_chord_semitones_unknown_degree_returns_none():
    assert get_chord_semitones("C", "VIII") is None
