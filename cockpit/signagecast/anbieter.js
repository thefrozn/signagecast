// SignageCast – zentrale Liste der Adressen fremder Anbieter (seit 0.88, UI-Regel Punkt 20 „Fremde Schlüssel“).
// Jedes Feld für einen fremden Schlüssel verlinkt genau die Stelle beim Anbieter, wo man ihn anlegt bzw. die nötige
// Schnittstelle aktiviert – keine Startseite, nur dauerhafte, offizielle Adressen des Anbieters, und nur von hier.
// tests/test_anbieter.py prüft: Die Verwaltung verlinkt keinen Anbieter an dieser Liste vorbei.
"use strict";
const ANBIETER = {
  // YouTube Data API v3 (Live-Videos › Automatik)
  youtube_api: "https://console.cloud.google.com/apis/library/youtube.googleapis.com",
  google_schluessel: "https://console.cloud.google.com/apis/credentials",
  // Places API (New) für Google-Bewertungen (Datenquellen › Google, seit 0.89) – Schlüssel wie oben unter google_schluessel
  places_api: "https://console.cloud.google.com/apis/library/places.googleapis.com",
  google_preise: "https://developers.google.com/maps/billing-and-pricing/pricing",
  // Telegram-Bot (Einstellungen › Benachrichtigungen)
  telegram_botfather: "https://t.me/BotFather",
  telegram_anleitung: "https://core.telegram.org/bots/tutorial",
  // Tailscale-OAuth-Client und Headscale-API-Schlüssel (Einstellungen › Fernstandorte)
  tailscale_oauth: "https://login.tailscale.com/admin/settings/oauth",
  tailscale_acl: "https://login.tailscale.com/admin/acls/file",
  tailscale_anleitung: "https://tailscale.com/kb/1215/oauth-clients",
  headscale_apikey: "https://headscale.net/stable/ref/remote-cli/",
};
// Link mit einem Satz Anleitung: anbieterLink("youtube_api", "Text") -> HTML
function anbieterLink(kennung, text) {
  return `<a href="${ANBIETER[kennung]}" target="_blank" rel="noopener noreferrer" class="anbieter-link">${esc(text)} ↗</a>`;
}
