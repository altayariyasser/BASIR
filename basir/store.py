"""SQLite storage for sessions and their events. Pictures are separate files and only exist if the trainee agreed."""
import json, shutil, sqlite3, threading, time
from . import config


class Store:
    def __init__(self, path=None):
        path = path or config.DATA / 'basir.db'
        path.parent.mkdir(parents=True, exist_ok=True)
        self.images = path.parent / 'evidence'
        self.db, self.lock = sqlite3.connect(path, check_same_thread=False), threading.RLock()
        self.db.row_factory = sqlite3.Row
        with self.lock, self.db:
            self.db.execute('PRAGMA journal_mode=WAL')
            self.db.execute('CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, created REAL, updated REAL, mode TEXT, trainee TEXT, images INTEGER, snapshot TEXT)')
            self.db.execute('CREATE TABLE IF NOT EXISTS events(n INTEGER PRIMARY KEY, session TEXT REFERENCES sessions(id) ON DELETE CASCADE, at REAL, kind TEXT, step TEXT, data TEXT)')
            self.db.execute('CREATE INDEX IF NOT EXISTS by_session ON events(session, n)')
            self.db.execute('PRAGMA foreign_keys=ON')

    def create(self, sid, mode, trainee, images, snapshot):
        t = time.time()
        with self.lock, self.db: self.db.execute('INSERT INTO sessions VALUES(?,?,?,?,?,?,?)', (sid, t, t, mode, trainee, int(images), json.dumps(snapshot)))

    def save(self, sid, snapshot, events):
        """Events and state are written in one transaction, so a crash cannot separate them."""
        t = time.time()
        with self.lock, self.db:
            self.db.execute('UPDATE sessions SET updated=?, snapshot=? WHERE id=?', (t, json.dumps(snapshot), sid))
            self.db.executemany('INSERT INTO events(session,at,kind,step,data) VALUES(?,?,?,?,?)',
                                [(sid, t, e['kind'], e.get('step'), json.dumps({k: v for k, v in e.items() if k not in ('kind', 'step', 't')}, ensure_ascii=False)) for e in events])

    def _row(self, r): return dict(r) | dict(snapshot=json.loads(r['snapshot']))
    def get(self, sid):
        with self.lock: r = self.db.execute('SELECT * FROM sessions WHERE id=?', (sid,)).fetchone()
        return self._row(r) if r else None

    def list(self, n=100):
        with self.lock: return [self._row(r) for r in self.db.execute('SELECT * FROM sessions ORDER BY created DESC LIMIT ?', (n,))]

    def events(self, sid):
        with self.lock: return [dict(at=r['at'], kind=r['kind'], step=r['step'], **json.loads(r['data'])) for r in self.db.execute('SELECT * FROM events WHERE session=? ORDER BY n', (sid,))]

    def picture(self, sid, name, jpeg):
        d = self.images / sid; d.mkdir(parents=True, exist_ok=True); (d / name).write_bytes(jpeg)

    def pictures(self, sid): return sorted(p.name for p in (self.images / sid).glob('*.jpg'))

    def delete(self, sid):
        with self.lock, self.db: self.db.execute('DELETE FROM events WHERE session=?', (sid,)); n = self.db.execute('DELETE FROM sessions WHERE id=?', (sid,)).rowcount
        shutil.rmtree(self.images / sid, ignore_errors=True)
        return bool(n)

    def expire(self, days):
        with self.lock: old = [r['id'] for r in self.db.execute('SELECT id FROM sessions WHERE updated<?', (time.time() - days * 86400,))]
        for s in old: self.delete(s)
        return len(old)
