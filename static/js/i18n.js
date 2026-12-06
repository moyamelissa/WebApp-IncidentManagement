/**
 * i18n.js
 * Client-side translations. The server injects window.I18N = {lang, strings, data}
 * for the visitor's language (see server/i18n.py).
 */

(function() {
    var i18n = window.I18N || { lang: 'en', strings: {}, data: {} };

    // t('form.word_count', {count: 3}) -> "3 / 150 words"
    window.t = function(key, values) {
        var text = i18n.strings[key] || key;
        if (values) {
            Object.keys(values).forEach(function(name) {
                text = text.split('{' + name + '}').join(values[name]);
            });
        }
        return text;
    };

    // Shows a stored incident type in the current language
    window.tData = function(value) {
        return (value && i18n.data[value]) || value || '';
    };

    window.LANG = i18n.lang;
    window.LOCALE = i18n.lang === 'fr' ? 'fr-CA' : 'en-CA';
})();
