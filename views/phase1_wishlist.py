import streamlit as st
from modules.ui import brand_title, how_to_play_button
import time
from modules.db_service import submit_wishlist, skip_wishlist

WISHLIST_DISCLAIMER = (
    "**Official Santa Terms & Conditions:** You may add a wishlist. Santa may read it. "
    "Santa may even grant it... or Santa may show up with a *mysterious box* that rattles "
    "suspiciously. No refunds, no exchanges."
)


def show_wishlist_page(user):
    """
    Phase 1: Optional wishlist. The user can fill it in OR skip it.
    Either choice lets them into the game; they can edit it later from 'My Mission'.
    """
    col_title, col_help = st.columns([5, 2], vertical_alignment="center")
    with col_title:
        brand_title(f"Welcome, {user['name'].split()[0]}", "Your Secret Santa mission starts here")
    with col_help:
        how_to_play_button(st.secrets.get("REVEAL_DATE", "To be announced"))
    st.markdown("### :material/edit_note: Step 1: Drop a hint to Santa... if you dare")

    st.info("The wishlist is **totally optional**. Write one, and Santa *might* grant it. "
            "Skip it, and Santa gets full creative freedom.")
    st.markdown(WISHLIST_DISCLAIMER)

    with st.container(border=True):
        st.markdown("**:material/checklist: Your wishlist**")
        st.caption("Suggestions, not orders! e.g. 'dark chocolate', 'sci-fi books', 'anything except another coffee mug'.")

        with st.form("wishlist_form"):
            wishlist_text = st.text_area("Dear Santa, I would like...", height=150)
            submitted = st.form_submit_button("Save & enter the game", icon=":material/arrow_forward:", type="primary", width="stretch")

            if submitted:
                if not wishlist_text.strip():
                    st.error("An empty wishlist? Bold. Use 'Skip' below if you really trust Santa that much.")
                else:
                    with st.spinner("Saving your preferences..."):
                        submit_wishlist(user['secret_token'], wishlist_text.strip())
                        st.success("Wish sent to the North Pole! Santa will *consider* it.", icon=":material/mark_email_read:")
                        time.sleep(1)
                        st.rerun()

    st.caption("Feeling lucky?")
    if st.button("Skip — Santa, surprise me with a mystery!", icon=":material/casino:", width="stretch"):
        skip_wishlist(user['secret_token'])
        st.rerun()
