"""Splits a song stage by stage and keeps its progress in the record."""
import logging
import tempfile
import time
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path

from stem_garden import audio, best, choir, models, system
from stem_garden.songs import MODELS, OUTPUT, WORK, Song
from stem_garden.stages import STAGES, TRACKS, Stage

# audio-separator rescales stems that go over 1.0, which breaks the balance between tracks.
# Each stage goes in at half volume, and its results come back doubled.
HEADROOM = 0.5
# Measured with the vocals model on an RTX 3060: half precision takes 2.4 times less and changes the result 62 dB below it.
# RoFormers with 2 overlaps instead of 4, another 1.5 times less, 35 dB below. None = what the model asks for.
CHUNKS = {"segment_size": 256, "override_model_segment_size": False, "batch_size": None, "pitch_shift": 0}
REPORT_EVERY = 0.3  # seconds between writes to the record

Report = Callable[[str, float], None]                              # (phase, fraction of the stage)
Splitter = Callable[[Stage, Path, Path, Report], dict[str, Path]]  # -> name the model gives it: file


@contextmanager
def _turn():
    """One job at a time on this computer: the graphics card cannot hold two."""
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with (OUTPUT / ".turn").open("w") as f:
        while not system.lock(f):
            time.sleep(REPORT_EVERY)
        for leftover in MODELS.glob("*.partial"):  # downloads of a process that died abruptly
            leftover.unlink()
        yield


def _open_separator(folder: Path, report: Report, model: str):
    """audio-separator's Separator, set up for the model and telling `report` how far along it is."""
    import torch
    from audio_separator.separator import Separator, separator
    from audio_separator.separator.architectures import mdxc_separator

    class Bar:
        """Stands in for tqdm inside audio-separator."""
        phase = "splitting"

        def __init__(self, chunks=None, total=None, **_):
            self.chunks, self.total, self.done = chunks, total or len(chunks or ()), 0

        def __iter__(self):
            for chunk in self.chunks:
                yield chunk
                self.update(1)

        def update(self, amount):
            self.done += amount
            # A compressed download counts more bytes than the total it announced.
            report(self.phase, min(1, self.done / self.total) if self.total else 0)

        def close(self):
            pass

    class DownloadBar(Bar):
        phase = "downloading"

        def update(self, amount):
            if self.total > 2**20:  # the settings are tiny, and would send the bar to the end and back
                super().update(amount)

    class GardenSeparator(Separator):
        """Also knows the models that audio-separator does not have."""

        def get_model_checksums(self):
            return super().get_model_checksums() | {name: checksum for name, (_, checksum) in models.FILES.items()}

        def download_model_files(self, model_filename):
            def download(name):
                self.download_file_from_first_available([models.FILES[name][0]], str(MODELS / name))
            if models.prepare(model_filename, MODELS, download):
                return model_filename, "MDXC", model_filename, str(MODELS / model_filename), models.settings(model_filename)
            return super().download_model_files(model_filename)

    mdxc_separator.tqdm, separator.tqdm = Bar, DownloadBar
    chunks = CHUNKS | {"overlap": 2 if "roformer" in model.lower() else None}
    return GardenSeparator(log_level=logging.ERROR, model_file_dir=str(MODELS), output_dir=str(folder), output_format="WAV",
                           normalization_threshold=1.0, use_soundfile=True, use_autocast=torch.cuda.is_available(),
                           mdxc_params=chunks)


def _time_left(started: float, fraction: float) -> int | None:
    """Seconds, once enough is done to tell."""
    return round((time.monotonic() - started) * (1 - fraction) / fraction) if fraction > 0.03 else None


def download_models(on_progress: Callable[[float, int, int | None], None]) -> None:
    """Downloads and verifies the missing models, so that splitting no longer needs the internet. The ones for the best
    quality, as big as the rest together, wait until it is asked for.
    Reports the megabytes done, those in total and the seconds left."""
    with _turn():
        wanted = dict.fromkeys(stage.model for stage in STAGES if not stage.best)
        sizes = models.missing(wanted, MODELS)
        total, finished, started = sum(sizes.values()), 0, time.monotonic()
        for model in wanted:
            size = sizes.get(model, 0)

            def report(_, fraction, before=finished, size=size):
                if size:
                    done = before + size * fraction
                    on_progress(done, total, _time_left(started, done / total))
            _open_separator(MODELS, report, model).download_model_files(model)
            finished += size


def split_with_model(stage: Stage, source: Path, folder: Path, report: Report) -> dict[str, Path]:
    report("loading", 0)
    separator = _open_separator(folder, report, stage.model)
    if stage.key == "choir" or stage.model in models.FISSION:
        separator.download_model_files(stage.model)

        def split_so_far(fraction):
            report("splitting", fraction)
        if stage.key == "choir":
            return choir.split(MODELS / stage.model, source, folder, split_so_far)
        separators = {stem: MODELS / weights for stem, weights in models.FISSION[stage.model].items()}
        return best.split(MODELS / "fission_encoder.pt", separators, source, folder, split_so_far)
    separator.load_model(stage.model)
    # The files are named "<source>_(<stem>)_<model>.wav"
    files = [folder / Path(name).name for name in separator.separate(str(source))]
    return {file.stem.rpartition("_(")[2].partition(")")[0].lower(): file for file in files}


class Progress:
    """Turns what each stage reports into overall progress and time left."""

    def __init__(self, song: Song, stages: list[Stage], on_progress: Callable[[dict], None]):
        self.song, self.on_progress = song, on_progress
        self.total, self.finished = sum(s.seconds for s in stages), 0
        self.started, self.last = time.monotonic(), 0.0
        self.stage, self.phase = None, None

    def begin(self, stage: Stage) -> None:
        if self.stage:
            self.finished += self.stage.seconds
        self.stage, self.phase = stage, None

    def __call__(self, phase: str, fraction: float) -> None:
        now = time.monotonic()
        if phase == self.phase and fraction < 1 and now - self.last < REPORT_EVERY:
            return
        self.phase, self.last = phase, now
        done = fraction if phase == "splitting" else 0.0
        total = (self.finished + self.stage.seconds * done) / self.total
        progress = {"stage": self.stage.key, "name": self.stage.name, "phase": phase, "fraction": round(fraction, 3),
                    "total": round(total, 3), "remaining": _time_left(self.started, total)}
        self.song.save(progress=progress)
        self.on_progress(progress)


def _run_stage(song: Song, stage: Stage, splitter: Splitter, progress: Progress) -> None:
    progress.begin(stage)
    with tempfile.TemporaryDirectory(dir=song.folder, prefix=WORK) as temporary:
        source = Path(temporary) / "source.wav"
        audio.convert(song.file(stage.source) if stage.source else song.original, source, HEADROOM)
        if stage.without:
            audio.write(source, audio.read(source) - HEADROOM * sum(audio.read(song.file(key)) for key in stage.without))
        obtained = splitter(stage, source, Path(temporary), progress)
        if missing := set(stage.outputs) - set(obtained):
            raise RuntimeError(f"the model {stage.model} did not return: {', '.join(sorted(missing))}")
        sounds = {key: audio.read(obtained[stem]) for stem, key in stage.outputs.items()}
        if stage.rest:
            sounds[stage.rest] = audio.read(source) - sum(sounds.values())
        measures = {}
        for key, sound in sounds.items():
            sound /= HEADROOM
            file = song.folder / TRACKS[key].file
            file.parent.mkdir(exist_ok=True)
            audio.write(file, sound)
            measures[key] = audio.measure(sound)
    song.add_tracks(measures)
    if stage.source is None:
        song.original.unlink()


def split(song: Song, on_progress: Callable[[dict], None] = lambda _: None, splitter: Splitter = split_with_model) -> None:
    """Runs the stages a waiting song lacks. Waits its turn if another one is running."""
    with song.claim():
        try:
            with _turn():
                song.save(state="splitting")
                stages = song.pending()
                progress = Progress(song, stages, on_progress)
                for stage in stages:
                    _run_stage(song, stage, splitter, progress)
            song.save(state="done", progress=None)
        except KeyboardInterrupt:
            song.save(state="cancelled", progress=None)
            raise
        except Exception as error:
            song.save(state="error", error=str(error) or type(error).__name__, progress=None)
            raise
