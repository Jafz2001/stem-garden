---
name: stems
description: Split songs into tracks (vocals, instrumental, drums, bass, guitar, piano, other, and the individual drum pieces) with the local Stems program. Use when asked for stems, to remove or isolate vocals, for an instrumental or karaoke version, or for a single instrument from a song (also in Spanish - separar pistas, sacar la voz, instrumental).
---

# Stems

The program is `stems`, at the root of the repository: two folders above this skill, following the symlink if there is one
(`realpath`). On Windows it is `stems.bat`; in Git Bash, `stems`. There is no need to open the page. The first run installs
everything and downloads the models, which can take several minutes.

1. **Separate** in the background, with the smallest depth that does the job:

   ```sh
   <repo>/stems separar "/path/song.flac" --hasta voz --json
   ```

   | `--hasta` | Gives |
   |---|---|
   | `voz` | voz (vocals), instrumental |
   | `instrumentos` (default) | also bateria (drums), bajo (bass), guitarra, piano, otros (other), restos (vocal leftovers) |
   | `piezas` | also bombo (kick), caja (snare), toms, hihat, ride, crash |

2. **Follow the progress** with the last line: `total` goes from 0 to 1 and `restante` is seconds left. Standard error only
   carries library warnings.
3. **Use the paths** in the last line: `{"evento": "lista", "pistas": {"voz": {"archivo": "…", "nivel": -29.2}}}`. They are
   stereo 44.1 kHz float WAV files, all the same length and aligned with the song.

- If it exits with code 1, the last line is `{"evento": "error", "error": "…"}`.
- Repeating a command is safe: what is already separated is not done again. A greater depth continues from where it stopped.
- Children add up to their parent: voz + instrumental is the song, and bateria + bajo + guitarra + piano + otros + restos is
  the instrumental. Do not add a track to its own children.
- `nivel` below -60 dB means the instrument is barely in the song.
- Songs are separated one at a time; if another is running, this one waits its turn.
- `<repo>/stems lista --json` and `ver "<id>" --json` show what already exists. `cancelar "<id>"` stops one.
