'''
i18n.py
Bilingual support (English / French) for Canmore Incident Management.

- Translations live in static/i18n/en.json and static/i18n/fr.json,
  shared by the Flask templates and the JavaScript.
- The language comes from the "lang" cookie (set by the EN | FR switch),
  otherwise from the browser's Accept-Language header. English is the default.
- Incident types are stored in French and English in incident_types.csv;
  DATA_MAPS translates stored values for display in either language.
'''

import csv
import json
import os
from urllib.parse import urlparse

from flask import Blueprint, g, redirect, request, url_for

SUPPORTED_LANGUAGES = ('en', 'fr')
DEFAULT_LANGUAGE = 'en'
COOKIE_NAME = 'lang'
COOKIE_MAX_AGE = 60 * 60 * 24 * 365  # one year

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
I18N_DIR = os.path.join(BASE_DIR, 'static', 'i18n')
INCIDENT_TYPES_CSV = os.path.join(BASE_DIR, 'static', 'data', 'incident_types.csv')


def _load_translations():
    translations = {}
    for code in SUPPORTED_LANGUAGES:
        with open(os.path.join(I18N_DIR, f'{code}.json'), encoding='utf-8') as f:
            translations[code] = json.load(f)
    return translations


def _load_data_maps():
    '''
    Builds lookup tables from incident_types.csv so a value saved in one
    language can be shown in the other: {'en': {fr_value: en_value}, 'fr': {en_value: fr_value}}.
    '''
    maps = {'en': {}, 'fr': {}}
    if not os.path.exists(INCIDENT_TYPES_CSV):
        return maps
    with open(INCIDENT_TYPES_CSV, encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            pairs = [
                (row.get('SUBJECT', ''), row.get('SUBJECT_EN', '')),
                (row.get('DETAILS', ''), row.get('DETAILS_EN', '')),
            ]
            for fr_value, en_value in pairs:
                fr_value, en_value = (fr_value or '').strip(), (en_value or '').strip()
                if fr_value and en_value:
                    maps['en'][fr_value] = en_value
                    maps['fr'][en_value] = fr_value
    return maps


TRANSLATIONS = _load_translations()
DATA_MAPS = _load_data_maps()


def detect_language():
    '''Cookie first, then the browser's preferred language, then English.'''
    lang = request.cookies.get(COOKIE_NAME)
    if lang in SUPPORTED_LANGUAGES:
        return lang
    best = request.accept_languages.best_match(SUPPORTED_LANGUAGES)
    return best or DEFAULT_LANGUAGE


def get_language():
    return getattr(g, 'lang', None) or detect_language()


def translate(key, lang=None, **values):
    '''Returns the text for key in the current language, with {placeholders} filled in.'''
    lang = lang or get_language()
    text = TRANSLATIONS.get(lang, {}).get(key) or TRANSLATIONS[DEFAULT_LANGUAGE].get(key, key)
    return text.format(**values) if values else text


i18n_bp = Blueprint('i18n', __name__)


@i18n_bp.route('/lang/<code>')
def set_language(code):
    '''Saves the chosen language in a cookie and returns to the page the visitor was on.'''
    if code not in SUPPORTED_LANGUAGES:
        code = DEFAULT_LANGUAGE
    target = url_for('home.home')
    referrer = urlparse(request.referrer or '')
    if referrer.netloc == request.host and referrer.path.startswith('/'):
        # Only return to a page on this site (no open redirect)
        target = referrer.path + ('?' + referrer.query if referrer.query else '')
    response = redirect(target)
    response.set_cookie(COOKIE_NAME, code, max_age=COOKIE_MAX_AGE, samesite='Lax')
    return response


def init_app(app):
    '''Registers the language switch route and makes t() and lang available in every template.'''
    app.register_blueprint(i18n_bp)

    @app.before_request
    def _set_language():
        g.lang = detect_language()

    @app.context_processor
    def _inject_i18n():
        lang = get_language()
        return {
            'lang': lang,
            't': lambda key, **values: translate(key, lang, **values),
            'i18n_client': {'lang': lang, 'strings': TRANSLATIONS[lang], 'data': DATA_MAPS[lang]},
        }
