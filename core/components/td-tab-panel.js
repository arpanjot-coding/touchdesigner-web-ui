/**
 * ============================================================================
 * TouchDesigner Web UI Plugin - Tab Panel Module
 * ============================================================================
 */

window.TDTabPanel = {
    init: function() {
        document.querySelectorAll('.td-tab-panel').forEach(panel => {
            const headers = panel.querySelectorAll('.td-tab-header');
            const contents = panel.querySelectorAll('.td-tab-content');
            
            headers.forEach((header, index) => {
                header.addEventListener('click', () => {
                    // Remove active from all
                    headers.forEach(h => h.classList.remove('active'));
                    contents.forEach(c => c.classList.remove('active'));
                    
                    // Add active to clicked
                    header.classList.add('active');
                    if (contents[index]) contents[index].classList.add('active');
                    
                    // Report to TD
                    if (window.TDUI && window.TDUI.sendToTD) {
                        const panelId = panel.getAttribute('data-td-id');
                        const headerId = header.getAttribute('data-td-id');
                        window.TDUI.sendToTD(`tab_changed:${panelId}:${headerId}:${index}`);
                    }
                });
            });
        });
    }
};

document.addEventListener('DOMContentLoaded', () => {
    setTimeout(() => { window.TDTabPanel.init(); }, 100);
});
