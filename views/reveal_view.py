import streamlit as st
import time
import random
import base64
import os
from modules import db_service
from modules.ui import brand_title, big_reveal

# --- YOUR CUSTOM GIF COLLECTION ---
CHRISTMAS_GIFS = [
    "https://i.pinimg.com/originals/64/d6/68/64d668edefd478d2e854b8f85860c38d.gif",
    "https://i.pinimg.com/originals/26/4b/fd/264bfdd7c50246d9d073859d0372c4fd.gif",
    "https://media1.tenor.com/m/Ll9uXID1JlUAAAAd/santa-holiday.gif",
    "https://media1.tenor.com/m/GFM8ICHi2YcAAAAC/drunk-santa-christmas.gif",
    "https://media1.tenor.com/m/CGWT7_goYaYAAAAd/santa-christmas.gif",
    "https://media2.giphy.com/media/v1.Y2lkPTc5MGI3NjExbGR3M3EyNHc0c3Vza3lpbDhhb3dyazRlMTJhcnd2ZWJ6YjJubWwycCZlcD12MV9pbnRlcm5hbF9naWZfYnlfaWQmY3Q9Zw/2LbfRQVHs34V1Ru8Pt/giphy.gif",
    "https://media4.giphy.com/media/v1.Y2lkPTc5MGI3NjExZ2gxOWs3aWdocmV3cmllMjYzZzIzZWxnMzl4eGFmMndzdnZtbWFwciZlcD12MV9pbnRlcm5hbF9naWZfYnlfaWQmY3Q9Zw/dDUC94GA0rtcVQabVi/giphy.gif",
    "https://i.pinimg.com/originals/cd/d0/b8/cdd0b8d91e61c1ac885008bda07c2940.gif",
    "https://media1.giphy.com/media/v1.Y2lkPTZjMDliOTUyaHA2bTMxNzViMnh3cmxxeTVpZHczcWFqYnAzNThtdnpiNGdhdnFmbSZlcD12MV9pbnRlcm5hbF9naWZfYnlfaWQmY3Q9Zw/atYhTwajuBtgpwnnuZ/giphy.gif",
    "https://media1.giphy.com/media/v1.Y2lkPTZjMDliOTUyZ3ZiM29jZWplZ3JmMWhqbXZ4MWFtdjNpeHh5enp1eXV2ZTMyd3ptdiZlcD12MV9pbnRlcm5hbF9naWZfYnlfaWQmY3Q9Zw/adTkWs5OqAZaGW48h0/giphy.gif",
    "https://media4.giphy.com/media/v1.Y2lkPTZjMDliOTUyZHlua3QwOW82ZnN5ajF6eTRzZjVsNDNycGp0cTJxZWVpMGNkNGl5ayZlcD12MV9pbnRlcm5hbF9naWZfYnlfaWQmY3Q9Zw/10k8HMhtzzk73W/giphy.gif",
    "https://media2.giphy.com/media/v1.Y2lkPTZjMDliOTUyb3dkd3YwN2FwZmg0Ym9scGpvY2x0c3BlNndlcXl5MGlwOXFzODZzeiZlcD12MV9pbnRlcm5hbF9naWZfYnlfaWQmY3Q9Zw/SqFuGemni7Bynbl11F/giphy.gif",
    "https://media4.giphy.com/media/v1.Y2lkPTZjMDliOTUyeDN1YnhvZ2d2ejBxMzNnd3Z0bnFibjBpcTF5ODR2MDBpbnozYTJvYSZlcD12MV9pbnRlcm5hbF9naWZfYnlfaWQmY3Q9Zw/IZek2g6kKZ8AXnAsUJ/giphy.gif"
]

# --- SOUND HELPERS ---
_HERE = os.path.dirname(os.path.abspath(__file__))
JINGLE_FILE = os.path.join(_HERE, "jingle.mp3")
REVEAL_FILE = os.path.join(_HERE, "reveal.mp3")

def play_jingle():
    try:
        if os.path.exists(JINGLE_FILE):
            with open(JINGLE_FILE, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
                st.markdown(f'<audio autoplay style="display:none;"><source src="data:audio/mp3;base64,{b64}" type="audio/mp3"></audio>', unsafe_allow_html=True)
    except: pass

def play_reveal_sound():
    try:
        if os.path.exists(REVEAL_FILE):
            with open(REVEAL_FILE, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
                st.markdown(f'<audio autoplay style="display:none;"><source src="data:audio/mp3;base64,{b64}" type="audio/mp3"></audio>', unsafe_allow_html=True)
    except: pass

def show_grand_reveal():
    brand_title("The Grand Reveal", "Secret Santa · reveal party")

    # ==========================================
    # 1. SECURITY & LOCATION SELECTION
    # ==========================================
    if 'reveal_authenticated' not in st.session_state:
        st.session_state.reveal_authenticated = False
        st.session_state.reveal_location = None

    if not st.session_state.reveal_authenticated:
        col1, col2 = st.columns(2)
        with col1:
            # RANDOM GIF
            st.image(random.choice(CHRISTMAS_GIFS), width="stretch") 
        
        with col2:
            st.info("Restricted area: event admins only", icon=":material/lock:")
            try:
                rows = db_service.init_supabase().table('participants').select("location").execute().data or []
                locations = sorted({r['location'] for r in rows if r.get('location')}) or ["Bangalore", "Chennai"]
            except Exception:
                locations = ["Bangalore", "Chennai"]
            location = st.selectbox("Select Location", locations)
            password = st.text_input("Event Password", type="password")
            
            if st.button("Enter event mode", icon=":material/lock_open:", type="primary"):
                play_jingle()
                secret_key = f"REVEAL_PASS_{location.upper()}"
                correct_pass = st.secrets.get(secret_key)
                if not correct_pass:
                    st.error(f"Password for {location} isn't set. Add {secret_key} to secrets.")
                elif password == correct_pass:
                    st.session_state.reveal_authenticated = True
                    st.session_state.reveal_location = location
                    st.success(f"Welcome to {location} Reveal!")
                    time.sleep(1)
                    st.rerun()   # must be outside any try/except: it works by raising
                else:
                    st.error("Wrong password!", icon=":material/error:")
        return

    # ==========================================
    # 2. THE REVEAL DASHBOARD
    # ==========================================
    
    supabase = db_service.init_supabase()
    loc = st.session_state.reveal_location
    # Always read fresh from the DB (it's quick), so people saved / guesses made
    # after Reveal Mode was opened show up immediately.
    try:
        resp = supabase.table('participants').select("*").eq('location', loc).execute()
        participants = sorted(resp.data or [], key=lambda p: (p.get('name') or '').lower())
    except Exception as e:
        st.error(f"Could not load participants: {e}")
        return

    if not participants:
        st.warning(f"No participants found for **{loc}** yet.")
        st.markdown("- Go back (**Exit Reveal Mode**) → Admin → upload the list → **Generate** → **Save**.\n"
                    "- Check this is the right location.")
        if st.button("Check again", icon=":material/refresh:"):
            st.rerun()
        return

    # SIDEBAR
    names_list = [p['name'] for p in participants]
    revealed = st.session_state.setdefault('revealed_names', set())

    st.sidebar.caption("Pairs were assigned randomly when the Admin generated them. "
                       "This only chooses whose reveal to show on screen next.")
    if st.sidebar.button("Random next person", icon=":material/casino:", type="primary"):
        remaining = [n for n in names_list if n not in revealed] or names_list
        st.session_state['reveal_pick'] = random.choice(remaining)
        st.rerun()
    if st.session_state.get('reveal_pick') not in ["Select"] + names_list:
        st.session_state['reveal_pick'] = "Select"
    # NOTE: keep the option labels fixed. Changing them (e.g. adding a tick) makes Streamlit
    # treat it as a new widget and reset it to "Select" (the bug seen after the countdown).
    selected_name = st.sidebar.selectbox(
        "Whose reveal is next?", ["Select"] + names_list, key='reveal_pick')
    done = [n for n in names_list if n in revealed]
    st.sidebar.caption(f"Revealed {len(done)} of {len(names_list)}"
                       + (f": {', '.join(done)}" if done else ""))
    
    if st.sidebar.button("Reset journey", icon=":material/restart_alt:"):
        play_jingle()
        st.session_state.reveal_step = 0
        st.rerun()

    if selected_name == "Select":
        st.info(f"Welcome to the **{st.session_state.reveal_location}** edition!", icon=":material/location_on:")
        st.write("Select a person to start.")
        # RANDOM GIF
        st.image(random.choice(CHRISTMAS_GIFS), width="stretch")
        return

    person = next(p for p in participants if p['name'] == selected_name)

    # The clues, dare and bonus for this Child were written by their SANTA,
    # i.e. the row whose match_email is this person's email.
    santa = next((p for p in participants
                  if (p.get('match_email') or '').lower() == (person.get('email') or '').lower()), None)
    if santa is None:
        st.error(f"Could not find the Secret Santa for {person['name']}.")
        return

    def filled(value, missing="*(their Santa never submitted this)*"):
        return value if value not in (None, "", "None") else missing

    # Start from step 0 whenever a different person is picked
    if st.session_state.get('reveal_person') != person.get('email'):
        st.session_state.reveal_person = person.get('email')
        st.session_state.reveal_step = 0
        st.session_state.clue_count = 1

    if 'reveal_step' not in st.session_state:
        st.session_state.reveal_step = 0

    # --- HEADER ---
    st.markdown(f"<h2 style='text-align:center;margin-bottom:0'>{person['name']}<span class='acies-dot'>.</span></h2>"
                "<p class='acies-sub' style='text-align:center'>Now revealing</p>", unsafe_allow_html=True)
    st.progress(st.session_state.reveal_step * 20)

    # --- STEP 0: START ---
    if st.session_state.reveal_step == 0:
        st.write("### :material/flag: The journey begins")
        st.write(f"Let's see if **{person['name']}** figured it out...")
        
        if st.button("Start clue reveal", icon=":material/search:", type="primary"):
            play_jingle()
            st.session_state.reveal_step = 1
            st.session_state.clue_count = 1
            st.rerun()

    # --- STEP 1: THE CLUES (ONE BY ONE) ---
    elif st.session_state.reveal_step == 1:
        st.write("### :material/extension: The clues")
        
        col_clues, col_gif = st.columns([2, 1])
        
        with col_clues:
            with st.container(border=True):
                st.markdown(f"**1. (Hard):** {filled(santa.get('clue_1'))}")
                
                if st.session_state.clue_count >= 2:
                    st.divider()
                    st.markdown(f"**2. (Medium):** {filled(santa.get('clue_2'))}")
                
                if st.session_state.clue_count >= 3:
                    st.divider()
                    st.markdown(f"**3. (Easy):** {filled(santa.get('clue_3'))}")
        
        with col_gif:
            # THIS CHANGES EVERY TIME 'RERUN' IS CALLED
            st.image(random.choice(CHRISTMAS_GIFS), caption="The suspense is building...", width="stretch")

        st.markdown("---")
        
        # BUTTON LOGIC
        if st.session_state.clue_count < 3:
            if st.button("Reveal next clue", icon=":material/arrow_forward:", type="primary"):
                play_jingle()
                st.session_state.clue_count += 1
                st.rerun() # Rerunning changes the GIF above!
        else:
            st.info("MC: 'Do you know who it is??'", icon=":material/mic:")
            if st.button("Check their guess", icon=":material/fact_check:", type="primary"):
                play_jingle()
                st.session_state.reveal_step = 2
                st.rerun()

    # --- STEP 2: THE GUESS STATUS ---
    elif st.session_state.reveal_step == 2:
        st.write("### :material/fact_check: Their guess")
        status = person.get('guess_status') or 'pending'
        used = person.get('guess_attempts') or 0
        if used:
            st.caption(f"Guesses used: {used}")
        
        if status == 'correct' or status == 'attempted_correct':
            st.success(f"YES! {person['name']} guessed CORRECTLY!", icon=":material/celebration:")
            st.balloons()
            st.markdown(f"**Victory Task:** {filled(santa.get('bonus_task'))}")
            if st.button("Go to the reveal", icon=":material/arrow_forward:", type="primary"):
                play_jingle()
                st.session_state.reveal_step = 4
                st.rerun()
        else:
            if status == 'pending' and not used:
                st.error(f"{person['name']} never made a guess!", icon=":material/bedtime:")
            else:
                st.error("OOPS! They guessed WRONG!", icon=":material/close:")
            st.markdown(f"**The Penalty was:** {filled(person.get('penalty_task') or santa.get('dare_task'))}")
            if person.get('task_done'):
                st.success("They marked the task as done!", icon=":material/task_alt:")
            elif person.get('penalty_task'):
                st.error("Task NOT done yet!", icon=":material/pending:")
            if st.button("Check for proof", icon=":material/photo_camera:", type="primary"):
                play_jingle()
                st.session_state.reveal_step = 3
                st.rerun()

    # --- STEP 3: THE PENALTY CHECK ---
    elif st.session_state.reveal_step == 3:
        st.write("### :material/theater_comedy: The penalty phase")
        proof_url = person.get('dare_proof_url')
        
        if proof_url and "http" in proof_url:
            st.success("Proof found!", icon=":material/task_alt:")
            st.link_button("Open proof video", proof_url, icon=":material/play_circle:")
        elif proof_url:
            st.success("Proof was submitted via the Google Form!", icon=":material/task_alt:")
            st.caption("Open the Google Form responses to play it.")
        else:
            st.warning("NO PROOF FOUND!", icon=":material/warning:")
            st.markdown("## :material/mic: DO IT LIVE!")
            st.error(f"User must perform: **{filled(person.get('penalty_task') or santa.get('dare_task'))}** right now!")
            # Use random gif here too
            st.image(random.choice(CHRISTMAS_GIFS), width=300) 
        
        st.markdown("---")
        if st.button("Enough torture... reveal the Santa!", icon=":material/celebration:", type="primary"):
            play_jingle()
            st.session_state.reveal_step = 4
            st.rerun()

    # --- STEP 4: THE COUNTDOWN ---
    elif st.session_state.reveal_step == 4:
        placeholder = st.empty()
        for i in range(3, 0, -1):
            placeholder.markdown(f"<div class='acies-big' style='font-size:110px'>{i}</div>", unsafe_allow_html=True)
            time.sleep(1)
        
        st.session_state.reveal_step = 5
        st.session_state.setdefault('revealed_names', set()).add(person['name'])
        st.rerun()

    # --- STEP 5: THE BIG REVEAL ---
    elif st.session_state.reveal_step == 5:
        st.session_state.setdefault('revealed_names', set()).add(person['name'])
        play_reveal_sound() 
        st.balloons()
        
        big_reveal("The Secret Santa was...", santa['name'])
        
        st.image(random.choice(CHRISTMAS_GIFS), width="stretch") 
        
        st.markdown("---")
        if st.button("Pick next person", icon=":material/skip_next:", type="primary"):
            play_jingle()
            st.session_state.reveal_step = 0
            st.rerun()
            st.rerun()