"""
Secret Santa assignment engine.

Logic (as agreed in the planning meeting):
    1. Clean + validate the participant list (required columns, blanks,
       bad emails, duplicate emails / employee IDs).
    2. For each location, SHUFFLE the participants with a cryptographically
       secure RNG, then apply a CIRCULAR ROUND ROBIN:
            p[0] -> p[1] -> p[2] -> ... -> p[n-1] -> p[0]
    3. Validate the result before it is ever shown or saved:
            - nobody is their own Santa
            - everyone gives to exactly one person
            - everyone receives from exactly one person
            - everyone in the list is included
            - Santa and Child are in the same location

Because the list is shuffled first, the chain order is unpredictable, and
because it is one circle, it is impossible for two people to end up only
gifting each other in a small closed loop (unless the location has just 2).
"""

import secrets
import pandas as pd

REQUIRED_COLS = {'empid', 'empname', 'empmail', 'location'}

# Other header names people use in Excel -> the internal name.
# (Matched after lower-casing and removing spaces, dots, underscores and dashes.)
COLUMN_ALIASES = {
    'empid': 'empid', 'employeeid': 'empid', 'id': 'empid', '#': 'empid', 'sno': 'empid',
    'slno': 'empid', 'serialno': 'empid', 'no': 'empid',
    'empname': 'empname', 'name': 'empname', 'firstname': 'empname', 'employeename': 'empname',
    'fullname': 'empname',
    'empmail': 'empmail', 'email': 'empmail', 'emailid': 'empmail', 'mail': 'empmail',
    'mailid': 'empmail', 'emailaddress': 'empmail', 'empemail': 'empmail',
    'location': 'location', 'office': 'location', 'city': 'location', 'branch': 'location',
}


def _canonical(col):
    key = ''.join(ch for ch in str(col).strip().lower() if ch not in ' ._-')
    return COLUMN_ALIASES.get(key, str(col).strip().lower())
MIN_PER_LOCATION = 2

# OS-level secure randomness (cannot be predicted/re-seeded like `random`)
_rng = secrets.SystemRandom()


def clean_participants(df, existing_emails=None):
    """
    Normalises the uploaded CSV and returns (clean_df, errors).
    `existing_emails` = emails already in the DB (used when adding a late batch).
    """
    errors = []
    df = df.copy()
    df.columns = [_canonical(c) for c in df.columns]
    if df.columns.duplicated().any():
        return None, [f"Two columns mean the same thing: {list(df.columns)}. Keep only one of each."]

    if not REQUIRED_COLS.issubset(df.columns):
        missing = sorted(REQUIRED_COLS - set(df.columns))
        return None, [f"CSV is missing columns {missing}. Found: {list(df.columns)}. "
                      f"Required: {sorted(REQUIRED_COLS)}"]

    df = df[list(REQUIRED_COLS)]
    # Drop rows that are completely empty (common at the end of Excel exports)
    df = df.dropna(how='all')

    for col in REQUIRED_COLS:
        df[col] = df[col].astype(str).str.strip()
        df.loc[df[col].str.lower().isin(['', 'nan', 'none']), col] = ''

    df['empmail'] = df['empmail'].str.lower()
    # "bangalore", " Bangalore " and "BANGALORE" must be the same group
    df['location'] = df['location'].str.title()

    # Excel row number = index + 2 (header is row 1)
    for col in sorted(REQUIRED_COLS):
        blank_rows = (df.index[df[col] == ''] + 2).tolist()
        if blank_rows:
            errors.append(f"❌ Column '{col}' is empty in CSV row(s): {blank_rows}")

    bad_mail = df[(df['empmail'] != '') & ~df['empmail'].str.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')]
    for idx, row in bad_mail.iterrows():
        errors.append(f"❌ Invalid email in row {idx + 2}: '{row['empmail']}'")

    dup_mail = df[(df['empmail'] != '') & df['empmail'].duplicated(keep=False)]
    if not dup_mail.empty:
        errors.append(f"❌ Duplicate emails: {sorted(dup_mail['empmail'].unique().tolist())}")

    dup_id = df[(df['empid'] != '') & df['empid'].duplicated(keep=False)]
    if not dup_id.empty:
        errors.append(f"❌ Duplicate employee IDs: {sorted(dup_id['empid'].unique().tolist())}")

    if existing_emails:
        existing = {str(e).strip().lower() for e in existing_emails if e}
        already = sorted(set(df['empmail']) & existing)
        if already:
            errors.append(f"❌ These people are already in the game: {already}")

    if df.empty:
        errors.append("❌ The CSV has no participants.")

    return df, errors


def build_round_robin(participants, rng=_rng):
    """Shuffle, then circular round robin. Returns list of (giver, receiver)."""
    people = list(participants)
    rng.shuffle(people)
    n = len(people)
    return [(people[i], people[(i + 1) % n]) for i in range(n)]


def validate_matches(matches_df, expected_emails=None):
    """Returns a list of problems. Empty list = assignment is valid."""
    problems = []
    if matches_df is None or matches_df.empty:
        return ["No assignments were generated."]

    givers = matches_df['email'].str.lower()
    receivers = matches_df['match_email'].str.lower()

    selfies = matches_df[givers == receivers]
    if not selfies.empty:
        problems.append(f"Self-assignment for: {selfies['email'].tolist()}")
    if givers.duplicated().any():
        problems.append(f"Someone gives more than once: {givers[givers.duplicated()].tolist()}")
    if receivers.duplicated().any():
        problems.append(f"Someone receives more than once: {receivers[receivers.duplicated()].tolist()}")
    if set(givers) != set(receivers):
        problems.append("Some people give but never receive (or vice versa).")
    if expected_emails is not None and set(givers) != {e.lower() for e in expected_emails}:
        problems.append("Not every participant from the list was included.")
    cross = matches_df[matches_df['location'] != matches_df['match_location']]
    if not cross.empty:
        problems.append(f"Cross-location pairs found for: {cross['email'].tolist()}")
    return problems


def generate_matches(df, existing_emails=None):
    """
    Main entry point used by the Admin page.
    Returns (matches_df, errors). If errors is non-empty, matches_df is None.
    """
    clean_df, errors = clean_participants(df, existing_emails)
    if errors:
        return None, errors

    matches = []
    for location, group in clean_df.groupby('location'):
        participants = group.to_dict('records')

        if len(participants) < MIN_PER_LOCATION:
            errors.append(f"❌ Location '{location}' has only {len(participants)} employee. "
                          f"Need at least {MIN_PER_LOCATION} to make pairs.")
            continue

        for giver, receiver in build_round_robin(participants):
            matches.append({
                'emp_id': str(giver['empid']),
                'name': giver['empname'],
                'email': giver['empmail'],
                'location': location,
                'match_name': receiver['empname'],
                'match_email': receiver['empmail'],
                'match_location': location,
            })

    if errors:
        return None, errors

    matches_df = pd.DataFrame(matches)
    problems = validate_matches(matches_df, expected_emails=clean_df['empmail'].tolist())
    if problems:
        return None, [f"❌ Internal check failed: {p}" for p in problems]

    return matches_df, []
