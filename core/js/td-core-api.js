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
    /**
     * 1. JSON CONTENT LOADER
     * Automatically called when the page boots up. It fetches the local
     * `content.json` file sitting in the same directory as the HTML file.
     * It then routes the data to the appropriate setter functions.
     */
    loadContentFromJson: async function() {
        try {
            // 1. Fetch Global Master Settings
            const masterRes = await fetch('../../core/master.json').catch(() => null);
            if (masterRes && masterRes.ok) {
                const masterData = await masterRes.json();
                if (masterData.theme) window.TDUI.setTheme(masterData.theme);
                window.TDUI.applyGlobalSettings(masterData);
            }

            // 2. Fetch Local Page Content (can override master theme)
            const localRes = await fetch('content.json').catch(() => null);
            if (localRes && localRes.ok) {
                const data = await localRes.json();
                if (data.theme) window.TDUI.setTheme(data.theme); // Local override
                if (data.content) window.TDUI.setContent(data.content);
                if (data.positions) window.TDUI.setPositions(data.positions);
                if (data.animations) window.TDUI.setAnimations(data.animations);
            }
            
            console.log("TDUI: Cascading JSON loaded successfully.");
        } catch (e) {
            console.warn("TDUI: Error loading JSON architecture.", e);
        }
    },

    /**
     * 2. SCHEMA AUTO-DETECTION
     * Scans the current HTML document for elements containing `data-td-id`.
     * It groups them by their `data-td-type` (headers, bodies, media, buttons)
     * and fires a message back to TouchDesigner using cefQuery.
     * 
     * PURPOSE: Allows TouchDesigner to dynamically build its own Custom Parameters
     * UI based on whatever HTML file is currently loaded.
     */
    getSchema: function() {
        const schema = {
            headers: [], bodies: [], media: [], buttons: []
        };
        
        document.querySelectorAll('[data-td-id]').forEach(el => {
            const type = el.getAttribute('data-td-type');
            const id = el.getAttribute('data-td-id');
            // Safely push the ID into the correct category array
            if (schema[type]) {
                schema[type].push(id);
            } else {
                console.warn(`TDUI: Element [data-td-id="${id}"] has a missing or invalid data-td-type attribute.`);
            }
        });
        
        // If loaded inside TouchDesigner's Web Render TOP, send the schema
        if (window.cefQuery) window.cefQuery({ request: "schema:" + JSON.stringify(schema) });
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
                // Handle media differently than text
                if (el.tagName === 'IMG' || el.tagName === 'VIDEO') {
                    if (value) el.src = value;
                } else if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') {
                    el.value = (value !== null && value !== undefined) ? value : '';
                } else {
                    // Strict null check prevents hiding the number 0
                    el.innerHTML = (value !== null && value !== undefined) ? value : '';
                }
            }
        }
    },

    /**
     * 4. DYNAMIC POSITIONING
     * Uses CSS transforms to move elements around the screen freely.
     * This avoids breaking the CSS Grid/Flexbox layouts.
     * @param {Object} positionData - e.g., {"main_title": {"x": 50, "y": 0}}
     */
    setPositions: function(positionData) {
        for (const [id, pos] of Object.entries(positionData)) {
            const safeId = id.replace(/"/g, '\\"');
            const el = document.querySelector(`[data-td-id="${safeId}"]`);
            if (el) {
                // Apply transform (Removing forced inline-block to prevent shattering CSS Grids)
                el.style.transform = `translate(${pos.x}px, ${pos.y}px)`;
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
            // Dynamically inject cursor styling overrides if they exist
            if (masterData.cursor.color) {
                document.documentElement.style.setProperty('--td-cursor-color', masterData.cursor.color);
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
                `;
            } else {
                styleTag.innerHTML = `::-webkit-scrollbar { display: none; }`;
            }
        }
    },
    
    /**
     * 8. NAVIGATION HELPER
     * Sends a message to TouchDesigner letting it know the page is changing,
     * then executes standard browser navigation.
     * @param {string} targetPage - URL to navigate to
     */
    navigateToPage: function(targetPage) {
        if (window.cefQuery) {
            window.cefQuery({ request: "navigating:" + targetPage });
            // 50ms timeout prevents CEF race condition where synchronous navigation kills the IPC message
            setTimeout(() => { window.location.href = targetPage; }, 50);
        } else {
            window.location.href = targetPage;
        }
    }
};

/**
 * ============================================================================
 * BOOT SEQUENCE
 * ============================================================================
 * When the HTML DOM is fully loaded, automatically load the JSON.
 * Only AFTER the JSON is loaded and injected do we send the schema to TouchDesigner.
 */
document.addEventListener('DOMContentLoaded', () => {
    window.TDUI.loadContentFromJson().then(() => window.TDUI.getSchema());
});
