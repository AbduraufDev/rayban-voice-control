#!/usr/bin/env python3
"""Ovozli Jarvis, WhatsApp kirishi (rasmiy Cloud API webhook).

«Hey Meta, send a voice message to Jarvis on WhatsApp» -> shu server -> TinyASR -> Claude Code -> WhatsApp javob.

.env:  WA_TOKEN=...  WA_APP_SECRET=...  WA_VERIFY=<o'zingiz o'ylagan so'z>  WA_OWNER=9989XXXXXXXX  [WA_PORT=8790]
Sinov: python3 wa.py test
"""
import hashlib, hmac, json, os, sys, tempfile, threading, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from bot import ask_claude, stt  # .env ni ham shu yuklaydi

E = os.environ.get
GRAPH = "https://graph.facebook.com/" + E("WA_GRAPH_VERSION", "v23.0") + "/"
HINT = E("WA_HINT", "(Ovozli buyruq, javob ko'zoynakda o'qiladi: 1-2 gap bilan qisqa javob ber.) ")
seen = set()  # Meta javob kechiksa xabarni qayta yuboradi


def graph(path, body=None):
    req = urllib.request.Request(path if path.startswith("http") else GRAPH + path,
                                 json.dumps(body).encode() if body else None,
                                 {"Authorization": "Bearer " + E("WA_TOKEN", ""), "Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=60).read()


def signed(raw, header):
    want = "sha256=" + hmac.new(E("WA_APP_SECRET", "").encode(), raw, hashlib.sha256).hexdigest()
    return bool(E("WA_APP_SECRET")) and hmac.compare_digest(want, header or "")


def handle(payload):
    for entry in payload.get("entry", []):
        for ch in entry.get("changes", []):
            v = ch.get("value", {})
            print("webhook:", ch.get("field"), [k for k in v if k != "metadata"],
                  [(m.get("from"), m.get("type")) for m in v.get("messages", [])], file=sys.stderr, flush=True)
            for m in v.get("messages", []):
                # faqat egasi: bu server kompyuterda buyruq bajaradi
                if m.get("from") != E("WA_OWNER") or m["id"] in seen:
                    continue
                seen.add(m["id"])
                text = m.get("text", {}).get("body", "")
                if m.get("type") == "audio":
                    url = json.loads(graph(m["audio"]["id"]))["url"]
                    with tempfile.NamedTemporaryFile(suffix=".ogg") as tmp:
                        tmp.write(graph(url))
                        tmp.flush()
                        text = stt(tmp.name)
                print("matn:", text, file=sys.stderr, flush=True)
                if not text:
                    continue
                answer = ask_claude(HINT + text)
                graph(v["metadata"]["phone_number_id"] + "/messages",
                      {"messaging_product": "whatsapp", "to": m["from"], "type": "text",
                       "text": {"body": answer[:4000]}})


class H(BaseHTTPRequestHandler):
    def do_GET(self):  # Meta webhook'ni ulashda bir marta tekshiradi
        q = parse_qs(urlparse(self.path).query)
        ok = E("WA_VERIFY") and q.get("hub.verify_token", [""])[0] == E("WA_VERIFY")
        self.send_response(200 if ok else 403)
        self.end_headers()
        if ok:
            self.wfile.write(q.get("hub.challenge", [""])[0].encode())

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path == "/sc":  # iPhone Shortcut: audio (yoki matn) keladi, javob shu so'rovning o'zida qaytadi
            if not (E("SC_KEY") and hmac.compare_digest(E("SC_KEY"), self.headers.get("X-Key", ""))):
                self.send_response(403)
                return self.end_headers()
            if self.headers.get("Content-Type", "").startswith("text/"):
                text = raw.decode()
            else:
                with tempfile.NamedTemporaryFile() as tmp:
                    tmp.write(raw)
                    tmp.flush()
                    text = stt(tmp.name)
            out = ask_claude(HINT + text) if text else "Hech narsa eshitilmadi."
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            return self.wfile.write(out.encode())
        ok = signed(raw, self.headers.get("X-Hub-Signature-256"))
        self.send_response(200 if ok else 403)
        self.end_headers()
        if ok:  # darhol 200, ish fonda: Claude uzoq ishlashi mumkin
            threading.Thread(target=safe, args=(json.loads(raw),), daemon=True).start()


def safe(payload):
    try:
        handle(payload)
    except Exception as e:
        print("xato:", e, file=sys.stderr)


def selftest():
    global graph, ask_claude
    os.environ.update(WA_APP_SECRET="s", WA_OWNER="998900000000")
    raw = b'{"a":1}'
    assert signed(raw, "sha256=" + hmac.new(b"s", raw, hashlib.sha256).hexdigest())
    assert not signed(raw, "sha256=bad") and not signed(raw, None)
    sent = []
    graph = lambda path, body=None: sent.append((path, body))
    ask_claude = lambda t: "javob:" + t
    msg = lambda frm, i: {"entry": [{"changes": [{"value": {"metadata": {"phone_number_id": "PN"}, "messages": [
        {"from": frm, "id": i, "type": "text", "text": {"body": "salom"}}]}}]}]}
    handle(msg("111", "a"))                    # begona raqam: e'tiborsiz
    handle(msg("998900000000", "b"))
    handle(msg("998900000000", "b"))           # takror: bir marta
    assert len(sent) == 1 and sent[0][0] == "PN/messages" and sent[0][1]["text"]["body"].endswith("salom"), sent
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:
        selftest()
    else:
        assert E("SC_KEY") or (E("WA_APP_SECRET") and E("WA_OWNER")), ".env ichida SC_KEY yoki WA_* kerak"
        ThreadingHTTPServer(("127.0.0.1", int(E("WA_PORT", "8790"))), H).serve_forever()
