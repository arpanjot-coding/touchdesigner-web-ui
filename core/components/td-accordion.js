/**
 * ============================================================================
 * TouchDesigner Web UI Plugin - Accordion Module
 * ============================================================================
 */

window.TDAccordion = {
    init: function() {
        document.querySelectorAll('.td-accordion-header').forEach(header => {
            header.addEventListener('click', () => {
                const item = header.parentElement;
                const wasActive = item.classList.contains('active');
                
                // Optional: auto-close others (accordion style vs toggle style)
                const parent = item.closest('.td-accordion');
                if (parent && parent.getAttribute('data-td-auto-close') === 'true') {
                    parent.querySelectorAll('.td-accordion-item').forEach(i => i.classList.remove('active'));
                }
                
                if (!wasActive) {
                    item.classList.add('active');
                } else {
                    item.classList.remove('active');
                }
                
                // Report to TD
                if (window.TDUI && window.TDUI.sendToTD) {
                    const itemId = item.getAttribute('data-td-id');
                    window.TDUI.sendToTD(`accordion_toggled:${itemId}:${!wasActive}`);
                }
            });
        });
    }
};

document.addEventListener('DOMContentLoaded', () => {
    setTimeout(() => { window.TDAccordion.init(); }, 100);
});
