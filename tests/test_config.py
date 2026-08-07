from config import NOTES, ROMAN_DEGREES, get_chord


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
