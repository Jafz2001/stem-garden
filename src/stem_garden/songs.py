"""The saved songs: one folder per song, with its tracks and its record, `song.json`.

The record is the only source of state. The process that splits writes it, and the page and the
terminal read it, so a job started from either one shows up in the other.
"""
import hashlib
import json
import os
import re
import shutil
import time
from collections.abc import Iterable
from contextlib import contextmanager
from pathlib import Path

from stem_garden import audio, settings, system
from stem_garden.stages import STAGES, TRACKS, with_needed

MODELS = Path(os.environ.get("STEM_GARDEN_MODELS", settings.ROOT / "models"))
RECORD = "song.json"
WORK = ".work-"    # prefix of each stage's temporary folder
MAX_NAME = 100     # characters: Windows rejects paths over 260
ACTIVE = ("waiting", "splitting")
STARTUP = 30       # seconds the process of a waiting song may take to start
PATIENCE = 15      # seconds to wait for a cancelled process to stop


class Song:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self._load()

    def _load(self) -> None:
        saved = json.loads(system.insist((self.folder / RECORD).read_bytes))
        self.data = {"best": False, "format": "wav"} | saved  # the first ones lack them
        if self.active and not self.process() and time.time() - self.data["requested"] > STARTUP:
            self.data.update(state="error", error="the process closed before finishing", progress=None)

    @property
    def id(self) -> str:
        return self.folder.name

    @property
    def active(self) -> bool:
        return self.data["state"] in ACTIVE

    @property
    def original(self) -> Path:
        """Copy of the song, kept until the first stage is done."""
        return self.folder / ".original.wav"

    @contextmanager
    def claim(self):
        """Marks the song as taken by this process. If the process dies, the lock goes with it."""
        with (self.folder / ".process").open("a+") as f:
            for attempt in range(20):  # whoever asks for `process` holds it for an instant
                if system.lock(f):
                    break
                time.sleep(0.05 * bool(attempt))
            else:
                raise ValueError(f"“{self.id}” is already being split")
            self._clean()
            f.truncate(0)  # a process that died abruptly leaves its number behind
            f.write(str(os.getpid()))
            f.flush()
            try:
                yield
            finally:
                f.truncate(0)

    def process(self) -> int | None:
        """The process splitting it, if still alive."""
        try:
            with (self.folder / ".process").open() as f:
                return None if system.lock(f, shared=True) else int(f.read() or 0) or None
        except FileNotFoundError:
            return None

    def _clean(self) -> None:
        """Deletes what a process that died abruptly left half done."""
        for leftover in self.folder.glob(f"{WORK}*"):
            system.insist(shutil.rmtree, leftover)

    def save(self, **changes) -> None:
        self.data.update(changes)
        _write(self.folder, self.data)

    def file(self, key: str) -> Path:
        if key not in self.data["tracks"]:
            raise ValueError(f"{self.id} has no “{key}” track; it has: {', '.join(self.data['tracks'])}")
        return self.place(key)

    def place(self, key: str) -> Path:
        """Where the track goes, even if it is not there yet."""
        return self.folder / f"{TRACKS[key].path}.{self.data['format']}"

    def add_tracks(self, measures: dict[str, dict]) -> None:
        every = self.data["tracks"] | measures
        self.save(tracks={k: every[k] for k in TRACKS if k in every})

    @property
    def stages(self) -> list:
        """The ones that split it in its quality."""
        return [s for s in STAGES if s.part in self.data["parts"] and s.best in (None, self.data["best"])]

    def pending(self) -> list:
        return [s for s in self.stages if not set(s.tracks) <= set(self.data["tracks"])]

    def request(self, parts: Iterable[str]) -> bool:
        """Leaves the song waiting if it lacks any of these parts. They add to the ones already requested."""
        if self.active:
            return False
        self.data["parts"] = with_needed([*self.data["parts"], *parts])
        missing = bool(self.pending())
        self.save(state="waiting" if missing else "done", error=None, progress=None, requested=time.time())
        return missing

    def cancel(self) -> None:
        if not self.active:
            return
        if process := self.process():
            system.stop(process)
            deadline = time.monotonic() + PATIENCE
            while self.process():
                if time.monotonic() > deadline:
                    raise ValueError(f"“{self.id}” did not stop; try again in a moment")
                time.sleep(0.1)
            self._clean()
            self._load()  # a stage may have finished while it was stopping
        self.save(state="cancelled", progress=None)

    def delete(self) -> None:
        self.cancel()
        system.insist(shutil.rmtree, self.folder)

    def summary(self) -> dict:
        """The record as shown to others: with the path of each track and without internal data."""
        tracks = {k: {"name": TRACKS[k].name, "parent": TRACKS[k].parent, "file": str(self.file(k)), **m}
                  for k, m in self.data["tracks"].items()}
        visible = {k: v for k, v in self.data.items() if k not in ("fingerprint", "requested")}
        return {"id": self.id, "folder": str(self.folder), **visible, "tracks": tracks}


def _write(folder: Path, data: dict) -> None:
    """Replaces the record in one go, so nobody reads it half written."""
    temporary = folder / f"{RECORD}.tmp"
    temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    system.insist(temporary.replace, folder / RECORD)


def create(source: Path, name: str | None = None, best: bool | None = None) -> Song:
    """Registers a song, in the format of the settings and in their quality, unless another is given. If the same file was
    already there like that, returns the existing one."""
    chosen = settings.read()
    best, output = chosen["best"] if best is None else best, Path(chosen["output"])
    source = Path(source)
    if not source.is_file():
        raise ValueError(f"there is no file {source}")
    fingerprint = hashlib.sha1(source.read_bytes()).hexdigest() + "-best" * best + "-flac" * (chosen["format"] == "flac")
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", name or source.stem)[:MAX_NAME].strip(" .") or "Song"
    folder, copy = output / name, 1
    while folder.exists():
        if (folder / RECORD).exists() and (song := Song(folder)).data["fingerprint"] == fingerprint:
            return song
        copy += 1
        folder = output / f"{name} ({copy})"
    folder.mkdir(parents=True)
    try:
        original = folder / ".original.wav"
        audio.convert(source, original)
        sound = audio.read(original)
        _write(folder, {
            "name": name, "duration": round(len(sound) / audio.SAMPLE_RATE, 2), "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "fingerprint": fingerprint, "best": best, "format": chosen["format"], "parts": [],
            "state": "new", "error": None, "progress": None,
            "requested": 0, "shape": audio.measure(sound)["shape"], "tracks": {},
        })
    except BaseException:
        system.insist(shutil.rmtree, folder)
        raise
    return Song(folder)


def find(name: str) -> Song:
    """A saved song, by its id or by the path of its folder."""
    folder = settings.output() / Path(name).name
    if not (folder / RECORD).is_file():
        raise ValueError(f"there is no song “{name}”; see the names with: stem-garden list")
    return Song(folder)


def everything() -> list[Song]:
    """Newest first."""
    saved = (Song(record.parent) for record in settings.output().glob(f"*/{RECORD}"))
    return sorted(saved, key=lambda s: s.data["created"], reverse=True)
