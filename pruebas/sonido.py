"""Escribe unos segundos de bajo y golpes, para probar los modelos sin usar la canción de nadie."""
import sys

import numpy as np
import soundfile as sf

FRECUENCIA = 44100
t = np.arange(6 * FRECUENCIA) / FRECUENCIA
golpe = np.exp(-12 * (t % 0.5)) * np.sin(2 * np.pi * 60 * (t % 0.5))
bajo = 0.3 * np.sign(np.sin(2 * np.pi * 110 * t))
sf.write(sys.argv[1], np.stack([0.5 * golpe + bajo] * 2, 1), FRECUENCIA)
