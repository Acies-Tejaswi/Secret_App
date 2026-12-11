# Secret Santa – Changes & Deployment Notes

**To run it locally first, see `RUN_LOCALLY.md` (demo mode needs no accounts).**

## ⚠️ Do this first (5 minutes)
1. **Supabase → SQL Editor** → paste and run `migrations/001_guess_attempts_and_optional_wishlist.sql`.
   It only adds columns and indexes and doesn't delete anything. If the unique-email line fails, you
   have duplicate emails; the file includes the query to find them.
2. Deploy the code.
3. Optional new secrets in `.streamlit/secrets.toml` (they all have defaults):
   ```toml
   MAX_GUESSES = 3                 # guesses per person
   REVEAL_DATE = "Dec 19th"        # shown in Game Rules
   APP_URL     = "https://your-app.streamlit.app/"   # default for email links
   ```

## 1. Assignment logic: shuffle, then round robin (`modules/pairing_logic.py`)
- Each location is **shuffled with a secure random generator** (`secrets.SystemRandom`), then linked in
  **one circle**: p0→p1→…→pN→p0.
- Every result is checked **before** it's shown or saved: nobody gets themselves, everyone gives exactly
  once and receives exactly once, nobody is left out, and Santa and Child are in the same location.
- The CSV is validated. The upload is rejected for missing columns, blank cells (with row numbers),
  invalid emails, duplicate emails or IDs, or a location with only 1 person. Locations like
  `" bangalore"` and `"Bangalore"` count as the same.
- In late-batch mode, anyone who is already in the game is rejected.
- **Upload accepts the HR Excel (.xlsx) directly.** Headers like `#`, `First Name`, `Email ID`, `Location`
  are recognised automatically (CSV with `empid, empname, empmail, location` still works). The first sheet is read.

## 2. Guess bug: refreshing gave unlimited guesses (`modules/game_logic.py`, `views/phase3_game.py`)
- The guess count is now stored in the **database** (`guess_attempts`, `guess_history`, `last_guess_at`),
  not in the browser session. Refreshing, opening a new tab or switching device shows the same count.
- **3 guesses.** Clue 1 is shown first, and each wrong guess unlocks the next clue. Names you've already
  guessed are removed from the dropdown. Using all 3 guesses leads to the penalty task; a correct guess
  leads to the victory task.
- **Optimistic lock:** a guess is saved only if the DB still holds the count the page read, so double
  clicks or two tabs can't sneak in an extra guess.
- The guess is checked by **email**, not by name, so two people with the same name don't break it.
- To show all 3 clues from the start, set `PROGRESSIVE_CLUES = False` in `game_logic.py`.
- Admin can **reset one person's guesses** (Admin page → Guessing Game Monitor) for genuine mistakes.

## 3. Critical bugs fixed
| Bug | Fix |
|---|---|
| Admin "Save to DB" and "Send Game Links" never appeared (the code sat under the Grand Reveal button, after `st.rerun()`) | Moved them out; they now work |
| `init_game_db` wiped the DB and inserted nothing | Wipes, then inserts; **restores the backup** if the insert fails |
| The "Are you sure?" checkbox under the button could never be ticked in time | Replaced with "type RESET to confirm" |
| The reveal named the child's **child** as their Santa and showed the wrong clues and dare | Now uses the Santa's row |
| After finishing, the Mystery tab showed the player's *own* dare/bonus | Now shows the Santa's |
| The reveal always said "No proof found" | Recognises Google Form submissions |
| Reveal audio and email logo only worked from one folder | Paths are now relative to the code files |
| Admin metrics were visible before entering the password | Shown only after login |

## 4. Items from the summary doc
**Done in this round**
- Optional wishlist with a **Skip** button and the agreed disclaimer. It can be edited later from My Mission,
  and the Santa sees "they want to be surprised".
- No gift budget limit (removed from the app and emails).
- Shuffled round-robin assignment with validation and duplicate checks.
- Preview → explicit finalize. A new event needs "RESET" typed; late batches can't duplicate people.
- One guess flow, stored in the DB and validated on the server, with Admin reset.
- Location filter (All / Bangalore / Chennai) on the Admin dashboard, plus a guess monitor table.

**Not done (needs more time or decisions)**
- Task library in the database, Supabase Storage uploads, Admin review of evidence (proof still goes
  through the Google Form).
- Proper Admin/User accounts and Supabase RLS (still token links plus one admin password).
- Phase 2 photo/video showcase.
- Company email account: **the code is ready**; only the secrets from IT are missing (see section 6).

**Open questions from the doc**: the exact Friday date, who assigns tasks (Santa or system), and how long the email credentials stay valid.

## 5. Tests
```bash
pip install pytest
python -m pytest tests -q        # 33 tests; uses an in-memory fake DB, sends no emails
```
They cover pairing for 2–250 people (odd and even counts, single circle, randomness, duplicates and
blanks); guessing with **a page refresh between each guess**, a stale double submit and a correct guess
on the 2nd try; skipping the wishlist; the reveal naming the right Santa; and the admin new-event save.

`test_db.py` (old) inserts a fake row into the **real** table. Don't run it against production.

## 6. Email rollout (company mailbox from IT)
The sender is chosen in secrets, so no code changes are needed when IT hands over the mailbox.
**Ask IT two things:** (1) Is the mailbox **Microsoft 365** or **Google Workspace**? (2) Will they give
an **SMTP password / app password**, or an **Azure app registration** (Graph API with the `Mail.Send`
application permission, ideally restricted to this mailbox only)?

Add **one** of these to `.streamlit/secrets.toml`:

```toml
# Option A: SMTP (Microsoft 365, Google Workspace, or any SMTP server)
[email]
PROVIDER     = "smtp"
SMTP_PRESET  = "office365"          # or "google"; or set SMTP_HOST / SMTP_PORT yourself
SENDER       = "secretsanta@aciesglobal.com"
SMTP_PASS    = "password-or-app-password-from-IT"
SENDER_NAME  = "Secret Santa 🎅"
# REPLY_TO   = "hr.event@aciesglobal.com"

# Option B: Microsoft 365 through the Graph API (OAuth; tokens refresh automatically)
[email]
PROVIDER      = "graph"
SENDER        = "secretsanta@aciesglobal.com"
TENANT_ID     = "..."
CLIENT_ID     = "..."
CLIENT_SECRET = "..."
```
Optional: `SEND_DELAY_SECONDS = 2.5`. Microsoft 365 allows about 30 mails a minute, so 85 people take
about 4 minutes. The old `GMAIL_USER` / `GMAIL_PASS` secrets still work as a fallback.

**Rollout steps (Admin page → 📧 Emails):**
1. Run `migrations/002_email_tracking.sql`. This lets the app remember who has been emailed.
2. Set the sidebar **App URL** to the deployed address. The app warns you if it is still localhost.
3. **Preview** tab: check the design.
4. **Send test** tab: send it to yourself and check it on your phone (light and dark mode, Gmail and Outlook).
5. **Send game links** tab → "Not emailed yet" → Send. Keep the tab open until it finishes.
   If anything is interrupted, choose "Not emailed yet" again and it continues where it stopped.
6. If some sends fail, use **Retry failed**. If someone says they didn't get it, use "Pick people" to resend.
7. Lazy Santa tab: send reminders to people who haven't submitted clues.

The design follows last year's email, but uses solid colours. Last year's yellow heading turned
unreadable in Gmail dark mode because Gmail changes text colours but not gradient backgrounds.

## 7. Tasks: the Santa writes both
When creating the game, every Santa writes, in their own words (no lists to pick from):
- 3 clues about themselves,
- a **victory task** (what their Child does if they guess right), and
- a **penalty task** (what their Child does if they run out of guesses).
The form saves as you type, so a refresh or a tab switch never loses anything; the Child only
sees the clues once the Santa clicks **Launch mission** (all 5 fields are required).

If the Child runs out of guesses, the Santa's penalty task is shown to them straight away: they
upload proof and tick "I have completed my task". **The Santa's name is never shown in the
player's screens** (only when a Child guesses it correctly); everyone else finds out at the
Grand Reveal party. No email is sent when a Child runs out of guesses.
(Older games where a Santa launched without a penalty task: the Santa sees an in-app alert and
writes one, or the Admin uses **Assign a random task**.)

**Setup:** run `migrations/003_reveal_my_santa.sql` and then `004_santa_assigns_task.sql` in Supabase.

## 8. Look and feel
Acies Global colours in `.streamlit/config.toml` and `modules/ui.py`: the yellow/grey bar at the top,
serif headings ending in the red full stop, yellow pill navigation and cleaner cards.
