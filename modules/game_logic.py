"""
Pure guessing-game rules (no Streamlit, no database) so they can be unit tested.

THE BUG THIS FIXES
------------------
Previously the number of guesses used was kept in the browser session.
Refreshing the page created a new session -> counter back to 0 -> unlimited
guesses until the player got it right.

Now the count lives in the database (`participants.guess_attempts`) and the
UI is always rebuilt from the DB row, so a refresh, a new tab, or a different
device all see the same remaining guesses.

STATUS VALUES (unchanged from the old app so the Reveal screen still works)
    pending            -> still guessing
    attempted_correct  -> guessed right, waiting for task proof
    attempted_wrong    -> used all guesses, waiting for penalty proof
    correct / failed   -> proof confirmed, game finished
"""

DEFAULT_MAX_GUESSES = 3
TOTAL_CLUES = 3

# True  = clue 1 is shown first, each wrong guess unlocks the next clue.
# False = all three clues are visible from the start.
PROGRESSIVE_CLUES = True


def normalize_status(status):
    return status if status else 'pending'


def guesses_used(user):
    try:
        return int(user.get('guess_attempts') or 0)
    except (TypeError, ValueError):
        return 0


def guesses_left(user, max_guesses=DEFAULT_MAX_GUESSES):
    return max(0, max_guesses - guesses_used(user))


def can_guess(user, max_guesses=DEFAULT_MAX_GUESSES):
    return normalize_status(user.get('guess_status')) == 'pending' and guesses_left(user, max_guesses) > 0


def visible_clue_count(user, max_guesses=DEFAULT_MAX_GUESSES):
    if not PROGRESSIVE_CLUES or normalize_status(user.get('guess_status')) != 'pending':
        return TOTAL_CLUES
    return min(TOTAL_CLUES, guesses_used(user) + 1)


def evaluate_guess(user, guess_email, santa_email, max_guesses=DEFAULT_MAX_GUESSES):
    """
    Decides the outcome of ONE guess. Returns a dict with the values that must
    be written to the DB, or raises ValueError if the user may not guess.
    """
    if not can_guess(user, max_guesses):
        raise ValueError("No guesses left.")

    is_correct = (guess_email or '').strip().lower() == (santa_email or '').strip().lower()
    used_before = guesses_used(user)
    used_now = used_before + 1

    if is_correct:
        new_status = 'attempted_correct'
    elif used_now >= max_guesses:
        new_status = 'attempted_wrong'
    else:
        new_status = 'pending'

    return {
        'is_correct': is_correct,
        'expected_attempts': used_before,   # optimistic lock: row must still have this value
        'guess_attempts': used_now,
        'guess_status': new_status,
        'guesses_left': max(0, max_guesses - used_now),
    }
