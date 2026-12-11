import streamlit as st
from datetime import datetime, timezone
from supabase import create_client, Client


def is_demo_mode():
    try:
        return bool(st.secrets.get("DEMO_MODE", False))
    except Exception:
        return False


# Initialize Connection (cached: one client per server process, not per rerun)
@st.cache_resource
def init_supabase() -> Client:
    if is_demo_mode():
        # Local testing without Supabase: data lives in memory until the app is stopped.
        import os
        from modules.fake_supabase import FakeSupabase
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return FakeSupabase(path=os.path.join(root, "demo_data.json"))
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


# --- ADMIN FUNCTIONS ---
def get_all_participants():
    supabase = init_supabase()
    resp = supabase.table('participants').select("*").execute()
    return resp.data or []


def get_existing_emails():
    supabase = init_supabase()
    resp = supabase.table('participants').select("email").execute()
    return [r['email'] for r in (resp.data or []) if r.get('email')]


def init_game_db(matches_df):
    """
    Admin: start a brand-new event.
    1. Backs up current messages + participants
    2. Wipes messages, then participants
    3. Inserts the new pairs
    If the insert fails, the backup is restored so the DB is never left empty.
    Returns the inserted rows (with secret_token) or None on failure.
    """
    supabase = init_supabase()
    dummy_uuid = "00000000-0000-0000-0000-000000000000"
    rows = matches_df.to_dict('records')

    backup_participants = supabase.table('participants').select("*").execute().data or []
    backup_messages = supabase.table('messages').select("*").execute().data or []

    try:
        supabase.table('messages').delete().neq("id", dummy_uuid).execute()
        supabase.table('participants').delete().neq("id", dummy_uuid).execute()
    except Exception as e:
        st.error(f"⚠️ Error wiping old data: {e}")
        return None

    try:
        resp = supabase.table('participants').insert(rows).execute()
        return resp.data
    except Exception as e:
        st.error(f"❌ DB Insert Error: {e}. Restoring previous data...")
        try:
            if backup_participants:
                supabase.table('participants').insert(backup_participants).execute()
            if backup_messages:
                supabase.table('messages').insert(backup_messages).execute()
            st.warning("Previous data restored.")
        except Exception as e2:
            st.error(f"❌ Restore also failed: {e2}")
        return None


def add_more_participants(matches_df):
    """
    Safely adds NEW participants (e.g. a new location / late batch) to the
    existing game WITHOUT deleting anyone.
    """
    supabase = init_supabase()
    rows = matches_df.to_dict('records')
    try:
        resp = supabase.table('participants').insert(rows).execute()
        return resp.data
    except Exception as e:
        st.error(f"DB Error: {e}")
        return None


def get_participant_count():
    """Returns the total number of players in the game"""
    supabase = init_supabase()
    resp = supabase.table('participants').select("id", count='exact').execute()
    return resp.count if resp.count is not None else 0


def get_pending_santas():
    """Users who have NOT submitted clues yet"""
    supabase = init_supabase()
    resp = supabase.table('participants').select("*").eq('clues_submitted', False).execute()
    return resp.data if resp.data else []


def reset_guesses(token):
    """Admin: give a participant a fresh set of guesses (e.g. after a mistake)."""
    supabase = init_supabase()
    try:
        _reset_guesses(supabase, token, with_reveal=True)
    except Exception:
        # migration 003 not run yet: reset without the reveal columns
        _reset_guesses(supabase, token, with_reveal=False)


def _reset_guesses(supabase, token, with_reveal):
    data = {
        'guess_attempts': 0,
        'guess_history': [],
        'guess_status': 'pending',
        'game_completed': False,
        'last_guess_at': None,
    }
    if with_reveal:
        data.update({'penalty_task': None, 'santa_revealed_at': None, 'santa_notified_at': None,
                     'task_assigned_at': None, 'task_assigned_by': None, 'task_done': False,
                     'task_done_at': None})
    supabase.table('participants').update(data).eq('secret_token', token).execute()


# --- USER FETCHING ---
def get_user_by_token(token):
    supabase = init_supabase()
    try:
        resp = supabase.table('participants').select("*").eq('secret_token', token).execute()
        if resp.data:
            return resp.data[0]
        return None
    except Exception:
        return None


def get_target_info(match_email):
    """Get the wishlist of the person I am gifting to"""
    supabase = init_supabase()
    resp = supabase.table('participants').select("wishlist, wishlist_skipped").eq('email', match_email).execute()
    if resp.data:
        return resp.data[0]
    return None


def get_santa_clues(user_email):
    """Find the clues MY Santa left for ME (row where match_email == my email)"""
    supabase = init_supabase()
    resp = supabase.table('participants').select("*").eq('match_email', user_email).execute()
    if resp.data:
        return resp.data[0]
    return None


def get_guess_options(location, exclude_email):
    """
    Dropdown options for guessing: everyone in my location except me.
    Returns list of {'name', 'email'} sorted by name.
    (Santa is always in the same location, so other offices are noise.)
    """
    supabase = init_supabase()
    query = supabase.table('participants').select("name, email")
    if location:
        query = query.eq('location', location)
    resp = query.execute()
    rows = [r for r in (resp.data or []) if (r.get('email') or '').lower() != (exclude_email or '').lower()]
    return sorted(rows, key=lambda r: (r.get('name') or '').lower())


def get_all_employee_names():
    """Kept for backwards compatibility."""
    supabase = init_supabase()
    resp = supabase.table('participants').select("name").execute()
    if resp.data:
        return [row['name'] for row in resp.data]
    return []


# --- PHASE 1: WISHLIST ---
def submit_wishlist(token, wishlist_text):
    supabase = init_supabase()
    supabase.table('participants').update({
        'wishlist': wishlist_text,
        'wishlist_skipped': False,
    }).eq('secret_token', token).execute()


def skip_wishlist(token):
    """Wishlist is optional: mark it skipped so the user can enter the game."""
    supabase = init_supabase()
    supabase.table('participants').update({
        'wishlist_skipped': True,
    }).eq('secret_token', token).execute()


# --- PHASE 2: SUBMIT CLUES ---
def submit_clues_and_dare(token, c1, c2, c3, dare, bonus):
    """Updates clues, dare, AND bonus"""
    supabase = init_supabase()
    supabase.table('participants').update({
        'clue_1': c1,
        'clue_2': c2,
        'clue_3': c3,
        'dare_task': dare,
        'bonus_task': bonus,
        'clues_submitted': True
    }).eq('secret_token', token).execute()


def start_game_timer(token):
    """Sets the start time only if it hasn't been set yet"""
    supabase = init_supabase()
    supabase.table('participants').update({
        'game_start_time': _now_iso()
    }).eq('secret_token', token).is_("game_start_time", "null").execute()


# --- PHASE 3: GAME LOGIC ---
def record_guess(token, outcome, guess_email, guess_name, previous_history):
    """
    Saves ONE guess. Uses an optimistic lock: the update only applies if the
    row still has the attempt count we read. Two tabs / double clicks / a
    refresh can therefore never get an extra guess.
    Returns True if saved, False if the row changed underneath us.
    """
    supabase = init_supabase()
    history = list(previous_history or [])
    history.append({
        'attempt': outcome['guess_attempts'],
        'guess_email': guess_email,
        'guess_name': guess_name,
        'correct': outcome['is_correct'],
        'at': _now_iso(),
    })
    resp = supabase.table('participants').update({
        'guess_attempts': outcome['guess_attempts'],
        'guess_status': outcome['guess_status'],
        'guess_history': history,
        'last_guess_at': _now_iso(),
    }).eq('secret_token', token) \
      .eq('guess_attempts', outcome['expected_attempts']) \
      .or_('guess_status.eq.pending,guess_status.is.null') \
      .execute()
    return bool(resp.data)


def lock_guess_attempt(token, is_correct):
    """Legacy single-guess lock (kept for compatibility, no longer used by the UI)."""
    supabase = init_supabase()
    status = 'attempted_correct' if is_correct else 'attempted_wrong'
    supabase.table('participants').update({
        'guess_status': status
    }).eq('secret_token', token).execute()


def update_game_status(token, status, proof_url=None):
    """Updates status to 'correct' or 'failed', saves proof string"""
    supabase = init_supabase()
    update_data = {
        'guess_status': status,
        'game_completed': True
    }
    if proof_url:
        update_data['dare_proof_url'] = proof_url

    supabase.table('participants').update(update_data).eq('secret_token', token).execute()


# --- CHAT FUNCTIONS ---
def get_token_by_email(email):
    """Helper to find the token of the person we want to chat with"""
    supabase = init_supabase()
    resp = supabase.table('participants').select("secret_token").eq('email', email).execute()
    if resp.data:
        return resp.data[0]['secret_token']
    return None


def get_santa_token(my_email):
    """Helper to find the token of the person who is MY Santa"""
    supabase = init_supabase()
    resp = supabase.table('participants').select("secret_token").eq('match_email', my_email).execute()
    if resp.data:
        return resp.data[0]['secret_token']
    return None


def send_message(sender_token, receiver_token, text, role):
    """role: 'santa' (sending to my child) or 'child' (sending to my Santa)"""
    supabase = init_supabase()
    supabase.table('messages').insert({
        'sender_token': sender_token,
        'receiver_token': receiver_token,
        'message_text': text,
        'sender_role': role
    }).execute()


def get_messages(user_token, other_token):
    """Fetch conversation between two specific tokens, oldest first."""
    supabase = init_supabase()
    response = supabase.table('messages').select("*").or_(
        f"and(sender_token.eq.{user_token},receiver_token.eq.{other_token}),"
        f"and(sender_token.eq.{other_token},receiver_token.eq.{user_token})"
    ).order('created_at').execute()
    return response.data if response.data else []


# --- EMAIL TRACKING (needs migrations/002_email_tracking.sql) ---
def mark_email_sent(token, kind):
    """kind: 'invite' or 'reminder'"""
    supabase = init_supabase()
    supabase.table('participants').update({
        f'{kind}_sent_at': _now_iso()
    }).eq('secret_token', token).execute()


def clear_invite_sent(tokens):
    """Admin: mark people as 'not emailed' so they're included in the next send."""
    supabase = init_supabase()
    for t in tokens:
        supabase.table('participants').update({'invite_sent_at': None}).eq('secret_token', t).execute()


# --- PENALTY TASK FLOW (needs migrations 003 + 004) ---
# Child: 3 wrong guesses -> Santa notified -> Santa assigns task -> Child reveals -> Child ticks done.

def mark_santa_notified(child_token):
    """Records that the Santa was told. Returns True only the FIRST time (so the email goes once)."""
    supabase = init_supabase()
    resp = supabase.table('participants').update({'santa_notified_at': _now_iso()}) \
        .eq('secret_token', child_token).is_('santa_notified_at', 'null').execute()
    return bool(resp.data)


def assign_penalty_task(child_token, task, by='santa'):
    """Saves the task ONCE. Returns True if saved, False if the Child already has one."""
    supabase = init_supabase()
    resp = supabase.table('participants').update({
        'penalty_task': task,
        'task_assigned_at': _now_iso(),
        'task_assigned_by': by,
    }).eq('secret_token', child_token).is_('penalty_task', 'null').execute()
    return bool(resp.data)


def reveal_santa(token, task=None):
    """Child clicked 'Reveal my Santa' (only possible once a task is assigned)."""
    supabase = init_supabase()
    supabase.table('participants').update({'santa_revealed_at': _now_iso()}) \
        .eq('secret_token', token).is_('santa_revealed_at', 'null').execute()


def mark_task_done(token):
    """Child ticked 'I completed my task'. Finishes their game."""
    supabase = init_supabase()
    supabase.table('participants').update({
        'task_done': True,
        'task_done_at': _now_iso(),
        'guess_status': 'failed',
        'game_completed': True,
        'dare_proof_url': 'Uploaded via Google Form',
    }).eq('secret_token', token).execute()


def get_participant_by_email(email):
    supabase = init_supabase()
    resp = supabase.table('participants').select("*").eq('email', email).execute()
    return resp.data[0] if resp.data else None


DRAFT_FIELDS = ('clue_1', 'clue_2', 'clue_3', 'bonus_task', 'dare_task')


def save_clue_draft(token, field, value):
    """Autosave one field of the Santa's clue form while they type (before 'Launch mission'),
    so a refresh or a tab switch never loses it. Ignored once the clues are submitted."""
    if field not in DRAFT_FIELDS:
        return
    supabase = init_supabase()
    supabase.table('participants').update({field: value}) \
        .eq('secret_token', token).eq('clues_submitted', False).execute()
