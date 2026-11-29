"""Értesítési csatornák: e-mail (SMTP) és opcionálisan Telegram."""
from __future__ import annotations

import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

import requests

from .models import Release

log = logging.getLogger(__name__)


def send_email(subject: str, html: str, text: str) -> bool:
    host = os.environ.get("SMTP_HOST")
    to = os.environ.get("MAIL_TO")
    if not host or not to:
        log.info("E-mail kihagyva (SMTP_HOST / MAIL_TO nincs beállítva).")
        return False
    port = int(os.environ.get("SMTP_PORT", "465"))
    user = os.environ.get("SMTP_USER")
    password = os.environ.get("SMTP_PASSWORD")
    sender = os.environ.get("MAIL_FROM") or user or to

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = to
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")

    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=ctx, timeout=60) as s:
            if user:
                s.login(user, password or "")
            s.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=60) as s:
            s.starttls(context=ctx)
            if user:
                s.login(user, password or "")
            s.send_message(msg)
    log.info("E-mail elküldve: %s", to)
    return True


def send_telegram(items: list[Release], lead: str, subject: str) -> bool:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return False
    api = f"https://api.telegram.org/bot{token}"
    first = lead.split("\n\n")[0]
    requests.post(f"{api}/sendMessage", json={"chat_id": chat, "text": f"{subject}\n\n{first}"[:4000]},
                  timeout=30).raise_for_status()
    for r in items[:5]:
        prov = ", ".join(sorted({p for v in r.providers.values() for p in v})[:3]) or "–"
        caption = (f"{r.title} ({r.year or '?'})\n{r.release_label} · {r.release_date}\n"
                   f"{r.score}/10 · {r.verdict}\nHol: {prov}\n{r.tmdb_url}")
        if r.poster_url:
            requests.post(f"{api}/sendPhoto", json={"chat_id": chat, "photo": r.poster_url, "caption": caption[:1024]},
                          timeout=30).raise_for_status()
        else:
            requests.post(f"{api}/sendMessage", json={"chat_id": chat, "text": caption}, timeout=30).raise_for_status()
    log.info("Telegram üzenet elküldve.")
    return True
