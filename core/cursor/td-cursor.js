/**
 * ============================================================================
 * TouchDesigner Web UI Plugin - Visual Cursor Module
 * ============================================================================
 * Handles the creation, visibility, and positional tracking of the visual 
 * TouchDesigner mouse ring.
 */

window.TDCursor = {
    element: null,

    isControlledByTD: false,

    idleTimer: null,
    idleTimeout: 3,
    isHiddenByIdle: false,

    resetIdleTimer: function() {
        if (!this.element) return;
        
        if (this.isHiddenByIdle) {
            this.element.style.opacity = '1';
            this.isHiddenByIdle = false;
        }

        clearTimeout(this.idleTimer);
        
        if (this.idleTimeout > 0 && this.element.style.display !== 'none') {
            this.idleTimer = setTimeout(() => {
                this.isHiddenByIdle = true;
                this.element.style.opacity = '0';
            }, this.idleTimeout * 1000);
        }
    },

    // Initialize the cursor DOM element
    init: function() {
        if (!document.getElementById('td-custom-cursor')) {
            const cursor = document.createElement('div');
            cursor.id = 'td-custom-cursor';
            document.body.appendChild(cursor);
            this.element = cursor;
            
            // Set initial opacity to 0 to prevent top-left flicker before first mouse move
            cursor.style.opacity = '0';

            // Reactive press animations
            document.addEventListener('mousedown', () => cursor.classList.add('pressed'));
            document.addEventListener('mouseup', () => cursor.classList.remove('pressed'));

            // Fallback to track native mouse movement for testing in Chrome
            // Only runs if TouchDesigner has not started sending explicit coordinates
            document.addEventListener('mousemove', (e) => {
                window.TDCursor.resetIdleTimer();
                if (!window.TDCursor.isControlledByTD) {
                    if (cursor.style.opacity === '0' && !window.TDCursor.isHiddenByIdle) {
                        cursor.style.opacity = '1';
                    }
                    cursor.style.transform = `translate(${e.clientX}px, ${e.clientY}px) translate(-50%, -50%)`;
                }
            });
        }
    },

    // Toggle visibility (Called by the JSON settings parser)
    toggle: function(show) {
        if (this.element) {
            this.element.style.display = show ? 'block' : 'none';
        }
    }
};

// Expose explicit cursor update function to TouchDesigner Python
window.updateTDCursor = function(u, v) {
    if (window.TDCursor.element) {
        window.TDCursor.isControlledByTD = true; // Shield against physical mouse interference
        
        window.TDCursor.resetIdleTimer();

        // Show cursor now that we have a real position
        if (window.TDCursor.element.style.opacity === '0' && !window.TDCursor.isHiddenByIdle) {
            window.TDCursor.element.style.opacity = '1';
        }

        const x = u * window.innerWidth;
        const y = (1.0 - v) * window.innerHeight;
        // Hardware Accelerated GPU Transform (prevents 60FPS Layout Thrashing)
        window.TDCursor.element.style.transform = `translate(${x}px, ${y}px) translate(-50%, -50%)`;
    }
};

// Boot up
document.addEventListener('DOMContentLoaded', () => {
    window.TDCursor.init();
});
