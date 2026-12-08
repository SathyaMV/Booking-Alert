"""Email (Gmail SMTP) and WhatsApp (CallMeBot or Twilio) notifications."""
from __future__ import annotations

import asyncio
import os
import smtplib
from email.message import EmailMessage

import httpx

EMAIL_TO = os.getenv("EMAIL_TO", "sathyamv164@gmail.com")
WHATSAPP_TO = os.getenv("WHATSAPP_TO", "+919944737164")


def _send_email_sync(subject: str, body: str) -> None:
    user = os.environ["GMAIL_USER"]               # e.g. sathyamv164@gmail.com
    password = os.environ["GMAIL_APP_PASSWORD"]   # 16-char Google App Password
    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = EMAIL_TO
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as s:
        s.login(user, password)
        s.send_message(msg)


async def send_email(subject: str, body: str) -> str:
    if not os.getenv("GMAIL_APP_PASSWORD"):
        return "email skipped: GMAIL_APP_PASSWORD not set"
    await asyncio.to_thread(_send_email_sync, subject, body)
    return f"email sent to {EMAIL_TO}"


async def send_whatsapp(client: httpx.AsyncClient, text: str) -> str:
    # Option A: Twilio (paid / sandbox), used if its env vars are set
    sid, token, from_ = (os.getenv(k) for k in
                         ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_WHATSAPP_FROM"))
    if sid and token and from_:
        r = await client.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
            auth=(sid, token),
            data={"From": f"whatsapp:{from_}", "To": f"whatsapp:{WHATSAPP_TO}", "Body": text},
            timeout=20,
        )
        r.raise_for_status()
        return f"whatsapp (twilio) sent to {WHATSAPP_TO}"

    # Option B: CallMeBot (free, personal use)
    apikey = os.getenv("CALLMEBOT_APIKEY")
    if apikey:
        r = await client.get(
            "https://api.callmebot.com/whatsapp.php",
            params={"phone": WHATSAPP_TO, "text": text, "apikey": apikey},
            timeout=20,
        )
        r.raise_for_status()
        return f"whatsapp (callmebot) sent to {WHATSAPP_TO}"

    return "whatsapp skipped: set CALLMEBOT_APIKEY or TWILIO_* vars"


async def notify_all(client: httpx.AsyncClient, subject: str, body: str) -> list[str]:
    out = []
    for coro in (send_email(subject, body), send_whatsapp(client, f"{subject}\n\n{body}")):
        try:
            out.append(await coro)
        except Exception as e:  # never let one channel block the other
            out.append(f"error: {type(e).__name__}: {e}")
    return out
