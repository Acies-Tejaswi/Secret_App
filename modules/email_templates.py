"""
Email templates — Acies Global brand style.

Brand colours:  Yellow #ffd966 · Grey #252525 · Dot Red #980000 · White
Brand motifs:   yellow/grey bar along the top, bold serif headings that end in
                a red full stop, rounded pill and circle shapes.

Built "email-safe" so it renders the same in Gmail (incl. dark mode),
Outlook and phone mail apps:
  * table layout + INLINE styles (many clients drop <style> blocks)
  * SOLID colours only (no gradients)
  * a plain-text version for spam filters and text-only clients

The logo is the white version, attached inline as cid:company_logo, so it
sits on the brand grey header.
"""
from html import escape

# --- Acies Global palette ---
YELLOW = "#ffd966"
GREY = "#252525"
RED = "#980000"
WHITE = "#ffffff"
PAGE = "#f3f3f1"        # soft neutral page behind the card
TEXT = "#252525"
MUTED = "#6b6b6b"
LINE = "#e8e8e6"
SERIF = "Georgia, 'Times New Roman', Times, serif"
SANS = "Helvetica, Arial, sans-serif"


def _dot_heading(text, size=30):
    """Bold serif heading with the Acies red full stop."""
    return (f'<span style="font-family:{SERIF};font-weight:bold;font-size:{size}px;line-height:{size + 8}px;'
            f'color:{TEXT};">{text}<span style="color:{RED};">.</span></span>')


def _brand_bar(height=8):
    """Yellow bar with a grey end segment, like the brand slides."""
    return f"""
        <tr><td style="padding:0;font-size:0;line-height:0;">
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
            <tr>
              <td width="80%" height="{height}" bgcolor="{YELLOW}" style="background-color:{YELLOW};font-size:0;line-height:0;">&nbsp;</td>
              <td width="20%" height="{height}" bgcolor="{GREY}" style="background-color:{GREY};font-size:0;line-height:0;">&nbsp;</td>
            </tr>
          </table>
        </td></tr>"""


def _steps_html(steps):
    rows = ""
    for i, (title, desc) in enumerate(steps, start=1):
        border = f"border-top:1px solid {LINE};" if i > 1 else ""
        rows += f"""
        <tr>
          <td width="52" valign="top" style="{border}padding:18px 0;">
            <table role="presentation" cellpadding="0" cellspacing="0" border="0">
              <tr><td width="34" height="34" align="center" valign="middle" bgcolor="{YELLOW}"
                      style="width:34px;height:34px;background-color:{YELLOW};border-radius:17px;
                             font-family:{SERIF};font-weight:bold;font-size:16px;color:{GREY};">{i}</td></tr>
            </table>
          </td>
          <td valign="top" style="{border}padding:18px 0;font-family:{SANS};">
            <div style="font-family:{SERIF};font-weight:bold;font-size:17px;line-height:24px;color:{TEXT};">{title}</div>
            <div style="font-size:14px;line-height:22px;color:{MUTED};padding-top:3px;">{desc}</div>
          </td>
        </tr>"""
    return f"""
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">{rows}
    </table>"""


def get_common_html_template(name, body_content, cta_text=None, cta_link=None,
                             header_title="Secret Santa", eyebrow="YOUR SECRET MISSION BEGINS",
                             preheader="", greeting="Dear {name},"):
    """Shared brand layout. body_content must already be safe HTML."""
    safe_name = escape(str(name or "there"))
    greeting_html = escape(greeting).replace("{name}", safe_name)

    button_html = ""
    if cta_text and cta_link:
        link = escape(cta_link, quote=True)
        button_html = f"""
        <tr><td align="center" style="padding:32px 36px 10px 36px;">
          <table role="presentation" cellpadding="0" cellspacing="0" border="0">
            <tr><td align="center" bgcolor="{YELLOW}" style="background-color:{YELLOW};border-radius:26px;">
              <a href="{link}" target="_blank"
                 style="display:inline-block;padding:15px 34px;font-family:{SANS};font-size:15px;
                        font-weight:bold;color:{GREY};text-decoration:none;border-radius:26px;">{cta_text} &rarr;</a>
            </td></tr>
          </table>
        </td></tr>
        <tr><td align="center" style="padding:10px 36px 0 36px;font-family:{SANS};font-size:12px;
                                      line-height:18px;color:{MUTED};">
          If the button doesn't work, open this link:<br>
          <a href="{link}" style="color:{GREY};word-break:break-all;">{escape(cta_link)}</a>
        </td></tr>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="color-scheme" content="light dark">
  <meta name="supported-color-schemes" content="light dark">
  <title>Secret Santa</title>
</head>
<body style="margin:0;padding:0;background-color:{PAGE};">
  <div style="display:none;max-height:0;overflow:hidden;opacity:0;color:{PAGE};">{escape(preheader)}</div>

  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
         bgcolor="{PAGE}" style="background-color:{PAGE};">
    <tr><td align="center" style="padding:24px 8px;">

      <table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0"
             bgcolor="{WHITE}" style="width:100%;max-width:600px;background-color:{WHITE};">

        {_brand_bar()}

        <!-- HEADER (brand grey, white logo) -->
        <tr><td bgcolor="{GREY}" style="background-color:{GREY};padding:26px 32px;">
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
            <tr>
              <td valign="middle" style="font-family:{SANS};font-size:11px;line-height:18px;
                                         letter-spacing:3px;color:{YELLOW};font-weight:bold;">
                {eyebrow}
              </td>
              <td width="72" align="right" valign="middle">
                <img src="cid:company_logo" alt="Acies Global" width="64"
                     style="display:block;width:64px;height:auto;border:0;">
              </td>
            </tr>
          </table>
        </td></tr>

        <!-- TITLE + GREETING -->
        <tr><td style="padding:38px 36px 0 36px;">{_dot_heading(header_title, 34)}</td></tr>
        <tr><td style="padding:14px 36px 0 36px;">
          <table role="presentation" cellpadding="0" cellspacing="0" border="0">
            <tr><td width="56" height="6" bgcolor="{YELLOW}"
                    style="background-color:{YELLOW};border-radius:3px;font-size:0;line-height:0;">&nbsp;</td></tr>
          </table>
        </td></tr>
        <tr><td style="padding:24px 36px 0 36px;font-family:{SERIF};font-size:20px;line-height:28px;color:{TEXT};">
          {greeting_html}
        </td></tr>

        <!-- BODY -->
        <tr><td style="padding:12px 36px 0 36px;font-family:{SANS};font-size:15px;line-height:25px;color:{TEXT};">
          {body_content}
        </td></tr>

        {button_html}

        <!-- NOTE -->
        <tr><td style="padding:30px 36px 0 36px;">
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
            <tr><td style="border-left:3px solid {RED};padding:4px 0 4px 14px;font-family:{SANS};
                           font-size:13px;line-height:20px;color:{MUTED};">
              This link is your personal key, so please keep it to yourself.
              The magic is in the mystery.
            </td></tr>
          </table>
        </td></tr>

        <!-- FOOTER -->
        <tr><td style="padding:34px 36px 26px 36px;font-family:{SANS};font-size:12px;line-height:19px;color:{MUTED};">
          With warm wishes,<br>
          <strong style="color:{TEXT};">The Secret Santa Team</strong> · Acies Global
        </td></tr>

        {_brand_bar(6)}
      </table>

    </td></tr>
  </table>
</body>
</html>"""


# ---------------------------------------------------------------- email types
def build_invite_email(user, link):
    """The 'game has started' email. Returns (subject, html, text)."""
    name = user.get('name', '')
    subject = "🤶 Your Secret Mission Begins!"
    steps = _steps_html([
        ("Share a wishlist <span style=\"font-weight:normal;font-style:italic;color:#6b6b6b;\">(optional)</span>",
         "Santa may grant it, or surprise you with something entirely unexpected."),
        ("Write three clues about yourself",
         "Your Child will use them to work out who their Santa is."),
        ("Find your own Santa",
         "You have three guesses. Run out, and the dare your Santa chose is yours to perform."),
    ])
    body = f"""
      <p style="margin:0 0 8px 0;">
        The most wonderful time of the year has arrived, and our Secret Santa has officially begun.
        Somewhere in the office, someone is already planning a surprise for you, and you have
        a Child of your own to delight.
      </p>
      {steps}"""
    html = get_common_html_template(name, body, "Enter Secret Santa Portal", link,
                                    header_title="Secret Santa",
                                    eyebrow="YOUR SECRET MISSION BEGINS",
                                    preheader="Your Secret Santa mission is ready.")
    text = (
        f"Dear {name},\n\n"
        "The most wonderful time of the year has arrived, and our Secret Santa has officially begun.\n\n"
        "1. Share a wishlist (optional) - Santa may grant it, or surprise you.\n"
        "2. Write three clues about yourself for your Child.\n"
        "3. Find your own Santa - you have three guesses.\n\n"
        f"Enter the Secret Santa portal: {link}\n\n"
        "This link is your personal key - please keep it to yourself.\n\n"
        "With warm wishes,\nThe Secret Santa Team, Acies Global"
    )
    return subject, html, text


def build_reminder_email(user, link):
    """The 'Lazy Santa' nudge for people who haven't submitted clues (last year's copy, brand style)."""
    name = escape(str(user.get('name', '')))
    subject = "⚠️ Action Required: Your Secret Identity is at Risk!"
    body = f"""
      <p style="margin:0 0 18px 0;">😴 We know you're too busy to wake up from your bed...</p>

      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
        <tr><td align="center" bgcolor="{GREY}" style="background-color:{GREY};border-radius:30px;padding:16px 20px;
                                         font-family:{SERIF};font-weight:bold;font-size:24px;line-height:30px;color:{YELLOW};">
          ⏰ Please wake up<span style="color:{WHITE};">!</span> ⏰
        </td></tr>
      </table>

      <p style="margin:20px 0 14px 0;">
        You need to fill in your clues! If you hit snooze one more time, the system might
        accidentally whisper:
      </p>

      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
        <tr><td bgcolor="#fff7dc" style="background-color:#fff7dc;border-left:4px solid {RED};border-radius:0 12px 12px 0;
                                         padding:18px 22px;font-family:{SERIF};font-style:italic;font-size:18px;
                                         line-height:27px;color:{GREY};">
          "The Lazy Santa is actually {name}!"
        </td></tr>
      </table>

      <p style="margin:20px 0 0 0;">Don't let that happen. Click the button below!</p>"""
    html = get_common_html_template(user.get('name', ''), body, "Submit Clues Immediately", link,
                                    header_title="Wake up, Santa",
                                    eyebrow="LAZY SANTA ALERT",
                                    greeting="Dear Lazy Santa {name},",
                                    preheader="Your clues are missing. Your secret identity is at risk!")
    text = (
        f"Dear Lazy Santa {user.get('name', '')},\n\n"
        "We know you're too busy to wake up from your bed... PLEASE WAKE UP!\n\n"
        "You need to fill in your clues! If you hit snooze one more time, the system might "
        f"accidentally whisper: \"The Lazy Santa is actually {user.get('name', '')}!\"\n\n"
        f"Don't let that happen. Submit your clues now: {link}\n\n"
        "The Secret Santa Team, Acies Global"
    )
    return subject, html, text


def build_confirmation_email(user_name, match_name, match_wishlist):
    subject = "✅ Proof received, you're safe"
    body = f"""
      <p style="margin:0 0 14px 0;">We've received your proof. You are officially safe.</p>
      <p style="margin:0;color:{MUTED};">Your Child was</p>
      <p style="font-family:{SERIF};font-weight:bold;font-size:24px;color:{TEXT};margin:6px 0;">
        {escape(str(match_name))}<span style="color:{RED};">.</span></p>
      <p style="margin:0;color:{MUTED};font-style:italic;">"{escape(str(match_wishlist or 'Surprise me!'))}"</p>"""
    html = get_common_html_template(user_name, body, header_title="Mission complete", eyebrow="SECRET SANTA")
    text = f"Dear {user_name}, we've received your proof. You are safe! Your Child was {match_name}."
    return subject, html, text


def build_task_needed_email(user, link):
    """To a SANTA: their Child used all guesses, please assign a task."""
    subject = "🚨 Your Secret Child needs a task!"
    body = f"""
      <p style="margin:0 0 16px 0;">
        Your Child used all three guesses and still couldn't work out it's you. Well hidden!
      </p>
      <p style="margin:0 0 16px 0;">
        Now it's your turn: pick a funny task for them from our list, or write your own.
        As soon as you send it, they can reveal who their Santa is.
      </p>"""
    html = get_common_html_template(user.get('name', ''), body, "Choose Their Task", link,
                                    header_title="Your Child needs a task",
                                    eyebrow="SECRET SANTA",
                                    preheader="Your Child couldn't guess you. Pick their task!")
    text = (f"Dear {user.get('name', '')},\n\nYour Child used all three guesses without finding you. "
            f"Pick a funny task for them here: {link}\n\nThe Secret Santa Team")
    return subject, html, text
