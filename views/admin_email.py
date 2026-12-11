import streamlit as st
import streamlit.components.v1 as components

from modules.email_service import (
    load_email_config, missing_config, describe_config,
    send_bulk, send_test_email, preview_html, list_outbox, make_link,
)
from modules.db_service import mark_email_sent


def _label(r):
    return f"{r.get('name')} · {r.get('email')} · {r.get('location')}"


def _run_send(users, kind, app_url, cfg, track):
    bar = st.progress(0.0, text="Starting...")

    def progress(i, total, email):
        bar.progress((i - 1) / total, text=f"Sending {i} of {total}: {email}")

    def sent(user):
        if track:
            mark_email_sent(user['secret_token'], kind)

    s, f, logs, failed = send_bulk(users, kind, app_url, cfg=cfg, on_progress=progress, on_sent=sent)
    bar.progress(1.0, text="Done")
    st.session_state[f'email_failed_{kind}'] = failed
    st.session_state[f'email_result_{kind}'] = (s, f, logs)


def _show_result(kind, outbox=False):
    res = st.session_state.get(f'email_result_{kind}')
    if not res:
        return
    s, f, logs = res
    if s and outbox:
        st.warning(f"{s} email(s) saved to the demo **outbox** folder. NOTHING was sent to real inboxes.")
    elif s:
        st.success(f"Sent: {s}. Ask people to check spam/junk too.")
    if f:
        st.error(f"Failed: {f}. Open Details below for the reason.")
    if logs:
        with st.expander("Details", expanded=bool(f)):
            for line in logs:
                st.write(line)


def _estimate(n, cfg):
    secs = n * float(cfg.get("SEND_DELAY_SECONDS", 2.5))
    return f"about {max(1, round(secs / 60))} min" if secs >= 60 else f"about {int(secs)} sec"


def show_email_section(rows_view, pending_view, app_url):
    st.header(":material/mail: Emails", anchor=False)

    cfg = load_email_config()
    missing = missing_config(cfg)
    if missing:
        st.error("Email isn't set up yet. When IT gives you the mailbox, add these under `[email]` "
                 f"in secrets: **{', '.join(missing)}** (see HANDOVER.md). Everything else works without it.")
    elif cfg.get("PROVIDER") == "outbox":
        st.warning("**DEMO OUTBOX: emails are NOT sent to real inboxes.** They are saved as files in the "
                   "`outbox` folder. To send real emails, uncomment ONE `[email]` block in "
                   "`.streamlit/secrets.toml`, add the App Password, then stop the app (Ctrl+C) and start it again.")
    else:
        st.success(f"Real emails ON · {describe_config(cfg)}")

    if not app_url or "localhost" in app_url or "127.0.0.1" in app_url:
        st.warning("The **App URL** in the sidebar is localhost. Emailed links won't open on anyone's "
                   "phone. Set it to the deployed app address before sending.")

    track = bool(rows_view) and 'invite_sent_at' in rows_view[0]
    if rows_view and not track:
        st.info("Tip: run `migrations/002_email_tracking.sql` so the app remembers who was emailed "
                "and can safely resume an interrupted send.")

    labels = [":material/preview: Preview", ":material/science: Send test", ":material/send: Send game links", ":material/campaign: Lazy Santa reminder", ":material/link: Player links"]
    if cfg.get("PROVIDER") == "outbox":
        labels.append(":material/inbox: Demo outbox")
    tabs = st.tabs(labels)
    tab_prev, tab_test, tab_inv, tab_rem, tab_links = tabs[:5]

    # ---------------------------------------------------------- preview
    with tab_prev:
        kind = st.radio("Email", ["invite", "reminder"], horizontal=True, key="prev_kind",
                        format_func=lambda k: "Game links" if k == "invite" else "Lazy Santa reminder")
        components.html(preview_html(kind, base_url=app_url or "https://example.com"),
                        height=900, scrolling=True)

    # ---------------------------------------------------------- test send
    with tab_test:
        st.write("Send a sample to yourself first and check it on your **phone** (incl. dark mode).")
        to = st.text_input("Send test to", value=st.session_state.get('test_to', ''),
                           placeholder="you@aciesglobal.com")
        tkind = st.radio("Which email", ["invite", "reminder"], horizontal=True, key="test_kind",
                         format_func=lambda k: "Game links" if k == "invite" else "Lazy Santa reminder")
        if st.button("Send test email", icon=":material/send:", disabled=bool(missing) or "@" not in to):
            st.session_state['test_to'] = to
            with st.spinner("Sending..."):
                ok, logs = send_test_email(to.strip(), tkind, app_url, cfg=cfg)
            if ok and cfg.get("PROVIDER") == "outbox":
                st.warning("Saved to the demo outbox only. Not sent. See the yellow note above.")
            elif ok:
                st.session_state['test_sent'] = True
                st.success(f"Sent to {to}. Check your inbox (and spam folder).")
            else:
                st.error("Test failed: " + "; ".join(logs))

    # ---------------------------------------------------------- invites
    with tab_inv:
        not_sent = [r for r in rows_view if not r.get('invite_sent_at')] if track else rows_view
        options = [f"Not emailed yet ({len(not_sent)})", f"Everyone shown ({len(rows_view)})", "Pick people"]
        if not track:
            options = options[1:]
        who = st.radio("Send to", options, key="inv_who")

        if who.startswith("Not emailed"):
            recipients = not_sent
        elif who.startswith("Everyone"):
            recipients = rows_view
        else:
            by_label = {_label(r): r for r in rows_view}
            picked = st.multiselect("People (e.g. someone who says they didn't get it)", list(by_label))
            recipients = [by_label[p] for p in picked]

        if who.startswith("Everyone") and track and len(not_sent) < len(rows_view):
            st.warning(f"{len(rows_view) - len(not_sent)} of these were already emailed and will get it again.")

        st.caption(f"{len(recipients)} recipient(s) · {_estimate(len(recipients), cfg)} "
                   "(sent slowly on purpose so the mailbox isn't throttled). Keep this tab open.")
        confirmed = st.checkbox("I sent myself a test and it looks right", value=st.session_state.get('test_sent', False))

        if st.button(f"Send game links to {len(recipients)}", icon=":material/send:", type="primary",
                     disabled=bool(missing) or not confirmed or not recipients):
            _run_send(recipients, "invite", app_url, cfg, track)
            st.rerun()
        _show_result("invite", outbox=cfg.get("PROVIDER") == "outbox")

        failed = st.session_state.get('email_failed_invite') or []
        if failed and st.button(f"Retry the {len(failed)} that failed", icon=":material/replay:"):
            _run_send(failed, "invite", app_url, cfg, track)
            st.rerun()

    # ---------------------------------------------------------- reminders
    with tab_rem:
        if not pending_view:
            st.success("Everyone shown has submitted their clues. No reminders needed.")
        else:
            st.warning(f"{len(pending_view)} people have NOT submitted clues yet.")
            with st.expander(f"View pending list ({len(pending_view)})"):
                st.write([f"{u['name']} ({u.get('location')})" for u in pending_view])
            st.caption(_estimate(len(pending_view), cfg))
            if st.button(f"Send 'Lazy Santa' reminder to {len(pending_view)}", icon=":material/campaign:",
                         disabled=bool(missing)):
                _run_send(pending_view, "reminder", app_url, cfg, track)
                st.rerun()
            _show_result("reminder", outbox=cfg.get("PROVIDER") == "outbox")

    # ---------------------------------------------------------- player links
    with tab_links:
        st.warning("Each link logs that person in. Use this for testing or to help someone "
                   "who lost their email. Never screen-share this tab.")
        if st.toggle("Show links", key="show_links"):
            for r in rows_view:
                if r.get('secret_token'):
                    st.markdown(f"**{r.get('name')}** · {r.get('location')}  \n"
                                f"[{make_link(app_url, r['secret_token'])}]({make_link(app_url, r['secret_token'])})")

    # ---------------------------------------------------------- demo outbox
    if len(tabs) > 5:
        with tabs[5]:
            mails = list_outbox()
            if not mails:
                st.info("No emails yet. Send game links and they'll appear here (and in the `outbox` folder).")
            else:
                st.caption(f"{len(mails)} most recent emails, newest first. Links inside open the player's portal.")
                pick = st.selectbox("Email", range(len(mails)),
                                    format_func=lambda i: f"{mails[i][1]} · {mails[i][2]}")
                with open(mails[pick][3], encoding="utf-8") as f:
                    components.html(f.read(), height=900, scrolling=True)
