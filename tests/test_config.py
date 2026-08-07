from config import (
    NOTES,
    ROMAN_DEGREES,
    get_chord,
    get_chord_semitones,
    get_altered_semitones,
    get_altered_chord_name,
)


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


NO_ALT = {"septima": False, "toggle_calidad": False, "octava_abajo": False}


def test_altered_semitones_no_alterations_matches_base():
    assert get_altered_semitones("C", "I", NO_ALT) == get_chord_semitones("C", "I")
    assert get_altered_semitones("C", "II", NO_ALT) == get_chord_semitones("C", "II")


def test_altered_semitones_seventh_by_quality():
    # C mayor I (mayor) -> séptima mayor +11
    assert get_altered_semitones(
        "C", "I", {"septima": True, "toggle_calidad": False, "octava_abajo": False}
    ) == [0, 4, 7, 11]
    # C mayor II (Dm, menor) -> séptima menor +10
    assert get_altered_semitones(
        "C", "II", {"septima": True, "toggle_calidad": False, "octava_abajo": False}
    ) == [2, 5, 9, 12]
    # C mayor VII (Bdim) -> séptima disminuida +9
    assert get_altered_semitones(
        "C", "VII", {"septima": True, "toggle_calidad": False, "octava_abajo": False}
    ) == [11, 14, 17, 20]


def test_altered_semitones_toggle_major_grade_to_minor():
    assert get_altered_semitones(
        "C", "I", {"septima": False, "toggle_calidad": True, "octava_abajo": False}
    ) == [0, 3, 7]


def test_altered_semitones_octave_down():
    assert get_altered_semitones(
        "C", "I", {"septima": False, "toggle_calidad": False, "octava_abajo": True}
    ) == [-12, -8, -5]


def test_altered_semitones_toggle_plus_seventh_uses_toggled_quality():
    # toggle a menor -> séptima menor (+10), no la mayor del grado I
    assert get_altered_semitones(
        "C", "I", {"septima": True, "toggle_calidad": True, "octava_abajo": False}
    ) == [0, 3, 7, 10]


def test_altered_semitones_unknown_degree_returns_none():
    assert get_altered_semitones("C", "VIII", NO_ALT) is None


def test_altered_semitones_all_flags_combined():
    # C mayor I con menor+séptima+octava abajo:
    # toggle a menor -> séptima menor -> [0,3,7], +10 -> +10, octava abajo -> -12 a todo
    assert get_altered_semitones(
        "C", "I", {"septima": True, "toggle_calidad": True, "octava_abajo": True}
    ) == [-12, -9, -5, -2]


def test_altered_chord_name_no_alterations():
    assert get_altered_chord_name("C", "I", NO_ALT) == "C"
    assert get_altered_chord_name("C", "II", NO_ALT) == "Dm"


def test_altered_chord_name_seventh():
    assert get_altered_chord_name(
        "C", "I", {"septima": True, "toggle_calidad": False, "octava_abajo": False}
    ) == "C7"
    assert get_altered_chord_name(
        "C", "VII", {"septima": True, "toggle_calidad": False, "octava_abajo": False}
    ) == "Bdim7"


def test_altered_chord_name_toggle_major_grade_to_minor():
    assert get_altered_chord_name(
        "C", "I", {"septima": False, "toggle_calidad": True, "octava_abajo": False}
    ) == "Cm"


def test_altered_chord_name_toggle_plus_seventh():
    assert get_altered_chord_name(
        "C", "I", {"septima": True, "toggle_calidad": True, "octava_abajo": False}
    ) == "Cm7"


def test_altered_chord_name_octave_down_adds_suffix():
    assert get_altered_chord_name(
        "C", "I", {"septima": False, "toggle_calidad": False, "octava_abajo": True}
    ) == "C (8vb)"


def test_altered_chord_name_all_flags_combined():
    assert get_altered_chord_name(
        "C", "I", {"septima": True, "toggle_calidad": True, "octava_abajo": True}
    ) == "Cm7 (8vb)"


def test_altered_chord_name_unknown_degree_returns_none():
    assert get_altered_chord_name("C", "VIII", NO_ALT) is None


def test_altered_semitones_toggle_minor_grade_to_major():
    # C mayor grado II es Dm (menor); con toggle -> D mayor.
    assert get_altered_semitones(
        "C", "II", {"septima": False, "toggle_calidad": True, "octava_abajo": False}
    ) == [2, 6, 9]


def test_altered_semitones_toggle_dim_grade_to_major():
    # C mayor grado VII es Bdim; con toggle -> B mayor.
    assert get_altered_semitones(
        "C", "VII", {"septima": False, "toggle_calidad": True, "octava_abajo": False}
    ) == [11, 15, 18]


def test_altered_semitones_toggle_minor_grade_with_seventh_uses_major():
    # Grado II (Dm) con toggle -> mayor, y la séptima usa la calidad toggleada
    # (séptima mayor +11): D, F#, A, C#.
    assert get_altered_semitones(
        "C", "II", {"septima": True, "toggle_calidad": True, "octava_abajo": False}
    ) == [2, 6, 9, 13]


def test_altered_chord_name_toggle_minor_grade_to_major():
    assert get_altered_chord_name(
        "C", "II", {"septima": False, "toggle_calidad": True, "octava_abajo": False}
    ) == "D"


def test_altered_chord_name_toggle_dim_grade_to_major():
    assert get_altered_chord_name(
        "C", "VII", {"septima": False, "toggle_calidad": True, "octava_abajo": False}
    ) == "B"


def test_altered_chord_name_toggle_minor_grade_with_seventh():
    assert get_altered_chord_name(
        "C", "II", {"septima": True, "toggle_calidad": True, "octava_abajo": False}
    ) == "D7"
