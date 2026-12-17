/* =============================================================================
   RETRODB - MAIN JAVASCRIPT
   Interactive functionality for the ROM Library
   ============================================================================= */

window.RetroDB = window.RetroDB || {};

// =============================================================================
// GLOBAL STATE
// =============================================================================

const RetroDBState = {
    currentModal: null,
    screenshotIndex: 0,
    screenshots: [],
};

// Tracked resources for cleanup
let _animationObserver = null;
let _backToTopScrollHandler = null;

// =============================================================================
// GLOBAL ERROR HANDLERS (Pass 42.3)
// =============================================================================
// Surface unhandled errors and unhandled promise rejections to the user via
// the toast system instead of letting them die silently in the console.
// Rate-limited so a feedback loop can't flood the screen.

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
    // Cross-origin script errors arrive sanitized as "Script error." with no
    // useful detail — nothing actionable to surface, skip.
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

// =============================================================================
// DOM READY
// =============================================================================

document.addEventListener('DOMContentLoaded', function() {
    initializeSidebar();
    initializeFilters();
    initializeModals();
    initializeScreenshots();
    initializeAnimations();
    initializeTooltips();
    initializeConfirmDialogs();
    initializeBackToTop();
    // initializeImageErrorHandling() runs at script load (PASS-59-63).

    // Apply themed icons to all [data-themed-icon] elements
    if (typeof getThemedIcon === 'function') {
        document.querySelectorAll('[data-themed-icon]').forEach(el => {
            el.textContent = getThemedIcon(el.dataset.themedIcon);
        });
    }

    // Stack sticky navs and set scroll-margin-top on anchor targets
    if (typeof StickyScroll !== 'undefined') {
        StickyScroll.stackPositions();
        StickyScroll.updateMargins();

        // Re-scroll to hash target after margins are set (browser may
        // have already scrolled before margins existed)
        if (window.location.hash) {
            const hashTarget = document.getElementById(window.location.hash.substring(1));
            if (hashTarget) {
                requestAnimationFrame(() => StickyScroll.to(hashTarget));
            }
        }
    }

    // A phone shows each tab strip as one row you swipe sideways
    // (PASS-59-167): bring the current tab into view.
    document.querySelectorAll('.tool-tabs, .report-tabs, .settings-tabs, .tab-subnav, ' +
                              '.dashboard-nav, .analytics-nav, .help-nav').forEach(row => {
        const active = row.querySelector('.active');
        if (!active || row.scrollWidth <= row.clientWidth) return;
        const a = active.getBoundingClientRect();
        const r = row.getBoundingClientRect();
        row.scrollLeft += (a.left - r.left) - (r.width - a.width) / 2;
    });
});

// =============================================================================
// BACK TO TOP BUTTON
// =============================================================================

function initializeBackToTop() {
    const backToTopBtn = document.getElementById('backToTopBtn');
    if (!backToTopBtn) return;

    // Skip scroll handler if BackToTopController already initialized it (game list pages)
    if (!(window.BackToTopController && BackToTopController._isInit)) {
        // Remove previous handler if re-initialized (e.g. bfcache restore)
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

    // Position the button after sidebar loads
    setTimeout(() => {
        if (window.ToastController) {
            ToastController.positionBackToTop();
        }
    }, 100);

    // Reposition on window resize
    window.addEventListener('resize', debounce(function() {
        if (window.ToastController) {
            ToastController.positionBackToTop();
        }
    }, 250), { passive: true });
}

// Global click handler for the back-to-top button. The button lives in
// base.html (every page), so its onclick handler must be in the core bundle —
// game-list.js (games bundle) only loads on game-centric pages. On those pages
// game-list.js reassigns this to BackToTopController.scrollToTop (identical
// behaviour). Without this, non-game pages threw "scrollToTop is not defined".
window.scrollToTop = () => window.scrollTo({ top: 0, behavior: scrollMotion() });

// =============================================================================
// DELEGATED IMAGE ERROR HANDLING (FU.1)
// =============================================================================
// CSP-enforcing mode forbids inline `onerror="..."` attributes. Templates
// now mark images with `data-on-error="<action>"` and any action-specific
// attributes; a single document-level capture-phase listener dispatches.
// The handler removes the marker after firing so the fallback's own
// failure can't loop back through here.
//
// Supported actions:
//   hide               — `target.style.display = 'none'` (the no-fallback case).
//   hide-show-next     — also `display:'flex'` on `target.nextElementSibling`
//                        (cover image + adjacent placeholder pattern).
//   hide-show-id       — also `display:'flex'` on the element whose id is
//                        in `data-on-error-target-id`.
//   src                — `target.src = target.dataset.onErrorSrc`
//                        (drop-in default-image replacement).
//   outer-html         — `target.outerHTML = target.dataset.onErrorHtml`
//                        (used for trophy emoji fallbacks).

//
// PASS-59-63: this runs when the script loads, not on DOMContentLoaded.
// The bundle is deferred, so a missing server-rendered boxart can fire
// `error` before any script runs; the sweep below handles those, and the
// listener catches every later failure.

function initializeImageErrorHandling() {
    function handle(target) {
        if (!target || !target.dataset) return;
        const action = target.dataset.onError;
        if (!action) return;

        // Strip the marker first so a fallback that also fails (e.g. the
        // default trophy image was deleted) can't re-enter this handler
        // and loop. `event.preventDefault()` is intentionally not called
        // — other listeners may still want to know an image failed.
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
                // A srcset would keep winning over the fallback src.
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

    // A broken image is `complete` with no decoded pixels; a lazy image not
    // yet fetched is not `complete`, so it is left for the listener.
    const sweep = () => document.querySelectorAll('img[data-on-error]').forEach(img => {
        if (img.complete && img.naturalWidth === 0 && img.getAttribute('src')) handle(img);
    });
    sweep();
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', sweep);
}

initializeImageErrorHandling();

// =============================================================================
// DELEGATED EVENT ACTIONS (FU.1 CSP)
// =============================================================================
// Replaces inline `onclick="…"` style handlers, which an enforcing CSP blocks.
//
//   <button data-on-click="GameDetailModal.navigateScreenshot"
//           data-args='[-1]' data-stop>
//
// - `data-on-<event>` names a function by dotted path from `window`. A page
//   script that declares it with `const` must also assign it to `window`.
// - `data-args` is a JSON array. A string "$this" is the element, "$event"
//   the event; "$this.value" / "$this.dataset.path" / "$event.key" read a
//   property path off either.
// - `data-stop` stops propagation, `data-prevent` prevents the default.
// - `data-self-only` runs only when the event's target is the element itself
//   (a modal backdrop, not its content); `data-key="Enter"` only for that key.
// - `data-clear-value` empties the element's value after the call (a picker
//   `<select>` that adds the chosen item to a list).
// - Nested elements run innermost first, like bubbling, until one stops.
// Listeners run in the capture phase so `data-stop` keeps the event from
// listeners attached to ancestors (a card's own click handler) as well.
// `error` is not delegated here; images use `data-on-error` above.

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

// Only names the app's own source writes may run (base.html, PASS-59-276):
// injected HTML naming API.post or location.assign is refused.
let _knownActions = null;
function _isKnownAction(name) {
    if (!_knownActions) _knownActions = new Set(window.RETRODB_ACTIONS || []);
    return _knownActions.has(name);
}

function _runAction(el, eventName, event) {
    const name = el.getAttribute('data-on-' + eventName);
    if (el.hasAttribute('data-self-only') && event.target !== el) return;
    // data-key filters key events only: the same box's data-on-input must
    // still run (PASS-59-283: search-as-you-type was dead beside an Enter key).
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

// Small actions for handlers that were one statement of plain DOM work.
function navigateTo(url) { window.location.href = url; }
function clickElement(id) { document.getElementById(id)?.click(); }
function hideParent(el) { el.parentElement.style.display = 'none'; }
function removeParent(el) { el.parentElement.remove(); }
function setTextFromValue(targetId, el) {
    document.getElementById(targetId).textContent = el.value;
}
// A visible date text box paired with a hidden native picker.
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

// A control that cannot be a <button> (it holds blocks, or is an image) is
// marked role="button" tabindex="0"; Enter and Space then click it, as they
// would a real button (design standards §11 "Keyboard").
document.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' && e.key !== ' ') return;
    const el = e.target;
    if (!(el instanceof Element) || el.tagName === 'BUTTON') return;
    if (!el.matches('[role="button"][tabindex]')) return;
    e.preventDefault();
    el.click();
});

// =============================================================================
// SIDEBAR FUNCTIONALITY
// =============================================================================

function initializeSidebar() {
    const sidebar = document.querySelector('.sidebar');
    const toggleBtn = document.querySelector('.sidebar-toggle');
    const mainContent = document.querySelector('.main-content');
    
    if (toggleBtn) {
        toggleBtn.addEventListener('click', function() {
            sidebar.classList.toggle('collapsed');
            mainContent.classList.toggle('sidebar-collapsed');
            localStorage.setItem('sidebarCollapsed', sidebar.classList.contains('collapsed'));
            // Reposition toast and back-to-top after sidebar transition completes
            setTimeout(() => {
                if (window.ToastController) {
                    ToastController.positionContainer();
                    ToastController.positionBackToTop();
                }
            }, 300);
        });
    }
    
    // Restore sidebar state
    const isCollapsed = localStorage.getItem('sidebarCollapsed') === 'true';
    if (isCollapsed && sidebar) {
        sidebar.classList.add('collapsed');
        if (mainContent) mainContent.classList.add('sidebar-collapsed');
    }
    
    // PASS-53-10 — the phone header's menu and search buttons slide the
    // sidebar in; the search button also puts the cursor in its search box.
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

    // Close on a tap outside it, or on Escape (which returns focus to the menu button)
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

// =============================================================================
// SEARCH FUNCTIONALITY
// =============================================================================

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
    
    // Update visible count
    const countEl = document.getElementById('visibleSystemsCount');
    if (countEl) {
        countEl.textContent = formatNumber(visibleCount);
    }
}

// The default search filter for a table or card grid. Pages with their own
// filterGames (Library, achievements, Steam, Xbox, Game Imports) define it
// before this bundle loads, and the `window.filterGames` assignment at the
// bottom of this file leaves theirs in place: the search box then calls the
// page's function, and editing this one changes nothing on those pages.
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

// =============================================================================
// FILTER FUNCTIONALITY
// =============================================================================

function initializeFilters() {
    // Sort select
    const sortSelect = document.getElementById('sortSelect');
    if (sortSelect) {
        sortSelect.addEventListener('change', function() {
            sortItems(this.value);
        });
    }
    
    // System filter
    const systemFilter = document.getElementById('systemFilter');
    if (systemFilter) {
        systemFilter.addEventListener('change', function() {
            filterBySystem(this.value);
        });
    }
    
    // Metadata filter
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

// =============================================================================
// MODAL FUNCTIONALITY
// =============================================================================

function initializeModals() {
    // Note: Escape key handling is done by KeyboardShortcuts.handleKeydown
    // (which calls closeAnyModal()) and game-modals.js — no duplicate keydown listener needed here.

    // PASS-59-63: these handlers close the screenshot viewer, so bind them
    // to that modal only. Bound to every .modal / .modal-close they also
    // fired for unrelated dialogs, restoring page scroll and popping the
    // wrong focus trap.
    const modal = document.getElementById('screenshotModal');
    if (!modal) return;
    // The page's .content-wrapper (z-index 1) caps any z-index inside it,
    // so left there the sidebar covers the viewer's left edge and its
    // previous-screenshot button. At body level it stacks above the page.
    document.body.appendChild(modal);

    // Close on backdrop click
    modal.addEventListener('click', function(e) {
        if (e.target === modal) {
            closeScreenshotModal();
        }
    });

    // Close button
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
        // Pass 29.3: match the activate in openScreenshotModal so the
        // focus trap stack stays balanced. deactivate() no-ops when
        // there's nothing to pop.
        if (window.ModalFocusTrap) ModalFocusTrap.deactivate();
    }
}

// =============================================================================
// SCREENSHOT GALLERY
// =============================================================================

function initializeScreenshots() {
    // Use event delegation so indices are always computed from current DOM state
    const container = document.getElementById('screenshotsRow');
    if (container) {
        container.addEventListener('click', function(e) {
            // Ignore clicks on the delete button
            if (e.target.closest('.screenshot-delete-btn')) return;
            const thumb = e.target.closest('.screenshot-thumb');
            if (!thumb) return;
            // Compute index from current DOM order
            const currentThumbs = Array.from(container.querySelectorAll('.screenshot-thumb'));
            const index = currentThumbs.indexOf(thumb);
            if (index >= 0) {
                // Rebuild screenshots array from current DOM
                RetroDBState.screenshots = currentThumbs.map(thumbEl => thumbEl.querySelector('img')?.src || '');
                openScreenshotModal(index);
            }
        });
        // Each thumbnail's image is a focusable button (PASS-59-384): Enter
        // or Space opens it, as a click does.
        container.addEventListener('keydown', function(e) {
            if ((e.key !== 'Enter' && e.key !== ' ') || !e.target.matches('.screenshot-thumb img')) return;
            e.preventDefault();
            e.target.click();
        });
    }

    // Collect initial screenshots
    RetroDBState.screenshots = thumbSources();

    // Navigation arrows
    document.querySelector('.modal-nav.prev')?.addEventListener('click', function(e) {
        e.stopPropagation();
        navigateScreenshots(-1);
    });
    
    document.querySelector('.modal-nav.next')?.addEventListener('click', function(e) {
        e.stopPropagation();
        navigateScreenshots(1);
    });
    
    // Pass 36.8 — arrow-key navigation now routes through the
    // ModalFocusTrap activated in openScreenshotModal (see below). That
    // removed the standalone document-level keydown handler formerly here.
}

function thumbSources() {
    return Array.from(document.querySelectorAll('.screenshot-thumb'))
        .map(item => item.querySelector('img')?.src || '');
}

// A page that removes a screenshot thumbnail calls this: the viewer's list
// follows the thumbnails left, and an open viewer moves on or closes.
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
    // Pass 29.3: activate ModalFocusTrap so Tab stays inside the modal and
    // Escape routes through the trap's onEscape (closes this modal without
    // collapsing any parent modal beneath). The global closeAnyModal()
    // retains its Escape semantics for pages that don't open via
    // openScreenshotModal.
    const modal = document.getElementById('screenshotModal');
    if (window.ModalFocusTrap && modal) {
        ModalFocusTrap.activate(modal, document.activeElement, {
            onEscape: () => closeScreenshotModal(),
            // Pass 36.8 — arrows consolidated here; removed separate
            // document-level keydown handler that used currentModal probe.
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

    // Update nav button states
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

// =============================================================================
// ANIMATIONS
// =============================================================================

function initializeAnimations() {
    // Disconnect previous observer if re-initialized (e.g. bfcache restore)
    if (_animationObserver) {
        _animationObserver.disconnect();
        _animationObserver = null;
    }

    // Intersection Observer for scroll animations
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

    // Observe elements
    document.querySelectorAll('.animate-on-scroll').forEach(el => {
        _animationObserver.observe(el);
    });
    
    // Add staggered animation to cards
    const cards = document.querySelectorAll('.system-card, .stat-card');
    cards.forEach((card, index) => {
        card.style.animationDelay = `${index * 0.05}s`;
        card.classList.add('animate-fade-up');
    });
}

// =============================================================================
// TOOLTIPS
// =============================================================================

function initializeTooltips() {
    document.querySelectorAll('[data-tooltip]').forEach(el => {
        el.addEventListener('mouseenter', showTooltip);
        el.addEventListener('mouseleave', hideTooltip);
    });
}

function showTooltip(e) {
    const text = e.target.dataset.tooltip;
    if (!text) return;

    // Remove any existing tooltip to prevent leak on rapid hover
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

// =============================================================================
// CONFIRM DIALOGS
// =============================================================================

function initializeConfirmDialogs() {
    document.querySelectorAll('[data-confirm]').forEach(el => {
        el.addEventListener('click', function(e) {
            // The confirmed click below passes through once.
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

// =============================================================================
// API FUNCTIONS
// =============================================================================

// btnArg: the clicked button (data-args='["$this"]'), so every Scan
// button works, not only the Dashboard's #scanLibraryBtn.
async function scanLibrary(btnArg) {
    const btn = btnArg instanceof Element ? btnArg : document.getElementById('scanLibraryBtn');
    if (!btn) return;

    const originalText = btn.innerHTML;

    btn.innerHTML = `<span class="loading-spinner"></span> ${escapeHtml(t('Scanning...'))}`;
    btn.disabled = true;

    // v3.6.5 — Use raw fetch so the response body (which carries the
    // "ROM path not configured" remediation message on 4xx) reaches the
    // user instead of being swallowed by API.post's throw-on-!ok wrapper.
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
                // PASS-59-405 — a system folder the scan could not finish.
                showNotification(t('Library scan found {n} new games, but could not finish: {folders}. See the log for why.',
                    {n: data.new_games || 0, folders: failed.map(f => f.folder).join(', ')}), 'warning', 10000);
                setTimeout(() => location.reload(), 10000);
            } else {
                showNotification(t('Library scan complete! Found {n} new games.', {n: data.new_games || 0}), 'success');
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
                // A reply with a status is a refusal (signed out, no
                // permission, rate limit); only a dropped connection means
                // the server is already going down.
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
                // A dropped connection is expected as the server exits; a
                // reply with a status means it refused and is still running.
                if (error.status) {
                    showNotification(t('Shut down refused: {error}', {error: error.message}), 'error');
                    return;
                }
            }

            // Do NOT poll to reconnect: the server is going down for good.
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
            // Server not ready yet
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
                    showNotification(t('Removed {n} games with missing ROMs', {n: formatNumber(data.removed)}), 'success');

                    if (resultDiv) {
                        if (data.removed > 0) {
                            let html = `<div class="glass-panel" style="padding: var(--spacing-md); background: rgba(239, 68, 68, 0.1);">`;
                            html += `<strong style="color: var(--neon-red);">${escapeHtml(t('Removed {n} games:', {n: formatNumber(data.removed)}))}</strong>`;
                            html += `<ul style="margin-top: var(--spacing-sm); font-size: 0.9rem;">`;
                            for (const game of data.removed_games) {
                                html += `<li>${escapeHtml(game.title)}</li>`;
                            }
                            if (data.removed > 50) {
                                html += `<li>${escapeHtml(t('... and {n} more', {n: formatNumber(data.removed - 50)}))}</li>`;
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
                    showNotification(t('Removed {n} CLZ Import games', {n: formatNumber(data.removed)}), 'success');

                    if (resultDiv) {
                        if (data.removed > 0) {
                            let html = `<div class="glass-panel" style="padding: var(--spacing-md); background: rgba(239, 68, 68, 0.1);">`;
                            html += `<strong style="color: var(--neon-red);">${escapeHtml(t('Removed {n} CLZ Import games:', {n: formatNumber(data.removed)}))}</strong>`;
                            html += `<ul style="margin-top: var(--spacing-sm); font-size: 0.9rem;">`;
                            for (const game of data.removed_games) {
                                html += `<li>${escapeHtml(game.title)}</li>`;
                            }
                            if (data.removed > 50) {
                                html += `<li>${escapeHtml(t('... and {n} more', {n: formatNumber(data.removed - 50)}))}</li>`;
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

// The Find Games button lives on the page that shows the job's results,
// so it follows the shared job poller: busy while the job runs, back to
// normal when it stops (PASS-59-232).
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

// The toast and fast polling for an RA refresh the server has just started.
// `initialData` overrides the toast's first numbers and labels. Shared with
// game-list.js (a console page's Refresh RA button).
function showRaRefreshStarted(initialData) {
    if (typeof UnifiedToastController === 'undefined' || !UnifiedToastController.showActiveToast) return;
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
    UnifiedToastController.showActiveToast('ra-refresh', UnifiedToastController.getTypeConfig('ra-refresh'), data);
    UnifiedToastController.adjustPollingSpeed('ra-refresh', true);
    UnifiedToastController.broadcast('job-started', 'ra-refresh', data);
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
                // Start the background job
                const data = await API.post('/api/refresh-retroachievements');

                if (data.success) {
                    // Check if operation was queued (blocked by another RA operation)
                    if (data.queued) {
                        // The server holds it and starts it later (PASS-59-268)
                        if (btn) {
                            btn.innerHTML = `<span class="btn-icon">📋</span> ${escapeHtml(t('Queued'))}`;
                        }
                        UnifiedToastController.raJobQueued(data);
                        return;
                    }
                    
                    // Create active toast immediately using UnifiedToastController
                    showRaRefreshStarted();

                    // Update button to show running state
                    if (btn) {
                        btn.innerHTML = `<span class="btn-icon">⏳</span> ${escapeHtml(t('Running...'))}`;
                    }
                } else {
                    showNotification(data.error || t('Failed to start RetroAchievements refresh'), 'error');
                    resetFindGamesButton();
                }
            } catch (error) {
                console.error('Error starting RetroAchievements refresh:', error);
                // PASS-59-264: a refusal is a 4xx carrying the server's message.
                showNotification(error.status ? error.message : t('Failed to start RetroAchievements refresh'), 'error');
                resetFindGamesButton();
            }
        }
    );
}

// RA Refresh is now handled by UnifiedToastController
// Old toast functions removed in v1.18.35

// Wrapper for cancel - uses UnifiedToastController
function cancelRARefresh() {
    if (typeof UnifiedToastController !== 'undefined' && UnifiedToastController.cancel) {
        UnifiedToastController.cancel('ra-refresh');
    }
}

async function clearRAData() {
    // All systems: the Achievements page's own Clear RA Data button
    // clears one system (PASS-59-232).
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
                    showNotification(t('Cleared RA data for {n} games', {n: formatNumber(data.cleared)}), 'success');
                    // No game is linked now, so the page's list is empty.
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

// =============================================================================
// CSS ANIMATIONS (added via JS for dynamic elements)
// =============================================================================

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
    
    .notification-container {
        position: fixed;
        top: 20px;
        right: 20px;
        z-index: 10200;
        display: flex;
        flex-direction: column;
        gap: 10px;
    }
    
    .notification {
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 12px 16px;
        background: var(--card-bg, #141a23);
        border: 1px solid var(--card-border, #2a3542);
        border-radius: 8px;
        box-shadow: 0 8px 16px rgba(0, 0, 0, 0.5);
        opacity: 0;
        transform: translateX(100%);
        transition: all 0.3s ease;
        min-width: 280px;
    }
    
    .notification-success {
        border-color: var(--neon-green);
        background: linear-gradient(90deg, color-mix(in srgb, var(--neon-green) 10%, transparent) 0%, var(--card-bg, #141a23) 100%);
    }
    
    .notification-success .notification-icon {
        color: var(--neon-green);
    }
    
    .notification-error {
        border-color: var(--neon-red);
        background: linear-gradient(90deg, color-mix(in srgb, var(--neon-red) 10%, transparent) 0%, var(--card-bg, #141a23) 100%);
    }
    
    .notification-error .notification-icon {
        color: var(--neon-red);
    }
    
    .notification-warning {
        border-color: var(--neon-orange);
        background: linear-gradient(90deg, color-mix(in srgb, var(--neon-orange) 10%, transparent) 0%, var(--card-bg, #141a23) 100%);
    }
    
    .notification-warning .notification-icon {
        color: var(--neon-orange);
    }
    
    .notification-info {
        border-color: var(--primary-cyan);
        background: linear-gradient(90deg, color-mix(in srgb, var(--primary-cyan) 10%, transparent) 0%, var(--card-bg, #141a23) 100%);
    }
    
    .notification-info .notification-icon {
        color: var(--primary-cyan);
    }
    
    .notification-icon {
        font-size: 1.2rem;
        font-weight: bold;
    }
    
    .notification-message {
        flex: 1;
        color: var(--text-primary, #e8eaed);
    }
    
    .notification-close {
        background: none;
        border: none;
        color: var(--text-muted, #5f6368);
        cursor: pointer;
        font-size: 1.2rem;
        padding: 0;
        line-height: 1;
    }
    
    .notification-close:hover {
        color: var(--text-primary, #e8eaed);
    }
`;
document.head.appendChild(styleSheet);

// =============================================================================
// KEYBOARD SHORTCUTS SYSTEM
// =============================================================================

const KeyboardShortcuts = {
    enabled: true,
    pendingKey: null,
    pendingTimeout: null,

    // One-key shortcuts (letters and symbols) can fire by accident for
    // speech-input users, so each browser may switch them off (WCAG 2.1.4).
    // The switch is in the shortcuts dialog and on Settings > Account.
    CHAR_KEYS_STORAGE: 'oneKeyShortcuts',
    charKeysOn() {
        return Storage.get(this.CHAR_KEYS_STORAGE, true) !== false;
    },
    setCharKeys(on) {
        Storage.set(this.CHAR_KEYS_STORAGE, !!on);
        document.querySelectorAll('.one-key-shortcuts-toggle').forEach(box => { box.checked = !!on; });
        this.clearPending();
    },
    
    // The help dialog lists every entry here, but the key lookup reads only
    // some of them: handleKeydown takes Escape before it reaches this table,
    // so the 'Escape' action never runs, and `g` is the only key that starts
    // a two-key combo, so a new 'n d' entry would be listed and never fire.
    shortcuts: {
        // Navigation shortcuts (g + key)
        'g d': { action: () => window.location.href = '/dashboard', description: t('Go to Dashboard'), category: t('Navigation') },
        'g s': { action: () => window.location.href = '/systems', description: t('Go to Systems'), category: t('Navigation') },
        'g l': { action: () => window.location.href = '/games', description: t('Go to Library'), category: t('Navigation') },
        'g a': { action: () => window.location.href = '/analytics', description: t('Go to Analytics'), category: t('Navigation') },
        'g t': { action: () => window.location.href = '/settings', description: t('Go to Settings'), category: t('Navigation') },
        'g h': { action: () => window.location.href = '/help', description: t('Go to Help'), category: t('Navigation') },
        'g c': { action: () => window.location.href = '/changelog', description: t('Go to Changelog'), category: t('Navigation') },

        // Single key shortcuts
        '/': { action: () => focusSearch(), description: t('Focus search box'), category: t('Actions') },
        '?': { action: () => showShortcutsModal(), description: t('Show keyboard shortcuts'), category: t('Actions') },
        'Escape': { action: () => closeAnyModal(), description: t('Close modal / cancel'), category: t('Actions') },
    },

    // Game page shortcuts (only active on game detail pages)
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
        // Keyboard shortcuts ready
    },
    
    handleKeydown(e) {
        // Ignore if typing in an input field
        if (this.isTyping(e)) return;
        
        // Ignore if disabled
        if (!this.enabled) return;
        
        const key = e.key;
        
        // Escape closes the open modal. It is checked after the typing and
        // enabled tests above, so it does nothing inside a field or while
        // shortcuts are off.
        if (key === 'Escape') {
            closeAnyModal();
            return;
        }

        // An open dialog owns the keyboard: a shortcut that navigates away
        // would drop its unsaved edits.
        if (window.ModalFocusTrap && ModalFocusTrap._stack.length) {
            this.clearPending();
            return;
        }

        // PASS-59-63: Ctrl/Cmd/Alt combinations belong to the browser
        // (Ctrl+D bookmarks, Ctrl+G finds next). Shift stays allowed: '?'.
        if (e.ctrlKey || e.metaKey || e.altKey) return;

        // A printable key is a one-key shortcut; arrows and Escape are not.
        if (key.length === 1 && !this.charKeysOn()) return;

        // Handle pending key (for two-key shortcuts like g+d)
        if (this.pendingKey) {
            const combo = `${this.pendingKey} ${key}`;
            if (this.shortcuts[combo]) {
                e.preventDefault();
                this.shortcuts[combo].action();
            }
            this.clearPending();
            return;
        }
        
        // Check for first key of two-key combo
        if (key === 'g') {
            e.preventDefault();
            this.pendingKey = 'g';
            this.showPendingIndicator('g + ...');
            this.pendingTimeout = setTimeout(() => this.clearPending(), 1500);
            return;
        }
        
        // Check single key shortcuts
        if (this.shortcuts[key]) {
            e.preventDefault();
            this.shortcuts[key].action();
            return;
        }
        
        // Check game page shortcuts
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
                bottom: 20px;
                left: 50%;
                transform: translateX(-50%);
                background: var(--card-bg, #141a23);
                border: 1px solid var(--primary-cyan, #4cc9f0);
                border-radius: 8px;
                padding: 8px 16px;
                color: var(--primary-cyan, #4cc9f0);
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

// An arrow key steps to another game only when nothing else wants it. Leaving
// the page would lose an open window's unsaved edits; the 3D box viewer has
// already used the key (defaultPrevented); a focused player seeks with it;
// Shift + arrow selects text.
function arrowKeyInUse(e) {
    return e.defaultPrevented || e.shiftKey
        || ModalFocusTrap._stack.length > 0
        || !!e.target.closest('video, audio');
}

// Follows the game page's own Previous / Next link, so the key goes where the
// link does. initGameNav leaves a link hidden when there is no game that side.
function goToNeighborGame(direction) {
    const link = document.querySelector(`#gameNav [data-nav="${direction}"]`);
    if (link && !link.hidden) link.click();
}

function focusSearch() {
    // Try various search input IDs
    const searchIds = ['gameSearch', 'systemSearch', 'searchInput'];
    for (const id of searchIds) {
        const input = document.getElementById(id);
        if (input) {
            input.focus();
            input.select();
            return;
        }
    }
    // Try by class; the sidebar's global search (PASS-53-1) comes last, so a
    // page's own search box wins.
    const searchInput = document.querySelector('.search-input, input[type="search"]:not(#globalSearch)')
        || document.getElementById('globalSearch');
    if (searchInput) {
        searchInput.focus();
        searchInput.select();
    }
}

function closeAnyModal() {
    // Escape reaches here only when no focus trap took it. An open modal's
    // trap calls that modal's own close function and stops the event; a trap
    // without an onEscape marks a modal that must stay open (a running sync).
    // So with any trap open there is nothing to do: stripping `.active` here
    // skipped each modal's close function and left its trap and timers running.
    if (window.ModalFocusTrap && ModalFocusTrap._stack.length) return;
    if (RetroDBState.currentModal) {
        closeScreenshotModal();
    }
}

// Friendly labels for keys that don't render well as a single character.
const _SHORTCUT_KEY_LABELS = {
    'Escape': 'Esc',
    'ArrowLeft': '←',
    'ArrowRight': '→',
    'ArrowUp': '↑',
    'ArrowDown': '↓',
};

function _renderShortcutKeys(combo) {
    // "g d" → "<kbd>g</kbd> <kbd>d</kbd>", "Escape" → "<kbd>Esc</kbd>"
    return combo.split(' ').map(k => {
        const label = _SHORTCUT_KEY_LABELS[k] || k;
        return `<kbd>${escapeHtml(label)}</kbd>`;
    }).join(' ');
}

function _buildShortcutsBody() {
    // Collect all shortcuts into category-grouped buckets, drawing from the
    // single source of truth (KeyboardShortcuts.shortcuts + .gameShortcuts).
    const buckets = new Map();
    const addEntry = (combo, meta) => {
        // Pass 59.36 — description and category are already translated where
        // the shortcut tables define them: a t() call here would take a
        // variable, which the msgid extractor cannot see.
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
    // Already open: a second trap would leave Tab dead after Escape.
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

        // Add styles for shortcuts modal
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
                color: var(--primary-cyan, #4cc9f0);
                text-align: center;
            }
            .shortcut-row span { color: var(--text-secondary, #9aa0a6); margin-left: 8px; }
            .shortcut-toggle { display: flex; align-items: center; gap: 8px; margin-bottom: 1.5rem; }
        `;
        document.head.appendChild(style);
    } else {
        // Refresh — shortcuts object may have been extended since last open.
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
    // Only when open: deactivating otherwise pops another modal's trap.
    if (!modal || !modal.classList.contains('active')) return;
    modal.classList.remove('active');
    if (window.ModalFocusTrap) ModalFocusTrap.deactivate();
}

// Initialize keyboard shortcuts
document.addEventListener('DOMContentLoaded', () => KeyboardShortcuts.init());

// =============================================================================
// RECENTLY VIEWED TRACKING
// =============================================================================

function trackGameView(gameId) {
    if (!gameId) return;
    API.post(`/api/game/${gameId}/track-view`)
        .catch(e => console.warn('View tracking failed:', e));
}

// Auto-track if on a game page
document.addEventListener('DOMContentLoaded', () => {
    const match = window.location.pathname.match(/\/game\/(\d+)/);
    if (match) {
        trackGameView(match[1]);
    }
});

// =============================================================================
// COMPLETION STATUS HANDLING
// =============================================================================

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

// =============================================================================
// REGISTER WITH RETRODB NAMESPACE
// =============================================================================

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

// =============================================================================
// EXPORT FOR GLOBAL ACCESS (backward compatibility)
// =============================================================================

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
// A page's own filterGames (Library, achievements, Game Imports) loads
// first, since this bundle is deferred; overwriting it broke their search
// and dropdowns (PASS-59-382, PASS-59-633).
if (typeof window.filterGames !== 'function') window.filterGames = filterGames;
window.sortItems = sortItems;
window.KeyboardShortcuts = KeyboardShortcuts;
window.updateCompletionStatus = updateCompletionStatus;
window.trackGameView = trackGameView;
window.showShortcutsModal = showShortcutsModal;
window.closeShortcutsModal = closeShortcutsModal;

// =============================================================================
// CLEANUP ON PAGE UNLOAD
// =============================================================================

// Only when the page is discarded: one kept for Back resumes as it was (PASS-59-422).
window.addEventListener('pagehide', function(e) {
    if (e.persisted) return;
    if (_animationObserver) { _animationObserver.disconnect(); _animationObserver = null; }
    if (_backToTopScrollHandler) { window.removeEventListener('scroll', _backToTopScrollHandler); _backToTopScrollHandler = null; }
    if (window.BackToTopController && BackToTopController.destroy) BackToTopController.destroy();
});


// =============================================================================
// PASS 45.16 — aria-current="page" auto-sync for tab-style navs
// =============================================================================
// WCAG 2.4.3 (Focus Order) requires aria-current on the link representing the
// current location/view. The sidebar already gets this via the `nav_active`
// macro in base.html (Pass 41.13.A). Tab/subnav components that toggle .active
// from JS need a separate pin: every container marked `data-tabbar` gets a
// MutationObserver that mirrors `.active` ↔ `aria-current="page"` on its
// descendant <a> / <button> elements.
//
// Why a MutationObserver instead of refactoring every toggle site: the existing
// JS lives in 11+ templates and 2 bundled JS files. Touching all of them risks
// regressions; observing the class change makes the contract a one-time wiring.
// =============================================================================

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
    // Tear down any previous observers (defensive — DOMContentLoaded should
    // only fire once but page-lifecycle teardown could re-bind).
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

// Only when the page is discarded: one kept for Back resumes as it was (PASS-59-422).
window.addEventListener('pagehide', function(e) {
    if (e.persisted) return;
    _ariaCurrentObservers.forEach(o => o.disconnect());
    _ariaCurrentObservers.length = 0;
});


// =============================================================================
// PASS 45.17 — auto-attach ModalFocusTrap to opt-in modals
// =============================================================================
// WCAG 2.1.2 (No Keyboard Trap, inverted — i.e. focus must be trapped inside
// modals so Tab doesn't escape to the page underneath). The pre-Pass-45.17
// audit found ~20 dialogs missing the focus trap. Threading the trap through
// every open path is brittle (each modal has its own open function in its own
// JS file); this auto-attach pattern lets a template opt in by adding
// `data-focus-trap` to the modal root, with the trap mounted by a
// MutationObserver that watches the `.active` class.
//
// Modals that wire ModalFocusTrap.activate() by hand (gameDetailModal,
// gameEditModal, customModal, queueManagerModal, folderBrowserModal, the
// library filter modal, bulk-edit/scrape modals, museum lightboxes and the
// wishlist / list / tag / search / add-game / user / controller dialogs) must
// NOT also carry `data-focus-trap`: each would push its own trap. So must the
// dialogs that trap focus another way: the screenshot viewer, the shortcuts
// dialog, the apply-progress overlay, the avatar picker, the PSN dialogs and
// the museum's hardware and facts dialogs. A modal not in either list opts in
// with the attribute. `data-focus-trap-onescape` names its close
// function; leave it off a modal Escape must not close (a running batch).
// =============================================================================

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


// =============================================================================
// PASS-59-153 — background image upscaling. The sidebar note counts the games
// still waiting and hides at zero; a waiting game's page reloads its images
// once they are done. Polls often while work remains, rarely while idle, and
// not at all while the tab is hidden.
// =============================================================================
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

    // The worker rewrites each file in place under the same name, so a
    // query string is what makes the browser fetch the sharper copy.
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
