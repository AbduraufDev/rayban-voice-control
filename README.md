# Ray-Ban Voice Control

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
