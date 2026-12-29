"""What gets split, in which order and with which model. Everything else derives from these tables."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Track:
    key: str
    name: str
    file: str
    parent: str | None = None  # track it comes from; None = the song


@dataclass(frozen=True)
class Stage:
    key: str
    name: str
    model: str
    source: str | None        # track that gets split; None = the song
    outputs: dict[str, str]   # name the model gives it -> track key
    weight: float             # share of the total time, measured on an RTX 3060


TRACKS = {t.key: t for t in (
    Track("vocals", "Vocals", "01 Vocals.wav"),
    Track("instrumental", "Instrumental", "00 Instrumental.wav"),
    Track("drums", "Drums", "02 Drums.wav", "instrumental"),
    Track("kick", "Kick", "07 Drums - Kick.wav", "drums"),
    Track("snare", "Snare", "08 Drums - Snare.wav", "drums"),
    Track("toms", "Toms", "09 Drums - Toms.wav", "drums"),
    Track("hihat", "Hi-hat", "10 Drums - HiHat.wav", "drums"),
    Track("ride", "Ride", "11 Drums - Ride.wav", "drums"),
    Track("crash", "Crash", "12 Drums - Crash.wav", "drums"),
    Track("bass", "Bass", "03 Bass.wav", "instrumental"),
    Track("guitar", "Guitar", "04 Guitar.wav", "instrumental"),
    Track("piano", "Piano", "05 Piano.wav", "instrumental"),
    Track("other", "Other", "06 Other.wav", "instrumental"),
    Track("bleed", "Vocal bleed", "99 Vocal bleed in instrumental.wav", "instrumental"),
)}

STAGES = (
    Stage("vocals", "Vocals and instrumental", "vocals_mel_band_roformer.ckpt", None,
          {"vocals": "vocals", "other": "instrumental"}, 0.3),
    Stage("instruments", "Instruments", "BS-Roformer-SW.ckpt", "instrumental",
          {"drums": "drums", "bass": "bass", "guitar": "guitar", "piano": "piano", "other": "other", "vocals": "bleed"}, 0.5),
    Stage("drums", "Drum pieces", "MDX23C-DrumSep-aufr33-jarredou.ckpt", "drums",
          {"kick": "kick", "snare": "snare", "toms": "toms", "hh": "hihat", "ride": "ride", "crash": "crash"}, 0.2),
)
DEPTHS = tuple(s.key for s in STAGES)


def stages_to(depth: str) -> tuple[Stage, ...]:
    return STAGES[:DEPTHS.index(depth) + 1]
