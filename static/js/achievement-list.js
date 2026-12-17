/**
 * RetroDB achievement list pages (Steam, Xbox, one RetroAchievements system).
 *
 * - filterGames: the search box and the progress filter above the game cards
 *   (all three pages).
 * - syncAll: the Sync All button on the Steam and Xbox pages. The button
 *   (#syncAllBtn) carries data-api-prefix ('/api/steam-achievements' or
 *   '/api/xbox-achievements') and data-started-msg (the translated text shown
 *   when a sync starts).
 *
 * Loaded per page, after core.bundle.js; the page calls nothing at load time
 * except through data-on-click / data-on-keyup / data-on-change.
 */

function filterGames() {
    const search = document.getElementById('gameSearch')?.value.toLowerCase() || '';
    const progressFilter = document.getElementById('progressFilter')?.value || '';

    document.querySelectorAll('.achievement-game-card').forEach(card => {
        const matchSearch = !search || card.dataset.title.includes(search);
        const matchProgress = !progressFilter || card.dataset.progress === progressFilter;
        card.style.display = matchSearch && matchProgress ? '' : 'none';
    });
}

const AchievementSync = {
    pollInterval: null,

    button() {
        return document.getElementById('syncAllBtn');
    },

    apiPrefix() {
        return this.button().dataset.apiPrefix;
    },

    showIdle() {
        const btn = this.button();
        btn.disabled = false;
        btn.innerHTML = '<span class="btn-icon">🔄</span> <span class="btn-text">' + escapeHtml(t('Sync All')) + '</span>';
    },

    showProgress(data) {
        this.button().innerHTML = `<span class="btn-icon">🔄</span> ${formatNumber(data.current)} / ${formatNumber(data.total)}`;
    },

    stopPolling() {
        clearInterval(this.pollInterval);
        this.pollInterval = null;
    },

    async start() {
        const btn = this.button();
        btn.disabled = true;
        btn.innerHTML = '<span class="btn-icon">⏳</span> ' + escapeHtml(t('Starting...'));

        try {
            const resp = await fetch(this.apiPrefix() + '/sync-all', { method: 'POST' });
            const data = await resp.json();

            if (data.success) {
                showNotification(btn.dataset.startedMsg, 'info');
                btn.innerHTML = '<span class="btn-icon">🔄</span> ' + escapeHtml(t('Syncing...'));
                this.pollInterval = setInterval(() => this.poll(), 2000);
            } else {
                showNotification(data.error || t('Failed to start sync'), 'error');
                this.showIdle();
            }
        } catch (e) {
            showNotification(t('Sync error: {error}', {error: e.message}), 'error');
            this.showIdle();
        }
    },

    async poll() {
        try {
            const resp = await fetch(this.apiPrefix() + '/sync-status');
            const data = await resp.json();

            if (data.completed || data.cancelled) {
                this.stopPolling();
                this.showIdle();

                if (data.error) {
                    showNotification(t('Sync error: {error}', {error: data.error}), 'error');
                } else {
                    // A run that only filled store details says so (VD-L3).
                    if (data.note) {
                        showNotification(data.note, 'warning');
                    } else {
                        showNotification(t('Sync complete: {synced} synced, {skipped} skipped', {synced: formatNumber(data.success), skipped: formatNumber(data.skipped)}), 'success');
                    }
                    setTimeout(() => window.location.reload(), 1500);
                }
            } else if (data.running) {
                this.showProgress(data);
            } else {
                // Neither running nor finished: the run is gone (a restart),
                // so stop asking and give the button back (PASS-59-277).
                this.stopPolling();
                this.showIdle();
            }
        } catch (e) {
            console.error('Poll error:', e);
        }
    },

    // A sync already running when the page opens: show it and keep polling.
    resume() {
        fetch(this.apiPrefix() + '/sync-status')
            .then(r => r.json())
            .then(data => {
                if (data.running && !data.completed) {
                    this.button().disabled = true;
                    this.showProgress(data);
                    this.pollInterval = setInterval(() => this.poll(), 2000);
                }
            })
            .catch(() => {});
    }
};

function syncAll() { AchievementSync.start(); }

document.addEventListener('DOMContentLoaded', () => {
    if (typeof AlphabetNav !== 'undefined') {
        AlphabetNav.init({ itemSelector: '.achievement-game-card' });
    }
    if (AchievementSync.button()) AchievementSync.resume();
});

window.addEventListener('beforeunload', () => AchievementSync.stopPolling());

window.filterGames = filterGames;
window.syncAll = syncAll;
