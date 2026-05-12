/**
 * ============================================================================
 * TouchDesigner Web UI Plugin - Accordion Module
 * ============================================================================
 * Uses dynamic scrollHeight for smooth open/close transitions instead of
 * a hardcoded max-height value.
 */

window.TDAccordion = {
    init: function() {
        document.querySelectorAll('.td-accordion-header').forEach(function(header) {
            header.addEventListener('click', function() {
                var item = header.parentElement;
                var wasActive = item.classList.contains('active');
                var content = item.querySelector('.td-accordion-content');

                // Optional: auto-close others (accordion style vs toggle style)
                var parent = item.closest('.td-accordion');
                if (parent && parent.getAttribute('data-td-auto-close') === 'true') {
                    parent.querySelectorAll('.td-accordion-item').forEach(function(i) {
                        if (i !== item) {
                            i.classList.remove('active');
                            var c = i.querySelector('.td-accordion-content');
                            if (c) c.style.maxHeight = '0px';
                        }
                    });
                }

                if (!wasActive) {
                    item.classList.add('active');
                    if (content) {
                        content.style.maxHeight = content.scrollHeight + 'px';
                    }
                } else {
                    item.classList.remove('active');
                    if (content) {
                        content.style.maxHeight = '0px';
                    }
                }

                // Report to TD
                if (window.TDUI && window.TDUI.sendToTD) {
                    var itemId = item.getAttribute('data-td-id');
                    window.TDUI.sendToTD('accordion_toggled:' + itemId + ':' + !wasActive);
                }
            });
        });
    }
};

document.addEventListener('DOMContentLoaded', function() {
    setTimeout(function() { window.TDAccordion.init(); }, 100);
});
