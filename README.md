# Avengers: Doomsday booking watcher

A FastAPI service that checks District every 60 seconds. When one of these theatres
lists Avengers: Doomsday shows, it sends one email and one WhatsApp message for that theatre:

| Theatre | District page checked |
|---|---|
| GK Cinemas, Porur | Chennai |
| Rakki EPIQ, Kilambakkam | Chennai |
| V Celluloids V EPIQ, Sullurpeta | Sullurpeta (and Chennai) |
| PVR PXL, XB Mall Velachery | Chennai |

Alerts go to **sathyamv164@gmail.com** and WhatsApp **+91 99447 37164**.

## 1. Get the two keys (about 5 minutes)

**Gmail App Password** (for sending email)
1. Turn on 2-Step Verification at https://myaccount.google.com/security
2. Open https://myaccount.google.com/apppasswords, create one named `doomsday`, and copy the 16-character code.

**CallMeBot key** (free WhatsApp alerts to your own number)
1. Go to https://www.callmebot.com/blog/free-api-whatsapp-messages/ and add the
   CallMeBot number shown there to your phone contacts.
2. From 9944737164, send it the WhatsApp message: `I allow callmebot to send me messages`
3. It replies with your `apikey`.

(Optional: to use Twilio instead, set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` and `TWILIO_WHATSAPP_FROM`.)

## 2. Push to GitHub

```bash
cd doomsday-watcher
git init && git add . && git commit -m "Doomsday booking watcher"
gh repo create doomsday-watcher --private --source . --push
```

## 3. Deploy on Render (free)

1. Go to https://dashboard.render.com, choose **New → Blueprint**, and pick this repo. Render reads `render.yaml`.
2. When it asks, enter `GMAIL_USER`, `GMAIL_APP_PASSWORD` and `CALLMEBOT_APIKEY`.
3. After the deploy finishes, copy the URL (for example `https://doomsday-watcher.onrender.com`).
4. In GitHub, go to **Settings → Secrets → Actions → New secret**, name it `APP_URL`, and paste the URL.
   This lets `keepalive.yml` ping the app every 10 minutes so Render's free plan doesn't put it to sleep.

## 4. Test it

```bash
curl https://YOUR-APP.onrender.com/status
curl -X POST -H "x-token: <ADMIN_TOKEN from Render env>" https://YOUR-APP.onrender.com/test-notify
```
`/test-notify` should send you a test email and a test WhatsApp message.
`/status` shows each theatre's state and the last fetch errors.
If the errors include `HTTP 403`, District is blocking the server's IP; in that case, run it on your PC instead (below).

## Run on your Windows PC instead

```powershell
python -m venv .venv; .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env   # fill in the keys
# load .env and start:
Get-Content .env | % { if ($_ -match '^([^#=]+)=(.*)$') { [Environment]::SetEnvironmentVariable($matches[1], $matches[2]) } }
uvicorn app.main:app --port 8000
```
Then open http://localhost:8000/status

## Endpoints
- `GET /` health check
- `GET /status` per-theatre state
- `POST /check` runs a check now (header `x-token`)
- `POST /test-notify` sends test alerts
- `POST /reset` clears the "already alerted" list

## Tuning
- Theatre names and matching rules live in `app/theatres.json`. Each line must contain every word in
  `include_all`, at least one word in `include_any`, and none of the words in `exclude`.
- `POLL_SECONDS` sets the check interval. Don't go much below 30, or District may rate-limit you.
- `EXTRA_DATES` adds extra show dates to check (sent as `?fromdate=`).
