/**
 * RetroDB Shared Utilities Module
 * Common functions used across all pages
 * Version: 1.16.0
 */

// Initialize the RetroDB namespace
window.RetroDB = window.RetroDB || {};

// =============================================================================
// UTILITY FUNCTIONS
// =============================================================================

/**
 * Newest-search-wins guard. begin() numbers a search and returns a function
 * that says whether that search is still the newest; a slower, older reply
 * checks it and drops itself (the two game-search boxes use this).
 */
function createLatestGuard() {
    let newest = 0;
    return {
        begin() {
            const mine = ++newest;
            return () => mine === newest;
        }
    };
}

/**
 * A failed first load of a collection page (tags, lists, wishlist): a toast
 * and a line in the grid. The caller skips this when the page already shows
 * its items, so a failed reload keeps them.
 */
function showLoadFailure(gridId, apiMessage, fallbackText) {
    showNotification(apiMessage || fallbackText, 'error');
    const grid = document.getElementById(gridId);
    grid.style.display = '';
    grid.innerHTML = '<div class="text-muted">' + escapeHtml(fallbackText) + '</div>';
}

/**
 * One save at a time: a second click while the button is disabled does
 * nothing, so a double click cannot make two rows. Runs work(), turns an
 * error into a toast with errorText, and re-enables the button.
 */
async function saveOnce(btn, work, errorText) {
    if (btn.disabled) return;
    btn.disabled = true;
    try {
        await work();
    } catch (e) {
        console.error(errorText, e);
        showNotification(errorText, 'error');
    } finally {
        btn.disabled = false;
    }
}

/**
 * Marks the one chosen button of a set, for sight (.active) and for screen
 * readers (aria-pressed), which a class alone does not reach.
 */
function markChosen(selector, isChosen) {
    document.querySelectorAll(selector).forEach(b => {
        const chosen = isChosen(b);
        b.classList.toggle('active', chosen);
        b.setAttribute('aria-pressed', chosen ? 'true' : 'false');
    });
}

/**
 * Debounce function to limit execution rate
 * @param {Function} func - Function to debounce
 * @param {number} wait - Wait time in milliseconds
 * @returns {Function} - Debounced function
 */
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

/**
 * Throttle function to limit execution frequency
 * @param {Function} func - Function to throttle
 * @param {number} limit - Minimum time between calls in ms
 * @returns {Function} - Throttled function
 */
function throttle(func, limit) {
    let inThrottle;
    return function(...args) {
        if (!inThrottle) {
            func.apply(this, args);
            inThrottle = true;
            setTimeout(() => inThrottle = false, limit);
        }
    };
}

/**
 * Format bytes to human readable string, in the reader's size units
 * @param {number} bytes - Size in bytes
 * @param {number} decimals - Decimal places
 * @returns {string} - Formatted string
 */
function formatBytes(bytes, decimals = 2) {
    const units = window.NUMBER_STYLE ? window.NUMBER_STYLE.units : ['B', 'KB', 'MB', 'GB', 'TB', 'PB'];
    if (!bytes) return '0 ' + units[0];

    const k = 1024;
    const i = Math.min(Math.floor(Math.log(bytes) / Math.log(k)), units.length - 1);

    return formatNumber(parseFloat((bytes / Math.pow(k, i)).toFixed(Math.max(decimals, 0)))) + ' ' + units[i];
}

/**
 * Format number with spaces as thousand separators (e.g., 12573 → 12 573) and
 * the reader's decimal mark. window.NUMBER_STYLE is number_style() in
 * services/formatters.py; a page without it reads as English.
 * @param {number} num - Number to format
 * @returns {string} - Formatted string
 */
function formatNumber(num) {
    if (num === null || num === undefined) return '0';
    const [whole, fraction] = num.toString().split('.');
    const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
    if (fraction === undefined) return grouped;
    return grouped + (window.NUMBER_STYLE ? window.NUMBER_STYLE.decimal : '.') + fraction;
}

/**
 * Format a ratio as "X / Y" with proper number formatting
 * @param {number} numerator
 * @param {number} denominator
 * @returns {string} - Formatted ratio string
 */
function formatRatio(numerator, denominator) {
    return `${formatNumber(numerator)} / ${formatNumber(denominator)}`;
}

/**
 * The stored playtime text for a pending HLTB match, as the save routes expect
 * it: 'Main: 6.5 hrs | Main+Extras: 8 hrs | 100%: 12 hrs'. A time the search
 * did not find is already '--' in the pending data. The server builds the same
 * text in services/hltb_service.py playtime_text (which leaves a missing time
 * out); services/playtime.py parses it.
 * @param {{main_story: string, main_extra: string, completionist: string}} pending
 * @returns {string}
 */
function formatHltbPlaytime(pending) {
    // RAWG's one figure is an average, not a story time (spec PASS-59-786 §3).
    if (pending.average) return `Average: ${pending.average}`;
    return `Main: ${pending.main_story} | Main+Extras: ${pending.main_extra} | 100%: ${pending.completionist}`;
}

/**
 * One stored play time ('2.5 hrs', '42 mins') in the reader's language; any
 * other text comes back as it is. The server twin is play_time_filter in
 * services/template_filters.py.
 * @param {string|null} value
 * @returns {string|null}
 */
function playTimeValue(value) {
    const m = /^(\d+(?:\.\d+)?) (hrs|mins)$/.exec(value || '');
    if (!m) return value;
    return m[2] === 'hrs' ? t('{n} hrs', {n: Number(m[1])}) : t('{n} mins', {n: Number(m[1])});
}

/**
 * A whole stored play time ('Main: 2 hrs | 100%: 5 hrs') in the reader's
 * language, '' for none. The server twin is play_time_text_filter.
 * @param {string|null} estimate
 * @returns {string}
 */
function playTimeText(estimate) {
    const names = {'Main': t('Main Story'), 'Main+Extras': t('Main + Extras'),
                   '100%': t('Completionist'), 'Average': t('Average')};
    return (estimate || '').split('|').map(part => {
        const [name, time] = part.trim().split(': ');
        return time ? `${names[name] || name}: ${playTimeValue(time)}` : name;
    }).join(' | ');
}

/**
 * The words that say where a saved or looked-up play time came from, as plain
 * text ('' for no known source). The server twin is play_time_source in
 * templates/_macros/game_page.html.
 * @param {string|null} source - 'igdb', 'rawg', 'manual', 'hltb' or empty
 * @param {number|null} reports - IGDB's count of reports behind the times
 * @returns {string}
 */
function playTimeSourceText(source, reports) {
    if (source === 'igdb') {
        return reports
            ? (tn('Times from IGDB ({count} report)', 'Times from IGDB ({count} reports)', reports))
            : t('Times from IGDB');
    }
    if (source === 'rawg') return t('Average play time from RAWG');
    if (source === 'manual') return t('Typed in by hand');
    if (source === 'hltb') return t('From HowLongToBeat');
    return '';
}

/**
 * playTimeSourceText as a line of HTML. RAWG's line is the credit link RAWG's
 * terms ask for. '' for no known source.
 * @param {string|null} source
 * @param {number|null} reports
 * @returns {string}
 */
function playTimeSourceHtml(source, reports) {
    const text = playTimeSourceText(source, reports);
    if (!text) return '';
    const words = escapeHtml(text);
    const line = source === 'rawg'
        ? `<a href="https://rawg.io/" target="_blank" rel="noopener noreferrer">${words}</a>`
        : words;
    return `<div class="play-time-source">${line}</div>`;
}

// =============================================================================
// I18N (Pass 43.3) — client-side string translation
// =============================================================================
// Source-text message IDs, same convention as the server `_()` path.
// `window.I18N` (JS UI strings) and `window.FIELD_LABELS` (canonical genre /
// perspective / dimension / modes / game_structure labels) are emitted once per
// full-page render in base.html, locale-aware. See docs/specs/i18n.md §6/§7.

/**
 * Translate a UI string by its English source text.
 * @param {string} msgid - English source string (must be a literal at call
 *   sites so build_js.py / pybabel can extract it).
 * @param {Object} [params] - Optional {key: value} for `{key}` brace
 *   substitution, e.g. t('Scraped {n} games', {n: 5}). A number is written
 *   with formatNumber, so pass an ID as String(id).
 * @returns {string} - Translated string, or the source if untranslated.
 */
function t(msgid, params) {
    let s = (window.I18N && window.I18N[msgid]) || msgid;
    if (params) {
        for (const k in params) {
            const value = typeof params[k] === 'number' ? formatNumber(params[k]) : params[k];
            s = s.split('{' + k + '}').join(value);
        }
    }
    return s;
}

/**
 * Translate a counted message in the form the language uses for that count.
 * @param {string} one - English singular, a literal, e.g. '{n} game'.
 * @param {string} many - English plural, a literal, e.g. '{n} games'.
 * @param {number} count - The number the form follows.
 * @param {Object} [params] - More {key: value}. {n} and {count} hold the
 *   formatted count unless given here.
 * @returns {string}
 */
function tn(one, many, count, params) {
    const n = Math.abs(Number(count)) || 0;
    const forms = window.I18N_PLURALS && window.I18N_PLURALS[one];
    const index = Number((window.PLURAL_INDEX || '')[n < 200 ? n : 100 + n % 100] || 0);
    let s = forms ? forms[index] || forms[forms.length - 1] : n === 1 ? one : many;
    const shown = formatNumber(count);
    const values = Object.assign({n: shown, count: shown}, params);
    for (const k in values) {
        s = s.split('{' + k + '}').join(values[k]);
    }
    return s;
}

/**
 * Disable a button and show "⏳ label" while its action runs. Returns the
 * function that enables it again and puts back the markup it had, so no
 * handler retypes the button's icon and label.
 * @param {HTMLElement} btn
 * @param {string} busyLabel - Already translated, e.g. t('Saving...').
 * @returns {function(): void}
 */
function setButtonBusy(btn, busyLabel) {
    const original = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<span class="btn-icon">⏳</span> ' + escapeHtml(busyLabel);
    return () => {
        btn.disabled = false;
        btn.innerHTML = original;
    };
}

/**
 * Translate a canonical multi-value field label for display. The stored /
 * submitted value stays canonical English — this only changes the visible label.
 * @param {string} value - Comma-separated canonical value (e.g. "Action, RPG").
 * @returns {string} - Same structure with each token translated; unknown tokens
 *   (user-added values) pass through unchanged.
 */
function tField(value) {
    if (!value) return '';
    const labels = window.FIELD_LABELS || {};
    return value
        .split(',')
        .map(tok => tok.trim())
        .filter(Boolean)
        .map(tok => labels[tok] || tok)
        .join(', ');
}

/**
 * Escape HTML entities
 * @param {string} text - Text to escape
 * @returns {string} - Escaped text
 */
function escapeHtml(text) {
    if (!text) return '';
    const map = {
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#039;'
    };
    return String(text).replace(/[&<>"']/g, m => map[m]);
}

/**
 * The `data-args` attribute value for a delegated action (main.js
 * `initializeDelegatedActions`), escaped for a double-quoted attribute:
 * `data-on-click="openEditListModal" data-args="${actionArgs(list.id)}"`.
 * @param {...*} args - JSON-serialisable values, or "$this" / "$event" tokens
 * @returns {string}
 */
function actionArgs(...args) {
    return escapeHtml(JSON.stringify(args));
}

/**
 * Pass 29.4 — safely parse a localStorage value as JSON.
 *
 * A corrupted or tampered value (bad quotes, truncated string, attacker-
 * modified content) previously threw in JSON.parse and bubbled to the page
 * load, breaking the whole script. This helper returns the fallback value
 * in that case and removes the poison entry so the page recovers on next
 * reload.
 *
 * @param {string} key - localStorage key
 * @param {*} fallback - Value to return when parse fails or key is missing
 * @returns {*} parsed value, or `fallback` on any failure
 */
function safeParseJSON(key, fallback, storage) {
    // Pass 36.5 — accept an optional `storage` arg so the same wrapper
    // handles both localStorage (cross-session persistence: queues,
    // preferences) AND sessionStorage (per-tab state: page scroll,
    // filter-restore). sessionStorage entries survive a reload and can
    // be hand-edited via DevTools, so they carry the same poison-entry
    // failure mode as localStorage.
    const store = storage || localStorage;
    let raw;
    try {
        raw = store.getItem(key);
    } catch (e) {
        return fallback;
    }
    if (raw === null || raw === undefined) return fallback;
    try {
        return JSON.parse(raw);
    } catch (e) {
        console.warn(`safeParseJSON: could not parse ${key}, removing poison entry`, e);
        try { store.removeItem(key); } catch (_) { /* ignore */ }
        return fallback;
    }
}

/**
 * Copy text to clipboard
 * @param {string} text - Text to copy
 * @returns {Promise<boolean>} - Success status
 */
async function copyToClipboard(text) {
    try {
        await navigator.clipboard.writeText(text);
        return true;
    } catch (err) {
        // Fallback for older browsers and plain-HTTP pages, where
        // navigator.clipboard is missing. execCommand says false on failure.
        const textArea = document.createElement('textarea');
        textArea.value = text;
        textArea.style.position = 'fixed';
        textArea.style.opacity = '0';
        document.body.appendChild(textArea);
        textArea.select();
        try {
            const copied = document.execCommand('copy');
            document.body.removeChild(textArea);
            return copied;
        } catch (e) {
            document.body.removeChild(textArea);
            return false;
        }
    }
}

// =============================================================================
// LOCAL STORAGE HELPERS
// =============================================================================

const Storage = {
    /**
     * Get item from localStorage with optional default
     * @param {string} key - Storage key
     * @param {*} defaultValue - Default if not found
     * @returns {*} - Stored value or default
     */
    get(key, defaultValue = null) {
        try {
            const item = localStorage.getItem(key);
            if (item === null) return defaultValue;
            return JSON.parse(item);
        } catch (e) {
            console.warn(`Error reading localStorage key "${key}":`, e);
            return defaultValue;
        }
    },
    
    /**
     * Set item in localStorage
     * @param {string} key - Storage key
     * @param {*} value - Value to store
     * @returns {boolean} - Success status
     */
    set(key, value) {
        try {
            localStorage.setItem(key, JSON.stringify(value));
            return true;
        } catch (e) {
            console.warn(`Error writing localStorage key "${key}":`, e);
            return false;
        }
    },
    
    /**
     * Remove item from localStorage
     * @param {string} key - Storage key
     */
    remove(key) {
        try {
            localStorage.removeItem(key);
        } catch (e) {
            console.warn(`Error removing localStorage key "${key}":`, e);
        }
    },
};

// =============================================================================
// API HELPER
// =============================================================================

// Pass 41.12.A — default fetch timeout. Without an AbortController, a
// hung server (or a request that fell into a captive portal) blocks the
// pending Promise indefinitely; the spinner spins forever and the user
// has no recovery path short of reload. 30 s is generous enough for the
// largest legitimate API payload (card-data + filter-aggregates) on a
// slow network and short enough to surface a stuck connection.
const _API_DEFAULT_TIMEOUT_MS = 30000;

function _withTimeout(opts) {
    if (opts && opts.signal) {
        return { opts, cleanup: null };  // caller controls cancellation
    }
    const ac = new AbortController();
    // A timeout aborts with its own reason, so it still logs (see
    // _logApiError) while a caller's or page-unload abort does not.
    const timeoutId = setTimeout(
        () => ac.abort(new DOMException('API request timed out', 'TimeoutError')),
        _API_DEFAULT_TIMEOUT_MS);
    return {
        opts: Object.assign({}, opts, { signal: ac.signal }),
        cleanup: () => clearTimeout(timeoutId),
    };
}

// PASS-59-80: leaving a page aborts its in-flight polls; that is not an
// error, so an AbortError stays out of the console. It still rejects.
function _logApiError(label, error) {
    if (error && error.name === 'AbortError') return;
    console.error(label, error);
}

// PASS-59-114: a failed request rejects with the server's own message when
// the reply is the JSON envelope ({success: false, error}), so a caller's
// catch can show it. The envelope is on `.data`, the status on `.status`.
async function _apiHttpError(response) {
    let body = null;
    try { body = await response.json(); } catch (_) { /* non-JSON body */ }
    const msg = body && typeof body.error === 'string' && body.error
        ? body.error : `HTTP ${response.status}`;
    const err = new Error(msg);
    err.status = response.status;
    err.data = body;
    return err;
}

// PASS-59-627: the one place a request's timeout, error log and cleanup live.
// `build(opts)` returns the fetch init for the verb.
async function _apiFetch(label, url, options, build) {
    const { opts, cleanup } = _withTimeout(options);
    try {
        const response = await fetch(url, build(opts));
        if (!response.ok) {
            throw await _apiHttpError(response);
        }
        return await response.json();
    } catch (error) {
        _logApiError(label, error);
        throw error;
    } finally {
        if (cleanup) cleanup();
    }
}

// The server's own message from a failed API call, else the page's fallback.
function failMessage(err, fallback) {
    return (err && err.status && err.message) ? err.message : fallback;
}

// The JSON body of a fetch reply. A server error page is not JSON: the page
// gets a failure naming the status, not "Network error".
function readJsonReply(response) {
    return response.json().catch(() => ({success: false,
        error: t('The server answered with an error.') + ' (' + response.status + ')'}));
}

// A job-status poller for a page: asks `url` every 2 s while `show(status)`
// returns true; a miss is shown by `onMiss(err)`, the next ask comes 5 s
// later, and after 10 misses in a row `onGiveUp()` lets the user try again.
// Calling the returned function again restarts the one chain, never a second.
// `onDone(status)` runs once the job is no longer running.
function createJobPoller({ url, show, onMiss, onGiveUp, onDone }) {
    let timer = null;
    let misses = 0;
    async function poll() {
        clearTimeout(timer);
        try {
            const status = await API.get(url);
            misses = 0;
            if (show(status)) timer = setTimeout(poll, 2000);
            else if (onDone) onDone(status);
        } catch (err) {
            onMiss(err);
            if (++misses < 10) timer = setTimeout(poll, 5000);
            else onGiveUp();
        }
    }
    return poll;
}

const API = {
    /**
     * Make a GET request
     * @param {string} url - API endpoint
     * @param {Object} options - Fetch options (pass `signal` to opt out of default 30s timeout)
     * @returns {Promise<Object>} - Response data
     */
    async get(url, options = {}) {
        return _apiFetch('API GET error:', url, options, opts => ({
            method: 'GET',
            ...opts
        }));
    },

    /**
     * Make a POST request
     * @param {string} url - API endpoint
     * @param {Object} data - Request body
     * @param {Object} options - Fetch options (pass `signal` to opt out of default 30s timeout)
     * @returns {Promise<Object>} - Response data
     */
    async post(url, data = {}, options = {}) {
        return _apiFetch('API POST error:', url, options, opts => ({
            ...opts,
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                ...opts.headers
            },
            body: JSON.stringify(data),
        }));
    },

    /**
     * Make a POST request with FormData
     * @param {string} url - API endpoint
     * @param {FormData} formData - Form data
     * @param {Object} options - Fetch options (pass `signal` to opt out of default 30s timeout)
     * @returns {Promise<Object>} - Response data
     */
    async postForm(url, formData, options = {}) {
        return _apiFetch('API POST form error:', url, options, opts => ({
            method: 'POST',
            body: formData,
            signal: opts.signal,
        }));
    }
};

// =============================================================================
// NOTIFICATION SYSTEM
// =============================================================================

const Notifications = {
    container: null,        // polite (success/info/warning)
    assertiveContainer: null,  // Pass 36.10 — errors announced immediately

    // Configurable timeouts in seconds (can be set from settings)
    // These are defaults that can be overridden by window.NOTIFICATION_TIMEOUTS
    timeouts: {
        success: 3,
        info: 3,
        warning: 5,
        error: 8
    },

    /**
     * Initialize notification containers and load settings.
     *
     * Pass 36.10 — WCAG 4.1.3 Status Messages: warning/info/success should
     * be announced at idle (`aria-live="polite"`), but errors and
     * critical alerts need `aria-live="assertive"` so a screen-reader
     * user hears them mid-utterance. One container can't carry both
     * severities — split into two regions and route by notification type.
     */
    init() {
        if (!this.container) {
            // One box in the corner holds both regions, errors on top, so
            // their cards stack instead of covering each other.
            const stack = document.createElement('div');
            stack.className = 'notification-stack';
            const region = (id, role, live) => {
                const el = document.createElement('div');
                el.id = id;
                el.className = 'notification-container';
                el.setAttribute('role', role);
                el.setAttribute('aria-live', live);
                el.setAttribute('aria-atomic', 'false');
                stack.appendChild(el);
                return el;
            };
            this.assertiveContainer = region('notification-container-assertive', 'alert', 'assertive');
            this.container = region('notification-container', 'status', 'polite');
            document.body.appendChild(stack);
        }
        // Load timeouts from global settings if available
        if (window.NOTIFICATION_TIMEOUTS) {
            this.timeouts = { ...this.timeouts, ...window.NOTIFICATION_TIMEOUTS };
        }
    },

    _containerFor(type) {
        return type === 'error' ? this.assertiveContainer : this.container;
    },

    /**
     * Get duration for a notification type
     * @param {string} type - Notification type
     * @param {number} customDuration - Custom duration (if provided)
     * @returns {number} Duration in ms
     */
    getDuration(type, customDuration) {
        // If custom duration was explicitly provided, use it
        if (customDuration !== undefined) {
            return customDuration;
        }
        // Use configured timeout for this type (in seconds, convert to ms)
        const timeoutSeconds = this.timeouts[type] || this.timeouts.info || 3;
        return timeoutSeconds * 1000;
    },

    /**
     * Show a notification
     * @param {string} message - Notification message
     * @param {string} type - Type (success, error, warning, info)
     * @param {number} duration - Duration in ms (optional, uses settings if not provided)
     */
    show(message, type = 'info', duration) {
        this.init();

        const actualDuration = this.getDuration(type, duration);

        // Pass 36.10 — route error notifications into the assertive
        // container; polite lane serves success/info/warning.
        const container = this._containerFor(type);

        // Cap max visible notifications to prevent DOM bloat
        const MAX_NOTIFICATIONS = 8;
        const existing = container.querySelectorAll('.notification');
        if (existing.length >= MAX_NOTIFICATIONS) {
            // Remove oldest (first) notifications beyond limit
            for (let i = 0; i <= existing.length - MAX_NOTIFICATIONS; i++) {
                existing[i].remove();
            }
        }

        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;

        // Use themed icons if available, fallback to emoji
        const fallbackIcons = { success: '✅', error: '❌', warning: '⚠️', info: 'ℹ️' };
        const icon = typeof getThemedIcon === 'function'
            ? getThemedIcon(type, fallbackIcons[type])
            : (fallbackIcons[type] || fallbackIcons.info);

        notification.innerHTML = `
            <span class="notification-icon">${icon}</span>
            <span class="notification-message">${escapeHtml(message)}</span>
            <button type="button" class="notification-close" aria-label="${escapeHtml(t('Close'))}" data-on-click="removeParent" data-args="${actionArgs('$this')}">×</button>
        `;

        container.appendChild(notification);

        // Animate in
        requestAnimationFrame(() => {
            notification.classList.add('show');
        });

        // Auto remove (0 = never auto-remove)
        if (actualDuration > 0) {
            setTimeout(() => {
                notification.classList.remove('show');
                setTimeout(() => notification.remove(), 300);
            }, actualDuration);
        }

        return notification;
    },

    success(message, duration) {
        return this.show(message, 'success', duration);
    },

    error(message, duration) {
        return this.show(message, 'error', duration);
    },

    warning(message, duration) {
        return this.show(message, 'warning', duration);
    },

    info(message, duration) {
        return this.show(message, 'info', duration);
    },

    // Pass 52.2 — screen-reader progress announcements.
    _announceRegion: null,
    _lastAnnounceAt: 0,
    ANNOUNCE_THROTTLE_MS: 3000,

    /**
     * Announce a job-progress milestone to screen readers WITHOUT a visible
     * toast. Long-running polled jobs (bulk scrape, RA/PSN sync, image-resize)
     * update the toast DOM silently, so a screen-reader user hears nothing
     * between "start" and "done". This speaks periodic milestones + completion
     * via a dedicated visually-hidden polite region, separate from the visible
     * notification stack.
     *
     * Time-throttled (>= ANNOUNCE_THROTTLE_MS between spoken updates) so rapid
     * poll ticks don't flood the reader — "milestones, not every row". Pass
     * {force:true} for completion so it's never dropped by the throttle.
     *
     * @param {string} message - already-localized text (callers wrap with t()).
     * @param {{force?: boolean}} [opts]
     */
    announce(message, { force = false } = {}) {
        if (!message) return;
        const now = Date.now();
        if (!force && now - this._lastAnnounceAt < this.ANNOUNCE_THROTTLE_MS) return;
        this._lastAnnounceAt = now;
        if (!this._announceRegion) {
            let region = document.getElementById('a11y-progress-announce');
            if (!region) {
                region = document.createElement('div');
                region.id = 'a11y-progress-announce';
                region.className = 'visually-hidden';
                region.setAttribute('role', 'status');
                region.setAttribute('aria-live', 'polite');
                region.setAttribute('aria-atomic', 'true');
                document.body.appendChild(region);
            }
            this._announceRegion = region;
        }
        this._announceRegion.textContent = message;
    }
};

// Global shorthand - duration is optional, uses configured timeouts if not provided
function showNotification(message, type = 'info', duration) {
    return Notifications.show(message, type, duration);
}

// =============================================================================
// LOADING STATES
// =============================================================================

const LoadingState = {
    /**
     * Show loading overlay
     * @param {string} message - Loading message
     * @returns {HTMLElement} - Loading element
     */
    show(message = 'Loading...') {
        let overlay = document.getElementById('loading-overlay');
        if (!overlay) {
            overlay = document.createElement('div');
            overlay.id = 'loading-overlay';
            overlay.className = 'loading-overlay';
            overlay.setAttribute('role', 'status');
            overlay.setAttribute('aria-live', 'polite');
            overlay.setAttribute('aria-busy', 'true');
            overlay.innerHTML = `
                <div class="loading-content">
                    <div class="loading-spinner"></div>
                    <span class="loading-text">${escapeHtml(message)}</span>
                </div>
            `;
            document.body.appendChild(overlay);
        } else {
            overlay.querySelector('.loading-text').textContent = message;
        }
        overlay.classList.add('active');
        return overlay;
    },
    
    /**
     * Hide loading overlay
     */
    hide() {
        const overlay = document.getElementById('loading-overlay');
        if (overlay) {
            overlay.classList.remove('active');
        }
    },
    
    /**
     * Update loading message
     * @param {string} message - New message
     */
    update(message) {
        const overlay = document.getElementById('loading-overlay');
        if (overlay) {
            overlay.querySelector('.loading-text').textContent = message;
        }
    }
};

// =============================================================================
// DOM HELPERS
// =============================================================================

function _buildElement(tag, attrs) {
    const el = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([key, value]) => {
        if (key === 'className') {
            el.className = value;
        } else if (key === 'dataset') {
            Object.entries(value).forEach(([k, v]) => { el.dataset[k] = v; });
        } else if (key.startsWith('on') && typeof value === 'function') {
            el.addEventListener(key.slice(2).toLowerCase(), value);
        } else {
            el.setAttribute(key, value);
        }
    });
    return el;
}

const DOM = {
    /**
     * Query selector shorthand
     * @param {string} selector - CSS selector
     * @param {Element} context - Parent element
     * @returns {Element|null}
     */
    $(selector, context = document) {
        return context.querySelector(selector);
    },
    
    /**
     * Query selector all shorthand
     * @param {string} selector - CSS selector
     * @param {Element} context - Parent element
     * @returns {NodeList}
     */
    $$(selector, context = document) {
        return context.querySelectorAll(selector);
    },
    
    /**
     * Create element with attributes. String `content` is assigned as
     * `textContent` (safe) — call `DOM.createHTML(tag, attrs, html)` for
     * explicit innerHTML when the caller has already sanitized the string.
     *
     * Pass 36.7 — the old form treated string content as innerHTML, giving
     * every future caller an easy XSS footgun baked into the API.
     *
     * @param {string} tag - Tag name
     * @param {Object} attrs - Attributes
     * @param {string|Element|Element[]} content - Inner content (text for strings)
     * @returns {Element}
     */
    create(tag, attrs = {}, content = '') {
        const el = _buildElement(tag, attrs);
        if (content !== null && content !== undefined && content !== '') {
            if (typeof content === 'string') {
                el.textContent = content;
            } else if (Array.isArray(content)) {
                content.forEach((c) => el.appendChild(c));
            } else {
                el.appendChild(content);
            }
        }
        return el;
    },

    /**
     * Create element and assign pre-sanitized HTML to innerHTML. Use only
     * when the caller has escaped every user-controlled interpolation.
     *
     * @param {string} tag - Tag name
     * @param {Object} attrs - Attributes
     * @param {string} html - Pre-escaped inner HTML
     * @returns {Element}
     */
    createHTML(tag, attrs = {}, html = '') {
        const el = _buildElement(tag, attrs);
        if (html) el.innerHTML = html;
        return el;
    },
    
    /**
     * Toggle element visibility
     * @param {Element|string} el - Element or selector
     * @param {boolean} show - Show or hide
     */
    toggle(el, show) {
        const element = typeof el === 'string' ? document.querySelector(el) : el;
        if (element) {
            element.style.display = show ? '' : 'none';
        }
    },
    
    /**
     * Add event listener with delegation
     * @param {Element} parent - Parent element
     * @param {string} event - Event type
     * @param {string} selector - Child selector
     * @param {Function} handler - Event handler
     */
    delegate(parent, event, selector, handler) {
        parent.addEventListener(event, function(e) {
            const target = e.target.closest(selector);
            if (target && parent.contains(target)) {
                handler.call(target, e, target);
            }
        });
    },

    /**
     * Run change(), which rebuilds or removes part of container, without
     * dropping keyboard focus to the page top (design standards §11
     * "Keyboard"). Focus goes back to the same control if it still exists
     * (same data-id / data-value and name), else to the control now in the
     * same place, else to fallback. Does nothing extra when focus is elsewhere.
     * @param {Element} container - Element whose contents change() replaces
     * @param {Function} change - The rebuild or removal
     * @param {Element} [fallback] - Focused when container has no control left
     */
    keepFocus(container, change, fallback) {
        const active = document.activeElement;
        if (!container || !active || active === document.body || !container.contains(active)) {
            change();
            return;
        }
        const controls = () => [...container.querySelectorAll(
            'button, a[href], input, select, textarea, [tabindex]:not([tabindex="-1"])')]
            .filter(el => !el.disabled && el.getClientRects().length);
        const keyOf = el => {
            const owner = el.closest('[data-id], [data-value]');
            return owner && container.contains(owner) ? (owner.dataset.id ?? owner.dataset.value) : null;
        };
        const index = controls().indexOf(active);
        const key = keyOf(active);
        const name = active.getAttribute('aria-label');
        change();
        const now = controls();
        const next = (key != null && now.find(el => keyOf(el) === key && el.tagName === active.tagName
                                         && el.getAttribute('aria-label') === name))
            || (name && now.find(el => el.getAttribute('aria-label') === name))
            || now[Math.min(Math.max(index, 0), now.length - 1)]
            || fallback;
        if (next && next.isConnected) next.focus();
    }
};

// =============================================================================
// DATE/TIME HELPERS
// =============================================================================

const DateUtils = {
    _tz: 'UTC',

    /**
     * Set the user's timezone for all formatting methods
     * @param {string} tz - IANA timezone name (e.g., 'America/New_York')
     */
    setTimezone(tz) {
        this._tz = tz || 'UTC';
    },

    /**
     * Format date to YYYY-MM-DD in user's timezone
     * @param {Date|string} date - Date to format
     * @returns {string}
     */
    formatDate(date) {
        const d = new Date(date);
        if (isNaN(d)) return '';
        return d.toLocaleDateString('sv-SE', { timeZone: this._tz });
    },

    /**
     * Format date to YYYY-MM-DD HH:MM:SS in user's timezone
     * @param {Date|string} date - Date to format
     * @returns {string}
     */
    formatDateTime(date) {
        const d = new Date(date);
        if (isNaN(d)) return '';
        const datePart = d.toLocaleDateString('sv-SE', { timeZone: this._tz });
        const timePart = d.toLocaleTimeString('en-GB', { timeZone: this._tz, hour12: false });
        return `${datePart} ${timePart}`;
    },

    /**
     * Format date to YYYY-MM-DD HH:MM in user's timezone
     * @param {Date|string} date - Date to format
     * @returns {string}
     */
    formatShort(date) {
        const d = new Date(date);
        if (isNaN(d)) return '';
        const datePart = d.toLocaleDateString('sv-SE', { timeZone: this._tz });
        const timePart = d.toLocaleTimeString('en-GB', { timeZone: this._tz, hour12: false, hour: '2-digit', minute: '2-digit' });
        return `${datePart} ${timePart}`;
    },

    /**
     * Format date to readable string in user's timezone
     * @param {Date|string} date - Date to format
     * @returns {string}
     */
    formatReadable(date) {
        const d = new Date(date);
        if (isNaN(d)) return '';
        return d.toLocaleDateString(document.documentElement.lang || undefined, {
            year: 'numeric',
            month: 'short',
            day: 'numeric',
            timeZone: this._tz
        });
    },

    /**
     * Get relative time (e.g., "2 hours ago")
     * @param {Date|string} date - Date to compare
     * @returns {string}
     */
    relative(date) {
        const d = new Date(date);
        if (isNaN(d)) return '';

        const now = new Date();
        const diff = now - d;
        const seconds = Math.floor(diff / 1000);
        const minutes = Math.floor(seconds / 60);
        const hours = Math.floor(minutes / 60);
        const days = Math.floor(hours / 24);

        if (days > 30) return this.formatReadable(date);
        if (days >= 1) return tn('{count} day ago', '{count} days ago', days);
        if (hours >= 1) return tn('{count} hour ago', '{count} hours ago', hours);
        if (minutes >= 1) return tn('{count} minute ago', '{count} minutes ago', minutes);
        return t('Just now');
    }
};

// =============================================================================
// SCROLL MOTION
/**
 * The `behavior` for a script's scroll: 'smooth', or 'auto' (instant) when the
 * user asks for reduced motion. The CSS reduced-motion rule cannot stop a
 * script that asks for 'smooth' itself.
 */
function scrollMotion() {
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth';
}

// =============================================================================
// STICKY SCROLL UTILITIES
// Universal scroll offset calculation for pages with sticky nav/tab bars.
// Mark any sticky navigation element with the `data-sticky-nav` attribute.
// StickyScroll automatically sums the heights of all stacked sticky headers
// that precede the target in document order, so anchor targets are never
// hidden behind navigation bars.

const StickyScroll = {
    /**
     * Where the first sticky bar stops: the `--sticky-top` CSS variable,
     * the phone header's height where it shows, else 0 (PASS-59-165).
     * @returns {number} Pixels
     */
    baseTop() {
        return parseFloat(getComputedStyle(document.documentElement)
            .getPropertyValue('--sticky-top')) || 0;
    },

    /**
     * Whether a bar is shown and pinned now. Hidden bars (inactive tab
     * panels) and bars a phone layout un-pins (PASS-59-167) take no room
     * at the top of the window.
     * @param {HTMLElement} nav
     * @returns {boolean}
     */
    isPinned(nav) {
        return !!nav && nav.offsetHeight > 0 && getComputedStyle(nav).position === 'sticky';
    },

    /**
     * Calculate the total height of stacked sticky navigation elements
     * that will be pinned above a given target when scrolled into view.
     * Uses each element's CSS `top` value + offsetHeight to correctly
     * handle overlapping or stacked sticky elements.
     * @param {HTMLElement} [targetEl] - Target element (counts all sticky navs if omitted)
     * @returns {number} Total sticky header height in pixels
     */
    getStickyOffset(targetEl) {
        let maxBottom = this.baseTop();

        document.querySelectorAll('[data-sticky-nav]').forEach(nav => {
            if (!this.isPinned(nav)) return;

            // Only count sticky navs that precede the target in document order
            if (targetEl) {
                const pos = nav.compareDocumentPosition(targetEl);
                if (!(pos & Node.DOCUMENT_POSITION_FOLLOWING)) return;

                // Scoped sticky nav: only applies to targets within its scope
                const scopeId = nav.dataset.stickyScope;
                if (scopeId) {
                    const scope = document.getElementById(scopeId);
                    if (scope && !scope.contains(targetEl)) return;
                }

                // A sticky column beside the target never covers it
                const navBox = nav.getBoundingClientRect();
                const targetBox = targetEl.getBoundingClientRect();
                if (navBox.right <= targetBox.left || navBox.left >= targetBox.right) return;
            }

            // Calculate where this element's bottom edge sits when stuck
            const stickyTop = parseFloat(getComputedStyle(nav).top) || 0;
            const stuckBottom = stickyTop + nav.offsetHeight;
            maxBottom = Math.max(maxBottom, stuckBottom);
        });

        return maxBottom;
    },

    /**
     * Smooth scroll to a target element, automatically accounting for
     * all stacked sticky navigation headers on the page.
     * @param {string|HTMLElement} target - Element ID string or DOM element
     * @param {number} [padding=20] - Extra pixels of breathing room below sticky headers
     */
    to(target, padding = 20) {
        const el = typeof target === 'string' ? document.getElementById(target) : target;
        if (!el) return;

        const offset = this.getStickyOffset(el);
        const elementTop = el.getBoundingClientRect().top + window.pageYOffset;

        window.scrollTo({
            top: elementTop - offset - padding,
            behavior: scrollMotion()
        });
    },

    /**
     * Dynamically set CSS `top` values on all visible [data-sticky-nav]
     * elements so they stack without overlapping.  Processes elements in
     * document order: the first gets baseTop(), each subsequent one sits
     * directly below the previous.
     * Call on DOMContentLoaded and after tab/panel switches.
     */
    stackPositions() {
        let runningTop = this.baseTop();

        document.querySelectorAll('[data-sticky-nav]').forEach(nav => {
            if (!this.isPinned(nav)) return;

            nav.style.top = runningTop + 'px';
            runningTop += nav.offsetHeight;
        });
    },

    /**
     * Set scroll-margin-top on all elements targeted by sticky nav anchor
     * links, so native browser anchor navigation (URL hash, back/forward)
     * also respects sticky header heights.
     * Call on DOMContentLoaded and optionally on window resize.
     * @param {number} [padding=20] - Extra pixels of breathing room
     */
    updateMargins(padding = 20) {
        const processed = new Set();

        document.querySelectorAll('[data-sticky-nav] a[href^="#"]').forEach(link => {
            const id = link.getAttribute('href')?.substring(1);
            if (!id || processed.has(id)) return;
            processed.add(id);

            const target = document.getElementById(id);
            if (target) {
                const offset = this.getStickyOffset(target);
                target.style.scrollMarginTop = (offset + padding) + 'px';
            }
        });
    }
};

// =============================================================================
// MODAL FOCUS TRAP (WCAG 2.4.3 Focus Order + 3.2.1 On Focus)
// =============================================================================
// Usage:
//     ModalFocusTrap.activate(modalEl, triggerEl);  // on modal open
//     ModalFocusTrap.deactivate();                  // on modal close
//
// Tab wraps within the modal; Shift+Tab wraps backwards; Escape closes.
// On deactivate, focus returns to the element that opened the modal.
// Activating a second modal stacks — only the top-most trap is active.
//
// The focusable selector intentionally excludes elements with tabindex=-1
// (programmatic focus targets that shouldn't be in tab order).

const _FOCUSABLE_SELECTOR = [
    'a[href]:not([disabled])',
    'button:not([disabled])',
    'input:not([disabled]):not([type="hidden"])',
    'select:not([disabled])',
    'textarea:not([disabled])',
    '[tabindex]:not([tabindex="-1"])',
].join(',');

function _isTypingTarget(target) {
    if (!target || !target.tagName) return false;
    const tag = target.tagName.toLowerCase();
    if (tag === 'input' || tag === 'textarea' || tag === 'select') return true;
    if (target.isContentEditable) return true;
    return false;
}

// A section bar's link (the subnav_link macro calls this by name): mark the
// link to `sectionId` and scroll the section clear of the sticky bars. On the
// Settings page only the open tab's links are marked.
function scrollToSection(sectionId) {
    const section = document.getElementById(sectionId);
    if (!section) return;
    const scope = document.querySelector('.settings-tab-panel.active') || document;
    scope.querySelectorAll('.subnav-link').forEach(link => {
        link.classList.toggle('active', link.getAttribute('href') === '#' + sectionId);
    });
    StickyScroll.to(section);
}

// A page's in-page nav bar: marks the link of the section in view as the
// scroll moves, and a click scrolls to its section. linkSelector picks the
// links (href="#section-id"). Options:
//   activeOffset: px above the viewport top where a section counts as reached
//     (default: the sticky bars' height + 100)
//   scrollTo(sectionId): what a click does (default: StickyScroll.to, or plain
//     scrolling when StickyScroll is missing)
//   onActive(link): called with the link just marked
// Call it inside a DOMContentLoaded handler: the page's script runs before
// this bundle loads.
function initNavScrollSpy(linkSelector, { activeOffset, scrollTo, onActive } = {}) {
    const navLinks = document.querySelectorAll(linkSelector);
    const sections = [];
    navLinks.forEach(link => {
        const element = document.getElementById(link.getAttribute('href').substring(1));
        if (element) sections.push({ element, link });
    });

    function updateActiveLink() {
        const offset = activeOffset ? activeOffset()
            : (typeof StickyScroll !== 'undefined' ? StickyScroll.getStickyOffset() : 0) + 100;
        let current = sections[0];
        for (const section of sections) {
            const sectionTop = section.element.getBoundingClientRect().top + window.pageYOffset - offset;
            if (window.scrollY >= sectionTop) current = section;
        }
        navLinks.forEach(link => link.classList.remove('active'));
        if (current) {
            current.link.classList.add('active');
            if (onActive) onActive(current.link);
        }
    }

    navLinks.forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            const targetId = link.getAttribute('href').substring(1);
            if (scrollTo) scrollTo(targetId);
            else if (typeof StickyScroll !== 'undefined') StickyScroll.to(targetId);
            else document.getElementById(targetId)?.scrollIntoView({ behavior: scrollMotion() });
        });
    });

    // Update while scrolling (at most every 50 ms), and once more when it stops.
    const whileScrolling = throttle(updateActiveLink, 50);
    const whenStopped = debounce(updateActiveLink, 60);
    window.addEventListener('scroll', () => { whileScrolling(); whenStopped(); });
    updateActiveLink();
}

// The last element focused outside an auto-trapped modal: its trigger, when
// the open path has already moved focus inside before the trap mounts.
let _focusOutsideModal = null;
document.addEventListener('focusin', (e) => {
    if (e.target instanceof Element && !e.target.closest('[data-focus-trap]')) {
        _focusOutsideModal = e.target;
    }
}, true);

const ModalFocusTrap = {
    _stack: [],  // stack of { modalEl, triggerEl, keyHandler, onEscape }

    /**
     * Activate a focus trap on the given modal element.
     * @param {HTMLElement} modalEl - the dialog root (the visible container)
     * @param {HTMLElement} [triggerEl] - element to restore focus to on close
     * @param {Object} [opts]
     * @param {Function} [opts.onEscape] - called when Escape is pressed (default: noop)
     * @param {Function} [opts.onArrowLeft] - called when ArrowLeft is pressed (Pass 36.8)
     * @param {Function} [opts.onArrowRight] - called when ArrowRight is pressed (Pass 36.8)
     * @param {boolean}  [opts.autoFocus=true] - focus the first focusable on activate
     */
    activate(modalEl, triggerEl, opts = {}) {
        if (!modalEl) return;
        const onEscape = opts.onEscape || null;
        const onArrowLeft = opts.onArrowLeft || null;
        const onArrowRight = opts.onArrowRight || null;
        const autoFocus = opts.autoFocus !== false;

        const keyHandler = (e) => {
            // Every open trap listens on document; only the top one acts,
            // or one Escape would also close each modal beneath it.
            const top = this._stack[this._stack.length - 1];
            if (!top || top.keyHandler !== keyHandler) return;
            if (e.key === 'Escape' && onEscape) {
                e.preventDefault();
                e.stopPropagation();
                onEscape();
                return;
            }
            // Pass 36.8 — centralize arrow-key navigation for image/screenshot
            // lightboxes. It fires only when focus is outside a text field,
            // so the caret keys still work while typing.
            if (e.key === 'ArrowLeft' && onArrowLeft && !_isTypingTarget(e.target)) {
                e.preventDefault();
                onArrowLeft();
                return;
            }
            if (e.key === 'ArrowRight' && onArrowRight && !_isTypingTarget(e.target)) {
                e.preventDefault();
                onArrowRight();
                return;
            }
            if (e.key !== 'Tab') return;

            const focusables = Array.from(modalEl.querySelectorAll(_FOCUSABLE_SELECTOR))
                // checkVisibility also counts position:fixed controls, whose offsetParent is null
                .filter(el => (el.checkVisibility ? el.checkVisibility() : el.offsetParent !== null)
                              || el === document.activeElement);
            if (focusables.length === 0) {
                e.preventDefault();
                return;
            }
            const first = focusables[0];
            const last = focusables[focusables.length - 1];
            const active = document.activeElement;

            if (e.shiftKey && active === first) {
                e.preventDefault();
                last.focus();
            } else if (!e.shiftKey && active === last) {
                e.preventDefault();
                first.focus();
            } else if (!modalEl.contains(active)) {
                e.preventDefault();
                first.focus();
            }
        };

        document.addEventListener('keydown', keyHandler, true);
        this._stack.push({ modalEl, triggerEl: triggerEl || document.activeElement, keyHandler, onEscape });

        if (autoFocus) {
            // Defer one frame so display:block takes effect before focus.
            requestAnimationFrame(() => {
                const first = modalEl.querySelector(_FOCUSABLE_SELECTOR);
                if (first) first.focus();
                else if (modalEl.hasAttribute('tabindex') === false) {
                    // Fallback: focus the modal itself so screen readers announce it.
                    modalEl.setAttribute('tabindex', '-1');
                    modalEl.focus();
                }
            });
        }
    },

    /**
     * Deactivate the top-most focus trap and restore focus to its trigger.
     */
    deactivate() {
        const entry = this._stack.pop();
        if (!entry) return;
        document.removeEventListener('keydown', entry.keyHandler, true);
        const target = this._findTrigger(entry.triggerEl);
        if (target) {
            try { target.focus(); } catch (e) { /* not focusable */ }
        }
    },

    // The trigger itself, or, when a list rebuilt it while the dialog was
    // open, its replacement (same id, or same card and class), else <main>.
    _findTrigger(el) {
        if (!el || typeof el.focus !== 'function') return null;
        if (el.isConnected) return el;
        if (el.id) {
            const byId = document.getElementById(el.id);
            if (byId) return byId;
        }
        const owner = el.closest('[data-game-id], [data-id]');
        if (owner && el.classList.length) {
            const attr = owner.dataset.gameId !== undefined ? 'data-game-id' : 'data-id';
            const card = document.querySelector('[' + attr + '="' + CSS.escape(owner.getAttribute(attr)) + '"]');
            const twin = card && card.querySelector('.' + [...el.classList].map(c => CSS.escape(c)).join('.'));
            if (twin) return twin;
        }
        const main = document.querySelector('main');
        if (main && !main.hasAttribute('tabindex')) main.tabIndex = -1;
        return main;
    },

    /**
     * Deactivate all active focus traps. Call on SPA-style navigation.
     */
    deactivateAll() {
        while (this._stack.length > 0) this.deactivate();
    },

    /**
     * Pass 45.17 — auto-attach the focus trap to a modal whose `.active`
     * class toggles open/closed. Useful for modals where the open/close
     * functions are not in our control (or where threading the trap
     * through every call site would be more error-prone than the
     * MutationObserver). Idempotent: a second autoAttach() on the same
     * element is a no-op.
     *
     * @param {HTMLElement} modalEl - the modal root (the element that
     *     toggles `.active`).
     * @param {Object} [opts]
     * @param {Function} [opts.onEscape] - escape handler.
     * @param {string}   [opts.contentSelector] - CSS selector for the
     *     focus-trap target inside modalEl (defaults to `.modal-content`
     *     or `.custom-modal-content`, falling back to modalEl itself);
     *     `'self'` traps modalEl itself.
     */
    autoAttach(modalEl, opts = {}) {
        if (!modalEl || modalEl._focusTrapObserver) return;
        const onEscape = opts.onEscape || null;
        const contentSelector = opts.contentSelector || null;

        // Pick the target each time it activates, since modal contents
        // can be re-rendered between opens.
        const _resolveTarget = () => {
            if (contentSelector === 'self') return modalEl;
            if (contentSelector) {
                return modalEl.querySelector(contentSelector) || modalEl;
            }
            return (modalEl.querySelector('.modal-content') ||
                    modalEl.querySelector('.custom-modal-content') ||
                    modalEl);
        };

        const obs = new MutationObserver(mutations => {
            for (const m of mutations) {
                if (m.attributeName !== 'class') continue;
                const isActive = modalEl.classList.contains('active');
                if (isActive && !modalEl._focusTrapActive) {
                    modalEl._focusTrapActive = true;
                    // The trigger is what had focus when the open path
                    // called classList.add, unless that path already
                    // focused a field inside the modal.
                    const focusedInside = modalEl.contains(document.activeElement);
                    const trigger = focusedInside
                        ? _focusOutsideModal : document.activeElement;
                    // A field the open path focused keeps the focus; the first
                    // focusable is usually the header's close button.
                    ModalFocusTrap.activate(
                        _resolveTarget(),
                        trigger,
                        { onEscape: onEscape, autoFocus: !focusedInside },
                    );
                } else if (!isActive && modalEl._focusTrapActive) {
                    modalEl._focusTrapActive = false;
                    ModalFocusTrap.deactivate();
                }
            }
        });
        obs.observe(modalEl, { attributes: true, attributeFilter: ['class'] });
        modalEl._focusTrapObserver = obs;
    },
};

// =============================================================================
// REGISTER WITH RETRODB NAMESPACE
// =============================================================================

RetroDB.debounce = debounce;
RetroDB.throttle = throttle;
RetroDB.formatBytes = formatBytes;
RetroDB.formatNumber = formatNumber;
RetroDB.formatRatio = formatRatio;
RetroDB.formatHltbPlaytime = formatHltbPlaytime;
RetroDB.playTimeValue = playTimeValue;
RetroDB.playTimeText = playTimeText;
RetroDB.playTimeSourceText = playTimeSourceText;
RetroDB.playTimeSourceHtml = playTimeSourceHtml;
RetroDB.t = t;
RetroDB.tField = tField;
RetroDB.escapeHtml = escapeHtml;
RetroDB.actionArgs = actionArgs;
RetroDB.safeParseJSON = safeParseJSON;
RetroDB.scrollMotion = scrollMotion;
RetroDB.failMessage = failMessage;
RetroDB.readJsonReply = readJsonReply;
RetroDB.createJobPoller = createJobPoller;
RetroDB.createLatestGuard = createLatestGuard;
RetroDB.showLoadFailure = showLoadFailure;
RetroDB.saveOnce = saveOnce;
RetroDB.markChosen = markChosen;
RetroDB.copyToClipboard = copyToClipboard;
RetroDB.Storage = Storage;
RetroDB.API = API;
RetroDB.Notifications = Notifications;
RetroDB.showNotification = showNotification;
RetroDB.LoadingState = LoadingState;
RetroDB.DOM = DOM;
RetroDB.DateUtils = DateUtils;
RetroDB.StickyScroll = StickyScroll;
RetroDB.ModalFocusTrap = ModalFocusTrap;

// =============================================================================
// EXPORT GLOBALS (backward compatibility)
// =============================================================================

window.t = t;
window.tn = tn;
window.tField = tField;
window.debounce = debounce;
window.setButtonBusy = setButtonBusy;
window.throttle = throttle;
window.formatBytes = formatBytes;
window.formatNumber = formatNumber;
window.formatRatio = formatRatio;
window.escapeHtml = escapeHtml;
window.formatHltbPlaytime = formatHltbPlaytime;
window.playTimeValue = playTimeValue;
window.playTimeText = playTimeText;
window.playTimeSourceText = playTimeSourceText;
window.playTimeSourceHtml = playTimeSourceHtml;
window.failMessage = failMessage;
window.readJsonReply = readJsonReply;
window.createJobPoller = createJobPoller;
window.createLatestGuard = createLatestGuard;
window.showLoadFailure = showLoadFailure;
window.saveOnce = saveOnce;
window.markChosen = markChosen;
window.actionArgs = actionArgs;
window.safeParseJSON = safeParseJSON;
window.copyToClipboard = copyToClipboard;
window.Storage = Storage;
window.API = API;
window.Notifications = Notifications;
window.showNotification = showNotification;
window.LoadingState = LoadingState;
window.DOM = DOM;
window.DateUtils = DateUtils;
window.StickyScroll = StickyScroll;
window.scrollMotion = scrollMotion;
window.scrollToSection = scrollToSection;
window.initNavScrollSpy = initNavScrollSpy;
window.ModalFocusTrap = ModalFocusTrap;
