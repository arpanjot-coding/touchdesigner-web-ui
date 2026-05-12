/**
 * ============================================================================
 * TouchDesigner Web UI Plugin - Toast Notification Module
 * ============================================================================
 * Usage: window.TDUI.showToast("Message saved!", "success", 3000)
 * Types: success, error, warning, info
 * TD can push toasts via WebSocket: "toast:<type>:<message>"
 */

window.TDToast = {
    _container: null,
    _icons: {
        success: '✓',
        error: '✕',
        warning: '⚠',
        info: 'ℹ'
    },

    _ensureContainer: function() {
        if (!this._container) {
            this._container = document.createElement('div');
            this._container.className = 'td-toast-container';
            this._container.id = 'td-toast-container';
            document.body.appendChild(this._container);
        }
        return this._container;
    },

    /**
     * Show a toast notification.
     * @param {string} message - Text to display
     * @param {string} type - 'success', 'error', 'warning', 'info'
     * @param {number} duration - Auto-dismiss in ms (default 3000, 0 = persistent)
     */
    show: function(message, type, duration) {
        type = type || 'info';
        duration = duration !== undefined ? duration : 3000;

        var container = this._ensureContainer();
        var toast = document.createElement('div');
        toast.className = 'td-toast td-toast--' + type;

        var icon = document.createElement('span');
        icon.className = 'td-toast-icon';
        icon.textContent = this._icons[type] || 'ℹ';

        var msg = document.createElement('span');
        msg.className = 'td-toast-message';
        msg.textContent = message;

        toast.appendChild(icon);
        toast.appendChild(msg);
        container.appendChild(toast);

        // Auto-dismiss
        if (duration > 0) {
            setTimeout(function() {
                toast.classList.add('removing');
                setTimeout(function() {
                    if (toast.parentNode) toast.parentNode.removeChild(toast);
                }, 300);
            }, duration);
        }

        // Click to dismiss
        toast.addEventListener('click', function() {
            toast.classList.add('removing');
            setTimeout(function() {
                if (toast.parentNode) toast.parentNode.removeChild(toast);
            }, 300);
        });

        return toast;
    }
};
