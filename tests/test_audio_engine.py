import numpy as np
import pytest

from audio_engine import render_block


def test_render_block_length_and_type():
    block, phases = render_block([440.0], [0.0], gain=1.0, frames=100, sample_rate=44100)
    assert len(block) == 100
    assert len(phases) == 1


def test_render_block_empty_freqs_is_silence():
    block, phases = render_block([], [], gain=1.0, frames=100, sample_rate=44100)
    assert np.all(block == 0.0)
    assert phases == []


def test_render_block_phase_continuity():
    # Dos bloques consecutivos con la misma frecuencia deben empalmar:
    # la fase devuelta por el primero es la fase inicial del segundo.
    freqs = [440.0]
    block1, phases1 = render_block(freqs, [0.0], gain=1.0, frames=64, sample_rate=44100)
    block2, phases2 = render_block(freqs, phases1, gain=1.0, frames=64, sample_rate=44100)
    # La primera muestra del bloque 2 es sin(phases1[0]); reconstruimos y comparamos.
    expected_first = np.sin(phases1[0])
    assert block2[0] == pytest.approx(expected_first, abs=1e-6)


def test_render_block_does_not_clip():
    block, _ = render_block(
        [261.63, 329.63, 392.0], [0.0, 0.0, 0.0], gain=1.0, frames=512, sample_rate=44100
    )
    assert np.abs(block).max() <= 1.0


def test_render_block_mismatched_lengths_raises():
    with pytest.raises(AssertionError):
        render_block([440.0, 550.0], [0.0], gain=1.0, frames=64, sample_rate=44100)
