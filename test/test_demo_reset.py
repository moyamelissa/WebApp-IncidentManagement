"""
test_demo_reset.py
Tests for the daily demo reset.

Importance: the public demo must clean itself up (junk entries removed,
sample incidents restored) without touching local development data.
"""

import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from server import demo_reset  # noqa: E402

SCHEMA = '''
    CREATE TABLE incidents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        type TEXT NOT NULL,
        description TEXT,
        latitude REAL NOT NULL,
        longitude REAL NOT NULL,
        timestamp TEXT NOT NULL,
        status TEXT DEFAULT 'unsolved'
    )
'''


class TestDemoReset(unittest.TestCase):

    def setUp(self):
        handle, self.db_path = tempfile.mkstemp(suffix='.db')
        os.close(handle)
        conn = sqlite3.connect(self.db_path)
        conn.execute(SCHEMA)
        conn.execute("INSERT INTO incidents (type, description, latitude, longitude, timestamp) "
                     "VALUES ('junk', 'spam', 0, 0, '2026-01-01T00:00:00Z')")
        conn.commit()
        conn.close()

    def tearDown(self):
        os.remove(self.db_path)

    def rows(self):
        conn = sqlite3.connect(self.db_path)
        try:
            return conn.execute('SELECT type, description FROM incidents').fetchall()
        finally:
            conn.close()

    def test_off_by_default_outside_azure(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertFalse(demo_reset.reset_if_due(self.db_path))
        self.assertEqual(self.rows(), [('junk', 'spam')])

    def test_on_by_default_on_azure(self):
        with mock.patch.dict(os.environ, {'WEBSITE_SITE_NAME': 'demo'}, clear=True):
            self.assertEqual(demo_reset.reset_interval_hours(), 24)

    def test_first_reset_replaces_junk_with_samples(self):
        with mock.patch.dict(os.environ, {'DEMO_RESET_HOURS': '24'}):
            self.assertTrue(demo_reset.reset_if_due(self.db_path))
        rows = self.rows()
        self.assertEqual(len(rows), len(demo_reset.SAMPLE_INCIDENTS))
        self.assertNotIn(('junk', 'spam'), rows)

    def test_no_second_reset_within_the_period(self):
        now = datetime.now(timezone.utc)
        with mock.patch.dict(os.environ, {'DEMO_RESET_HOURS': '24'}):
            demo_reset.reset_if_due(self.db_path, now)
            self.assertFalse(demo_reset.reset_if_due(self.db_path, now + timedelta(hours=23)))
            self.assertTrue(demo_reset.reset_if_due(self.db_path, now + timedelta(hours=25)))

    def test_sample_types_exist_in_the_incident_types_csv(self):
        from server.i18n import DATA_MAPS
        known = set(DATA_MAPS['en']) | set(DATA_MAPS['fr'])
        for incident_type, description, *_ in demo_reset.SAMPLE_INCIDENTS:
            self.assertIn(incident_type, known)
            self.assertIn(description, known)


if __name__ == '__main__':
    unittest.main()
