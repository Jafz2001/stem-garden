"""What gets split, in which order and with which model. Everything else derives from these tables."""
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Track:
    key: str
    name: str
    folder: str | None = None  # inside the song's; None = with the main tracks
    parent: str | None = None  # track it comes from; None = the song

    @property
    def path(self) -> str:
        """Inside the song's folder, without the extension."""
        return f"{self.folder}/{self.name}" if self.folder else self.name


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
    Track("vocals", "Vocals"),
    Track("lead", "Lead vocals", "Vocals", "vocals"),
    Track("backing", "Backing vocals", "Vocals", "vocals"),
    Track("soprano", "Soprano", "Vocals", "backing"),
    Track("alto", "Alto", "Vocals", "backing"),
    Track("tenor", "Tenor", "Vocals", "backing"),
    Track("low", "Bass voice", "Vocals", "backing"),
    Track("instrumental", "Instrumental"),
    Track("rhythm", "Drums and percussion", "Drums", "instrumental"),
    Track("drums", "Drums", parent="rhythm"),
    Track("kick", "Kick", "Drums", "drums"),
    Track("snare", "Snare", "Drums", "drums"),
    Track("toms", "Toms", "Drums", "drums"),
    Track("hihat", "Hi-hat", "Drums", "drums"),
    Track("cymbals", "Ride and crash", "Drums", "drums"),
    Track("ride", "Ride", "Drums", "cymbals"),
    Track("crash", "Crash", "Drums", "cymbals"),
    Track("percussion", "Percussion", parent="rhythm"),
    Track("congas", "Congas and bongos", "Percussion", "percussion"),
    Track("tambourine", "Tambourine", "Percussion", "percussion"),
    Track("bells", "Bells", "Percussion", "percussion"),
    Track("triangle", "Triangle", "Percussion", "percussion"),
    Track("chimes", "Wind chimes", "Percussion", "percussion"),
    Track("clatter", "Other percussion", "Percussion", "percussion"),
    Track("bass", "Bass", parent="instrumental"),
    Track("guitar", "Guitar", parent="instrumental"),
    Track("electric", "Electric guitar", "Guitar", "guitar"),
    Track("acoustic", "Acoustic guitar", "Guitar", "guitar"),
    Track("piano", "Piano", parent="instrumental"),
    Track("other", "Other", parent="instrumental"),
    Track("strings", "Strings", "Other", "other"),
    Track("unbowed", "Other without strings", "Other", "other"),
    Track("synth", "Synth", "Other", "unbowed"),
    Track("organ", "Organ", "Other", "unbowed"),
    Track("wind", "Wind", "Other", "unbowed"),
    Track("rest", "The rest", "Other", "unbowed"),
    Track("bleed", "Vocal bleed", "Vocals", "instrumental"),
)}

STAGES = (
    Stage("vocals", "vocals", "Vocals", "bs_roformer_ft1_anvuew_sdr_12.55.ckpt", None,
          {"vocals": "vocals", "instrument": "instrumental"}, 58, best=False),
    Stage("best_vocals", "vocals", "Vocals", "stem-fission-vocals", None,
          {"vocals": "vocals"}, 208, rest="instrumental", best=True),
    Stage("backing", "backing", "Backing", "bs_roformer_karaoke_anvuew.ckpt", "vocals",
          {"vocals": "lead", "instrumental": "backing"}, 53),
    Stage("choir", "choir", "Choir", "scnet_choir.ckpt", "backing",
          {"soprano": "soprano", "alto": "alto", "tenor": "tenor", "bass": "low"}, 37),
    Stage("instruments", "instruments", "Instruments", "BS-Roformer-SW.ckpt", "instrumental",
          {"drums": "rhythm", "bass": "bass", "guitar": "guitar", "piano": "piano", "other": "other", "vocals": "bleed"}, 59,
          best=False),
    Stage("beat", "instruments", "Drums and bass", "stem-fission-beat", "instrumental",
          {"drums": "rhythm", "bass": "bass"}, 379, best=True),
    Stage("melody", "instruments", "Guitar and piano", "BS-Roformer-SW.ckpt", "instrumental",
          {"guitar": "guitar", "piano": "piano", "vocals": "bleed"}, 59, rest="other", without=("rhythm", "bass"), best=True),
    Stage("rhythm", "instruments", "Drums and percussion", "bs_roformer_mega_percussion.ckpt", "rhythm",
          {"percussion": "percussion"}, 64, rest="drums"),
    Stage("guitars", "guitars", "Guitars", "bs_roformer_mega_guitars.ckpt", "guitar",
          {"electric-guitar": "electric", "acoustic-guitar": "acoustic"}, 50),
    Stage("strings", "sounds", "Strings", "bs_roformer_strings_gilliaan_v2.ckpt", "other",
          {"strings": "strings"}, 67, rest="unbowed"),
    Stage("sounds", "sounds", "Sounds", "bs_roformer_mega_sounds.ckpt", "unbowed",
          {"synth": "synth", "organ": "organ", "wind": "wind"}, 49, rest="rest"),
    Stage("drums", "drums", "Drum kit", "MDX23C-DrumSep-5-jarredou.ckpt", "drums",
          {"kick": "kick", "snare": "snare", "toms": "toms", "hh": "hihat", "cymbals": "cymbals"}, 25),
    Stage("cymbals", "drums", "Ride and crash", "MDX23C-DrumSep-aufr33-jarredou.ckpt", "cymbals",
          {"ride": "ride"}, 32, rest="crash"),  # this model hears the rest of the kit worse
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
