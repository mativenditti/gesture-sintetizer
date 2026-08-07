import numpy as np
import sounddevice as sd

def white_noise(duration: float=1.0, amplitud: float=0.5, sample_rate: int=44100) -> np.array:
    """
    Generate white noise
    """
    n_samples = int(duration * sample_rate)
    noise = np.random.uniform(-1, 1, n_samples)

    noise *= amplitud
    return noise

def sine_tone(frequency: int=440, duration: float=1.0, amplitude: float=0.5, sample_rate: int=44100):
    """
    Generate a sine tone
    """
    n_samples = int(duration * sample_rate)

    time_points = np.linspace(0, duration, n_samples, False)
    sine = np.sin(2*np.pi*frequency*time_points)

    sine *= amplitude
    return sine

def note_frequency(semitone):
    """Convierte un semitono absoluto (desde C) a frecuencia en Hz.

    A (semitono 9) -> 440 Hz. C (semitono 0) -> ~261.63 Hz.
    """
    return 440.0 * 2 ** ((semitone - 9) / 12)

def apply_envelope(sound: np.array, adsr: list, sample_rate: int=44100) -> np.array:
    """
    Apply an ADSR envelope to a sound
    """

    sound = sound.copy()
    attack_samples = int(adsr[0]*sample_rate)
    decay_samples = int(adsr[1]*sample_rate)
    release_samples = int(adsr[3]*sample_rate)
    sustain_samples = len(sound) - (attack_samples + decay_samples + release_samples)

    # Attack
    sound[:attack_samples] *= np.linspace(0, 1, attack_samples)
    
    # Decay
    sound[attack_samples:attack_samples+decay_samples] *= np.linspace(1, adsr[2], decay_samples)

    # Sustain
    sound[attack_samples+decay_samples:attack_samples+decay_samples+sustain_samples] *= adsr[2]

    # Release
    sound[attack_samples+decay_samples+sustain_samples:] *= np.linspace(adsr[2], 0, release_samples)

    return sound

def build_chord(semitones, duration=0.6, amplitude=0.4, sample_rate=44100):
    """Construye el buffer de audio de un acorde (tríada) a partir de una lista
    de semitonos absolutos. Suma un sine_tone por nota (amplitud repartida) y
    aplica un envelope ADSR suave para evitar clicks.

    `duration` debe ser >= 0.3s: el ADSR fijo (attack+decay+release = 0.3s)
    deja el sustain en negativo para duraciones más cortas.
    `semitones` no puede estar vacío (se divide la amplitud por su longitud).
    """
    per_note_amplitude = amplitude / len(semitones)
    mix = sum(
        sine_tone(note_frequency(s), duration, per_note_amplitude, sample_rate)
        for s in semitones
    )
    return apply_envelope(mix, [0.05, 0.1, 0.7, 0.15], sample_rate)

def am_synthesis(carrier_frequency: float, modulator_wave: np.array, modulation_index: float=0.5, amplitude: float=0.5, sample_rate: int=44100) -> np.array:
    """
    Generates an AM synthesis waveform.
    """

    # Calculate the total number of samples required
    total_samples = len(modulator_wave)

    # Create an array of time points
    time_points = np.arange(total_samples)/sample_rate

    # Generate the carrier wave
    carrier_wave = np.sin(2*np.pi*carrier_frequency*time_points)
    
    # Apply the AM synthesis formula
    am_wave = (1 + modulation_index * modulator_wave) * carrier_wave
    
    # Normalize to the specified amplitude
    max_amplitude = np.max(np.abs(am_wave))
    am_wave = amplitude * (am_wave/max_amplitude)

    return am_wave

def fm_synthesis(carrier_frequency: float, modulator_wave: np.array, modulation_index: float=3, amplitude: float=0.5, sample_rate: int=44100) -> np.array:
    """
    Generates an FM synthesis waveform.
    """

    # Calculate the total number of samples required
    total_samples = len(modulator_wave)

    # Generate an array of time points
    time_points = np.arange(total_samples)/sample_rate

    # Create the FM signal
    fm_wave = np.sin(2*np.pi*carrier_frequency*time_points+modulation_index*modulator_wave)

    # Normalize to the specified amplitude
    max_amplitude = np.max(np.abs(fm_wave))
    fm_wave = amplitude * (fm_wave/max_amplitude)

    return fm_wave


def harmonics():
    sine_1 = sine_tone(200, 1, 0.6)
    sine_2 = sine_tone(400, 1, 0.3)
    sine_3 = sine_tone(800, 1, 0.2)
    mysound = sum([sine_1, sine_2, sine_3])

    sd.play(mysound)
    sd.wait()

def adsr():
    my_sound = sine_tone(frequency=300, duration=2)
    my_sound = apply_envelope(my_sound, [0.5, 0.2, 0.6, 0.5])
    my_sound2 = sine_tone(frequency=900, duration=2)
    my_sound += apply_envelope(my_sound2, [1, 0.2, 0.5, 0.2])

    sd.play(my_sound)
    sd.wait()

def am_fm():
    my_modulator = sine_tone(3, 3)
    
    modulated_sound = am_synthesis(2, my_modulator)
    modulated_sound = am_synthesis(440, modulated_sound)
    modulated_sound = fm_synthesis(217, modulated_sound, modulation_index=5)
    modulated_sound = fm_synthesis(2, modulated_sound)
    modulated_sound = am_synthesis(110, modulated_sound)
    modulated_sound = fm_synthesis(220, modulated_sound, modulation_index=5)

    sd.play(modulated_sound)
    sd.wait()

if __name__ == "__main__":
    am_fm()