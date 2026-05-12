/**
 * ============================================================================
 * TouchDesigner Web UI Plugin - Video Player Module
 * ============================================================================
 * Custom touch-optimized video player with glassmorphism controls.
 * Auto-discovers all [data-td-component="video-player"] elements.
 */

window.TDVideoPlayer = {
    _players: [],
    _globalVolume: 1.0,
    _globalMuted: false,

    init: function(mediaConfig) {
        if (mediaConfig) {
            this._globalVolume = mediaConfig.volume !== undefined ? mediaConfig.volume : 1.0;
            this._globalMuted = mediaConfig.muted || false;
        }

        var containers = document.querySelectorAll('[data-td-component="video-player"]');
        var self = this;

        containers.forEach(function(container) {
            var video = container.querySelector('video');
            if (!video || container.querySelector('.td-vp-controls')) return; // Already initialized

            // Build custom controls
            self._buildControls(container, video);
            self._players.push({ container: container, video: video });

            // Apply global settings
            video.volume = self._globalVolume;
            video.muted = self._globalMuted;

            // Auto-play if configured
            if (mediaConfig && mediaConfig.autoplay) {
                video.play().catch(function() {});
            }
        });
    },

    _buildControls: function(container, video) {
        var self = this;

        // Center play overlay
        var playOverlay = document.createElement('div');
        playOverlay.className = 'td-vp-play-overlay';
        var playBtn = document.createElement('div');
        playBtn.className = 'td-vp-play-btn';
        playOverlay.appendChild(playBtn);
        container.appendChild(playOverlay);

        // Control bar
        var controls = document.createElement('div');
        controls.className = 'td-vp-controls';

        // Progress
        var progressWrap = document.createElement('div');
        progressWrap.className = 'td-vp-progress-wrap';
        var progressFill = document.createElement('div');
        progressFill.className = 'td-vp-progress-fill';
        progressWrap.appendChild(progressFill);

        // Time
        var timeDisplay = document.createElement('div');
        timeDisplay.className = 'td-vp-time';
        timeDisplay.textContent = '0:00 / 0:00';

        // Mute
        var muteBtn = document.createElement('div');
        muteBtn.className = 'td-vp-mute';
        muteBtn.textContent = '🔊';

        controls.appendChild(progressWrap);
        controls.appendChild(timeDisplay);
        controls.appendChild(muteBtn);
        container.appendChild(controls);

        // --- Event Handlers ---

        // Play/Pause on overlay click
        playOverlay.addEventListener('click', function() {
            if (video.paused) {
                video.play();
            } else {
                video.pause();
            }
        });

        // Tap container to toggle controls
        container.addEventListener('click', function(e) {
            if (e.target === playOverlay || playOverlay.contains(e.target)) return;
            if (e.target === controls || controls.contains(e.target)) return;
            if (video.paused) {
                video.play();
            } else {
                video.pause();
            }
        });

        // Progress seek
        progressWrap.addEventListener('click', function(e) {
            if (!video.duration || isNaN(video.duration)) return;
            var rect = progressWrap.getBoundingClientRect();
            var pct = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
            video.currentTime = pct * video.duration;
        });

        // Mute toggle
        muteBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            video.muted = !video.muted;
            muteBtn.textContent = video.muted ? '🔇' : '🔊';
        });

        // Update progress bar and time
        video.addEventListener('timeupdate', function() {
            if (video.duration) {
                var pct = (video.currentTime / video.duration) * 100;
                progressFill.style.width = pct + '%';
                timeDisplay.textContent = self._formatTime(video.currentTime) + ' / ' + self._formatTime(video.duration);
            }
        });

        // Play/pause state visual
        video.addEventListener('play', function() {
            playBtn.classList.add('paused');
            self._autoHideControls(controls, playOverlay, container);
            // Notify TD
            var id = container.getAttribute('data-td-id') || 'unknown';
            if (window.TDUI) window.TDUI.sendToTD('video:' + id + ':play');
        });

        video.addEventListener('pause', function() {
            playBtn.classList.remove('paused');
            controls.classList.remove('hidden');
            playOverlay.classList.remove('hidden');
            var id = container.getAttribute('data-td-id') || 'unknown';
            if (window.TDUI) window.TDUI.sendToTD('video:' + id + ':pause');
        });

        video.addEventListener('ended', function() {
            playBtn.classList.remove('paused');
            controls.classList.remove('hidden');
            playOverlay.classList.remove('hidden');
            var id = container.getAttribute('data-td-id') || 'unknown';
            if (window.TDUI) window.TDUI.sendToTD('video:' + id + ':ended');
        });

        // Show controls on mouse move
        container.addEventListener('mousemove', function() {
            controls.classList.remove('hidden');
            playOverlay.classList.remove('hidden');
            if (!video.paused) self._autoHideControls(controls, playOverlay, container);
        });
    },

    _autoHideControls: function(controls, playOverlay, container) {
        // Use per-container timeout to avoid cross-player interference
        if (container._tdHideTimeout) clearTimeout(container._tdHideTimeout);
        container._tdHideTimeout = setTimeout(function() {
            controls.classList.add('hidden');
            playOverlay.classList.add('hidden');
        }, 3000);
    },

    _formatTime: function(sec) {
        var m = Math.floor(sec / 60);
        var s = Math.floor(sec % 60);
        return m + ':' + (s < 10 ? '0' : '') + s;
    },

    setVolume: function(vol) {
        this._globalVolume = vol;
        this._players.forEach(function(p) { p.video.volume = vol; });
    },

    setMuted: function(muted) {
        this._globalMuted = muted;
        this._players.forEach(function(p) {
            p.video.muted = muted;
            var btn = p.container.querySelector('.td-vp-mute');
            if (btn) btn.textContent = muted ? '🔇' : '🔊';
        });
    },

    play: function(id) {
        this._players.forEach(function(p) {
            if (p.container.getAttribute('data-td-id') === id) p.video.play();
        });
    },

    pause: function(id) {
        this._players.forEach(function(p) {
            if (p.container.getAttribute('data-td-id') === id) p.video.pause();
        });
    }
};

// NOTE: No DOMContentLoaded auto-init here.
// Video player is initialized by td-core-api.js during loadContentFromJson()
// to ensure global media config (volume/mute/autoplay) is applied correctly.
