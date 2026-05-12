/**
 * ============================================================================
 * TouchDesigner Web UI Plugin - Stat Counter Animation Module
 * ============================================================================
 * Handles the animated count-up effect for td-stat-counter components.
 */

window.TDStatCounter = {
    init: function() {
        const counters = document.querySelectorAll('.td-stat-value');
        
        counters.forEach(counter => {
            // Find target value and duration
            const targetStr = counter.innerText || counter.getAttribute('data-target') || "0";
            
            // Extract numeric part and any suffix (like "+", "%", "K")
            const match = targetStr.match(/([\d\.]+)(.*)/);
            if (!match) return;
            
            const targetNum = parseFloat(match[1]);
            const suffix = match[2] || "";
            
            // Allow override from JSON animations block
            const rootStyle = getComputedStyle(document.documentElement);
            const durationStr = rootStyle.getPropertyValue('--td-anim-statCountDuration').trim() || '2s';
            const durationMs = parseFloat(durationStr) * 1000 || 2000;
            
            // Save target so we don't re-animate on simple content updates unless value changes
            counter.setAttribute('data-current-target', targetStr);
            
            this.animateValue(counter, 0, targetNum, durationMs, suffix);
        });
    },

    animateValue: function(obj, start, end, duration, suffix) {
        let startTimestamp = null;
        const isFloat = end % 1 !== 0;
        
        const step = (timestamp) => {
            if (!startTimestamp) startTimestamp = timestamp;
            const progress = Math.min((timestamp - startTimestamp) / duration, 1);
            
            // Easing: easeOutExpo
            const easeProgress = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
            
            const currentNum = easeProgress * (end - start) + start;
            
            obj.textContent = (isFloat ? currentNum.toFixed(1) : Math.floor(currentNum)) + suffix;
            
            if (progress < 1) {
                window.requestAnimationFrame(step);
            } else {
                obj.textContent = end + suffix; // Ensure exact final value
            }
        };
        
        window.requestAnimationFrame(step);
    }
};

// Auto-init on load
document.addEventListener('DOMContentLoaded', () => {
    // Small delay to ensure JSON has populated the initial DOM values
    setTimeout(() => {
        window.TDStatCounter.init();
    }, 100);
});
