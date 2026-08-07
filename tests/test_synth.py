import pytest

from synth import note_frequency


def test_a_is_440():
    assert note_frequency(9) == pytest.approx(440.0)


def test_a_one_octave_up_is_880():
    assert note_frequency(21) == pytest.approx(880.0)


def test_c_is_261_63():
    assert note_frequency(0) == pytest.approx(261.63, abs=0.01)

