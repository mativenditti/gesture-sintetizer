import numpy as np
import pytest

from audio_engine import render_block, render_block_v2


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


def test_render_block_gain_ramp_moves_toward_target():
    # Partiendo de gain 0 hacia target 1.0, el gain final sube pero no se pasa.
    _, _, gain_out = render_block_v2(
        [440.0], [0.0], gain=0.0, target_gain=1.0, frames=64, sample_rate=44100,
        ramp_per_block=0.5,
    )
    assert 0.0 < gain_out <= 1.0


def test_render_block_gain_ramp_reaches_target_eventually():
    gain = 0.0
    phases = [0.0]
    for _ in range(50):
        _, phases, gain = render_block_v2(
            [440.0], phases, gain=gain, target_gain=0.5, frames=64, sample_rate=44100,
            ramp_per_block=0.5,
        )
    assert gain == pytest.approx(0.5, abs=1e-3)


def test_render_block_crossfade_outgoing_decays():
    # Con acorde saliente y peso que decae, su aporte tiende a 0.
    block, _, _ = render_block_v2(
        [], [], gain=1.0, target_gain=1.0, frames=128, sample_rate=44100,
        out_freqs=[440.0], out_phases=[0.0], out_weight=0.0,
    )
    # out_weight 0 => el saliente no aporta; con freqs actuales vacías => silencio.
    assert np.abs(block).max() == pytest.approx(0.0, abs=1e-9)
