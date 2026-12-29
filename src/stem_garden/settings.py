"""What is chosen once and holds for every new song, from the page or the terminal."""
import json
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "settings.json"


def read() -> dict:
    chosen = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
    fixed = {"output": os.environ["STEM_GARDEN_OUTPUT"]} if "STEM_GARDEN_OUTPUT" in os.environ else {}
    return {"best": False, "output": str(ROOT / "output")} | chosen | fixed


def output() -> Path:
    """The folder of the songs."""
    return Path(read()["output"])


def change(best: bool, output: str) -> None:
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
    FILE.write_text(json.dumps({"best": best, "output": str(folder)}, ensure_ascii=False, indent=2), encoding="utf-8")
