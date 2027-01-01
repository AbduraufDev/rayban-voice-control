"""VoiceLab (voicelab.uz) TTS — ElevenLabs helper'iga o'xshash. Kalit: vl/.vl_key (yoki VOICELAB_API_KEY).
tts(text, voice, out_wav, speed=1.0) -> 24 kHz mono WAV. voices() -> [{id,name,...}]. voice = 'voice_...' ID yoki ism (masalan 'Xurshid')."""
import json, os, time, uuid, urllib.request, urllib.error
D = os.path.dirname(os.path.abspath(__file__)); API = 'https://api.voicelab.uz/v1'
def _k():
    p = os.path.join(D, '.vl_key')
    return open(p).read().strip() if os.path.exists(p) else os.environ.get('VOICELAB_API_KEY', '')
def _req(path, body=None, method=None, extra=None):
    h = {'Authorization': f'Bearer {_k()}'}
    if body is not None: h['Content-Type'] = 'application/json'
    h.update(extra or {})
    r = urllib.request.Request(API + path if path.startswith('/') else path, data=None if body is None else json.dumps(body).encode(), headers=h, method=method)
    return urllib.request.urlopen(r, timeout=300)  # lison-v2 navbatida POST 120s+ kutadi
_VC = None
def voices():
    global _VC
    if _VC is None:
        _VC, page = [], 1
        while True:
            j = json.load(_req(f'/voices?page={page}')); _VC += j.get('data', [])
            pg = j.get('pagination') or {}
            if not pg.get('has_next'): break
            page = pg.get('next_page') or page + 1
    return _VC
def resolve(v):
    if v.startswith('voice_'): return v
    for x in voices():
        if (x.get('name') or '').lower().startswith(v.lower()): return x['id']
    raise KeyError(f'VoiceLab ovozi topilmadi: {v}')
def tts(text, voice, out, speed=1.0, lang='uz', model=None):  # model='lison-v2' — hissiyotli, [excited]/[happy]… teglarini tushunadi (1.5 kredit/belgi)
    body = {'text': text, 'language': lang, 'voice_id': resolve(voice), 'speed': speed, **({'model_id': model} if model else {})}
    r = _req('/tts', body, extra={'Idempotency-Key': 'pb-' + uuid.uuid4().hex[:24]})
    if r.status == 202:
        j = json.load(r); st = (j.get('status_url') or f"/tts/generations/{j['id']}").removeprefix('/v1')  # status_url '/v1/...' keladi, API da /v1 bor
        for _ in range(450):  # navbat 15 daqiqagacha
            time.sleep(2); g = json.load(_req(st))
            if g.get('audio_url'): data = urllib.request.urlopen(urllib.request.Request(g['audio_url'], headers={'User-Agent': 'Mozilla/5.0'}), timeout=120).read(); break
            if g.get('status') in ('failed', 'error'): raise RuntimeError(f'VoiceLab xato: {g}')
        else: raise TimeoutError('VoiceLab 202 javob tugamadi')
    else: data = r.read()
    open(out, 'wb').write(data); return out
