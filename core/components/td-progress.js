/**
 * ============================================================================
 * TouchDesigner Web UI Plugin - Progress Bar Module
 * ============================================================================
 * Reads the percentage value from .td-progress-value text content and
 * sets the corresponding .td-progress-fill width. Watches for dynamic
 * content updates via MutationObserver.
 */

window.TDProgress = {
    init: function() {
        document.querySelectorAll('.td-progress').forEach(function(progress) {
            var valueEl = progress.querySelector('.td-progress-value');
            var fillEl = progress.querySelector('.td-progress-fill');
            if (!valueEl || !fillEl) return;

            // Set initial fill width
            window.TDProgress._updateFill(valueEl, fillEl);

            // Watch for content changes (TD pushes new values via setContent)
            var observer = new MutationObserver(function() {
                window.TDProgress._updateFill(valueEl, fillEl);
            });
            observer.observe(valueEl, { childList: true, characterData: true, subtree: true });
        });
    },

    _updateFill: function(valueEl, fillEl) {
        var text = valueEl.textContent.trim();
        // Extract numeric value from text like "75%", "75", "75/100"
        var match = text.match(/([\d.]+)/);
        if (match) {
            var val = parseFloat(match[1]);
            // Clamp to 0-100
            val = Math.max(0, Math.min(100, val));
            fillEl.style.width = val + '%';
        }
    }
};

document.addEventListener('DOMContentLoaded', function() {
    setTimeout(function() { window.TDProgress.init(); }, 150);
});
