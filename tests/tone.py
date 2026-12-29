"""Writes a few seconds of bass and thumps, to try the models without using anyone's song."""
import sys

import numpy as np
import soundfile as sf

SAMPLE_RATE = 44100
t = np.arange(6 * SAMPLE_RATE) / SAMPLE_RATE
thump = np.exp(-12 * (t % 0.5)) * np.sin(2 * np.pi * 60 * (t % 0.5))
bass = 0.3 * np.sign(np.sin(2 * np.pi * 110 * t))
sf.write(sys.argv[1], np.stack([0.5 * thump + bass] * 2, 1), SAMPLE_RATE)
