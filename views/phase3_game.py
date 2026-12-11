import streamlit as st
import time
from modules.db_service import (
    get_santa_clues, get_guess_options, update_game_status,
    record_guess, get_user_by_token, reveal_santa,
    mark_santa_notified, mark_task_done, assign_penalty_task,
)
from modules.ui import task_card, big_reveal
from modules.game_logic import (
    DEFAULT_MAX_GUESSES, normalize_status, guesses_used, guesses_left,
    can_guess, visible_clue_count, evaluate_guess,
)

# Last year's form, used only if no form is set in secrets.
DEFAULT_FORM_LINK = "https://docs.google.com/forms/d/e/1FAIpQLSdAh6KErjnBS51FGcF1Bhftz4V98a7sGv7CjSlHyeHizKN0bw/viewform"


def form_link(kind):
    """kind: 'bonus' (guessed right) or 'penalty' (out of guesses). Set in secrets:
    BONUS_FORM_URL / PENALTY_FORM_URL (or one GOOGLE_FORM_URL for both)."""
    try:
        key = "PENALTY_FORM_URL" if kind == "penalty" else "BONUS_FORM_URL"
        return st.secrets.get(key) or st.secrets.get("GOOGLE_FORM_URL") or DEFAULT_FORM_LINK
    except Exception:
        return DEFAULT_FORM_LINK


def get_max_guesses():
    try:
        return int(st.secrets.get("MAX_GUESSES", DEFAULT_MAX_GUESSES))
    except Exception:
        return DEFAULT_MAX_GUESSES


def show_upload_ui(token, status_for_db, task_desc, header_text, style_type):
    """Helper to show UI for uploading proof after guessing"""
    if style_type == "win":
        st.success("CORRECT! You found them!", icon=":material/celebration:")
        st.markdown("---")
        st.header(header_text)
    else:
        st.error("Out of guesses! You didn't find your Santa.", icon=":material/sentiment_dissatisfied:")
        st.markdown("---")
        st.header(header_text)

    st.markdown(f"**Task:** {task_desc}")

    with st.container(border=True):
        st.info("Don't worry, only the Admin can see this until the Reveal Party!")
        st.link_button("Upload your proof",
                       form_link("bonus" if style_type == "win" else "penalty"),
                       icon=":material/upload:", width="stretch")

        st.markdown("---")
        st.write("Once uploaded, confirm below:")

        with st.form("confirm_form"):
            confirm = st.checkbox("I confirm I have uploaded the proof.")
            submit_btn = st.form_submit_button("Submit & Finish Game")

            if submit_btn:
                if not confirm:
                    st.error("Please tick the checkbox!")
                else:
                    update_game_status(token, status_for_db, proof_url="Uploaded via Google Form")
                    st.balloons()
                    time.sleep(2)
                    st.rerun()


def app_url():
    try:
        return st.secrets.get("APP_URL", "http://localhost:8501/")
    except Exception:
        return "http://localhost:8501/"


def show_out_of_guesses(user, santa_row):
    """Out of guesses: show the penalty task the Santa wrote up front.
    The Santa's NAME stays secret here; it's only revealed at the Grand Reveal party."""
    st.error("Out of guesses! You couldn't find your Santa.", icon=":material/sentiment_dissatisfied:")

    # The Santa wrote the penalty task when creating the game -> give it straight away
    if not user.get('penalty_task') and (santa_row.get('dare_task') or '').strip() and 'penalty_task' in user:
        try:
            assign_penalty_task(user['secret_token'], santa_row['dare_task'].strip(), by='santa')
        except Exception:
            pass
        user = get_user_by_token(user['secret_token']) or {**user, 'penalty_task': santa_row['dare_task']}

    task = user.get('penalty_task') or (santa_row.get('dare_task') or '').strip()
    if not task:
        # Only for older games where the Santa never wrote a penalty task
        st.info("Your Santa hasn't written your task yet. Check back a little later.", icon=":material/hourglass_top:")
        if st.button("Check again", icon=":material/refresh:"):
            st.rerun()
        return

    with st.container(border=True):
        st.markdown("### :material/lock: Your Santa stays a secret")
        st.write("Who your Santa is will be revealed at the **Grand Reveal party**. "
                 "Until then, here's the task they set for you.")
    st.markdown("### :material/theater_comedy: Your task")
    task_card(task)
    st.caption("Record a short video (or take a photo) and upload it with the form below.")

    with st.container(border=True):
        st.link_button("Upload your video or photo", form_link("penalty"), icon=":material/upload:", width="stretch")
        with st.form("task_done_form"):
            done = st.checkbox("I have completed my task and uploaded it")
            if st.form_submit_button("Submit & Finish Game", type="primary"):
                if not done:
                    st.error("Tick the box once you've done your task!")
                else:
                    mark_task_done(user['secret_token'])
                    st.balloons()
                    time.sleep(1.5)
                    st.rerun()


def show_game_page(user):
    st.header(":material/search: My Mystery", anchor=False)
    st.caption("Read the clues and guess who your Santa is!")

    if 'guess_attempts' not in user:
        st.error("The database is missing the `guess_attempts` column. "
                 "Ask the Admin to run migrations/001_guess_attempts_and_optional_wishlist.sql.")
        return

    max_guesses = get_max_guesses()

    # --- 1. GET CLUES ---
    santa_row = get_santa_clues(user['email'])

    if not santa_row or not santa_row.get('clues_submitted'):
        st.warning("Your Santa hasn't created your clues yet. Check back later!", icon=":material/hourglass_top:")
        st.image("https://i.gifer.com/Ft6C.gif")
        return

    # Everything below is decided from the DATABASE row, never from the
    # browser session — so refreshing the page cannot reset guesses.
    current_status = normalize_status(user.get('guess_status'))

    # SCENARIO A: Game totally done
    if user.get('game_completed'):
        st.info("You have completed the game!", icon=":material/flag:")
        if 'correct' in current_status:
            st.success("You guessed CORRECTLY!", icon=":material/emoji_events:")
            st.markdown(f"**Your Victory Task was:** {santa_row.get('bonus_task')}")
        else:
            st.error("You didn't find your Santa!", icon=":material/sentiment_dissatisfied:")
            st.markdown("**Your Santa:** :material/lock: revealed at the Grand Reveal party")
            st.markdown(f"**Your task was:** {user.get('penalty_task') or santa_row.get('dare_task')}")
            if user.get('task_done'):
                st.success("You marked your task as done.", icon=":material/task_alt:")
        st.write("Your proof has been recorded.")
        return

    # SCENARIO B: Guessed right, waiting for upload
    if current_status == 'attempted_correct':
        show_upload_ui(user['secret_token'], 'correct', santa_row.get('bonus_task'), ":material/emoji_events: VICTORY LAP", "win")
        return

    # SCENARIO C: Out of guesses -> the Santa's penalty task (Santa stays secret) -> upload
    if current_status == 'attempted_wrong':
        show_out_of_guesses(user, santa_row)
        return

    # SCENARIO D: Still guessing
    if current_status != 'pending':
        st.warning(f"Unexpected game status '{current_status}'. Please contact the Admin.")
        return

    # Message from the previous wrong guess (cosmetic only; safe to lose on refresh)
    flash = st.session_state.pop('guess_flash', None)
    if flash:
        st.error(flash)

    used = guesses_used(user)
    left = guesses_left(user, max_guesses)

    st.markdown("### :material/extension: The clues")
    clue_labels = ["Hard", "Medium", "Easy"]
    n_visible = visible_clue_count(user, max_guesses)
    with st.container(border=True):
        for i in range(3):
            if i < n_visible:
                st.write(f"**{i + 1}. ({clue_labels[i]}):** {santa_row.get(f'clue_{i + 1}')}")
            else:
                st.write(f"**{i + 1}. ({clue_labels[i]}):** *:material/lock: unlocks after a wrong guess*")

    st.progress(used / max_guesses, text=f"Guesses left: **{left} of {max_guesses}**")

    options = get_guess_options(user.get('location'), user.get('email'))
    by_email = {o['email']: o for o in options}
    names = [o['name'] for o in options]

    def label(email):
        if email is None:
            return "Select Name"
        o = by_email[email]
        # Disambiguate people with the same name
        return f"{o['name']} ({o['email']})" if names.count(o['name']) > 1 else o['name']

    already_tried = {h.get('guess_email') for h in (user.get('guess_history') or [])}
    if already_tried:
        tried_names = [by_email[e]['name'] for e in already_tried if e in by_email]
        st.caption(f":material/block: Already ruled out: {', '.join(tried_names)}")

    with st.form("guessing_form"):
        choices = [None] + [o['email'] for o in options if o['email'] not in already_tried]
        guess_email = st.selectbox("I think my Santa is...", choices, format_func=label)
        btn = st.form_submit_button("Submit guess", icon=":material/how_to_reg:", type="primary")

    if btn:
        if guess_email is None:
            st.warning("Pick a name!")
            return

        # Re-read the row right now (not the copy from page load) before deciding
        fresh = get_user_by_token(user['secret_token']) or user
        if not can_guess(fresh, max_guesses):
            st.rerun()
        # Same name already tried (e.g. from another open tab) -> don't use up a guess
        if guess_email in {h.get('guess_email') for h in (fresh.get('guess_history') or [])}:
            st.session_state['guess_flash'] = (
                f"You already guessed {by_email[guess_email]['name']}. That didn't use up a guess.")
            st.rerun()

        outcome = evaluate_guess(fresh, guess_email, santa_row['email'], max_guesses)
        with st.spinner("Checking your guess..."):
            saved = record_guess(
                user['secret_token'], outcome, guess_email,
                by_email[guess_email]['name'], fresh.get('guess_history'),
            )

        if saved and outcome['guess_status'] == 'pending':
            st.session_state['guess_flash'] = (
                f"Not {by_email[guess_email]['name']}! A new clue is unlocked. "
                f"{outcome['guesses_left']} guess(es) left."
            )
        time.sleep(0.5)
        st.rerun()
