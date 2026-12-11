# Run Secret Santa on your laptop

## 0. One-time setup (about 5 minutes)
You need **Python 3.10 – 3.12** (`python --version`).

**Windows (PowerShell):**
```powershell
cd path\to\Secret_santa-main
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```
**Mac / Linux:**
```bash
cd path/to/Secret_santa-main
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## 1. Demo mode: test everything without Supabase or email
`.streamlit/secrets.toml` already has `DEMO_MODE = true`. Just run:
```bash
streamlit run app.py
```
The browser opens at **http://localhost:8501** (yellow "DEMO MODE" box in the sidebar).

### Admin flow
1. Sidebar → Admin Password: **admin123**
2. **Upload** `sample_data/test_players.csv` (3 Bangalore + 2 Chennai)
3. Keep "New event" → click **1. Generate / Reshuffle Pairs** → open the preview to check
4. Click **⚠️ Save as NEW Event**
5. **📧 Emails → 🚀 Send game links** → tick "I sent myself a test…" → **Send game links to 5**
6. **📬 Demo outbox** tab shows the 5 emails (they're also saved as files in the `outbox` folder).
   Click the yellow button inside an email to open that person's portal.
   Or use the **🔗 Player links** tab.

### Player flow (open each link in a new tab)
1. Wishlist page → write one or click **Skip — surprise me**
2. **My Mission** → Reveal your Child → fill in 3 clues + dare + bonus → **Launch Mission**
   (do this for all 3 players, or the Mystery tab shows "Santa hasn't created your clues yet")
3. **My Mystery** → guess. Wrong guess → next clue unlocks.
   **Refresh the page (F5): the guess count stays.** That's the bug fix.
4. **Secret Chat** → chat with your Child / Santa (open two players' tabs side by side)

### Reveal flow
Open http://localhost:8501 (no token) → Admin → **🚀 Launch Grand Reveal Mode** →
Location **Bangalore** (password **reveal-blr**) or **Chennai** (**reveal-che**) → **🎲 Random next person** → step through.

> Demo data is saved in `demo_data.json`, so it survives restarts. Delete that file (and the `outbox` folder) to start fresh.

---

## 1b. Send REAL emails while still in demo mode (recommended next test)
The database can stay in demo mode; only the emails become real.
aciesglobal.com mail runs on **Google Workspace**, so the sender needs a Google **App Password**.

1. **Tejaswi** (the sender for this test) opens https://myaccount.google.com/security
   → turn on **2-Step Verification** (if it isn't already) → search **"App passwords"**
   → create one named "Secret Santa" → copy the 16-character password.
   *No "App passwords" option?* The Workspace admin (IT) has turned it off. Ask IT to allow it for
   this account, or wait for IT's Secret Santa mailbox.
2. In `.streamlit/secrets.toml`, uncomment the **Google** `[email]` block and paste the App Password.
   Keep it private. The file is in `.gitignore`, so it won't be committed.
3. **So people can open the links from their own laptops:** when you run `streamlit run app.py`, the
   terminal prints a **Network URL** (e.g. `http://192.168.1.23:8501`). Put that in the sidebar
   **App URL**. Anyone on the same office Wi-Fi can then open their link. (`localhost` links only
   work on the laptop running the app.)
4. Restart the app → Admin → upload `sample_data/test_players.csv` → Generate → Save →
   **📧 Emails → 🧪 Send test** to yourself → then **🚀 Send game links**.
5. Each person clicks the button in their email → wishlist → clues → guess. Try **Secret Chat** too.
6. Reveal: Exit → **Launch Grand Reveal** → Bangalore (`reveal-blr`) or Chennai (`reveal-che`) →
   **🎲 Random next person**.

`sample_data/test_players.csv` (or `test_players.xlsx`) has 5 Bangalore people (Srija, Tejaswi, Roda, Anirudh, Venkata Mani Karthik) and 2 Chennai people (Madhu Mohan, Sukhesh).
`sample_data/test_players_round2_one_office.csv` puts all 5 in Bangalore, so wrong guesses can run out and the dare shows.
Each location needs at least 2 people.

## 2. Your real Supabase
⚠️ **"Save as NEW Event" deletes everything in the participants and messages tables.**
Test in a **separate free Supabase project** first, or make sure nothing live is in the database.

1. Supabase → **New project** (for testing) → **SQL Editor** → run, in order:
   `000_create_tables.sql` (new project only) → `001` → `002` → `003` → `004` → `005` (all in `migrations/`)
   (Existing project that already has the tables: run 001 to 005.)
2. Supabase → Project Settings → **API Keys** → copy the **Project URL** (only `https://xxxx.supabase.co`, nothing after it)
   and the **secret** key (`sb_secret_…`, or the older `service_role` key).
3. In `.streamlit/secrets.toml`: set `DEMO_MODE = false`, then fill in `SUPABASE_URL` and `SUPABASE_KEY`.
4. `streamlit run app.py` → repeat the admin + player flow above.
   Emails still go to the outbox until you add an `[email]` block.

## 3. Real emails (once IT gives the mailbox)
Uncomment one `[email]` block in `secrets.toml` (see HANDOVER.md, section 6).
Before sending to everyone: **📧 Emails → 🧪 Send test** to yourself, and set **App URL** in the
sidebar to the deployed address. localhost links only work on your laptop.

## 4. Going live with the real list
Upload **Secret_Santa_People_List.xlsx** directly (Excel works, no need to convert it).
Then generate, check the preview, save as a new event, send a test email, and send to everyone.

## Run the automated tests
```bash
pip install pytest
python -m pytest tests -q
```

## Troubleshooting
| Problem | Fix |
|---|---|
| `KeyError: 'ADMIN_PASSWORD'` / secrets error | Run the command from the `Secret_santa-main` folder (where `.streamlit/` is) |
| `ModuleNotFoundError` | Activate the venv, then `pip install -r requirements.txt` |
| Port already in use | `streamlit run app.py --server.port 8502` and set App URL to match |
| "missing the guess_attempts column" | Run `migrations/001_...sql` in Supabase |
| Mystery tab: "Santa hasn't created your clues yet" | That player's Santa must submit clues first |
