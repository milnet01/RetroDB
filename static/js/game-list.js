/**
 * RetroDB Game List Module
 * Shared controllers used by game list pages.
 * Version: 2.1.0
 *
 * Features:
 * - FanartController: Hover-triggered fanart background display
 * - BackToTopController: Scroll-based back-to-top button
 * - RARefreshController: RetroAchievements data refresh for systems
 *
 * Note: SearchController, GameBulkSelection, FilterModalController,
 * GameFilterEngine, PageStateController, GameAlphabetNav, and GameListPage
 * were removed in v2.0.0 — they were unused dead code fully superseded by
 * AllGamesController (all-games-controller.js) for game list pages.
 */

window.RetroDB = window.RetroDB || {};

// =============================================================================
// FANART BACKGROUND
// =============================================================================

const FanartController = {
    element: null,
    timeout: null,
    pending: null,     // a show waiting out SHOW_DELAY_MS
    // Passing over a card on the way elsewhere loads no fan art (PASS-59-425).
    SHOW_DELAY_MS: 150,

    /**
     * Initialize fanart controller
     */
    init() {
        this.element = document.getElementById('fanartBg');
    },

    /**
     * Show fanart background
     * @param {string} fanartPath - Path to fanart image
     */
    show(fanartPath) {
        if (!fanartPath || !this.element) return;
        clearTimeout(this.timeout);
        clearTimeout(this.pending);
        this.pending = setTimeout(() => {
            this.pending = null;
            // Encoded, and ' too, which encodeURIComponent leaves: it would end the url('').
            const file = encodeURIComponent(fanartPath).replace(/'/g, '%27');
            this.element.style.backgroundImage = `url('/static/images/fanart/${file}')`;
            this.element.classList.add('active');
        }, this.SHOW_DELAY_MS);
    },

    /**
     * Hide fanart background with delay
     */
    hide() {
        if (!this.element) return;
        clearTimeout(this.pending);
        this.pending = null;
        this.timeout = setTimeout(() => {
            this.element.classList.remove('active');
        }, 300);
    }
};

// Expose to global scope for inline event handlers
window.showFanart = (path) => FanartController.show(path);
window.hideFanart = () => FanartController.hide();

// =============================================================================
// BACK TO TOP BUTTON
// =============================================================================

const BackToTopController = {
    button: null,
    scrollThreshold: 400,
    _scrollHandler: null,

    /**
     * Initialize back to top button
     */
    init() {
        this.button = document.getElementById('backToTopBtn');
        if (!this.button) return;

        // Store throttled scroll listener reference for cleanup
        this._scrollHandler = throttle(() => {
            this.updateVisibility();
        }, 100);
        window.addEventListener('scroll', this._scrollHandler, { passive: true });

        // Initial state
        this.updateVisibility();

        // Mark as initialized so main.js skips its duplicate scroll handler
        this._isInit = true;
    },

    /**
     * Update button visibility based on scroll position
     */
    updateVisibility() {
        if (!this.button) return;

        if (window.scrollY > this.scrollThreshold) {
            this.button.classList.add('visible');
        } else {
            this.button.classList.remove('visible');
        }
    },

    /**
     * Scroll to top of page
     */
    scrollToTop() {
        window.scrollTo({ top: 0, behavior: scrollMotion() });
    },

    /**
     * Clean up event listeners
     */
    destroy() {
        if (this._scrollHandler) {
            window.removeEventListener('scroll', this._scrollHandler);
            this._scrollHandler = null;
        }
    }
};

// Global function for onclick handlers
window.scrollToTop = () => BackToTopController.scrollToTop();

// =============================================================================
// RETROACHIEVEMENTS REFRESH
// =============================================================================

const RARefreshController = {
    /**
     * Refresh RetroAchievements for a system
     * @param {number} systemId - System ID
     * @param {string} systemName - System name for display
     */
    async refreshForSystem(systemId, systemName) {
        const btn = document.getElementById('refreshRABtn');
        if (!btn) return;

        const _ti = typeof getThemedIcon === 'function' ? getThemedIcon : (k) => ({ starting: '\u23F3', queued: '\uD83D\uDCCB', running: '\u23F3', error: '\u274C' }[k] || k);
        const originalText = btn.innerHTML;
        // The job poller puts this back when the refresh ends (PASS-59-383).
        btn.dataset.idleHtml = originalText;
        btn.innerHTML = `<span class="filter-icon">${_ti('starting')}</span> ${t('Starting...')}`;
        btn.disabled = true;

        try {
            const data = await API.post(`/api/refresh-retroachievements/${systemId}`);

            if (data.success) {
                // Check if operation was queued (blocked by another RA operation)
                if (data.queued) {
                    // The server holds it and starts it later (PASS-59-268)
                    btn.dataset.raState = 'queued';
                    btn.innerHTML = `<span class="filter-icon">${_ti('queued')}</span> ${t('Queued')}`;
                    if (typeof UnifiedToastController !== 'undefined') {
                        UnifiedToastController.raJobQueued(data);
                    }
                    return;
                }

                // RA Refresh started successfully - show active toast
                if (typeof UnifiedToastController !== 'undefined' && UnifiedToastController.showActiveToast) {
                    const initialData = {
                        running: true,
                        completed: false,
                        current_system: systemName || t('Unknown System'),
                        current_game: t('Starting...'),
                        total: data.game_count || 0,
                        current: 0,
                        processed: 0,
                        success: 0,
                        failed: 0,
                        percent: 0,
                        paused: false
                    };
                    UnifiedToastController.showActiveToast('ra-refresh', UnifiedToastController.getTypeConfig('ra-refresh'), initialData);
                    UnifiedToastController.adjustPollingSpeed('ra-refresh', true);
                    UnifiedToastController.broadcast('job-started', 'ra-refresh', initialData);
                }

                // Update button to show running state
                btn.innerHTML = `<span class="filter-icon">${_ti('running')}</span> ${t('Running...')}`;
                if (typeof showNotification !== 'undefined') {
                    showNotification(t('Refreshing RA for {system}...', {system: systemName || t('system')}), 'info');
                }
            } else {
                if (typeof showModal !== 'undefined') {
                    showModal(_ti('error') + ' ' + t('Error'), data.error || t('Unknown error'));
                }
                btn.innerHTML = originalText;
                btn.disabled = false;
            }
        } catch (err) {
            if (typeof showModal !== 'undefined') {
                showModal(_ti('error') + ' ' + t('Error'), t('Error refreshing RetroAchievements: {error}', {error: err.message}));
            }
            btn.innerHTML = originalText;
            btn.disabled = false;
        }
    }
};

// Global function for RA refresh
window.refreshRAForSystem = (systemId, systemName) => RARefreshController.refreshForSystem(systemId, systemName);

// A console page's Refresh RA button follows the shared job poller, as the
// Library's Find Games button does in main.js: back to normal once the
// refresh stops (PASS-59-383).
// A queued refresh waits until it has been seen running: until then the
// poller reports no refresh running, which is not the end of this one.
document.addEventListener('retrodb:job-status', (e) => {
    const {type, data} = e.detail || {};
    if (type !== 'ra-refresh' || !data) return;
    const btn = document.getElementById('refreshRABtn');
    if (!btn || btn.dataset.onClick !== 'refreshRAForSystem' || !btn.disabled) return;
    if (data.running && !data.completed) {
        if (btn.dataset.raState === 'queued') btn.dataset.raState = 'running';
        return;
    }
    if (btn.dataset.raState === 'queued') return;
    delete btn.dataset.raState;
    if (btn.dataset.idleHtml) btn.innerHTML = btn.dataset.idleHtml;
    btn.disabled = false;
});

// =============================================================================
// REGISTER WITH RETRODB NAMESPACE
// =============================================================================

RetroDB.FanartController = FanartController;
RetroDB.BackToTopController = BackToTopController;
RetroDB.RARefreshController = RARefreshController;

// =============================================================================
// EXPORT GLOBALS (backward compatibility)
// =============================================================================

window.FanartController = FanartController;
window.BackToTopController = BackToTopController;
window.RARefreshController = RARefreshController;

// Cleanup on page unload to prevent orphaned timers/listeners
// Only when the page is discarded: one kept for Back resumes as it was (PASS-59-422).
window.addEventListener('pagehide', (e) => {
    if (e.persisted) return;
    if (FanartController.timeout) {
        clearTimeout(FanartController.timeout);
        FanartController.timeout = null;
    }
    clearTimeout(FanartController.pending);
    BackToTopController.destroy();
});
