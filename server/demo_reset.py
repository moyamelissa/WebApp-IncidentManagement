'''
demo_reset.py
Keeps the public demo clean: every DEMO_RESET_HOURS hours, the incidents are
replaced with a small set of sample incidents around Canmore.

- On Azure App Service (WEBSITE_SITE_NAME is set), the reset is on by default every 24 hours.
- Locally and in the tests it is off, unless DEMO_RESET_HOURS is set.
- The check runs on the first request after the period ends, so it also works
  on the free plan, where the app sleeps when nobody uses it.
'''

import os
import sqlite3
import threading
from datetime import datetime, timedelta, timezone

# Sample incidents: type and description use values from incident_types.csv,
# some saved in French and some in English to show both display correctly.
SAMPLE_INCIDENTS = [
    # (type, description, latitude, longitude, hours_ago, status)
    ('Infrastructure', 'Faulty lighting', 51.08985, -115.36001, 3, 'unsolved'),        # Civic Centre
    ('Sécurité publique', 'Faune sauvage', 51.09603, -115.36808, 6, 'unsolved'),       # Lions Park
    ('Infrastructure', 'Banc endommagé', 51.08204, -115.35597, 20, 'solved'),          # Millennium Park
    ('Public safety', 'Abandoned waste', 51.08120, -115.32556, 9, 'unsolved'),         # Elk Run Park
    ('Infrastructure', 'Trail obstructions', 51.07887, -115.33161, 14, 'unsolved'),    # trail, south side
    ('Infrastructure', 'Terrain de jeu endommagées', 51.08909, -115.32754, 30, 'solved'),  # Eagle Terrace Park
    ('Public safety', 'Wildlife', 51.09940, -115.36575, 40, 'solved'),                 # Recreation Centre fields
    ('Sécurité publique', 'Glissements de terrain', 51.10302, -115.37510, 2, 'unsolved'),  # trail, north side
]

_lock = threading.Lock()


def reset_interval_hours():
    '''Returns the reset period in hours, or 0 when the demo reset is off.'''
    value = os.environ.get('DEMO_RESET_HOURS')
    if value is None:
        return 24 if os.environ.get('WEBSITE_SITE_NAME') else 0
    try:
        return max(0, int(value))
    except ValueError:
        return 0


def _ensure_meta_table(conn):
    conn.execute('CREATE TABLE IF NOT EXISTS demo_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)')


def _last_reset(conn):
    row = conn.execute("SELECT value FROM demo_meta WHERE key = 'last_reset'").fetchone()
    if not row:
        return None
    try:
        return datetime.fromisoformat(row[0])
    except ValueError:
        return None


def reset_to_samples(db_path, now=None):
    '''Deletes every incident and inserts the sample incidents, dated relative to now.'''
    now = now or datetime.now(timezone.utc)
    conn = sqlite3.connect(db_path)
    try:
        _ensure_meta_table(conn)
        conn.execute('DELETE FROM incidents')
        for incident_type, description, lat, lng, hours_ago, status in SAMPLE_INCIDENTS:
            timestamp = (now - timedelta(hours=hours_ago)).strftime('%Y-%m-%dT%H:%M:%S.000Z')
            conn.execute(
                'INSERT INTO incidents (type, description, latitude, longitude, timestamp, status) '
                'VALUES (?, ?, ?, ?, ?, ?)',
                (incident_type, description, lat, lng, timestamp, status)
            )
        conn.execute(
            "INSERT OR REPLACE INTO demo_meta (key, value) VALUES ('last_reset', ?)",
            (now.isoformat(),)
        )
        conn.commit()
    finally:
        conn.close()


def reset_if_due(db_path, now=None):
    '''Resets the incidents when the period has passed. Returns True if a reset happened.'''
    hours = reset_interval_hours()
    if not hours:
        return False
    now = now or datetime.now(timezone.utc)
    with _lock:
        conn = sqlite3.connect(db_path)
        try:
            _ensure_meta_table(conn)
            last = _last_reset(conn)
        finally:
            conn.close()
        if last is not None and now - last < timedelta(hours=hours):
            return False
        reset_to_samples(db_path, now)
        return True


def init_app(app, db_path):
    '''Checks for a due reset before each page or API request, and tells templates about the demo.'''

    from flask import request

    @app.before_request
    def _demo_reset():
        if request.endpoint != 'static':
            reset_if_due(db_path)

    @app.context_processor
    def _inject_demo():
        return {'demo_reset_hours': reset_interval_hours()}
