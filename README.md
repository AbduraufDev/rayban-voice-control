# Ray-Ban Voice Control

**English** · [O'zbekcha](#ray-ban-voice-control-ozbekcha)

Speak Uzbek to your Ray-Ban Meta glasses (or plain WhatsApp), and **Claude Code** on your Mac at home does the work and sends the answer back.

Page: [abdurauf.uz/rayban-voice-control](https://abdurauf.uz/rayban-voice-control/)

```
"Hey Meta, send a voice message to Jarvis on WhatsApp"
        │  voice message / photo / call
        ▼
WhatsApp Cloud API ──webhook──▶ your public URL ──tunnel──▶ Mac
                                                             │
                   TinyASR (local, free, Uzbek STT)      ◀───┤
                   Claude Code (commands, files, web)    ◀───┤
                   the answer returns to WhatsApp as text ◀──┘
```

- **Voice message** → transcribed → Claude runs it → the answer arrives in WhatsApp. Long jobs also send progress updates.
- **Photo** ("send a photo to Jarvis") → Claude looks at the picture; your next voice message is a question about it.
- **Call** ("call Jarvis on WhatsApp") → a live voice conversation, answered with an Uzbek voice (VoiceLab). *Experimental.*
- **iPhone Shortcut** and **Telegram bot** entry points are included too (optional).

Speech-to-text is free and offline: Telegram's [TinyASR](https://github.com/dkaraush/tinyasr) model (the Uzbek pack is ~34 MB).

> Every key is yours. The repo contains nobody's keys: your own Meta app, your own Claude subscription and your own VoiceLab key live in `.env` and `vl/.vl_key`, which never go into git.

## Quick start: let Claude install it

Open Claude Code on the Mac and paste this prompt. Claude does the terminal work and stops at the steps only you can do (your Meta account, your keys).

```text
Install Ray-Ban Voice Control on this Mac for me.

1. Check that ffmpeg, rust and uv are installed (brew install whatever is missing) and that the `claude` command works.
2. Clone https://github.com/AbduraufDev/rayban-voice-control into ~/rayban-voice-control, read its README, then run ./install.sh.
3. Walk me through the parts only I can do, one step at a time, and wait for me after each: creating the Meta app, adding my WhatsApp number as a recipient, and getting a public HTTPS URL for port 8790.
4. Never ask me to paste tokens or secrets into this chat. Tell me which line of .env each value goes on and I will type it there myself.
5. When .env is filled in, run ./meta.sh and python3 wa.py test, and tell me exactly what passed and what failed.
6. Leave CLAUDE_ARGS empty. Explain what each permission level allows and let me choose.
```

Prefer to do it by hand? The steps below are the same thing, written out.

## Requirements

| What | Notes |
|---|---|
| Mac (Apple Silicon) | always on and online |
| [Claude Code](https://claude.com/claude-code) | installed and logged in (the `claude` command works) |
| Homebrew packages | `brew install ffmpeg rust uv` |
| Meta developer account | free; gives you a WhatsApp test number |
| Public HTTPS URL | so Meta can deliver webhooks (two options below) |
| VoiceLab key | only for calls; messages work without it |
| Ray-Ban Meta | optional: it also works from WhatsApp itself |

## 1. Install

```bash
git clone https://github.com/AbduraufDev/rayban-voice-control.git
cd rayban-voice-control
./install.sh
```

The script builds TinyASR, unpacks the Uzbek model, prepares the Python environment, creates `.env` and installs two auto-start services (`wa.py` on port 8790, `call.py` on port 8792).

You can try the STT right away:

```bash
./stt.sh some-audio.ogg
```

## 2. Meta app (your own keys)

1. [developers.facebook.com](https://developers.facebook.com) → **Create app** → use case: **Connect with customers through WhatsApp**. It asks for a business portfolio (you can create one there).
2. **Use cases → Customize → Step 1. Try it out**: Meta gives you a test number. Take from this page:
   - **Phone Number ID** → `WA_PHONE_ID`
   - **Messaging account ID** → `WA_WABA_ID`
   - **Generate token** → `WA_TOKEN`
3. **Recipient → Manage phone number list**: add your own WhatsApp number and enter the code you receive. Put the same number in `WA_OWNER` (no `+`: `9989XXXXXXXX`).
4. **App settings → Basic**: **App ID** → `WA_APP_ID`, **App secret** → `WA_APP_SECRET`.
5. Save the test number in your phone under a name, for example **Jarvis** (the name is your choice; a short English name is easiest for the glasses to recognise). The examples below use that name.

Everything goes into `.env`. `install.sh` has already generated `WA_VERIFY` and `SC_KEY`.

> The token from "Generate token" lives for about 24 hours. For permanent use, create a non-expiring token under Business Settings → System users and put it in `WA_TOKEN`.

## 3. Public URL

Meta delivers messages to a public HTTPS URL, while the Mac sits at home. Put the URL in `PUBLIC_URL` in `.env`.

**A. Your own server (the tested path).** nginx on the server:

```nginx
server {
  server_name voice.example.com;
  client_max_body_size 25m;
  location / { proxy_pass http://127.0.0.1:3791; proxy_read_timeout 600s; }
}
```

Add HTTPS with `certbot --nginx -d voice.example.com`, then open a reverse tunnel from the Mac (with an SSH key):

```bash
ssh -N -o ServerAliveInterval=30 -o ExitOnForwardFailure=yes -R 127.0.0.1:3791:127.0.0.1:8790 user@server
```

Wrap that command in a LaunchAgent to keep it running.

**B. No server: Cloudflare Tunnel** (not tested by the author). `brew install cloudflared`, create a named tunnel on your domain and point it at `http://localhost:8790`. The temporary `cloudflared tunnel --url http://localhost:8790` address changes on every start, so it is only good for a quick trial.

## 4. Connect Meta

Once `.env` is filled in and the URL works:

```bash
launchctl kickstart -k gui/$(id -u)/com.rayban-voice.wa
./meta.sh
```

The script registers the webhook, subscribes to message and call events, and enables calling on the test number. All three steps should return `{"success":true}`.

## 5. Permissions (important)

By default the assistant cannot ask for permission, so it only does what your Claude Code settings already allow. You widen that yourself through `CLAUDE_ARGS` in `.env`:

```bash
# web search only
CLAUDE_ARGS=--allowedTools WebSearch WebFetch
# also run commands and edit files on the computer
CLAUDE_ARGS=--permission-mode acceptEdits --allowedTools WebSearch WebFetch Bash
```

After a change: `launchctl kickstart -k gui/$(id -u)/com.rayban-voice.wa` (and `.call` for calls).

The more you allow, the more someone who gets into your WhatsApp account can do on your Mac. Turn on two-step verification in WhatsApp.

## 6. Usage

| You say | What happens |
|---|---|
| "Hey Meta, send a voice message to Jarvis on WhatsApp", then speak Uzbek | the command runs and the answer arrives in WhatsApp |
| "Hey Meta, send a photo to Jarvis on WhatsApp" | Claude looks at the photo and says what it shows |
| "Hey Meta, call Jarvis on WhatsApp" | live conversation: speak, pause for ~1 second, and it answers |
| A plain text or voice message to Jarvis in WhatsApp | the same, without glasses |

The "Hey Meta" command itself is spoken in English; inside the message you speak Uzbek. Check on your own glasses whether voice commands are enabled in your country.

### Call voice (VoiceLab)

[voicelab.uz](https://voicelab.uz) → MCP and API → API keys → create a key and write it to the file:

```bash
pbpaste > vl/.vl_key && chmod 600 vl/.vl_key
```

With `VL_MODEL` empty the fast model is used (~1.5 s). `VL_MODEL=lison-v2` sounds better but is slower (~5 s).

### iPhone Shortcut (optional)

Shortcut: **Record Audio** → **Get Contents of URL** (`POST`, `PUBLIC_URL/sc`, header `X-Key: <SC_KEY>`, Request Body: File = the recording) → **Show Result**. Name it "Jarvis" and you can start it with "Hey Siri, Jarvis".

### Telegram bot (optional)

Get a token from @BotFather, put `BOT_TOKEN` and `OWNER_ID` (your Telegram ID) in `.env`, and run `python3 bot.py`. No public URL needed.

## Files

| File | Role |
|---|---|
| `wa.py` | WhatsApp webhook server: signature check, voice/text/photo, Shortcut endpoint |
| `call.py` | WhatsApp calls: WebRTC, end-of-speech detection, VoiceLab voice |
| `bot.py` | Telegram entry point and the shared core (STT, running Claude Code) |
| `stt.c`, `stt.sh` | TinyASR wrapper: any audio file → Uzbek text |
| `vl/vltts.py` | VoiceLab TTS helper |
| `install.sh`, `meta.sh` | install and Meta setup |

Self-tests: `python3 wa.py test`, `.venv/bin/python call.py test <audio>`, `python3 bot.py test <audio>`.

## Security

- The webhook only accepts requests with a valid Meta signature (`X-Hub-Signature-256`, made with your App Secret).
- The assistant only answers messages and calls from the `WA_OWNER` number; everyone else is ignored.
- The servers bind to `127.0.0.1` only and are reachable from outside solely through the tunnel.
- `.env`, `vl/.vl_key`, logs and received photos are in `.gitignore`.

## Limitations

- Calls are experimental: tested locally, not widely tested on different networks. There is a pause of a few seconds before each answer, you cannot interrupt the assistant while it speaks, and in a noisy place it may misjudge where your sentence ends.
- Only Uzbek speech is recognised. TinyASR writes in the new alphabet (`ö`, `ğ`), which Claude understands.
- The glasses read text answers aloud with an English voice, so Uzbek text may sound garbled.
- One command runs for at most 30 minutes. A message that arrives before the job ends waits in a queue.
- A Meta test number allows at most 5 recipients: this is for personal use, not for running a service. Check the WhatsApp Business Platform terms yourself.
- macOS only (LaunchAgent, `sed -i ''`). A Linux port is possible, but the scripts are not adapted.
- Code comments and the assistant's own prompts are in Uzbek.

## License

MIT. TinyASR and its models are Apache-2.0 (downloaded separately).

---

# Ray-Ban Voice Control (o'zbekcha)

[English](#ray-ban-voice-control) · **O'zbekcha**

Ray-Ban Meta ko'zoynagiga (yoki oddiy WhatsApp'ga) o'zbekcha gapirasiz, uydagi Mac'ingizda **Claude Code** ishni bajaradi va javobni qaytaradi.

Sahifa: [abdurauf.uz/rayban-voice-control](https://abdurauf.uz/rayban-voice-control/)

```
«Hey Meta, send a voice message to Jarvis on WhatsApp»
        │  ovozli xabar / rasm / qo'ng'iroq
        ▼
WhatsApp Cloud API ──webhook──▶ sizning manzilingiz ──tunnel──▶ Mac
                                                                 │
                       TinyASR (lokal, tekin, o'zbekcha STT) ◀───┤
                       Claude Code (buyruq, fayl, internet)  ◀───┤
                       javob matn bo'lib WhatsApp'ga qaytadi ◀───┘
```

- **Ovozli xabar** → matnga aylanadi → Claude bajaradi → javob WhatsApp'ga keladi. Uzun ishda oraliq holat xabarlari ham keladi.
- **Rasm** («send a photo to Jarvis») → Claude rasmni ko'radi, keyingi ovozli xabaringiz shu rasm haqida savol bo'ladi.
- **Qo'ng'iroq** («call Jarvis on WhatsApp») → jonli ovozli suhbat, javob o'zbekcha ovoz bilan (VoiceLab). *Tajriba holatida.*
- **iPhone Shortcut** va **Telegram bot** kirishlari ham bor (ixtiyoriy).

Nutqni matnga aylantirish pulsiz va internetsiz ishlaydi: Telegram'ning [TinyASR](https://github.com/dkaraush/tinyasr) modeli (o'zbekcha paketi ~34 MB).

> Hamma kalit sizniki. Repoda hech kimning kaliti yo'q: o'zingizning Meta ilovangiz, o'zingizning Claude obunangiz, o'zingizning VoiceLab kalitingiz `.env` va `vl/.vl_key` fayllarida turadi, ular git'ga tushmaydi.

## Tez yo'l: Claude o'zi o'rnatsin

Mac'da Claude Code'ni oching va shu promptni tashlang. Terminal ishini Claude qiladi, faqat siz qila oladigan qadamlarda (Meta akkauntingiz, kalitlaringiz) to'xtab sizni kutadi.

```text
Shu Mac'ga Ray-Ban Voice Control'ni o'rnatib ber.

1. ffmpeg, rust va uv o'rnatilganini tekshir (yo'g'ini brew install qil), `claude` buyrug'i ishlashini ham tekshir.
2. https://github.com/AbduraufDev/rayban-voice-control ni ~/rayban-voice-control ga klon qil, README'ni o'qi, keyin ./install.sh ni ishga tushir.
3. Faqat men qila oladigan qismlarni bittadan tushuntir va har biridan keyin meni kut: Meta ilovasini ochish, WhatsApp raqamimni qabul qiluvchi qilib qo'shish, 8790-port uchun ochiq HTTPS manzil olish.
4. Token va maxfiy kalitlarni chatga yozishimni so'rama. Qaysi qiymat .env ning qaysi qatoriga yozilishini ayt, o'zim yozaman.
5. .env to'lgach ./meta.sh va python3 wa.py test ni ishga tushir, nima o'tgani va nima o'tmaganini aniq ayt.
6. CLAUDE_ARGS ni bo'sh qoldir. Har bir ruxsat darajasi nimaga yo'l ochishini tushuntir, men tanlayman.
```

Qo'lda o'rnatmoqchi bo'lsangiz, pastdagi qadamlar aynan shuning o'zi.

## Nima kerak

| Narsa | Izoh |
|---|---|
| Mac (Apple Silicon) | doim yoqiq va internetga ulangan |
| [Claude Code](https://claude.com/claude-code) | o'rnatilgan va login qilingan (`claude` buyrug'i ishlasin) |
| Homebrew paketlari | `brew install ffmpeg rust uv` |
| Meta dasturchi akkaunti | tekin; WhatsApp sinov raqamini beradi |
| Tashqi HTTPS manzil | Meta webhook yuborishi uchun (pastda ikki yo'l) |
| VoiceLab kaliti | faqat qo'ng'iroq uchun; xabarlar usiz ham ishlaydi |
| Ray-Ban Meta | ixtiyoriy: WhatsApp'ning o'zidan ham ishlatsa bo'ladi |

## 1. O'rnatish

```bash
git clone https://github.com/AbduraufDev/rayban-voice-control.git
cd rayban-voice-control
./install.sh
```

Skript TinyASR'ni quradi, o'zbekcha modelni ochadi, Python muhitini tayyorlaydi, `.env` faylini yaratadi va ikkita avto-start xizmatini o'rnatadi (`wa.py` — port 8790, `call.py` — port 8792).

STT'ni darhol sinab ko'rish mumkin:

```bash
./stt.sh biror-ovoz.ogg
```

## 2. Meta ilovasi (o'z kalitlaringiz)

1. [developers.facebook.com](https://developers.facebook.com) → **Create app** → use case: **Connect with customers through WhatsApp**. Biznes portfolio so'raydi (yo'q bo'lsa o'sha yerda yaratiladi).
2. **Use cases → Customize → Step 1. Try it out**: Meta sinov raqami beradi. Shu sahifadan oling:
   - **Phone Number ID** → `WA_PHONE_ID`
   - **Messaging account ID** → `WA_WABA_ID`
   - **Generate token** → `WA_TOKEN`
3. **Recipient → Manage phone number list**: o'z WhatsApp raqamingizni qo'shing va kelgan kodni kiriting. Shu raqamni `WA_OWNER` ga yozing (`+` siz: `9989XXXXXXXX`).
4. **App settings → Basic**: **App ID** → `WA_APP_ID`, **App secret** → `WA_APP_SECRET`.
5. Sinov raqamini telefoningizda biror nom bilan saqlang, masalan **Jarvis** (nomni o'zingiz tanlaysiz; ko'zoynak oson taniydigan qisqa inglizcha nom qulay). Quyidagi misollarda shu nom ishlatilgan.

Hammasi `.env` fayliga yoziladi. `WA_VERIFY` va `SC_KEY` ni `install.sh` o'zi yaratgan.

> «Generate token» bergan token taxminan 24 soat yashaydi. Doimiy ishlashi uchun Business Settings → System users orqali muddatsiz token oling va `WA_TOKEN` ga yozing.

## 3. Tashqi manzil

Meta xabarlarni ochiq HTTPS manzilga yuboradi, Mac esa uyda. Manzilni `.env` dagi `PUBLIC_URL` ga yozing.

**A. O'z serveringiz bo'lsa (tekshirilgan yo'l).** Serverda nginx:

```nginx
server {
  server_name voice.example.com;
  client_max_body_size 25m;
  location / { proxy_pass http://127.0.0.1:3791; proxy_read_timeout 600s; }
}
```

`certbot --nginx -d voice.example.com` bilan HTTPS qo'ying, so'ng Mac'dan teskari tunnel oching (SSH kaliti bilan):

```bash
ssh -N -o ServerAliveInterval=30 -o ExitOnForwardFailure=yes -R 127.0.0.1:3791:127.0.0.1:8790 user@server
```

Doimiy bo'lishi uchun shu buyruqni LaunchAgent qilib qo'ying.

**B. Serversiz: Cloudflare Tunnel** (bu yo'l muallif tomonidan sinalmagan). `brew install cloudflared`, domeningizga nomli tunnel ochib, uni `http://localhost:8790` ga yo'naltiring. Vaqtinchalik `cloudflared tunnel --url http://localhost:8790` manzili har safar o'zgaradi, shuning uchun faqat sinovga yaraydi.

## 4. Meta'ni ulash

`.env` to'lgach va manzil ishlagach:

```bash
launchctl kickstart -k gui/$(id -u)/com.rayban-voice.wa
./meta.sh
```

Skript webhook'ni ro'yxatdan o'tkazadi, xabar va qo'ng'iroq hodisalariga obuna bo'ladi va sinov raqamida qo'ng'iroqni yoqadi. Uchala qadam `{"success":true}` qaytarishi kerak.

## 5. Ruxsatlar (muhim)

Sukut bo'yicha Jarvis hech narsaga ruxsat so'ramaydi va faqat Claude Code sozlamalaringizda oldindan ruxsat berilgan amallarni bajaradi. Kengaytirishni o'zingiz `.env` dagi `CLAUDE_ARGS` orqali qilasiz:

```bash
# faqat internet qidiruvi
CLAUDE_ARGS=--allowedTools WebSearch WebFetch
# kompyuterda buyruq bajarish va fayl tahrirlash ham
CLAUDE_ARGS=--permission-mode acceptEdits --allowedTools WebSearch WebFetch Bash
```

O'zgartirgach: `launchctl kickstart -k gui/$(id -u)/com.rayban-voice.wa` (qo'ng'iroq uchun `.call` ham).

Qancha ko'p ruxsat bersangiz, WhatsApp akkauntingizga kirgan odam Mac'ingizda shuncha ko'p ish qila oladi. WhatsApp'da ikki bosqichli tasdiqlashni yoqing.

## 6. Ishlatish

| Nima deysiz | Nima bo'ladi |
|---|---|
| «Hey Meta, send a voice message to Jarvis on WhatsApp», keyin o'zbekcha gapirasiz | buyruq bajariladi, javob WhatsApp'ga keladi |
| «Hey Meta, send a photo to Jarvis on WhatsApp» | Claude rasmni ko'rib, nima ekanini aytadi |
| «Hey Meta, call Jarvis on WhatsApp» | jonli suhbat: gapirasiz, ~1 soniya jim tursangiz javob beradi |
| WhatsApp'da Jarvis'ga oddiy matn yoki ovozli xabar | xuddi shunday, ko'zoynaksiz |

«Hey Meta» buyrug'ining o'zi inglizcha aytiladi, xabar ichida o'zbekcha gapirasiz. Ovozli buyruqlar sizning mamlakatingizda yoqilganmi — ko'zoynakda o'zingiz tekshiring.

### Qo'ng'iroq ovozi (VoiceLab)

[voicelab.uz](https://voicelab.uz) → MCP and API → API keys → kalit yarating va faylga yozing:

```bash
pbpaste > vl/.vl_key && chmod 600 vl/.vl_key
```

`VL_MODEL` bo'sh bo'lsa tez model ishlaydi (~1,5 s). `VL_MODEL=lison-v2` chiroyliroq, lekin sekinroq (~5 s).

### iPhone Shortcut (ixtiyoriy)

Shortcut: **Record Audio** → **Get Contents of URL** (`POST`, `PUBLIC_URL/sc`, header `X-Key: <SC_KEY>`, Request Body: File = yozilgan audio) → **Show Result**. Nomi «Jarvis» bo'lsa, «Hey Siri, Jarvis» bilan chaqiriladi.

### Telegram bot (ixtiyoriy)

@BotFather'dan token oling, `.env` ga `BOT_TOKEN` va `OWNER_ID` (o'z Telegram ID'ingiz) yozing, `python3 bot.py` ni ishga tushiring. Tashqi manzil kerak emas.

## Fayllar

| Fayl | Vazifa |
|---|---|
| `wa.py` | WhatsApp webhook serveri: imzo tekshiruvi, ovoz/matn/rasm, Shortcut kirishi |
| `call.py` | WhatsApp qo'ng'irog'i: WebRTC, gap tugashini aniqlash, VoiceLab ovozi |
| `bot.py` | Telegram kirishi va umumiy qism (STT, Claude Code'ni chaqirish) |
| `stt.c`, `stt.sh` | TinyASR o'ramasi: istalgan audio fayl → o'zbekcha matn |
| `vl/vltts.py` | VoiceLab TTS yordamchisi |
| `install.sh`, `meta.sh` | o'rnatish va Meta'ni sozlash |

Sinovlar: `python3 wa.py test`, `.venv/bin/python call.py test <audio>`, `python3 bot.py test <audio>`.

## Xavfsizlik

- Webhook faqat Meta imzosi (`X-Hub-Signature-256`, App Secret bilan) to'g'ri bo'lgan so'rovni qabul qiladi.
- Jarvis faqat `WA_OWNER` raqamidan kelgan xabar va qo'ng'iroqqa javob beradi, boshqalar e'tiborsiz qoladi.
- Serverlar faqat `127.0.0.1` ga bog'lanadi, tashqariga faqat tunnel orqali chiqadi.
- `.env`, `vl/.vl_key`, loglar va kelgan rasmlar `.gitignore` da.

## Cheklovlar

- Qo'ng'iroq tajriba holatida: lokal sinovdan o'tgan, turli tarmoqlarda keng sinalmagan. Har javobdan oldin bir necha soniya pauza bo'ladi, Jarvis gapirayotganda uni bo'lib bo'lmaydi, shovqinli joyda gap tugashini noto'g'ri aniqlashi mumkin.
- Faqat o'zbekcha nutq taniladi. TinyASR matnni yangi alifboda chiqaradi (`ö`, `ğ`), Claude buni tushunadi.
- Ko'zoynak matnli javobni inglizcha ovoz bilan o'qiydi, o'zbekcha matn buzilib eshitilishi mumkin.
- Bitta buyruq ko'pi bilan 30 daqiqa ishlaydi. Ish tugamaguncha kelgan keyingi xabar navbatda kutadi.
- Meta sinov raqami ko'pi bilan 5 ta qabul qiluvchiga ruxsat beradi: bu shaxsiy foydalanish uchun, xizmat qilib sotish uchun emas. WhatsApp Business Platform shartlarini o'zingiz tekshiring.
- Faqat macOS (LaunchAgent, `sed -i ''`). Linux'ga ko'chirish mumkin, lekin skriptlar moslanmagan.

## Litsenziya

MIT. TinyASR va uning modellari Apache-2.0 (alohida yuklab olinadi).
