#!/bin/sh
# usage: stt.sh <any audio file> [lang]  -> text
D="$(cd "$(dirname "$0")" && pwd)"
ffmpeg -v error -i "$1" -ac 1 -ar 16000 -f f32le - | "$D/stt-bin" "$D/uz.tzf" "$D/silero_vad.onnx" "${2:-uz}" |
  python3 -c "import sys,json; print(' '.join(w['text'] for l in sys.stdin for w in json.loads(l)))"
