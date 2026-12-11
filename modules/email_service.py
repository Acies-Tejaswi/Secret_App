"""
Email sending, separated from the business logic.

Works with whatever mailbox IT creates — just fill in secrets, no code change:

  PROVIDER = "smtp"   -> any SMTP server (Microsoft 365, Google Workspace, Gmail,
                         Zoho, company relay...). Needs host/port/user/password.
  PROVIDER = "graph"  -> Microsoft 365 via Microsoft Graph API (OAuth app, what
                         most IT Security teams prefer when SMTP AUTH is disabled).
                         Tokens are short-lived and re-fetched automatically.

Configure in .streamlit/secrets.toml under [email] — see HANDOVER.md.
Old GMAIL_USER / GMAIL_PASS secrets still work as a fallback.
No credentials are hard-coded or logged.
"""
import base64
import os
import smtplib
import time
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, make_msgid

import requests

from modules.email_templates import (
    build_invite_email, build_reminder_email, build_confirmation_email, build_task_needed_email,
    get_common_html_template,  # noqa: F401  (kept for other modules)
)

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Small (9 KB) copy of the white logo for emails; falls back to the full-size file.
LOCAL_LOGO_FILENAME = os.path.join(_ROOT, "assets", "email_logo.png")
if not os.path.exists(LOCAL_LOGO_FILENAME):
    LOCAL_LOGO_FILENAME = os.path.join(_ROOT, "logo_aciesGlobal_2024_light.png")
OUTBOX_DIR = os.path.join(_ROOT, "outbox")

SMTP_PRESETS = {
    # handy defaults if only the provider name is known
    "office365": ("smtp.office365.com", 587, "starttls"),
    "outlook": ("smtp.office365.com", 587, "starttls"),
    "gmail": ("smtp.gmail.com", 587, "starttls"),
    "google": ("smtp.gmail.com", 587, "starttls"),
}


# ======================================================================= config
def load_email_config(secrets=None):
    """Reads [email] from secrets (falls back to legacy GMAIL_USER/GMAIL_PASS)."""
    if secrets is None:
        import streamlit as st
        secrets = st.secrets

    def _get(mapping, key, default=None):
        try:
            return mapping.get(key, default)
        except Exception:
            return default

    section = _get(secrets, "email") or {}
    cfg = {k.upper(): v for k, v in dict(section).items()}

    if not cfg and _get(secrets, "GMAIL_USER"):
        cfg = {"PROVIDER": "smtp", "SMTP_HOST": "smtp.gmail.com", "SMTP_PORT": 587,
               "SENDER": _get(secrets, "GMAIL_USER"), "SMTP_PASS": _get(secrets, "GMAIL_PASS")}

    if not cfg and _get(secrets, "DEMO_MODE"):
        cfg = {"PROVIDER": "outbox", "SENDER": "secretsanta@demo.local", "SEND_DELAY_SECONDS": 0}

    cfg["PROVIDER"] = str(cfg.get("PROVIDER", "smtp")).lower()
    preset = SMTP_PRESETS.get(str(cfg.get("SMTP_PRESET", "")).lower())
    if preset:
        cfg.setdefault("SMTP_HOST", preset[0])
        cfg.setdefault("SMTP_PORT", preset[1])
        cfg.setdefault("SMTP_SECURITY", preset[2])
    cfg.setdefault("SMTP_PORT", 587)
    cfg.setdefault("SMTP_SECURITY", "ssl" if int(cfg["SMTP_PORT"]) == 465 else "starttls")
    cfg.setdefault("SMTP_USER", cfg.get("SENDER"))
    cfg.setdefault("SENDER_NAME", "Secret Santa 🎅")
    cfg.setdefault("SEND_DELAY_SECONDS", 2.5)   # Microsoft 365 allows ~30 mails/minute
    return cfg


def missing_config(cfg):
    if cfg.get("PROVIDER") == "outbox":
        return []
    need = ["SENDER"]
    if cfg.get("PROVIDER") == "graph":
        need += ["TENANT_ID", "CLIENT_ID", "CLIENT_SECRET"]
    else:
        need += ["SMTP_HOST", "SMTP_PASS"]
    return [k for k in need if not cfg.get(k)]


def describe_config(cfg):
    """Safe, credential-free summary for the Admin screen."""
    if cfg.get("PROVIDER") == "graph":
        return f"Microsoft 365 (Graph API) · sending as {cfg.get('SENDER')}"
    if cfg.get("PROVIDER") == "outbox":
        return f"DEMO OUTBOX · emails are saved as files in the '{os.path.basename(OUTBOX_DIR)}' folder, not sent"
    return f"SMTP {cfg.get('SMTP_HOST')}:{cfg.get('SMTP_PORT')} · sending as {cfg.get('SENDER')}"


def _logo_bytes():
    try:
        with open(LOCAL_LOGO_FILENAME, "rb") as f:
            return f.read()
    except OSError:
        return None


# ======================================================================= senders
class SmtpMailer:
    def __init__(self, cfg):
        self.cfg = cfg
        self.server = None

    def connect(self):
        host, port = self.cfg["SMTP_HOST"], int(self.cfg["SMTP_PORT"])
        if self.cfg["SMTP_SECURITY"] == "ssl":
            self.server = smtplib.SMTP_SSL(host, port, timeout=30)
        else:
            self.server = smtplib.SMTP(host, port, timeout=30)
            self.server.ehlo()
            if self.cfg["SMTP_SECURITY"] == "starttls":
                self.server.starttls()
                self.server.ehlo()
        if self.cfg.get("SMTP_PASS"):
            self.server.login(self.cfg["SMTP_USER"], self.cfg["SMTP_PASS"])

    def close(self):
        try:
            if self.server:
                self.server.quit()
        except Exception:
            pass
        self.server = None

    def _build(self, to, subject, html, text):
        msg = MIMEMultipart("related")
        msg["From"] = formataddr((self.cfg["SENDER_NAME"], self.cfg["SENDER"]))
        msg["To"] = to
        msg["Subject"] = subject
        msg["Message-ID"] = make_msgid(domain=self.cfg["SENDER"].split("@")[-1])
        if self.cfg.get("REPLY_TO"):
            msg["Reply-To"] = self.cfg["REPLY_TO"]
        alt = MIMEMultipart("alternative")
        alt.attach(MIMEText(text, "plain", "utf-8"))
        alt.attach(MIMEText(html, "html", "utf-8"))
        msg.attach(alt)
        logo = _logo_bytes()
        if logo:
            img = MIMEImage(logo, name="logo.png")
            img.add_header("Content-ID", "<company_logo>")
            img.add_header("Content-Disposition", "inline", filename="logo.png")
            msg.attach(img)
        return msg

    def send(self, to, subject, html, text):
        msg = self._build(to, subject, html, text)
        if self.server is None:
            self.connect()
        try:
            self.server.sendmail(self.cfg["SENDER"], [to], msg.as_string())
        except (smtplib.SMTPServerDisconnected, ConnectionError, TimeoutError):
            # connection dropped mid-batch: reconnect once and retry this mail
            self.close()
            self.connect()
            self.server.sendmail(self.cfg["SENDER"], [to], msg.as_string())


class GraphMailer:
    TOKEN_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"
    SEND_URL = "https://graph.microsoft.com/v1.0/users/{sender}/sendMail"

    def __init__(self, cfg):
        self.cfg = cfg
        self.token = None
        self.token_expiry = 0

    def connect(self):
        self._token(force=True)

    def close(self):
        self.token = None

    def _token(self, force=False):
        if not force and self.token and time.time() < self.token_expiry - 60:
            return self.token
        r = requests.post(self.TOKEN_URL.format(tenant=self.cfg["TENANT_ID"]), data={
            "client_id": self.cfg["CLIENT_ID"],
            "client_secret": self.cfg["CLIENT_SECRET"],
            "scope": "https://graph.microsoft.com/.default",
            "grant_type": "client_credentials",
        }, timeout=30)
        if r.status_code != 200:
            raise RuntimeError(f"Microsoft login failed ({r.status_code}): {r.text[:200]}")
        data = r.json()
        self.token = data["access_token"]
        self.token_expiry = time.time() + int(data.get("expires_in", 3600))
        return self.token

    def send(self, to, subject, html, text):
        message = {
            "subject": subject,
            "body": {"contentType": "HTML", "content": html},
            "toRecipients": [{"emailAddress": {"address": to}}],
        }
        if self.cfg.get("REPLY_TO"):
            message["replyTo"] = [{"emailAddress": {"address": self.cfg["REPLY_TO"]}}]
        logo = _logo_bytes()
        if logo:
            message["attachments"] = [{
                "@odata.type": "#microsoft.graph.fileAttachment",
                "name": "logo.png", "contentType": "image/png",
                "contentBytes": base64.b64encode(logo).decode(),
                "contentId": "company_logo", "isInline": True,
            }]
        url = self.SEND_URL.format(sender=self.cfg["SENDER"])
        payload = {"message": message, "saveToSentItems": True}

        refresh = False
        status = None
        for _ in range(3):
            headers = {"Authorization": f"Bearer {self._token(force=refresh)}"}
            r = requests.post(url, json=payload, headers=headers, timeout=30)
            status = r.status_code
            if status == 202:
                return
            if status == 401:            # token expired early -> refresh and retry
                refresh = True
                continue
            if status == 429:            # throttled -> wait as Microsoft asks
                time.sleep(int(r.headers.get("Retry-After", 10)))
                refresh = False
                continue
            raise RuntimeError(f"Graph send failed ({status}): {r.text[:200]}")
        raise RuntimeError(f"Graph send failed after retries ({status})")


class OutboxMailer:
    """Demo/testing: saves each email as an .html file you can open in a browser."""

    def __init__(self, cfg):
        self.cfg = cfg

    def connect(self):
        os.makedirs(OUTBOX_DIR, exist_ok=True)

    def close(self):
        pass

    def send(self, to, subject, html, text):
        logo = _logo_bytes()
        if logo:
            html = html.replace("cid:company_logo", "data:image/png;base64," + base64.b64encode(logo).decode())
        safe_to = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in to)
        name = f"{time.strftime('%Y%m%d-%H%M%S')}_{int(time.time() * 1000) % 1000:03d}_{safe_to}.html"
        header = (f"<!-- To: {to} | Subject: {subject} -->\n"
                  f'<div style="font-family:monospace;background:#fffbe6;padding:8px;border-bottom:1px solid #ccc">'
                  f"<b>To:</b> {to}<br><b>Subject:</b> {subject}</div>\n")
        with open(os.path.join(OUTBOX_DIR, name), "w", encoding="utf-8") as f:
            f.write(header + html)


def list_outbox(limit=50):
    """Newest first: [(filename, to, subject, path)]"""
    if not os.path.isdir(OUTBOX_DIR):
        return []
    out = []
    for fn in sorted(os.listdir(OUTBOX_DIR), reverse=True)[:limit]:
        path = os.path.join(OUTBOX_DIR, fn)
        with open(path, encoding="utf-8") as f:
            first = f.readline()
        to = first.split("To:")[1].split("|")[0].strip() if "To:" in first else ""
        subject = first.split("Subject:")[1].split("-->")[0].strip() if "Subject:" in first else ""
        out.append((fn, to, subject, path))
    return out


def explain_login_error(e, cfg):
    """Plain-English hint for the most common sending problems."""
    msg = str(e)
    if isinstance(e, smtplib.SMTPAuthenticationError) or "535" in msg or "Username and Password not accepted" in msg:
        if "gmail" in str(cfg.get("SMTP_HOST", "")):
            return ("👉 Google rejected the login. Use a 16-character **App Password**, not the normal password "
                    "(myaccount.google.com → Security → 2-Step Verification → App passwords). If 'App passwords' "
                    "is missing, the company's Google admin (IT) has turned it off.")
        return "👉 The mail server rejected the username/password. Check SENDER and SMTP_PASS."
    if "Application-specific password required" in msg or "534" in msg:
        return "👉 Google needs an App Password for this account (2-Step Verification must be on)."
    if isinstance(e, (TimeoutError, ConnectionError, OSError)):
        return ("👉 Couldn't reach the mail server. The office network may block outgoing mail on port 587. "
                "Try from another network (e.g. a phone hotspot) or ask IT.")
    return "👉 See the error above, or send it to whoever is helping with the setup."


def get_mailer(cfg):
    if cfg.get("PROVIDER") == "outbox":
        return OutboxMailer(cfg)
    return GraphMailer(cfg) if cfg.get("PROVIDER") == "graph" else SmtpMailer(cfg)


# ======================================================================= bulk
def make_link(base_url, token):
    return f"{base_url.split('?')[0].rstrip('/')}/?token={token}"


def send_bulk(users, kind, base_url, cfg=None, on_progress=None, on_sent=None, sleep=time.sleep):
    """
    Sends one email per user. Never stops on a single failure.
    kind: 'invite' | 'reminder'
    on_progress(i, total, email) – for a progress bar
    on_sent(user)                – e.g. mark invite_sent_at in the DB
    Returns (success_count, fail_count, logs, failed_users)
    """
    cfg = cfg or load_email_config()
    missing = missing_config(cfg)
    if missing:
        return 0, len(users), [f"Email not configured. Missing secrets: {missing}"], list(users)

    builder = {"invite": build_invite_email, "reminder": build_reminder_email, "task_needed": build_task_needed_email}[kind]
    mailer = get_mailer(cfg)
    try:
        mailer.connect()
    except Exception as e:
        return 0, len(users), [f"Login failed: {e}", explain_login_error(e, cfg)], list(users)

    success, logs, failed = 0, [], []
    total = len(users)
    try:
        for i, user in enumerate(users, start=1):
            to = (user.get('email') or '').strip()
            if on_progress:
                on_progress(i, total, to)
            try:
                if not to or not user.get('secret_token'):
                    raise ValueError("missing email or token")
                subject, html, text = builder(user, make_link(base_url, user['secret_token']))
                mailer.send(to, subject, html, text)
                success += 1
                if on_sent:
                    try:
                        on_sent(user)
                    except Exception as e:
                        logs.append(f"Sent to {to}, but could not record it: {e}")
            except Exception as e:
                failed.append(user)
                logs.append(f"❌ {to or user.get('name')}: {e}")
            if i < total:
                sleep(float(cfg.get("SEND_DELAY_SECONDS", 2.5)))
    finally:
        mailer.close()
    return success, len(failed), logs, failed


def send_test_email(to, kind, base_url, cfg=None):
    """Sends a sample email to the Admin so they can check how it looks."""
    sample = {'name': 'Test Santa', 'email': to, 'secret_token': 'TEST-LINK-DO-NOT-USE'}
    s, f, logs, _ = send_bulk([sample], kind, base_url, cfg=cfg)
    return s == 1, logs


# --- Backwards-compatible wrappers (old signatures) ---
def send_game_links(data, sender_email=None, sender_pass=None, base_url="", **kw):
    s, f, logs, _ = send_bulk(data, "invite", base_url, **kw)
    return s, f, logs


def send_clue_reminders(data, sender_email=None, sender_pass=None, base_url="", **kw):
    s, f, logs, _ = send_bulk(data, "reminder", base_url, **kw)
    return s, f, logs


def send_confirmation_email(user_email, user_name, match_name, match_wishlist,
                            sender_email=None, sender_password=None, cfg=None):
    try:
        cfg = cfg or load_email_config()
        subject, html, text = build_confirmation_email(user_name, match_name, match_wishlist)
        m = get_mailer(cfg)
        m.connect()
        m.send(user_email, subject, html, text)
        m.close()
    except Exception as e:
        print(f"Failed to send confirmation: {e}")


def preview_html(kind, name="Preview Santa", base_url="https://example.com"):
    """HTML for the Admin preview: the cid: logo is swapped for an embedded image."""
    builder = {"invite": build_invite_email, "reminder": build_reminder_email, "task_needed": build_task_needed_email}[kind]
    _, html, _ = builder({'name': name, 'secret_token': 'PREVIEW'}, make_link(base_url, 'PREVIEW'))
    logo = _logo_bytes()
    if logo:
        html = html.replace("cid:company_logo", "data:image/png;base64," + base64.b64encode(logo).decode())
    return html


def notify_santa_task_needed(santa, base_url, cfg=None):
    """One email to a Santa whose Child ran out of guesses. Never raises."""
    try:
        s, f, logs, _ = send_bulk([santa], "task_needed", base_url, cfg=cfg, sleep=lambda _: None)
        return s == 1
    except Exception:
        return False
