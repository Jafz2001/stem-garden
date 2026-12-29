"""Qué se separa, en qué orden y con qué modelo. Todo lo demás se deriva de estas tablas."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Pista:
    clave: str
    nombre: str
    archivo: str
    madre: str | None = None  # pista de la que sale; None = la canción


@dataclass(frozen=True)
class Etapa:
    clave: str
    nombre: str
    modelo: str
    entrada: str | None       # pista que se separa; None = la canción
    salidas: dict[str, str]   # nombre que le da el modelo -> clave de la pista
    peso: float               # parte del tiempo total, medida en una RTX 3060


PISTAS = {p.clave: p for p in (
    Pista("voz", "Voz", "01 Voz.wav"),
    Pista("instrumental", "Instrumental", "00 Instrumental.wav"),
    Pista("bateria", "Batería", "02 Bateria.wav", "instrumental"),
    Pista("bombo", "Bombo", "07 Bateria - Bombo.wav", "bateria"),
    Pista("caja", "Caja", "08 Bateria - Caja.wav", "bateria"),
    Pista("toms", "Toms", "09 Bateria - Toms.wav", "bateria"),
    Pista("hihat", "Hi-hat", "10 Bateria - HiHat.wav", "bateria"),
    Pista("ride", "Ride", "11 Bateria - Ride.wav", "bateria"),
    Pista("crash", "Crash", "12 Bateria - Crash.wav", "bateria"),
    Pista("bajo", "Bajo", "03 Bajo.wav", "instrumental"),
    Pista("guitarra", "Guitarra", "04 Guitarra.wav", "instrumental"),
    Pista("piano", "Piano", "05 Piano.wav", "instrumental"),
    Pista("otros", "Otros", "06 Otros.wav", "instrumental"),
    Pista("restos", "Restos de voz", "99 Restos de voz en instrumental.wav", "instrumental"),
)}

ETAPAS = (
    Etapa("voz", "Voz e instrumental", "vocals_mel_band_roformer.ckpt", None,
          {"vocals": "voz", "other": "instrumental"}, 0.3),
    Etapa("instrumentos", "Instrumentos", "BS-Roformer-SW.ckpt", "instrumental",
          {"drums": "bateria", "bass": "bajo", "guitar": "guitarra", "piano": "piano", "other": "otros", "vocals": "restos"},
          0.5),
    Etapa("piezas", "Piezas de la batería", "MDX23C-DrumSep-aufr33-jarredou.ckpt", "bateria",
          {"kick": "bombo", "snare": "caja", "toms": "toms", "hh": "hihat", "ride": "ride", "crash": "crash"}, 0.2),
)
PROFUNDIDADES = tuple(e.clave for e in ETAPAS)


def etapas_hasta(profundidad: str) -> tuple[Etapa, ...]:
    return ETAPAS[:PROFUNDIDADES.index(profundidad) + 1]
