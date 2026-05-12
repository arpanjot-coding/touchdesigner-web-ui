"""
============================================================================
TouchDesigner Web UI — Session Analytics Extension
============================================================================
Tracks user sessions in booth/kiosk environments:
  - Session start/end with duration
  - Page dwell times (how long on each page)
  - Button presses
  - Drop-off tracking (which page was active when session timed out)

Data is exported to CSV by default. One file per day.

Usage:
    The Bootstrap COMP creates an 'analytics' Container COMP at project1
    level. The transition_ext calls into this extension automatically
    on page changes, button presses, and idle resets.
"""

import time
import json
import os
import csv
import uuid


class WebUIAnalyticsExt:

    def __init__(self, ownerComp):
        self.ownerComp = ownerComp

        # Active session state
        self._session_id = None
        self._session_start = None
        self._current_page = ''
        self._page_enter_time = None
        self._page_dwells = []       # [{page, enter, exit, dwell_ms}, ...]
        self._button_presses = []    # [{page, button_id, action, time}, ...]
        self._pages_visited = []     # Ordered list of page names

        # Completed sessions (buffered for batch export)
        self._completed_sessions = 0

        print("[Analytics] Extension initialized.")
        run("args[0]._setup()", self, delayFrames=10, delayRef=ownerComp)

    # ------------------------------------------------------------------ #
    #   SETUP
    # ------------------------------------------------------------------ #

    def _setup(self):
        """Create custom parameters and dashboard table."""
        if any(p.name == 'Analytics' for p in self.ownerComp.customPages):
            return

        page = self.ownerComp.appendCustomPage('Analytics')

        en = page.appendToggle('Enabled', label='Enable Analytics')[0]
        en.val = True; en.default = True

        page.appendStr('Sessionid', label='Current Session')[0].readOnly = True

        st = page.appendStr('Sessionstatus', label='Status')[0]
        st.readOnly = True; st.val = 'Waiting for first interaction'

        sc = page.appendStr('Sessioncount', label='Total Sessions')[0]
        sc.readOnly = True; sc.val = '0'

        # Export settings
        exp = self.ownerComp.appendCustomPage('Export')

        ep = exp.appendStr('Exportpath', label='Export Path')[0]
        ep.val = ''  # Empty = project_folder/analytics/

        exp.appendPulse('Exportnow', label='Force Export Now')
        exp.appendPulse('Cleardata', label='Clear Session Files')

        # Dashboard table
        dash = self.ownerComp.op('analytics_dashboard')
        if not dash:
            dash = self.ownerComp.create(tableDAT, 'analytics_dashboard')
            dash.nodeX = 0; dash.nodeY = -200
        self._refreshDashboard()

        print("[Analytics] Setup complete. Export path: <project>/analytical_data/")

    # ------------------------------------------------------------------ #
    #   SESSION LIFECYCLE
    # ------------------------------------------------------------------ #

    def StartSession(self, start_page=''):
        """Called on first interaction after idle or boot."""
        try:
            if not self.ownerComp.par.Enabled.eval():
                return
        except:
            pass

        self._session_id = str(uuid.uuid4())[:8]
        self._session_start = time.time()
        self._current_page = start_page
        self._page_enter_time = time.time()
        self._page_dwells = []
        self._button_presses = []
        self._pages_visited = [start_page] if start_page else []

        try:
            self.ownerComp.par.Sessionid = self._session_id
            self.ownerComp.par.Sessionstatus = f'Active — {start_page}'
        except:
            pass

        self._refreshDashboard()
        print(f"[Analytics] Session {self._session_id} started on '{start_page}'")

    def EndSession(self, reason='idle_timeout'):
        """Called on idle timeout or manual reset."""
        if not self._session_id:
            return

        # Close current page dwell
        if self._current_page and self._page_enter_time:
            dwell_ms = int((time.time() - self._page_enter_time) * 1000)
            self._page_dwells.append({
                'page': self._current_page,
                'enter': self._page_enter_time,
                'exit': time.time(),
                'dwell_ms': dwell_ms
            })

        duration_ms = int((time.time() - self._session_start) * 1000)
        drop_off_page = self._current_page

        session_data = {
            'session_id': self._session_id,
            'start_time': self._session_start,
            'end_time': time.time(),
            'duration_ms': duration_ms,
            'duration_readable': self._formatDuration(duration_ms),
            'pages_visited': list(self._pages_visited),
            'unique_pages': list(set(self._pages_visited)),
            'total_page_views': len(self._pages_visited),
            'drop_off_page': drop_off_page,
            'end_reason': reason,
            'page_dwells': list(self._page_dwells),
            'button_presses': list(self._button_presses)
        }

        # Export to CSV
        self._exportSessionCSV(session_data)

        self._completed_sessions += 1
        try:
            self.ownerComp.par.Sessionstatus = f'Ended ({reason})'
            self.ownerComp.par.Sessioncount = str(self._completed_sessions)
            self.ownerComp.par.Sessionid = ''
        except:
            pass

        print(f"[Analytics] Session {self._session_id} ended: "
              f"{self._formatDuration(duration_ms)}, "
              f"{len(self._pages_visited)} pages, "
              f"drop-off: '{drop_off_page}' ({reason})")

        # Reset
        self._session_id = None
        self._session_start = None
        self._current_page = ''
        self._page_enter_time = None
        self._page_dwells = []
        self._button_presses = []
        self._pages_visited = []
        self._refreshDashboard()

    @property
    def is_active(self):
        return self._session_id is not None

    # ------------------------------------------------------------------ #
    #   EVENT TRACKING
    # ------------------------------------------------------------------ #

    def TrackPageEnter(self, page_name):
        """Called by transition_ext on every GoToPage."""
        if not self._session_id:
            # Auto-start session on first page view
            self.StartSession(page_name)
            return

        # Close previous page dwell
        if self._current_page and self._page_enter_time:
            dwell_ms = int((time.time() - self._page_enter_time) * 1000)
            self._page_dwells.append({
                'page': self._current_page,
                'enter': self._page_enter_time,
                'exit': time.time(),
                'dwell_ms': dwell_ms
            })

        self._current_page = page_name
        self._page_enter_time = time.time()
        self._pages_visited.append(page_name)

        try:
            self.ownerComp.par.Sessionstatus = f'Active — {page_name}'
        except:
            pass

        self._refreshDashboard()

    def TrackButtonPress(self, page_name, button_id, action):
        """Called by transition_ext on button events."""
        if not self._session_id:
            return
        self._button_presses.append({
            'page': page_name,
            'button_id': button_id,
            'action': action,
            'time': time.time()
        })

    # ------------------------------------------------------------------ #
    #   CSV EXPORT
    # ------------------------------------------------------------------ #

    def _getExportPath(self):
        """Returns the export directory, creating it if needed."""
        try:
            custom_path = self.ownerComp.par.Exportpath.eval()
            if custom_path and custom_path.strip():
                path = custom_path.strip()
            else:
                path = os.path.join(project.folder, 'analytical_data')
        except:
            path = os.path.join(project.folder, 'analytical_data')

        os.makedirs(path, exist_ok=True)
        return path

    def _exportSessionCSV(self, session_data):
        """Appends session summary and page dwells to daily CSV files."""
        try:
            export_dir = self._getExportPath()
            date_str = time.strftime('%Y-%m-%d')

            # ── Sessions summary CSV ──
            sessions_file = os.path.join(export_dir, f'sessions_{date_str}.csv')
            file_exists = os.path.exists(sessions_file)
            with open(sessions_file, 'a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                if not file_exists:
                    writer.writerow([
                        'session_id', 'start_time', 'end_time',
                        'duration_ms', 'duration_readable',
                        'total_pages', 'unique_pages',
                        'drop_off_page', 'end_reason',
                        'pages_path', 'total_buttons'
                    ])
                s = session_data
                writer.writerow([
                    s['session_id'],
                    time.strftime('%H:%M:%S', time.localtime(s['start_time'])),
                    time.strftime('%H:%M:%S', time.localtime(s['end_time'])),
                    s['duration_ms'],
                    s['duration_readable'],
                    s['total_page_views'],
                    len(s['unique_pages']),
                    s['drop_off_page'],
                    s['end_reason'],
                    ' > '.join(s['pages_visited']),
                    len(s['button_presses'])
                ])

            # ── Page dwells CSV ──
            dwells_file = os.path.join(export_dir, f'page_dwells_{date_str}.csv')
            file_exists = os.path.exists(dwells_file)
            with open(dwells_file, 'a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                if not file_exists:
                    writer.writerow([
                        'session_id', 'page_name',
                        'enter_time', 'exit_time', 'dwell_ms'
                    ])
                for dwell in session_data['page_dwells']:
                    writer.writerow([
                        session_data['session_id'],
                        dwell['page'],
                        time.strftime('%H:%M:%S', time.localtime(dwell['enter'])),
                        time.strftime('%H:%M:%S', time.localtime(dwell['exit'])),
                        dwell['dwell_ms']
                    ])

            # ── Button presses CSV ──
            if session_data['button_presses']:
                buttons_file = os.path.join(export_dir, f'buttons_{date_str}.csv')
                file_exists = os.path.exists(buttons_file)
                with open(buttons_file, 'a', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    if not file_exists:
                        writer.writerow([
                            'session_id', 'page_name',
                            'button_id', 'action', 'time'
                        ])
                    for bp in session_data['button_presses']:
                        writer.writerow([
                            session_data['session_id'],
                            bp['page'],
                            bp['button_id'],
                            bp['action'],
                            time.strftime('%H:%M:%S', time.localtime(bp['time']))
                        ])

            print(f"[Analytics] CSV exported to {export_dir}")

        except Exception as e:
            print(f"[Analytics] CSV export error: {e}")

    # ------------------------------------------------------------------ #
    #   DASHBOARD
    # ------------------------------------------------------------------ #

    def _refreshDashboard(self):
        """Updates the live dashboard Table DAT."""
        dash = self.ownerComp.op('analytics_dashboard')
        if not dash:
            return
        dash.clear()
        dash.appendRow(['Metric', 'Value'])
        dash.appendRow(['Session Active', 'Yes' if self._session_id else 'No'])
        dash.appendRow(['Session ID', self._session_id or '—'])
        if self._session_start:
            elapsed = int(time.time() - self._session_start)
            dash.appendRow(['Elapsed', f'{elapsed}s'])
        else:
            dash.appendRow(['Elapsed', '—'])
        dash.appendRow(['Current Page', self._current_page or '—'])
        dash.appendRow(['Pages Visited', str(len(self._pages_visited))])
        dash.appendRow(['Button Presses', str(len(self._button_presses))])
        dash.appendRow(['Total Sessions', str(self._completed_sessions)])

        # Show page journey
        if self._pages_visited:
            dash.appendRow(['Journey', ' > '.join(self._pages_visited[-10:])])

    # ------------------------------------------------------------------ #
    #   PULSE HANDLERS
    # ------------------------------------------------------------------ #

    def onPulse(self, par):
        if par.name == 'Exportnow':
            if self._session_id:
                self.EndSession('manual_export')
            print("[Analytics] Manual export triggered.")
        elif par.name == 'Cleardata':
            self._clearExportFiles()

    def _clearExportFiles(self):
        """Deletes all CSV files in the export directory."""
        try:
            export_dir = self._getExportPath()
            for f in os.listdir(export_dir):
                if f.endswith('.csv'):
                    os.remove(os.path.join(export_dir, f))
                    print(f"[Analytics] Deleted: {f}")
            print("[Analytics] All CSV data cleared.")
        except Exception as e:
            print(f"[Analytics] Clear error: {e}")

    # ------------------------------------------------------------------ #
    #   UTILITIES
    # ------------------------------------------------------------------ #

    @staticmethod
    def _formatDuration(ms):
        """Converts milliseconds to human readable string."""
        secs = ms // 1000
        mins = secs // 60
        secs = secs % 60
        if mins > 0:
            return f'{mins}m {secs}s'
        return f'{secs}s'
