import threading

import numpy as np
import sounddevice as sd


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


class AudioEngine:
    """Motor de audio de stream continuo. main.py empuja estado con
    set_chord/set_volume; el callback sintetiza en tiempo real."""

    def __init__(self, sample_rate=44100, crossfade_decay=0.2, ramp_per_block=0.5):
        self.sample_rate = sample_rate
        self._lock = threading.Lock()
        # estado objetivo (escrito por el hilo de video)
        self._target_freqs = []
        self._target_volume = 0.0
        # estado del callback (solo hilo de audio)
        self._cur_freqs = []
        self._phases = []
        self._gain = 0.0
        self._out_freqs = []
        self._out_phases = []
        self._out_weight = 0.0
        self._crossfade_decay = crossfade_decay
        self._ramp_per_block = ramp_per_block
        self._stream = None

    def start(self):
        self._stream = sd.OutputStream(
            samplerate=self.sample_rate,
            channels=1,
            callback=self._callback,
        )
        self._stream.start()

    def stop(self):
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None

    def set_chord(self, semitones):
        from synth import note_frequency

        freqs = []
        if semitones:
            freqs = [note_frequency(s) for s in semitones]
        with self._lock:
            self._target_freqs = freqs

    def set_volume(self, v):
        with self._lock:
            self._target_volume = float(v)

    def _callback(self, outdata, frames, time_info, status):
        # Corre en el hilo de audio de PortAudio: no bloquear, no I/O, no prints.
        with self._lock:
            target_freqs = list(self._target_freqs)
            target_volume = self._target_volume

        # ¿cambió el acorde? -> iniciar crossfade: el actual pasa a saliente
        if target_freqs != self._cur_freqs:
            if self._cur_freqs:  # solo hacemos crossfade si había un acorde saliente real
                self._out_freqs = self._cur_freqs
                self._out_phases = self._phases
                self._out_weight = 1.0
            self._cur_freqs = target_freqs
            self._phases = [0.0] * len(target_freqs)

        block, self._phases, self._gain = render_block_v2(
            self._cur_freqs,
            self._phases,
            self._gain,
            target_volume,
            frames,
            self.sample_rate,
            ramp_per_block=self._ramp_per_block,
            out_freqs=self._out_freqs,
            out_phases=self._out_phases,
            out_weight=self._out_weight,
        )

        # decae el crossfade
        if self._out_weight > 0.0:
            self._out_weight = max(0.0, self._out_weight - self._crossfade_decay)
            if self._out_weight == 0.0:
                self._out_freqs = []
                self._out_phases = []

        outdata[:, 0] = block
