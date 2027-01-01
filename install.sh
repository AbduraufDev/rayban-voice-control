#!/bin/bash
# Ray-Ban Voice Control o'rnatuvchisi (macOS). Qayta ishga tushirsa bo'ladi: bor narsani qayta qurmaydi.
#   ./install.sh            hammasini quradi va avto-start xizmatlarini o'rnatadi
#   ./install.sh --build    faqat quradi (xizmatlarsiz)
set -euo pipefail
cd "$(dirname "$0")"
D="$PWD"

for c in git cc ffmpeg cargo uv python3 claude; do
  command -v "$c" >/dev/null || { echo "Yetishmayapti: $c  (brew install ffmpeg rust uv;  Claude Code: https://claude.com/claude-code)"; exit 1; }
done

# 1. Telegram TinyASR: lokal, tekin o'zbekcha STT (model ~34 MB)
[ -d tinyasr ] || git clone --depth 1 https://github.com/dkaraush/tinyasr.git
[ -f tinyasr/target/release/libtinyasr.a ] || (cd tinyasr && cargo build --release --features c-api)
[ -f uz.tzf ] || gunzip -kc tinyasr/models/uz.tzf.gz > uz.tzf
[ -f silero_vad.onnx ] || gunzip -kc tinyasr/models/silero_vad.onnx.gz > silero_vad.onnx
cc -O2 -Itinyasr/include stt.c tinyasr/target/release/libtinyasr.a -o stt-bin

# 2. Qo'ng'iroq uchun Python muhiti (WebRTC)
[ -d .venv ] || uv venv --python 3.12 .venv -q
uv pip install -q --python .venv/bin/python aiortc aiohttp numpy

# 3. Sozlama fayli
if [ ! -f .env ]; then
  cp .env.example .env && chmod 600 .env
  sed -i '' "s/^WA_VERIFY=.*/WA_VERIFY=$(openssl rand -hex 12)/; s/^SC_KEY=.*/SC_KEY=$(openssl rand -hex 16)/" .env
  echo "Yaratildi: .env  -> Meta kalitlaringizni shu faylga yozing (README)."
fi

[ "${1:-}" = "--build" ] && { echo "Qurildi. Sinov: ./stt.sh <audio fayl>"; exit 0; }

# 4. Avto-start xizmatlari (Mac yonganda o'zi ko'tariladi)
A="$HOME/Library/LaunchAgents"; mkdir -p "$A"
svc() {  # nom, dastur, skript
  cat > "$A/com.rayban-voice.$1.plist" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>com.rayban-voice.$1</string>
<key>ProgramArguments</key><array><string>$2</string><string>$D/$3</string></array>
<key>WorkingDirectory</key><string>$D</string>
<key>EnvironmentVariables</key><dict><key>PATH</key><string>$(dirname "$(command -v claude)"):$(dirname "$(command -v ffmpeg)"):/usr/bin:/bin:/usr/sbin:/sbin</string><key>HOME</key><string>$HOME</string></dict>
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/><key>ThrottleInterval</key><integer>10</integer>
<key>StandardOutPath</key><string>$D/$1.log</string><key>StandardErrorPath</key><string>$D/$1.log</string>
</dict></plist>
P
  launchctl bootout "gui/$(id -u)/com.rayban-voice.$1" 2>/dev/null || true
  launchctl bootstrap "gui/$(id -u)" "$A/com.rayban-voice.$1.plist"
}
svc wa "$(command -v python3)" wa.py
svc call "$D/.venv/bin/python" call.py
echo "Tayyor. Xizmatlar: com.rayban-voice.wa (port 8790), com.rayban-voice.call (port 8792). Loglar: wa.log, call.log"
echo "Keyingi qadam: .env ni to'ldiring, tashqi manzilni ulang, so'ng ./meta.sh"
