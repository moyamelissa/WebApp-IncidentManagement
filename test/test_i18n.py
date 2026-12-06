"""
test_i18n.py
Tests for bilingual support (English / French).

Importance: these tests make sure every visitor gets a page in a language
they understand, that the EN | FR switch works, and that no translation is
missing in either language.
"""

import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.makedirs(os.path.join(ROOT, 'server', 'data'), exist_ok=True)

from main import app  # noqa: E402


def load(lang):
    with open(os.path.join(ROOT, 'static', 'i18n', f'{lang}.json'), encoding='utf-8') as f:
        return json.load(f)


class TestLanguageDetection(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        self.client = app.test_client()

    def test_default_language_is_english(self):
        response = self.client.get('/')
        self.assertIn('lang="en"', response.get_data(as_text=True))

    def test_french_browser_gets_french(self):
        response = self.client.get('/', headers={'Accept-Language': 'fr-CA,fr;q=0.9'})
        html = response.get_data(as_text=True)
        self.assertIn('lang="fr"', html)
        self.assertIn('Gestion des incidents de', html)

    def test_unsupported_browser_language_falls_back_to_english(self):
        response = self.client.get('/', headers={'Accept-Language': 'de-DE'})
        self.assertIn('lang="en"', response.get_data(as_text=True))

    def test_cookie_overrides_browser_language(self):
        self.client.set_cookie('lang', 'en')
        response = self.client.get('/', headers={'Accept-Language': 'fr-CA'})
        self.assertIn('lang="en"', response.get_data(as_text=True))

    def test_every_page_has_the_language_switch(self):
        for route in ['/', '/map', '/report', '/info']:
            html = self.client.get(route).get_data(as_text=True)
            self.assertIn('/lang/en', html, route)
            self.assertIn('/lang/fr', html, route)


class TestLanguageSwitch(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        self.client = app.test_client()

    def test_switch_sets_cookie_and_returns_to_page(self):
        response = self.client.get('/lang/fr', headers={'Referer': 'http://localhost/report'})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers['Location'].endswith('/report'))
        self.assertIn('lang=fr', response.headers.get('Set-Cookie', ''))

    def test_switch_never_redirects_to_another_site(self):
        response = self.client.get('/lang/fr', headers={'Referer': 'https://evil.example.com/'})
        self.assertNotIn('evil.example.com', response.headers['Location'])

    def test_unknown_language_falls_back_to_english(self):
        response = self.client.get('/lang/de')
        self.assertIn('lang=en', response.headers.get('Set-Cookie', ''))


class TestTranslatedContent(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        self.client = app.test_client()

    def test_incident_types_in_english(self):
        data = self.client.get('/api/incident_types', headers={'Accept-Language': 'en'}).get_json()
        subjects = [item['subject'] for item in data]
        self.assertIn('Public safety', subjects)

    def test_incident_types_in_french(self):
        data = self.client.get('/api/incident_types', headers={'Accept-Language': 'fr'}).get_json()
        subjects = [item['subject'] for item in data]
        self.assertIn('Sécurité publique', subjects)

    def test_api_errors_follow_the_language(self):
        en = self.client.post('/api/incidents', json={'type': 'x'}, headers={'Accept-Language': 'en'})
        fr = self.client.post('/api/incidents', json={'type': 'x'}, headers={'Accept-Language': 'fr'})
        self.assertEqual(en.get_json()['error'], 'Missing fields')
        self.assertEqual(fr.get_json()['error'], 'Champs manquants')


class TestTranslationFiles(unittest.TestCase):

    def test_both_languages_have_the_same_keys(self):
        self.assertEqual(set(load('en')), set(load('fr')))

    def test_no_translation_is_empty(self):
        for lang in ('en', 'fr'):
            for key, value in load(lang).items():
                self.assertTrue(value.strip(), f'{lang}: {key} is empty')

    def test_every_key_used_in_the_code_exists(self):
        keys = set(load('en'))
        pattern = re.compile(r"""\bt\(\s*['"]([a-z_]+\.[a-z_]+)['"]""")
        folders = [os.path.join(ROOT, 'templates'), os.path.join(ROOT, 'static', 'js'),
                   os.path.join(ROOT, 'server', 'routes')]
        used = set()
        for folder in folders:
            for name in os.listdir(folder):
                if name.endswith(('.html', '.js', '.py')):
                    with open(os.path.join(folder, name), encoding='utf-8') as f:
                        used.update(pattern.findall(f.read()))
        with open(os.path.join(ROOT, 'server', 'routes', 'incidents_api.py'), encoding='utf-8') as f:
            used.update(re.findall(r"translate\('([a-z_]+\.[a-z_]+)'", f.read()))
        self.assertTrue(used)
        self.assertEqual(used - keys, set())


if __name__ == '__main__':
    unittest.main()
