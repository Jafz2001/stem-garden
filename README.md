# Stem Garden

Splits a song into vocals, drums, bass, guitar, piano and other, and the drums into kick, snare, toms, hi-hat, ride and
crash. It runs entirely on your computer, from a web page or from the terminal.

![The song grows like a plant and each instrument opens its own flower](docs/stem-garden.png)

A stem is also part of a plant: the song grows and branches while it is being separated, and that growth is the progress
bar. Each flower takes its shape from the loudness of its track, so every song gives a different bouquet.

## Install

You need nothing beforehand: the first start installs Python, ffmpeg, the build that uses your graphics card and the three
models, all inside the program's folder. It downloads 3 to 5 GB, once.

**Windows:** [download the ZIP](https://github.com/Jafz2001/stem-garden/archive/refs/heads/main.zip), extract it and
double-click `stem-garden.bat`. If Windows says it does not recognise the app, choose *More info* and *Run anyway*. If it asks
for Visual C++, install [this Microsoft package](https://aka.ms/vs/17/release/vc_redist.x64.exe).

**Mac and Linux:**

```sh
git clone https://github.com/Jafz2001/stem-garden && cd stem-garden
./stem-garden
```

It then opens at <http://127.0.0.1:8745>. On a Mac you can also double-click `Stem Garden.command`. To uninstall, delete the
folder.

## Use

- **Drop a song** on the page and choose how far to separate it. You can go further later, from where it stopped.
- **Click a flower** to hear only that track, and **the root** to hear everything. Switching keeps the same second, and the
  finished tracks can be heard while the rest is still being separated.
- **The tracks are saved** in `output/<song>/` as 44.1 kHz WAV files. Clicking the path opens the folder.

On an RTX 3060, a 4-minute song takes about 2 minutes. On an M1 Mac, about 30. Songs are separated one at a time; the rest
wait their turn.

## From the terminal or with an agent

On Windows, use `stem-garden.bat` instead of `./stem-garden`.

```sh
./stem-garden split song.flac                    # vocals and instruments
./stem-garden split song.flac --depth drums      # also the drum pieces; --depth vocals, only vocals and instrumental
./stem-garden list                               # songs and their state
./stem-garden show "song"                        # its tracks, with loudness and path
./stem-garden cancel "song"
./stem-garden models                             # downloads any missing model
```

With `--json`, `split`, `list` and `show` print one JSON line per event. Whatever you start in the terminal shows up on
the page, and the other way round. Repeating a finished song does not process it again: you get what is already there.

[`skills/stem-garden`](skills/stem-garden/SKILL.md) teaches Claude Code to use it. To have it in all your projects:

```sh
ln -s "$PWD/skills/stem-garden" ~/.claude/skills/stem-garden
```

## How it is built

| File | What it does |
|---|---|
| `stages.py` | The stages, their models and the tracks each one gives |
| `engine.py` | Splits and reports progress |
| `songs.py` | The saved songs. Each one keeps its state in `song.json` |
| `audio.py` | Reads, converts and measures sound |
| `system.py` | What differs between Windows, Mac and Linux |
| `cli.py`, `server.py`, `web/` | The terminal and the page |

`STEM_GARDEN_OUTPUT` and `STEM_GARDEN_MODELS` change the folders for songs and models.

Every change is tested on Windows, Mac and Linux with [GitHub Actions](.github/workflows/tests.yml): a clean install, the
tests and a separation with the real models.

## License and credits

The code in this repository is [MIT](LICENSE) licensed. The separation is done by
[audio-separator](https://github.com/nomadkaraoke/python-audio-separator), also MIT. The typeface is
[Familjen Grotesk](https://github.com/Familjen/Familjen-Grotesk), under the SIL Open Font License.

The models are not included here: the installer downloads them from where they are published, and this code's MIT license
does not cover them.

| Model | Used for | License of the weights |
|---|---|---|
| [MelBand RoFormer Vocals](https://huggingface.co/KimberleyJSN/melbandroformer), by Kimberley Jensen | Vocals and instrumental | MIT |
| BS-RoFormer SW, shared by jarredou | Instruments | No published license |
| MDX23C DrumSep, by aufr33 and jarredou | Drum pieces | No published license |

If you plan to use the last two commercially, ask their authors for permission.
