# Stem Garden

Splits a song into up to 37 tracks: lead and backing vocals, drums and each piece of the kit, congas, tambourine and other
percussion, bass, electric and acoustic guitar, piano, synth, organ, strings, wind and more. It runs entirely on your computer,
from a web page or from the terminal.

![The song grows like a plant and each instrument opens its own flower](docs/venice-queen.png)

A stem is also part of a plant: the song grows and branches while it is being separated, and that growth is the progress
bar. Each flower takes its shape from the loudness of its track, so every song gives a different bouquet.

## Install

You need nothing beforehand: the first start installs Python, ffmpeg, the build that uses your graphics card and the models,
all inside the program's folder. It downloads 5 to 7 GB, once, and shows how much of the models is done and the time left.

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

- **Split a song:** drop it, or look for it, and choose what should bloom. You can ask for more later, from where it stopped.
- **Click a flower** to hear only that track, and **the root** to hear everything. Switching keeps the same second, and the
  finished tracks can be heard while the rest is still being separated.
- **Open a flower** to see what is inside: the voices, the choir, the guitars, the kit, the percussion.
- **The tracks are saved** in `output/<song>/`: the main ones at the top, like `Drums.wav`, and their pieces in folders, like
  `Drums/Kick.wav`. Clicking the path opens the folder.
- **Settings** has the best quality, the file format (WAV or FLAC) and the folder where the songs are saved.

Songs are separated one at a time; the rest wait their turn.

![Choosing what to separate: each part opens or closes its flowers](docs/choosing.png)

![The settings: the best quality, the file format and the songs folder](docs/settings.png)

## What it separates

| Part | Tracks | Model | Quality (SDR, dB) | Licence | Time | VRAM |
|---|---|---|---|---|---|---|
| `vocals` | vocals, instrumental | [BS-RoFormer ft1](https://huggingface.co/anvuew/BS-RoFormer), anvuew | vocals 11.5, instrumental 17.8 | GPL-3.0 | 58 s | 1.9 GB |
| `backing` | lead, backing | [BS-RoFormer Karaoke](https://huggingface.co/anvuew/karaoke_bs_roformer), anvuew | lead 10.2 | GPL-3.0 | 53 s | 1.5 GB |
| `choir` | soprano, alto, tenor, bass voice | [SCNet Masked](https://huggingface.co/rbustos89/scnetmskedchoir), rbustos89 | experimental | not stated | 37 s | 0.3 GB |
| `instruments` | drums, percussion, bass, guitar, piano, other | BS-RoFormer SW, jarredou; percussion, MVSep Mega 53 | bass 14.6, drums with percussion 14.1 | not stated; MIT | 123 s | 2.0 GB |
| `guitars` | electric, acoustic | [MVSep Mega 53](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.21), ZFTurbo | no public score | MIT | 50 s | 1.4 GB |
| `sounds` | strings, synth, organ, wind, the rest | strings, [BS-RoFormer Bowed Strings v2](https://huggingface.co/gilliaan/Stem-Separation-Models), gilliaan; the others, MVSep Mega 53 | [strings 4.69](https://mvsep.com/quality_checker/leaderboard/strings), [wind 8.63](https://mvsep.com/quality_checker/leaderboard/wind) | CC BY-NC-SA 4.0 (not for commercial use); MIT | 116 s | 1.5 GB |
| `percussion` | congas and bongos, tambourine, bells, triangle, wind chimes, other percussion | MVSep Mega 53 | no public score | MIT | 56 s | 1.6 GB |
| `drums` | kick, snare, toms, hi-hat, ride, crash | [MDX23C DrumSep 5 stems](https://huggingface.co/bitnimble/stem_separation), jarredou; ride and crash, MDX23C DrumSep 6 stems, aufr33 and jarredou | [kick 16.66, snare 11.53, toms 12.32, hi-hat 4.05](https://mvsep.com/quality_checker/leaderboard/drumsep5) | not stated | 57 s | 0.9 GB |

**Best quality** is a choice in the settings, off at first, that holds for every new song. It takes the vocals, the drums and
the bass from [Stem Fission Large](https://github.com/facebookresearch/stem-fission), by Meta, in its medium setting (MIT
licence):

| | Vocals | Instrumental | Bass | Drums with percussion | Everything, 6-minute song | VRAM |
|---|---|---|---|---|---|---|
| Normal | 11.5 | 17.8 | 14.6 | 14.1 | 10 min | 2.0 GB |
| Best quality | 12.7 | 19.0 | 16.1 | 15.4 | 19 min | 3.4 GB |

Splitting a song again after changing it gives a second copy, so both can be compared. Its models take 4 GB more, downloaded
the first time it is used. Without a graphics card it takes hours.

- **Sound:** every track is stereo at 44.1 kHz, in 32-bit float WAV or 24-bit FLAC. The models work at that
  rate: a song at 48 or 96 kHz is converted. All the tracks have the length of the song and start with it.
- **Time and VRAM** are measured on an RTX 3060 with a 6-minute song. Everything together takes about 10 minutes.
- **Quality** is the signal-to-distortion ratio in the public MVSEP tests for
  [instruments](https://mvsep.com/quality_checker/multisong_leaderboard) and
  [lead vocals](https://mvsep.com/quality_checker/leaderboard/lead_back_vocals): higher is better, and 1 dB can be heard.
- **Backing vocals** come out in one track, however many singers there are. The choir model was made for choirs: with pop
  harmonies, the voices may get mixed up.
- **Guitars, percussion, synth, organ and wind** come from one model for 53 instruments. Its author warns that it may do worse
  than a model made for a single one.
- **Licences** are those of the models, which are downloaded from their authors and are not part of this repository. Where none is
  stated, ask the author before using the model in a product.

## What it needs

| | Minimum | Recommended |
|---|---|---|
| Graphics card | none, but it is far slower | NVIDIA with 4 GB of VRAM or more |
| Memory | 8 GB | 16 GB |
| Free disk | 13 GB, or 17 GB with the best quality, plus 0.7 GB per minute of music with every track, or a third of that in FLAC | |
| System | 64-bit Windows, macOS or Linux | |

The minimum memory and the 4 GB card are estimates from what it uses at its peak: 4.8 GB of memory and 2 GB of VRAM, or 3.4 GB
in the best quality. Without a graphics card, an 18-core Xeon took 3 times the length of the song for the vocals alone;
everything would take about 25 times.

## From the terminal or with an agent

On Windows, use `stem-garden.bat` instead of `./stem-garden`.

```sh
./stem-garden split song.flac                    # everything
./stem-garden split song.flac --parts backing    # only some parts, separated by commas, and the ones they need
./stem-garden split song.flac --best             # in the best quality, or --no-best, whatever the settings say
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
| `settings.py` | What is chosen once, for every new song. Kept in `settings.json` |
| `songs.py` | The saved songs. Each one keeps its state in `song.json` |
| `models.py` | The models that audio-separator does not have |
| `choir.py`, `scnet/` | Splits the choir |
| `best.py`, `fission/` | Splits in the best quality |
| `audio.py` | Reads, converts and measures sound |
| `system.py` | What differs between Windows, Mac and Linux |
| `cli.py`, `server.py`, `web/` | The terminal and the page |

`STEM_GARDEN_OUTPUT` and `STEM_GARDEN_MODELS` change the folders for songs and models.

Every change is tested on Windows, Mac and Linux with [GitHub Actions](.github/workflows/tests.yml): a clean install, the
tests and a separation with the real models.

## Licence and credits

The code in this repository is under the [MIT](LICENSE) licence. The separation is done by
[audio-separator](https://github.com/nomadkaraoke/python-audio-separator), also MIT. The typeface is
[Familjen Grotesk](https://github.com/Familjen/Familjen-Grotesk), under the SIL Open Font License.

The models are not included here and this code's licence does not cover them: see [what it separates](#what-it-separates) for
their authors and licences. `scnet/` is the network of the choir model, copied from ZFTurbo's
[Music-Source-Separation-Training](https://github.com/ZFTurbo/Music-Source-Separation-Training) (MIT).
`fission/` is the network of the best quality, copied from Meta's
[Stem Fission](https://github.com/facebookresearch/stem-fission) (MIT).
