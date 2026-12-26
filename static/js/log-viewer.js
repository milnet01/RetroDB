/**
 * RetroDB Universal Log Viewer
 * Client-side parsing, filtering, and rendering of log files across all categories.
 */

const LogViewer = {
    // State
    rawLines: [],
    sessions: [],
    currentView: 'grouped',
    activeLevels: new Set(['INFO', 'WARNING', 'ERROR']),
    activeModule: '',
    searchTerm: '',
    searchDebounce: null,
    gameDebounce: null,
    activeOutcome: '',         // Scraping logs: 'success' | 'skipped' | 'error' | 'has_errors' | ''
    gameTerm: '',              // Scraping logs: lower-cased game name search
    currentFile: null,
    currentCategory: '',       // Active category tab filter ('' = all)
    loadedCategory: '',        // Category of the currently loaded file
    allFiles: [],              // All log files from API
    categoryCounts: {},        // { scraping: 3, rom_tools: 1, ... }

    // Category display names. A getter: this file loads before the deferred
    // bundle that defines t(), so evaluating t() here threw (Pass 59.86).
    get CATEGORY_LABELS() {
        return {
            'scraping': t('Scraping'),
            'rom_tools': t('ROM Tools'),
            'rom_reports': t('Reports'),
            'image_resize': t('Image Resize'),
            'system': t('System')
        };
    },

    // Session-start patterns (only meaningful for scraping logs). `kind`:
    // 'search' is the scraper's own search line, 'job' a bulk scrape's
    // per-game line, which the scraper's search line follows at once.
    // A skipped game writes only its 'skip' line (services/jobs/bulk_scrape.py).
    SESSION_PATTERNS: [
        {
            kind: 'search',
            regex: /Searching for: '(.+?)' on system: (.+?) \(folder:/,
            extract: (m) => ({ title: m[1], system: m[2] })
        },
        {
            kind: 'job',
            regex: /Scraping: (.+?) for (.+)$/,
            extract: (m) => ({ title: m[1], system: m[2] })
        },
        {
            kind: 'skip',
            module: 'services.jobs.bulk_scrape',
            regex: /^Skipping (.+?) - /,
            extract: (m) => ({ title: m[1], system: '' })
        }
    ],

    // Outcome patterns. Anchored: the image dedup's "Skipping duplicate
    // screenshot" lines are not a skipped game.
    OUTCOME_SUCCESS: /^Updated .+ with \d+ fields? from/,
    OUTCOME_SKIPPED: /^(Skipping (?!duplicate )|No updates for )/,
    OUTCOME_NO_RESULTS: /^No results (for|passed match filter)/,
    // The bulk scrape's outcome line names the game as the library knows it;
    // a Steam game is searched by its app number.
    OUTCOME_TITLE: /^(?:Updated (.+?) with \d+ fields? from|No updates for (.+)$|No results for (.+)$|No results passed match filter \([^)]*\) for (.+)$)/,

    // Line parse regex: "YYYY-MM-DD HH:MM:SS | LEVEL    | request-id | module | message"
    // (log_manager's file format). The request ID ('-' or 8 hex digits) is
    // optional so older four-field files still read.
    LINE_REGEX: /^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}:\d{2}) \| (\w+)\s*\| (?:(?:-|[0-9a-f]{8}) \| )?([^ |]+)\s*\| (.*)$/,

    // =========================================================================
    // INITIALIZATION
    // =========================================================================

    init() {
        this.loadFileList();

        document.getElementById('logFileSelect').addEventListener('change', (e) => {
            if (e.target.value) this.loadFile(e.target.value);
        });

        document.getElementById('logSearch').addEventListener('input', (e) => {
            clearTimeout(this.searchDebounce);
            this.searchDebounce = setTimeout(() => {
                this.searchTerm = e.target.value.trim().toLowerCase();
                this.render();
            }, 300);
        });

        document.getElementById('logGameFilter').addEventListener('input', (e) => {
            clearTimeout(this.gameDebounce);
            this.gameDebounce = setTimeout(() => {
                this.gameTerm = e.target.value.trim().toLowerCase();
                this.render();
            }, 300);
        });

        document.getElementById('timeFrom').addEventListener('change', () => this.render());
        document.getElementById('timeTo').addEventListener('change', () => this.render());
    },

    // =========================================================================
    // CATEGORY TABS
    // =========================================================================

    setCategory(category, btn) {
        this.currentCategory = category;

        // Update tab active state
        document.querySelectorAll('.category-tab').forEach(tab => tab.classList.remove('active'));
        btn.classList.add('active');
        this.syncPressed();

        // Re-populate file dropdown with filtered files
        this.populateFileDropdown();
    },

    updateCategoryCounts() {
        const countEl = (id, count) => {
            const el = document.getElementById(id);
            if (el) el.textContent = count || 0;
        };

        let total = 0;
        for (const c in this.categoryCounts) {
            total += this.categoryCounts[c];
        }

        countEl('countAll', total);
        countEl('countScraping', this.categoryCounts['scraping']);
        countEl('countRomTools', this.categoryCounts['rom_tools']);
        countEl('countReports', this.categoryCounts['rom_reports']);
        countEl('countImageResize', this.categoryCounts['image_resize']);
        countEl('countSystem', this.categoryCounts['system']);
    },

    // =========================================================================
    // FILE LOADING
    // =========================================================================

    async loadFileList() {
        try {
            const data = await API.get('/api/logs/files');
            if (!data.success) throw new Error(data.error || 'log file list refused');

            this.allFiles = data.files;
            this.categoryCounts = data.category_counts || {};
            this.updateCategoryCounts();
            this.populateFileDropdown();
        } catch (e) {
            console.error('Error loading log file list:', e);
            const select = document.getElementById('logFileSelect');
            select.innerHTML = `<option value="">${escapeHtml(t('Could not load the log files'))}</option>`;
            showNotification(t('Could not load the log files'), 'error');
        }
    },

    populateFileDropdown() {
        const select = document.getElementById('logFileSelect');
        const files = this.currentCategory
            ? this.allFiles.filter(f => f.category === this.currentCategory)
            : this.allFiles;

        select.innerHTML = `<option value="">${t('-- Select log file --')}</option>`;

        files.forEach(f => {
            const sizeKB = (f.size / 1024).toFixed(1);
            const opt = document.createElement('option');
            opt.value = f.filename;

            // Show category prefix when viewing "All"
            const label = this.currentCategory
                ? `${f.date} (${sizeKB} KB)`
                : `[${this.CATEGORY_LABELS[f.category] || f.category}] ${f.date} (${sizeKB} KB)`;
            opt.textContent = label;
            select.appendChild(opt);
        });

        // If current file is still in the filtered list, keep it selected
        if (this.currentFile && files.some(f => f.filename === this.currentFile)) {
            select.value = this.currentFile;
        } else if (files.length > 0) {
            // Auto-select most recent file
            select.value = files[0].filename;
            this.loadFile(files[0].filename);
        } else {
            // No files in this category
            this.currentFile = null;
            document.getElementById('fileActions').style.display = 'none';
            document.getElementById('logStatsBar').style.display = 'none';
            document.getElementById('logContainer').innerHTML =
                `<div class="log-empty"><div class="log-empty-message">${t('No log files in this category')}</div></div>`;
        }
    },

    async loadFile(filename) {
        this.currentFile = filename;
        const container = document.getElementById('logContainer');
        container.innerHTML = `<div class="log-loading"><div class="loading-spinner"></div> ${t('Loading log file...')}</div>`;

        // Show file action buttons
        document.getElementById('fileActions').style.display = 'flex';

        try {
            const data = await API.get(`/api/logs/content/${encodeURIComponent(filename)}`);
            // Another file was picked while this one loaded; it owns the view.
            if (this.currentFile !== filename) return;
            if (!data.success) {
                container.innerHTML = `<div class="log-empty"><div class="log-empty-message">${escapeHtml(data.error || t('Error loading file'))}</div></div>`;
                return;
            }

            this.loadedCategory = data.category || '';
            this.parseContent(data.content);

            // Smart view mode: grouped for scraping, flat for everything else
            this.applySmartViewMode();
            this.render();
        } catch (e) {
            if (this.currentFile !== filename) return;
            container.innerHTML = `<div class="log-empty"><div class="log-empty-message">${t('Error loading log file')}</div></div>`;
            console.error('Error loading log file:', e);
        }
    },

    applySmartViewMode() {
        const isScrapingLog = this.loadedCategory === 'scraping';
        // Game and outcome filters read sessions, which only scraping logs have
        const scrapeOnly = ['viewToggleGroup', 'viewToggleSep', 'statSessionsWrap',
                            'scrapeFilterGroup', 'scrapeFilterSep'];
        scrapeOnly.forEach(id => {
            document.getElementById(id).style.display = isScrapingLog ? '' : 'none';
        });
        this.currentView = isScrapingLog ? 'grouped' : 'flat';

        // Update button active states
        document.querySelectorAll('.view-btn').forEach(b => {
            b.classList.toggle('active', b.dataset.view === this.currentView);
        });
    },

    // =========================================================================
    // FILE ACTIONS
    // =========================================================================

    downloadFile() {
        if (!this.currentFile) return;
        window.open(`/api/logs/download/${encodeURIComponent(this.currentFile)}`, '_blank');
    },

    deleteFile() {
        if (!this.currentFile) return;
        const filename = this.currentFile;

        showConfirm(t('Delete Log File'), t('Are you sure you want to delete "{filename}"?', {filename: filename}), async () => {
            try {
                const resp = await fetch(`/api/logs/delete/${encodeURIComponent(filename)}`, {
                    method: 'DELETE'
                });
                const data = await resp.json();
                if (data.cleared) {
                    // Today's log is emptied, not removed: it stays listed.
                    showNotification(t("Today's log cleared"), 'success');
                    await this.loadFile(filename);
                    // The list too, so its size label shows the emptied file.
                    await this.loadFileList();
                } else if (data.success) {
                    showNotification(t('Log file deleted'), 'success');
                    this.currentFile = null;
                    document.getElementById('fileActions').style.display = 'none';
                    await this.loadFileList();
                } else {
                    showNotification(data.error || t('Failed to delete'), 'error');
                }
            } catch (e) {
                showNotification(t('Error deleting log file'), 'error');
            }
        });
    },

    // =========================================================================
    // PARSING
    // =========================================================================

    parseContent(content) {
        const lines = content.split('\n');
        this.rawLines = [];

        for (let i = 0; i < lines.length; i++) {
            const raw = lines[i];
            if (!raw.trim()) continue;

            const match = raw.match(this.LINE_REGEX);
            if (match) {
                this.rawLines.push({
                    lineNumber: i + 1,
                    date: match[1],
                    time: match[2],
                    timestamp: match[1] + ' ' + match[2],
                    level: match[3],
                    module: match[4],
                    message: match[5]
                });
            } else {
                // Non-matching lines (continuation, etc.) — attach to previous line
                if (this.rawLines.length > 0) {
                    this.rawLines[this.rawLines.length - 1].message += '\n' + raw;
                }
            }
        }

        // Only build sessions for scraping logs
        if (this.loadedCategory === 'scraping') {
            this.buildSessions();
        } else {
            this.sessions = [];
        }

        this.populateModuleDropdown();
    },

    buildSessions() {
        this.sessions = [];
        let currentSession = null;

        for (const line of this.rawLines) {
            let sessionStart = null;
            let kind = null;
            for (const pattern of this.SESSION_PATTERNS) {
                if (pattern.module && line.module !== pattern.module) continue;
                const m = line.message.match(pattern.regex);
                if (m) {
                    sessionStart = pattern.extract(m);
                    kind = pattern.kind;
                    break;
                }
            }

            // A bulk scrape's game line is followed by the scraper's own
            // search line for the same game: one game, one entry.
            if (kind === 'search' && currentSession
                    && currentSession.kind === 'job' && !currentSession.searched) {
                currentSession.searched = true;
                sessionStart = null;
            }

            if (sessionStart) {
                if (currentSession) {
                    this.finalizeSession(currentSession);
                    this.sessions.push(currentSession);
                }
                currentSession = {
                    title: sessionStart.title,
                    searchedAs: '',
                    system: sessionStart.system,
                    kind: kind,
                    searched: false,
                    startTime: line.time,
                    endTime: line.time,
                    lines: [line],
                    outcome: 'unknown',
                    hasErrors: false
                };
            } else if (currentSession) {
                currentSession.lines.push(line);
                currentSession.endTime = line.time;
            } else {
                currentSession = {
                    title: t('Pre-session log entries'),
                    searchedAs: '',
                    system: '',
                    startTime: line.time,
                    endTime: line.time,
                    lines: [line],
                    outcome: 'unknown',
                    hasErrors: false
                };
            }
        }

        if (currentSession) {
            this.finalizeSession(currentSession);
            this.sessions.push(currentSession);
        }
    },

    // CRITICAL counts as an error wherever lines are sorted or counted.
    isErrorLevel(level) {
        return level === 'ERROR' || level === 'CRITICAL';
    },

    finalizeSession(session) {
        for (const line of session.lines) {
            line.session = session;
            if (this.isErrorLevel(line.level)) session.hasErrors = true;
            const named = line.message.match(this.OUTCOME_TITLE);
            const title = named && named.slice(1).find(Boolean);
            if (title && title !== session.title) {
                session.searchedAs = session.title;
                session.title = title;
            }
        }
        for (let i = session.lines.length - 1; i >= 0; i--) {
            const line = session.lines[i];
            if (this.OUTCOME_SUCCESS.test(line.message)) {
                session.outcome = 'success';
                return;
            }
            if (this.OUTCOME_SKIPPED.test(line.message)) {
                session.outcome = 'skipped';
                return;
            }
            if (this.isErrorLevel(line.level) || this.OUTCOME_NO_RESULTS.test(line.message)) {
                session.outcome = 'error';
                return;
            }
        }
    },

    // =========================================================================
    // FILTERING
    // =========================================================================

    _matchesFilters(line, timeFrom, timeTo) {
        // CRITICAL lines ride the ERROR toggle; DEBUG has its own.
        const level = line.level === 'CRITICAL' ? 'ERROR' : line.level;
        if (!this.activeLevels.has(level)) return false;
        if (this.activeModule && line.module !== this.activeModule) return false;
        if (timeFrom && line.time < timeFrom) return false;
        if (timeTo && line.time > timeTo) return false;
        if (this.loadedCategory === 'scraping' && (this.activeOutcome || this.gameTerm)
                && !(line.session && this._sessionMatches(line.session))) return false;
        if (this.searchTerm) {
            const haystack = (line.message + ' ' + line.module + ' ' + line.level).toLowerCase();
            if (!haystack.includes(this.searchTerm)) return false;
        }
        return true;
    },

    // The outcome and game filters pick whole games, so a game's lines show
    // or hide together in both views.
    _sessionMatches(session) {
        if (this.activeOutcome === 'has_errors') {
            if (!session.hasErrors) return false;
        } else if (this.activeOutcome && session.outcome !== this.activeOutcome) {
            return false;
        }
        if (this.gameTerm) {
            const names = (session.title + ' ' + session.searchedAs).toLowerCase();
            if (!names.includes(this.gameTerm)) return false;
        }
        return true;
    },

    getFilteredLines() {
        const timeFrom = document.getElementById('timeFrom').value || '';
        const timeTo = document.getElementById('timeTo').value || '';
        return this.rawLines.filter(line => this._matchesFilters(line, timeFrom, timeTo));
    },

    getFilteredSessions() {
        const timeFrom = document.getElementById('timeFrom').value || '';
        const timeTo = document.getElementById('timeTo').value || '';

        return this.sessions.map(session => {
            const filteredLines = session.lines.filter(line => this._matchesFilters(line, timeFrom, timeTo));
            return { ...session, filteredLines };
        }).filter(s => s.filteredLines.length > 0);
    },

    // =========================================================================
    // RENDERING
    // =========================================================================

    // Flat view draws only the newest FLAT_PAGE matching lines; the button
    // adds older ones. Grouped view draws a session's lines when it opens.
    FLAT_PAGE: 2000,
    flatLimit: 2000,
    groupedView: [],

    // A screen reader hears which filter buttons are on (design standards §11)
    syncPressed() {
        document.querySelectorAll('.category-tab, .level-btn, .view-btn').forEach(b =>
            b.setAttribute('aria-pressed', b.classList.contains('active') ? 'true' : 'false'));
    },

    render() {
        this.syncPressed();
        this.flatLimit = this.FLAT_PAGE;
        if (this.currentView === 'grouped') {
            this.renderGrouped();
        } else {
            this.renderFlat();
        }
    },

    renderFlat(keepPosition) {
        const filtered = this.getFilteredLines();
        this.updateStats(filtered.length, null);

        const container = document.getElementById('logContainer');

        if (filtered.length === 0) {
            container.innerHTML = `<div class="log-empty"><div class="log-empty-message">${t('No log lines match current filters')}</div></div>`;
            return;
        }

        // Lines run oldest to newest, so the newest page is the tail and
        // the "older" button sits at the top.
        const start = Math.max(0, filtered.length - this.flatLimit);
        const chunks = [];
        if (start > 0) {
            const next = Math.min(this.FLAT_PAGE, start);
            chunks.push(`<div class="log-flat-more">` +
                `<span>${this.escapeHtml(t('Showing newest {shown} of {total}', {shown: formatNumber(filtered.length - start), total: formatNumber(filtered.length)}))}</span> ` +
                `<button type="button" class="log-file-btn" data-on-click="LogViewer.showOlderLines">${this.escapeHtml(tn('Show {n} older line', 'Show {n} older lines', next))}</button>` +
                `</div>`);
        }
        for (let i = start; i < filtered.length; i++) {
            chunks.push(this.renderLine(filtered[i]));
        }
        container.innerHTML = chunks.join('');

        // Keep the line that was on top before the older ones were added in view.
        if (keepPosition) {
            const lines = container.querySelectorAll('.log-line');
            const anchor = lines[lines.length - keepPosition.prevShown];
            if (anchor) anchor.scrollIntoView({block: 'start'});
        }
    },

    showOlderLines() {
        const prevShown = document.querySelectorAll('#logContainer .log-line').length;
        this.flatLimit += this.FLAT_PAGE;
        this.renderFlat({prevShown});
    },

    renderGrouped() {
        const filtered = this.getFilteredSessions();
        const totalLines = filtered.reduce((sum, s) => sum + s.filteredLines.length, 0);
        this.updateStats(totalLines, filtered.length);

        const container = document.getElementById('logContainer');

        if (filtered.length === 0) {
            container.innerHTML = `<div class="log-empty"><div class="log-empty-message">${t('No sessions match current filters')}</div></div>`;
            return;
        }

        this.groupedView = filtered;
        const chunks = [];
        for (let i = 0; i < filtered.length; i++) {
            const session = filtered[i];
            const badgeClass = session.outcome;
            const badgeLabel = {success: t('Updated'), skipped: t('Skipped'),
                                error: t('Failed')}[session.outcome] || '...';

            chunks.push(`<div class="log-session" data-session="${i}">`);
            chunks.push(`<button type="button" class="log-session-header" aria-expanded="false" data-on-click="LogViewer.toggleSession" data-args="${actionArgs('$this')}">`);
            chunks.push(`<span class="session-toggle">\u25B6</span>`);
            chunks.push(`<span class="session-title">${this.escapeHtml(session.title)}</span>`);
            if (session.system) {
                chunks.push(`<span class="session-system">${this.escapeHtml(session.system)}</span>`);
            }
            chunks.push(`<span class="session-time">${this.escapeHtml(session.startTime)}</span>`);
            chunks.push(`<span class="session-badge ${badgeClass}">${badgeLabel}</span>`);
            chunks.push(`<span class="session-line-count">${tn('{n} line', '{n} lines', session.filteredLines.length)}</span>`);
            chunks.push(`</button>`);

            chunks.push(`<div class="log-session-body"></div></div>`);
        }

        container.innerHTML = chunks.join('');
    },

    renderLine(line) {
        const message = this.highlightSearch(line.message);

        // Pass 36.4 — lineNumber / time / level flow from a log file on disk
        // and land inside innerHTML'd template strings. Escape each one so
        // a malformed rotated-log parser emitting `INFO"><script>` (or a
        // log file a user has write access to) can't smuggle a payload.
        // `level` additionally gets allowlisted before it's used as a CSS
        // class name — arbitrary attacker content would otherwise become
        // a selector and the unquoted class attribute would swallow it.
        const LEVELS = new Set(['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']);
        const rawLevel = String(line.level || '');
        const levelClass = LEVELS.has(rawLevel.toUpperCase()) ? rawLevel.toUpperCase() : 'UNKNOWN';
        const lineNumberSafe = this.escapeHtml(String(line.lineNumber || ''));
        const timeSafe = this.escapeHtml(String(line.time || ''));
        const levelSafe = this.escapeHtml(rawLevel);

        return `<div class="log-line level-${levelClass}">` +
            `<span class="log-line-number">${lineNumberSafe}</span>` +
            `<span class="log-line-time">${timeSafe}</span>` +
            `<span class="log-line-level ${levelClass}">${levelSafe}</span>` +
            `<span class="log-line-module">${this.shortenModule(this.escapeHtml(line.module))}</span>` +
            `<span class="log-line-message">${message}</span>` +
            `</div>`;
    },

    // Takes raw text and returns escaped HTML. Matches are found in the raw
    // text, then each piece is escaped, so a search for "amp" or "lt" never
    // splits an entity like &amp;.
    highlightSearch(text) {
        if (!this.searchTerm) return this.escapeHtml(text);
        const regex = new RegExp(`(${this.escapeRegex(this.searchTerm)})`, 'gi');
        // split() with one capture group puts the matches at odd indexes.
        return String(text).split(regex).map((piece, i) => i % 2
            ? `<span class="search-highlight">${this.escapeHtml(piece)}</span>`
            : this.escapeHtml(piece)
        ).join('');
    },

    shortenModule(mod) {
        // Generic module name shortening for readability
        return mod
            .replace('scraper.scrape_', '')
            .replace('scraper.', '')
            .replace('services.jobs.', 'jobs/')
            .replace('services.', '');
    },

    // =========================================================================
    // STATS
    // =========================================================================

    updateStats(showingCount, sessionCount) {
        const bar = document.getElementById('logStatsBar');
        bar.style.display = 'flex';

        document.getElementById('statTotal').textContent = formatNumber(this.rawLines.length);
        document.getElementById('statShowing').textContent = formatNumber(showingCount);

        let info = 0, warn = 0, error = 0;
        for (const line of this.rawLines) {
            if (line.level === 'INFO') info++;
            else if (line.level === 'WARNING') warn++;
            else if (this.isErrorLevel(line.level)) error++;
        }
        document.getElementById('statInfo').textContent = formatNumber(info);
        document.getElementById('statWarn').textContent = formatNumber(warn);
        document.getElementById('statError').textContent = formatNumber(error);

        const sessionsEl = document.getElementById('statSessions');
        if (sessionsEl) {
            sessionsEl.textContent = formatNumber(sessionCount !== null ? sessionCount : this.sessions.length);
        }
    },

    // =========================================================================
    // UI INTERACTIONS
    // =========================================================================

    toggleLevel(level, btn) {
        btn.classList.toggle('active');
        if (this.activeLevels.has(level)) {
            this.activeLevels.delete(level);
        } else {
            this.activeLevels.add(level);
        }
        this.render();
    },

    setView(view, btn) {
        this.currentView = view;
        document.querySelectorAll('.view-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        this.render();
    },

    setModuleFilter(module) {
        this.activeModule = module;
        this.render();
    },

    setOutcomeFilter(outcome) {
        this.activeOutcome = outcome;
        this.render();
    },

    resetFilters() {
        // Reset levels
        this.activeLevels = new Set(['INFO', 'WARNING', 'ERROR']);
        document.querySelectorAll('.level-btn').forEach(btn =>
            btn.classList.toggle('active', this.activeLevels.has(btn.dataset.level)));

        // Reset time
        document.getElementById('timeFrom').value = '';
        document.getElementById('timeTo').value = '';

        // Reset module
        this.activeModule = '';
        document.getElementById('logModuleFilter').value = '';

        // Reset search, outcome and game
        this.searchTerm = '';
        document.getElementById('logSearch').value = '';
        this.activeOutcome = '';
        document.getElementById('logOutcomeFilter').value = '';
        this.gameTerm = '';
        document.getElementById('logGameFilter').value = '';

        // Reapply smart view mode
        this.applySmartViewMode();

        this.render();
    },

    populateModuleDropdown() {
        const modules = new Set();
        for (const line of this.rawLines) {
            modules.add(line.module);
        }

        const select = document.getElementById('logModuleFilter');
        const current = select.value;
        select.innerHTML = `<option value="">${t('All Sources')}</option>`;

        const sorted = [...modules].sort();
        for (const mod of sorted) {
            const opt = document.createElement('option');
            opt.value = mod;
            opt.textContent = this.shortenModule(mod);
            select.appendChild(opt);
        }

        // Restore previous selection if still valid; otherwise drop the
        // filter too, or a source the menu no longer shows hides every line.
        if (current && modules.has(current)) {
            select.value = current;
        } else if (this.activeModule && !modules.has(this.activeModule)) {
            this.activeModule = '';
        }
    },

    toggleSession(headerEl) {
        const sessionEl = headerEl.parentElement;
        const open = sessionEl.classList.toggle('open');
        headerEl.setAttribute('aria-expanded', String(open));
        const body = sessionEl.querySelector('.log-session-body');
        const session = this.groupedView[Number(sessionEl.dataset.session)];
        if (!body) return;
        body.innerHTML = open && session
            ? session.filteredLines.map(line => this.renderLine(line)).join('')
            : '';
    },

    // =========================================================================
    // UTILITIES
    // =========================================================================

    escapeHtml(text) {
        if (typeof window.escapeHtml === 'function') return window.escapeHtml(text);
        if (!text) return '';
        const map = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;' };
        return text.replace(/[&<>"']/g, m => map[m]);
    },

    escapeRegex(str) {
        return str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    }
};

window.LogViewer = LogViewer;

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', () => {
    LogViewer.init();
});
