---
name: stem-garden
description: Split songs into tracks (vocals, lead and backing vocals, instrumental, drums, bass, guitar, piano, other, and the individual drum pieces) with the local Stem Garden program. Use when asked for stems, to remove or isolate vocals, for an instrumental or karaoke version, or for a single instrument from a song (also in Spanish - separar pistas, sacar la voz, los coros, instrumental).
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
   | `instruments` | drums, bass, guitar, piano, other, bleed (vocal leftovers) |
   | `drums` | kick, snare, toms, hihat, ride, crash |

   Join several with commas (`backing,drums`). Each one brings the ones it comes from: `backing` needs `vocals`, `drums` needs
   `instruments`, and `instruments` needs `vocals`. Without `--parts` it does everything.

2. **Follow the progress** with the last line: `total` goes from 0 to 1 and `remaining` is seconds left. Standard error only
   carries library warnings.
3. **Use the paths** in the last line: `{"event": "done", "tracks": {"vocals": {"file": "…", "level": -29.2}}}`. They are
   stereo 44.1 kHz float WAV files, all the same length and aligned with the song.

- If it exits with code 1, the last line is `{"event": "error", "error": "…"}`.
- Repeating a command is safe: what is already separated is not done again. Asking for more parts only does the new ones.
- Children add up to their parent: vocals + instrumental is the song, lead + backing is the vocals, and drums + bass + guitar + piano + other + bleed is the
  instrumental. Do not add a track to its own children.
- `level` below -60 dB means the instrument is barely in the song.
- Songs are separated one at a time; if another is running, this one waits its turn.
- `<repo>/stem-garden list --json` and `show "<id>" --json` show what already exists. `cancel "<id>"` stops one.
