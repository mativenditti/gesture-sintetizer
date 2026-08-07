import pytest

from synth import note_frequency, build_chord


def test_a_is_440():
    assert note_frequency(9) == pytest.approx(440.0)


def test_a_one_octave_up_is_880():
    assert note_frequency(21) == pytest.approx(880.0)


def test_c_is_261_63():
    assert note_frequency(0) == pytest.approx(261.63, abs=0.01)


def test_build_chord_buffer_length():
    buffer = build_chord([0, 4, 7], duration=0.6, sample_rate=44100)
    assert len(buffer) == int(0.6 * 44100)


def test_build_chord_does_not_clip():
    buffer = build_chord([0, 4, 7], duration=0.6, amplitude=0.4, sample_rate=44100)
    assert abs(buffer).max() <= 1.0
