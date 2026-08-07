import numpy as np


def render_block(freqs, phases, gain, frames, sample_rate):
    """Sintetiza un bloque de `frames` muestras sumando un seno por frecuencia,
    manteniendo la fase entre bloques.

    Devuelve (block, new_phases):
    - block: np.ndarray de `frames` muestras (float), amplitud repartida entre
      las notas y escalada por `gain`.
    - new_phases: lista de fases finales (una por frecuencia) para el próximo bloque.

    Con `freqs` vacío devuelve silencio (ceros) y fases vacías.
    Asume `gain <= 1`: como la amplitud se divide por la cantidad de notas, el
    llamador es responsable de mantener `gain` acotado para que el bloque quede
    en [-1, 1].
    """
    block = np.zeros(frames, dtype=np.float64)
    if not freqs:
        return block, []

    assert len(freqs) == len(phases), "freqs y phases deben tener la misma longitud"

    new_phases = []
    n = len(freqs)
    for f, ph in zip(freqs, phases):
        # ángulos por muestra: ph + 2π f t, con t = 0..frames-1 muestras.
        # La muestra 0 usa la fase entrante `ph` tal cual, y la fase que se
        # devuelve es el ángulo que le tocaría a la muestra `frames` (la
        # primera del próximo bloque), para empalmar sin salto.
        t = np.arange(0, frames)
        angles = ph + 2.0 * np.pi * f * t / sample_rate
        block += np.sin(angles)
        next_angle = ph + 2.0 * np.pi * f * frames / sample_rate
        new_phases.append(float(next_angle % (2.0 * np.pi)))

    block *= gain / n
    return block, new_phases


def render_block_v2(
    freqs,
    phases,
    gain,
    target_gain,
    frames,
    sample_rate,
    ramp_per_block=0.5,
    out_freqs=None,
    out_phases=None,
    out_weight=0.0,
):
    """Sintetiza un bloque con rampa de ganancia y crossfade opcional.

    - Rampa: el gain se mueve hacia target_gain una fracción `ramp_per_block`
      del faltante por bloque; el bloque usa el gain final alcanzado.
    - Crossfade: si hay `out_freqs` (acorde saliente), se mezcla su bloque
      escalado por `out_weight` (0..1). El acorde actual usa peso 1.

    Devuelve (block, new_phases, gain_out). `new_phases` corresponde al acorde
    actual (`freqs`). Las fases del saliente no se devuelven (el saliente se
    descarta cuando out_weight llega a 0, gestionado por el AudioEngine).
    """
    gain_out = gain + (target_gain - gain) * ramp_per_block
    block, new_phases = render_block(freqs, phases, gain_out, frames, sample_rate)
    if out_freqs:
        out_block, _ = render_block(out_freqs, out_phases, gain_out, frames, sample_rate)
        block = block + out_block * out_weight
    return block, new_phases, gain_out
