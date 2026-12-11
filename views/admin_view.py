import streamlit as st
from modules.ui import brand_title
import pandas as pd

from modules.pairing_logic import generate_matches
from modules.db_service import (
    init_game_db,
    get_participant_count,
    add_more_participants,
    get_pending_santas,
    get_existing_emails,
    get_all_participants,
    reset_guesses,
    assign_penalty_task,
)
from modules.tasks import pick_penalty_task
from views.admin_email import show_email_section

RESET_CONFIRM_WORD = "RESET"


def show_admin_page():
    brand_title("Secret Santa Admin", "Pairs, emails, guesses and the reveal party")

    # --- 1. PASSWORD PROTECTION (before showing ANY data) ---
    password = st.sidebar.text_input("Admin password", type="password")

    if password != st.secrets["ADMIN_PASSWORD"]:
        st.warning("Enter the Admin Password in the sidebar to access controls.")
        return

    st.success("Admin Access Granted")

    # --- 2. LIVE DASHBOARD METRICS ---
    total_count, pending_list = 0, []
    try:
        all_rows = get_all_participants()
        total_count = len(all_rows)
        pending_list = get_pending_santas()
    except Exception as e:
        all_rows = []
        st.error("Could not load metrics. Check Database connection.", icon=":material/database:")
        st.code(f"{type(e).__name__}: {e}"[:600], language=None)

    pending_count = len(pending_list)
    completed_count = total_count - pending_count

    locations = sorted({r.get('location') for r in all_rows if r.get('location')})
    loc_filter = st.selectbox(":material/location_on: Location", ["All Locations"] + locations)
    rows_view = all_rows if loc_filter == "All Locations" else [r for r in all_rows if r.get('location') == loc_filter]
    pend_view = [u for u in pending_list if loc_filter == "All Locations" or u.get('location') == loc_filter]

    guessed = sum(1 for r in rows_view if (r.get('guess_status') or 'pending') != 'pending')
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Elves", len(rows_view))
    col2.metric("Clues Submitted", len(rows_view) - len(pend_view))
    col3.metric("Clues Pending", len(pend_view))
    col4.metric("Finished Guessing", guessed)

    if rows_view:
        progress = (len(rows_view) - len(pend_view)) / len(rows_view)
        st.progress(progress, text=f"Clue Submission Progress: {int(progress * 100)}%")

    st.divider()

    # --- 3. CONFIGURATION ---
    default_url = st.secrets.get("APP_URL", "http://localhost:8501/")
    app_url = st.sidebar.text_input("App URL", value=default_url)

    st.sidebar.markdown("---")
    st.sidebar.header(":material/movie: Event controls", anchor=False)
    if st.sidebar.button("Launch Grand Reveal Mode", icon=":material/celebration:", type="primary"):
        st.session_state['reveal_mode'] = True
        st.rerun()

    # --- 4. UPLOAD & GENERATE (PREVIEW) ---
    st.header(":material/shuffle: Assignments", anchor=False)
    st.caption("Upload the FINAL participant list. Pairs are shuffled, then linked in a circle "
               "per location: nobody gets themselves, everyone gives once and receives once.")
    uploaded_file = st.file_uploader(
        "Upload participant list (Excel or CSV). Needed columns: ID/#, Name, Email, Location",
        type=['xlsx', 'xls', 'csv'])

    mode = st.radio(
        "What is this CSV?",
        ["New event (replaces everyone)", "Late batch (add to existing game)"],
        horizontal=True,
    )
    is_new_event = mode.startswith("New")

    if uploaded_file:
        if uploaded_file.name.lower().endswith(('.xlsx', '.xls')):
            df = pd.read_excel(uploaded_file, dtype=str)   # first sheet
        else:
            df = pd.read_csv(uploaded_file, dtype=str)
        st.caption(f"{len(df)} rows in file. Columns: {', '.join(map(str, df.columns))}")

        label = "1. Generate / reshuffle pairs"
        if st.button(label):
            existing = None if is_new_event else get_existing_emails()
            matches_df, errors = generate_matches(df, existing_emails=existing)
            if errors:
                st.session_state.pop('matches_df', None)
                for e in errors:
                    st.error(e)
            else:
                st.session_state['matches_df'] = matches_df
                st.session_state['matches_mode'] = mode
                st.session_state.pop('saved_data', None)

    # --- 5. PREVIEW + SAVE TO DATABASE (finalize) ---
    if 'matches_df' in st.session_state:
        matches_df = st.session_state['matches_df']
        if st.session_state.get('matches_mode') != mode:
            st.warning("You changed the CSV type after generating. Click Generate again.")
        else:
            st.success(f"Generated {len(matches_df)} valid pairs "
                       f"({', '.join(f'{k}: {v}' for k, v in matches_df['location'].value_counts().items())}).")
            with st.expander("Preview pairs (Admin only — don't screen-share this!)", icon=":material/visibility:"):
                st.dataframe(matches_df[['name', 'email', 'location', 'match_name', 'match_email']],
                             width="stretch")

            st.write("### :material/save: 2. Finalize (save to database)")
            if is_new_event:
                if total_count > 0:
                    st.error(f"This DELETES all {total_count} current participants and ALL chat messages.")
                typed = st.text_input(f"Type {RESET_CONFIRM_WORD} to confirm") if total_count > 0 else RESET_CONFIRM_WORD
                if st.button("Save as NEW Event", icon=":material/warning:", type="primary",
                             disabled=(typed != RESET_CONFIRM_WORD)):
                    with st.spinner("Wiping and saving..."):
                        data = init_game_db(matches_df)
                    if data:
                        st.session_state['saved_data'] = data
                        st.session_state.pop('matches_df', None)
                        st.rerun()
            else:
                if st.button("Add to existing event (safe)", icon=":material/person_add:"):
                    with st.spinner("Adding new people..."):
                        data = add_more_participants(matches_df)
                    if data:
                        st.session_state['saved_data'] = data
                        st.session_state.pop('matches_df', None)
                        st.rerun()

    # --- 6. EMAILS (preview, test, game links, reminders) ---
    if 'saved_data' in st.session_state:
        st.success(f"Saved {len(st.session_state['saved_data'])} participants. "
                   "Next: send the game links from the Emails section below.")
    st.divider()
    show_email_section(rows_view, pend_view, app_url)

    st.divider()
    # --- 7. GUESS MONITOR + RESET ---
    st.header(":material/monitoring: Guessing Game Monitor", anchor=False)
    if rows_view:
        table = pd.DataFrame([{
            'Name': r.get('name'),
            'Location': r.get('location'),
            'Guesses Used': r.get('guess_attempts', 0),
            'Status': r.get('guess_status') or 'pending',
            'Finished': bool(r.get('game_completed')),
            'Link Emailed': 'Yes' if r.get('invite_sent_at') else '—',
            'Penalty Task': task_state(r),
        } for r in rows_view])
        st.dataframe(table, width="stretch", hide_index=True)

        # --- Penalty tasks: who is waiting, who hasn't done theirs ---
        st.subheader(":material/theater_comedy: Penalty tasks", anchor=False)
        waiting = [r for r in rows_view if (r.get('guess_status') == 'attempted_wrong') and not r.get('penalty_task')]
        not_done = [r for r in rows_view if r.get('penalty_task') and not r.get('task_done')]
        done = [r for r in rows_view if r.get('task_done')]
        c1, c2, c3 = st.columns(3)
        c1.metric("Waiting for Santa", len(waiting))
        c2.metric("Task not done yet", len(not_done))
        c3.metric("Task done", len(done))
        if not_done:
            with st.expander(f"Who hasn't completed their task ({len(not_done)})"):
                for r in not_done:
                    st.write(f"• **{r.get('name')}** ({r.get('location')}): _{r.get('penalty_task')}_")
        if waiting:
            with st.expander(f"Waiting for their Santa to pick a task ({len(waiting)})"):
                st.caption("If a Santa is too slow, give these Children a random task from the list.")
                for r in waiting:
                    st.write(f"• {r.get('name')} ({r.get('location')})")
                if st.button(f"Assign a random task to all {len(waiting)}", icon=":material/casino:"):
                    for r in waiting:
                        assign_penalty_task(r['secret_token'], pick_penalty_task(r['secret_token']), by='admin')
                    st.success("Tasks assigned. They can now reveal their Santa.")
                    st.rerun()

        with st.expander("Give someone a fresh set of guesses", icon=":material/restart_alt:"):
            st.caption("Use only for genuine mistakes (e.g. wrong click). This clears their guesses and result.")
            people = {f"{r['name']} ({r.get('email')})": r['secret_token'] for r in rows_view if r.get('secret_token')}
            who = st.selectbox("Participant", ["Select"] + list(people))
            if st.button("Reset their guesses", disabled=(who == "Select")):
                reset_guesses(people[who])
                st.success(f"Guesses reset for {who}.")


def task_state(r):
    if r.get('task_done'):
        return 'Done'
    if r.get('penalty_task'):
        return 'Not done yet'
    if r.get('guess_status') == 'attempted_wrong':
        return 'Waiting for Santa'
    return '—'
