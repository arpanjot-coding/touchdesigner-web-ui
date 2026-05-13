/**
 * ============================================================================
 * TouchDesigner Web UI Plugin - Attract Loop Module
 * ============================================================================
 * Fullscreen screen saver overlay that activates after idle timeout.
 * Supports: video (muted looping MP4) and animated CSS gradient.
 * Dismissed on first touch/click.
 */

window.TDAttractLoop = {
    _config: null,
    _overlay: null,
    _active: false,

    /**
     * Initialize the attract loop from master.json config.
     * @param {Object} config - { enabled, type, src, ctaText, delay, muted }
     */
    init: function(config) {
        if (!config || !config.enabled) {
            // Disabled — dismiss if currently active and hide overlay
            if (this._active) this.dismiss();
            this._config = config || null;
            return;
        }
        this._config = config;

        // Create overlay DOM if it doesn't exist
        if (!this._overlay) {
            this._createOverlay();
        }
        this._updateOverlay();
    },

    _createOverlay: function() {
        var overlay = document.createElement('div');
        overlay.className = 'td-attract-loop';
        overlay.id = 'td-attract-loop';

        // Dismiss on explicit click/touch, strictly avoiding any hover/mousemove triggers
        var self = this;
        overlay.addEventListener('click', function() { self.dismiss(); });
        overlay.addEventListener('touchstart', function(e) {
            e.preventDefault();
            self.dismiss();
        });

        document.body.appendChild(overlay);
        this._overlay = overlay;
    },

    _updateOverlay: function() {
        if (!this._overlay || !this._config) return;
        var config = this._config;

        // Clear previous content
        this._overlay.innerHTML = '';

        if (config.type === 'video' && config.src) {
            // Video mode
            var video = document.createElement('video');
            video.src = config.src;
            video.loop = true;
            video.muted = config.muted !== false; // Default muted
            video.playsInline = true;
            video.setAttribute('playsinline', '');
            video.autoplay = false; // We control playback via start()
            this._overlay.appendChild(video);

            // Add vignette over video
            var vignette = document.createElement('div');
            vignette.className = 'td-attract-vignette';
            this._overlay.appendChild(vignette);
        } else {
            // Gradient mode (default)
            var gradient = document.createElement('div');
            gradient.className = 'td-attract-gradient';
            this._overlay.appendChild(gradient);
        }

        // CTA text
        var cta = document.createElement('div');
        cta.className = 'td-attract-cta';
        cta.textContent = config.ctaText || 'Touch to Begin';
        this._overlay.appendChild(cta);
    },

    /**
     * Show the attract loop overlay and start playback.
     */
    start: function() {
        // Auto-initialize with defaults if start() is called before init()
        if (!this._config) {
            this._config = { enabled: true, type: 'gradient', ctaText: 'Touch to Begin' };
        }
        if (!this._config.enabled) return;
        if (!this._overlay) {
            this._createOverlay();
            this._updateOverlay();
        }
        if (this._active) return;

        this._active = true;
        this._overlay.classList.add('active');

        // Start video if in video mode
        var video = this._overlay.querySelector('video');
        if (video) {
            video.currentTime = 0;
            video.play().catch(function() {
                // Autoplay may be blocked, that's fine
            });
        }

        console.log('TDAttractLoop: Started.');
    },

    /**
     * Dismiss the attract loop (user touched the screen).
     */
    dismiss: function() {
        if (!this._active) return;

        this._active = false;
        this._overlay.classList.remove('active');

        // Pause video
        var video = this._overlay.querySelector('video');
        if (video) {
            video.pause();
        }

        // Notify TD
        if (window.TDUI && window.TDUI.sendToTD) {
            window.TDUI.sendToTD('attract:dismissed');
        }

        console.log('TDAttractLoop: Dismissed by user interaction.');
    },

    /**
     * Check if the attract loop is currently active.
     */
    isActive: function() {
        return this._active;
    }
};
