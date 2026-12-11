"""
Run from the project root:   python -m pytest tests -q
No real Supabase or email is touched: the DB is an in-memory fake.
"""
import os
import sys
from collections import Counter

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from modules.pairing_logic import generate_matches, validate_matches  # noqa: E402
from modules import game_logic as gl  # noqa: E402
from modules.fake_supabase import FakeSupabase  # noqa: E402


# ----------------------------------------------------------------- pairing
def make_df(n_blr, n_che=0):
    rows = [dict(EmpID=f"B{i}", EmpName=f"Blr {i}", EmpMail=f"b{i}@acies.com", Location="Bangalore")
            for i in range(n_blr)]
    rows += [dict(EmpID=f"C{i}", EmpName=f"Che {i}", EmpMail=f"c{i}@acies.com", Location=" chennai ")
             for i in range(n_che)]
    return pd.DataFrame(rows)


@pytest.mark.parametrize("n", [2, 3, 4, 5, 10, 11, 57, 250])
def test_pairs_valid_for_odd_even_and_large(n):
    for _ in range(30):
        m, errs = generate_matches(make_df(n, n + 1))
        assert errs == []
        assert validate_matches(m) == []
        assert len(m) == 2 * n + 1
        assert not (m['email'] == m['match_email']).any()
        assert Counter(m['email']).most_common(1)[0][1] == 1
        assert Counter(m['match_email']).most_common(1)[0][1] == 1
        assert (m['location'] == m['match_location']).all()


def test_each_location_is_one_single_circle():
    m, _ = generate_matches(make_df(30))
    nxt = dict(zip(m['email'], m['match_email']))
    start = m['email'].iloc[0]
    seen, cur = set(), start
    while cur not in seen:
        seen.add(cur); cur = nxt[cur]
    assert len(seen) == 30  # one loop through everybody, no small sub-loops


def test_shuffle_actually_randomises():
    seen = {tuple(generate_matches(make_df(6))[0]['match_email']) for _ in range(50)}
    assert len(seen) > 10


def test_location_case_and_spaces_are_merged():
    df = make_df(3)
    df.loc[0, 'Location'] = ' bangalore'
    m, errs = generate_matches(df)
    assert errs == [] and set(m['location']) == {'Bangalore'}


def test_rejects_duplicates_blanks_bad_emails_and_singletons():
    df = make_df(4)
    df.loc[1, 'EmpMail'] = 'B0@ACIES.com'          # duplicate (case-insensitive)
    _, errs = generate_matches(df)
    assert any('Duplicate emails' in e for e in errs)

    df = make_df(4); df.loc[2, 'EmpName'] = ''
    assert any("'empname' is empty" in e for e in generate_matches(df)[1])

    df = make_df(4); df.loc[2, 'EmpMail'] = 'not-an-email'
    assert any('Invalid email' in e for e in generate_matches(df)[1])

    m, errs = generate_matches(make_df(4, 1))
    assert m is None and any("only 1 employee" in e for e in errs)

    _, errs = generate_matches(pd.DataFrame({'name': ['x']}))
    assert 'missing columns' in errs[0]


def test_late_batch_rejects_people_already_in_game():
    _, errs = generate_matches(make_df(3), existing_emails=['b1@acies.com'])
    assert any('already in the game' in e for e in errs)


# ----------------------------------------------------------------- guess rules
def test_guess_rules():
    u = {'guess_attempts': 0, 'guess_status': 'pending'}
    assert gl.visible_clue_count(u) == 1
    o = gl.evaluate_guess(u, 'x@a.com', 'santa@a.com')
    assert o['guess_status'] == 'pending' and o['guess_attempts'] == 1 and o['guesses_left'] == 2

    u = {'guess_attempts': 2, 'guess_status': 'pending'}
    assert gl.visible_clue_count(u) == 3
    assert gl.evaluate_guess(u, 'x@a.com', 'santa@a.com')['guess_status'] == 'attempted_wrong'
    assert gl.evaluate_guess(u, 'SANTA@a.com ', 'santa@a.com')['guess_status'] == 'attempted_correct'

    with pytest.raises(ValueError):
        gl.evaluate_guess({'guess_attempts': 3, 'guess_status': 'pending'}, 'a', 'b')
    with pytest.raises(ValueError):
        gl.evaluate_guess({'guess_attempts': 0, 'guess_status': 'attempted_wrong'}, 'a', 'b')
    assert gl.can_guess({'guess_attempts': None, 'guess_status': None})  # legacy NULLs


# ----------------------------------------------------------------- full app (Streamlit AppTest)
PEOPLE = ['Asha', 'Bala', 'Chitra', 'Dev']   # chain: Asha->Bala->Chitra->Dev->Asha


@pytest.fixture
def fake(monkeypatch):
    import requests
    import modules.db_service as dbs
    fake = FakeSupabase()
    for i, n in enumerate(PEOPLE):
        child = PEOPLE[(i + 1) % 4]
        fake.table('participants').insert({
            'emp_id': str(i), 'name': n, 'email': f'{n.lower()}@acies.com', 'location': 'Bangalore',
            'match_name': child, 'match_email': f'{child.lower()}@acies.com', 'match_location': 'Bangalore',
            'secret_token': f'tok-{n.lower()}', 'wishlist': 'books', 'clues_submitted': True,
            'clue_1': f'{n} clue one', 'clue_2': f'{n} clue two', 'clue_3': f'{n} clue three',
            'dare_task': f'{n} dare', 'bonus_task': f'{n} bonus',
        }).execute()
    monkeypatch.setattr(dbs, 'init_supabase', lambda: fake)
    monkeypatch.setattr(requests, 'get', lambda *a, **k: (_ for _ in ()).throw(RuntimeError('offline')))
    return fake


def open_page(token=None, session=None):
    """A brand-new AppTest == a brand-new browser session (i.e. a page refresh)."""
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(os.path.join(ROOT, 'app.py'), default_timeout=30)
    at.secrets['ADMIN_PASSWORD'] = 'pw'
    if token:
        at.query_params['token'] = token
    for k, v in (session or {}).items():
        at.session_state[k] = v
    at.run()
    assert not at.exception, at.exception
    return at


def go_to_mystery(at):
    at.radio[0].set_value(":material/search: My Mystery").run()
    assert not at.exception, at.exception
    return at


def guess(at, email):
    box = [s for s in at.selectbox if s.label == "I think my Santa is..."][0]
    box.set_value(email)
    [b for b in at.button if b.label == "Submit guess"][0].click()
    at.run()
    assert not at.exception, at.exception
    return at


def row(fake, name):
    return next(r for r in fake.db['participants'] if r['name'] == name)


def page_text(at):
    return " ".join(str(e.value) for e in list(at.markdown) + list(at.error) + list(at.success)
                    + list(at.info) + list(at.warning) + list(at.caption))


def test_refresh_cannot_reset_guesses(fake):
    # Bala's Santa is Asha. Bala guesses wrong three times, REFRESHING between each guess.
    for n, wrong in enumerate(['chitra@acies.com', 'dev@acies.com']):
        at = go_to_mystery(open_page('tok-bala'))
        guess(at, wrong)
        assert row(fake, 'Bala')['guess_attempts'] == n + 1

    at = go_to_mystery(open_page('tok-bala'))           # refresh
    txt = page_text(at)
    assert 'Asha clue three' in txt                        # all 3 clues unlocked after 2 misses
    assert '1 of 3' in at.get('progress')[0].proto.text      # progress bar label
    # Already-tried names are removed from the dropdown
    box = [s for s in at.selectbox if s.label == "I think my Santa is..."][0]
    assert 'chitra@acies.com' not in box.options and 'dev@acies.com' not in box.options

    # 3rd guess: the only names left are Asha (right) — so force a wrong one via the logic layer
    # by temporarily faking a stale page: submit an old option directly.
    import modules.db_service as dbs
    fresh = dbs.get_user_by_token('tok-bala')
    out = gl.evaluate_guess(fresh, 'chitra@acies.com', 'asha@acies.com')
    assert dbs.record_guess('tok-bala', out, 'chitra@acies.com', 'Chitra', fresh['guess_history'])
    assert row(fake, 'Bala')['guess_status'] == 'attempted_wrong'

    # Out of guesses: no guess form; the penalty Asha wrote is given straight away
    at = go_to_mystery(open_page('tok-bala'))
    assert not [s for s in at.selectbox if s.label == "I think my Santa is..."]
    assert row(fake, 'Bala')['penalty_task'] == 'Asha dare'
    for _ in range(2):                                        # refreshing changes nothing
        at = go_to_mystery(open_page('tok-bala'))
        assert not [s for s in at.selectbox if s.label == "I think my Santa is..."]
        assert 'Asha dare' in page_text(at)
    assert row(fake, 'Bala')['guess_attempts'] == 3 and row(fake, 'Bala')['penalty_task'] == 'Asha dare'


def test_stale_double_submit_is_rejected(fake):
    import modules.db_service as dbs
    stale = dbs.get_user_by_token('tok-dev')               # two tabs read the same row
    o1 = gl.evaluate_guess(stale, 'asha@acies.com', 'chitra@acies.com')
    o2 = gl.evaluate_guess(stale, 'bala@acies.com', 'chitra@acies.com')
    assert dbs.record_guess('tok-dev', o1, 'asha@acies.com', 'Asha', [])
    assert not dbs.record_guess('tok-dev', o2, 'bala@acies.com', 'Bala', [])  # second tab loses
    assert row(fake, 'Dev')['guess_attempts'] == 1


def test_correct_guess_on_second_try(fake):
    at = go_to_mystery(open_page('tok-chitra'))            # Chitra's Santa is Bala
    assert 'Bala clue two' not in page_text(at)             # only clue 1 at start
    guess(at, 'dev@acies.com')
    assert 'Bala clue two' in page_text(at)
    guess(at, 'bala@acies.com')
    r = row(fake, 'Chitra')
    assert r['guess_status'] == 'attempted_correct' and r['guess_attempts'] == 2
    assert 'Bala bonus' in page_text(go_to_mystery(open_page('tok-chitra')))


def test_wishlist_is_optional(fake):
    row(fake, 'Dev')['wishlist'] = None
    at = open_page('tok-dev')
    [b for b in at.button if b.label.startswith("Skip")][0].click()
    at.run()
    assert row(fake, 'Dev')['wishlist_skipped'] is True
    assert 'welcome to your Secret Santa dashboard' in page_text(at)
    # Dev's Santa (Chitra) sees that Dev wants a surprise
    assert 'surprised' in page_text(open_page('tok-chitra'))


def test_reveal_shows_the_real_santa(fake):
    at = open_page(session={'reveal_mode': True, 'reveal_authenticated': True,
                            'reveal_location': 'Bangalore'})
    at.sidebar.selectbox[0].set_value('Dev').run()
    [b for b in at.button if b.label == "Start clue reveal"][0].click().run()
    assert 'Chitra clue one' in page_text(at)               # Dev's clues come from Chitra
    at.session_state['reveal_step'] = 5
    at.run()
    html = page_text(at)
    assert "acies-name' style='font-size:3.4rem;line-height:1.15'>Chitra<" in html and '>Asha<' not in html   # Asha is Dev's CHILD, not Santa


def test_admin_generate_and_save_new_event(fake):
    at = open_page()
    at.sidebar.text_input[0].set_value('pw').run()
    assert any('Admin Access Granted' in s.value for s in at.success)
    # Upload can't be simulated in AppTest; exercise the same functions the buttons call
    import modules.db_service as dbs
    m, errs = generate_matches(make_df(5, 3))
    assert not errs
    saved = dbs.init_game_db(m)
    assert len(saved) == 8 and len(fake.db['participants']) == 8
    assert all(r['secret_token'] for r in saved)


def test_accepts_the_hr_excel_headers():
    # Same layout as the final HR sheet: '#', 'First Name', 'Email ID', ' Location' with leading spaces
    df = pd.DataFrame({'#': ['1', '2', '3', '4', '5'],
                       'First Name': ['A', 'B ', 'C', 'D', 'E'],
                       'Email ID': [f'{x}@aciesglobal.com' for x in 'abcde'],
                       'Location': [' Bangalore', ' Bangalore', ' Bangalore', ' Chennai', ' Chennai']})
    m, errs = generate_matches(df)
    assert errs == [] and len(m) == 5
    assert set(m['location']) == {'Bangalore', 'Chennai'}
    assert 'B' in set(m['name'])  # names trimmed


# ----------------------------------------------------------------- emails
import smtplib  # noqa: E402
from modules import email_service as es  # noqa: E402
from modules.email_templates import build_invite_email  # noqa: E402

SMTP_CFG = {'email': {'PROVIDER': 'smtp', 'SMTP_HOST': 'smtp.office365.com', 'SMTP_PORT': 587,
                      'SENDER': 'secretsanta@aciesglobal.com', 'SMTP_PASS': 'x', 'SEND_DELAY_SECONDS': 0}}
GRAPH_CFG = {'email': {'PROVIDER': 'graph', 'SENDER': 'secretsanta@aciesglobal.com', 'TENANT_ID': 't',
                       'CLIENT_ID': 'c', 'CLIENT_SECRET': 's', 'SEND_DELAY_SECONDS': 0}}
USERS = [{'name': f'P{i}', 'email': f'p{i}@aciesglobal.com', 'secret_token': f't{i}'} for i in range(4)]


class FakeSMTP:
    sent, logins, fail_once_for = [], [], set()

    def __init__(self, host, port, timeout=None):
        self.host = host

    def ehlo(self): pass
    def starttls(self): pass
    def quit(self): pass

    def login(self, u, p):
        FakeSMTP.logins.append(u)

    def sendmail(self, frm, to, msg):
        if to[0] in FakeSMTP.fail_once_for:
            FakeSMTP.fail_once_for.discard(to[0])
            raise smtplib.SMTPServerDisconnected("dropped")
        if to[0] == 'bad@aciesglobal.com':
            raise smtplib.SMTPRecipientsRefused({to[0]: (550, b'no such user')})
        FakeSMTP.sent.append((frm, to[0], msg))


@pytest.fixture
def fake_smtp(monkeypatch):
    FakeSMTP.sent, FakeSMTP.logins, FakeSMTP.fail_once_for = [], [], set()
    monkeypatch.setattr(smtplib, 'SMTP', FakeSMTP)
    return FakeSMTP


def test_invite_template_content():
    subject, html, text = build_invite_email({'name': 'Atharv <b>'}, 'https://app/?token=abc')
    assert subject == "🤶 Your Secret Mission Begins!"
    assert 'Dear Atharv &lt;b&gt;,' in html                    # names are escaped
    assert 'https://app/?token=abc' in html and 'https://app/?token=abc' in text
    assert 'Enter Secret Santa Portal' in html and 'three guesses' in html and '(optional)' in html
    assert '₹' not in html + text and 'budget' not in (html + text).lower()   # no budget limit
    assert 'linear-gradient' not in html                       # dark-mode safe: solid colours only
    assert '#ffd966' in html and '#252525' in html and '#980000' in html   # Acies brand colours
    assert 'cid:company_logo' in html


def test_config_and_legacy_gmail_fallback():
    cfg = es.load_email_config(SMTP_CFG)
    assert es.missing_config(cfg) == [] and cfg['SMTP_USER'] == 'secretsanta@aciesglobal.com'
    legacy = es.load_email_config({'GMAIL_USER': 'a@gmail.com', 'GMAIL_PASS': 'p'})
    assert legacy['SMTP_HOST'] == 'smtp.gmail.com' and es.missing_config(legacy) == []
    assert es.missing_config(es.load_email_config({})) == ['SENDER', 'SMTP_HOST', 'SMTP_PASS']
    assert es.missing_config(es.load_email_config({'email': {'PROVIDER': 'graph'}})) == \
        ['SENDER', 'TENANT_ID', 'CLIENT_ID', 'CLIENT_SECRET']
    preset = es.load_email_config({'email': {'SMTP_PRESET': 'office365', 'SENDER': 'a@b.c', 'SMTP_PASS': 'p'}})
    assert preset['SMTP_HOST'] == 'smtp.office365.com'


def test_smtp_bulk_send_reconnects_and_continues_after_failure(fake_smtp):
    users = USERS + [{'name': 'Bad', 'email': 'bad@aciesglobal.com', 'secret_token': 'tb'},
                     {'name': 'NoToken', 'email': 'nt@aciesglobal.com'}]
    fake_smtp.fail_once_for = {'p2@aciesglobal.com'}          # connection drop mid-batch
    marked = []
    s, f, logs, failed = es.send_bulk(users, 'invite', 'https://santa.app/?x=1',
                                      cfg=es.load_email_config(SMTP_CFG), on_sent=lambda u: marked.append(u['email']),
                                      sleep=lambda _: None)
    assert s == 4 and f == 2
    assert {u['email'] for u in failed} == {'bad@aciesglobal.com', 'nt@aciesglobal.com'}
    assert marked == [u['email'] for u in USERS]
    assert len(fake_smtp.logins) == 2                          # reconnected once
    frm, to, raw = fake_smtp.sent[0]
    import email as _email
    from email.header import decode_header, make_header
    msg = _email.message_from_string(raw)
    parts = {p.get_content_type(): p for p in msg.walk()}
    html = parts['text/html'].get_payload(decode=True).decode()
    text = parts['text/plain'].get_payload(decode=True).decode()
    assert 'https://santa.app/?token=t0' in html and 'https://santa.app/?token=t0' in text
    assert parts['image/png']['Content-ID'] == '<company_logo>'   # logo attached inline
    assert str(make_header(decode_header(msg['From']))).startswith('Secret Santa')
    assert to == 'p0@aciesglobal.com' and frm == 'secretsanta@aciesglobal.com'


def test_not_configured_sends_nothing(fake_smtp):
    s, f, logs, failed = es.send_bulk(USERS, 'invite', 'https://x', cfg=es.load_email_config({}))
    assert s == 0 and f == 4 and 'not configured' in logs[0] and not fake_smtp.sent


class FakeResp:
    def __init__(self, code, data=None, headers=None):
        self.status_code, self._d, self.headers, self.text = code, data or {}, headers or {}, ''

    def json(self):
        return self._d


def test_graph_send_refreshes_expired_token(monkeypatch):
    calls = []
    sends = iter([FakeResp(401), FakeResp(202), FakeResp(202), FakeResp(202), FakeResp(202)])

    def post(url, **kw):
        calls.append(url)
        if 'oauth2' in url:
            return FakeResp(200, {'access_token': f'tok{len(calls)}', 'expires_in': 3600})
        assert kw['json']['message']['attachments'][0]['contentId'] == 'company_logo'
        return next(sends)

    monkeypatch.setattr(es.requests, 'post', post)
    s, f, logs, _ = es.send_bulk(USERS, 'invite', 'https://santa.app', cfg=es.load_email_config(GRAPH_CFG),
                                 sleep=lambda _: None)
    assert s == 4 and f == 0, logs
    assert sum('oauth2' in c for c in calls) == 2              # initial login + one refresh after 401
    assert sum('sendMail' in c for c in calls) == 5


def test_admin_page_with_email_section_renders(fake):
    at = open_page()
    at.secrets['email'] = SMTP_CFG['email']
    at.run()
    at.sidebar.text_input[0].set_value('pw').run()
    assert not at.exception, at.exception
    tabs = [t.label for t in at.tabs]
    assert ":material/send: Send game links" in tabs and ":material/science: Send test" in tabs
    assert any('localhost' in w.value for w in at.warning)     # warns about localhost links


def test_lazy_santa_reminder_keeps_last_years_copy():
    from modules.email_templates import build_reminder_email
    subject, html, text = build_reminder_email({'name': 'Sashidhar Ambati'}, 'https://app/?token=x')
    assert subject == "⚠️ Action Required: Your Secret Identity is at Risk!"
    assert 'Dear Lazy Santa Sashidhar Ambati,' in html
    assert 'The Lazy Santa is actually Sashidhar Ambati!' in html and 'Submit Clues Immediately' in html
    assert 'https://app/?token=x' in text


def test_reveal_loads_fresh_data_and_random_pick(fake):
    saved = list(fake.db['participants'])
    fake.db['participants'].clear()
    at = open_page(session={'reveal_mode': True, 'reveal_authenticated': True, 'reveal_location': 'Bangalore'})
    assert any('No participants found' in w.value for w in at.warning), (at.exception, [w.value for w in at.warning], [m.value for m in at.markdown][:5])
    fake.db['participants'].extend(saved)                  # admin saves pairs while reveal is open
    at.run()
    assert set(at.sidebar.selectbox[0].options) == {'Select', *PEOPLE}
    [b for b in at.sidebar.button if 'Random next person' in b.label][0].click().run()
    assert at.sidebar.selectbox[0].value in PEOPLE


def test_repeat_guess_from_stale_tab_is_not_counted(fake):
    tab1 = go_to_mystery(open_page('tok-bala'))
    tab2 = go_to_mystery(open_page('tok-bala'))          # second tab opened before any guess
    guess(tab1, 'chitra@acies.com')
    assert row(fake, 'Bala')['guess_attempts'] == 1
    guess(tab2, 'chitra@acies.com')                        # stale tab still lists Chitra
    assert row(fake, 'Bala')['guess_attempts'] == 1        # not counted again
    txt = page_text(tab2)
    assert 'already guessed' in txt or 'Pick a name' in txt   # either way: no guess used


def test_task_picker_rules():
    from modules import tasks
    import random as _r
    assert tasks.resolve(tasks.PICK_PROMPT, '', tasks.PENALTY_TASKS) is None
    assert tasks.resolve(tasks.PENALTY_TASKS[3], '', tasks.PENALTY_TASKS) == tasks.PENALTY_TASKS[3]
    assert tasks.resolve(tasks.PENALTY_TASKS[3], '  Do a cartwheel ', tasks.PENALTY_TASKS) == 'Do a cartwheel'
    assert tasks.resolve(tasks.RANDOM_CHOICE, '', tasks.PENALTY_TASKS, rng=_r.Random(1)) in tasks.PENALTY_TASKS
    assert tasks.pick_penalty_task('tok-x') == tasks.pick_penalty_task('tok-x')
    assert len(set(tasks.PENALTY_TASKS)) == len(tasks.PENALTY_TASKS) == 15


def _out_of_guesses(fake, name):
    row(fake, name).update(guess_attempts=3, guess_status='attempted_wrong')


def test_penalty_written_by_santa_is_given_straight_away_and_santa_stays_secret(fake):
    _out_of_guesses(fake, 'Bala')                            # Bala's Santa is Asha, who wrote 'Asha dare'
    bala = go_to_mystery(open_page('tok-bala'))
    txt = page_text(bala)
    assert row(fake, 'Bala')['penalty_task'] == 'Asha dare'   # no waiting for the Santa
    assert 'Asha dare' in txt and 'Grand Reveal' in txt
    assert 'Asha' not in txt.replace('Asha dare', '')         # the Santa's name is NOT shown
    assert not [b for b in bala.button if 'Reveal my Santa' in b.label]
    assert not row(fake, 'Bala').get('santa_notified_at')     # no "needs a task" email / alert
    asha = open_page('tok-asha')
    assert not any('couldn' in w.value for w in asha.warning)  # Santa isn't asked to do anything

    [c for c in bala.checkbox if 'completed my task' in c.label][0].check()
    [b for b in bala.button if b.label == 'Submit & Finish Game'][0].click().run()
    r = row(fake, 'Bala')
    assert r['task_done'] and r['game_completed'] and r['guess_status'] == 'failed'
    txt = page_text(go_to_mystery(open_page('tok-bala')))
    assert 'Asha' not in txt.replace('Asha dare', '')         # still secret after finishing

def test_older_game_without_penalty_santa_writes_it(fake):
    row(fake, 'Asha')['dare_task'] = ''                      # Santa launched before penalty tasks existed
    _out_of_guesses(fake, 'Bala')
    bala = go_to_mystery(open_page('tok-bala'))
    assert any("hasn't written your task" in i.value for i in bala.info)
    asha = open_page('tok-asha')
    assert not [r for r in asha.radio if 'list' in (r.label or '')]   # no task list any more
    [t for t in asha.text_area if t.label == 'Their penalty task'][0].input('Do a cartwheel')
    [b for b in asha.button if b.label == 'Send task'][0].click().run()
    assert row(fake, 'Bala')['penalty_task'] == 'Do a cartwheel'
    txt = page_text(go_to_mystery(open_page('tok-bala')))
    assert 'Do a cartwheel' in txt and '>Asha<' not in txt


def test_clue_form_autosaves_and_needs_both_tasks(fake):
    r = row(fake, 'Dev')
    r.update(clues_submitted=False, clue_1=None, clue_2=None, clue_3=None, bonus_task=None, dare_task=None)
    dev = open_page('tok-dev')
    for label, v in [('Clue 1 (Hard)', 'tall'), ('Clue 2 (Medium)', 'tea'), ('Clue 3 (Easy)', 'cat')]:
        [t for t in dev.text_input if t.label == label][0].input(v).run()
    [t for t in dev.text_area if 'Victory task' in t.label][0].input('dance').run()
    assert row(fake, 'Dev')['clue_1'] == 'tall' and row(fake, 'Dev')['bonus_task'] == 'dance'
    dev2 = open_page('tok-dev')                               # refresh: nothing lost
    assert [t for t in dev2.text_input if t.label == 'Clue 3 (Easy)'][0].value == 'cat'
    assert not row(fake, 'Dev')['clues_submitted']           # drafts aren't shown to the Child
    [b for b in dev2.button if b.label == 'Launch mission'][0].click().run()
    assert any('penalty task' in e.value for e in dev2.error)  # penalty task is required
    [t for t in dev2.text_area if 'Penalty task' in t.label][0].input('sing').run()
    [b for b in dev2.button if b.label == 'Launch mission'][0].click().run()
    r = row(fake, 'Dev')
    assert r['clues_submitted'] and r['dare_task'] == 'sing' and r['bonus_task'] == 'dance'


def test_santa_cannot_send_two_tasks_and_admin_fallback(fake):
    import modules.db_service as dbs
    _out_of_guesses(fake, 'Chitra')
    assert dbs.assign_penalty_task('tok-chitra', 'first task')
    assert not dbs.assign_penalty_task('tok-chitra', 'second task')   # second tab / double click
    assert row(fake, 'Chitra')['penalty_task'] == 'first task'
    # Admin page lists Dev as waiting and can hand out a random task
    _out_of_guesses(fake, 'Dev')
    at = open_page()
    at.sidebar.text_input[0].set_value('pw').run()
    btn = [b for b in at.button if 'Assign a random task' in b.label][0]
    btn.click().run()
    from modules.tasks import PENALTY_TASKS
    assert row(fake, 'Dev')['penalty_task'] in PENALTY_TASKS and row(fake, 'Dev')['task_assigned_by'] == 'admin'


def test_reveal_name_shows_right_after_countdown(fake):
    """Bug from the 11 Dec video: after 3-2-1 the dropdown reset to 'Select' instead of showing the Santa."""
    at = open_page(session={'reveal_mode': True, 'reveal_authenticated': True, 'reveal_location': 'Bangalore'})
    at.sidebar.selectbox[0].set_value('Dev').run()
    at.session_state['reveal_step'] = 4          # countdown step
    at.run()                                     # countdown -> marks revealed -> rerun
    at.run()
    assert at.sidebar.selectbox[0].value == 'Dev'
    assert any('>Chitra<' in m.value and 'acies-name' in m.value for m in at.markdown)


def test_how_to_play_button_opens_rules(fake):
    at = open_page('tok-bala')
    assert not [e for e in at.sidebar.expander if 'Rules' in (e.label or '')]   # no longer in the sidebar
    btn = [b for b in at.button if b.label == 'Rules & Guidelines']
    assert btn
    btn[0].click().run()
    assert not at.exception
    txt = page_text(at)
    assert '3 guesses' in txt and 'penalty task' in txt and 'Grand Reveal' in txt
