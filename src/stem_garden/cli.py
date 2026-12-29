"""Use from the terminal. With --json, the output is one JSON line per event, meant for agents."""
import argparse
import json
import signal
import sys
import warnings
from pathlib import Path

from stem_garden import engine, songs, system
from stem_garden.stages import PARTS, with_needed

WIDTH = 28
PHASES = {"loading": "loading the model", "downloading": "downloading the model (first time only)", "splitting": ""}


def _line(data: dict) -> None:
    print(json.dumps(data, ensure_ascii=False), flush=True)


def _bar(progress: dict) -> None:
    detail = PHASES[progress["phase"]] or _left(progress["remaining"])
    _paint(progress["total"], f"{progress['name']}  {detail}")


def _paint(fraction: float, text: str) -> None:
    full = round(WIDTH * fraction)
    print(f"\r{'█' * full}{'░' * (WIDTH - full)} {fraction:4.0%}  {text:60}", end="", file=sys.stderr, flush=True)


def _left(seconds: float | None) -> str:
    return "" if seconds is None else f"{_clock(seconds)} left"


def _clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02}"


def _split_and_report(song: songs.Song, as_json: bool) -> None:
    if as_json:
        engine.split(song, lambda progress: _line({"event": "progress", "id": song.id, **progress}))
    else:
        engine.split(song, _bar)
        print(file=sys.stderr)


def _show(song: songs.Song, as_json: bool) -> None:
    summary = song.summary()
    if as_json:
        for measures in (summary, *summary["tracks"].values()):
            del measures["shape"]  # only useful for drawing
        _line({"event": summary["state"], **summary})
        return
    print(f"{song.id}  ({_clock(summary['duration'])}, {summary['state']})\n{song.folder}")
    for key, track in summary["tracks"].items():
        print(f"  {key:13} {track['level']:6.1f} dB  {Path(track['file']).name}")


def split_songs(args) -> None:
    for path in args.songs:
        song = songs.create(path, best=args.best)
        if song.request(args.parts):
            _split_and_report(song, args.json)
        elif song.active:
            raise ValueError(f"“{song.id}” is already being split")
        _show(song, args.json)


def resume(args) -> None:
    song = songs.find(args.song)
    if song.data["state"] == "waiting":
        engine.split(song)


def list_songs(args) -> None:
    for song in songs.everything():
        if args.json:
            summary = song.summary()
            _line({k: summary[k] for k in ("id", "state", "parts", "duration", "progress", "error", "folder")})
        else:
            progress = song.data["progress"]
            amount = format(progress["total"], ".0%") if progress else ""
            print(f"{song.data['state']:10} {amount:>4}  {song.id}")


def show(args) -> None:
    _show(songs.find(args.song), args.json)


def cancel(args) -> None:
    songs.find(args.song).cancel()


def download_models(args) -> None:
    painted = None

    def paint(done, total, seconds):
        nonlocal painted
        text = f"Downloading the models: {done / 1000:.2f} of {total / 1000:.2f} GB  {_left(seconds)}"
        if painted != (painted := text):
            _paint(done / total, text)
    engine.download_models(paint)
    print("\nThe models are ready", file=sys.stderr)


def open_page(args) -> None:
    from stem_garden import server
    server.serve(args.port, args.browser)


def _parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="stem-garden", description="Splits songs into tracks. With no command, opens the page.")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="one JSON line per event")
    commands = root.add_subparsers(dest="command", metavar="command")

    def command(name, action, text, parents=(common,)):
        new = commands.add_parser(name, help=text, description=text, parents=parents)
        new.set_defaults(action=action)
        return new

    c = command("split", split_songs, "Split one or more songs and wait until they are done")
    c.add_argument("songs", nargs="+", type=Path)
    c.add_argument("--parts", type=lambda text: with_needed(text.split(",")), default=PARTS,
                   help=f"what to get, separated by commas: {','.join(PARTS)} (default: everything)")
    c.add_argument("--best", action=argparse.BooleanOptionalAction,
                   help="cleaner vocals, bass and drums; about twice as slow, and downloads 4 GB the first time (default: as in "
                        "the page's settings)")
    command("list", list_songs, "Saved songs and their state")
    command("show", show, "The tracks of a song").add_argument("song")
    command("cancel", cancel, "Stop a running split", ()).add_argument("song")
    command("resume", resume, "Continue a waiting song (used by the page)", ()).add_argument("song")
    command("models", download_models, "Download the missing models, almost 4 GB in total", ())
    c = command("open", open_page, "Open the page in the browser", ())
    c.add_argument("--port", type=int, default=8745)
    c.add_argument("--no-browser", dest="browser", action="store_false")
    return root


def _interrupt(*_):
    raise KeyboardInterrupt


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows uses another one when writing to a file or another program
    warnings.simplefilter("ignore")  # they come from the libraries and are of no use here
    system.ensure_ffmpeg()
    signal.signal(signal.SIGTERM, _interrupt)  # cancelling cleans up just like Ctrl+C
    args = _parser().parse_args(sys.argv[1:] or ["open"])
    try:
        args.action(args)
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as error:
        if getattr(args, "json", False):
            _line({"event": "error", "error": str(error)})
        print(f"\nstem-garden: {error}", file=sys.stderr)
        sys.exit(1)
