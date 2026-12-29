"""What gets split, in which order and with which model. Everything else derives from these tables."""
from collections.abc import Iterable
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
    part: str                 # what is asked for to get it: "instruments" takes two stages
    name: str
    model: str
    source: str | None        # track that gets split; None = the song
    outputs: dict[str, str]   # name the model gives it -> track key
    seconds: int              # what it took with a 6-minute song on an RTX 3060
    rest: str | None = None   # track for what the model leaves out of the source
    without: tuple[str, ...] = ()  # tracks taken out of the source before splitting it
    best: bool | None = None  # only for songs in the best quality, or only for the others; None = for all

    @property
    def tracks(self) -> tuple[str, ...]:
        return *self.outputs.values(), *([self.rest] if self.rest else [])


TRACKS = {t.key: t for t in (
    Track("vocals", "Vocals", "01 Vocals.wav"),
    Track("lead", "Lead vocals", "13 Vocals - Lead.wav", "vocals"),
    Track("backing", "Backing vocals", "14 Vocals - Backing.wav", "vocals"),
    Track("soprano", "Soprano", "15 Backing - Soprano.wav", "backing"),
    Track("alto", "Alto", "16 Backing - Alto.wav", "backing"),
    Track("tenor", "Tenor", "17 Backing - Tenor.wav", "backing"),
    Track("low", "Bass voice", "18 Backing - Bass voice.wav", "backing"),
    Track("instrumental", "Instrumental", "00 Instrumental.wav"),
    Track("rhythm", "Drums and percussion", "19 Drums and percussion.wav", "instrumental"),
    Track("drums", "Drums", "02 Drums.wav", "rhythm"),
    Track("kick", "Kick", "07 Drums - Kick.wav", "drums"),
    Track("snare", "Snare", "08 Drums - Snare.wav", "drums"),
    Track("toms", "Toms", "09 Drums - Toms.wav", "drums"),
    Track("hihat", "Hi-hat", "10 Drums - HiHat.wav", "drums"),
    Track("cymbals", "Ride and crash", "34 Drums - Ride and crash.wav", "drums"),
    Track("ride", "Ride", "11 Drums - Ride.wav", "cymbals"),
    Track("crash", "Crash", "12 Drums - Crash.wav", "cymbals"),
    Track("percussion", "Percussion", "20 Percussion.wav", "rhythm"),
    Track("congas", "Congas and bongos", "28 Percussion - Congas and bongos.wav", "percussion"),
    Track("tambourine", "Tambourine", "29 Percussion - Tambourine.wav", "percussion"),
    Track("bells", "Bells", "30 Percussion - Bells.wav", "percussion"),
    Track("triangle", "Triangle", "31 Percussion - Triangle.wav", "percussion"),
    Track("chimes", "Wind chimes", "32 Percussion - Wind chimes.wav", "percussion"),
    Track("clatter", "Other percussion", "33 Percussion - Other.wav", "percussion"),
    Track("bass", "Bass", "03 Bass.wav", "instrumental"),
    Track("guitar", "Guitar", "04 Guitar.wav", "instrumental"),
    Track("electric", "Electric guitar", "21 Guitar - Electric.wav", "guitar"),
    Track("acoustic", "Acoustic guitar", "22 Guitar - Acoustic.wav", "guitar"),
    Track("piano", "Piano", "05 Piano.wav", "instrumental"),
    Track("other", "Other", "06 Other.wav", "instrumental"),
    Track("strings", "Strings", "25 Other - Strings.wav", "other"),
    Track("unbowed", "Other without strings", "35 Other - Without strings.wav", "other"),
    Track("synth", "Synth", "23 Other - Synth.wav", "unbowed"),
    Track("organ", "Organ", "24 Other - Organ.wav", "unbowed"),
    Track("wind", "Wind", "26 Other - Wind.wav", "unbowed"),
    Track("rest", "The rest", "27 Other - The rest.wav", "unbowed"),
    Track("bleed", "Vocal bleed", "99 Vocal bleed in instrumental.wav", "instrumental"),
)}

STAGES = (
    Stage("vocals", "vocals", "Vocals", "bs_roformer_ft1_anvuew_sdr_12.55.ckpt", None,
          {"vocals": "vocals", "instrument": "instrumental"}, 58, best=False),
    Stage("best_vocals", "vocals", "Vocals", "stem-fission-vocals", None,
          {"vocals": "vocals"}, 190, rest="instrumental", best=True),
    Stage("backing", "backing", "Backing", "bs_roformer_karaoke_anvuew.ckpt", "vocals",
          {"vocals": "lead", "instrumental": "backing"}, 53),
    Stage("choir", "choir", "Choir", "scnet_choir.ckpt", "backing",
          {"soprano": "soprano", "alto": "alto", "tenor": "tenor", "bass": "low"}, 37),
    Stage("instruments", "instruments", "Instruments", "BS-Roformer-SW.ckpt", "instrumental",
          {"drums": "rhythm", "bass": "bass", "guitar": "guitar", "piano": "piano", "other": "other", "vocals": "bleed"}, 59,
          best=False),
    Stage("beat", "instruments", "Drums and bass", "stem-fission-beat", "instrumental",
          {"drums": "rhythm", "bass": "bass"}, 360, best=True),
    Stage("melody", "instruments", "Guitar and piano", "BS-Roformer-SW.ckpt", "instrumental",
          {"guitar": "guitar", "piano": "piano", "vocals": "bleed"}, 59, rest="other", without=("rhythm", "bass"), best=True),
    Stage("rhythm", "instruments", "Drums and percussion", "bs_roformer_mega_percussion.ckpt", "rhythm",
          {"percussion": "percussion"}, 64, rest="drums"),
    Stage("guitars", "guitars", "Guitars", "bs_roformer_mega_guitars.ckpt", "guitar",
          {"electric-guitar": "electric", "acoustic-guitar": "acoustic"}, 50),
    Stage("strings", "sounds", "Strings", "bs_roformer_strings_gilliaan_v2.ckpt", "other",
          {"strings": "strings"}, 53, rest="unbowed"),
    Stage("sounds", "sounds", "Sounds", "bs_roformer_mega_sounds.ckpt", "unbowed",
          {"synth": "synth", "organ": "organ", "wind": "wind"}, 53, rest="rest"),
    Stage("drums", "drums", "Drum kit", "MDX23C-DrumSep-5-jarredou.ckpt", "drums",
          {"kick": "kick", "snare": "snare", "toms": "toms", "hh": "hihat", "cymbals": "cymbals"}, 28),
    Stage("cymbals", "drums", "Ride and crash", "MDX23C-DrumSep-aufr33-jarredou.ckpt", "cymbals",
          {"ride": "ride"}, 34, rest="crash"),  # this model hears the rest of the kit worse
    Stage("percussion", "percussion", "Percussion", "bs_roformer_mega_congas.ckpt", "percussion",
          {"congas": "congas", "tambourine": "tambourine", "bells": "bells", "triangle": "triangle", "wind-chimes": "chimes"},
          56, rest="clatter"),
)
PARTS = tuple(dict.fromkeys(s.part for s in STAGES))  # what can be asked for, in order


def with_needed(parts: Iterable[str]) -> list[str]:
    """These parts and the ones they come from, in the order they are split."""
    needed = set(parts)
    if unknown := needed - set(PARTS):
        raise ValueError(f"unknown part: {', '.join(sorted(unknown))}; there are: {', '.join(PARTS)}")
    for stage in reversed(STAGES):
        if stage.part in needed:
            needed.update(s.part for s in STAGES if stage.source in s.tracks)
    return [key for key in PARTS if key in needed]
