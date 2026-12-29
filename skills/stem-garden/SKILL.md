---
name: stem-garden
description: Split songs into tracks (vocals, lead and backing vocals, choir voices, instrumental, drums and each drum piece, percussion, congas, tambourine, bass, electric and acoustic guitar, piano, synth, organ, strings, wind) with the local Stem Garden program. Use when asked for stems, to remove or isolate vocals, for an instrumental or karaoke version, or for a single instrument from a song (also in Spanish - separar pistas, sacar la voz, los coros, instrumental).
---

# Stem Garden

The program is `stem-garden`, at the root of the repository: two folders above this skill, following the symlink if there is
one (`realpath`). On Windows it is `stem-garden.bat`; in Git Bash, `stem-garden`. There is no need to open the page. The first
run installs everything and downloads the models, which can take several minutes.

1. **Separate** in the background, asking only for the parts the job needs:

   ```sh
   <repo>/stem-garden split "/path/song.flac" --parts vocals --json
   ```

   | `--parts` | Gives |
   |---|---|
   | `vocals` | vocals, instrumental |
   | `backing` | lead, backing |
   | `choir` | soprano, alto, tenor, low (experimental: judge the result before relying on it) |
   | `instruments` | drums, percussion, rhythm (both together), bass, guitar, piano, other, bleed (vocal leftovers) |
   | `guitars` | electric, acoustic |
   | `sounds` | strings, synth, organ, wind, rest, unbowed (all but the strings) |
   | `percussion` | congas (bongos too), tambourine, bells, triangle, chimes, clatter (the other percussion) |
   | `drums` | kick, snare, toms, hihat, ride, crash, cymbals (ride and crash together) |

   Join several with commas (`backing,guitars`). Each one brings the ones it needs. Without `--parts` it does everything, which
   takes several times longer than `vocals`.

   `--best` gives cleaner vocals, drums and bass, but takes about twice as long and downloads 4 GB the first time. Use it only when
   asked for the best quality. Without it, the settings of the page decide; `--no-best` makes sure of the fast one.

2. **Follow the progress** with the last line: `total` goes from 0 to 1 and `remaining` is seconds left. Standard error only
   carries library warnings.
3. **Use the paths** in the last line: `{"event": "done", "tracks": {"vocals": {"file": "…", "level": -29.2}}}`. They are
   stereo 44.1 kHz files, float WAV or 24-bit FLAC as the page's settings say, all the same length and aligned with the song.

- If it exits with code 1, the last line is `{"event": "error", "error": "…"}`.
- Repeating a command is safe: what is already separated is not done again. Asking for more parts only does the new ones.
- Children add up to their parent, or very nearly: vocals + instrumental is the song, and rhythm + bass + guitar + piano + other + bleed is the
  instrumental. `parent` tells where each track comes from. Do not add a track to its own children.
- `level` below -60 dB means the instrument is barely in the song.
- Songs are separated one at a time; if another is running, this one waits its turn.
- `<repo>/stem-garden list --json` and `show "<id>" --json` show what already exists. `cancel "<id>"` stops one.
