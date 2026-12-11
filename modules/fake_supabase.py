"""In-memory stand-in for the Supabase client. Used by DEMO_MODE and by the tests."""
import json
import os
import re
import uuid
import copy


class _Resp:
    def __init__(self, data, count=None):
        self.data = data
        self.count = count


def _match_cond(row, cond):
    cond = cond.strip()
    if cond.startswith('and(') and cond.endswith(')'):
        return all(_match_cond(row, c) for c in _split(cond[4:-1]))
    col, op, val = cond.split('.', 2)
    if op == 'eq':
        return str(row.get(col)) == val
    if op == 'is' and val == 'null':
        return row.get(col) is None
    raise NotImplementedError(cond)


def _split(s):
    parts, depth, cur = [], 0, ''
    for ch in s:
        if ch == ',' and depth == 0:
            parts.append(cur); cur = ''
            continue
        depth += ch == '('
        depth -= ch == ')'
        cur += ch
    if cur:
        parts.append(cur)
    return parts


class _Query:
    def __init__(self, db, table, on_write=None):
        self.db, self.table, self.on_write = db, table, on_write
        self.filters, self.op, self.payload, self.count, self.order_col = [], 'select', None, None, None

    def select(self, cols="*", count=None):
        self.op, self.count = 'select', count; return self

    def insert(self, rows):
        self.op, self.payload = 'insert', rows; return self

    def update(self, data):
        self.op, self.payload = 'update', data; return self

    def delete(self):
        self.op = 'delete'; return self

    def eq(self, col, val):
        self.filters.append(lambda r: r.get(col) == val); return self

    def neq(self, col, val):
        self.filters.append(lambda r: r.get(col) != val); return self

    def is_(self, col, val):
        self.filters.append(lambda r: r.get(col) is None); return self

    def or_(self, expr):
        conds = _split(expr)
        self.filters.append(lambda r: any(_match_cond(r, c) for c in conds)); return self

    def order(self, col):
        self.order_col = col; return self

    def _rows(self):
        return [r for r in self.db[self.table] if all(f(r) for f in self.filters)]

    def execute(self):
        resp = self._execute()
        if self.op != 'select' and self.on_write:
            self.on_write()
        return resp

    def _execute(self):
        rows = self.db.setdefault(self.table, [])
        if self.op == 'insert':
            new = []
            for r in (self.payload if isinstance(self.payload, list) else [self.payload]):
                r = dict(r)
                r.setdefault('id', str(uuid.uuid4()))
                if self.table == 'participants':
                    defaults = dict(secret_token=str(uuid.uuid4()), wishlist=None, wishlist_skipped=False,
                                    clues_submitted=False, guess_status='pending', guess_attempts=0,
                                    guess_history=[], game_completed=False,
                                    invite_sent_at=None, reminder_sent_at=None, dare_proof_url=None,
                                    penalty_task=None, santa_revealed_at=None,
                                    santa_notified_at=None, task_assigned_at=None,
                                    task_assigned_by=None, task_done=False, task_done_at=None)
                    for k, v in defaults.items():
                        r.setdefault(k, v)
                if self.table == 'messages':
                    r.setdefault('created_at', len(rows))
                rows.append(r); new.append(copy.deepcopy(r))
            return _Resp(new)
        hit = self._rows()
        if self.op == 'update':
            for r in hit:
                r.update(copy.deepcopy(self.payload))
            return _Resp(copy.deepcopy(hit))
        if self.op == 'delete':
            self.db[self.table] = [r for r in rows if r not in hit]
            return _Resp(hit)
        if self.order_col:
            hit = sorted(hit, key=lambda r: r.get(self.order_col))
        return _Resp(copy.deepcopy(hit), count=len(hit) if self.count else None)


class FakeSupabase:
    """
    path=None  -> pure in-memory (tests)
    path=file  -> also saved to a JSON file after every change, so demo data
                  survives restarting the app. Delete the file to start over.
    """

    def __init__(self, path=None):
        self.path = path
        self.db = {'participants': [], 'messages': []}
        if path and os.path.exists(path):
            try:
                with open(path, encoding='utf-8') as f:
                    self.db.update(json.load(f))
            except (OSError, ValueError):
                pass

    def save(self):
        if not self.path:
            return
        tmp = self.path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(self.db, f, indent=1, default=str)
        os.replace(tmp, self.path)

    def table(self, name):
        return _Query(self.db, name, on_write=self.save)
