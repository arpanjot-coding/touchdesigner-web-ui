/**
 * ============================================================================
 * TouchDesigner Web UI Plugin - Backgrounds Module
 * ============================================================================
 * Handles dynamic generation of background types.
 * 
 * Supported types:
 *   solid     - Single color background (CSS)
 *   gradient  - Static linear gradient (CSS)
 *   image     - Background image cover (CSS)
 *   video     - Looping background video (HTML5 <video>)
 *   td-effect - Live TouchDesigner effect (streamed frames via executeJavaScript)
 */

window.TDBackgrounds = {
    element: null,
    _effectImg: null,
    
    settings: {
        type: 'solid',
        config: {}
    },

    init: function(globalConfig, pageOverrideConfig) {
        // Merge configs, page override takes precedence
        if (globalConfig) this.settings = { ...this.settings, ...globalConfig };
        if (pageOverrideConfig) {
            this.settings.type = pageOverrideConfig.type || this.settings.type;
            this.settings.config = { ...this.settings.config, ...(pageOverrideConfig.config || {}) };
        }

        // Create or get background container
        if (!this.element) {
            this.element = document.createElement('div');
            this.element.id = 'td-background';
            document.body.prepend(this.element);
            
            // Base styles
            Object.assign(this.element.style, {
                position: 'fixed',
                top: '0',
                left: '0',
                width: '100vw',
                height: '100vh',
                zIndex: '-1', // Ensure it's behind everything
                pointerEvents: 'none',
                overflow: 'hidden'
            });
        }

        this.applyBackground();
    },

    applyBackground: function() {
        // Clean up previous state
        this._cleanupEffect();
        this.element.innerHTML = '';
        this.element.style.background = 'none';
        this.element.style.display = 'block';
        
        const type = this.settings.type;
        const conf = this.settings.config;

        switch(type) {
            case 'solid':
                this.element.style.backgroundColor = conf.color || 'var(--td-bg-base)';
                break;
                
            case 'gradient': {
                const angle = conf.angle || 135;
                const colors = (conf.colors || ['var(--td-bg-base)', 'var(--td-accent-secondary)']).join(', ');
                this.element.style.background = `linear-gradient(${angle}deg, ${colors})`;
                break;
            }
                
            case 'image': {
                this.element.style.backgroundImage = `url('${conf.src || ''}')`;
                this.element.style.backgroundSize = conf.size || 'cover';
                this.element.style.backgroundPosition = conf.position || 'center';
                this.element.style.opacity = conf.opacity !== undefined ? conf.opacity : 1;
                break;
            }
                
            case 'video': {
                const video = document.createElement('video');
                video.src = conf.src || '';
                video.autoplay = true;
                video.loop = true;
                video.muted = true;
                video.playsInline = true;
                
                Object.assign(video.style, {
                    width: '100%',
                    height: '100%',
                    objectFit: 'cover',
                    opacity: conf.opacity !== undefined ? conf.opacity : 1
                });
                
                video.playbackRate = conf.playbackRate || 1;
                this.element.appendChild(video);
                break;
            }

            case 'td-effect': {
                // TD Effect mode: TouchDesigner streams live effect frames
                // into this <img> element via executeJavaScript.
                // The base color shows behind the effect until frames arrive.
                if (conf.color) {
                    this.element.style.backgroundColor = conf.color;
                }
                const img = document.createElement('img');
                img.id = 'td-effect-frame';
                Object.assign(img.style, {
                    width: '100%',
                    height: '100%',
                    objectFit: 'cover',
                    opacity: conf.effectOpacity !== undefined ? conf.effectOpacity : 1
                });
                this.element.appendChild(img);
                this._effectImg = img;
                break;
            }
                
            default:
                this.element.style.backgroundColor = 'var(--td-bg-base)';
        }
    },

    /**
     * Receives a streamed frame from TouchDesigner (called via executeJavaScript).
     * Preloads the image via a hidden Image() object, then swaps the visible
     * src only after the file has fully loaded — eliminating flicker.
     * @param {string} frameUrl - file:// URL to the JPEG frame (with ?t= cache-buster)
     */
    updateEffectFrame: function(frameUrl) {
        if (!this._effectImg) return;

        // Reuse a single preloader to prevent out-of-order frame delivery.
        // If the previous frame hasn't loaded yet, this cancels it.
        if (!this._preloader) {
            this._preloader = new Image();
        }
        var target = this._effectImg;
        var pl = this._preloader;
        pl.onload = function() {
            target.src = pl.src;
        };
        // If the file isn't ready yet, just skip this frame (no flicker)
        pl.onerror = function() {};
        pl.src = frameUrl;
    },

    /**
     * Cleans up effect resources.
     * Called when switching away from td-effect mode.
     */
    _cleanupEffect: function() {
        this._effectImg = null;
    }
};
