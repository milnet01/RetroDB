(function(){
/**
 * RetroDB Shared Utilities Module
 * Common functions used across all pages
 * Version: 1.16.0
 */

window.RetroDB = window.RetroDB || {};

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

const _API_DEFAULT_TIMEOUT_MS = 30000;

function _withTimeout(opts) {
    if (opts && opts.signal) {
        return { opts, cleanup: null };  // caller controls cancellation
    }
    const ac = new AbortController();
    const timeoutId = setTimeout(
        () => ac.abort(new DOMException('API request timed out', 'TimeoutError')),
        _API_DEFAULT_TIMEOUT_MS);
    return {
        opts: Object.assign({}, opts, { signal: ac.signal }),
        cleanup: () => clearTimeout(timeoutId),
    };
}

function _logApiError(label, error) {
    if (error && error.name === 'AbortError') return;
    console.error(label, error);
}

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

function failMessage(err, fallback) {
    return (err && err.status && err.message) ? err.message : fallback;
}

function readJsonReply(response) {
    return response.json().catch(() => ({success: false,
        error: t('The server answered with an error.') + ' (' + response.status + ')'}));
}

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

const Notifications = {
    container: null,        // polite (success/info/warning)
    assertiveContainer: null,  // Pass 36.10 — errors announced immediately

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
        if (customDuration !== undefined) {
            return customDuration;
        }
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

        const container = this._containerFor(type);

        const MAX_NOTIFICATIONS = 8;
        const existing = container.querySelectorAll('.notification');
        if (existing.length >= MAX_NOTIFICATIONS) {
            for (let i = 0; i <= existing.length - MAX_NOTIFICATIONS; i++) {
                existing[i].remove();
            }
        }

        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;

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

        requestAnimationFrame(() => {
            notification.classList.add('show');
        });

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

function showNotification(message, type = 'info', duration) {
    return Notifications.show(message, type, duration);
}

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

/**
 * The `behavior` for a script's scroll: 'smooth', or 'auto' (instant) when the
 * user asks for reduced motion. The CSS reduced-motion rule cannot stop a
 * script that asks for 'smooth' itself.
 */
function scrollMotion() {
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth';
}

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

            if (targetEl) {
                const pos = nav.compareDocumentPosition(targetEl);
                if (!(pos & Node.DOCUMENT_POSITION_FOLLOWING)) return;

                const scopeId = nav.dataset.stickyScope;
                if (scopeId) {
                    const scope = document.getElementById(scopeId);
                    if (scope && !scope.contains(targetEl)) return;
                }

                const navBox = nav.getBoundingClientRect();
                const targetBox = targetEl.getBoundingClientRect();
                if (navBox.right <= targetBox.left || navBox.left >= targetBox.right) return;
            }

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

function scrollToSection(sectionId) {
    const section = document.getElementById(sectionId);
    if (!section) return;
    const scope = document.querySelector('.settings-tab-panel.active') || document;
    scope.querySelectorAll('.subnav-link').forEach(link => {
        link.classList.toggle('active', link.getAttribute('href') === '#' + sectionId);
    });
    StickyScroll.to(section);
}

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

    const whileScrolling = throttle(updateActiveLink, 50);
    const whenStopped = debounce(updateActiveLink, 60);
    window.addEventListener('scroll', () => { whileScrolling(); whenStopped(); });
    updateActiveLink();
}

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
            const top = this._stack[this._stack.length - 1];
            if (!top || top.keyHandler !== keyHandler) return;
            if (e.key === 'Escape' && onEscape) {
                e.preventDefault();
                e.stopPropagation();
                onEscape();
                return;
            }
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
            requestAnimationFrame(() => {
                const first = modalEl.querySelector(_FOCUSABLE_SELECTOR);
                if (first) first.focus();
                else if (modalEl.hasAttribute('tabindex') === false) {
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
                    const focusedInside = modalEl.contains(document.activeElement);
                    const trigger = focusedInside
                        ? _focusOutsideModal : document.activeElement;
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

})();

(function(){
/**
 * RetroDB Unified Toast Controller
 * Handles all job toast notifications: Bulk Scrape, RA Sync, RA Refresh,
 * PSN Refresh, Image Resize, Build 3D Boxes, AI Fill, Bulk HLTB Lookup and
 * Alternate Titles. Their colours are the theme's (CSS variables).
 * Version: 1.21.0
 *
 * Polling strategy (v1.21.0):
 *   - On page load: one-time burst poll of all endpoints to detect in-progress jobs
 *   - Active jobs: 2s polling until complete
 *   - No idle polling — cross-tab events use BroadcastChannel
 *   - Tab re-focus: burst poll to catch anything missed while hidden
 */

window.RetroDB = window.RetroDB || {};

const SCRAPE_STATS = [
    { name: 'success', css: 'success', icon: 'stat-success' },
    { name: 'failed', css: 'failed', icon: 'stat-failed' },
    { name: 'skipped', css: 'skipped', icon: 'stat-skipped' }
];
const FOUND_STATS = [
    { name: 'success', css: 'success', icon: 'ra-sync', label: () => t('found') }
];
const RESIZE_STATS = [
    { name: 'upscaled', css: 'success', glyph: '⬆️' },
    { name: 'downscaled', css: 'failed', glyph: '⬇️' },
    { name: 'skipped', css: 'skipped', icon: 'stat-skipped' }
];

const GAME_OR_SYSTEM = ['current_game', 'current_system'];
const NO_LINE = () => '';
const SYSTEM_NAME = (d) => d.system_name || '';
const CURRENT_SYSTEM = (d) => d.current_system || '';

const ToastTypes = {
    BULK_SCRAPE: {
        id: 'bulk-scrape',
        get name() { return t('Bulk Scrape'); },
        endpoint: '/api/bulk-scrape-job/status',
        cancelUrl: '/api/bulk-scrape-job/cancel',
        pause: { pause: '/api/bulk-scrape-job/pause', resume: '/api/bulk-scrape-job/resume' },
        priority: 100,
        countsProcessing: true,
        stats: SCRAPE_STATS,
        subtitleFields: GAME_OR_SYSTEM,
        systemName: SYSTEM_NAME,
        extraLine: NO_LINE,
        icon: '⏳',
        activeColor: 'var(--neon-cyan)',
        queuedColor: 'var(--primary-cyan-dark)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    RA_SYNC: {
        id: 'ra-sync',
        get name() { return t('RA Sync'); },
        endpoint: '/api/achievements/sync-status',
        cancelUrl: '/api/achievements/sync-cancel',
        priority: 101,
        stats: SCRAPE_STATS,
        subtitleFields: GAME_OR_SYSTEM,
        systemName: SYSTEM_NAME,
        extraLine: NO_LINE,
        icon: '🏆',
        activeColor: 'var(--neon-orange)',
        queuedColor: 'color-mix(in srgb, var(--neon-orange) 80%, black)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    RA_REFRESH: {
        id: 'ra-refresh',
        get name() { return t('RA Refresh'); },
        endpoint: '/api/refresh-retroachievements/status',
        cancelUrl: '/api/refresh-retroachievements/cancel',
        priority: 102,
        stats: FOUND_STATS,
        subtitleFields: ['current_game'],
        systemName: CURRENT_SYSTEM,
        extraLine: NO_LINE,
        icon: '🔄',
        activeColor: 'var(--neon-purple)',
        queuedColor: 'color-mix(in srgb, var(--neon-purple) 80%, black)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    PSN_REFRESH: {
        id: 'psn-refresh',
        get name() { return t('PSN Refresh'); },
        endpoint: '/api/psn/bulk-refresh/status',
        cancelUrl: '/api/psn/bulk-refresh/cancel',
        pause: { pause: '/api/psn/bulk-refresh/pause', resume: '/api/psn/bulk-refresh/resume' },
        priority: 103,
        stats: SCRAPE_STATS,
        subtitleFields: ['current_game'],
        systemName: NO_LINE,
        extraLine: (d) => d.current_npwr || '',
        icon: '🏆',
        activeColor: 'var(--accent-psn)',
        queuedColor: 'color-mix(in srgb, var(--accent-psn) 70%, black)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    IMAGE_RESIZE: {
        id: 'image-resize',
        get name() { return t('Image Resize'); },
        endpoint: '/api/maintenance/image-resize/status',
        cancelUrl: '/api/maintenance/image-resize/cancel',
        priority: 104,
        stats: RESIZE_STATS,
        subtitleFields: ['current_game', 'current_file'],
        systemName: (d) => (d.current_type
            ? (d.current_system ? `${d.current_system} · ${d.current_type}` : d.current_type) : ''),
        extraLine: (d) => (d.current_game ? (d.current_file || '') : ''),
        icon: '🖼️',
        activeColor: 'var(--neon-green)',
        queuedColor: 'color-mix(in srgb, var(--neon-green) 80%, black)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    BOX_BUILD: {
        id: 'box-build',
        get name() { return t('Build 3D Boxes'); },
        endpoint: '/api/maintenance/box-build/status',
        cancelUrl: '/api/maintenance/box-build/cancel',
        priority: 106,
        stats: SCRAPE_STATS,
        subtitleFields: GAME_OR_SYSTEM,
        systemName: CURRENT_SYSTEM,
        extraLine: NO_LINE,
        icon: '📦',
        activeColor: 'var(--neon-green)',
        queuedColor: 'color-mix(in srgb, var(--neon-green) 80%, black)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    AI_FILL: {
        id: 'ai-fill',
        get name() { return t('AI Fill'); },
        endpoint: '/api/ai-fill-bulk/status',
        cancelUrl: '/api/ai-fill-bulk/cancel',
        priority: 105,
        editorOnly: true,
        countsProcessing: true,
        stats: SCRAPE_STATS,
        subtitleFields: GAME_OR_SYSTEM,
        systemName: SYSTEM_NAME,
        extraLine: NO_LINE,
        icon: '🤖',
        activeColor: 'var(--secondary-magenta)',
        queuedColor: 'var(--secondary-magenta-dark)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    HLTB_BULK: {
        id: 'hltb-bulk',
        get name() { return t('Look Up Play Times'); },
        endpoint: '/api/hltb/bulk/status',
        cancelUrl: '/api/hltb/bulk/cancel',
        priority: 107,
        stats: [],
        subtitleFields: GAME_OR_SYSTEM,
        systemName: NO_LINE,
        extraLine: NO_LINE,
        icon: '⏱',
        activeColor: 'var(--neon-cyan)',
        queuedColor: 'var(--primary-cyan-dark)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    ALT_TITLES: {
        id: 'alt-titles-backfill',
        get name() { return t('Alternate Titles'); },
        endpoint: '/api/maintenance/alt-titles-backfill/status',
        cancelUrl: '/api/maintenance/alt-titles-backfill/cancel',
        priority: 108,
        stats: [],
        subtitleFields: GAME_OR_SYSTEM,
        systemName: NO_LINE,
        extraLine: NO_LINE,
        icon: '🌐',
        activeColor: 'var(--neon-cyan)',
        queuedColor: 'var(--primary-cyan-dark)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    }
};

const ToastTypeById = Object.fromEntries(
    Object.values(ToastTypes).map((config) => [config.id, config]));

const ThemeIcons = {
    cyberpunk: {
        'bulk-scrape': '⏳', 'ra-sync': '🏆', 'ra-refresh': '🔄',
        'psn-refresh': '🏆', 'image-resize': '🖼️', 'box-build': '📦', 'ai-fill': '🤖',
        'hltb-bulk': '⏱', 'alt-titles-backfill': '🌐',
        paused: '⏸️', resume: '▶️', complete: '✅', queued: '📋',
        cancelled: '❌', background: '🔽',
        success: '✅', error: '❌', warning: '⚠️', info: 'ℹ️',
        'stat-success': '✅', 'stat-failed': '❌', 'stat-skipped': '⏭️',
        starting: '⏳', running: '⏳', cancel: '❌', save: '✅',
        loading: '🔄'
    },
    matrix: {
        'bulk-scrape': '⟩⟩', 'ra-sync': '◈', 'ra-refresh': '⟳',
        'psn-refresh': '◈', 'image-resize': '⊞', 'box-build': '⊞', 'ai-fill': '◎',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▮▮', resume: '▶', complete: '✓', queued: '≡',
        cancelled: '✗', background: '▼',
        success: '✓', error: '✗', warning: '▲', info: '◆',
        'stat-success': '✓', 'stat-failed': '✗', 'stat-skipped': '▷',
        starting: '▶', running: '▶', cancel: '✗', save: '✓',
        loading: '⟳'
    },
    amber: {
        'bulk-scrape': '►', 'ra-sync': '★', 'ra-refresh': '↻',
        'psn-refresh': '★', 'image-resize': '▦', 'box-build': '▦', 'ai-fill': '◘',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◦',
        paused: '‖', resume: '►', complete: '●', queued: '░',
        cancelled: '■', background: '▾',
        success: '●', error: '■', warning: '▲', info: '◦',
        'stat-success': '●', 'stat-failed': '■', 'stat-skipped': '▻',
        starting: '►', running: '►', cancel: '■', save: '●',
        loading: '↻'
    },
    ocean: {
        'bulk-scrape': '≋', 'ra-sync': '⚓', 'ra-refresh': '↺',
        'psn-refresh': '⚓', 'image-resize': '◇', 'box-build': '◇', 'ai-fill': '❂',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '∿', resume: '▶', complete: '◉', queued: '⊕',
        cancelled: '⊘', background: '▿',
        success: '◉', error: '⊘', warning: '◈', info: '◎',
        'stat-success': '◉', 'stat-failed': '⊘', 'stat-skipped': '▹',
        starting: '≋', running: '≋', cancel: '⊘', save: '◉',
        loading: '↺'
    },
    christian: {
        'bulk-scrape': '✦', 'ra-sync': '☩', 'ra-refresh': '❋',
        'psn-refresh': '☩', 'image-resize': '✥', 'box-build': '✥', 'ai-fill': '✺',
        'hltb-bulk': '✠', 'alt-titles-backfill': '✣',
        paused: '◆', resume: '▶', complete: '✧', queued: '⚜',
        cancelled: '✘', background: '▽',
        success: '✧', error: '✘', warning: '◈', info: '✦',
        'stat-success': '✧', 'stat-failed': '✘', 'stat-skipped': '▸',
        starting: '✦', running: '✦', cancel: '✘', save: '✧',
        loading: '❋'
    },
    bladerunner: {
        'bulk-scrape': '▸▸', 'ra-sync': '◆', 'ra-refresh': '⟲',
        'psn-refresh': '◆', 'image-resize': '⬡', 'box-build': '⬡', 'ai-fill': '◬',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▪▪', resume: '▶', complete: '◉', queued: '▫',
        cancelled: '✕', background: '▾',
        success: '◉', error: '✕', warning: '◈', info: '◇',
        'stat-success': '◉', 'stat-failed': '✕', 'stat-skipped': '▹',
        starting: '▸▸', running: '▸▸', cancel: '✕', save: '◉',
        loading: '⟲'
    },
    elite: {
        'bulk-scrape': '>>>', 'ra-sync': '*', 'ra-refresh': '~',
        'psn-refresh': '*', 'image-resize': '#', 'box-build': '#', 'ai-fill': 'AI',
        'hltb-bulk': 'T', 'alt-titles-backfill': 'A',
        paused: '||', resume: '>', complete: 'OK', queued: '...',
        cancelled: 'X', background: 'v',
        success: 'OK', error: 'X', warning: '!', info: '>',
        'stat-success': 'OK', 'stat-failed': 'X', 'stat-skipped': '-',
        starting: '>>>', running: '>>>', cancel: 'X', save: 'OK',
        loading: '~'
    },
    arcade: {
        'bulk-scrape': '▶▶', 'ra-sync': '★', 'ra-refresh': '↻',
        'psn-refresh': '★', 'image-resize': '▦', 'box-build': '▦', 'ai-fill': '◘',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◦',
        paused: '‖', resume: '►', complete: '★', queued: '◌',
        cancelled: '■', background: '▾',
        success: '●', error: '■', warning: '▲', info: '◦',
        'stat-success': '●', 'stat-failed': '■', 'stat-skipped': '▻',
        starting: '▶▶', running: '▶▶', cancel: '■', save: '●',
        loading: '◐'
    },
    pocketlcd: {
        'bulk-scrape': '>>>', 'ra-sync': '*', 'ra-refresh': '~',
        'psn-refresh': '*', 'image-resize': '#', 'box-build': '#', 'ai-fill': 'AI',
        'hltb-bulk': 'T', 'alt-titles-backfill': 'A',
        paused: '||', resume: '>', complete: 'OK', queued: '...',
        cancelled: 'X', background: 'v',
        success: 'OK', error: 'X', warning: '!', info: '>',
        'stat-success': 'OK', 'stat-failed': 'X', 'stat-skipped': '-',
        starting: '>>>', running: '>>>', cancel: 'X', save: 'OK',
        loading: '~'
    },
    sunset: {
        'bulk-scrape': '►', 'ra-sync': '★', 'ra-refresh': '↻',
        'psn-refresh': '★', 'image-resize': '▦', 'box-build': '▦', 'ai-fill': '◘',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◦',
        paused: '‖', resume: '►', complete: '☀', queued: '░',
        cancelled: '■', background: '▾',
        success: '☀', error: '■', warning: '▲', info: '◦',
        'stat-success': '☀', 'stat-failed': '■', 'stat-skipped': '▻',
        starting: '►', running: '►', cancel: '■', save: '☀',
        loading: '↻'
    },
    vector: {
        'bulk-scrape': '>>>', 'ra-sync': '*', 'ra-refresh': '~',
        'psn-refresh': '*', 'image-resize': '#', 'box-build': '#', 'ai-fill': 'AI',
        'hltb-bulk': 'T', 'alt-titles-backfill': 'A',
        paused: '||', resume: '>', complete: '+', queued: '...',
        cancelled: 'X', background: 'v',
        success: '+', error: 'X', warning: '/!\\', info: '>',
        'stat-success': '+', 'stat-failed': 'X', 'stat-skipped': '-',
        starting: '>>>', running: '>>>', cancel: 'X', save: '+',
        loading: '~'
    },
    pacman: {
        'bulk-scrape': '►', 'ra-sync': '◆', 'ra-refresh': '↻',
        'psn-refresh': '◆', 'image-resize': '▦', 'box-build': '▦', 'ai-fill': '◘',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◦',
        paused: '‖', resume: '►', complete: '●', queued: '· · ·',
        cancelled: '■', background: '▾',
        success: '●', error: '■', warning: '▲', info: '◦',
        'stat-success': '●', 'stat-failed': '■', 'stat-skipped': '▻',
        starting: '►', running: '►', cancel: '■', save: '●',
        loading: '◔'
    },
    castlevania: {
        'bulk-scrape': '▸▸', 'ra-sync': '✝', 'ra-refresh': '⟲',
        'psn-refresh': '✝', 'image-resize': '⬡', 'box-build': '⬡', 'ai-fill': '◬',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▪▪', resume: '▶', complete: '✦', queued: '▫',
        cancelled: '✕', background: '▾',
        success: '✦', error: '✕', warning: '◈', info: '◇',
        'stat-success': '✦', 'stat-failed': '✕', 'stat-skipped': '▹',
        starting: '▸▸', running: '▸▸', cancel: '✕', save: '✦',
        loading: '⟲'
    },
    metroid: {
        'bulk-scrape': '◎', 'ra-sync': '⚓', 'ra-refresh': '↺',
        'psn-refresh': '⚓', 'image-resize': '◇', 'box-build': '◇', 'ai-fill': '❂',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '∿', resume: '▶', complete: '◉', queued: '⊕',
        cancelled: '⊘', background: '▿',
        success: '◉', error: '⊘', warning: '◈', info: '◎',
        'stat-success': '◉', 'stat-failed': '⊘', 'stat-skipped': '▹',
        starting: '◎', running: '◎', cancel: '⊘', save: '◉',
        loading: '◌'
    },
    zelda: {
        'bulk-scrape': '▸▸', 'ra-sync': '▲', 'ra-refresh': '⟲',
        'psn-refresh': '▲', 'image-resize': '⬡', 'box-build': '⬡', 'ai-fill': '◬',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▪▪', resume: '▶', complete: '▲', queued: '▫',
        cancelled: '✕', background: '▾',
        success: '▲', error: '✕', warning: '!', info: '◇',
        'stat-success': '▲', 'stat-failed': '✕', 'stat-skipped': '▹',
        starting: '▸▸', running: '▸▸', cancel: '✕', save: '▲',
        loading: '⟲'
    },
    mario: {
        'bulk-scrape': '►', 'ra-sync': '★', 'ra-refresh': '↻',
        'psn-refresh': '★', 'image-resize': '▦', 'box-build': '▦', 'ai-fill': '◘',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◦',
        paused: '‖', resume: '►', complete: '★', queued: '░',
        cancelled: '■', background: '▾',
        success: '★', error: '■', warning: '▲', info: '◦',
        'stat-success': '★', 'stat-failed': '■', 'stat-skipped': '▻',
        starting: '►', running: '►', cancel: '■', save: '★',
        loading: '↻'
    },
    sonic: {
        'bulk-scrape': '»', 'ra-sync': '⚓', 'ra-refresh': '↺',
        'psn-refresh': '⚓', 'image-resize': '◇', 'box-build': '◇', 'ai-fill': '❂',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '∿', resume: '▶', complete: '◯', queued: '⊕',
        cancelled: '⊘', background: '▿',
        success: '◯', error: '⊘', warning: '◈', info: '◎',
        'stat-success': '◯', 'stat-failed': '⊘', 'stat-skipped': '▹',
        starting: '»', running: '»', cancel: '⊘', save: '◯',
        loading: '↺'
    },
    doom: {
        'bulk-scrape': '►', 'ra-sync': '★', 'ra-refresh': '↻',
        'psn-refresh': '★', 'image-resize': '▦', 'box-build': '▦', 'ai-fill': '◘',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◦',
        paused: '‖', resume: '►', complete: '●', queued: '░',
        cancelled: '✖', background: '▾',
        success: '●', error: '✖', warning: '☠', info: '◦',
        'stat-success': '●', 'stat-failed': '✖', 'stat-skipped': '▻',
        starting: '►', running: '►', cancel: '✖', save: '●',
        loading: '↻'
    },
    wipeout: {
        'bulk-scrape': '⟫', 'ra-sync': '◆', 'ra-refresh': '⟲',
        'psn-refresh': '◆', 'image-resize': '⬡', 'box-build': '⬡', 'ai-fill': '◬',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▪▪', resume: '▶', complete: '◉', queued: '▫',
        cancelled: '✕', background: '▾',
        success: '◉', error: '✕', warning: '◈', info: '◇',
        'stat-success': '◉', 'stat-failed': '✕', 'stat-skipped': '▹',
        starting: '⟫', running: '⟫', cancel: '✕', save: '◉',
        loading: '⟲'
    },
    crash: {
        'bulk-scrape': '►', 'ra-sync': '★', 'ra-refresh': '↻',
        'psn-refresh': '★', 'image-resize': '▣', 'box-build': '▣', 'ai-fill': '◘',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◦',
        paused: '‖', resume: '►', complete: '●', queued: '▣',
        cancelled: '■', background: '▾',
        success: '●', error: '■', warning: '▲', info: '◦',
        'stat-success': '●', 'stat-failed': '■', 'stat-skipped': '▻',
        starting: '►', running: '►', cancel: '■', save: '●',
        loading: '↻'
    },
    spyro: {
        'bulk-scrape': '✦', 'ra-sync': '◆', 'ra-refresh': '❋',
        'psn-refresh': '◆', 'image-resize': '✥', 'box-build': '✥', 'ai-fill': '✺',
        'hltb-bulk': '✠', 'alt-titles-backfill': '✣',
        paused: '◆', resume: '▶', complete: '◆', queued: '⚜',
        cancelled: '✘', background: '▽',
        success: '◆', error: '✘', warning: '◈', info: '✦',
        'stat-success': '◆', 'stat-failed': '✘', 'stat-skipped': '▸',
        starting: '✦', running: '✦', cancel: '✘', save: '◆',
        loading: '❋'
    },
    ffvii: {
        'bulk-scrape': '≋', 'ra-sync': '⚓', 'ra-refresh': '↺',
        'psn-refresh': '⚓', 'image-resize': '◇', 'box-build': '◇', 'ai-fill': '◍',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '∿', resume: '▶', complete: '◍', queued: '⊕',
        cancelled: '⊘', background: '▿',
        success: '◍', error: '⊘', warning: '◈', info: '◎',
        'stat-success': '◍', 'stat-failed': '⊘', 'stat-skipped': '▹',
        starting: '≋', running: '≋', cancel: '⊘', save: '◍',
        loading: '↺'
    },
    halo: {
        'bulk-scrape': '⟩⟩', 'ra-sync': '⬢', 'ra-refresh': '⟳',
        'psn-refresh': '⬢', 'image-resize': '⊞', 'box-build': '⊞', 'ai-fill': '◎',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▮▮', resume: '▶', complete: '✓', queued: '≡',
        cancelled: '✗', background: '▼',
        success: '✓', error: '✗', warning: '▲', info: '◆',
        'stat-success': '✓', 'stat-failed': '✗', 'stat-skipped': '▷',
        starting: '▶', running: '▶', cancel: '✗', save: '✓',
        loading: '◐'
    },
    gears: {
        'bulk-scrape': '⟩⟩', 'ra-sync': '⚙', 'ra-refresh': '⟳',
        'psn-refresh': '⚙', 'image-resize': '⊞', 'box-build': '⚙', 'ai-fill': '◎',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▮▮', resume: '▶', complete: '✓', queued: '≡',
        cancelled: '✗', background: '▼',
        success: '✓', error: '✗', warning: '▲', info: '◆',
        'stat-success': '✓', 'stat-failed': '✗', 'stat-skipped': '▷',
        starting: '▶', running: '▶', cancel: '✗', save: '✓',
        loading: '⚙'
    },
    forza: {
        'bulk-scrape': '»»', 'ra-sync': '◆', 'ra-refresh': '⟲',
        'psn-refresh': '◆', 'image-resize': '⬡', 'box-build': '⬡', 'ai-fill': '◬',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▪▪', resume: '▶', complete: '⚑', queued: '▫',
        cancelled: '✕', background: '▾',
        success: '⚑', error: '✕', warning: '◈', info: '◇',
        'stat-success': '⚑', 'stat-failed': '✕', 'stat-skipped': '▹',
        starting: '»»', running: '»»', cancel: '✕', save: '⚑',
        loading: '⟲'
    },
    fable: {
        'bulk-scrape': '✦', 'ra-sync': '☩', 'ra-refresh': '❋',
        'psn-refresh': '☩', 'image-resize': '✥', 'box-build': '✥', 'ai-fill': '✺',
        'hltb-bulk': '✠', 'alt-titles-backfill': '✣',
        paused: '◆', resume: '▶', complete: '✧', queued: '⚜',
        cancelled: '✘', background: '▽',
        success: '✧', error: '✘', warning: '◈', info: '✦',
        'stat-success': '✧', 'stat-failed': '✘', 'stat-skipped': '▸',
        starting: '✦', running: '✦', cancel: '✘', save: '✧',
        loading: '❋'
    }
};

/**
 * Get a themed icon by key.
 * @param {string} key - Icon key (job type, state, or notification type)
 * @param {string} [fallback] - Fallback if key not found
 * @returns {string} Themed icon character(s)
 */
function getThemedIcon(key, fallback) {
    const theme = document.documentElement.getAttribute('data-theme') || 'cyberpunk';
    const icons = ThemeIcons[theme] || ThemeIcons.cyberpunk;
    return icons[key] || fallback || ThemeIcons.cyberpunk[key] || key;
}

const UnifiedToastController = {
    container: null,
    activeToasts: new Map(),  // Map of jobId -> toast element
    pollingIntervals: new Map(),  // Map of type -> interval
    pollingEndpoints: new Map(),  // Map of type -> endpoint URL
    activeOperations: new Map(),  // Map of type -> boolean (is running)
    pollCallbacks: new Map(),     // Map of type -> callback fn (external consumers of poll data)
    _pollAbortControllers: new Map(),  // Map of type -> AbortController (cancel in-flight fetches)
    _initialized: false,          // Guard against duplicate init
    _resizeHandler: null,         // Stored for cleanup

    _visibilityHandler: null,     // Stored for cleanup
    _broadcastChannel: null,      // BroadcastChannel for cross-tab communication
    activePollIntervalMs: 2000,   // 2 seconds when operation is active
    callbackPollIntervalMs: 1500, // while a page's callback watches the job

    /**
     * Initialize the toast controller
     */
    init() {
        if (this._initialized) return;  // Prevent duplicate initialization
        this._initialized = true;
        this.createContainer();
        this.cleanupOldCompletionKeys();
        this.setupBroadcastChannel();
        if (window.IS_LOGGED_IN === false) return;
        this.startPolling();
        this.restoreSavedState();
        this.setupVisibilityHandler();
    },

    /**
     * Clean up old completion tracking keys from localStorage.
     * Each key's value is the time it was written (ms); keep the last hour.
     * A value that is not a time (older pages wrote 'true') is dropped.
     */
    cleanupOldCompletionKeys() {
        const hourAgo = Date.now() - 3600 * 1000;
        const keysToRemove = [];
        for (let i = 0; i < localStorage.length; i++) {
            const key = localStorage.key(i);
            if (key && key.startsWith('toast_completion_')) {
                const written = parseInt(localStorage.getItem(key), 10);
                if (!(written >= hourAgo)) keysToRemove.push(key);
            }
        }
        keysToRemove.forEach(key => localStorage.removeItem(key));
    },

    /**
     * True the first time any tab sees this job's completion; records it so
     * other tabs and later page loads do not announce it again.
     */
    claimCompletion(type, data) {
        const key = `toast_completion_${type}_${data.job_id || data.start_time || Date.now()}`;
        if (localStorage.getItem(key)) return false;
        localStorage.setItem(key, String(Date.now()));
        return true;
    },

    /**
     * Set up BroadcastChannel for cross-tab communication.
     * Messages: job-started, job-ended, job-cancelled
     */
    setupBroadcastChannel() {
        try {
            this._broadcastChannel = new BroadcastChannel('retrodb-jobs');
            this._broadcastChannel.onmessage = (event) => {
                this._handleBroadcast(event.data);
            };
        } catch (e) {
            console.debug('BroadcastChannel not available:', e.message);
        }
    },

    /**
     * Broadcast a job event to all other tabs.
     * @param {string} event - Event type: 'job-started', 'job-ended', 'job-cancelled'
     * @param {string} jobType - Operation type (e.g. 'bulk-scrape', 'ra-sync')
     * @param {Object} [data] - Optional status data to include
     */
    broadcast(event, jobType, data) {
        if (!this._broadcastChannel) return;
        try {
            this._broadcastChannel.postMessage({ event, jobType, data: data || {} });
        } catch (e) {
        }
    },

    /**
     * Handle an incoming broadcast from another tab.
     */
    _handleBroadcast(msg) {
        if (!msg || !msg.event || !msg.jobType) return;
        const { event, jobType, data } = msg;

        switch (event) {
            case 'job-started': {
                this.activeOperations.set(jobType, true);
                const config = this.getTypeConfig(jobType);
                if (config && data && !this.activeToasts.has(`active-${jobType}`)) {
                    this.showActiveToast(jobType, config, data);
                }
                this._startActivePolling(jobType);
                break;
            }
            case 'job-ended': {
                this.activeOperations.set(jobType, false);
                const endpoint = this.pollingEndpoints.get(jobType);
                if (endpoint) {
                    this.pollStatus(jobType, endpoint);
                }
                break;
            }
            case 'job-cancelled': {
                this.activeOperations.set(jobType, false);
                this.hideActiveToast(jobType);
                this._stopTypePolling(jobType);
                break;
            }
        }
    },

    /**
     * Handle tab visibility changes - pause polling when hidden
     */
    setupVisibilityHandler() {
        if (this._visibilityHandlerSet) return;
        this._visibilityHandlerSet = true;
        this._visibilityHandler = () => {
            if (document.hidden) {
                this.stopAllPolling();
            } else {
                this._burstPollAll();
                for (const [type, isActive] of this.activeOperations) {
                    if (isActive && !this.pollingIntervals.has(type)) {
                        this._startActivePolling(type);
                    }
                }
            }
        };
        document.addEventListener('visibilitychange', this._visibilityHandler);
    },

    /**
     * Stop all polling intervals and abort in-flight requests
     */
    stopAllPolling() {
        for (const intervalId of this.pollingIntervals.values()) {
            clearInterval(intervalId);
        }
        this.pollingIntervals.clear();
        for (const ac of this._pollAbortControllers.values()) {
            ac.abort();
        }
        this._pollAbortControllers.clear();
    },

    /**
     * Create the unified toast container
     */
    createContainer() {
        const existingContainers = document.querySelectorAll('.unified-toast-container, #unifiedToastContainer');
        if (existingContainers.length > 1) {
            console.warn(`Found ${existingContainers.length} toast containers, cleaning up...`);
            for (let i = 1; i < existingContainers.length; i++) {
                existingContainers[i].remove();
            }
        }

        if (document.getElementById('unifiedToastContainer')) {
            this.container = document.getElementById('unifiedToastContainer');
            this.positionContainer();
            this.positionBackToTop();
            this.watchRoom();
            return;
        }

        this.container = document.createElement('div');
        this.container.id = 'unifiedToastContainer';
        this.container.className = 'unified-toast-container';
        document.body.appendChild(this.container);
        this.watchRoom();

        this.container.addEventListener('click', (e) => {
            const target = e.target.closest('[data-toast-action]');
            if (!target) return;
            const action = target.dataset.toastAction;
            const type = target.dataset.toastType;
            if (action === 'navigate') {
                this.navigateTo(type, target.dataset.toastReturnUrl || '');
                return;
            }
            e.stopPropagation();
            if (action === 'pause') {
                this.togglePause(type);
            } else if (action === 'cancel') {
                this.cancel(type);
            } else if (action === 'cancel-ra-queued') {
                this.cancelRAQueued(Number(target.dataset.raQueueId));
            }
        });

        this.container.addEventListener('keydown', (e) => {
            if (e.key !== 'Enter') return;
            const target = e.target.closest('[data-toast-action="navigate"]');
            if (!target || target !== e.target) return;
            e.preventDefault();
            this.navigateTo(target.dataset.toastType, target.dataset.toastReturnUrl || '');
        });

        this.positionContainer();
        this.positionBackToTop();

        if (!this._containerListenersSet) {
            this._containerListenersSet = true;

            window.addEventListener('load', () => {
                this.positionContainer();
                this.positionBackToTop();
            });

            setTimeout(() => {
                this.positionContainer();
                this.positionBackToTop();
            }, 500);

            let resizeTimer;
            this._resizeHandler = () => {
                clearTimeout(resizeTimer);
                resizeTimer = setTimeout(() => {
                    this.positionContainer();
                    this.positionBackToTop();
                    this.reserveRoom();
                }, 150);
            };
            window.addEventListener('resize', this._resizeHandler, { passive: true });
        }
    },

    /**
     * The box the page's content occupies. An adaptive page (PASS-59-104)
     * spans the whole main area with .content-wrapper, so its content box is
     * the .page-box inside; any other page's is the wrapper itself.
     */
    _contentBox() {
        return document.querySelector('.content-wrapper.adaptive > .page-box')
            || document.querySelector('.content-wrapper');
    },

    /**
     * Position the toast container based on the content box's position.
     * Toast sits to the LEFT of content with a 10px gap between toast right edge and content left edge.
     * Dynamically adjusts toast width to fit the available space; with no room
     * it overlaps the content's left edge.
     */
    positionContainer() {
        const contentWrapper = this._contentBox();
        if (!contentWrapper) {
            if (!this._positionRetryCount) this._positionRetryCount = 0;
            if (this._positionRetryCount < 10) {
                this._positionRetryCount++;
                setTimeout(() => this.positionContainer(), 100);
            }
            return;
        }

        if (!this.container) return;

        this._positionRetryCount = 0;

        const contentRect = contentWrapper.getBoundingClientRect();
        const gap = 10;
        const maxToastWidth = 360;
        const minToastWidth = 260;

        const sidebar = document.querySelector('.sidebar');
        const sidebarRight = sidebar ? sidebar.getBoundingClientRect().right : 260;
        const sidebarGap = 10;  // Minimum gap from sidebar
        const minLeft = sidebarRight + sidebarGap;

        const availableSpace = contentRect.left - minLeft - gap;

        let toastWidth = Math.min(maxToastWidth, Math.max(minToastWidth, availableSpace));

        let leftPos = contentRect.left - toastWidth - gap;

        if (leftPos < minLeft) {
            leftPos = minLeft;
            const fitWidth = contentRect.left - leftPos - gap;
            toastWidth = Math.max(minToastWidth, Math.min(maxToastWidth, fitWidth));
        }

        this.container.style.setProperty('left', leftPos + 'px', 'important');
        this.container.style.setProperty('width', toastWidth + 'px', 'important');

        this.container.querySelectorAll('.unified-toast').forEach(card => {
            card.style.width = toastWidth + 'px';
        });

        this._currentToastWidth = toastWidth;
    },

    /** Keep --toast-room right as notices come, go and change size. */
    watchRoom() {
        if (this._roomObserver || typeof ResizeObserver !== 'function') return;
        this._roomObserver = new ResizeObserver(() => this.reserveRoom());
        this._roomObserver.observe(this.container);
    },

    /**
     * Tell the page how much of the window's bottom the notices take, as
     * --toast-room, so it can be scrolled clear of them.
     */
    reserveRoom() {
        const box = this.container.getBoundingClientRect();
        const room = box.height ? Math.ceil(window.innerHeight - box.top) + 8 : 0;
        document.documentElement.style.setProperty('--toast-room', room + 'px');
    },

    /**
     * Position the Back to Top button 10px to the right of the content box's right edge.
     * Falls back to right: 20px, over the content, if it would go off-screen.
     */
    positionBackToTop() {
        const btn = document.getElementById('backToTopBtn');
        if (!btn) return;

        const contentWrapper = this._contentBox();
        if (!contentWrapper) return;

        const contentRect = contentWrapper.getBoundingClientRect();
        const gap = 10;
        const btnSize = 50;

        const leftPos = contentRect.right + gap;

        if (leftPos + btnSize > window.innerWidth - 10) {
            btn.style.left = 'auto';
            btn.style.right = '20px';
        } else {
            btn.style.right = 'auto';
            btn.style.left = leftPos + 'px';
        }
    },

    /**
     * Register endpoints and run a one-time burst poll to detect in-progress jobs.
     * No idle polling is started — only active jobs get polled.
     */
    startPolling() {
        for (const config of Object.values(ToastTypes)) {
            if (config.editorOnly && !window.IS_EDITOR) continue;
            this.pollingEndpoints.set(config.id, config.endpoint);
        }

        for (const type of this.pollingEndpoints.keys()) {
            this.activeOperations.set(type, false);
        }

        this._burstPollAll();
    },

    /**
     * Burst poll all endpoints once (no recurring interval).
     * If a job is found active, starts active polling for that type.
     */
    _burstPollAll() {
        for (const [type, endpoint] of this.pollingEndpoints) {
            this.pollStatus(type, endpoint);
        }
    },

    /**
     * Start active (2s) polling for a specific type.
     * @param {string} type - Operation type
     */
    _startActivePolling(type) {
        if (document.hidden) return;
        if (this.pollingIntervals.has(type)) {
            clearInterval(this.pollingIntervals.get(type));
        }
        const endpoint = this.pollingEndpoints.get(type);
        if (!endpoint) return;

        const ms = this.pollCallbacks.has(type)
            ? this.callbackPollIntervalMs : this.activePollIntervalMs;
        const intervalId = setInterval(() => {
            this.pollStatus(type, endpoint);
        }, ms);
        this.pollingIntervals.set(type, intervalId);
    },

    /**
     * Stop polling for a specific type.
     */
    _stopTypePolling(type) {
        const intervalId = this.pollingIntervals.get(type);
        if (intervalId) {
            clearInterval(intervalId);
            this.pollingIntervals.delete(type);
        }
    },

    /**
     * Mark a job active or not. Active starts its 2s polling; not active
     * stops its polling.
     */
    adjustPollingSpeed(type, isActive) {
        this.activeOperations.set(type, isActive);
        if (isActive) {
            this._startActivePolling(type);
        } else {
            this._stopTypePolling(type);
        }
    },

    /**
     * Immediately poll all types so toasts appear without waiting.
     * Polls twice (now + 2s) to handle the race where a just-started job
     * hasn't registered with its status endpoint yet on the first poll.
     */
    pollAllNow() {
        this._burstPollAll();
        setTimeout(() => {
            this._burstPollAll();
        }, 2000);
    },

    /**
     * Register a callback to receive poll data for a type.
     * This makes the toast controller the single poller — the callback
     * receives the same data the toast uses, so both stay perfectly in sync.
     * Also switches to a faster poll rate while a callback is registered.
     */
    registerPollCallback(type, callback) {
        this.pollCallbacks.set(type, callback);
        const endpoint = this.pollingEndpoints.get(type);
        if (endpoint) {
            this._stopTypePolling(type);
            this.pollStatus(type, endpoint);
            this.pollingIntervals.set(type, setInterval(() => {
                this.pollStatus(type, endpoint);
            }, this.callbackPollIntervalMs));
        }
    },

    /**
     * Unregister a poll callback and revert to normal polling speed
     */
    unregisterPollCallback(type) {
        this.pollCallbacks.delete(type);
        const isActive = this.activeOperations.get(type) || false;
        if (isActive) {
            this._startActivePolling(type);
        } else {
            this._stopTypePolling(type);
        }
    },

    /**
     * Say once that a service has stopped at its limit (PASS-59-215).
     */
    sayServiceStops(sentences) {
        this._saidServiceStops = this._saidServiceStops || new Set();
        for (const said of sentences || []) {
            if (this._saidServiceStops.has(said)) continue;
            this._saidServiceStops.add(said);
            showNotification(said, 'warning');
        }
    },

    /**
     * Poll status for a specific type
     */
    async pollStatus(type, endpoint) {
        const prevAbort = this._pollAbortControllers.get(type);
        if (prevAbort) {
            if (Date.now() - prevAbort._startedAt < 10000) return;
            prevAbort.abort();
        }
        const ac = new AbortController();
        ac._startedAt = Date.now();
        this._pollAbortControllers.set(type, ac);
        try {
            let data;
            try {
                data = await API.get(endpoint, { signal: ac.signal });
            } finally {
                if (this._pollAbortControllers.get(type) === ac) {
                    this._pollAbortControllers.delete(type);
                }
            }

            if (data.success === false) return;

            const wasActive = this.activeOperations.get(type) || false;
            this.updateToasts(type, data);
            this.sayServiceStops(data.service_stops);

            const isActive = data.running && !data.completed;
            const hasToast = this.activeToasts.has(`active-${type}`);

            if (isActive && (!wasActive || !this.pollingIntervals.has(type))) {
                this._startActivePolling(type);
            } else if (!isActive && wasActive && data.completed) {
                this._stopTypePolling(type);
                this.broadcast('job-ended', type, data);
            } else if (!isActive && wasActive && !data.completed && hasToast) {
                this._stopTypePolling(type);
                const endpoint2 = this.pollingEndpoints.get(type);
                if (endpoint2) {
                    this.pollingIntervals.set(type, setInterval(() => {
                        this.pollStatus(type, endpoint2);
                    }, 5000));
                }
            } else if (!isActive && wasActive) {
                this._stopTypePolling(type);
                this.broadcast('job-ended', type, data);
            } else if (!isActive && !this.pollCallbacks.has(type) && !hasToast) {
                this._stopTypePolling(type);
            }

            const callback = this.pollCallbacks.get(type);
            if (callback) callback(data);

            document.dispatchEvent(new CustomEvent('retrodb:job-status', {detail: {type, data}}));

        } catch (e) {
            if (e.name === 'AbortError') return;  // Expected when aborting stale requests
            console.debug(`Toast poll error for ${type}:`, e.message || e);
        }
    },

    /**
     * Update toasts based on status data
     * Creates active toasts if an operation is running but no toast exists (self-healing).
     * Toast removal is handled by completion or explicit cancel.
     */
    updateToasts(type, data) {
        const typeConfig = this.getTypeConfig(type);
        if (!typeConfig) return;

        const isActive = data.running && !data.completed;

        this.activeOperations.set(type, isActive);

        const toastId = `active-${type}`;
        const existingToast = this.activeToasts.get(toastId);

        if (isActive && !existingToast) {
            this.showActiveToast(type, typeConfig, data);
        } else if (existingToast && (isActive || data.completed)) {
            this.updateActiveToastContent(existingToast, type, typeConfig, data);
        }

        if (data.completed && existingToast) {
            this.handleCompletion(type, data);
        }

        if (data.completed && !existingToast) {
            if (this.claimCompletion(type, data)) {
                if (data.error) {
                    showNotification(t('{job} failed: {error}', {job: typeConfig.name, error: data.error}), 'error');
                } else if (data.notice) {
                    showNotification(`${typeConfig.name}: ${data.notice}`, 'info');
                } else if (data.cancelled) {
                    showNotification(t('{job} cancelled', {job: typeConfig.name}), 'warning');
                } else {
                    const total = this.successCount(data) || data.processed || 0;
                    showNotification(t('{job} completed ({n} processed)', {job: typeConfig.name, n: total}), 'success');
                }
            }
        }

        if (type === 'bulk-scrape' && data.queue) {
            this.updateQueuedToasts(type, data.queue);
        }

        if ((type === 'ra-sync' || type === 'ra-refresh') && Array.isArray(data.ra_queue)) {
            this.updateRAQueuedToasts(data.ra_queue);
        }
    },

    /**
     * Draw the RA jobs waiting on the server (PASS-59-268). Every ra-sync and
     * ra-refresh status reply carries `ra_queue`; the server starts each job
     * itself, so the page only shows the list, on any device.
     */
    updateRAQueuedToasts(queue) {
        if (!this.container) this.createContainer();
        const wanted = new Set();
        queue.forEach((item, index) => {
            const toastId = `queued-ra-${item.id}`;
            wanted.add(toastId);
            let toast = this.activeToasts.get(toastId);
            if (!toast) {
                toast = this.createRAQueuedToast(item);
                this.activeToasts.set(toastId, toast);
                this.container.appendChild(toast);
            }
            const posEl = toast.querySelector('.queue-position');
            if (posEl) posEl.textContent = `#${index + 1}`;
        });
        for (const [toastId, toast] of this.activeToasts) {
            if (toastId.startsWith('queued-ra-') && !wanted.has(toastId)) {
                toast.remove();
                this.activeToasts.delete(toastId);
            }
        }
        this._raQueueWaiting = queue.length > 0;
    },

    /**
     * A queued toast for one waiting RA job: {id, kind, system_name}.
     */
    createRAQueuedToast(item) {
        const config = item.kind === 'sync' ? ToastTypes.RA_SYNC : ToastTypes.RA_REFRESH;
        const toast = document.createElement('div');
        toast.className = `unified-toast queued-toast ra-${item.kind === 'sync' ? 'sync' : 'refresh'}-queued-toast`;
        toast.dataset.priority = '10';
        toast.style.order = 90;
        toast.style.setProperty('--toast-color', config.queuedColor);

        const title = item.kind === 'sync'
            ? `${getThemedIcon('ra-sync')} ${this.escapeHtml(t('Sync: {system}', {system: item.system_name}))}`
            : `${getThemedIcon('ra-refresh')} ${this.escapeHtml(t('Refresh: {system}', {system: item.system_name || t('All Systems')}))}`;

        toast.innerHTML = `
            <div class="toast-content">
                <div class="toast-main">
                    <div class="toast-icon">${getThemedIcon('queued')}</div>
                    <div class="toast-info">
                        <div class="toast-title">${title}</div>
                        <div class="toast-subtitle"><span class="queue-position"></span> ${this.escapeHtml(t('in queue'))}</div>
                    </div>
                </div>
                <div class="toast-controls">
                    <button class="toast-btn cancel" data-toast-action="cancel-ra-queued" data-ra-queue-id="${this.escapeHtml(String(item.id))}" title="${this.escapeHtml(t('Remove from queue'))}" aria-label="${this.escapeHtml(t('Remove from queue'))}">
                        ✕
                    </button>
                </div>
            </div>
        `;
        return toast;
    },

    /**
     * A page's RA request came back `queued`: the server holds it, so say so
     * in the server's words and poll to draw the waiting list.
     */
    raJobQueued(data) {
        showNotification(data.message || t('Added to queue - will start when current operation completes'), 'info');
        this.pollAllNow();
    },

    /**
     * Take a waiting RA job out of the server's queue.
     */
    async cancelRAQueued(queueId) {
        try {
            const result = await API.post(`/api/ra-queue/${queueId}/cancel`);
            if (result.success) {
                this.updateRAQueuedToasts(result.queue || []);
            } else {
                showNotification(result.error || t('Could not remove it from the queue'), 'error');
                this.pollAllNow();
            }
        } catch (e) {
            console.error('Could not cancel the queued RA job:', e);
            showNotification(t('Could not remove it from the queue'), 'error');
        }
    },

    /**
     * A page has just started a job: draw its card now with `initialData`,
     * poll fast, and tell the other tabs. The first poll then takes over.
     */
    startJobCard(type, initialData) {
        this.showActiveToast(type, this.getTypeConfig(type), initialData);
        this.adjustPollingSpeed(type, true);
        this.broadcast('job-started', type, initialData);
    },

    /**
     * Get type configuration
     */
    getTypeConfig(type) {
        return ToastTypeById[type] || null;
    },

    /**
     * Everything a job's card draws, worked out from its status. The card is
     * built from this when it is created and rewritten from it on each poll,
     * and the update is skipped when it has not changed since the last poll.
     */
    _cardView(config, data) {
        const stats = config.stats.map((stat) => ({
            ...stat,
            value: stat.name === 'success' ? this.successCount(data) : (data[stat.name] || 0),
        }));
        let currentItem = '';
        for (const field of config.subtitleFields) {
            currentItem = currentItem || data[field];
        }
        return {
            isPaused: !!data.paused,  // classList.toggle flips on undefined
            isComplete: !!data.completed,
            failedText: data.completed && data.error ? String(data.error) : '',
            percent: data.percent || 0,
            total: data.total || 0,
            current: config.countsProcessing ? (data.processing || 1) : (data.current || 0),
            currentItem: (data.completed && (data.error || data.notice) ? String(data.error || data.notice) : currentItem) || t('Processing...'),
            systemName: config.systemName(data),
            extraLine: config.extraLine(data),
            stats,
        };
    },

    /**
     * Show or update an active toast
     */
    showActiveToast(type, config, data) {
        const toastId = `active-${type}`;
        let toast = this.activeToasts.get(toastId);

        if (!toast) {
            toast = this.createActiveToast(type, config, data);
            this.activeToasts.set(toastId, toast);
            this.container.appendChild(toast);
            if (this.activeToasts.size === 1) {
                this.positionContainer();
            }
        }

        this.updateActiveToastContent(toast, type, config, data);
    },

    /**
     * Create an active toast element
     */
    createActiveToast(type, config, data) {
        const toast = document.createElement('div');
        toast.className = `unified-toast active-toast ${type}-toast`;
        toast.dataset.type = type;
        toast.dataset.priority = String(config.priority);
        toast.style.order = 100 - config.priority;

        const borderColor = data.paused ? config.pausedColor : config.activeColor;
        toast.style.setProperty('--toast-color', borderColor);
        toast.style.setProperty('--toast-fill-end', data.paused ? 'var(--toast-status-fill-end)' : '');

        toast.innerHTML = this.getActiveToastHTML(type, config, data);

        return toast;
    },

    /**
     * Get HTML for active toast
     */
    getActiveToastHTML(type, config, data) {
        const view = this._cardView(config, data);
        const { isPaused, percent, total, current, currentItem } = view;
        const fmt = (n) => this.fmtNum(n);
        const statsHTML = view.stats.length ? `
                <div class="toast-stats">
                    ${view.stats.map((stat) => `<span class="stat ${stat.css}">${stat.glyph || getThemedIcon(stat.icon)} <span class="stat-value" data-stat="${stat.name}">${fmt(stat.value)}</span>${stat.label ? ' ' + this.escapeHtml(stat.label()) : ''}</span>`).join('\n                    ')}
                </div>
            ` : '';

        const systemNameHTML = view.systemName
            ? `<div class="toast-system-name" data-system-name>${this.escapeHtml(view.systemName)}</div>`
            : '';

        const extraLineHTML = view.extraLine
            ? `<div class="toast-system-name" data-extra-line>${this.escapeHtml(view.extraLine)}</div>`
            : '';

        return `
            <div class="toast-content">
                <div class="toast-main" role="link" tabindex="0" data-toast-action="navigate" data-toast-type="${this.escapeHtml(type)}" data-toast-return-url="${this.escapeHtml(data.return_url || '')}">
                    <div class="toast-icon ${isPaused ? 'paused' : ''}">${isPaused ? getThemedIcon('paused') : getThemedIcon(type)}</div>
                    <div class="toast-info">
                        <div class="toast-title ${isPaused ? 'paused' : ''}">${this.escapeHtml(config.name)} ${isPaused ? t('(Paused)') : t('Running')}</div>
                        ${systemNameHTML}
                        <div class="toast-subtitle" data-subtitle>${this.escapeHtml(currentItem)}</div>
                        ${extraLineHTML}
                        <div class="toast-progress-bar">
                            <div class="toast-progress-fill" data-progress style="width: ${percent}%"></div>
                        </div>
                        <div class="toast-progress-text">
                            <span><span data-current>${fmt(current)}</span> / <span data-total>${fmt(total)}</span></span>
                            <span>(<span data-percent>${percent}</span>%)</span>
                        </div>
                        ${statsHTML}
                    </div>
                </div>
                <div class="toast-controls">
                    ${config.pause ? `
                    <button class="toast-btn pause" data-toast-action="pause" data-toast-type="${this.escapeHtml(type)}" title="${this.escapeHtml(isPaused ? t('Resume') : t('Pause'))}" aria-label="${this.escapeHtml(isPaused ? t('Resume') : t('Pause'))}">
                        <span data-pause-icon aria-hidden="true">${getThemedIcon(isPaused ? 'resume' : 'paused')}</span>
                    </button>
                    ` : ''}
                    <button class="toast-btn cancel" data-toast-action="cancel" data-toast-type="${this.escapeHtml(type)}" title="${this.escapeHtml(t('Cancel'))}" aria-label="${this.escapeHtml(t('Cancel'))}">
                        ✕
                    </button>
                </div>
            </div>
        `;
    },

    /**
     * Update active toast content
     */
    updateActiveToastContent(toast, type, config, data) {
        const view = this._cardView(config, data);
        const { isPaused, isComplete, percent, total, current, currentItem, failedText } = view;

        const stateSignature = JSON.stringify([type, view.isPaused, view.isComplete, view.failedText, view.percent,
            view.total, view.current, view.currentItem, view.systemName, view.extraLine,
            view.stats.map((stat) => stat.value)]);
        if (toast.dataset.lastState === stateSignature) {
            return;
        }
        toast.dataset.lastState = stateSignature;

        const borderColor = failedText ? 'var(--toast-error)' : isComplete ? config.completedColor : (isPaused ? config.pausedColor : config.activeColor);
        toast.style.setProperty('--toast-color', borderColor);
        const isStatus = failedText || isComplete || isPaused;
        toast.style.setProperty('--toast-fill-end', isStatus ? 'var(--toast-status-fill-end)' : '');

        const icon = toast.querySelector('.toast-icon');
        if (icon) {
            icon.textContent = failedText ? getThemedIcon('error') : isComplete ? getThemedIcon('complete') : (isPaused ? getThemedIcon('paused') : getThemedIcon(type));
            icon.classList.toggle('paused', isPaused);
        }

        const title = toast.querySelector('.toast-title');
        if (title) {
            const statusText = failedText ? t('Stopped') : isComplete ? t('Complete') : (isPaused ? t('(Paused)') : t('Running'));
            title.textContent = `${config.name} ${statusText}`;
            title.classList.toggle('paused', isPaused);
        }

        let systemNameEl = toast.querySelector('[data-system-name]');
        const systemNameValue = view.systemName;
        if (systemNameValue) {
            if (systemNameEl) {
                systemNameEl.textContent = systemNameValue;
            } else {
                const titleEl = toast.querySelector('.toast-title');
                if (titleEl) {
                    const nameDiv = document.createElement('div');
                    nameDiv.className = 'toast-system-name';
                    nameDiv.setAttribute('data-system-name', '');
                    nameDiv.textContent = systemNameValue;
                    titleEl.insertAdjacentElement('afterend', nameDiv);
                }
            }
        }

        const subtitle = toast.querySelector('[data-subtitle]');
        if (subtitle) subtitle.textContent = currentItem;

        const extraLine = view.extraLine;
        let extraEl = toast.querySelector('[data-extra-line]');
        if (extraLine) {
            if (extraEl) {
                extraEl.textContent = extraLine;
            } else if (subtitle) {
                const extraDiv = document.createElement('div');
                extraDiv.className = 'toast-system-name';
                extraDiv.setAttribute('data-extra-line', '');
                extraDiv.textContent = extraLine;
                subtitle.insertAdjacentElement('afterend', extraDiv);
            }
        } else if (extraEl) {
            extraEl.remove();
        }

        const progressFill = toast.querySelector('[data-progress]');
        if (progressFill) progressFill.style.width = `${percent}%`;

        const currentEl = toast.querySelector('[data-current]');
        if (currentEl) currentEl.textContent = this.fmtNum(current);

        const totalEl = toast.querySelector('[data-total]');
        if (totalEl) totalEl.textContent = this.fmtNum(total);

        const percentEl = toast.querySelector('[data-percent]');
        if (percentEl) percentEl.textContent = percent;

        for (const stat of view.stats) {
            const statEl = toast.querySelector(`[data-stat="${stat.name}"]`);
            if (statEl) statEl.textContent = this.fmtNum(stat.value);
        }

        const pauseIcon = toast.querySelector('[data-pause-icon]');
        if (pauseIcon) pauseIcon.textContent = getThemedIcon(isPaused ? 'resume' : 'paused');

        const pauseBtn = toast.querySelector('.toast-btn.pause');
        if (pauseBtn) {
            pauseBtn.title = isPaused ? t('Resume') : t('Pause');
            pauseBtn.setAttribute('aria-label', pauseBtn.title);
            pauseBtn.classList.toggle('is-paused', isPaused);
        }

        if (failedText) {
            Notifications.announce(`${config.name} ${t('Stopped')}: ${failedText}`, { force: true });
        } else if (isComplete) {
            Notifications.announce(`${config.name} ${t('Complete')}`, { force: true });
        } else if (!isPaused && total > 0) {
            Notifications.announce(t('{job}: {current} of {total} ({percent}%)', {
                job: config.name,
                current: this.fmtNum(current),
                total: this.fmtNum(total),
                percent: percent,
            }));
        }
    },

    /**
     * Hide active toast
     */
    hideActiveToast(type) {
        const toastId = `active-${type}`;
        const toast = this.activeToasts.get(toastId);
        if (toast) {
            toast.remove();
            this.activeToasts.delete(toastId);
        }
    },

    /**
     * Handle completion - removes toast and processes queue
     * This is the ONLY place that removes active toasts (besides cancel)
     */
    handleCompletion(type, data) {
        this._hidingCompletion = this._hidingCompletion || new Set();
        if (this._hidingCompletion.has(type)) return;
        this._hidingCompletion.add(type);
        this.claimCompletion(type, data);

        console.debug(`Handling completion for ${type}`, data.job_id);

        setTimeout(() => {
            this._hidingCompletion.delete(type);
            this.hideActiveToast(type);
            if (type === 'bulk-scrape' && window.BulkScrapeOutcomes) BulkScrapeOutcomes.refresh();

            if ((type === 'ra-sync' || type === 'ra-refresh') && this._raQueueWaiting) {
                setTimeout(() => this.pollAllNow(), 1000);
            }
        }, data.error ? 10000 : 2000);
    },

    /**
     * Update queued toasts
     */
    updateQueuedToasts(type, queue) {
        const queueSignature = JSON.stringify(queue.map(j => j.job_id));
        const signatureKey = `_lastQueueSig_${type}`;
        if (this[signatureKey] === queueSignature) {
            return;  // No changes, skip all DOM operations
        }
        this[signatureKey] = queueSignature;

        const queueJobIds = new Set(queue.map(j => j.job_id));

        this.activeToasts.forEach((toast, toastId) => {
            if (toastId.startsWith(`queued-${type}-`)) {
                const jobId = toastId.replace(`queued-${type}-`, '');
                if (!queueJobIds.has(jobId)) {
                    toast.remove();
                    this.activeToasts.delete(toastId);
                }
            }
        });

        queue.forEach((job, index) => {
            const toastId = `queued-${type}-${job.job_id}`;
            let toast = this.activeToasts.get(toastId);

            if (!toast) {
                toast = this.createQueuedToast(type, job, index + 1);
                this.activeToasts.set(toastId, toast);
                this.container.appendChild(toast);
            } else {
                const posEl = toast.querySelector('.queue-position');
                if (posEl && posEl.textContent !== `#${index + 1}`) {
                    posEl.textContent = `#${index + 1}`;
                }
            }
            toast.style.order = 90 + index;
        });
    },

    /**
     * Create a queued toast
     */
    createQueuedToast(type, job, position) {
        const config = this.getTypeConfig(type);
        const toast = document.createElement('div');
        toast.className = `unified-toast queued-toast ${type}-queued-toast`;
        toast.dataset.type = type;
        toast.dataset.jobId = job.job_id;
        toast.dataset.priority = '10';  // Queued toasts above active (lower priority = higher in stack)
        toast.style.order = 90;
        toast.style.setProperty('--toast-color', config.queuedColor);

        const subtitleText = job.system_name || t('Multi-System');
        toast.innerHTML = `
            <div class="toast-content queued">
                <div class="toast-main">
                    <div class="toast-icon">${getThemedIcon('queued')}</div>
                    <div class="toast-info">
                        <div class="toast-title">${this.escapeHtml(config.name)} <span class="queue-position">#${position}</span></div>
                        <div class="toast-subtitle">${this.escapeHtml(subtitleText)}</div>
                        <div class="toast-meta">${this.escapeHtml(tn('{n} game', '{n} games', job.total))} · ${this.escapeHtml(t('in queue'))}</div>
                    </div>
                </div>
                <div class="toast-controls">
                    <button type="button" class="toast-btn" data-open-queue-manager title="${this.escapeHtml(t('Reorder queue'))}" aria-label="${this.escapeHtml(t('Reorder queue'))}">
                        ⇅
                    </button>
                    <button type="button" class="toast-btn cancel" data-cancel-queued aria-label="${this.escapeHtml(t('Remove from queue'))}" title="${this.escapeHtml(t('Remove from queue'))}">
                        ✕
                    </button>
                </div>
            </div>
        `;

        const reorderBtn = toast.querySelector('[data-open-queue-manager]');
        if (reorderBtn && typeof window.openQueueManager === 'function') {
            reorderBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                window.openQueueManager();
            });
        } else if (reorderBtn) {
            reorderBtn.remove();
        }

        const cancelBtn = toast.querySelector('[data-cancel-queued]');
        if (cancelBtn) {
            cancelBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                UnifiedToastController.cancelQueued(type, job.job_id);
            });
        }

        return toast;
    },

    /**
     * Toggle pause for an operation
     */
    async togglePause(type) {
        try {
            const config = this.getTypeConfig(type);
            if (!config || !config.pause) return;
            const status = await API.get(config.endpoint);
            await API.post(status.paused ? config.pause.resume : config.pause.pause);
        } catch (e) {
            console.error(`Error toggling pause for ${type}:`, e);
            showNotification(e.message || t('Could not pause or resume it'), 'error');
        }
    },

    /**
     * Cancel an operation
     */
    cancel(type) {
        const config = this.getTypeConfig(type);
        if (typeof showConfirm === 'function') {
            showConfirm(t('⚠️ Cancel {job}', {job: config.name}), t('Are you sure you want to cancel?'), async () => {
                await this.performCancel(type);
            });
        } else {
            this.performCancel(type);
        }
    },

    /**
     * Perform cancellation
     */
    async performCancel(type) {
        try {
            const config = this.getTypeConfig(type);
            if (config) {
                await API.post(config.cancelUrl);
                this._clearCancelled(type);
            }
        } catch (e) {
            if (e.status === 409) {
                this._clearCancelled(type);
            } else if (e.status === 403) {
                showNotification(e.message, 'error');
            } else {
                console.error(`Error cancelling ${type}:`, e);
                showNotification(e.message || t('Could not cancel it'), 'error');
            }
        }
    },

    _clearCancelled(type) {
        this.hideActiveToast(type);
        this._stopTypePolling(type);
        this.activeOperations.set(type, false);
        this.broadcast('job-cancelled', type);
    },

    /**
     * Cancel a queued job
     */
    async cancelQueued(type, jobId) {
        try {
            if (type === 'bulk-scrape') {
                try {
                    await API.post(`/api/bulk-scrape-job/cancel-queued/${jobId}`);
                } catch (e) {
                    if (e.status !== 409) throw e;
                }

                const toastId = `queued-${type}-${jobId}`;
                const toast = this.activeToasts.get(toastId);
                if (toast) {
                    toast.remove();
                    this.activeToasts.delete(toastId);
                }
            }
        } catch (e) {
            console.error(`Error cancelling queued job ${jobId}:`, e);
            showNotification(e.message || t('Could not remove it from the queue'), 'error');
        }
    },

    /**
     * Navigate to the appropriate page.
     *
     * Pass 41.12.B — open-redirect guard. The `returnUrl` argument flows
     * from `localStorage.getItem('bulkScrapeReturnUrl')` and similar
     * sources. localStorage is writable from any same-origin script, so
     * an XSS payload (or a stale value left by a malicious extension)
     * could land an attacker-controlled absolute URL here. Without
     * validation, `window.location.href = 'https://evil.example/...'`
     * would fire on the user's next toast click. Accept only:
     *   (a) same-origin paths starting with `/` (e.g. `/all-games`)
     *   (b) absolute URLs whose parsed origin matches the current page
     */
    navigateTo(type, returnUrl) {
        if (type === 'bulk-scrape') {
            localStorage.setItem('showBulkScrapeModal', 'true');
        }

        if (returnUrl && window.location.pathname !== returnUrl) {
            if (UnifiedToastController._isSafeReturnUrl(returnUrl)) {
                window.location.href = returnUrl;
            } else {
                console.warn('navigateTo: rejecting unsafe returnUrl', returnUrl);
            }
        } else if (type === 'ra-sync' || type === 'ra-refresh') {
            window.location.href = '/achievements';
        } else if (type === 'psn-refresh') {
            window.location.href = '/psn-trophies';
        } else if (type === 'hltb-bulk' || type === 'alt-titles-backfill') {
            window.location.href = '/tools/';
        }
    },

    /**
     * Pass 41.12.B — Validate that a navigation target is same-origin.
     */
    _isSafeReturnUrl(url) {
        if (typeof url !== 'string' || !url) return false;
        try {
            const parsed = new URL(url, window.location.origin);
            return parsed.origin === window.location.origin &&
                   (parsed.protocol === 'http:' || parsed.protocol === 'https:');
        } catch (e) {
            return false;
        }
    },

    /**
     * Remove the browser-storage keys older versions left behind. Nothing is
     * restored: a job's state comes from its status endpoint.
     */
    restoreSavedState() {
        localStorage.removeItem('bulkScrapeJustStarted');
        localStorage.removeItem('bulkScrapeToastState');

        localStorage.removeItem('raOperationsQueue');
        localStorage.removeItem('raSyncQueue');
    },

    /**
     * Format a number with thin-space thousands separators (delegates to global formatNumber)
     */
    fmtNum(n) {
        return typeof formatNumber === 'function' ? formatNumber(n || 0) : String(n || 0);
    },

    /**
     * A job's success count. Bulk scrape reports it as `success_count`, because
     * its status shares the response envelope's `success` flag (Pass 59.75);
     * the other jobs still report it as a numeric `success`.
     */
    successCount(data) {
        if (typeof data.success_count === 'number') return data.success_count;
        return typeof data.success === 'number' ? data.success : 0;
    },

    /**
     * Escape HTML
     */
    escapeHtml(text) {
        return window.escapeHtml ? window.escapeHtml(text) : (text || '');
    },

    /**
     * Cleanup - call on page unload
     */
    cleanup() {
        this.pollingIntervals.forEach(interval => clearInterval(interval));
        this.pollingIntervals.clear();
        this._pollAbortControllers.forEach(ac => ac.abort());
        this._pollAbortControllers.clear();
        if (this._broadcastChannel) {
            this._broadcastChannel.close();
            this._broadcastChannel = null;
        }
        if (this._resizeHandler) {
            window.removeEventListener('resize', this._resizeHandler);
            this._resizeHandler = null;
        }
        if (this._visibilityHandler) {
            document.removeEventListener('visibilitychange', this._visibilityHandler);
            this._visibilityHandler = null;
        }
        this.activeToasts.clear();
        this.pollCallbacks.clear();
        this.activeOperations.clear();
        this._initialized = false;
        this._containerListenersSet = false;
        this._visibilityHandlerSet = false;
    }
};

function goToBulkScrape() {
    UnifiedToastController.navigateTo('bulk-scrape', localStorage.getItem('bulkScrapeReturnUrl') || '/all-games');
}

function toggleToastPause() {
    UnifiedToastController.togglePause('bulk-scrape');
}

function cancelFromToast() {
    UnifiedToastController.cancel('bulk-scrape');
}

function cancelRASync() {
    UnifiedToastController.cancel('ra-sync');
}

document.addEventListener('DOMContentLoaded', () => {
    UnifiedToastController.init();
});

window.addEventListener('pagehide', (e) => {
    if (!e.persisted) UnifiedToastController.cleanup();
});

RetroDB.UnifiedToastController = UnifiedToastController;
RetroDB.ToastController = UnifiedToastController;
RetroDB.ToastTypes = ToastTypes;
RetroDB.ThemeIcons = ThemeIcons;
RetroDB.getThemedIcon = getThemedIcon;

window.UnifiedToastController = UnifiedToastController;
window.ToastController = UnifiedToastController;
window.ToastTypes = ToastTypes;
window.ThemeIcons = ThemeIcons;
window.getThemedIcon = getThemedIcon;

})();

(function(){
/**
 * The games the latest bulk scrape failed or skipped, with the reason
 * (PASS-59-338). The server keeps the list until a fresh bulk scrape starts
 * (services/jobs/bulk_scrape.py, table bulk_scrape_outcomes), so this card
 * comes back after a reload or a restart until the person closes it.
 *
 * Used by the Bulk Scraping window (bulk-scrape.js showResults) and, on every
 * page, by a card beside the job cards once a run ends.
 */
const BulkScrapeOutcomes = {
    CARD_ID: 'bulkOutcomesCard',

    /** One sentence per reason the server records (OUTCOME_REASONS). */
    reasonText(reason) {
        const texts = {
            not_found: t('The game is no longer in the library'),
            cooldown: t('Bulk scraped in the last 24 hours'),
            nothing_new: t('Its last scrape found nothing new; asked again after 30 days'),
            all_filled: t('Every field is already filled'),
            no_results: t('No source found the game'),
            no_match: t('No result was close enough to pass the match filter'),
            source_limit: t('A source had reached its limit; the next bulk scrape asks again'),
            no_updates: t('Found, but there was nothing new to add'),
            no_source: t('No source answered; the next bulk scrape asks again'),
            error: t('An error stopped the scrape'),
        };
        return texts[reason] || reason;
    },

    _item(game) {
        const name = escapeHtml(game.title || t('Game {id}', {id: String(game.game_id)}));
        const link = game.game_id ? `<a href="/game/${encodeURIComponent(game.game_id)}">${name}</a>` : name;
        const detail = game.detail ? `: ${escapeHtml(game.detail)}` : '';
        return `<li>${link} <span class="bulk-outcome-reason">${escapeHtml(this.reasonText(game.reason))}${detail}</span></li>`;
    },

    /** HTML for the list: failed games open, skipped ones under a closed heading. */
    render(games) {
        const failed = games.filter(g => g.outcome === 'failed');
        const skipped = games.filter(g => g.outcome === 'skipped');
        let html = '';
        if (failed.length) {
            html += `<h3 class="bulk-outcomes-heading">${escapeHtml(t('Failed ({count})', {count: formatNumber(failed.length)}))}</h3>`
                + `<ul class="bulk-outcomes-list">${failed.map(g => this._item(g)).join('')}</ul>`;
        }
        if (skipped.length) {
            html += `<details class="bulk-outcomes-skipped"><summary>${escapeHtml(t('Skipped ({count})', {count: formatNumber(skipped.length)}))}</summary>`
                + `<ul class="bulk-outcomes-list">${skipped.map(g => this._item(g)).join('')}</ul></details>`;
        }
        return `<div class="bulk-outcomes">${html}</div>`;
    },

    async _games() {
        const reply = await API.get('/api/bulk-scrape-job/outcomes');
        return (reply && reply.games) || [];
    },

    /** Fill an element (the Bulk Scraping window's) with the list. */
    async fillInto(el) {
        if (!el) return;
        try {
            const games = await this._games();
            el.innerHTML = games.length ? this.render(games) : '';
            el.hidden = !games.length;
        } catch (e) {
            el.hidden = true;
        }
    },

    /** The list in a dialog, from the card. */
    async open() {
        try {
            const games = await this._games();
            showModal(t('Games the bulk scrape failed or skipped'), this.render(games),
                      null, false, null, {allowHtml: true});
        } catch (e) {
            showNotification(t('Could not load the list of games.'), 'error');
        }
    },

    _dismissKey(summary) {
        return `bulk_outcomes_closed_${summary.job_id}`;
    },

    close() {
        const card = document.getElementById(this.CARD_ID);
        if (card && card.dataset.key) localStorage.setItem(card.dataset.key, '1');
        if (card) card.remove();
    },

    /** Show, update or remove the card from a bulk scrape status reply. */
    showFor(status) {
        const old = document.getElementById(this.CARD_ID);
        const summary = status && status.outcomes;
        const count = summary ? summary.failed + summary.skipped : 0;
        const busy = status && status.running && !status.completed;
        if (busy || !count || localStorage.getItem(this._dismissKey(summary))) {
            if (old) old.remove();
            return;
        }
        UnifiedToastController.createContainer();
        const card = old || document.createElement('div');
        card.id = this.CARD_ID;
        card.className = 'unified-toast bulk-outcomes-card';
        card.dataset.key = this._dismissKey(summary);
        card.style.setProperty('--toast-color', summary.failed ? 'var(--toast-warning)' : 'var(--toast-success)');
        const text = t('Bulk scrape finished: {failed} failed, {skipped} skipped',
                       {failed: formatNumber(summary.failed), skipped: formatNumber(summary.skipped)});
        card.innerHTML = `
            <div class="toast-content">
                <div class="toast-main">
                    <div class="toast-icon">${getThemedIcon('complete')}</div>
                    <div class="toast-info">
                        <div class="toast-title">${escapeHtml(text)}</div>
                        <button type="button" class="btn btn-xs btn-secondary" data-on-click="BulkScrapeOutcomes.open">${escapeHtml(t('Show the games'))}</button>
                    </div>
                </div>
                <div class="toast-controls">
                    <button type="button" class="toast-btn cancel" data-on-click="BulkScrapeOutcomes.close" title="${escapeHtml(t('Close'))}" aria-label="${escapeHtml(t('Close'))}">✕</button>
                </div>
            </div>`;
        if (!old) UnifiedToastController.container.appendChild(card);
    },

    /** Ask the server once; used on page load and when a run ends. */
    async refresh() {
        if (document.body.dataset.signedIn !== 'true') return;  // the sign-in page
        try {
            this.showFor(await API.get('/api/bulk-scrape-job/status'));
        } catch (e) {
        }
    },
};

window.BulkScrapeOutcomes = BulkScrapeOutcomes;
document.addEventListener('DOMContentLoaded', () => BulkScrapeOutcomes.refresh());

})();

(function(){
/* =============================================================================
   RETRODB - MAIN JAVASCRIPT
   Interactive functionality for the ROM Library
   ============================================================================= */

window.RetroDB = window.RetroDB || {};

const RetroDBState = {
    currentModal: null,
    screenshotIndex: 0,
    screenshots: [],
};

let _animationObserver = null;
let _backToTopScrollHandler = null;

let _lastErrorToastAt = 0;
const _ERROR_TOAST_INTERVAL_MS = 5000;

function _surfaceError(message) {
    if (typeof showNotification !== 'function') return;
    const now = Date.now();
    if (now - _lastErrorToastAt < _ERROR_TOAST_INTERVAL_MS) return;
    _lastErrorToastAt = now;
    try {
        showNotification(message, 'error');
    } catch (_e) { /* swallow — never loop on a toast failure */ }
}

window.addEventListener('error', function(event) {
    const msg = event.message || '';
    if (!msg || msg === 'Script error.') return;
    _surfaceError(t('Unexpected error: {error}', {error: msg}));
});

window.addEventListener('unhandledrejection', function(event) {
    const r = event.reason;
    let detail;
    if (r instanceof Error) {
        detail = r.message || r.name || t('Unknown error');
    } else if (typeof r === 'string') {
        detail = r;
    } else {
        try { detail = JSON.stringify(r); } catch (_e) { detail = String(r); }
    }
    _surfaceError(t('Unhandled rejection: {error}', {error: detail}));
});

document.addEventListener('DOMContentLoaded', function() {
    initializeSidebar();
    initializeFilters();
    initializeModals();
    initializeScreenshots();
    initializeAnimations();
    initializeTooltips();
    initializeConfirmDialogs();
    initializeBackToTop();

    if (typeof getThemedIcon === 'function') {
        document.querySelectorAll('[data-themed-icon]').forEach(el => {
            el.textContent = getThemedIcon(el.dataset.themedIcon);
        });
    }

    if (typeof StickyScroll !== 'undefined') {
        StickyScroll.stackPositions();
        StickyScroll.updateMargins();

        if (window.location.hash) {
            const hashTarget = document.getElementById(window.location.hash.substring(1));
            if (hashTarget) {
                requestAnimationFrame(() => StickyScroll.to(hashTarget));
            }
        }
    }

    document.querySelectorAll('.tool-tabs, .report-tabs, .settings-tabs, .tab-subnav, ' +
                              '.dashboard-nav, .analytics-nav, .help-nav').forEach(row => {
        const active = row.querySelector('.active');
        if (!active || row.scrollWidth <= row.clientWidth) return;
        const a = active.getBoundingClientRect();
        const r = row.getBoundingClientRect();
        row.scrollLeft += (a.left - r.left) - (r.width - a.width) / 2;
    });
});

function initializeBackToTop() {
    const backToTopBtn = document.getElementById('backToTopBtn');
    if (!backToTopBtn) return;

    if (!(window.BackToTopController && BackToTopController._isInit)) {
        if (_backToTopScrollHandler) {
            window.removeEventListener('scroll', _backToTopScrollHandler);
        }
        let ticking = false;
        _backToTopScrollHandler = function() {
            if (!ticking) {
                window.requestAnimationFrame(function() {
                    if (window.scrollY > 400) {
                        backToTopBtn.classList.add('visible');
                    } else {
                        backToTopBtn.classList.remove('visible');
                    }
                    ticking = false;
                });
                ticking = true;
            }
        };
        window.addEventListener('scroll', _backToTopScrollHandler, { passive: true });
    }

    setTimeout(() => {
        if (window.ToastController) {
            ToastController.positionBackToTop();
        }
    }, 100);

    window.addEventListener('resize', debounce(function() {
        if (window.ToastController) {
            ToastController.positionBackToTop();
        }
    }, 250), { passive: true });
}

window.scrollToTop = () => window.scrollTo({ top: 0, behavior: scrollMotion() });

function initializeImageErrorHandling() {
    function handle(target) {
        if (!target || !target.dataset) return;
        const action = target.dataset.onError;
        if (!action) return;

        delete target.dataset.onError;

        if (action === 'hide') {
            target.style.display = 'none';
        } else if (action === 'hide-show-next') {
            target.style.display = 'none';
            const sibling = target.nextElementSibling;
            if (sibling) sibling.style.display = 'flex';
        } else if (action === 'hide-show-id') {
            target.style.display = 'none';
            const targetId = target.dataset.onErrorTargetId;
            if (targetId) {
                const placeholder = document.getElementById(targetId);
                if (placeholder) placeholder.style.display = 'flex';
            }
        } else if (action === 'src') {
            const src = target.dataset.onErrorSrc;
            if (src) {
                target.removeAttribute('srcset');
                target.removeAttribute('sizes');
                if (target.dataset.onErrorRemoveClass) {
                    target.classList.remove(target.dataset.onErrorRemoveClass);
                }
                target.src = src;
            }
        } else if (action === 'outer-html') {
            const html = target.dataset.onErrorHtml;
            if (html) target.outerHTML = html;
        }
    }

    document.addEventListener('error', function(event) {
        handle(event.target);
    }, /* useCapture */ true);

    const sweep = () => document.querySelectorAll('img[data-on-error]').forEach(img => {
        if (img.complete && img.naturalWidth === 0 && img.getAttribute('src')) handle(img);
    });
    sweep();
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', sweep);
}

initializeImageErrorHandling();

const _DELEGATED_EVENTS = ['click', 'change', 'input', 'keydown', 'keyup',
    'keypress', 'submit', 'mouseover', 'mouseout'];

function _resolveActionPath(root, path) {
    let value = root;
    for (const part of path.split('.')) {
        if (value == null) return undefined;
        value = value[part];
    }
    return value;
}

function _resolveActionArg(arg, el, event) {
    if (typeof arg !== 'string' || arg[0] !== '$') return arg;
    const match = /^\$(this|event)(?:\.(.+))?$/.exec(arg);
    if (!match) return arg;
    const base = match[1] === 'this' ? el : event;
    return match[2] ? _resolveActionPath(base, match[2]) : base;
}

let _knownActions = null;
function _isKnownAction(name) {
    if (!_knownActions) _knownActions = new Set(window.RETRODB_ACTIONS || []);
    return _knownActions.has(name);
}

function _runAction(el, eventName, event) {
    const name = el.getAttribute('data-on-' + eventName);
    if (el.hasAttribute('data-self-only') && event.target !== el) return;
    if (el.dataset.key && eventName.startsWith('key') && event.key !== el.dataset.key) return;
    if (el.hasAttribute('data-prevent')) event.preventDefault();
    if (!name) return;  // a bare data-on-<event> only stops or prevents
    if (!_isKnownAction(name)) {
        console.error(`data-on-${eventName}: "${name}" is not a handler this app writes`);
        return;
    }
    const dot = name.lastIndexOf('.');
    const owner = dot === -1 ? window : _resolveActionPath(window, name.slice(0, dot));
    const fn = owner ? owner[name.slice(dot + 1)] : undefined;
    if (typeof fn !== 'function') {
        console.error(`data-on-${eventName}: no function "${name}"`);
        return;
    }
    let args = [];
    if (el.dataset.args) {
        try {
            args = JSON.parse(el.dataset.args);
        } catch (e) {
            console.error(`data-args on data-on-${eventName}="${name}" is not JSON`, e);
            return;
        }
    }
    fn.apply(owner, args.map(arg => _resolveActionArg(arg, el, event)));
    if (el.hasAttribute('data-clear-value')) el.value = '';
}

function navigateTo(url) { window.location.href = url; }
function clickElement(id) { document.getElementById(id)?.click(); }
function hideParent(el) { el.parentElement.style.display = 'none'; }
function removeParent(el) { el.parentElement.remove(); }
function setTextFromValue(targetId, el) {
    document.getElementById(targetId).textContent = el.value;
}
function openDatePicker(pickerId, sourceId) {
    const picker = document.getElementById(pickerId);
    picker.value = document.getElementById(sourceId).value;
    picker.showPicker();
}

window.navigateTo = navigateTo;
window.clickElement = clickElement;
window.hideParent = hideParent;
window.removeParent = removeParent;
window.setTextFromValue = setTextFromValue;
window.openDatePicker = openDatePicker;

function initializeDelegatedActions() {
    _DELEGATED_EVENTS.forEach(eventName => {
        const selector = `[data-on-${eventName}]`;
        document.addEventListener(eventName, function(event) {
            if (!(event.target instanceof Element)) return;
            let el = event.target.closest(selector);
            while (el) {
                _runAction(el, eventName, event);
                if (el.hasAttribute('data-stop')) event.stopPropagation();
                if (event.cancelBubble) return;
                el = el.parentElement && el.parentElement.closest(selector);
            }
        }, /* useCapture */ true);
    });
}

initializeDelegatedActions();

document.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' && e.key !== ' ') return;
    const el = e.target;
    if (!(el instanceof Element) || el.tagName === 'BUTTON') return;
    if (!el.matches('[role="button"][tabindex]')) return;
    e.preventDefault();
    el.click();
});

function initializeSidebar() {
    const sidebar = document.querySelector('.sidebar');
    const toggleBtn = document.querySelector('.sidebar-toggle');
    const mainContent = document.querySelector('.main-content');

    if (toggleBtn) {
        toggleBtn.addEventListener('click', function() {
            sidebar.classList.toggle('collapsed');
            mainContent.classList.toggle('sidebar-collapsed');
            localStorage.setItem('sidebarCollapsed', sidebar.classList.contains('collapsed'));
            setTimeout(() => {
                if (window.ToastController) {
                    ToastController.positionContainer();
                    ToastController.positionBackToTop();
                }
            }, 300);
        });
    }

    const isCollapsed = localStorage.getItem('sidebarCollapsed') === 'true';
    if (isCollapsed && sidebar) {
        sidebar.classList.add('collapsed');
        if (mainContent) mainContent.classList.add('sidebar-collapsed');
    }

    const header = document.querySelector('.mobile-header');
    if (!sidebar || !header) return;
    const headerButtons = header.querySelectorAll('[aria-controls="appSidebar"]');
    const setMobileSidebar = (open) => {
        sidebar.classList.toggle('open', open);
        document.body.classList.toggle('mobile-menu-open', open);
        headerButtons.forEach(b => b.setAttribute('aria-expanded', String(open)));
    };
    header.querySelector('.mobile-menu-toggle').addEventListener('click', () => {
        setMobileSidebar(!sidebar.classList.contains('open'));
    });
    header.querySelector('.mobile-search-toggle')?.addEventListener('click', () => {
        setMobileSidebar(true);
        document.getElementById('globalSearch')?.focus();
    });

    document.addEventListener('click', (e) => {
        if (sidebar.classList.contains('open') && !sidebar.contains(e.target) && !header.contains(e.target)) {
            setMobileSidebar(false);
        }
    });
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && sidebar.classList.contains('open')) {
            setMobileSidebar(false);
            header.querySelector('.mobile-menu-toggle').focus();
        }
    });
}

function filterSystems(query) {
    const cards = document.querySelectorAll('.system-card');
    const normalizedQuery = query.toLowerCase().trim();
    let visibleCount = 0;

    cards.forEach(card => {
        const name = card.querySelector('.system-name')?.textContent.toLowerCase() || '';
        const folder = card.dataset.folder?.toLowerCase() || '';

        if (name.includes(normalizedQuery) || folder.includes(normalizedQuery)) {
            card.style.display = '';
            card.style.animation = 'fadeIn 0.3s ease';
            visibleCount++;
        } else {
            card.style.display = 'none';
        }
    });

    updateEmptyState('.systems-grid', cards);

    const countEl = document.getElementById('visibleSystemsCount');
    if (countEl) {
        countEl.textContent = formatNumber(visibleCount);
    }
}

function filterGames(query) {
    const rows = document.querySelectorAll('.games-table tbody tr, .game-card');
    const normalizedQuery = query.toLowerCase().trim();
    let visibleCount = 0;

    rows.forEach(row => {
        const title = row.querySelector('.game-row-title, .game-title')?.textContent.toLowerCase() || '';
        const system = row.querySelector('.game-row-system')?.textContent.toLowerCase() || '';
        const genre = row.querySelector('.game-row-genre')?.textContent.toLowerCase() || '';
        const developer = row.dataset.developer?.toLowerCase() || '';
        const publisher = row.dataset.publisher?.toLowerCase() || '';

        if (title.includes(normalizedQuery) ||
            system.includes(normalizedQuery) ||
            genre.includes(normalizedQuery) ||
            developer.includes(normalizedQuery) ||
            publisher.includes(normalizedQuery)) {
            row.style.display = '';
            visibleCount++;
        } else {
            row.style.display = 'none';
        }
    });

    updateRowCount(visibleCount);
}

function initializeFilters() {
    const sortSelect = document.getElementById('sortSelect');
    if (sortSelect) {
        sortSelect.addEventListener('change', function() {
            sortItems(this.value);
        });
    }

    const systemFilter = document.getElementById('systemFilter');
    if (systemFilter) {
        systemFilter.addEventListener('change', function() {
            filterBySystem(this.value);
        });
    }

    const metadataFilter = document.getElementById('metadataFilter');
    if (metadataFilter) {
        metadataFilter.addEventListener('change', function() {
            filterByMetadata(this.value);
        });
    }
}

function sortItems(sortBy) {
    const container = document.querySelector('.systems-grid, .games-table tbody');
    if (!container) return;

    const items = Array.from(container.children);

    items.sort((a, b) => {
        let aValue, bValue;

        switch (sortBy) {
            case 'name-asc':
                aValue = getItemName(a).toLowerCase();
                bValue = getItemName(b).toLowerCase();
                return aValue.localeCompare(bValue);
            case 'name-desc':
                aValue = getItemName(a).toLowerCase();
                bValue = getItemName(b).toLowerCase();
                return bValue.localeCompare(aValue);
            case 'count-asc':
                aValue = parseInt(getItemCount(a)) || 0;
                bValue = parseInt(getItemCount(b)) || 0;
                return aValue - bValue;
            case 'count-desc':
                aValue = parseInt(getItemCount(a)) || 0;
                bValue = parseInt(getItemCount(b)) || 0;
                return bValue - aValue;
            case 'year-asc':
                aValue = getItemYear(a) || '9999';
                bValue = getItemYear(b) || '9999';
                return aValue.localeCompare(bValue);
            case 'year-desc':
                aValue = getItemYear(a) || '0000';
                bValue = getItemYear(b) || '0000';
                return bValue.localeCompare(aValue);
            default:
                return 0;
        }
    });

    items.forEach(item => container.appendChild(item));
}

function getItemName(item) {
    return item.querySelector('.system-name, .game-row-title, .game-title')?.textContent || '';
}

function getItemCount(item) {
    const countText = item.querySelector('.system-info')?.textContent || '0';
    return countText.match(/\d+/)?.[0] || '0';
}

function getItemYear(item) {
    return item.querySelector('.game-row-year')?.textContent?.trim() ||
           item.dataset.year || '';
}

function filterBySystem(systemId) {
    const rows = document.querySelectorAll('.games-table tbody tr, .game-card');
    let visibleCount = 0;

    rows.forEach(row => {
        if (!systemId || row.dataset.systemId === systemId) {
            row.style.display = '';
            visibleCount++;
        } else {
            row.style.display = 'none';
        }
    });

    updateRowCount(visibleCount);
}

function filterByMetadata(status) {
    const rows = document.querySelectorAll('.games-table tbody tr, .game-card');
    let visibleCount = 0;

    rows.forEach(row => {
        const hasMetadata = row.dataset.scraped === '1';

        if (!status) {
            row.style.display = '';
            visibleCount++;
        } else if (status === 'complete' && hasMetadata) {
            row.style.display = '';
            visibleCount++;
        } else if (status === 'missing' && !hasMetadata) {
            row.style.display = '';
            visibleCount++;
        } else {
            row.style.display = 'none';
        }
    });

    updateRowCount(visibleCount);
}

function updateRowCount(count) {
    const countElement = document.getElementById('visibleCount');
    if (countElement) {
        const val = count !== undefined ? count :
            document.querySelectorAll('.games-table tbody tr:not([style*="display: none"]), .game-card:not([style*="display: none"])').length;
        countElement.textContent = formatNumber(val);
    }
}

function updateEmptyState(containerSelector, items) {
    const container = document.querySelector(containerSelector);
    if (!container) return;

    const visibleItems = Array.from(items).filter(item => item.style.display !== 'none');

    let emptyState = container.querySelector('.empty-state');

    if (visibleItems.length === 0) {
        if (!emptyState) {
            emptyState = document.createElement('div');
            emptyState.className = 'empty-state';
            emptyState.innerHTML = `
                <div class="empty-state-icon">🔍</div>
                <div class="empty-state-title">${escapeHtml(t('No results found'))}</div>
                <div class="empty-state-text">${escapeHtml(t('Try adjusting your search or filters'))}</div>
            `;
            container.appendChild(emptyState);
        }
        emptyState.style.display = '';
    } else if (emptyState) {
        emptyState.style.display = 'none';
    }
}

function initializeModals() {

    const modal = document.getElementById('screenshotModal');
    if (!modal) return;
    document.body.appendChild(modal);

    modal.addEventListener('click', function(e) {
        if (e.target === modal) {
            closeScreenshotModal();
        }
    });

    modal.querySelectorAll('.modal-close').forEach(btn => {
        btn.addEventListener('click', closeScreenshotModal);
    });
}

function openModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) {
        modal.classList.add('active');
        RetroDBState.currentModal = modal;
        document.body.style.overflow = 'hidden';
    }
}

function closeScreenshotModal() {
    if (RetroDBState.currentModal) {
        RetroDBState.currentModal.classList.remove('active');
        RetroDBState.currentModal = null;
        document.body.style.overflow = '';
        if (window.ModalFocusTrap) ModalFocusTrap.deactivate();
    }
}

function initializeScreenshots() {
    const container = document.getElementById('screenshotsRow');
    if (container) {
        container.addEventListener('click', function(e) {
            if (e.target.closest('.screenshot-delete-btn')) return;
            const thumb = e.target.closest('.screenshot-thumb');
            if (!thumb) return;
            const currentThumbs = Array.from(container.querySelectorAll('.screenshot-thumb'));
            const index = currentThumbs.indexOf(thumb);
            if (index >= 0) {
                RetroDBState.screenshots = currentThumbs.map(thumbEl => thumbEl.querySelector('img')?.src || '');
                openScreenshotModal(index);
            }
        });
        container.addEventListener('keydown', function(e) {
            if ((e.key !== 'Enter' && e.key !== ' ') || !e.target.matches('.screenshot-thumb img')) return;
            e.preventDefault();
            e.target.click();
        });
    }

    RetroDBState.screenshots = thumbSources();

    document.querySelector('.modal-nav.prev')?.addEventListener('click', function(e) {
        e.stopPropagation();
        navigateScreenshots(-1);
    });

    document.querySelector('.modal-nav.next')?.addEventListener('click', function(e) {
        e.stopPropagation();
        navigateScreenshots(1);
    });

}

function thumbSources() {
    return Array.from(document.querySelectorAll('.screenshot-thumb'))
        .map(item => item.querySelector('img')?.src || '');
}

function syncScreenshotModal() {
    RetroDBState.screenshots = thumbSources();
    const last = RetroDBState.screenshots.length - 1;
    RetroDBState.screenshotIndex = Math.max(0, Math.min(RetroDBState.screenshotIndex, last));
    if (RetroDBState.currentModal?.id === 'screenshotModal') {
        if (last < 0) closeScreenshotModal();
        else updateScreenshotDisplay();
    }
}

function openScreenshotModal(index) {
    RetroDBState.screenshotIndex = index;
    updateScreenshotDisplay();
    openModal('screenshotModal');
    const modal = document.getElementById('screenshotModal');
    if (window.ModalFocusTrap && modal) {
        ModalFocusTrap.activate(modal, document.activeElement, {
            onEscape: () => closeScreenshotModal(),
            onArrowLeft: () => navigateScreenshots(-1),
            onArrowRight: () => navigateScreenshots(1),
        });
    }
}

function navigateScreenshots(direction) {
    const newIndex = RetroDBState.screenshotIndex + direction;

    if (newIndex >= 0 && newIndex < RetroDBState.screenshots.length) {
        RetroDBState.screenshotIndex = newIndex;
        updateScreenshotDisplay();
    }
}

function updateScreenshotDisplay() {
    const modalImg = document.getElementById('modalImage');
    const counter = document.getElementById('modalCounter');

    if (modalImg && RetroDBState.screenshots[RetroDBState.screenshotIndex]) {
        modalImg.src = RetroDBState.screenshots[RetroDBState.screenshotIndex];
    }

    if (counter) {
        counter.textContent = `${RetroDBState.screenshotIndex + 1} / ${RetroDBState.screenshots.length}`;
    }

    const prevBtn = document.querySelector('.modal-nav.prev');
    const nextBtn = document.querySelector('.modal-nav.next');

    if (prevBtn) {
        prevBtn.disabled = RetroDBState.screenshotIndex === 0;
        prevBtn.style.opacity = RetroDBState.screenshotIndex === 0 ? '0.3' : '1';
    }

    if (nextBtn) {
        nextBtn.disabled = RetroDBState.screenshotIndex === RetroDBState.screenshots.length - 1;
        nextBtn.style.opacity = RetroDBState.screenshotIndex === RetroDBState.screenshots.length - 1 ? '0.3' : '1';
    }
}

function initializeAnimations() {
    if (_animationObserver) {
        _animationObserver.disconnect();
        _animationObserver = null;
    }

    const observerOptions = {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    };

    _animationObserver = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('animate-in');
                _animationObserver.unobserve(entry.target);
            }
        });
    }, observerOptions);

    document.querySelectorAll('.animate-on-scroll').forEach(el => {
        _animationObserver.observe(el);
    });

    const cards = document.querySelectorAll('.system-card, .stat-card');
    cards.forEach((card, index) => {
        card.style.animationDelay = `${index * 0.05}s`;
        card.classList.add('animate-fade-up');
    });
}

function initializeTooltips() {
    document.querySelectorAll('[data-tooltip]').forEach(el => {
        el.addEventListener('mouseenter', showTooltip);
        el.addEventListener('mouseleave', hideTooltip);
    });
}

function showTooltip(e) {
    const text = e.target.dataset.tooltip;
    if (!text) return;

    if (e.target._tooltip) {
        e.target._tooltip.remove();
        delete e.target._tooltip;
    }

    const tooltip = document.createElement('div');
    tooltip.className = 'tooltip';
    tooltip.textContent = text;
    document.body.appendChild(tooltip);

    const rect = e.target.getBoundingClientRect();
    tooltip.style.top = `${rect.top - tooltip.offsetHeight - 8}px`;
    tooltip.style.left = `${rect.left + (rect.width - tooltip.offsetWidth) / 2}px`;

    requestAnimationFrame(() => tooltip.classList.add('active'));

    e.target._tooltip = tooltip;
}

function hideTooltip(e) {
    if (e.target._tooltip) {
        e.target._tooltip.remove();
        delete e.target._tooltip;
    }
}

function initializeConfirmDialogs() {
    document.querySelectorAll('[data-confirm]').forEach(el => {
        el.addEventListener('click', function(e) {
            if (this._confirmed) {
                delete this._confirmed;
                return;
            }
            e.preventDefault();
            const target = this;
            showConfirm(t('⚠️ Confirm'), this.dataset.confirm, () => {
                target._confirmed = true;
                target.click();
            });
        });
    });
}

async function scanLibrary(btnArg) {
    const btn = btnArg instanceof Element ? btnArg : document.getElementById('scanLibraryBtn');
    if (!btn) return;

    const originalText = btn.innerHTML;

    btn.innerHTML = `<span class="loading-spinner"></span> ${escapeHtml(t('Scanning...'))}`;
    btn.disabled = true;

    try {
        const response = await fetch('/api/scan', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: '{}',
        });
        let data = null;
        try { data = await response.json(); } catch (_) { /* non-JSON body */ }

        if (response.ok && data && data.success) {
            const failed = Array.isArray(data.failed_folders) ? data.failed_folders : [];
            if (failed.length) {
                showNotification(tn('Library scan found {n} new game, but could not finish: {folders}. See the log for why.',
                    'Library scan found {n} new games, but could not finish: {folders}. See the log for why.',
                    data.new_games || 0, {folders: failed.map(f => f.folder).join(', ')}), 'warning', 10000);
                setTimeout(() => location.reload(), 10000);
            } else {
                showNotification(tn('Library scan complete! Found {n} new game.', 'Library scan complete! Found {n} new games.', data.new_games || 0), 'success');
                setTimeout(() => location.reload(), 1500);
            }
        } else {
            const msg = (data && data.error) || t('Scan failed (HTTP {status})', {status: response.status});
            showNotification(msg, 'error');
        }
    } catch (error) {
        showNotification(t('Error scanning library: {error}', {error: error.message}), 'error');
    } finally {
        btn.innerHTML = originalText;
        btn.disabled = false;
    }
}

async function restartServer() {
    showConfirm(
        t('🔄 Restart Server'),
        t('Are you sure you want to restart the server?'),
        async function() {
            showNotification(t('Restarting server...'), 'info');

            try {
                await API.post('/api/restart');
            } catch (error) {
                if (error.status) {
                    showNotification(t('Restart refused: {error}', {error: error.message}), 'error');
                    return;
                }
            }
            setTimeout(() => {
                checkServerStatus();
            }, 3000);
        }
    );
}

async function shutdownServer() {
    showConfirm(
        t('🛑 Shut Down Server'),
        t('Are you sure you want to shut down the server? You will need to start it again manually.'),
        async function() {
            showNotification(t('Shutting down server...'), 'info');

            try {
                await API.post('/api/shutdown');
            } catch (error) {
                if (error.status) {
                    showNotification(t('Shut down refused: {error}', {error: error.message}), 'error');
                    return;
                }
            }

            showNotification(t('Server stopped. You can close this tab.'), 'success');
        },
        {danger: true}
    );
}

async function checkServerStatus() {
    const maxAttempts = 10;
    let attempts = 0;

    const checkStatus = async () => {
        try {
            await API.get('/api/status');
            showNotification(t('Server restarted successfully!'), 'success');
            setTimeout(() => location.reload(), 1000);
            return true;
        } catch (error) {
        }

        attempts++;
        if (attempts < maxAttempts) {
            setTimeout(checkStatus, 1000);
        } else {
            showNotification(t('Could not reconnect to server. Please refresh manually.'), 'error');
        }
    };

    checkStatus();
}

async function cleanMissingRoms() {
    showConfirm(
        t('🧹 Clean Missing ROMs'),
        t('This will remove database entries for ROM files that no longer exist on disk. This cannot be undone. Continue?'),
        async function() {
            const btn = document.getElementById('cleanMissingBtn');
            const resultDiv = document.getElementById('cleanMissingResult');

            if (btn) {
                btn.disabled = true;
                btn.innerHTML = `<span class="btn-icon">⏳</span> ${escapeHtml(t('Scanning...'))}`;
            }

            try {
                const data = await API.post('/api/clean-missing-roms');

                if (data.success) {
                    showNotification(tn('Removed {n} game with a missing ROM', 'Removed {n} games with missing ROMs', data.removed), 'success');

                    if (resultDiv) {
                        if (data.removed > 0) {
                            let html = `<div class="glass-panel" style="padding: var(--spacing-md); background: color-mix(in srgb, var(--neon-red) 10%, transparent);">`;
                            html += `<strong style="color: var(--neon-red-text);">${escapeHtml(tn('Removed {n} game:', 'Removed {n} games:', data.removed))}</strong>`;
                            html += `<ul style="margin-top: var(--spacing-sm); font-size: 0.9rem;">`;
                            for (const game of data.removed_games) {
                                html += `<li>${escapeHtml(game.title)}</li>`;
                            }
                            if (data.removed > data.removed_games.length) {
                                html += `<li>${escapeHtml(t('... and {n} more', {n: formatNumber(data.removed - data.removed_games.length)}))}</li>`;
                            }
                            html += `</ul></div>`;
                            resultDiv.innerHTML = html;
                        } else {
                            resultDiv.innerHTML = `<div class="glass-panel" style="padding: var(--spacing-md); background: color-mix(in srgb, var(--primary-cyan) 10%, transparent);">
                                <strong style="color: var(--primary-cyan);">✓ ${escapeHtml(t('All ROMs accounted for!'))}</strong>
                                <p style="margin-top: var(--spacing-xs);">${escapeHtml(t('No missing ROM files found.'))}</p>
                            </div>`;
                        }
                        resultDiv.style.display = 'block';
                    }
                } else {
                    showNotification(data.error || t('Failed to clean missing ROMs'), 'error');
                }
            } catch (error) {
                console.error('Error cleaning missing ROMs:', error);
                showNotification(error.status ? error.message : t('Failed to clean missing ROMs'), 'error');
            } finally {
                if (btn) {
                    btn.disabled = false;
                    btn.innerHTML = `<span class="btn-icon">🧹</span> ${escapeHtml(t('Clean Missing ROMs'))}`;
                }
            }
        },
        {danger: true}
    );
}

async function clearClzImports() {
    showConfirm(
        t('📋 Clear CLZ Imports'),
        t('This will remove ALL games imported via CLZ Games Import from the database. This cannot be undone. Continue?'),
        async function() {
            const btn = document.getElementById('clearClzBtn');
            const resultDiv = document.getElementById('clearClzResult');

            if (btn) {
                btn.disabled = true;
                btn.innerHTML = `<span class="btn-icon">⏳</span> ${escapeHtml(t('Removing...'))}`;
            }

            try {
                const data = await API.post('/api/clear-clz-imports');

                if (data.success) {
                    showNotification(tn('Removed {n} CLZ Import game', 'Removed {n} CLZ Import games', data.removed), 'success');

                    if (resultDiv) {
                        if (data.removed > 0) {
                            let html = `<div class="glass-panel" style="padding: var(--spacing-md); background: color-mix(in srgb, var(--neon-red) 10%, transparent);">`;
                            html += `<strong style="color: var(--neon-red-text);">${escapeHtml(tn('Removed {n} CLZ Import game:', 'Removed {n} CLZ Import games:', data.removed))}</strong>`;
                            html += `<ul style="margin-top: var(--spacing-sm); font-size: 0.9rem;">`;
                            for (const game of data.removed_games) {
                                html += `<li>${escapeHtml(game.title)}</li>`;
                            }
                            if (data.removed > data.removed_games.length) {
                                html += `<li>${escapeHtml(t('... and {n} more', {n: formatNumber(data.removed - data.removed_games.length)}))}</li>`;
                            }
                            html += `</ul></div>`;
                            resultDiv.innerHTML = html;
                        } else {
                            resultDiv.innerHTML = `<div class="glass-panel" style="padding: var(--spacing-md); background: color-mix(in srgb, var(--primary-cyan) 10%, transparent);">
                                <strong style="color: var(--primary-cyan);">✓ ${escapeHtml(t('No CLZ Import games found'))}</strong>
                            </div>`;
                        }
                        resultDiv.style.display = 'block';
                    }
                } else {
                    showNotification(data.error || t('Failed to clear CLZ imports'), 'error');
                }
            } catch (error) {
                console.error('Error clearing CLZ imports:', error);
                showNotification(error.status ? error.message : t('Failed to clear CLZ imports'), 'error');
            } finally {
                if (btn) {
                    btn.disabled = false;
                    btn.innerHTML = `<span class="btn-icon">📋</span> ${escapeHtml(t('Clear CLZ Imports'))}`;
                }
            }
        },
        {danger: true}
    );
}

function resetFindGamesButton() {
    const btn = document.getElementById('refreshRABtn');
    if (!btn || btn.dataset.onClick !== 'refreshRetroAchievements') return;
    btn.disabled = false;
    btn.innerHTML = `<span class="btn-icon">🔍</span> ${escapeHtml(t('Find Games with Achievements'))}`;
}

document.addEventListener('retrodb:job-status', (e) => {
    const {type, data} = e.detail || {};
    if (type !== 'ra-refresh' || !data) return;
    const btn = document.getElementById('refreshRABtn');
    if (!btn || btn.dataset.onClick !== 'refreshRetroAchievements') return;
    if (data.running && !data.completed) {
        btn.disabled = true;
        btn.innerHTML = `<span class="btn-icon">⏳</span> ${escapeHtml(t('Running...'))}`;
    } else if (btn.disabled) {
        resetFindGamesButton();
    }
});

function showRaRefreshStarted(initialData) {
    if (typeof UnifiedToastController === 'undefined' || !UnifiedToastController.startJobCard) return;
    const data = Object.assign({
        running: true,
        completed: false,
        current_system: t('Starting...'),
        current_game: t('Initializing...'),
        total: 0,
        current: 0,
        processed: 0,
        success: 0,
        failed: 0,
        percent: 0,
        paused: false
    }, initialData);
    UnifiedToastController.startJobCard('ra-refresh', data);
}

async function refreshRetroAchievements() {
    showConfirm(
        t('🔍 Find Games with Achievements'),
        t('This will scan all games and update their RetroAchievements status. This may take several minutes for large collections. Continue?'),
        async function() {
            const btn = document.getElementById('refreshRABtn');

            if (btn) {
                btn.disabled = true;
                btn.innerHTML = `<span class="btn-icon">⏳</span> ${escapeHtml(t('Starting...'))}`;
            }

            try {
                const data = await API.post('/api/refresh-retroachievements');

                if (data.success) {
                    if (data.queued) {
                        if (btn) {
                            btn.innerHTML = `<span class="btn-icon">📋</span> ${escapeHtml(t('Queued'))}`;
                        }
                        UnifiedToastController.raJobQueued(data);
                        return;
                    }

                    showRaRefreshStarted();

                    if (btn) {
                        btn.innerHTML = `<span class="btn-icon">⏳</span> ${escapeHtml(t('Running...'))}`;
                    }
                } else {
                    showNotification(data.error || t('Failed to start RetroAchievements refresh'), 'error');
                    resetFindGamesButton();
                }
            } catch (error) {
                console.error('Error starting RetroAchievements refresh:', error);
                showNotification(error.status ? error.message : t('Failed to start RetroAchievements refresh'), 'error');
                resetFindGamesButton();
            }
        }
    );
}

function cancelRARefresh() {
    if (typeof UnifiedToastController !== 'undefined' && UnifiedToastController.cancel) {
        UnifiedToastController.cancel('ra-refresh');
    }
}

async function clearRAData() {
    showConfirm(
        t('🗑️ Clear RetroAchievements Data'),
        t('This will clear ALL RetroAchievements game IDs and progress data from your database. You will need to run "Find Games with Achievements" again afterwards to re-scan your games. Continue?'),
        async function() {
            const btn = document.getElementById('clearAllRABtn');

            if (btn) {
                btn.disabled = true;
                btn.innerHTML = `<span class="btn-icon">⏳</span> ${escapeHtml(t('Clearing...'))}`;
            }

            try {
                const data = await API.post('/api/clear-ra-data');

                if (data.success) {
                    showNotification(tn('Cleared RA data for {n} game', 'Cleared RA data for {n} games', data.cleared), 'success');
                    setTimeout(() => { window.location.href = '/achievements'; }, 1500);
                    return;
                }
                showNotification(data.error || t('Failed to clear RA data'), 'error');
            } catch (error) {
                console.error('Error clearing RA data:', error);
                showNotification(error.status ? error.message : t('Failed to clear RA data'), 'error');
            }
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = `<span class="btn-icon">🗑️</span> ${escapeHtml(t('Clear RA Data for All Systems'))}`;
            }
        },
        {danger: true}
    );
}

const styleSheet = document.createElement('style');
styleSheet.textContent = `
    @keyframes fadeIn {
        from { opacity: 0; }
        to { opacity: 1; }
    }

    @keyframes fadeUp {
        from {
            opacity: 0;
            transform: translateY(20px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }

    .animate-fade-up {
        animation: fadeUp 0.5s ease forwards;
        opacity: 0;
    }

    .animate-in {
        animation: fadeUp 0.5s ease forwards;
    }

    .tooltip {
        position: fixed;
        background: var(--bg-lighter, #212b38);
        color: var(--text-primary, #e8eaed);
        padding: 8px 12px;
        border-radius: 6px;
        font-size: 0.85rem;
        z-index: 10001;
        opacity: 0;
        transform: translateY(4px);
        transition: all 0.2s ease;
        pointer-events: none;
        border: 1px solid var(--card-border, #2a3542);
        box-shadow: 0 8px 16px rgba(0, 0, 0, 0.5);
    }

    .tooltip.active {
        opacity: 1;
        transform: translateY(0);
    }
`;
document.head.appendChild(styleSheet);

const KeyboardShortcuts = {
    enabled: true,
    pendingKey: null,
    pendingTimeout: null,

    CHAR_KEYS_STORAGE: 'oneKeyShortcuts',
    charKeysOn() {
        return Storage.get(this.CHAR_KEYS_STORAGE, true) !== false;
    },
    setCharKeys(on) {
        Storage.set(this.CHAR_KEYS_STORAGE, !!on);
        document.querySelectorAll('.one-key-shortcuts-toggle').forEach(box => { box.checked = !!on; });
        this.clearPending();
    },

    shortcuts: {
        'g d': { action: () => window.location.href = '/dashboard', description: t('Go to Dashboard'), category: t('Navigation') },
        'g s': { action: () => window.location.href = '/systems', description: t('Go to Systems'), category: t('Navigation') },
        'g l': { action: () => window.location.href = '/games', description: t('Go to Library'), category: t('Navigation') },
        'g a': { action: () => window.location.href = '/analytics', description: t('Go to Analytics'), category: t('Navigation') },
        'g t': { action: () => window.location.href = '/settings', description: t('Go to Settings'), category: t('Navigation') },
        'g h': { action: () => window.location.href = '/help', description: t('Go to Help'), category: t('Navigation') },
        'g c': { action: () => window.location.href = '/changelog', description: t('Go to Changelog'), category: t('Navigation') },

        '/': { action: () => focusSearch(), description: t('Focus search box'), category: t('Actions') },
        '?': { action: () => showShortcutsModal(), description: t('Show keyboard shortcuts'), category: t('Actions') },
        'Escape': { action: () => closeAnyModal(), description: t('Close modal / cancel'), category: t('Actions') },
    },

    gameShortcuts: {
        'e': { action: () => { if (typeof openEditModal === 'function') openEditModal(); }, description: t('Edit game'), category: t('Game Page') },
        's': { action: () => { if (typeof openScrapeModal === 'function') openScrapeModal(); }, description: t('Scrape game'), category: t('Game Page') },
        'ArrowLeft': { action: () => goToNeighborGame('prev'), skipIf: arrowKeyInUse, description: t('Previous game'), category: t('Game Page') },
        'ArrowRight': { action: () => goToNeighborGame('next'), skipIf: arrowKeyInUse, description: t('Next game'), category: t('Game Page') },
    },

    init() {
        document.addEventListener('keydown', (e) => this.handleKeydown(e));
        const on = this.charKeysOn();
        document.querySelectorAll('.one-key-shortcuts-toggle').forEach(box => { box.checked = on; });
    },

    handleKeydown(e) {
        if (this.isTyping(e)) return;

        if (!this.enabled) return;

        const key = e.key;

        if (key === 'Escape') {
            closeAnyModal();
            return;
        }

        if (window.ModalFocusTrap && ModalFocusTrap._stack.length) {
            this.clearPending();
            return;
        }

        if (e.ctrlKey || e.metaKey || e.altKey) return;

        if (key.length === 1 && !this.charKeysOn()) return;

        if (this.pendingKey) {
            const combo = `${this.pendingKey} ${key}`;
            if (this.shortcuts[combo]) {
                e.preventDefault();
                this.shortcuts[combo].action();
            }
            this.clearPending();
            return;
        }

        if (key === 'g') {
            e.preventDefault();
            this.pendingKey = 'g';
            this.showPendingIndicator('g + ...');
            this.pendingTimeout = setTimeout(() => this.clearPending(), 1500);
            return;
        }

        if (this.shortcuts[key]) {
            e.preventDefault();
            this.shortcuts[key].action();
            return;
        }

        if (window.location.pathname.includes('/game/')) {
            const shortcut = this.gameShortcuts[key];
            if (shortcut && !shortcut.skipIf?.(e)) {
                e.preventDefault();
                shortcut.action();
                return;
            }
        }
    },

    isTyping(e) {
        const target = e.target;
        const tagName = target.tagName.toLowerCase();
        return tagName === 'input' || tagName === 'textarea' || tagName === 'select' || target.isContentEditable;
    },

    clearPending() {
        this.pendingKey = null;
        if (this.pendingTimeout) {
            clearTimeout(this.pendingTimeout);
            this.pendingTimeout = null;
        }
        this.hidePendingIndicator();
    },

    showPendingIndicator(text) {
        let indicator = document.getElementById('shortcut-pending');
        if (!indicator) {
            indicator = document.createElement('div');
            indicator.id = 'shortcut-pending';
            indicator.style.cssText = `
                position: fixed;
                bottom: max(20px, var(--toast-room, 0px));
                left: 50%;
                transform: translateX(-50%);
                background: var(--card-bg, #141a23);
                border: 1px solid var(--primary-cyan);
                border-radius: 8px;
                padding: 8px 16px;
                color: var(--primary-cyan);
                font-family: var(--font-mono, monospace);
                font-size: 14px;
                z-index: 10001;
                box-shadow: 0 0 20px color-mix(in srgb, var(--primary-cyan) 30%, transparent);
            `;
            document.body.appendChild(indicator);
        }
        indicator.textContent = text;
        indicator.style.display = 'block';
    },

    hidePendingIndicator() {
        const indicator = document.getElementById('shortcut-pending');
        if (indicator) indicator.style.display = 'none';
    }
};

function arrowKeyInUse(e) {
    return e.defaultPrevented || e.shiftKey
        || ModalFocusTrap._stack.length > 0
        || !!e.target.closest('video, audio');
}

function goToNeighborGame(direction) {
    const link = document.querySelector(`#gameNav [data-nav="${direction}"]`);
    if (link && !link.hidden) link.click();
}

function focusSearch() {
    const searchIds = ['gameSearch', 'systemSearch', 'searchInput'];
    for (const id of searchIds) {
        const input = document.getElementById(id);
        if (input) {
            input.focus();
            input.select();
            return;
        }
    }
    const searchInput = document.querySelector('.search-input, input[type="search"]:not(#globalSearch)')
        || document.getElementById('globalSearch');
    if (searchInput) {
        searchInput.focus();
        searchInput.select();
    }
}

function closeAnyModal() {
    if (window.ModalFocusTrap && ModalFocusTrap._stack.length) return;
    if (RetroDBState.currentModal) {
        closeScreenshotModal();
    }
}

const _SHORTCUT_KEY_LABELS = {
    'Escape': 'Esc',
    'ArrowLeft': '←',
    'ArrowRight': '→',
    'ArrowUp': '↑',
    'ArrowDown': '↓',
};

function _renderShortcutKeys(combo) {
    return combo.split(' ').map(k => {
        const label = _SHORTCUT_KEY_LABELS[k] || k;
        return `<kbd>${escapeHtml(label)}</kbd>`;
    }).join(' ');
}

function _buildShortcutsBody() {
    const buckets = new Map();
    const addEntry = (combo, meta) => {
        const cat = meta.category || t('Other');
        if (!buckets.has(cat)) buckets.set(cat, []);
        buckets.get(cat).push({ combo, description: meta.description });
    };
    Object.entries(KeyboardShortcuts.shortcuts).forEach(([k, v]) => addEntry(k, v));
    Object.entries(KeyboardShortcuts.gameShortcuts).forEach(([k, v]) => addEntry(k, v));

    const sections = [];
    for (const [category, entries] of buckets) {
        const rows = entries.map(e =>
            `<div class="shortcut-row">${_renderShortcutKeys(e.combo)} <span>${escapeHtml(e.description)}</span></div>`
        ).join('');
        sections.push(
            `<div style="margin-bottom: 1.5rem;">
                <h4 style="color: var(--primary-cyan); margin-bottom: 0.75rem; font-size: 0.9rem;">${escapeHtml(category.toUpperCase())}</h4>
                <div class="shortcut-list">${rows}</div>
            </div>`
        );
    }
    const on = KeyboardShortcuts.charKeysOn() ? ' checked' : '';
    const toggle = `<label class="shortcut-toggle"><input type="checkbox" class="one-key-shortcuts-toggle"${on}
        data-on-change="KeyboardShortcuts.setCharKeys" data-args='["$this.checked"]'>
        ${escapeHtml(t('Use one-key shortcuts (letters and symbols such as / and ?)'))}</label>`;
    return toggle + sections.join('');
}

function showShortcutsModal() {
    let modal = document.getElementById('shortcuts-modal');
    if (modal && modal.classList.contains('active')) return;
    const body = _buildShortcutsBody();
    if (!modal) {
        modal = document.createElement('div');
        modal.id = 'shortcuts-modal';
        modal.className = 'custom-modal';
        modal.innerHTML = `
            <div class="custom-modal-content" style="max-width: 600px;" role="dialog" aria-modal="true" aria-labelledby="shortcutsModalTitle">
                <div class="custom-modal-header">
                    <h3 id="shortcutsModalTitle">⌨️ ${escapeHtml(t('Keyboard Shortcuts'))}</h3>
                    <button class="custom-modal-close" data-on-click="closeShortcutsModal" aria-label="${escapeHtml(t('Close keyboard shortcuts'))}">×</button>
                </div>
                <div class="custom-modal-body" id="shortcutsModalBody">${body}</div>
            </div>
        `;
        modal.onclick = (e) => { if (e.target === modal) closeShortcutsModal(); };
        document.body.appendChild(modal);

        const style = document.createElement('style');
        style.textContent = `
            .shortcut-list { display: flex; flex-direction: column; gap: 8px; }
            .shortcut-row { display: flex; align-items: center; gap: 8px; }
            .shortcut-row kbd {
                display: inline-block;
                min-width: 24px;
                padding: 4px 8px;
                background: var(--bg-lighter, #212b38);
                border: 1px solid var(--card-border, #2a3542);
                border-radius: 4px;
                font-family: var(--font-mono, monospace);
                font-size: 0.85rem;
                color: var(--primary-cyan);
                text-align: center;
            }
            .shortcut-row span { color: var(--text-secondary, #9aa0a6); margin-left: 8px; }
            .shortcut-toggle { display: flex; align-items: center; gap: 8px; margin-bottom: 1.5rem; }
        `;
        document.head.appendChild(style);
    } else {
        document.getElementById('shortcutsModalBody').innerHTML = body;
    }
    modal.classList.add('active');
    if (window.ModalFocusTrap) {
        ModalFocusTrap.activate(modal.querySelector('.custom-modal-content'),
                                document.activeElement,
                                { onEscape: closeShortcutsModal });
    }
}

function closeShortcutsModal() {
    const modal = document.getElementById('shortcuts-modal');
    if (!modal || !modal.classList.contains('active')) return;
    modal.classList.remove('active');
    if (window.ModalFocusTrap) ModalFocusTrap.deactivate();
}

document.addEventListener('DOMContentLoaded', () => KeyboardShortcuts.init());

function trackGameView(gameId) {
    if (!gameId) return;
    API.post(`/api/game/${gameId}/track-view`)
        .catch(e => console.warn('View tracking failed:', e));
}

document.addEventListener('DOMContentLoaded', () => {
    const match = window.location.pathname.match(/\/game\/(\d+)/);
    if (match) {
        trackGameView(match[1]);
    }
});

function updateCompletionStatus(gameId, status) {
    API.post(`/api/game/${gameId}/completion`, { status: status })
        .then(data => {
            if (data.success) {
                showNotification(t('Completion status updated'), 'success');
            } else {
            showNotification(t('Failed to update status: {error}', {error: data.error}), 'error');
        }
    })
    .catch(e => showNotification(e.data
        ? t('Failed to update status: {error}', {error: e.message})
        : t('Error updating status'), 'error'));
}

RetroDB.scanLibrary = scanLibrary;
RetroDB.restartServer = restartServer;
RetroDB.shutdownServer = shutdownServer;
RetroDB.cleanMissingRoms = cleanMissingRoms;
RetroDB.clearClzImports = clearClzImports;
RetroDB.refreshRetroAchievements = refreshRetroAchievements;
RetroDB.showRaRefreshStarted = showRaRefreshStarted;
RetroDB.cancelRARefresh = cancelRARefresh;
RetroDB.clearRAData = clearRAData;
RetroDB.openModal = openModal;
RetroDB.closeScreenshotModal = closeScreenshotModal;
RetroDB.filterSystems = filterSystems;
RetroDB.filterGames = filterGames;
RetroDB.sortItems = sortItems;
RetroDB.KeyboardShortcuts = KeyboardShortcuts;
RetroDB.updateCompletionStatus = updateCompletionStatus;
RetroDB.trackGameView = trackGameView;
RetroDB.showShortcutsModal = showShortcutsModal;
RetroDB.closeShortcutsModal = closeShortcutsModal;

window.scanLibrary = scanLibrary;
window.restartServer = restartServer;
window.shutdownServer = shutdownServer;
window.cleanMissingRoms = cleanMissingRoms;
window.clearClzImports = clearClzImports;
window.refreshRetroAchievements = refreshRetroAchievements;
window.cancelRARefresh = cancelRARefresh;
window.clearRAData = clearRAData;
window.openModal = openModal;
window.closeScreenshotModal = closeScreenshotModal;
window.syncScreenshotModal = syncScreenshotModal;
window.filterSystems = filterSystems;
if (typeof window.filterGames !== 'function') window.filterGames = filterGames;
window.sortItems = sortItems;
window.KeyboardShortcuts = KeyboardShortcuts;
window.updateCompletionStatus = updateCompletionStatus;
window.trackGameView = trackGameView;
window.showShortcutsModal = showShortcutsModal;
window.closeShortcutsModal = closeShortcutsModal;

window.addEventListener('pagehide', function(e) {
    if (e.persisted) return;
    if (_animationObserver) { _animationObserver.disconnect(); _animationObserver = null; }
    if (_backToTopScrollHandler) { window.removeEventListener('scroll', _backToTopScrollHandler); _backToTopScrollHandler = null; }
    if (window.BackToTopController && BackToTopController.destroy) BackToTopController.destroy();
});

function _syncAriaCurrent(container) {
    const items = container.querySelectorAll('a, button');
    items.forEach(item => {
        if (item.classList.contains('active')) {
            item.setAttribute('aria-current', 'page');
        } else if (item.hasAttribute('aria-current')) {
            item.removeAttribute('aria-current');
        }
    });
}

const _ariaCurrentObservers = [];

function _setupTabbarAriaCurrent() {
    _ariaCurrentObservers.forEach(o => o.disconnect());
    _ariaCurrentObservers.length = 0;

    document.querySelectorAll('[data-tabbar]').forEach(bar => {
        _syncAriaCurrent(bar);
        const obs = new MutationObserver(mutations => {
            for (const m of mutations) {
                if (m.attributeName === 'class') {
                    _syncAriaCurrent(bar);
                    return;
                }
            }
        });
        obs.observe(bar, {
            subtree: true,
            attributes: true,
            attributeFilter: ['class'],
        });
        _ariaCurrentObservers.push(obs);
    });
}

document.addEventListener('DOMContentLoaded', _setupTabbarAriaCurrent);

window.addEventListener('pagehide', function(e) {
    if (e.persisted) return;
    _ariaCurrentObservers.forEach(o => o.disconnect());
    _ariaCurrentObservers.length = 0;
});

function _setupAutoFocusTraps() {
    if (!window.ModalFocusTrap) return;
    document.querySelectorAll('[data-focus-trap]').forEach(modalEl => {
        const onEscapeFn = modalEl.getAttribute('data-focus-trap-onescape');
        let onEscape = null;
        if (onEscapeFn && _isKnownAction(onEscapeFn) && typeof window[onEscapeFn] === 'function') {
            onEscape = window[onEscapeFn];
        } else if (onEscapeFn) {
            console.error(`data-focus-trap-onescape on #${modalEl.id}: no function "${onEscapeFn}"`);
        }
        const contentSelector = modalEl.getAttribute('data-focus-trap-content') || null;
        ModalFocusTrap.autoAttach(modalEl, {
            onEscape: onEscape,
            contentSelector: contentSelector,
        });
    });
}

document.addEventListener('DOMContentLoaded', _setupAutoFocusTraps);

const UpscaleStatus = {
    BUSY_MS: 10000,
    IDLE_MS: 60000,

    init() {
        this.note = document.getElementById('upscaleStatus');
        if (!this.note) return;
        this.gameNote = document.getElementById('upscaleGameNote');
        this.schedule(Number(this.note.dataset.pending) > 0);
    },

    schedule(busy) {
        setTimeout(() => this.poll(), busy ? this.BUSY_MS : this.IDLE_MS);
    },

    async poll() {
        if (document.hidden) {
            document.addEventListener('visibilitychange', () => this.poll(), { once: true });
            return;
        }
        const gameId = this.gameNote ? this.gameNote.dataset.gameId : '';
        let data;
        try {
            data = await API.get('/api/upscale-queue/status' + (gameId ? `?game_id=${gameId}` : ''));
        } catch (e) {
            this.schedule(false);
            return;
        }
        this.note.hidden = !data.pending;
        document.getElementById('upscaleStatusCount').textContent = formatNumber(data.pending);
        if (this.gameNote && !data.game_pending) {
            this.gameNote.remove();
            this.gameNote = null;
            this.refreshImages();
        }
        this.schedule(data.pending > 0);
    },

    refreshImages() {
        const stamp = Date.now();
        const bust = url => url.replace(/(\/static\/images\/[^\s?,]+)(\?[^\s,]*)?/g, `$1?r=${stamp}`);
        document.querySelectorAll('img').forEach(img => {
            if (img.srcset) img.srcset = bust(img.srcset);
            if (img.getAttribute('src')) img.src = bust(img.getAttribute('src'));
        });
        document.querySelectorAll('[data-zoom-url]').forEach(el => {
            el.dataset.zoomUrl = bust(el.dataset.zoomUrl);
        });
    },
};
document.addEventListener('DOMContentLoaded', () => UpscaleStatus.init());

})();

(function(){
/**
 * Global search (PASS-53-1) — the sidebar search box on every page.
 *
 * Typing two or more characters lists matching systems (name or folder,
 * matched in the browser against /api/systems, fetched once) and up to
 * GAME_LIMIT games from /api/games?search=. The list is an ARIA combobox:
 * Up/Down move, Enter opens, Escape closes. "See all results" opens the
 * Library with the same search (all-games-controller.js reads ?q=).
 */
(function () {
    'use strict';

    const MIN_CHARS = 2;
    const GAME_LIMIT = 8;
    const SYSTEM_LIMIT = 4;
    const DEBOUNCE_MS = 300;  // design standards §10

    let input, list, status;
    let systemsPromise = null;
    let pending = null;      // AbortController of the in-flight game query
    let timer = null;
    let activeIndex = -1;

    function loadSystems() {
        if (!systemsPromise) {
            systemsPromise = API.get('/api/systems')
                .then(r => (r && r.systems) || [])
                .catch(() => { systemsPromise = null; return []; });
        }
        return systemsPromise;
    }

    function matchSystems(systems, q) {
        const needle = q.toLowerCase();
        return systems.filter(s =>
            (s.name || '').toLowerCase().includes(needle) ||
            (s.folder || '').toLowerCase().includes(needle)
        ).slice(0, SYSTEM_LIMIT);
    }

    function options() {
        return Array.from(list.querySelectorAll('[role="option"]'));
    }

    function setActive(index) {
        const opts = options();
        opts.forEach(o => o.setAttribute('aria-selected', 'false'));
        activeIndex = opts.length ? (index + opts.length) % opts.length : -1;
        if (activeIndex >= 0) {
            const opt = opts[activeIndex];
            opt.setAttribute('aria-selected', 'true');
            input.setAttribute('aria-activedescendant', opt.id);
            opt.scrollIntoView({ block: 'nearest' });
        } else {
            input.removeAttribute('aria-activedescendant');
        }
    }

    function open() {
        list.hidden = false;
        input.setAttribute('aria-expanded', 'true');
    }

    function close() {
        list.hidden = true;
        input.setAttribute('aria-expanded', 'false');
        input.removeAttribute('aria-activedescendant');
        activeIndex = -1;
    }

    function libraryUrl(q) {
        return '/games?q=' + encodeURIComponent(q);
    }

    function optionHtml(id, href, label, meta, thumb) {
        return `<a role="option" id="${id}" aria-selected="false" class="global-search-option" href="${escapeHtml(href)}">`
            + (thumb !== undefined ? `<span class="global-search-thumb">${thumb}</span>` : '')
            + `<span class="global-search-text"><span class="global-search-label">${escapeHtml(label)}</span>`
            + (meta ? `<span class="global-search-meta">${escapeHtml(meta)}</span>` : '')
            + '</span></a>';
    }

    function render(q, systems, games, total) {
        let html = '';
        let n = 0;
        if (systems.length) {
            html += `<div class="global-search-group" role="presentation">${escapeHtml(t('Systems'))}</div>`;
            for (const s of systems) {
                html += optionHtml(`gs-opt-${n++}`, `/system/${s.id}`, s.name, '');
            }
        }
        if (games.length) {
            html += `<div class="global-search-group" role="presentation">${escapeHtml(t('Games'))}</div>`;
            for (const g of games) {
                const img = g.boxart
                    ? `<img src="/static/images/boxart/${encodeURIComponent(g.boxart)}" alt="" loading="lazy" data-on-error="hide">`
                    : '';
                html += optionHtml(`gs-opt-${n++}`, `/game/${g.id}`, g.title, g.system_name, img);
            }
            html += optionHtml(`gs-opt-${n++}`, libraryUrl(q),
                tn('See {n} result', 'See all {n} results', total), '');
        }
        if (!n) {
            html = `<div class="global-search-empty" role="presentation">${escapeHtml(t('No games or systems match'))}</div>`;
        }
        list.innerHTML = html;
        status.textContent = n
            ? tn('{n} result', '{n} results', total + systems.length)
            : t('No games or systems match');
        activeIndex = -1;
        open();
    }

    async function search(q) {
        if (pending) pending.abort();
        pending = new AbortController();
        const signal = pending.signal;
        try {
            const [systems, data] = await Promise.all([
                loadSystems(),
                API.get(`/api/games?search=${encodeURIComponent(q)}&per_page=${GAME_LIMIT}`, { signal }),
            ]);
            if (signal.aborted || input.value.trim() !== q) return;
            render(q, matchSystems(systems, q), (data && data.games) || [], (data && data.total) || 0);
        } catch (err) {
            if (signal.aborted) return;
            list.innerHTML = `<div class="global-search-empty" role="presentation">${escapeHtml(t('Search failed. Try again.'))}</div>`;
            status.textContent = t('Search failed. Try again.');
            open();
        }
    }

    function onInput() {
        clearTimeout(timer);
        const q = input.value.trim();
        if (q.length < MIN_CHARS) {
            if (pending) pending.abort();
            close();
            list.innerHTML = '';  // no old results for ArrowDown to reopen
            return;
        }
        timer = setTimeout(() => search(q), DEBOUNCE_MS);
    }

    function onKeydown(e) {
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            if (list.hidden) {
                if (list.innerHTML) open();
                return;
            }
            e.preventDefault();
            setActive(activeIndex + (e.key === 'ArrowDown' ? 1 : -1));
        } else if (e.key === 'Enter') {
            const q = input.value.trim();
            const opt = activeIndex >= 0 ? options()[activeIndex] : null;
            if (opt) {
                e.preventDefault();
                window.location.href = opt.getAttribute('href');
            } else if (q.length >= MIN_CHARS) {
                e.preventDefault();
                window.location.href = libraryUrl(q);
            }
        } else if (e.key === 'Escape') {
            if (!list.hidden) {
                e.stopPropagation();
                close();
            } else if (input.value) {
                input.value = '';
                list.innerHTML = '';  // ArrowDown must not reopen them
            } else {
                input.blur();
            }
        }
    }

    function init() {
        input = document.getElementById('globalSearch');
        list = document.getElementById('globalSearchList');
        status = document.getElementById('globalSearchStatus');
        if (!input || !list || !status) return;
        input.addEventListener('input', onInput);
        input.addEventListener('keydown', onKeydown);
        input.addEventListener('focus', () => {
            if (list.innerHTML && input.value.trim().length >= MIN_CHARS) open();
        });
        document.addEventListener('pointerdown', (e) => {
            if (!e.target.closest('.global-search')) close();
        });
        input.closest('.global-search').addEventListener('focusout', (e) => {
            if (!e.relatedTarget || !e.relatedTarget.closest('.global-search')) close();
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();

})();
