from html import escape
import streamlit as st
import time
import requests
from streamlit_lottie import st_lottie
from modules.db_service import (get_target_info, submit_clues_and_dare, submit_wishlist,
                                get_participant_by_email, assign_penalty_task, send_message,
                                save_clue_draft)
from modules import tasks
from views.phase1_wishlist import WISHLIST_DISCLAIMER

# --- ASSETS ---
@st.cache_data(ttl=86400, show_spinner=False)
def load_lottieurl(url):
    try:
        r = requests.get(url, timeout=5)
        return r.json() if r.status_code == 200 else None
    except: return None

# Fireworks Animation
LOTTIE_FIREWORKS = "https://assets2.lottiefiles.com/packages/lf20_pwohahvd.json"

def show_santa_dashboard(user):
    st.header(":material/redeem: My Mission", anchor=False)
    st.caption("You are a Secret Santa. Here is who you gift, and the clues you leave them.")
    # Child ran out of guesses -> Santa picks their task (shown first so it isn't missed)
    show_child_task_panel(user)

    # --- 1. SECRET REVEAL LOGIC ---
    if 'show_target_name' not in st.session_state:
        st.session_state.show_target_name = False

    def toggle_name():
        st.session_state.show_target_name = not st.session_state.show_target_name
        
        # Trigger effects only on reveal
        if st.session_state.show_target_name:
            st.balloons()
            st.toast("Drumroll please...", icon=":material/music_note:")
            time.sleep(0.8) 
            st.toast(f"It's {user['match_name']}!", icon=":material/celebration:")

    # Target Info Container
    with st.container(border=True):
        col_text, col_btn = st.columns([5, 1], gap="small")
        
        with col_text:
            if st.session_state.show_target_name:
                
                # Fireworks
                lottie_fireworks = load_lottieurl(LOTTIE_FIREWORKS)
                if lottie_fireworks:
                    st_lottie(lottie_fireworks, height=150, key="fireworks")
                
                # Glowing Text
                st.markdown(
                    f"""
                    <div style="
                        font-family: Georgia, 'Times New Roman', serif; text-align: center;
                        background: #252525; color: #ffffff; border-radius: 14px; padding: 16px 12px;
                        border-bottom: 5px solid #ffd966; animation: pulse 2s infinite;">
                        <div style="font-size: 12px; letter-spacing: 3px; color: #ffd966;
                                    font-family: Helvetica, Arial, sans-serif; font-weight: 700;">YOUR CHILD</div>
                        <div style="font-size: 28px; font-weight: 700;">{escape(str(user['match_name']))}<span style="color:#e06464">.</span></div>
                    </div>
                    <style>
                    @keyframes pulse {{
                        0% {{ transform: scale(1); }} 50% {{ transform: scale(1.02); }} 100% {{ transform: scale(1); }}
                    }}
                    </style>
                    """, 
                    unsafe_allow_html=True
                )
            else:
                st.info("You are the Secret Santa for: ******************", icon=":material/lock:")
        
        with col_btn:
            if st.session_state.show_target_name:
                st.button("Hide", icon=":material/visibility_off:", on_click=toggle_name, width="stretch")
            else:
                st.button("Reveal", icon=":material/visibility:", on_click=toggle_name, type="primary", width="stretch")

    st.divider()

    # --- 2. SIDE-BY-SIDE WISHLISTS ---
    
    target_data = get_target_info(user['match_email']) or {}
    if target_data.get('wishlist'):
        target_wishlist = target_data['wishlist']
    elif target_data.get('wishlist_skipped'):
        target_wishlist = "No wishlist! They want to be surprised. Total creative freedom... use it wisely."
    else:
        target_wishlist = "Not submitted yet."
    my_wishlist = user.get('wishlist') or "You skipped it. Santa is now plotting a mystery surprise..."

    col_target, col_me = st.columns(2)

    with col_target:
        # Dynamic Name Display
        if st.session_state.show_target_name:
            display_name = user['match_name']
        else:
            display_name = "Your Child"

        st.markdown(f"### :material/redeem: {display_name}'s wishlist")
        st.caption("(What they want from YOU)")
        
        with st.container(border=True):
            if target_wishlist == "Not submitted yet.":
                st.warning(target_wishlist)
            else:
                st.success(target_wishlist, icon=":material/checklist:")
        st.caption("These are wishes, not orders. Grant one, or go full mystery mode.")

    with col_me:
        st.markdown("### :material/checklist: Your wishlist")
        st.caption("(What you told your Santa)")
        with st.container(border=True):
            st.info(f"{my_wishlist}")
        with st.expander("Edit my wishlist", icon=":material/edit:"):
            st.markdown(WISHLIST_DISCLAIMER)
            with st.form("edit_wishlist_form"):
                new_text = st.text_area("Dear Santa, I would like...", value=user.get('wishlist') or "")
                if st.form_submit_button("Save", icon=":material/save:"):
                    if new_text.strip():
                        submit_wishlist(user['secret_token'], new_text.strip())
                        st.rerun()
                    else:
                        st.error("Write something first.")

    st.divider()

    # --- 3. CLUES & TASKS FORM ---
    if user['clues_submitted']:
        st.success("You have submitted your clues! Now wait for them to guess.", icon=":material/task_alt:")
        with st.expander("View what you submitted"):
            st.write(f"**Clue 1:** {user.get('clue_1')}")
            st.write(f"**Clue 2:** {user.get('clue_2')}")
            st.write(f"**Clue 3:** {user.get('clue_3')}")
            st.write(f"**Victory task:** {user.get('bonus_task')}")
            st.write(f"**Penalty task:** {user.get('dare_task') or '—'}")
    else:
        st.markdown("### :material/extension: Create the game")
        st.write("Give 3 clues about YOURSELF so your Child can guess you, then write their two tasks.")
        st.caption(":material/cloud_done: Saved as you type, so refreshing or switching tabs won't lose anything.")
        token = user['secret_token']

        def field(key, label, placeholder, area=False):
            wkey = f"draft_{key}"
            if wkey not in st.session_state:                  # start from what's saved in the DB
                st.session_state[wkey] = user.get(key) or ""

            def _save():
                try:
                    save_clue_draft(token, key, st.session_state[wkey].strip())
                except Exception:
                    pass
            if area:
                return st.text_area(label, key=wkey, placeholder=placeholder, height=90, on_change=_save)
            return st.text_input(label, key=wkey, placeholder=placeholder, on_change=_save)

        with st.container(border=True):
            st.markdown("#### 1. The clues")
            c1 = field('clue_1', "Clue 1 (Hard)", "e.g. I sit near the window")
            c2 = field('clue_2', "Clue 2 (Medium)", "e.g. I drink black coffee")
            c3 = field('clue_3', "Clue 3 (Easy)", "e.g. I have a cat named Luna")

        with st.container(border=True):
            st.markdown("#### 2. The tasks")
            st.caption("Write both in your own words. Your Child sees only one of them, depending on how they do.")
            bonus = field('bonus_task', ":material/emoji_events: Victory task: if they guess you",
                          "e.g. Do a 10-second victory dance at your desk", area=True)
            dare = field('dare_task', ":material/theater_comedy: Penalty task: if they run out of guesses",
                         "e.g. Sing one line of a Bollywood song in opera style", area=True)

        if st.button("Launch mission", icon=":material/rocket_launch:", type="primary"):
            values = [v.strip() for v in (c1, c2, c3, bonus, dare)]
            if not all(values):
                st.error("Please fill in all 3 clues, the victory task and the penalty task.")
            else:
                with st.spinner("Locking in your clues..."):
                    submit_clues_and_dare(token, *values[:3], values[4], values[3])
                    for k in ('clue_1', 'clue_2', 'clue_3', 'bonus_task', 'dare_task'):
                        st.session_state.pop(f"draft_{k}", None)
                    st.success("Mission launched!")
                    time.sleep(1)
                    st.rerun()

def child_needs_task(user):
    """The Santa's Child has used all guesses and is waiting for a task."""
    try:
        child = get_participant_by_email(user['match_email'])
    except Exception:
        return None
    if (user.get('dare_task') or '').strip():
        return None          # the Santa already wrote the penalty task up front: nothing to do
    if child and child.get('guess_status') == 'attempted_wrong' and not child.get('penalty_task') \
            and 'penalty_task' in child:
        return child
    return None


def show_child_task_panel(user):
    try:
        child = get_participant_by_email(user['match_email'])
    except Exception:
        return
    if not child or 'penalty_task' not in child:
        return
    status = child.get('guess_status') or 'pending'

    if status == 'attempted_wrong' and not child.get('penalty_task') and not (user.get('dare_task') or '').strip():
        with st.container(border=True):
            st.markdown(f"### :material/notifications_active: {child.get('name')} couldn't guess you!")
            st.write("They used all 3 guesses. Write a funny task for them. "
                     "You stay secret until the Grand Reveal.")
            with st.form("assign_task_form"):
                own = st.text_area("Their penalty task", placeholder="e.g. Sing one line of a song in opera style",
                                   height=80)
                note = st.text_input("Add a cheeky note (optional, goes to Secret Chat)",
                                     placeholder="e.g. Can't wait to see this one!")
                if st.form_submit_button("Send task", icon=":material/send:", type="primary"):
                    task = own.strip()
                    if not task:
                        st.error("Write their task first.")
                    else:
                        if assign_penalty_task(child['secret_token'], task, by='santa'):
                            msg = f"Your task from your Santa: {task}"
                            if note.strip():
                                msg += f"\n\n{note.strip()}"
                            try:
                                send_message(user['secret_token'], child['secret_token'], msg, 'santa')
                            except Exception:
                                pass
                        st.success("Task sent! You stay secret until the Grand Reveal.", icon=":material/send:")
                        time.sleep(1)
                        st.rerun()
        st.markdown("---")
    elif child.get('penalty_task'):
        with st.expander(f"Task you gave {child.get('name')}", expanded=False, icon=":material/assignment:"):
            st.write(child['penalty_task'])
            if child.get('task_done'):
                st.success("They've marked it as done.", icon=":material/task_alt:")
            else:
                st.info("They ran out of guesses and have your penalty task. You stay secret until the "
                        "Grand Reveal.", icon=":material/hourglass_top:")
