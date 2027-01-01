#!/bin/bash
# Configures the Meta side with the keys from .env: webhook, message+call subscription, enabling calls.
set -euo pipefail
cd "$(dirname "$0")"
v() { grep "^$1=" .env | head -1 | cut -d= -f2-; }
for k in WA_APP_ID WA_APP_SECRET WA_TOKEN WA_PHONE_ID WA_WABA_ID WA_VERIFY PUBLIC_URL; do
  [ -n "$(v $k)" ] || { echo "$k is empty in .env"; exit 1; }
done
G="https://graph.facebook.com/$(v WA_GRAPH_VERSION)"
echo "1) Webhook (Meta now sends a verification request to $(v PUBLIC_URL): wa.py must be running)"
curl -sS -X POST "$G/$(v WA_APP_ID)/subscriptions" --form-string "object=whatsapp_business_account" \
  --form-string "callback_url=$(v PUBLIC_URL)/" --form-string "verify_token=$(v WA_VERIFY)" \
  --form-string "fields=messages,calls" --form-string "access_token=$(v WA_APP_ID)|$(v WA_APP_SECRET)"; echo
echo "2) Subscribing the app to the WhatsApp account"
curl -sS -X POST "$G/$(v WA_WABA_ID)/subscribed_apps" -H "Authorization: Bearer $(v WA_TOKEN)"; echo
echo "3) Enabling calls"
curl -sS -X POST "$G/$(v WA_PHONE_ID)/settings" -H "Authorization: Bearer $(v WA_TOKEN)" -H "Content-Type: application/json" \
  -d '{"calling":{"status":"ENABLED","call_icon_visibility":"DEFAULT"}}'; echo
