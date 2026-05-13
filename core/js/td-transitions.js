/**
 * ============================================================================
 * TouchDesigner Web UI Plugin - Transitions Module
 * ============================================================================
 * Handles page entrance and exit animations (15 types).
 */

window.TDTransitions = {
    settings: {
        type: 'fade', // Default
        duration: '0.4s',
        easing: 'ease-in-out'
    },

    init: function(config) {
        if (config) {
            this.settings = { ...this.settings, ...config };
        }
        
        // Inject dynamic transition CSS based on settings
        let styleTag = document.getElementById('td-dynamic-transitions');
        if (!styleTag) {
            styleTag = document.createElement('style');
            styleTag.id = 'td-dynamic-transitions';
            document.head.appendChild(styleTag);
        }

        const dur = this.settings.duration;
        const ease = this.settings.easing;
        
        // Setup base transition on the body/container
        // Inside TouchDesigner, body-level CSS transitions conflict with
        // the TOP blend network and cause first-frame pixelation artifacts.
        // Only apply body transitions in standalone browser mode.
        const inTD = window.TDUI && (window.TDUI._wsConnected || window.TDUI._ws);
        const bodyTransition = inTD
            ? ''
            : `body { transition: opacity ${dur} ${ease}, transform ${dur} ${ease}, filter ${dur} ${ease}, clip-path ${dur} ${ease}; }`;
        styleTag.innerHTML = `
            ${bodyTransition}
            .transition-fade-out { opacity: 0 !important; }
            .transition-slide-left-out { transform: translateX(-100vw) !important; }
            .transition-slide-left-in { transform: translateX(100vw); animation: slideInX ${dur} ${ease} forwards; }
            .transition-slide-right-out { transform: translateX(100vw) !important; }
            .transition-slide-right-in { transform: translateX(-100vw); animation: slideInX ${dur} ${ease} forwards; }
            .transition-slide-up-out { transform: translateY(-100vh) !important; }
            .transition-slide-up-in { transform: translateY(100vh); animation: slideInY ${dur} ${ease} forwards; }
            .transition-slide-down-out { transform: translateY(100vh) !important; }
            .transition-slide-down-in { transform: translateY(-100vh); animation: slideInY ${dur} ${ease} forwards; }
            .transition-zoom-in-out { transform: scale(1.5) !important; opacity: 0 !important; }
            .transition-zoom-in-in { transform: scale(0.5); opacity: 0; animation: zoomIn ${dur} ${ease} forwards; }
            .transition-zoom-out-out { transform: scale(0.5) !important; opacity: 0 !important; }
            .transition-zoom-out-in { transform: scale(1.5); opacity: 0; animation: zoomOut ${dur} ${ease} forwards; }
            .transition-flip-x-out { transform: perspective(1000px) rotateX(90deg) !important; opacity: 0 !important; }
            .transition-flip-x-in { transform: perspective(1000px) rotateX(-90deg); opacity: 0; animation: flipInX ${dur} ${ease} forwards; }
            .transition-flip-y-out { transform: perspective(1000px) rotateY(90deg) !important; opacity: 0 !important; }
            .transition-flip-y-in { transform: perspective(1000px) rotateY(-90deg); opacity: 0; animation: flipInY ${dur} ${ease} forwards; }
            .transition-blur-out { filter: blur(20px) !important; opacity: 0 !important; }
            .transition-blur-in { filter: blur(20px); opacity: 0; animation: blurIn ${dur} ${ease} forwards; }
            .transition-wipe-left-out { clip-path: inset(0 100% 0 0) !important; }
            .transition-wipe-left-in { clip-path: inset(0 0 0 100%); animation: wipeInLeft ${dur} ${ease} forwards; }
            .transition-wipe-up-out { clip-path: inset(100% 0 0 0) !important; }
            .transition-wipe-up-in { clip-path: inset(0 0 100% 0); animation: wipeInUp ${dur} ${ease} forwards; }
            .transition-glitch-out { animation: glitchOut ${dur} ${ease} forwards; }
            .transition-glitch-in { animation: glitchIn ${dur} ${ease} forwards; }
            
            /* Add helper animations */
            @keyframes slideInX { to { transform: translateX(0); } }
            @keyframes slideInY { to { transform: translateY(0); } }
            @keyframes zoomIn { to { transform: scale(1); opacity: 1; } }
            @keyframes zoomOut { to { transform: scale(1); opacity: 1; } }
            @keyframes flipInX { to { transform: perspective(1000px) rotateX(0deg); opacity: 1; } }
            @keyframes flipInY { to { transform: perspective(1000px) rotateY(0deg); opacity: 1; } }
            @keyframes blurIn { to { filter: blur(0px); opacity: 1; } }
            @keyframes wipeInLeft { to { clip-path: inset(0 0 0 0); } }
            @keyframes wipeInUp { to { clip-path: inset(0 0 0 0); } }
            
            @keyframes glitchOut {
                0% { transform: translate(0) skew(0deg); opacity: 1; }
                20% { transform: translate(-10px, 5px) skew(-10deg); opacity: 0.8; }
                40% { transform: translate(10px, -5px) skew(10deg); opacity: 0.9; }
                60% { transform: translate(-5px, 10px) skew(-5deg); opacity: 0.5; }
                80% { transform: translate(5px, -10px) skew(5deg); opacity: 0.2; }
                100% { transform: translate(0) skew(0deg); opacity: 0; }
            }
            @keyframes glitchIn {
                0% { transform: translate(0) skew(0deg); opacity: 0; }
                20% { transform: translate(10px, -5px) skew(10deg); opacity: 0.2; }
                40% { transform: translate(-10px, 5px) skew(-10deg); opacity: 0.5; }
                60% { transform: translate(5px, -10px) skew(5deg); opacity: 0.8; }
                80% { transform: translate(-5px, 10px) skew(-5deg); opacity: 0.9; }
                100% { transform: translate(0) skew(0deg); opacity: 1; }
            }
        `;

        // Apply Entrance effect only in standalone browser mode.
        // Inside TouchDesigner, the blend network (Cross/Switch TOPs)
        // handles all visual transitions — CSS animations on the body
        // fight with the TD compositor and cause first-frame corruption.
        this.enter();
    },

    enter: function() {
        const type = this.settings.type === 'curtain' ? 'fade' : this.settings.type;
        if (type === 'none') return;

        // Skip CSS entrance transitions when running inside TouchDesigner.
        // TD's transition_ext.py handles blending at the TOP level;
        // CSS body transitions cause the first rendered frame to have
        // partial opacity / filter states that look pixelated.
        if (window.TDUI && (window.TDUI._wsConnected || window.TDUI._ws)) {
            return;
        }
        
        // Add entrance class to body (standalone browser dev mode only)
        document.body.classList.add(`transition-${type}-in`);
        
        // Clean up class after animation (type captured in closure)
        const durStr = this.settings.duration || '0.4s';
        const durMs = durStr.endsWith('ms') ? parseFloat(durStr) : parseFloat(durStr) * 1000;
        setTimeout(() => {
             document.body.classList.remove(`transition-${type}-in`);
        }, durMs + 50);
    },

    exit: function(callback) {
        const type = this.settings.type === 'curtain' ? 'fade' : this.settings.type;
        if (type === 'none') {
            if (callback) callback();
            return;
        }

        // Add exit class to body
        document.body.classList.add(`transition-${type}-out`);

        // Wait for transition duration before cleanup and callback
        const durStr = this.settings.duration || '0.4s';
        const durMs = durStr.endsWith('ms') ? parseFloat(durStr) : parseFloat(durStr) * 1000;
        setTimeout(() => {
            document.body.classList.remove(`transition-${type}-out`);
            if (callback) callback();
        }, durMs);
    }
};
