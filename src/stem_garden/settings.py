"""What is chosen once and holds for every new song, from the page or the terminal."""
import json
import os
import tempfile
from pathlib import Path

from stem_garden import audio

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "settings.json"


def read() -> dict:
    chosen = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
    fixed = {"output": os.environ["STEM_GARDEN_OUTPUT"]} if "STEM_GARDEN_OUTPUT" in os.environ else {}
    return {"best": False, "format": "wav", "output": str(ROOT / "output")} | chosen | fixed


def output() -> Path:
    """The folder of the songs."""
    return Path(read()["output"])


def change(best: bool, format: str, output: str) -> None:
    if format not in audio.FORMATS:
        raise ValueError(f"the format can be: {', '.join(audio.FORMATS)}")
    folder = Path(output.strip()).expanduser()
    if not folder.is_absolute():
        raise ValueError(f"write the whole path of the folder, like {ROOT / 'output'}")
    if "STEM_GARDEN_OUTPUT" in os.environ and folder != Path(os.environ["STEM_GARDEN_OUTPUT"]):
        raise ValueError("the folder is fixed by STEM_GARDEN_OUTPUT")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        tempfile.TemporaryFile(dir=folder).close()
    except OSError as error:
        raise ValueError(f"songs cannot be saved in {folder}: {error.strerror}") from None
    chosen = {"best": best, "format": format, "output": str(folder)}
    FILE.write_text(json.dumps(chosen, ensure_ascii=False, indent=2), encoding="utf-8")
