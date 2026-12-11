import streamlit as st
import time
from datetime import date
import requests
from streamlit_lottie import st_lottie

# --- IMPORTING YOUR MODULES ---
from views.admin_view import show_admin_page
from views.phase1_wishlist import show_wishlist_page
from views.phase2_santa import show_santa_dashboard
from views.phase3_game import show_game_page
from views.chat_view import show_chat_tab
from views.reveal_view import show_grand_reveal

from modules.db_service import get_user_by_token, is_demo_mode
from modules.ui import apply_theme, brand_title, how_to_play_button
from views.phase2_santa import child_needs_task

# --- PAGE CONFIGURATION ---
st.set_page_config(
    page_title=f"Secret Santa {date.today().year}", 
    page_icon=":material/redeem:", 
    layout="centered",
    initial_sidebar_state="auto"  # open on laptops, closed on phones
)

apply_theme()

if is_demo_mode():
    st.sidebar.warning("DEMO MODE: test data is saved in `demo_data.json` (delete it to start over). "
                       "No real database is used.", icon=":material/science:")

# --- ASSETS & ANIMATIONS ---
@st.cache_data(ttl=86400, show_spinner=False)
def load_lottieurl(url):
    try:
        r = requests.get(url, timeout=5)
        return r.json() if r.status_code == 200 else None
    except: return None

# Animation: Santa flying in sleigh
LOTTIE_SANTA = "https://lottie.host/801a2f64-1629-4d93-9428-1422792e3423/8XfD7Xk39m.json" 

# --- MAIN APP LOGIC ---
TABS = [":material/redeem: My Mission", ":material/search: My Mystery", ":material/forum: Secret Chat"]

# 1. GET TOKEN FROM URL
query_params = st.query_params
token = query_params.get("token", None)

# ---------------------------------------------------------
# SCENARIO A: NO TOKEN -> ADMIN AREA
# ---------------------------------------------------------
if not token:
    # Check if Admin triggered the Grand Reveal Mode
    if st.session_state.get('reveal_mode'):
        show_grand_reveal()
        st.sidebar.divider()
        if st.sidebar.button("Exit Reveal Mode", icon=":material/arrow_back:"):
             st.session_state['reveal_mode'] = False
             st.rerun()
    else:
        show_admin_page()

# ---------------------------------------------------------
# SCENARIO B: TOKEN EXISTS -> USER AREA
# ---------------------------------------------------------
else:
    user = get_user_by_token(token)
    
    if not user:
        st.error("This link is invalid or has expired. Please contact the Admin.", icon=":material/link_off:")
    else:
        # --- 1. SIDEBAR INFO ---
        st.sidebar.markdown(f"### :material/account_circle: {user['name']}")
        st.sidebar.caption(f":material/location_on: {user['location']}")
        st.sidebar.divider()
        
        # --- 2. GAME RULES: a highlighted "Rules & Guidelines" button at the top of each page ---
        REVEAL_DATE = st.secrets.get("REVEAL_DATE", "To be announced")

        # --- 3. PHASE MANAGEMENT ---
        
        # CHECK PHASE 1: Has the user submitted a wishlist?
        if not user.get('wishlist') and not user.get('wishlist_skipped'):
            # Only snow on first load
            if 'intro_snow' not in st.session_state:
                st.snow()
                st.session_state['intro_snow'] = True
                
            lottie_santa = load_lottieurl(LOTTIE_SANTA)
            if lottie_santa: st_lottie(lottie_santa, height=200)
            
            show_wishlist_page(user)
            
        else:
            # PHASE 2 & 3: MAIN DASHBOARD
            col_title, col_help = st.columns([5, 2], vertical_alignment="center")
            with col_title:
                brand_title("Secret Santa", f"Hi {user['name'].split()[0]}, welcome to your Secret Santa dashboard")
            with col_help:
                how_to_play_button(REVEAL_DATE)

            # Santa alert on every tab: their Child is waiting for a task
            waiting_child = child_needs_task(user)
            if waiting_child:
                st.warning(f"**{waiting_child.get('name')}** couldn't guess you! "
                           "Open **My Mission** to pick their task.", icon=":material/notifications_active:")
            
            # --- NAVIGATION BAR (Replaces Tabs for Snow Effect) ---
            # We use st.radio to behave like tabs, but it allows us to trigger events on change
            selected_tab = st.radio(
                "Navigate:", 
                TABS, 
                horizontal=True,
                label_visibility="collapsed" # Hides the label text
            )
            
            # --- SNOW LOGIC ---
            # Detect if the tab changed from the last run
            if 'current_tab' not in st.session_state:
                st.session_state.current_tab = selected_tab
            
            if st.session_state.current_tab != selected_tab:
                st.session_state.current_tab = selected_tab

            st.divider()

            # --- RENDER SELECTED VIEW ---
            
            if selected_tab == TABS[0]:
                show_santa_dashboard(user)

            elif selected_tab == TABS[1]:
                # LOCK LOGIC
                if False: # Set to True to Lock, False to Unlock
                    st.info("This section is locked!", icon=":material/lock:")
                    st.write("### :material/event: The Guessing Game begins in 2 days!")
                    st.write("Use this time to chat with your Santa and Child in the Chat tab.")
                    
                    # --- NEW CINEMATIC VIEW (Full Width) ---
                    st.markdown(
                        """
                        <style>
                            /* Container to center and stretch */
                            .cinematic-container {
                                width: 100%;
                                display: block;
                                margin: 0 auto;
                                overflow: hidden; /* Hides spillover */
                                border-radius: 12px;
                                box-shadow: 0 4px 12px rgba(0,0,0,0.5);
                            }
                            
                            /* The Video/GIF itself */
                            .cinematic-video {
                                width: 100% !important;  /* Force full width */
                                height: auto;            /* Maintain aspect ratio */
                                display: block;
                                object-fit: cover;       /* Ensure it covers the space */
                            }
                        </style>

                        <div class="cinematic-container">
                            <!-- High Quality Widescreen Santa GIF -->
                            <img src="https://i.gifer.com/Ft6C.gif" class="cinematic-video">
                        </div>
                        """,
                        unsafe_allow_html=True
                    )
                    # ---------------------------
                    
                else:
                    # Unlocked Game View
                    show_game_page(user)

            elif selected_tab == TABS[2]:
                show_chat_tab(user)