/**
 * ============================================================================
 * TouchDesigner Web UI Plugin - Core API (Strict Design Tokens)
 * ============================================================================
 * 
 * IMPORTANT FOR DEVELOPERS & LLM AGENTS:
 * This file is the primary bridge between the HTML DOM and TouchDesigner.
 * It exposes the global `window.TDUI` object.
 * Do not modify this file unless you are changing global architectural behavior.
 * Per-page logic should go in a page-specific script file.
 */

window.TDUI = {
    // WebSocket Bridge State
    _ws: null,
    _wsConnected: false,
    _wsQueue: [],
    
    // Auto-detect page ID from URL (e.g. "start_page")
    _pageId: (function() {
        const parts = window.location.pathname.split('/');
        const pagesIdx = parts.indexOf('pages');
        return pagesIdx >= 0 && parts.length > pagesIdx + 1 ? parts[pagesIdx + 1] : 'unknown';
    })(),
    
    /**
     * Initialize WebSocket connection to TouchDesigner
     */
    initWebSocket: function() {
        if (this._ws) return;
        this._wsRetryDelay = 2000;
        this._wsRetryCount = 0;
        
        const connect = () => {
            this._ws = new WebSocket("ws://localhost:9980");
            
            this._ws.onopen = () => {
                this._wsConnected = true;
                this._wsRetryDelay = 2000;  // Reset backoff on success
                this._wsRetryCount = 0;
                console.log("TDUI: WebSocket connected to TouchDesigner.");
                // Flush queued messages
                while (this._wsQueue.length > 0) {
                    this._ws.send(this._wsQueue.shift());
                }
            };
            
            this._ws.onclose = () => {
                this._wsConnected = false;
                this._ws = null;
                this._wsRetryCount++;
                // Exponential backoff: 2s → 3s → 4.5s → ... → max 30s
                this._wsRetryDelay = Math.min(this._wsRetryDelay * 1.5, 30000);
                console.log(`TDUI: WebSocket disconnected. Retry #${this._wsRetryCount} in ${Math.round(this._wsRetryDelay/1000)}s...`);
                setTimeout(connect, this._wsRetryDelay);
            };
            
            this._ws.onerror = (err) => {
                // Silently handle errors, onclose will trigger reconnect
            };
        };
        
        connect();
    },

    /**
     * Send a message to TouchDesigner via WebSocket
     * @param {string} message 
     */
    sendToTD: function(message) {
        const prefixed = this._pageId + '|' + message;
        if (this._wsConnected && this._ws) {
            this._ws.send(prefixed);
        } else {
            this._wsQueue.push(prefixed);
            // Cap queue to prevent unbounded growth if TD is down
            if (this._wsQueue.length > 50) {
                this._wsQueue.shift();
            }
        }
    },
    /**
     * 1. JSON CONTENT LOADER
     * Automatically called when the page boots up. It fetches the local
     * `content.json` file sitting in the same directory as the HTML file.
     * It then routes the data to the appropriate setter functions.
     */
    loadContentFromJson: async function() {
        // Fallback loader for file:// protocol testing
        const fetchJson = async (url) => {
            try {
                const res = await fetch(url);
                if (res.ok) return await res.json();
            } catch (e) {
                // If fetch fails (CORS on file://), try XMLHttpRequest as fallback
                return new Promise((resolve) => {
                    const xhr = new XMLHttpRequest();
                    xhr.overrideMimeType("application/json");
                    xhr.open('GET', url, true);
                    xhr.onreadystatechange = function () {
                        if (xhr.readyState === 4 && (xhr.status === 200 || xhr.status === 0)) {
                            try { resolve(JSON.parse(xhr.responseText)); } catch(err) { resolve(null); }
                        } else if (xhr.readyState === 4) {
                            resolve(null);
                        }
                    };
                    xhr.send(null);
                });
            }
            return null;
        };

        try {
            // 1. Fetch Global Master Settings
            const masterData = await fetchJson('../../core/master.json');
            
            // 2. Fetch Local Page Content
            const localData = await fetchJson('content.json') || {};

            // 3. Apply Settings
            if (masterData) {
                if (masterData.theme) window.TDUI.setTheme(masterData.theme);
                window.TDUI.applyGlobalSettings(masterData);
                
                // Init Transitions
                if (window.TDTransitions && masterData.transition) {
                    window.TDTransitions.init(masterData.transition);
                }
            }

            // Local overrides
            if (localData.theme) window.TDUI.setTheme(localData.theme);
            if (localData.content) window.TDUI.setContent(localData.content);
            if (localData.positions) window.TDUI.setPositions(localData.positions);
            if (localData.animations) window.TDUI.setAnimations(localData.animations);
            
            // Init Backgrounds
            if (window.TDBackgrounds) {
                window.TDBackgrounds.init(masterData ? masterData.background : null, localData.background);
            }

            // Store i18n data for language switching
            this._defaultContent = localData.content || {};
            this._translations = localData.translations || {};
            this._languages = localData.languages || [];

            // Init Language Switcher
            if (window.TDLangSwitcher && this._languages.length > 1) {
                var showSwitcher = masterData && masterData.language ? masterData.language.showSwitcher !== false : true;
                window.TDLangSwitcher.init(this._languages, this._translations, this._defaultContent, showSwitcher);
            }

            // Init Video Player with global media settings
            if (window.TDVideoPlayer && masterData && masterData.media) {
                window.TDVideoPlayer.init(masterData.media);
            } else if (window.TDVideoPlayer) {
                window.TDVideoPlayer.init();
            }
            
            // Save settings for schema
            this._currentMasterData = masterData || {};
            
            console.log("TDUI: Cascading JSON loaded successfully.");
        } catch (e) {
            console.warn("TDUI: Error loading JSON architecture.", e);
        }
    },

    /**
     * 2. SCHEMA AUTO-DETECTION
     * Scans the current HTML document for elements containing `data-td-id`.
     * It groups them by their `data-td-type` (headers, bodies, media, buttons)
     * and fires a message back to TouchDesigner using the WebSocket bridge.
     * 
     * PURPOSE: Allows TouchDesigner to dynamically build its own Custom Parameters
     * UI based on whatever HTML file is currently loaded.
     */
    getSchema: function() {
        const schema = {
            components: [],
            elements: { headers: [], bodies: [], media: [], buttons: [] },
            transition: this._currentMasterData?.transition || {},
            background: this._currentMasterData?.background || {},
            languages: this._languages || []
        };
        
        // Find components
        document.querySelectorAll('[data-td-component]').forEach(el => {
            schema.components.push({
                id: el.getAttribute('data-td-id'),
                type: el.getAttribute('data-td-component')
            });
        });

        // Find elements
        document.querySelectorAll('[data-td-id]:not([data-td-component])').forEach(el => {
            const type = el.getAttribute('data-td-type');
            const id = el.getAttribute('data-td-id');
            if (schema.elements[type]) {
                schema.elements[type].push(id);
            }
        });
        
        this.sendToTD("schema:" + JSON.stringify(schema));
        return schema;
    },

    /**
     * 3. CONTENT INJECTOR
     * Receives a dictionary of IDs and string values.
     * Safely updates the HTML DOM without crashing if an element is missing.
     * @param {Object} contentData - e.g., {"main_title": "New Title"}
     */
    setContent: function(contentData) {
        for (const [id, value] of Object.entries(contentData)) {
            // Safely escape double quotes to prevent DOMException crashes
            const safeId = id.replace(/"/g, '\\"');
            const el = document.querySelector(`[data-td-id="${safeId}"]`);
            if (el) {
                const safeVal = (value !== null && value !== undefined) ? value : '';
                // Handle media differently than text
                if (el.tagName === 'IMG' || el.tagName === 'VIDEO') {
                    if (value) el.src = value;
                } else if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') {
                    el.value = safeVal;
                } else if (el.hasAttribute('data-td-html')) {
                    // Opt-in rich HTML content (use with trusted sources only)
                    el.innerHTML = safeVal;
                } else {
                    // Secure default: textContent prevents XSS injection
                    el.textContent = safeVal;
                }
                // Re-trigger stat counter animation if value changed
                if (el.classList.contains('td-stat-value') && window.TDStatCounter) {
                    const prev = el.getAttribute('data-current-target') || '';
                    if (prev !== String(value)) {
                        window.TDStatCounter.init();
                    }
                }
            }
        }
    },

    /**
     * 4. DYNAMIC POSITIONING
     * Uses CSS transforms to move, rotate, and scale elements freely.
     * This avoids breaking the CSS Grid/Flexbox layouts.
     * @param {Object} positionData - e.g., {"main_title": {"x": 50, "y": 0, "rotation": 5, "scale": 1.2}}
     */
    setPositions: function(positionData) {
        for (const [id, pos] of Object.entries(positionData)) {
            const safeId = id.replace(/"/g, '\\"');
            const el = document.querySelector(`[data-td-id="${safeId}"]`);
            if (el) {
                const x = pos.x || 0;
                const y = pos.y || 0;
                const rot = pos.rotation || 0;
                const sc = pos.scale || 1;
                el.style.transform = `translate(${x}px, ${y}px) rotate(${rot}deg) scale(${sc})`;
            }
        }
    },

    /**
     * 5. THEME PARSER (Design Tokens)
     * Parses the strict nested theme dictionary (colors and typography)
     * and maps them directly to CSS :root variables.
     * @param {Object} themeSettings 
     */
    setTheme: function(themeSettings) {
        const root = document.documentElement;
        
        // Parse Colors
        if (themeSettings.colors) {
            for (const [key, value] of Object.entries(themeSettings.colors)) {
                // Converts camelCase to CSS dash format (textPrimary -> --td-text-primary)
                const cssVar = '--td-' + key.replace(/([A-Z])/g, '-$1').toLowerCase();
                root.style.setProperty(cssVar, value);
            }
        }
        
        // Parse Typography
        if (themeSettings.typography) {
            for (const [key, value] of Object.entries(themeSettings.typography)) {
                if (value === null || value === undefined) continue; // Shield against explicit null crash
                
                // Safely ensure font sizes have a unit (e.g. 16 becomes 16px)
                const safeValue = value.toString().match(/^[0-9.]+$/) ? value + 'px' : value;
                
                // Special handling for fluid font size clamp logic
                if (key === 'baseFontSize') {
                    root.style.setProperty('--td-base-font-size-value', safeValue);
                } else if (key === 'headerFontSize') {
                    root.style.setProperty('--td-header-font-size-value', safeValue);
                } else {
                    const cssVar = '--td-' + key.replace(/([A-Z])/g, '-$1').toLowerCase();
                    root.style.setProperty(cssVar, safeValue);
                }
            }
        }
    },

    /**
     * 6. ANIMATION PARSER
     * Converts JSON animation variables into CSS variables.
     * e.g., {"spinSpeed": "2s"} -> --td-anim-spin-speed: 2s;
     * @param {Object} animationSettings 
     */
    setAnimations: function(animationSettings) {
        const root = document.documentElement;
        for (const [key, value] of Object.entries(animationSettings)) {
            const cssVar = '--td-anim-' + key.replace(/([A-Z])/g, '-$1').toLowerCase();
            root.style.setProperty(cssVar, value);
        }
    },

    /**
     * 7. GLOBAL SETTINGS PARSER
     * Toggles global features like the visual cursor and custom scrollbar from master.json.
     */
    applyGlobalSettings: function(masterData) {
        // Toggle the cursor if the module exists
        if (masterData.cursor && window.TDCursor) {
            window.TDCursor.toggle(masterData.cursor.enabled);
            // Pass idle timeout
            if (masterData.cursor.idleTimeout !== undefined) {
                window.TDCursor.idleTimeout = parseFloat(masterData.cursor.idleTimeout);
            }
            // Dynamically inject cursor styling overrides if they exist
            if (masterData.cursor.color) {
                document.documentElement.style.setProperty('--td-cursor-color', masterData.cursor.color);
            }
            // Apply cursor size via CSS variable (preserves .pressed animation)
            if (masterData.cursor.size) {
                document.documentElement.style.setProperty('--td-cursor-size', masterData.cursor.size);
            }
        }

        // Setup custom scrollbar dynamically by injecting a style tag
        if (masterData.scrollbar) {
            let styleTag = document.getElementById('td-dynamic-scrollbar');
            if (!styleTag) {
                styleTag = document.createElement('style');
                styleTag.id = 'td-dynamic-scrollbar';
                document.head.appendChild(styleTag);
            }
            if (masterData.scrollbar.enabled) {
                const color = masterData.scrollbar.color || '#00A19B';
                const width = masterData.scrollbar.width || '8px';
                styleTag.innerHTML = `
                    ::-webkit-scrollbar { width: ${width}; display: block; }
                    ::-webkit-scrollbar-track { background: var(--td-bg-base); }
                    ::-webkit-scrollbar-thumb { background: ${color}; border-radius: ${width}; }
                    body { scrollbar-width: auto !important; scrollbar-color: ${color} var(--td-bg-base) !important; -ms-overflow-style: auto !important; overflow-y: scroll !important; }
                `;
            } else {
                styleTag.innerHTML = `
                    ::-webkit-scrollbar { display: none; }
                    body { scrollbar-width: none !important; -ms-overflow-style: none !important; }
                `;
            }
        }

        // Init Attract Loop
        if (masterData.attractLoop && window.TDAttractLoop) {
            window.TDAttractLoop.init(masterData.attractLoop);
        }
    },

    /**
     * 7b. LANGUAGE SWITCHING
     * Swaps all DOM elements to the target language's content.
     * Falls back to default content for missing keys.
     * @param {string} code - Language code, e.g. "de"
     */
    switchLanguage: function(code) {
        if (window.TDLangSwitcher) {
            window.TDLangSwitcher.switchTo(code);
        } else {
            // Direct switch without UI
            var langContent = this._translations ? this._translations[code] : {};
            var merged = Object.assign({}, this._defaultContent || {}, langContent || {});
            this.setContent(merged);
        }
    },

    /**
     * 7c. TOAST NOTIFICATION SHORTCUT
     * @param {string} message - Text to display
     * @param {string} type - 'success', 'error', 'warning', 'info'
     * @param {number} duration - Auto-dismiss in ms (default 3000)
     */
    showToast: function(message, type, duration) {
        if (window.TDToast) {
            window.TDToast.show(message, type, duration);
        }
    },
    
    /**
     * 8. BUTTON EVENT BRIDGE
     * Reports button clicks back to TouchDesigner via WebSocket.
     * TouchDesigner stays in full control — this just signals what was pressed.
     * 
     * Two modes (set via data-td-action attribute on the HTML element):
     *   - "pulse"          → Simple bool: "a button was pressed"
     *   - "page:page_name" → Sends the target page name back to TD
     * 
     * WebSocket messages sent:
     *   - Pulse mode: "button:<button_id>:pulse"
     *   - Page mode:  "button:<button_id>:page:<page_name>"
     * 
     * When running in a normal browser, falls back to
     * standard browser navigation for local dev/testing.
     * 
     * @param {HTMLElement} element - The button element that was clicked
     */
    buttonPressed: function(element) {
        const buttonId = element.getAttribute('data-td-id') || 'unknown';
        const action = element.getAttribute('data-td-action') || 'pulse';

        // Inside TouchDesigner — report the event, don't navigate
        const sendSignal = () => {
            let message;
            if (action.startsWith('page:')) {
                const pageName = action.substring(5);  // Strip "page:" prefix
                message = "button:" + buttonId + ":page:" + pageName;
            } else {
                message = "button:" + buttonId + ":pulse";
            }
            this.sendToTD(message);
            console.log("TDUI: Button event sent to TD → " + message);
        };

        // If we are in TouchDesigner (we'll assume TD if we are using the bridge or have TD UI)
        // Actually, we should check if we want to run the TD transition logic
        // We'll run the transition and send the signal regardless, because 
        // local dev testing is handled below by reading URL protocol
        if (this._wsConnected) {
            // Play exit transition before sending signal (visual polish)
            if (window.TDTransitions) {
                window.TDTransitions.exit(sendSignal);
            } else {
                sendSignal();
            }
        } else {
            // Normal browser (local dev/testing HTTP server) — navigate if page mode
            if (action.startsWith('page:')) {
                const pageName = action.substring(5);
                const navUrl = '../' + pageName + '/index.html';
                const navFunc = () => { window.location.href = navUrl; };

                if (window.TDTransitions) {
                    window.TDTransitions.exit(navFunc);
                } else {
                    navFunc();
                }
            } else {
                console.log("TDUI: Button pulse (local dev) → " + buttonId);
            }
        }
    },

    /**
     * 9. INPUT FIELD EVENT BRIDGE
     * Automatically wires change events on all form elements (input, textarea, select)
     * that have a data-td-id attribute. Sends the value back to TD via WebSocket
     * whenever the user modifies a field.
     *
     * WebSocket messages sent:
     *   "input:<field_id>:<value>"
     *
     * Called during boot after getSchema().
     */
    _wireInputListeners: function() {
        const self = this;
        document.querySelectorAll('[data-td-id]').forEach(function(el) {
            const tag = el.tagName;
            if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') {
                el.addEventListener('change', function() {
                    const id = el.getAttribute('data-td-id');
                    const value = el.value;
                    self.sendToTD('input:' + id + ':' + value);
                    console.log('TDUI: Input changed → ' + id + ' = ' + value);
                });
                // Also listen for 'input' events for real-time updates on text fields
                if (tag === 'INPUT' || tag === 'TEXTAREA') {
                    el.addEventListener('input', function() {
                        const id = el.getAttribute('data-td-id');
                        const value = el.value;
                        self.sendToTD('input:' + id + ':' + value);
                    });
                }
            }
        });
        console.log('TDUI: Input listeners wired.');
    }
};

/**
 * ============================================================================
 * BOOT SEQUENCE
 * ============================================================================
 * Safe boot: works correctly whether the script is loaded with `defer`,
 * inline, or even after DOMContentLoaded has already fired.
 *
 * FIX: Using `defer` on this script tag can cause a race condition where
 * DOMContentLoaded fires before the listener is registered, silently
 * preventing getSchema() from ever running (and thus no TD parameters
 * auto-generating). This pattern checks readyState first.
 */
(function _boot() {
    // Initialize the WebSocket connection immediately
    if (window.TDUI && window.TDUI.initWebSocket) {
        window.TDUI.initWebSocket();
    }

    if (document.readyState === 'loading') {
        // DOM not yet ready — register the event normally
        document.addEventListener('DOMContentLoaded', function() {
            window.TDUI.loadContentFromJson().then(function() {
                window.TDUI.getSchema();
                window.TDUI._wireInputListeners();
            });
        });
    } else {
        // DOM is already ready (common when script has `defer`)
        // Run immediately on the next tick to ensure all other deferred
        // scripts (td-transitions.js, td-backgrounds.js) have also executed.
        setTimeout(function() {
            window.TDUI.loadContentFromJson().then(function() {
                window.TDUI.getSchema();
                window.TDUI._wireInputListeners();
            });
        }, 0);
    }
})();
