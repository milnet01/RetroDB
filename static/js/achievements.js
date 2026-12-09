/**
 * RetroDB Achievements Module
 * Shared utilities for RetroAchievements pages
 * Version: 1.20.0
 *
 * Features:
 * - RASync: RetroAchievements sync operations
 * - ProgressCalculator: Achievement progress calculations
 */

// =============================================================================
// RA SYNC CONTROLLER
// =============================================================================

const RASync = {
    isLoading: false,
    pollTimeout: null,

    /**
     * Sync RetroAchievements for a system
     * @param {number} systemId - System ID
     * @param {string} systemName - System name for display
     * @param {Object} options - Additional options
     */
    async syncSystem(systemId, systemName, options = {}) {
        if (this.isLoading) return;
        this.isLoading = true;

        const btn = options.button || document.getElementById('refreshBtn');
        const statusEl = options.statusElement || document.getElementById('cacheStatus');

        if (btn) {
            btn.disabled = true;
            btn.innerHTML = '<span class="btn-icon">🔄</span> ' + t('Starting...');
        }
        if (statusEl) {
            statusEl.textContent = t('Syncing...');
            statusEl.style.display = 'inline';
        }

        try {
            const data = await API.post(`/api/achievements/sync-system/${systemId}`);

            if (data.success) {
                if (data.queued) {
                    // Sync was queued
                    this.handleQueued(data, btn, statusEl);
                } else {
                    // Sync started
                    this.handleStarted(data, btn, systemName, options);
                }
            } else {
                this.handleError(data, btn);
            }
        } catch (e) {
            // PASS-59-264: a refusal is a 4xx whose envelope handleError reads.
            if (e.data) {
                this.handleError(e.data, btn);
                return;
            }
            console.error('Error starting sync:', e);
            if (btn) {
                btn.innerHTML = '<span class="btn-icon">❌</span> ' + t('Network error');
                setTimeout(() => {
                    btn.innerHTML = '<span class="btn-icon">🔄</span> ' + t('Sync Progress');
                    btn.disabled = false;
                }, 3000);
            }
            this.isLoading = false;
        }
    },

    /**
     * Handle queued sync response
     */
    handleQueued(data, btn, statusEl) {
        // The server holds it and starts it later (PASS-59-268)
        if (typeof UnifiedToastController !== 'undefined') {
            UnifiedToastController.raJobQueued(data);
        }

        if (btn) {
            btn.innerHTML = '<span class="btn-icon">📋</span> ' + t('Queued');
            setTimeout(() => {
                btn.innerHTML = '<span class="btn-icon">🔄</span> ' + t('Sync Progress');
                btn.disabled = false;
            }, 2000);
        }
        if (statusEl) statusEl.style.display = 'none';
        this.isLoading = false;
    },

    /**
     * Handle sync started response
     */
    handleStarted(data, btn, systemName, options) {
        // Trigger toast controller if available
        if (typeof UnifiedToastController !== 'undefined') {
            const initialData = {
                running: true,
                completed: false,
                current_system: systemName,
                total: options.gameCount || 0,
                current: 0,
                percent: 0,
                paused: false
            };
            UnifiedToastController.showActiveToast('ra-sync', UnifiedToastController.getTypeConfig('ra-sync'), initialData);
            UnifiedToastController.adjustPollingSpeed('ra-sync', true);
            UnifiedToastController.broadcast('job-started', 'ra-sync', initialData);
        }

        if (btn) {
            btn.innerHTML = '<span class="btn-icon">🔄</span> ' + t('Syncing...');
        }
        // Follow the run so the button comes back when it ends (PASS-59-277).
        clearTimeout(this.pollTimeout);
        this.pollTimeout = setTimeout(() => this.pollStatus(options), 2000);
    },

    /**
     * Handle sync error response
     */
    handleError(data, btn) {
        if (data.already_running) {
            if (btn) {
                btn.innerHTML = '<span class="btn-icon">🔄</span> ' + t('Already Syncing');
                setTimeout(() => {
                    btn.innerHTML = '<span class="btn-icon">🔄</span> ' + t('Sync Progress');
                    btn.disabled = false;
                }, 2000);
            }
            if (typeof showModal === 'function') {
                showModal('ℹ️ ' + t('Sync In Progress'), data.error || t('This system is already being synced.'));
            }
        } else {
            if (btn) {
                btn.innerHTML = `<span class="btn-icon">❌</span> ${escapeHtml(data.error || t('Sync failed'))}`;
                setTimeout(() => {
                    btn.innerHTML = '<span class="btn-icon">🔄</span> ' + t('Sync Progress');
                    btn.disabled = false;
                }, 3000);
            }
        }
        this.isLoading = false;
    },

    /**
     * Poll sync status
     * @param {Object} options - Polling options
     */
    async pollStatus(options = {}) {
        const btn = options.button || document.getElementById('refreshBtn');
        const statusEl = options.statusElement || document.getElementById('cacheStatus');

        try {
            const data = await API.get('/api/achievements/sync-status');
            this.pollFailures = 0;

            if (data.running && !data.completed) {
                if (btn) {
                    btn.innerHTML = `<span class="btn-icon">🔄</span> ${formatNumber(data.current || 0)} / ${formatNumber(data.total || 0)}`;
                }
                if (statusEl) {
                    statusEl.textContent = t('Syncing: {processed} / {total}', {processed: formatNumber(data.current || 0), total: formatNumber(data.total || 0)});
                }

                // Continue polling
                this.pollTimeout = setTimeout(() => this.pollStatus(options), 2000);
            } else if (data.completed) {
                const failed = !!data.error;
                const cancelled = !failed && !!data.cancelled;
                const icon = failed ? '❌' : (cancelled ? '⏹️' : '✅');
                const label = failed ? t('Sync failed') : (cancelled ? t('Sync cancelled') : t('Complete!'));
                if (btn) {
                    btn.innerHTML = `<span class="btn-icon">${icon}</span> ${label}`;
                    btn.disabled = false;
                    setTimeout(() => {
                        btn.innerHTML = '<span class="btn-icon">🔄</span> ' + t('Sync Progress');
                    }, 3000);
                }
                if (statusEl) {
                    statusEl.textContent = failed ? t('Sync failed') : (cancelled ? t('Sync cancelled') : t('Just synced'));
                }
                this.isLoading = false;

                if (typeof showNotification === 'function') {
                    if (failed) {
                        showNotification(data.error || t('Sync failed'), 'error');
                    } else if (cancelled) {
                        showNotification(t('Sync cancelled'), 'info');
                    } else {
                        showNotification(t('Sync complete! Refresh page to see updated progress.'), 'success');
                    }
                }
            } else {
                // Not running
                if (btn) {
                    btn.disabled = false;
                    btn.innerHTML = '<span class="btn-icon">🔄</span> ' + t('Sync Progress');
                }
                this.isLoading = false;
            }
        } catch (error) {
            console.error('Error polling sync status:', error);
            this.pollFailures = (this.pollFailures || 0) + 1;
            if (this.pollFailures < 5) {
                this.pollTimeout = setTimeout(() => this.pollStatus(options), 2000);
            } else {
                this.pollFailures = 0;
                if (btn) {
                    btn.disabled = false;
                    btn.innerHTML = '<span class="btn-icon">🔄</span> ' + t('Sync Progress');
                }
                this.isLoading = false;
                if (typeof showNotification === 'function') {
                    showNotification(t('Lost contact with the sync. Check the sync status and try again.'), 'error');
                }
            }
        }
    },

    /**
     * Forget the signed-in user's own progress on one system (PASS-49-9).
     * The games stay linked for everyone.
     */
    clearMyProgress(systemId, systemName) {
        showConfirm(
            '🧹 ' + t('Clear My Progress'),
            t('This forgets which achievements you have earned in your {system} games. Sync Progress downloads them again. Continue?', {system: systemName}),
            async () => {
                try {
                    const data = await API.post(`/api/clear-ra-progress/${systemId}`);
                    if (data.success) {
                        showNotification(t('Cleared your progress for {count} games', {count: formatNumber(data.cleared)}), 'success');
                        setTimeout(() => window.location.reload(), 1500);
                    } else {
                        showNotification(data.error || t('Failed to clear RA data'), 'error');
                    }
                } catch (error) {
                    console.error('Error clearing RA progress:', error);
                    showNotification(t('Failed to clear RA data'), 'error');
                }
            },
            {danger: true}
        );
    },

    /**
     * Clear RA data for a system
     * @param {number} systemId - System ID
     * @param {string} systemName - System name for display
     */
    async clearSystemData(systemId, systemName) {
        showConfirm(
            '🗑️ ' + t('Clear RetroAchievements Data'),
            t('This will remove "{system}" from the Achievements page. Continue?', {system: systemName}),
            async () => {
                const btn = document.getElementById('clearRABtn');

                if (btn) {
                    btn.disabled = true;
                    btn.innerHTML = '<span class="btn-icon">⏳</span> ' + t('Clearing...');
                }

                try {
                    const data = await API.post(`/api/clear-ra-data/${systemId}`);

                    if (data.success) {
                        showNotification(t('Cleared RA data for {count} games in {system}', {count: formatNumber(data.cleared), system: systemName}), 'success');
                        setTimeout(() => {
                            window.location.href = '/achievements';
                        }, 1500);
                    } else {
                        showNotification(data.error || t('Failed to clear RA data'), 'error');
                        if (btn) {
                            btn.disabled = false;
                            btn.innerHTML = '<span class="btn-icon">🗑️</span> ' + t('Clear RA Data');
                        }
                    }
                } catch (error) {
                    console.error('Error clearing RA data:', error);
                    showNotification(t('Failed to clear RA data'), 'error');
                    if (btn) {
                        btn.disabled = false;
                        btn.innerHTML = '<span class="btn-icon">🗑️</span> ' + t('Clear RA Data');
                    }
                }
            },
            {danger: true}
        );
    }
};

// =============================================================================
// PROGRESS CALCULATOR
// =============================================================================

const ProgressCalculator = {
    /**
     * Calculate achievement progress percentage
     * @param {number} earned - Earned achievements
     * @param {number} total - Total achievements
     * @returns {number} Progress percentage (0-100)
     */
    percentage(earned, total) {
        if (!total || total === 0) return 0;
        return Math.round((earned / total) * 100);
    },

    /**
     * Get progress bar color class
     * @param {number} percent - Progress percentage
     * @returns {string} CSS class name
     */
    colorClass(percent) {
        if (percent >= 100) return 'progress-gold';
        if (percent >= 75) return 'progress-green';
        if (percent >= 50) return 'progress-cyan';
        if (percent >= 25) return 'progress-blue';
        return 'progress-default';
    },

    /**
     * Format progress as display string
     * @param {number} earned - Earned achievements
     * @param {number} total - Total achievements
     * @returns {string} Formatted progress string
     */
    format(earned, total) {
        const percent = this.percentage(earned, total);
        return `${formatNumber(earned)} / ${formatNumber(total)} (${percent}%)`;
    }
};

// =============================================================================
// ACHIEVEMENT CARD RENDERER
// =============================================================================

const AchievementCard = {
    /**
     * Render an achievement card
     * @param {Object} achievement - Achievement data
     * @returns {string} HTML string
     */
    render(achievement) {
        const earnedClass = achievement.earned ? 'earned' : 'unearned';
        const iconClass = achievement.earned ? 'achievement-icon-earned' : 'achievement-icon-locked';

        // Pass 29.1: escape badge_url and title in the <img> attributes.
        // badge_url is upstream-controlled (RA / Steam / Xbox) and title is
        // user-visible; an attacker-influenced upstream could otherwise
        // close the attribute and inject an onerror handler.
        const badgeUrlSafe = achievement.badge_url ? escapeHtml(achievement.badge_url) : '';
        const titleSafe = escapeHtml(achievement.title);
        return `
            <div class="achievement-card ${earnedClass}">
                <div class="achievement-icon ${iconClass}">
                    ${badgeUrlSafe ?
                        `<img src="${badgeUrlSafe}" alt="${titleSafe}">` :
                        '🏆'
                    }
                </div>
                <div class="achievement-info">
                    <div class="achievement-title">${titleSafe}</div>
                    <div class="achievement-description">${escapeHtml(achievement.description || '')}</div>
                    ${achievement.points ? `<div class="achievement-points">${t('{points} pts', {points: achievement.points})}</div>` : ''}
                </div>
            </div>
        `;
    },

    /**
     * Render multiple achievement cards
     * @param {Array} achievements - Array of achievements
     * @param {Object} options - Render options
     * @returns {string} HTML string
     */
    renderList(achievements, options = {}) {
        if (!achievements || achievements.length === 0) {
            return `<div class="no-achievements">${t('No achievements found')}</div>`;
        }

        const { showEarnedFirst = true, limit = null } = options;

        let sorted = [...achievements];
        if (showEarnedFirst) {
            sorted.sort((a, b) => (b.earned ? 1 : 0) - (a.earned ? 1 : 0));
        }

        if (limit) {
            sorted = sorted.slice(0, limit);
        }

        return sorted.map(a => this.render(a)).join('');
    }
};

// =============================================================================
// EXPORT GLOBALS
// =============================================================================

window.RASync = RASync;
window.ProgressCalculator = ProgressCalculator;
window.AchievementCard = AchievementCard;

// Clear poll timeout on page unload to prevent orphaned timeout chains
// Only when the page is discarded: one kept for Back resumes as it was (PASS-59-422).
window.addEventListener('pagehide', (e) => {
    if (e.persisted) return;
    if (RASync.pollTimeout) {
        clearTimeout(RASync.pollTimeout);
        RASync.pollTimeout = null;
    }
});

// Legacy function exports
window.syncRAForSystem = (systemId, systemName, options) => RASync.syncSystem(systemId, systemName, options);
window.clearSystemRAData = (systemId, systemName) => RASync.clearSystemData(systemId, systemName);
window.clearMyRAProgress = (systemId, systemName) => RASync.clearMyProgress(systemId, systemName);
window.pollSyncStatus = (options) => RASync.pollStatus(options);
