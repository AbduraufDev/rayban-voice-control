#!/usr/bin/env python3
"""Jarvis bilan WhatsApp qo'ng'irog'i («Hey Meta, call Jarvis on WhatsApp»).

wa.py imzosi tekshirilgan "calls" webhook'ini shu yerga (127.0.0.1:8792) uzatadi ->
WebRTC (aiortc) -> gap tugashini aniqlash -> TinyASR -> Claude Code -> VoiceLab TTS -> ovoz.
Ishga tushirish: .venv/bin/python call.py     Sinov: .venv/bin/python call.py test <audio>
"""
import asyncio, fractions, hashlib, os, re, subprocess, sys, tempfile, time, wave

import numpy as np
from aiohttp import web
from aiortc import RTCConfiguration, RTCIceServer, RTCPeerConnection, RTCSessionDescription
from aiortc.mediastreams import MediaStreamError, MediaStreamTrack
from av import AudioFrame, AudioResampler

from bot import D, ask_claude, stt
from wa import E, graph

sys.path.insert(0, os.path.join(D, "vl"))
import vltts  # noqa: E402

HINT = E("CALL_HINT", "(Jonli ovozli qo'ng'iroq: javobing ovoz chiqarib o'qiladi. Oddiy og'zaki o'zbek tilida, 1-2 qisqa gap bilan "
                      "javob ber; markdown, ro'yxat, kod va havola ishlatma. Ish uzun bo'lsa, boshida bir gap bilan nima qilayotganingni ayt. "
                      "Tasdiq kerak bo'lsa, qisqa savol berib to'xta: keyingi gapim javob bo'ladi.) ")
VOICE, MODEL = E("VL_VOICE", "Javohir"), E("VL_MODEL") or None  # lison: ~1.5 s; lison-v2 chiroyliroq, lekin ~5 s
RATE = 48000
CACHE = os.path.join(D, "tts-cache")
os.makedirs(CACHE, exist_ok=True)
log = lambda *a: print(time.strftime("%T"), *a, file=sys.stderr, flush=True)
calls = {}


def speech(text):
    """Matn -> 48 kHz mono s16 PCM (bir xil matn qayta so'ralmaydi)."""
    text = re.sub(r"https?://\S+|[*_`#>\[\]]", "", text).strip()[:600]
    if not text:
        return b""
    wav = os.path.join(CACHE, hashlib.sha1(f"{VOICE}{MODEL}{text}".encode()).hexdigest()[:16] + ".wav")
    if not os.path.exists(wav):
        vltts.tts(text, VOICE, wav, model=MODEL)
    return subprocess.run(["ffmpeg", "-v", "error", "-i", wav, "-ar", str(RATE), "-ac", "1", "-f", "s16le", "-"],
                          capture_output=True).stdout


class Out(MediaStreamTrack):
    """Jarvis ovozi: navbatdagi PCM'ni 20 ms bo'laklab beradi, bo'sh bo'lsa sukunat."""
    kind = "audio"

    def __init__(self):
        super().__init__()
        self.buf, self.n, self.t0, self.quiet_at = bytearray(), 0, None, 0.0

    def speaking(self):  # gapirayotganda va undan 0.4 s keyin mikrofonni tinglamaymiz (o'z ovozimizni eshitmaslik uchun)
        return bool(self.buf) or time.time() < self.quiet_at

    async def recv(self):
        if self.t0 is None:
            self.t0 = time.time()
        await asyncio.sleep(max(0, self.t0 + self.n * 0.02 - time.time()))
        chunk = bytes(self.buf[:1920])
        del self.buf[:1920]
        if chunk:
            self.quiet_at = time.time() + 0.4
        frame = AudioFrame(format="s16", layout="mono", samples=960)
        frame.planes[0].update(chunk.ljust(1920, b"\0"))
        frame.sample_rate, frame.pts, frame.time_base = RATE, self.n * 960, fractions.Fraction(1, RATE)
        self.n += 1
        return frame


class Ear:
    """shortcut: gap tugashini oddiy balandlik (RMS) + 0.9 s sukunat bilan aniqlaydi; shovqinli joyda
    yolg'on ishlasa tinyasr'ning streaming sessiyasi (end-of-turn) ga o'tkazish kerak."""
    LOUD, END, MIN = int(E("CALL_LOUD", "500")), 0.9, 0.4

    def __init__(self):
        self.buf, self.voiced, self.silence = [], 0.0, 0.0

    def feed(self, pcm):  # pcm: 16 kHz int16 numpy; gap tugasa butun gapni qaytaradi
        dur = len(pcm) / 16000
        loud = np.sqrt(np.mean(pcm.astype(np.float32) ** 2)) > self.LOUD
        if not loud and not self.voiced:
            self.buf = self.buf[-15:] + [pcm]  # gap boshidagi ~0.3 s kesilmasin
            return None
        self.buf.append(pcm)
        self.voiced, self.silence = (self.voiced + dur, 0.0) if loud else (self.voiced, self.silence + dur)
        if self.silence < self.END and sum(map(len, self.buf)) < 16000 * 40:  # to'xtamay gapirsa ham 40 s da kesiladi
            return None
        out, ok = np.concatenate(self.buf), self.voiced >= self.MIN
        self.reset()
        return out if ok else None

    def reset(self):
        self.buf, self.voiced, self.silence = [], 0.0, 0.0


def transcribe(pcm):
    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        with wave.open(tmp.name, "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000)
            w.writeframes(pcm.tobytes())
        return stt(tmp.name)


async def converse(track, out):
    loop, ear, heard = asyncio.get_running_loop(), Ear(), asyncio.Queue()
    to16k = AudioResampler(format="s16", layout="mono", rate=16000)

    async def say(text):
        out.buf += await asyncio.to_thread(speech, text)

    async def think():
        while True:
            text = await asyncio.to_thread(transcribe, await heard.get())
            log("eshitdim:", text)
            if not text:
                continue
            await say("Xo'p.")  # darhol tasdiq: Claude bir necha soniya o'ylaydi
            interim = lambda t: asyncio.run_coroutine_threadsafe(say(t), loop)
            answer = await asyncio.to_thread(ask_claude, HINT + text, interim)
            log("javob:", answer)
            await say(answer)

    worker = asyncio.create_task(think())
    try:
        while True:
            frame = await track.recv()
            if out.speaking():
                ear.reset()
                continue
            for f in to16k.resample(frame):
                done = ear.feed(f.to_ndarray().reshape(-1))
                if done is not None:
                    heard.put_nowait(done)
    except MediaStreamError:
        pass
    finally:
        worker.cancel()


async def answer_call(call, pn):
    cid, post = call["id"], lambda body: asyncio.to_thread(graph, pn + "/calls", {"messaging_product": "whatsapp", "call_id": cid, **body})
    # faqat egasi: qo'ng'iroq ham kompyuterda buyruq bajaradi
    if call.get("from") != E("WA_OWNER"):
        log("begona qo'ng'iroq rad etildi:", call.get("from"))
        return await post({"action": "reject"})
    pc = RTCPeerConnection(RTCConfiguration([RTCIceServer("stun:stun.l.google.com:19302")]))
    out = Out()
    calls[cid] = pc
    pc.addTrack(out)
    pc.on("track", lambda track: asyncio.ensure_future(converse(track, out)))

    @pc.on("connectionstatechange")
    async def _():
        log("aloqa:", pc.connectionState)
        if pc.connectionState == "connected":
            out.buf += await asyncio.to_thread(speech, "Eshitaman.")
        if pc.connectionState in ("failed", "closed"):
            calls.pop(cid, None)

    await pc.setRemoteDescription(RTCSessionDescription(call["session"]["sdp"], "offer"))
    await pc.setLocalDescription(await pc.createAnswer())
    session = {"sdp_type": "answer", "sdp": pc.localDescription.sdp}
    for action in ("pre_accept", "accept"):
        log(action, (await post({"action": action, "session": session}))[:200])


async def on_webhook(req):
    body = await req.json()
    call = body["call"]
    log("webhook:", call.get("event"), call.get("id"), call.get("status", ""))
    if call.get("event") == "connect":
        task = asyncio.ensure_future(answer_call(call, body["phone_number_id"]))
        task.add_done_callback(lambda t: t.exception() and log("xato:", repr(t.exception())))
    elif call.get("event") == "terminate" and call["id"] in calls:
        await calls.pop(call["id"]).close()
    return web.Response(text="ok")


def selftest(path):
    """Fayldagi gapni 20 ms bo'laklab Ear'ga beradi: gap ajralishi, STT va TTS tekshiriladi."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ar", "16000", "-ac", "1", "-f", "s16le", "-"], capture_output=True).stdout
    pcm = np.concatenate([np.frombuffer(raw, np.int16), np.zeros(16000 * 2, np.int16)])  # oxiriga 2 s sukunat
    ear, got = Ear(), []
    for i in range(0, len(pcm), 320):
        done = ear.feed(pcm[i:i + 320])
        if done is not None:
            got.append(transcribe(done))
    assert got and all(got), f"gap ajralmadi: {got}"
    print("gaplar:", got)
    t = time.time()
    audio = speech("Eshitaman.")
    assert len(audio) > RATE, "TTS bo'sh"
    print(f"TTS: {len(audio) / 2 / RATE:.1f} s ovoz, {time.time() - t:.1f} s da")
    out = Out()
    out.buf += audio
    frame = asyncio.run(out.recv())
    assert frame.samples == 960 and out.speaking()
    print("ok")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "test":
        selftest(sys.argv[2])
    else:
        app = web.Application()
        app.router.add_post("/call", on_webhook)
        web.run_app(app, host="127.0.0.1", port=int(E("CALL_PORT", "8792")), print=None)
