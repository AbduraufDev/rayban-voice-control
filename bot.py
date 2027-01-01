#!/usr/bin/env python3
"""Ovozli Jarvis: Telegram ovozli xabar -> TinyASR (lokal, o'zbekcha) -> Claude Code -> javob.

.env:  BOT_TOKEN=...  OWNER_ID=...  [CLAUDE_ARGS=--permission-mode ...]  [WORKDIR=~]
Sinov: python3 bot.py test <audio fayl>
"""
import json, os, shlex, subprocess, sys, tempfile, threading, time, urllib.parse, urllib.request

D = os.path.dirname(os.path.abspath(__file__))
for line in open(os.path.join(D, ".env")) if os.path.exists(os.path.join(D, ".env")) else []:
    if "=" in line and not line.startswith("#"):
        k, v = line.strip().split("=", 1)
        os.environ.setdefault(k, v)

TOKEN = os.environ.get("BOT_TOKEN", "")
OWNER = os.environ.get("OWNER_ID", "")
API = f"https://api.telegram.org/bot{TOKEN}/"
SID_FILE = os.path.join(D, ".session")


def tg(method, **params):
    data = urllib.parse.urlencode(params).encode()
    with urllib.request.urlopen(API + method, data, timeout=70) as r:
        return json.load(r)["result"]


def stt(path):
    return subprocess.run([os.path.join(D, "stt.sh"), path], capture_output=True, text=True, timeout=300).stdout.strip()


def ask_claude(text, on_text=None):
    """Claude Code'ni ishga tushiradi; oraliq matnlarni on_text ga beradi, yakuniy javobni qaytaradi."""
    cmd = ["claude", "-p", text, "--output-format", "stream-json", "--verbose"] + shlex.split(os.environ.get("CLAUDE_ARGS", ""))
    if os.path.exists(SID_FILE):
        cmd += ["--resume", open(SID_FILE).read().strip()]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         cwd=os.path.expanduser(os.environ.get("WORKDIR", "~")))
    killer = threading.Timer(1800, p.kill)
    killer.start()
    result = pending = err = None
    for line in p.stdout:
        try:
            d = json.loads(line)
        except ValueError:
            err = line.strip() or err
            continue
        if not isinstance(d, dict) or d.get("parent_tool_use_id"):  # sub-agent gaplari kerak emas
            continue
        if d.get("type") == "assistant":
            for c in d.get("message", {}).get("content", []):
                if c.get("type") == "text" and c["text"].strip():
                    if pending and on_text:
                        on_text(pending)
                    pending = c["text"]
        elif d.get("type") == "result":
            if d.get("session_id"):
                open(SID_FILE, "w").write(d["session_id"])
            result = d.get("result")
    p.wait()
    killer.cancel()
    return result or pending or err or "Claude javob bermadi"


def handle(m):
    chat = m["chat"]["id"]
    # faqat egasi: bu bot kompyuterda buyruq bajaradi
    if str(m.get("from", {}).get("id")) != OWNER:
        return
    text = m.get("text", "")
    if text == "/new":
        if os.path.exists(SID_FILE):
            os.remove(SID_FILE)
        return tg("sendMessage", chat_id=chat, text="Yangi suhbat.")
    media = m.get("voice") or m.get("video_note") or m.get("audio")
    if media:
        f = tg("getFile", file_id=media["file_id"])
        with tempfile.NamedTemporaryFile(suffix=".oga") as tmp:
            urllib.request.urlretrieve(f"https://api.telegram.org/file/bot{TOKEN}/{f['file_path']}", tmp.name)
            text = stt(tmp.name)
        tg("sendMessage", chat_id=chat, text="🎙 " + (text or "(hech narsa eshitilmadi)"))
    if not text:
        return
    tg("sendChatAction", chat_id=chat, action="typing")
    answer = ask_claude(text)
    for i in range(0, len(answer), 4000):
        tg("sendMessage", chat_id=chat, text=answer[i:i + 4000])


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "test":
        text = stt(sys.argv[2])
        assert text, "STT bo'sh qaytdi"
        print("STT:", text)
        print("Claude:", ask_claude("Bir gap bilan javob ber: " + text))
        return
    assert TOKEN and OWNER, ".env ichida BOT_TOKEN va OWNER_ID kerak"
    offset = 0
    while True:
        try:
            for u in tg("getUpdates", offset=offset, timeout=60):
                offset = u["update_id"] + 1
                if "message" in u:
                    handle(u["message"])
        except Exception as e:  # tarmoq uzilsa yoki bitta xabar yiqilsa bot o'lmasin
            print("xato:", e, file=sys.stderr)
            time.sleep(3)


if __name__ == "__main__":
    main()
