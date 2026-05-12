/**
 * ============================================================================
 * TouchDesigner Web UI Plugin - Language Switcher Module
 * ============================================================================
 * Enables multi-language support via translations stored in content.json.
 * Builds a visual switcher UI and swaps DOM content on language change.
 */

window.TDLangSwitcher = {
    _languages: [],
    _translations: {},
    _defaultContent: {},
    _activeLang: 'en',
    _switcher: null,
    _showSwitcher: true,

    /**
     * Initialize the language system.
     * @param {string[]} languages - Available language codes, e.g. ["en", "de", "ja"]
     * @param {Object} translations - { "de": { "title_1": "Hallo" }, ... }
     * @param {Object} defaultContent - Default "content" block (English)
     * @param {boolean} showSwitcher - Whether to show the visual switcher
     */
    init: function(languages, translations, defaultContent, showSwitcher) {
        if (!languages || languages.length < 2) return; // No switching needed for single language

        this._languages = languages;
        this._translations = translations || {};
        this._defaultContent = defaultContent || {};
        this._showSwitcher = showSwitcher !== false;
        this._activeLang = languages[0] || 'en';

        if (this._showSwitcher) {
            this._buildUI();
        }
    },

    _buildUI: function() {
        // Remove existing switcher if rebuilding
        if (this._switcher && this._switcher.parentNode) {
            this._switcher.parentNode.removeChild(this._switcher);
        }

        var container = document.createElement('div');
        container.className = 'td-lang-switcher td-lang-fixed';
        container.id = 'td-lang-switcher';

        var self = this;
        this._languages.forEach(function(lang, index) {
            var btn = document.createElement('button');
            btn.className = 'td-lang-btn' + (index === 0 ? ' active' : '');
            btn.textContent = lang.toUpperCase();
            btn.setAttribute('data-lang', lang);

            btn.addEventListener('click', function() {
                self.switchTo(lang);
            });

            container.appendChild(btn);
        });

        document.body.appendChild(container);
        this._switcher = container;
    },

    /**
     * Switch to a target language.
     * @param {string} code - Language code, e.g. "de"
     */
    switchTo: function(code) {
        this._activeLang = code;

        // Get the translation set, or fall back to default
        var langContent = this._translations[code] || {};

        // Merge: default + language overrides (fallback per key)
        var merged = {};
        for (var key in this._defaultContent) {
            merged[key] = langContent[key] !== undefined ? langContent[key] : this._defaultContent[key];
        }

        // Push merged content to DOM
        if (window.TDUI && window.TDUI.setContent) {
            window.TDUI.setContent(merged);
        }

        // Update active button
        if (this._switcher) {
            this._switcher.querySelectorAll('.td-lang-btn').forEach(function(btn) {
                btn.classList.toggle('active', btn.getAttribute('data-lang') === code);
            });
        }

        // Notify TD
        if (window.TDUI && window.TDUI.sendToTD) {
            window.TDUI.sendToTD('lang:' + code);
        }

        console.log('TDLangSwitcher: Switched to ' + code.toUpperCase());
    },

    /**
     * Get current active language code.
     */
    getActiveLang: function() {
        return this._activeLang;
    }
};
