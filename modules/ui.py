"""
Acies Global look for the app, in light AND dark mode.

Brand colours:  Yellow #ffd966 · Grey #252525 · Dot Red #980000 · White
The base colours (background, text, buttons, sidebar, serif headings, pill
buttons) live in .streamlit/config.toml under [theme.light] and [theme.dark].
This file adds what the theme can't: the yellow/grey bar, the red full stop,
pill navigation and the task card. It reads which mode the viewer is in
(st.context.theme) so every colour it sets stays readable in both.

Icons: use Google Material icons, e.g. ":material/redeem:" in any label or
markdown, or icon=":material/redeem:" on buttons/alerts. Names: fonts.google.com/icons
"""
from html import escape

import streamlit as st

YELLOW, GREY, RED = "#ffd966", "#252525", "#980000"

PALETTES = {
    "light": dict(ink="#252525", muted="#6b6b6b", line="#e3e1db", pill="#ffffff",
                  tint="#fff7dc", dot=RED, card_shadow="0 1px 2px rgba(0,0,0,0.04)"),
    "dark": dict(ink="#f2f2f0", muted="#a9a8a3", line="#343434", pill="#1f1f1f",
                 tint="rgba(255, 217, 102, 0.10)", dot="#e06464", card_shadow="none"),
}


def theme_mode():
    """'light' or 'dark', following the viewer's device / app setting."""
    try:
        return "dark" if st.context.theme.type == "dark" else "light"
    except Exception:
        return "light"


def _css(p):
    return f"""
<style>
/* yellow + grey brand bar across the very top */
[data-testid="stHeader"]::before {{
  content: ""; position: absolute; top: 0; left: 0; right: 0; height: 6px; z-index: 2;
  background: linear-gradient(90deg, {YELLOW} 0 80%, {GREY} 80% 100%);
}}
h1, h2, h3 {{ letter-spacing: -0.01em; }}

/* main navigation (radio) -> pill tabs; the selected one is brand yellow in both modes */
div[role="radiogroup"][aria-label="Navigate:"] {{ gap: 8px; flex-wrap: wrap; }}
div[role="radiogroup"][aria-label="Navigate:"] > label {{
  border: 1px solid {p['line']}; border-radius: 999px; padding: 7px 18px; margin: 0 !important;
  background: {p['pill']}; transition: background .15s, border-color .15s;
}}
div[role="radiogroup"][aria-label="Navigate:"] > label:hover {{ border-color: {YELLOW}; }}
div[role="radiogroup"][aria-label="Navigate:"] > label:has(input:checked) {{
  background: {YELLOW}; border-color: {YELLOW};
}}
div[role="radiogroup"][aria-label="Navigate:"] > label:has(input:checked) * {{ color: {GREY} !important; font-weight: 600; }}
div[role="radiogroup"][aria-label="Navigate:"] > label > div:first-child {{ display: none; }}

/* bordered containers -> soft cards */
[data-testid="stVerticalBlockBorderWrapper"] {{ border-radius: 16px !important; box-shadow: {p['card_shadow']}; }}

/* brand pieces used by brand_title() / task_card() */
.acies-dot {{ color: {p['dot']}; }}
.acies-sub {{ color: {p['muted']}; margin-top: -4px; }}
.acies-task {{ background: {p['tint']}; border-left: 4px solid {p['dot']}; border-radius: 0 12px 12px 0;
              padding: 14px 18px; font-family: Georgia, 'Times New Roman', serif; font-size: 1.15rem;
              color: {p['ink']}; }}
.acies-big {{ text-align: center; font-family: Georgia, 'Times New Roman', serif; font-weight: 700;
             color: {p['ink']}; }}
.acies-big .acies-name {{ color: {p['dot']}; }}
</style>
"""


def apply_theme():
    st.markdown(_css(PALETTES[theme_mode()]), unsafe_allow_html=True)


def brand_title(text, subtitle=None):
    """Bold serif title ending in the Acies red full stop."""
    st.markdown(f"<h1 style='margin-bottom:0'>{escape(str(text))}<span class='acies-dot'>.</span></h1>",
                unsafe_allow_html=True)
    if subtitle:
        st.markdown(f"<p class='acies-sub'>{escape(str(subtitle))}</p>", unsafe_allow_html=True)


def task_card(text):
    """A task, in a yellow brand card."""
    st.markdown(f"<div class='acies-task'>{escape(str(text), quote=False)}</div>", unsafe_allow_html=True)


def big_reveal(label, name):
    """Large centred reveal line, e.g. 'The Secret Santa was' + name."""
    st.markdown(
        f"<div class='acies-big'><div style='font-size:1.6rem'>{escape(label)}</div>"
        f"<div class='acies-name' style='font-size:3.4rem;line-height:1.15'>{escape(str(name))}</div></div>",
        unsafe_allow_html=True)


# ---------------------------------------------------------------- "Rules & Guidelines"
RULES = [
    (":material/edit_note:", "1. Wishlist (optional)",
     "Drop a few gift ideas, or skip and let Santa surprise you. Santa may grant it... or not!"),
    (":material/redeem:", "2. Your mission",
     "In **My Mission**, reveal your Child. Write **3 clues about yourself** (hard to easy), "
     "a **victory task** and a **penalty task** for them. Then buy and give your gift."),
    (":material/search:", "3. Guess your Santa",
     "In **My Mystery** you start with clue 1. You get **3 guesses**, and each wrong guess unlocks the "
     "next clue. Guesses are saved, so refreshing won't give you more."),
    (":material/theater_comedy:", "4. Do your task",
     "Guess right: do your Santa's **victory task**. Out of guesses: do their **penalty task**. "
     "Upload a photo or video and tick it off."),
    (":material/forum:", "5. Secret Chat",
     "Message your Child or your Santa any time. Names stay hidden on both sides."),
    (":material/celebration:", "6. Grand Reveal party",
     "Your clues, guesses and tasks are replayed on the big screen, and every Santa is revealed."),
]


def _rules_body(reveal_date):
    st.markdown(f":material/event: **Reveal party:** {escape(str(reveal_date))} &nbsp;·&nbsp; "
                ":material/local_shipping: **Gifts:** online or in person")
    for row in range(0, len(RULES), 2):
        cols = st.columns(2)
        for col, (icon, title, text) in zip(cols, RULES[row:row + 2]):
            with col.container(border=True, height="stretch"):
                st.markdown(f"#### {icon} {title}")
                st.markdown(text)
    st.caption("Keep your identity secret: the magic is in the mystery!")


@st.dialog("Rules & Guidelines", width="large")
def _rules_dialog(reveal_date):
    _rules_body(reveal_date)
    if st.button("Got it, let's play!", icon=":material/check:", type="primary"):
        st.rerun()


def how_to_play_button(reveal_date="To be announced", key="how_to_play"):
    """Highlighted 'Rules & Guidelines' button. It pulses until opened once, then calms down."""
    seen = st.session_state.get("rules_seen", False)
    st.markdown(f"""
<style>
.st-key-{key} button {{ background: {YELLOW} !important; color: {GREY} !important;
  border: 1px solid {YELLOW} !important; font-weight: 600; }}
.st-key-{key} button * {{ color: {GREY} !important; }}
.st-key-{key} button p {{ white-space: nowrap; }}
.st-key-{key} button:hover {{ filter: brightness(0.95); }}
{'' if seen else f'''.st-key-{key} button {{ animation: acies-pulse 1.8s ease-out infinite; }}
@keyframes acies-pulse {{ 0% {{ box-shadow: 0 0 0 0 rgba(255,217,102,.75); }}
  70% {{ box-shadow: 0 0 0 12px rgba(255,217,102,0); }} 100% {{ box-shadow: 0 0 0 0 rgba(255,217,102,0); }} }}'''}
</style>""", unsafe_allow_html=True)
    if st.button("Rules & Guidelines", icon=":material/info:", key=key, width="stretch",
                 help="New to Secret Santa? Start here."):
        st.session_state["rules_seen"] = True
        _rules_dialog(reveal_date)
