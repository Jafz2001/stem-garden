"""Leer, convertir y medir audio."""
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

FRECUENCIA = 44100  # a la que trabajan los modelos
BARRAS = 200        # de la forma de onda
SILENCIO = -90.0
CASI_NADA = 0.003    # -50 dB: una pista más baja que esto se dibuja plana, no agrandada


def convertir(origen: Path, destino: Path, ganancia: float = 1.0) -> None:
    """Pasa cualquier archivo con audio a WAV flotante estéreo de 44,1 kHz."""
    orden = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(origen), "-map", "0:a:0", "-ac", "2", "-ar", str(FRECUENCIA),
             "-af", f"volume={ganancia}:precision=float", "-c:a", "pcm_f32le", "-f", "wav", str(destino)]
    try:
        hecho = subprocess.run(orden, capture_output=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        raise ValueError("falta instalar ffmpeg") from None
    if hecho.returncode:
        raise ValueError(f"no se pudo leer el audio de {origen.name}: {hecho.stderr.strip()[-300:]}")


def leer(archivo: Path, desde: int = 0, cuantos: int = -1) -> np.ndarray:
    with sf.SoundFile(archivo) as f:
        f.seek(min(desde, f.frames))
        return f.read(cuantos, dtype="float32", always_2d=True)


def escribir(archivo: Path, audio: np.ndarray) -> None:
    sf.write(archivo, audio, FRECUENCIA, "FLOAT")


def decibeles(valor: float) -> float:
    return max(SILENCIO, 20 * float(np.log10(max(valor, 1e-9))))


def energia_de(audio: np.ndarray) -> float:
    return float(np.sqrt(np.mean(audio ** 2))) if len(audio) else 0.0


def medir(audio: np.ndarray) -> dict:
    """Volumen medio en dB y forma de onda: la energía de cada tramo, de 0 a 255 en hexadecimal, dos letras por barra.

    Va relativa al tramo más fuerte de la misma pista. Con los picos, una canción comprimida se ve como un bloque.
    """
    energia = np.array([energia_de(trozo) for trozo in np.array_split(audio, BARRAS)])
    barras = np.round(255 * energia / max(energia.max(), CASI_NADA)).astype(np.uint8)
    return {"nivel": round(decibeles(energia_de(audio)), 1), "forma": barras.tobytes().hex()}


def pcm16(audio: np.ndarray) -> bytes:
    return (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
