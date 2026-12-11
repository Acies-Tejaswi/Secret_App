"""
Ready-made tasks a Santa can pick for their Child.

PENALTY  = what the Santa can assign when their Child runs out of guesses
           (they can also write their own).
VICTORY  = what the Child does if they DO guess correctly.

Edit these lists freely: keep them fun, kind and doable in a few minutes
at the office or at home (and on video, for the Google Form upload).
"""
import hashlib
import random

PENALTY_TASKS = [
    'Sing your favourite song with just your voice: no music, no autotune, at least 30 seconds',
    'Narrate your morning routine like a wildlife documentary host, for 30 seconds',
    'Deliver a famous movie dialogue with full dramatic expressions',
    'Dance to any festive song for 20 seconds with total commitment',
    "Give a teary award speech for the 'Worst Detective of the Year' award",
    'Make a 20-second TV ad selling an ordinary office object (pen, stapler, mug) as a luxury product',
    "Say 'She sells seashells by the seashore' 3 times fast",
    "Do the Santa laugh, 'Ho ho ho!', non-stop for 15 seconds",
    'Write and perform a 4-line rap about your Secret Santa',
    'Draw your Secret Santa with your eyes closed, then show off the masterpiece',
    'Do your best robot dance for 15 seconds',
    'Report the news live from your desk for 30 seconds, like a breaking-news anchor',
    "Sing 'Happy Birthday' in opera style",
    'Make a paper crown, wear it and give a 20-second royal speech',
    'Recite a nursery rhyme like a cricket commentator',
]

VICTORY_TASKS = [
    "Do a 10-second victory dance",
    "Give a 30-second 'thank you' speech like you just won an award",
    "Take a winner's selfie with your best pose",
    "Strike a superhero pose and hold it for 10 seconds",
    "Do a dramatic slow-motion celebration",
    "Sing one line of 'We Are the Champions' in your most dramatic voice",
    "Share your best 'how I cracked the clues' story in 30 seconds",
]

PICK_PROMPT = "— Choose a task —"
RANDOM_CHOICE = "Surprise them (random task)"


def options(pool):
    return [PICK_PROMPT, RANDOM_CHOICE] + list(pool)


def resolve(choice, custom_text, pool, rng=random):
    """
    Turns the form's answers into the task to save:
      custom text (if typed) wins > random pick > chosen list item.
    Returns None if nothing usable was chosen.
    """
    custom = (custom_text or "").strip()
    if custom:
        return custom
    if choice == RANDOM_CHOICE:
        return rng.choice(pool)
    if choice and choice != PICK_PROMPT:
        return choice
    return None


def pick_penalty_task(token, pool=None):
    """
    Same token -> same task, every time (used when the Santa left the penalty
    blank). Two tabs clicking 'Reveal' at once both get the same task.
    """
    pool = pool or PENALTY_TASKS
    n = int(hashlib.sha256(str(token or "").encode()).hexdigest(), 16)
    return pool[n % len(pool)]
