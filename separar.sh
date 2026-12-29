#!/bin/zsh
# Separación en etapas con RoFormer (44,1 kHz, salida WAV float).
#   uso: ./separar.sh "/ruta/cancion.flac"
# Etapas:
#   1) Voz / instrumental   -> MelBand RoFormer Vocals (Kimberley Jensen)
#   2) Instrumental         -> BS-RoFormer SW (jarredou): bajo, batería, guitarra, piano, otros
#   3) Batería              -> MDX23C DrumSep: bombo, caja, toms, hi-hat, ride, crash
set -e
setopt null_glob
cd "$(dirname "$0")"
IN="$1"
[ -f "$IN" ] || { echo "falta archivo: $IN"; exit 1; }
NAME="$(basename "${IN%.*}")"
OUT="salida/$NAME"
mkdir -p "$OUT"/{1_voz,2_instrumentos,3_bateria}
SEP=(.venv/bin/audio-separator --model_file_dir models --output_format WAV --normalization 1000 --use_soundfile --log_level warning)

# Avisar si no es 44,1 kHz (los modelos trabajan a 44,1 kHz)
SR=$(.venv/bin/python -I -c 'import soundfile,sys;print(soundfile.info(sys.argv[1]).samplerate)' "$IN")
[ "$SR" = 44100 ] || echo "OJO: el archivo es $SR Hz, no 44100"

echo "== 1/3 voz / instrumental"
"${SEP[@]}" -m vocals_mel_band_roformer.ckpt --output_dir "$OUT/1_voz" "$IN"
INST=$(ls "$OUT"/1_voz/*\([Oo]ther\)*.wav "$OUT"/1_voz/*\([Ii]nstrumental\)*.wav 2>/dev/null | head -1)
[ -n "$INST" ] || { echo "no encontré el instrumental en $OUT/1_voz"; exit 1; }

echo "== 2/3 instrumental -> bajo, batería, guitarra, piano, otros"
"${SEP[@]}" -m BS-Roformer-SW.ckpt --output_dir "$OUT/2_instrumentos" "$INST"
DRUMS=$(ls "$OUT"/2_instrumentos/*\([Dd]rums\)*.wav | head -1)

echo "== 3/3 batería -> bombo, caja, toms, hi-hat, ride, crash"
"${SEP[@]}" -m MDX23C-DrumSep-aufr33-jarredou.ckpt --output_dir "$OUT/3_bateria" "$DRUMS"

echo "listo: $OUT"
ls -R "$OUT"
