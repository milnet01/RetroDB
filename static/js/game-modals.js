/**
 * RetroDB Game Modals Module
 * Holds the game detail pop-up, the game edit pop-up (tabs, tag pickers,
 * toggles, save), HLTBManager (the HLTB lookup also used by the achievement
 * and trophy pages), previous/next game navigation, the date mask, AI Fill,
 * and the shared rating and badge helpers the library cards read.
 */

window.RetroDB = window.RetroDB || {};

// =============================================================================
// HELPERS
// =============================================================================

/** Rating system column mapping (shared: the library reads it as window.RATING_COLUMNS) */
const RATING_COLUMNS = {
    esrb: 'esrb_rating', pegi: 'pegi_rating', cero: 'cero_rating',
    usk: 'usk_rating', acb: 'acb_rating', fpb: 'fpb_rating',
    grac: 'grac_rating', classind: 'classind_rating', china: 'china_rating'
};

/** The id of the edit window's dropdown for a rating system. */
function _ratingFieldId(sysKey) {
    return `gem${sysKey[0].toUpperCase()}${sysKey.slice(1)}Rating`;
}

/**
 * Get ALL ratings present on a game (for admin view).
 * @param {Object} game - Game data from API
 * @returns {Array} [{system, value, image, name}, ...]
 */
function _getAllRatingsFromGame(game) {
    const imgMap = window.RATING_IMAGE_MAP || {};
    const keys = window.RATING_SYSTEM_KEYS || Object.keys(RATING_COLUMNS);
    const names = window.RATING_SYSTEM_NAMES || {};
    const ratings = [];
    for (const sysKey of keys) {
        const col = RATING_COLUMNS[sysKey];
        const val = game[col];
        if (val) {
            ratings.push({
                system: sysKey,
                value: val,
                image: imgMap[`${sysKey}:${val}`] || '',
                name: names[sysKey] || sysKey.toUpperCase()
            });
        }
    }
    return ratings;
}

/**
 * Get the preferred rating for a game, cross-mapping if needed.
 * Uses global RATING_IMAGE_MAP, RATING_TO_TIER, TIER_TO_RATING, RATING_SYSTEM_NAMES.
 * @param {Object} game - Game data from API
 * @returns {Object|null} {value, image, label, crossmapped} or null
 */
function _getPreferredRatingFromGame(game) {
    const pref = window.PREFERRED_RATING_SYSTEM || 'esrb';
    const imgMap = window.RATING_IMAGE_MAP || {};
    const sysNames = window.RATING_SYSTEM_NAMES || {};
    const keys = window.RATING_SYSTEM_KEYS || Object.keys(RATING_COLUMNS);
    const label = sysNames[pref] || pref.toUpperCase();

    // Direct value
    const prefCol = RATING_COLUMNS[pref];
    if (prefCol && game[prefCol]) {
        return { value: game[prefCol], image: imgMap[`${pref}:${game[prefCol]}`] || '', label, crossmapped: false };
    }

    // Cross-map
    const r2t = window.RATING_TO_TIER || {};
    const t2r = window.TIER_TO_RATING || {};
    for (const sysKey of keys) {
        if (sysKey === pref) continue;
        const col = RATING_COLUMNS[sysKey];
        const val = game[col];
        if (val) {
            const tier = r2t[`${sysKey}:${val}`];
            if (tier !== undefined) {
                const mapped = t2r[`${pref}:${tier}`];
                if (mapped) {
                    return { value: mapped, image: imgMap[`${pref}:${mapped}`] || '', label, crossmapped: true };
                }
            }
        }
    }
    return null;
}

/**
 * Badge for a PS3 game's RPCS3 compatibility status ({status, label, title}
 * from the server, read from the local RPCS3's list), or '' when there is
 * none. The game page renders the same badge server-side.
 */
function rpcs3CompatBadgeHtml(compat) {
    if (!compat || !compat.label) return '';
    return `<span class="game-badge rpcs3-compat compat-${escapeHtml(compat.status)}" title="${escapeHtml(compat.title)}">🧩 ${escapeHtml(compat.label)}</span>`;
}

/** Colour class for a critic or user score: judged on the rounded score the badge shows.
 *  The pages' own badges use rating_class in templates/_macros/score_bands.html: same bands, unrounded. */
function scoreBadgeClass(score) {
    const rounded = Math.round(score);
    return rounded >= 75 ? 'score-good' : rounded >= 50 ? 'score-mixed' : 'score-bad';
}

/** Colour class for an achievement or trophy completion percentage. */
function achievementPctClass(pct) {
    return pct >= 100 ? 'ach-complete' : pct >= 50 ? 'ach-good' : 'ach-low';
}

/** One progress badge: an earned/total count with its bar. */
function progressBadgeHtml(cssSource, titleLabel, icon, iconAlt, earned, total) {
    const pct = Math.round((earned / total) * 100);
    return `<span class="game-badge achievement-progress ${cssSource} ${achievementPctClass(pct)}" title="${titleLabel}: ${earned}/${total} (${pct}%)"><img class="ach-icon" src="/static/images/trophies/${icon}" alt="${iconAlt}"> ${earned}/${total}<span class="ach-bar"><span class="ach-fill" style="width:${pct}%"></span></span></span>`;
}

/** RA / Steam / Xbox progress badge, or '' when the game has no synced progress. */
function achievementBadgeHtml(game) {
    if (!(game.achievement_total > 0 && game.achievement_earned != null)) return '';
    const icons = { ra: 'ra.webp', steam: 'steam.png', xbox: 'xbox.png' };
    const srcLabels = { ra: 'RetroAchievements', steam: 'Steam', xbox: 'Xbox' };
    const src = game.achievement_source || 'ra';
    const label = srcLabels[src] || 'Achievements';
    return progressBadgeHtml(src, label, icons[src] || icons.ra, label,
        game.achievement_earned, game.achievement_total);
}

/** PSN and RPCS3 trophy progress badges ('' for a source with no trophies). */
function trophyBadgesHtml(game) {
    let html = '';
    if (game.psn_total > 0 && game.psn_earned != null) {
        html += progressBadgeHtml('psn', 'PSN Trophies', 'platinum.png', 'PSN',
            game.psn_earned, game.psn_total);
    }
    if (game.rpcs3_total > 0 && game.rpcs3_earned != null) {
        html += progressBadgeHtml('rpcs3', 'RPCS3 Trophies', 'rpcs3.png', 'RPCS3',
            game.rpcs3_earned, game.rpcs3_total);
    }
    return html;
}

/** Completion statuses that get a badge ('not_started' has none). The keys
 *  must match STATUSES in services/game_status.py. */
const COMPLETION_STATES = {
    in_progress: { icon: '🎮', label: () => t('In Progress') },
    played: { icon: '🕹️', label: () => t('Played') },
    completed: { icon: '✅', label: () => t('Completed') },
    '100_percent': { icon: '🏆', label: () => t('100%') }
};

/** Library card badge for a status: {className, title, text}, or null for no badge. */
function completionCardBadge(status) {
    if (!status || status === 'not_started') return null;
    const state = COMPLETION_STATES[status];
    const css = status === '100_percent' ? 'hundred-percent' : status.replace(/_/g, '-');
    return {
        className: `game-badge completion ${css}`,
        title: t('Completion status'),
        text: state ? `${state.icon} ${state.label()}` : ''
    };
}

/** Quick view badge for a status, or '' for no badge. */
function completionBadgeHtml(status) {
    if (!status || status === 'not_started') return '';
    const state = COMPLETION_STATES[status];
    const label = state ? state.label() : status;
    return `<span class="completion-badge status-${escapeHtml(status)}">${escapeHtml(label)}</span>`;
}

/** Score, sales and RPCS3 badges shown after the age ratings in the quick view. */
function _buildScoreBadgesHtml(game) {
    let html = '';
    if (game.critic_score) {
        html += `<span class="game-badge score-badge ${scoreBadgeClass(game.critic_score)}">⭐ ${Math.round(game.critic_score)}</span>`;
    }
    if (game.user_score) {
        html += `<span class="game-badge score-badge user-score ${scoreBadgeClass(game.user_score)}">👤 ${Math.round(game.user_score)}</span>`;
    }
    if (game.units_sold) {
        html += `<span class="game-badge sales-badge">📈 ${escapeHtml(t('{count} sold', {count: formatNumber(game.units_sold)}))}</span>`;
    }
    return html + rpcs3CompatBadgeHtml(game.rpcs3_compat);
}

/** Age-rating badges, for the quick view and the library cards (admin sees
 *  all, users see the preferred system only). */
function ageRatingBadgesHtml(game) {
    let html = '';
    if (window.IS_ADMIN) {
        const allRatings = _getAllRatingsFromGame(game);
        for (const r of allRatings) {
            const tooltip = `${r.name}: ${r.value}`;
            if (r.image) {
                html += `<span class="game-badge age-rating-badge" title="${escapeHtml(tooltip)}"><img src="/static/images/ratings/${r.image}" alt="${escapeHtml(r.value)}" class="age-rating-img"></span>`;
            } else {
                html += `<span class="game-badge age-rating-badge" title="${escapeHtml(tooltip)}">${escapeHtml(r.name.split(' (')[0])} ${escapeHtml(r.value)}</span>`;
            }
        }
    } else {
        const ageRating = _getPreferredRatingFromGame(game);
        if (ageRating) {
            const tooltip = ageRating.crossmapped
                ? t('{system}: {value} (cross-mapped)', { system: ageRating.label, value: ageRating.value })
                : `${ageRating.label}: ${ageRating.value}`;
            if (ageRating.image) {
                html += `<span class="game-badge age-rating-badge${ageRating.crossmapped ? ' crossmapped' : ''}" title="${escapeHtml(tooltip)}"><img src="/static/images/ratings/${ageRating.image}" alt="${escapeHtml(ageRating.value)}" class="age-rating-img"></span>`;
            } else {
                html += `<span class="game-badge age-rating-badge${ageRating.crossmapped ? ' crossmapped' : ''}" title="${escapeHtml(tooltip)}">${escapeHtml(ageRating.label.split(' (')[0])} ${escapeHtml(ageRating.value)}</span>`;
            }
        }
    }
    return html;
}

/**
 * Build a game detail URL with the appropriate ?from= breadcrumb param
 * based on the current page path.
 */
function gameDetailUrl(gameId) {
    const path = window.location.pathname;
    let from = '';
    if (path === '/games') from = 'library';
    else if (path.startsWith('/system/')) from = 'system';
    else if (path.startsWith('/reports')) from = 'rom_reports';
    else if (path.startsWith('/achievements')) from = 'achievements';
    return `/game/${gameId}` + (from ? `?from=${from}` : '');
}

// =============================================================================
// PREVIOUS / NEXT GAME (game page)
// =============================================================================
// The Library and each console page save their filters and sort for this tab
// whenever they load; the game page reads the copy for the list it was opened
// from and asks /api/games/neighbors for the games either side.

function gameNavKey(from, systemId) {
    return from === 'library' ? 'retrodb.gameNav.library' : `retrodb.gameNav.system.${systemId}`;
}

/** Called by AllGamesController with the list's filter and sort params. */
function saveGameNavContext(systemId, params) {
    try {
        sessionStorage.setItem(gameNavKey(systemId ? 'system' : 'library', systemId), params.toString());
    } catch (e) { /* storage blocked: the game page uses the unfiltered list */ }
}

async function initGameNav() {
    const nav = document.getElementById('gameNav');
    if (!nav) return;
    const { gameId, systemId, from } = nav.dataset;
    const fallback = from === 'library' ? '' : `system=${encodeURIComponent(systemId)}`;
    let saved = null;
    try { saved = sessionStorage.getItem(gameNavKey(from, systemId)); } catch (e) { /* blocked */ }

    const neighbors = async (qs) => {
        try {
            const data = await API.get(`/api/games/neighbors?id=${encodeURIComponent(gameId)}${qs ? '&' + qs : ''}`);
            return data && data.found ? data : null;
        } catch (e) {
            return null;
        }
    };
    // The server keeps a game the saved filters no longer match (scraped
    // from an Unscraped list) in its place; a list the game cannot sit in
    // at all steps through the whole list instead.
    let data = await neighbors(saved ?? fallback);
    if (!data && saved !== null && saved !== fallback) data = await neighbors(fallback);
    if (!data || data.total < 2) return;

    for (const dir of ['prev', 'next']) {
        const link = nav.querySelector(`[data-nav="${dir}"]`);
        const target = data[dir];
        if (!link || !target) continue;
        link.href = `/game/${target.id}?from=${from}`;
        link.title = target.title;
        link.hidden = false;
    }
    nav.querySelector('.game-nav-position').textContent =
        `${formatNumber(data.position)} / ${formatNumber(data.total)}`;
    nav.hidden = false;
}

document.addEventListener('DOMContentLoaded', initGameNav);

// =============================================================================
// GAME DETAIL MODAL
// =============================================================================

const GameDetailModal = {
    cache: new Map(),
    currentId: null,
    maxCacheSize: 50,
    _screenshots: [],
    _screenshotIndex: 0,
    _loadingHtml: null,

    /**
     * Open the game detail modal
     * @param {number} gameId - The game ID to display
     */
    open(gameId) {
        this.currentId = gameId;
        const modal = document.getElementById('gameDetailModal');
        const loading = document.getElementById('gameDetailLoading');
        const content = document.getElementById('gameDetailContent');

        // PASS-59-63: AI Fill re-opens the modal while it is already open.
        // Only the first open pushes a focus trap; close() pops one, so a
        // second push would leave a capture keydown listener behind.
        const wasOpen = modal.classList.contains('active');
        modal.classList.add('active');
        document.body.style.overflow = 'hidden';
        // showError() replaced the spinner; put it back for this load.
        if (this._loadingHtml) {
            loading.innerHTML = this._loadingHtml;
            this._loadingHtml = null;
        }
        loading.style.display = 'flex';
        content.style.display = 'none';

        if (window.ModalFocusTrap && !wasOpen) {
            ModalFocusTrap.activate(modal, document.activeElement, { onEscape: () => this.close() });
        }

        // Check cache first
        if (this.cache.has(gameId)) {
            this.populate(this.cache.get(gameId));
            return;
        }

        // A reply that lands after the modal closed or moved on to another
        // game must not paint over it.
        const isCurrent = () => this.currentId === gameId;
        API.get(`/api/game/${gameId}/detail`)
            .then(data => {
                if (data.success) {
                    this.cache.set(gameId, data.game);
                    // Limit cache size
                    if (this.cache.size > this.maxCacheSize) {
                        const firstKey = this.cache.keys().next().value;
                        this.cache.delete(firstKey);
                    }
                    if (isCurrent()) this.populate(data.game);
                } else if (isCurrent()) {
                    this.showError(data.error || t('Failed to load game'));
                }
            })
            .catch(() => { if (isCurrent()) this.showError(t('Network error')); });
    },

    /**
     * Populate the detail modal with game data
     * @param {Object} game - The game data object
     */
    populate(game) {
        const loading = document.getElementById('gameDetailLoading');
        const content = document.getElementById('gameDetailContent');

        // Populate fields
        document.getElementById('gdmTitle').textContent = game.title;
        document.getElementById('gdmSystem').textContent = game.system_name;

        // Year badge
        const yearEl = document.getElementById('gdmYear');
        if (game.release_date) {
            yearEl.textContent = game.release_date.substring(0, 4);
            yearEl.style.display = '';
        } else {
            yearEl.style.display = 'none';
        }

        // Players badge
        const playersEl = document.getElementById('gdmPlayers');
        if (game.players) {
            playersEl.textContent = tn('{n} Player', '{n} Players', game.players, {n: game.players});
            playersEl.style.display = '';
        } else {
            playersEl.style.display = 'none';
        }

        // Boxart
        const boxart = document.getElementById('gdmBoxart');
        if (game.boxart) {
            boxart.src = `/static/images/boxart/${game.boxart}`;
            boxart.style.display = 'block';
        } else {
            boxart.style.display = 'none';
        }

        // Description (truncate to 300 chars)
        const desc = game.description || t('No description available.');
        document.getElementById('gdmDescription').textContent =
            desc.length > 300 ? desc.substring(0, 300) + '...' : desc;

        // Details
        document.getElementById('gdmDeveloper').textContent = game.developer || '-';
        document.getElementById('gdmPublisher').textContent = game.publisher || '-';

        // Release date in each region, earliest first (written by the server
        // in the user's language).
        const releaseDates = game.release_dates || [];
        document.getElementById('gdmReleaseDates').textContent =
            releaseDates.map(rd => `${rd.region}: ${rd.date}`).join(' · ');
        document.getElementById('gdmReleaseDatesRow').style.display = releaseDates.length ? '' : 'none';
        document.getElementById('gdmGenre').textContent = tField(game.genre) || '-';
        document.getElementById('gdmFranchise').textContent = game.franchise || '-';
        document.getElementById('gdmFileSize').textContent = game.file_size ? formatBytes(game.file_size) : '';
        document.getElementById('gdmFileSizeRow').style.display = game.file_size ? '' : 'none';
        document.getElementById('gdmRomPath').textContent = game.rom_path || '';
        document.getElementById('gdmRomPathRow').style.display = game.rom_path ? '' : 'none';
        this._showTags(game.id);

        // Ratings — admin sees all age ratings, users see preferred only
        const ratingsEl = document.getElementById('gdmRatings');
        ratingsEl.innerHTML = ageRatingBadgesHtml(game) + _buildScoreBadgesHtml(game);

        // Completion status
        const completionEl = document.getElementById('gdmCompletion');
        const completionHtml = completionBadgeHtml(game.completion_status);
        if (completionHtml) completionEl.innerHTML = completionHtml;
        completionEl.style.display = completionHtml ? 'block' : 'none';

        // Achievement progress bars (RA, Steam, Xbox, PSN, RPCS3)
        const raEl = document.getElementById('gdmAchievements');
        let achHtml = '';

        // Unified achievement progress (RA / Steam / Xbox), PSN and RPCS3 trophies
        achHtml += achievementBadgeHtml(game);
        if (!achHtml && game.has_retroachievements && game.ra_achievement_count) {
            // Fallback: show RA count without progress if no user sync
            achHtml += `<span class="ra-badge-modal">${getThemedIcon('ra-sync', '🏆')} ${tn('{count} Achievement', '{count} Achievements', game.ra_achievement_count)}</span>`;
        }
        achHtml += trophyBadgesHtml(game);

        if (achHtml) {
            raEl.innerHTML = achHtml;
            raEl.style.display = 'flex';
        } else {
            raEl.style.display = 'none';
        }

        // Screenshots
        const ssEl = document.getElementById('gdmScreenshots');
        if (game.screenshots && game.screenshots.length > 0) {
            this._screenshots = game.screenshots.map(s =>
                `/static/images/screenshots/${encodeURIComponent(s)}`
            );
            ssEl.innerHTML = this._screenshots.map((src, i) =>
                `<button type="button" class="gdm-screenshot-btn" data-index="${i}" aria-label="${escapeHtml(t('Open screenshot {n} of {total}', {n: i + 1, total: this._screenshots.length}))}"><img src="${src}" alt="" class="gdm-screenshot" loading="lazy" decoding="async"></button>`
            ).join('');
            ssEl.style.display = 'flex';

            // Delegated click handler (registered once, not per-image)
            if (!ssEl._delegated) {
                ssEl.addEventListener('click', (e) => {
                    const btn = e.target.closest('.gdm-screenshot-btn');
                    if (btn && btn.dataset.index != null) {
                        this.openLightbox(parseInt(btn.dataset.index));
                    }
                });
                ssEl._delegated = true;
            }
        } else {
            this._screenshots = [];
            ssEl.style.display = 'none';
        }

        // Video
        const videoEl = document.getElementById('gdmVideo');
        const videoPlayer = document.getElementById('gdmVideoPlayer');
        if (game.video && videoEl && videoPlayer) {
            const ext = game.video.split('.').pop();
            videoPlayer.innerHTML = `<source src="/static/videos/${encodeURIComponent(game.video)}" type="video/${escapeHtml(ext)}">`;
            videoPlayer.load();
            videoEl.style.display = 'block';
        } else if (videoEl) {
            videoEl.style.display = 'none';
            if (videoPlayer) {
                videoPlayer.pause();
                videoPlayer.innerHTML = '';
            }
        }

        // Update links
        const detailUrl = gameDetailUrl(game.id);
        document.getElementById('gdmViewFull').href = detailUrl;

        // Scrape action deep-links to the full page with the scrape modal
        // auto-opened (PASS-53-4). gameDetailUrl may already carry ?from=…,
        // so pick the right separator.
        const scrapeBtn = document.getElementById('gdmScrape');
        if (scrapeBtn) {
            scrapeBtn.href = detailUrl + (detailUrl.includes('?') ? '&' : '?') + 'scrape=1';
        }

        // Show/hide AI Fill button
        const aiFillBtn = document.getElementById('gdmAiFill');
        if (aiFillBtn) {
            aiFillBtn.style.display = window.AI_SCRAPER_ENABLED ? '' : 'none';
        }

        loading.style.display = 'none';
        content.style.display = 'block';
    },

    /** The viewer's tags on this game, fetched fresh each open (tags change
     * without the cached detail knowing). */
    async _showTags(gameId) {
        const row = document.getElementById('gdmTagsRow');
        row.style.display = 'none';
        let tags;
        try {
            tags = (await API.get(`/api/games/${gameId}/tags`)).tags || [];
        } catch (e) {
            return; // the row stays hidden; the rest of the popup is unaffected
        }
        if (this.currentId !== gameId) return; // another game opened meanwhile
        document.getElementById('gdmTags').textContent = tags.map(tag => tag.name).join(', ');
        row.style.display = tags.length ? '' : 'none';
    },

    /**
     * Show an error message in the modal
     * @param {string} message - The error message
     */
    showError(message) {
        const loading = document.getElementById('gameDetailLoading');
        if (!this._loadingHtml) this._loadingHtml = loading.innerHTML;
        loading.innerHTML =
            `<p style="color: var(--neon-red-text);">${escapeHtml(message)}</p>
             <button class="btn btn-secondary" data-on-click="closeGameDetailModal">${escapeHtml(t('Close'))}</button>`;
    },

    /**
     * Open the screenshot lightbox at a given index
     * @param {number} index - Screenshot index
     */
    openLightbox(index) {
        this._screenshotIndex = index;
        this._updateLightbox();
        const lb = document.getElementById('gdmScreenshotLightbox');
        const wasOpen = !!lb && lb.classList.contains('active');
        if (lb) lb.classList.add('active');
        // Pass 29.3: push a stacked focus trap so Escape reaches the
        // lightbox first and the enclosing GameDetailModal trap stays
        // intact underneath. onEscape closes the lightbox only.
        if (window.ModalFocusTrap && lb && !wasOpen) {
            ModalFocusTrap.activate(lb, document.activeElement, {
                onEscape: () => this.closeLightbox(),
                // Pass 36.8 — arrows consolidated via the focus trap.
                onArrowLeft: () => this.navigateScreenshot(-1),
                onArrowRight: () => this.navigateScreenshot(1),
            });
        }
    },

    /**
     * Close the screenshot lightbox
     */
    closeLightbox() {
        const lb = document.getElementById('gdmScreenshotLightbox');
        // PASS-59-63: close() calls this unconditionally; popping a trap
        // when the lightbox was not open would pop the one beneath.
        const wasOpen = !!lb && lb.classList.contains('active');
        if (lb) lb.classList.remove('active');
        if (window.ModalFocusTrap && wasOpen) ModalFocusTrap.deactivate();
    },

    /**
     * Navigate screenshots in the lightbox
     * @param {number} direction - -1 for prev, 1 for next
     */
    navigateScreenshot(direction) {
        const newIndex = this._screenshotIndex + direction;
        if (newIndex >= 0 && newIndex < this._screenshots.length) {
            this._screenshotIndex = newIndex;
            this._updateLightbox();
        }
    },

    /**
     * Update the lightbox image and counter
     */
    _updateLightbox() {
        const img = document.getElementById('gdmLightboxImage');
        const counter = document.getElementById('gdmLightboxCounter');
        if (img) img.src = this._screenshots[this._screenshotIndex] || '';
        if (counter) counter.textContent = `${this._screenshotIndex + 1} / ${this._screenshots.length}`;

        const prev = document.querySelector('.gdm-lightbox-nav.prev');
        const next = document.querySelector('.gdm-lightbox-nav.next');
        if (prev) prev.style.opacity = this._screenshotIndex === 0 ? '0.3' : '1';
        if (next) next.style.opacity = this._screenshotIndex === this._screenshots.length - 1 ? '0.3' : '1';
    },

    /**
     * Close the detail modal
     */
    close() {
        const modal = document.getElementById('gameDetailModal');
        modal.classList.remove('active');
        document.body.style.overflow = '';
        this.currentId = null;

        if (window.ModalFocusTrap) ModalFocusTrap.deactivate();

        // Stop video and fully release buffered data
        const videoPlayer = document.getElementById('gdmVideoPlayer');
        if (videoPlayer) {
            videoPlayer.pause();
            videoPlayer.removeAttribute('src');
            videoPlayer.innerHTML = '';
            videoPlayer.load();  // Abort pending network request & release buffers
        }

        // Close lightbox if open
        this.closeLightbox();
    },

    /**
     * Clear the cache (e.g., on bfcache restore)
     */
    clearCache() {
        this.cache.clear();
    }
};

// =============================================================================
// HLTB MANAGER - Works with both modals and standalone pages
// =============================================================================

const HLTBManager = {
    pendingData: {},  // Keyed by context name

    /**
     * Lookup HLTB data for a given context
     * @param {Object} ctx - Context configuration object
     */
    lookup(ctx) {
        const query = document.getElementById(ctx.searchInputId)?.value?.trim();
        if (!query) {
            showNotification(t('Please enter a game title'), 'warning');
            return;
        }

        const btn = document.getElementById(ctx.lookupBtnId);
        if (btn) {
            btn.disabled = true;
            btn.innerHTML = t('⏳ Searching...');
        }

        // Hide saved, show pending area if it exists
        const pendingDiv = document.getElementById(ctx.pendingDivId);
        const savedDiv = document.getElementById(ctx.savedDivId);
        const searchingDiv = document.getElementById(ctx.searchingDivId);
        const resultDiv = document.getElementById(ctx.resultDivId);
        const errorDiv = document.getElementById(ctx.errorDivId);

        if (pendingDiv) pendingDiv.style.display = 'block';
        if (savedDiv) savedDiv.style.display = 'none';
        if (searchingDiv) searchingDiv.style.display = 'flex';
        if (resultDiv) resultDiv.style.display = 'none';
        if (errorDiv) errorDiv.style.display = 'none';

        // A reply that lands after the window moved to another game is
        // dropped, so it is never offered for saving there (PASS-59-454).
        const askedFor = ctx.gameId;
        API.post('/api/hltb/search', {
            query: query,
            system_folder: ctx.systemFolder || '',
            year: ctx.year || '',
            game_id: askedFor || null
        })
        .then(data => {
            if (ctx.gameId !== askedFor) return;
            if (searchingDiv) searchingDiv.style.display = 'none';
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = t('🔍 Look Up Play Time');
            }

            if (data.success && data.result) {
                HLTBManager.pendingData[ctx.name] = HLTBManager.pendingFrom(data.result, query);
                HLTBManager.showPending(ctx);

                const box = HLTBManager.choicesBox(resultDiv || pendingDiv);
                if (box) {
                    HLTBManager.renderChoices(box, data.result.choices, 0, choice => {
                        const pending = HLTBManager.pendingData[ctx.name];
                        HLTBManager.pendingData[ctx.name] = {
                            ...HLTBManager.pendingFrom(choice, query),
                            search_term_used: pending.search_term_used,
                            matched_via_alternate: pending.matched_via_alternate
                        };
                        HLTBManager.showPending(ctx);
                    });
                }

                const pending = HLTBManager.pendingData[ctx.name];
                if (resultDiv) resultDiv.style.display = 'block';
                if (pending.matched_via_alternate && pending.search_term_used) {
                    showNotification(
                        t('Matched via alternate title "{term}" — the source lists it as "{match}". Confirm before saving.', {term: pending.search_term_used, match: pending.match_name}),
                        'warning',
                        9000
                    );
                } else {
                    showNotification(t('Match found - please confirm to save'), 'info');
                }
            } else {
                // No results — hide pending section so Save button isn't exposed
                if (pendingDiv && !resultDiv) pendingDiv.style.display = 'none';
                if (errorDiv) {
                    errorDiv.textContent = data.error || t('No play time found');
                    errorDiv.style.display = 'block';
                } else {
                    showNotification(data.error || t('No play time found'), 'warning');
                }
            }
        })
        .catch(err => {
            if (searchingDiv) searchingDiv.style.display = 'none';
            // Error — hide pending section so Save button isn't exposed
            if (pendingDiv && !resultDiv) pendingDiv.style.display = 'none';
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = t('🔍 Look Up Play Time');
            }
            // The server answered (no match is a 404, PASS-59-120): show its message.
            const answered = Boolean(err && err.status);
            if (errorDiv) {
                errorDiv.textContent = answered ? err.message : t('Error looking up play time');
                errorDiv.style.display = 'block';
            } else {
                showNotification(answered ? err.message : t('Error looking up play time'),
                                 answered ? 'warning' : 'error');
            }
        });
    },

    /**
     * A search result as pending data, the times shown as '--' when missing.
     */
    pendingFrom(result, query) {
        return {
            hltb_id: result.hltb_id || null,
            // Where the time came from (IGDB, RAWG) and how many reports stand behind it.
            source: result.source || null,
            source_id: result.source_id || result.hltb_id || null,
            reports: result.reports || result.players || null,
            average: result.average || null,
            players: result.players || null,
            match_name: result.match_name || query,
            match_platform: result.match_platform || '',
            confidence: result.confidence || 0,
            platform_mismatch: result.platform_mismatch || false,
            main_story: result.main_story || '--',
            main_extra: result.main_extra || '--',
            completionist: result.completionist || '--',
            release_year: result.release_year || null,
            search_term_used: result.search_term_used || null,
            matched_via_alternate: !!result.matched_via_alternate
        };
    },

    /**
     * Show a context's pending match: its header and its times.
     */
    showPending(ctx) {
        const pending = HLTBManager.pendingData[ctx.name];
        const confidence = Math.round(pending.confidence);

        // Update match header elements if they exist
        const matchTitle = document.getElementById(ctx.matchTitleId);
        const matchPlatform = document.getElementById(ctx.matchPlatformId);
        const matchConfidence = document.getElementById(ctx.matchConfidenceId);
        const matchHeader = document.getElementById(ctx.matchHeaderId);

        if (matchTitle) matchTitle.textContent = pending.match_name;
        if (matchPlatform) matchPlatform.textContent = pending.match_platform;
        if (matchConfidence) matchConfidence.textContent = confidence > 0 ? t('{confidence}% match', {confidence: confidence}) : '';

        // For simpler templates that use a single header element
        if (matchHeader) {
            let headerHtml = `<span class="hltb-match-title">${escapeHtml(pending.match_name)}</span>`;
            if (pending.match_platform) {
                headerHtml += `<span class="hltb-match-platform">${escapeHtml(pending.match_platform)}</span>`;
            }
            if (pending.platform_mismatch) {
                headerHtml += `<span class="hltb-match-warning">${escapeHtml(t('Platform not found'))}</span>`;
            }
            if (pending.release_year) {
                headerHtml += `<span class="hltb-match-year">${escapeHtml(String(pending.release_year))}</span>`;
            }
            if (confidence > 0) {
                headerHtml += `<span class="hltb-match-confidence">${escapeHtml(t('{confidence}% match', {confidence: confidence}))}</span>`;
            }
            if (pending.matched_via_alternate && pending.search_term_used) {
                headerHtml += `<span class="hltb-match-alt-notice" title="${escapeHtml(t('Matched using this alternate/regional title — confirm it refers to the same game before saving.'))}">${t('⚡ via')} &ldquo;${escapeHtml(pending.search_term_used)}&rdquo;</span>`;
            }
            matchHeader.innerHTML = headerHtml;
        }

        // Update time values
        const mainEl = document.getElementById(ctx.mainTimeId);
        const extrasEl = document.getElementById(ctx.extrasTimeId);
        const completeEl = document.getElementById(ctx.completeTimeId);

        if (mainEl) mainEl.textContent = playTimeValue(pending.main_story);
        if (extrasEl) extrasEl.textContent = playTimeValue(pending.main_extra);
        if (completeEl) completeEl.textContent = playTimeValue(pending.completionist);

        // RAWG gives one average instead of the three times.
        const averageEl = document.getElementById(ctx.averageTimeId);
        const averageRow = document.getElementById(ctx.averageRowId);
        if (averageEl) averageEl.textContent = playTimeValue(pending.average) || '--';
        if (averageRow) averageRow.hidden = !pending.average;
        for (const el of [mainEl, extrasEl, completeEl]) {
            if (el && el.parentElement) el.parentElement.hidden = !!pending.average;
        }
        const sourceEl = document.getElementById(ctx.sourceId);
        if (sourceEl) sourceEl.innerHTML = playTimeSourceHtml(pending.source, pending.reports);
    },

    /**
     * The box for the list of choices, made at the top of host the first time.
     */
    choicesBox(host) {
        if (!host) return null;
        let box = host.querySelector(':scope > .hltb-choices-box');
        if (!box) {
            box = document.createElement('div');
            box.className = 'hltb-choices-box';
            host.prepend(box);
        }
        return box;
    },

    /**
     * Several games on HowLongToBeat share the name and none is on this
     * console (PASS-59-358): list them so the person picks. Fewer than two
     * empties and hides the box. selected is the index shown as picked, or -1.
     * note replaces the line above the list.
     */
    renderChoices(box, choices, selected, onPick, note) {
        box.replaceChildren();
        if (!Array.isArray(choices) || choices.length < 2) {
            box.style.display = 'none';
            return;
        }
        box.style.display = '';
        const noteEl = document.createElement('p');
        noteEl.className = 'hltb-choices-note';
        noteEl.textContent = note || t('Several games have this name, and none is on this console. Pick the right one:');
        const list = document.createElement('div');
        list.className = 'hltb-choices';
        list.setAttribute('role', 'group');
        list.setAttribute('aria-label', t('Games with this name'));
        choices.forEach((choice, i) => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'hltb-choice';
            btn.setAttribute('aria-pressed', String(i === selected));
            const parts = [['hltb-match-title', choice.match_name],
                           ['hltb-match-year', choice.release_year],
                           ['hltb-match-platform', choice.match_platform]];
            for (const [cls, text] of parts) {
                if (!text) continue;
                const span = document.createElement('span');
                span.className = cls;
                span.textContent = String(text);
                btn.appendChild(span);
            }
            btn.addEventListener('click', () => {
                list.querySelectorAll('.hltb-choice').forEach(b =>
                    b.setAttribute('aria-pressed', String(b === btn)));
                onPick(choice);
            });
            list.appendChild(btn);
        });
        box.append(noteEl, list);
    },

    /**
     * Save pending HLTB data
     * @param {Object} ctx - Context configuration object
     */
    save(ctx) {
        const pending = HLTBManager.pendingData[ctx.name];
        if (!pending) return;

        const playtime = formatHltbPlaytime(pending);

        // Use custom save if provided, otherwise default API
        const savePromise = ctx.customSave
            ? ctx.customSave(pending, playtime)
            : API.post(`/api/hltb-save/${ctx.gameId}`, {
                playtime: playtime,
                match_name: pending.match_name,
                match_platform: pending.match_platform,
                confidence: pending.confidence,
                hltb_id: pending.hltb_id,
                players: pending.players,
                source: pending.source,
                source_id: pending.source_id,
                reports: pending.reports
            });

        savePromise
        .then(data => {
            if (data.success) {
                // Update saved section display
                HLTBManager.updateSavedDisplay(ctx, pending);

                // Hide pending, show saved
                const pendingDiv = document.getElementById(ctx.pendingDivId);
                const savedDiv = document.getElementById(ctx.savedDivId);
                if (pendingDiv) pendingDiv.style.display = 'none';
                if (savedDiv) savedDiv.style.display = 'block';

                // Call optional callback
                if (ctx.onSave) ctx.onSave(pending, playtime);

                HLTBManager.pendingData[ctx.name] = null;
                showNotification(t('Play time saved'), 'success');
            } else {
                showNotification(t('Failed to save play time: {error}', {error: data.error || t('Unknown error')}), 'error');
            }
        })
        .catch(() => showNotification(t('Error saving play time'), 'error'));
    },

    /**
     * The saved times as rows: the three times, or RAWG's one average.
     * @param {Object} data - Pending data (see pendingFrom)
     * @returns {string} HTML, every value escaped
     */
    timeRowsHtml(data) {
        const row = (label, value) => `<div class="hltb-time-row">
                    <span class="hltb-label">${escapeHtml(label)}</span>
                    <span class="hltb-value">${value ? escapeHtml(playTimeValue(String(value))) : '--'}</span>
                </div>`;
        if (data.average) return row(t('Average'), data.average);
        return row(t('Main Story'), data.main_story)
            + row(t('Main + Extras'), data.main_extra)
            + row(t('Completionist'), data.completionist);
    },

    /**
     * Update the saved display section
     * @param {Object} ctx - Context configuration object
     * @param {Object} data - HLTB data to display
     */
    updateSavedDisplay(ctx, data) {
        const savedDiv = document.getElementById(ctx.savedDivId);
        if (!savedDiv || !data) return;

        const confidence = Math.round(data.confidence || 0);
        let headerHtml = '';
        if (data.match_name) {
            headerHtml = `<div class="hltb-match-header">
                <span class="hltb-match-title">${escapeHtml(data.match_name)}</span>
                ${data.match_platform ? `<span class="hltb-match-platform">${escapeHtml(data.match_platform)}</span>` : ''}
                ${data.platform_mismatch ? `<span class="hltb-match-warning">${escapeHtml(t('Platform not found'))}</span>` : ''}
                ${data.release_year ? `<span class="hltb-match-year">${escapeHtml(String(data.release_year))}</span>` : ''}
                ${confidence > 0 ? `<span class="hltb-match-confidence">${escapeHtml(t('{confidence}% match', {confidence: confidence}))}</span>` : ''}
                ${data.players ? `<span class="hltb-match-platform">${escapeHtml(t('Players who timed it: {count}', {count: formatNumber(data.players)}))}</span>` : ''}
            </div>`;
        }

        // Pass 45.4 — escape every HLTB-API string before it lands in
        // innerHTML. The HowLongToBeat upstream returns plain "12½ Hours"
        // strings today, but it's an external service we don't control;
        // any future API drift, MITM, or compromised cache that injects
        // `<img src=x onerror=...>` would otherwise execute in admin
        // context. Mirrors the existing escapeHtml on data.match_name etc.
        savedDiv.innerHTML = `
            ${headerHtml}
            <div class="hltb-results">${HLTBManager.timeRowsHtml(data)}</div>
            ${playTimeSourceHtml(data.source, data.reports)}
            <div class="hltb-actions" style="margin-top: var(--spacing-sm);">
                <button type="button" class="btn btn-sm btn-danger" data-hltb-clear>${escapeHtml(t('✕ Clear'))}</button>
            </div>
        `;
        // Pass 45.4 — drop the inline onclick form that interpolated
        // ctx.clearFnName into a JS-string-in-HTML attribute. Internal
        // today, but the family is what 40.13/45.4 are sweeping out.
        // Resolve clearFnName to a function on `window` and bind it
        // through addEventListener so HTML never gets a chance to
        // JS-execute the attribute.
        const clearBtn = savedDiv.querySelector('[data-hltb-clear]');
        if (clearBtn) {
            clearBtn.addEventListener('click', () => {
                const fn = window[ctx.clearFnName];
                if (typeof fn === 'function') {
                    fn();
                } else {
                    HLTBManager.clear(ctx);
                }
            });
        }
    },

    /**
     * Cancel pending lookup
     * @param {Object} ctx - Context configuration object
     */
    cancel(ctx) {
        HLTBManager.pendingData[ctx.name] = null;
        const pendingDiv = document.getElementById(ctx.pendingDivId);
        const savedDiv = document.getElementById(ctx.savedDivId);
        if (pendingDiv) pendingDiv.style.display = 'none';
        if (ctx.hasSavedData && savedDiv) savedDiv.style.display = 'block';
        showNotification(t('Play time lookup cancelled'), 'info');
    },

    /**
     * Clear saved HLTB data
     * @param {Object} ctx - Context configuration object
     */
    clear(ctx) {
        showConfirm(t('🗑️ Clear Play Time'), t('Clear the play time for this game?'), () => {
            // Use custom clear if provided, otherwise default API
            const clearPromise = ctx.customClear
                ? ctx.customClear()
                : API.post(`/api/hltb-clear/${ctx.gameId}`);

            clearPromise
            .then(data => {
                if (data.success) {
                    const savedDiv = document.getElementById(ctx.savedDivId);
                    if (savedDiv) savedDiv.style.display = 'none';
                    if (ctx.onClear) ctx.onClear();
                    showNotification(t('Play time cleared'), 'success');
                } else {
                    showNotification(t('Failed to clear play time: {error}', {error: data.error || t('Unknown error')}), 'error');
                }
            })
            .catch(() => showNotification(t('Error clearing play time'), 'error'));
        });
    },

    /**
     * Wire the playtime box of an achievement or trophy game page (markup:
     * templates/_macros/game_page.html). Builds the page's context and defines
     * the four handlers the box's buttons call: <prefix>LookupHLTB,
     * <prefix>ConfirmHLTB, <prefix>CancelHLTB and <prefix>ClearHLTB.
     * @param {string} prefix - Names the handlers; also the context's name
     * @param {number} gameId - The library game the playtime belongs to
     * @param {string} systemFolder - The game's console folder
     * @returns {Object} The context
     */
    bindPanel(prefix, gameId, systemFolder) {
        const ctx = {
            name: prefix,
            gameId: gameId,
            systemFolder: systemFolder,
            searchInputId: 'hltbSearchQuery',
            lookupBtnId: 'hltbLookupBtn',
            pendingDivId: 'hltbPending',
            savedDivId: 'hltbSaved',
            matchHeaderId: 'hltbMatchHeader',
            mainTimeId: 'hltbPendingMain',
            extrasTimeId: 'hltbPendingExtra',
            completeTimeId: 'hltbPendingComplete',
            averageRowId: 'hltbPendingAverageRow',
            averageTimeId: 'hltbPendingAverage',
            sourceId: 'hltbPendingSource',
            clearFnName: prefix + 'ClearHLTB',
            get hasSavedData() {
                const savedDiv = document.getElementById('hltbSaved');
                return savedDiv && savedDiv.style.display !== 'none';
            }
        };
        window[prefix + 'LookupHLTB'] = () => HLTBManager.lookup(ctx);
        window[prefix + 'ConfirmHLTB'] = () => HLTBManager.save(ctx);
        window[prefix + 'CancelHLTB'] = () => HLTBManager.cancel(ctx);
        window[prefix + 'ClearHLTB'] = () => HLTBManager.clear(ctx);
        return ctx;
    }
};

// =============================================================================
// GAME EDIT MODAL
// =============================================================================

/**
 * A title's sort form, as services/game_utils.generate_sort_title makes it:
 * Roman numerals become padded numbers and single digits gain a zero.
 * The one copy the edit window and the game page's Auto button share.
 */
function sortTitleFor(title) {
    let sortTitle = title;
    // Roman numeral map — strictly longest first to prevent partial matches
    const romanMap = [
        ['XVIII', '18'],
        ['XVII', '17'], ['XIII', '13'], ['VIII', '8'],
        ['XVI', '16'], ['XIV', '14'], ['XII', '12'], ['XIX', '19'], ['VII', '7'], ['III', '3'],
        ['XV', '15'], ['XI', '11'], ['XX', '20'], ['VI', '6'], ['IV', '4'], ['IX', '9'], ['II', '2'],
        ['X', '10'], ['V', '5'], ['I', '1']
    ];

    // Single-letter Romans that could be part of game names (V-Rally, X-Men, I-Ninja)
    const singleLetterRomans = new Set(['I', 'V', 'X']);

    for (const [roman, arabic] of romanMap) {
        const padded = arabic.padStart(2, '0');
        if (singleLetterRomans.has(roman)) {
            // As services/game_utils.generate_sort_title (Pass 41.9.C): a lone
            // I, V or X is a numeral only at the end, before a subtitle mark
            // or before a number. "I Have No Mouth" keeps its pronoun; a
            // hyphen or letter beside it (V-Rally, X-Men) is part of a name.
            sortTitle = sortTitle.replace(new RegExp('(?<![-\\w])' + roman + '(?=\\s*$|\\s*[:(\\[]|\\s+\\d)', 'g'), padded);
        } else {
            sortTitle = sortTitle.replace(new RegExp('\\b' + roman + '\\b', 'g'), padded);
        }
    }

    // Pad any remaining single-digit numbers (e.g. "3" -> "03")
    sortTitle = sortTitle.replace(/\b(\d+)\b/g, (match) => {
        return match.length === 1 ? match.padStart(2, '0') : match;
    });

    return sortTitle;
}
window.sortTitleFor = sortTitleFor;

// =============================================================================
// TAG PICKER (shared by the edit pop-up and the game page's edit window)
// =============================================================================
// One picker keeps one comma list in a hidden input: chips show it, a select
// adds to it. The hidden input is the only copy of the list, so a save reads
// what the user sees. The pop-up drives it through GameEditModal's methods;
// the game page (templates/game_detail.html) through TagPicker.forPage().

// Per field: the pop-up method names (group = load/update/init, one = add/
// remove), the dropdown-options field, the chip class, and the element ids for
// the pop-up (modal) and the game page (page).
const TAG_KINDS = [
    {key: 'genre', group: 'Genre', one: 'Genre', field: 'genre', chip: 'genre-tag',
     modal: ['gemGenreContainer', 'gemGenreHidden', 'gemGenreDropdown'],
     page: ['genreContainer', 'edit_genre_hidden', 'genreDropdown']},
    {key: 'modes', group: 'Modes', one: 'Mode', field: 'game_modes', chip: 'genre-tag',
     modal: ['gemModesContainer', 'gemModesHidden', 'gemModesDropdown'],
     page: ['modesContainer', 'edit_modes_hidden', 'modesDropdown']},
    {key: 'save_type', group: 'SaveType', one: 'SaveType', field: 'save_type', chip: 'genre-tag',
     modal: ['gemSaveTypeContainer', 'gemSaveTypeHidden', 'gemSaveTypeDropdown'],
     page: ['saveTypeContainer', 'edit_save_type_hidden', 'saveTypeDropdown']},
    {key: 'controller', group: 'Controller', one: 'Controller', chip: 'controller-tag',
     // Controllers come per system, as a defaults group and an others group.
     url: (systemId) => systemId ? `/api/systems/${systemId}/controllers` : null,
     parse: (data) => {
         const name = (c) => (typeof c === 'string' ? c : (c.name || ''));
         const defaults = (data.default_controllers || []).map(name).filter(Boolean);
         const isDefault = new Set(defaults.map(n => n.toLowerCase()));
         const others = (data.controllers || []).map(name).filter(n => n && !isDefault.has(n.toLowerCase()));
         return [{label: '★ ' + t('System Defaults'), values: defaults}, {label: t('Other Controllers'), values: others}];
     },
     modal: ['gemControllerContainer', 'gemControllerHidden', 'gemControllerDropdown'],
     page: ['controllerContainer', 'edit_controller_hidden', 'controllerDropdown']},
    {key: 'game_structure', group: 'GameStructure', one: 'GameStructure', field: 'game_structure', chip: 'genre-tag',
     modal: ['gemGameStructureContainer', 'gemGameStructureHidden', 'gemGameStructureDropdown'],
     page: ['gameStructureContainer', 'edit_game_structure_hidden', 'gameStructureDropdown']},
    {key: 'perspective', group: 'Perspective', one: 'Perspective', field: 'perspective', chip: 'genre-tag',
     modal: ['gemPerspectiveContainer', 'gemPerspectiveHidden', 'gemPerspectiveDropdown'],
     page: ['perspectiveContainer', 'edit_perspective_hidden', 'perspectiveDropdown']},
    {key: 'dimension', group: 'Dimension', one: 'Dimension', field: 'dimension', chip: 'genre-tag',
     modal: ['gemDimensionContainer', 'gemDimensionHidden', 'gemDimensionDropdown'],
     page: ['dimensionContainer', 'edit_dimension_hidden', 'dimensionDropdown']},
];

class TagPicker {
    constructor(kind, ids) {
        this.kind = kind;
        [this.containerId, this.hiddenId, this.dropdownId] = ids;
        // The dropdown's options as groups ({label|null, values}); null until loaded.
        this.groups = null;
    }

    // The picker of one field in one scope ('modal' or 'page'), made on first use.
    static get(scope, key) {
        const id = scope + ':' + key;
        if (!TagPicker._made[id]) {
            const kind = TAG_KINDS.find(k => k.key === key);
            TagPicker._made[id] = new TagPicker(kind, kind[scope]);
        }
        return TagPicker._made[id];
    }

    static forModal(key) { return TagPicker.get('modal', key); }
    static forPage(key) { return TagPicker.get('page', key); }

    // One removable chip. It shows the translated label and keeps the
    // canonical value in data-value; removal matches on that (PASS-59-63).
    static chip(container, className, value, onRemove) {
        const tag = document.createElement('span');
        tag.className = className;
        tag.textContent = tField(value) + ' ';
        tag.dataset.value = value;
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = className === 'controller-tag' ? 'remove-controller' : 'remove-genre';
        btn.setAttribute('aria-label', t('Remove {name}', {name: tField(value)}));
        btn.textContent = '×';
        btn.addEventListener('click', (e) => {
            e.stopPropagation();
            DOM.keepFocus(container, onRemove,
                container.parentElement.querySelector('select, input:not([type="hidden"])'));
        });
        tag.appendChild(btn);
        container.appendChild(tag);
    }

    _container() { return document.getElementById(this.containerId); }
    _hidden() { return document.getElementById(this.hiddenId); }

    values() {
        const hidden = this._hidden();
        return hidden && hidden.value ? hidden.value.split(',').map(v => v.trim()).filter(Boolean) : [];
    }

    _addChip(value) {
        TagPicker.chip(this._container(), this.kind.chip, value, () => this.remove(value));
    }

    // Show a saved comma list: the hidden input takes it as given.
    init(valueString) {
        const container = this._container();
        const hidden = this._hidden();
        if (!container || !hidden) return;
        container.textContent = '';
        hidden.value = valueString || '';
        this.values().forEach(v => this._addChip(v));
        this.refreshDropdown();
    }

    add(value) {
        value = (value || '').trim();
        const hidden = this._hidden();
        if (!value || !hidden) return;
        const list = this.values();
        if (list.some(v => v.toLowerCase() === value.toLowerCase())) return;
        list.push(value);
        hidden.value = list.join(', ');
        this._addChip(value);
        this.refreshDropdown();
    }

    remove(value) {
        const hidden = this._hidden();
        const container = this._container();
        if (!hidden || !container) return;
        const gone = value.toLowerCase();
        hidden.value = this.values().filter(v => v.toLowerCase() !== gone).join(', ');
        container.querySelectorAll('.' + this.kind.chip).forEach(tag => {
            if ((tag.dataset.value || '').toLowerCase() === gone) tag.remove();
        });
        this.refreshDropdown();
    }

    // The select's first option (the "+ Add ..." prompt, translated in the
    // markup) stays; the rest is rebuilt from the loaded options minus what is
    // already chosen.
    refreshDropdown() {
        const dropdown = document.getElementById(this.dropdownId);
        if (!dropdown || !this.groups) return;
        const chosen = new Set(this.values().map(v => v.toLowerCase()));
        const nodes = [];
        for (const group of this.groups) {
            const options = group.values.filter(v => !chosen.has(v.toLowerCase())).map(v => {
                const option = document.createElement('option');
                option.value = v;
                option.textContent = tField(v);
                return option;
            });
            if (!options.length) continue;
            if (group.label) {
                const optgroup = document.createElement('optgroup');
                optgroup.label = group.label;
                options.forEach(o => optgroup.appendChild(o));
                nodes.push(optgroup);
            } else {
                nodes.push(...options);
            }
        }
        const placeholder = dropdown.firstElementChild;
        dropdown.replaceChildren(...(placeholder ? [placeholder] : []), ...nodes);
    }

    // Ask the server for the options. A failed ask leaves them unloaded, so the
    // next ensureLoaded() asks again. options.signal cancels; options.systemId
    // is the controller list's system.
    load(options = {}) {
        const kind = this.kind;
        const url = kind.url ? kind.url(options.systemId) : '/api/dropdown-options/' + kind.field;
        if (!url) return Promise.resolve();
        return API.get(url, {signal: options.signal})
            .then(data => {
                if (!data.success) return;
                if (kind.parse) {
                    this.groups = kind.parse(data);
                } else if (data.options) {
                    this.groups = [{label: null, values: data.options.map(o => o.value || o)}];
                }
                this.refreshDropdown();
            })
            .catch(err => { if (err.name !== 'AbortError') console.error('Failed to load ' + kind.key + ' options:', err); });
    }

    // Ask once: adding or removing a chip redraws from the copy (PF09a#6).
    ensureLoaded(options = {}) {
        return this.groups ? Promise.resolve() : this.load(options);
    }

    // The select's own choice becomes a chip, and the select goes back to its prompt.
    addFromDropdown() {
        const dropdown = document.getElementById(this.dropdownId);
        if (!dropdown || !dropdown.value) return;
        this.add(dropdown.value);
        dropdown.value = '';
    }
}
TagPicker._made = {};
TagPicker.kinds = TAG_KINDS;
window.TagPicker = TagPicker;

const GameEditModal = {
    currentData: null,
    _dropdownAbortController: null,

    // HLTB context configuration for modal
    hltbContext: {
        name: 'gem',
        searchInputId: 'gemHltbSearchQuery',
        lookupBtnId: 'gemHltbLookupBtn',
        pendingDivId: 'gemHltbPending',
        savedDivId: 'gemHltbSaved',
        searchingDivId: 'gemHltbSearching',
        resultDivId: 'gemHltbResult',
        errorDivId: 'gemHltbError',
        matchTitleId: 'gemHltbMatchTitle',
        matchPlatformId: 'gemHltbMatchPlatform',
        matchConfidenceId: 'gemHltbMatchConfidence',
        mainTimeId: 'gemHltbMain',
        extrasTimeId: 'gemHltbExtras',
        completeTimeId: 'gemHltbComplete',
        averageRowId: 'gemHltbAverageRow',
        averageTimeId: 'gemHltbAverage',
        sourceId: 'gemHltbSource',
        clearFnName: 'clearHltbFromModal',
        get gameId() { return GameEditModal.currentData?.id; },
        get systemFolder() { return GameEditModal.currentData?.system_folder || ''; },
        get year() { const rd = GameEditModal.currentData?.release_date; return rd ? rd.substring(0, 4) : ''; },
        get hasSavedData() { return !!GameEditModal.currentData?.playtime_estimate; },
        onSave: function(pending, playtime) {
            if (GameEditModal.currentData) {
                GameEditModal.currentData.playtime_estimate = playtime;
                GameEditModal.currentData.hltb_match_name = pending.match_name;
                GameEditModal.currentData.hltb_match_platform = pending.match_platform;
                // The row keeps a 0-1 fraction; the lookup gives a percent.
                GameEditModal.currentData.hltb_match_confidence = pending.confidence ? pending.confidence / 100 : null;
                GameEditModal.currentData.hltb_id = pending.source && pending.source !== 'hltb' ? null : pending.hltb_id;
                GameEditModal.currentData.hltb_players = pending.source && pending.source !== 'hltb' ? null : pending.players;
                GameEditModal.currentData.playtime_source = pending.source;
                GameEditModal.currentData.playtime_source_id = pending.source_id;
                GameEditModal.currentData.playtime_reports = pending.reports;
                // The boxes are fetched again; a failed fetch must not leave old ones cached.
                delete GameEditModal.currentData.playtime_boxes;
                GameDetailModal.cache.set(GameEditModal.currentData.id, GameEditModal.currentData);
                GameEditModal.loadPlayTimeBoxes(GameEditModal.currentData.id);
            }
        },
        onClear: function() {
            if (GameEditModal.currentData) {
                GameEditModal.currentData.playtime_estimate = null;
                GameEditModal.currentData.hltb_match_name = null;
                GameEditModal.currentData.hltb_match_platform = null;
                GameEditModal.currentData.hltb_match_confidence = null;
                GameEditModal.currentData.hltb_id = null;
                GameEditModal.currentData.hltb_players = null;
                GameEditModal.currentData.playtime_source = null;
                GameEditModal.currentData.playtime_source_id = null;
                GameEditModal.currentData.playtime_reports = null;
                delete GameEditModal.currentData.playtime_boxes;
                GameDetailModal.cache.set(GameEditModal.currentData.id, GameEditModal.currentData);
                GameEditModal.loadPlayTimeBoxes(GameEditModal.currentData.id);
            }
        }
    },

    /**
     * Open the game edit modal
     */
    open() {
        if (!GameDetailModal.currentId) return;

        const editModal = document.getElementById('gameEditModal');
        const gameId = GameDetailModal.currentId;
        const game = GameDetailModal.cache.get(gameId);

        // A save drops the cached copy so the next view is fresh, and the
        // cache evicts old games: fetch it, then open (PASS-59-383).
        if (!game) {
            API.get(`/api/game/${gameId}/detail`)
                .then(data => {
                    if (!data.success) {
                        showNotification(data.error || t('Failed to load game'), 'error');
                        return;
                    }
                    GameDetailModal.cache.set(gameId, data.game);
                    if (GameDetailModal.currentId === gameId) this.open();
                })
                .catch(() => showNotification(t('Network error'), 'error'));
            return;
        }

        // Abort any in-flight dropdown fetches from a previous open
        if (this._dropdownAbortController) this._dropdownAbortController.abort();
        this._dropdownAbortController = new AbortController();

        this.currentData = game;

        // Update title
        document.getElementById('gemHeading').textContent = t('Edit: {title}', {title: game.title});

        // Reset to Quick tab
        this.switchTab('quick');

        // Set completion status (Quick tab)
        const completionSelect = document.getElementById('gemCompletionStatus');
        completionSelect.value = game.completion_status || 'not_started';

        // Set HLTB display (Quick tab)
        this.updateHltbDisplay(game);

        // Populate Identity tab
        document.getElementById('gemTitle_field').value = game.title || '';
        document.getElementById('gemTitleLocked').checked = !!game.title_locked;
        document.getElementById('gemSortTitle').value = game.sort_title || '';
        document.getElementById('gemFranchise').value = game.franchise || '';
        this.initFranchiseToggle(game.franchise || '');
        document.getElementById('gemSimilarGames').value = game.similar_games || '';
        document.getElementById('gemEdition').value = game.edition || '';

        // Populate Release tab
        document.getElementById('gemReleaseDate').value = game.release_date || '';
        // A stored region the dropdown lacks gets its own option, so Save
        // does not post it as blank.
        const regionSelect = document.getElementById('gemRegion');
        regionSelect.querySelectorAll('option[data-stored-only]').forEach(o => o.remove());
        if (game.region && ![...regionSelect.options].some(o => o.value === game.region)) {
            const option = new Option(game.region, game.region);
            option.dataset.storedOnly = '1';
            regionSelect.add(option);
        }
        regionSelect.value = game.region || '';
        document.getElementById('gemPublisher').value = game.publisher || '';
        document.getElementById('gemDeveloper').value = game.developer || '';
        document.getElementById('gemUnitsSold').value = game.units_sold || '';

        // Populate Gameplay tab
        // A tab's "+ Add" lists are fetched when it is first shown
        // (PASS-59-399); switchTab runs these.
        this._tabLoads = {
            gameplay: [() => this.loadGenreDropdown(), () => this.loadModesDropdown(),
                () => this.loadGameStructureDropdown(), () => this.loadPerspectiveDropdown(),
                () => this.loadDimensionDropdown()],
            technical: [() => this.loadControllerDropdown(game.system_id),
                () => this.loadSaveTypeDropdown()],
        };
        this.initGenreTags(game.genre || '');
        this.initModesTags(game.modes || '');
        document.getElementById('gemPlayers').value = game.players || '';
        this.initGameStructureTags(game.game_structure || '');
        this.initPerspectiveTags(game.perspective || '');
        this.initDimensionTags(game.dimension || '');
        this.initCampaignToggle(game.campaign);

        // Populate Technical tab
        this.initControllerTags(game.controller_support || '');
        this.initSaveTypeTags(game.save_type || '');
        this.initExclusiveToggle(game.other_platforms || '');
        for (const [sysKey, col] of Object.entries(RATING_COLUMNS)) {
            document.getElementById(_ratingFieldId(sysKey)).value = game[col] || '';
        }

        // Populate Description tab
        document.getElementById('gemDescription').value = game.description || '';

        // Set full edit link
        document.getElementById('gemFullEdit').href = gameDetailUrl(game.id);

        this.fillPlayTimeBoxes(game);

        // Initialize HLTB section
        document.getElementById('gemHltbSearchQuery').value = game.title || '';
        document.getElementById('gemHltbPending').style.display = 'none';
        document.getElementById('gemHltbLookupBtn').disabled = false;
        document.getElementById('gemHltbLookupBtn').innerHTML = t('🔍 Look Up Play Time');

        this.loadedFields = this.collectFields();

        // Show modal (PASS-59-63: push the focus trap on the first open only)
        const wasOpen = editModal.classList.contains('active');
        editModal.classList.add('active');

        if (window.ModalFocusTrap && !wasOpen) {
            ModalFocusTrap.activate(editModal, document.activeElement, { onEscape: () => this.close() });
        }
    },

    /**
     * Switch to a specific tab
     * @param {string} tabId - The tab ID to switch to
     */
    switchTab(tabId) {
        const loads = this._tabLoads && this._tabLoads[tabId];
        if (loads) {
            delete this._tabLoads[tabId];
            loads.forEach(load => load());
        }

        // Update tab buttons
        document.querySelectorAll('.gem-tab').forEach(tab => {
            const on = tab.dataset.tab === tabId;
            tab.classList.toggle('active', on);
            tab.setAttribute('aria-selected', on ? 'true' : 'false');
        });

        // Update tab content
        document.querySelectorAll('.gem-tab-content').forEach(content => {
            content.classList.toggle('active', content.id === 'gemTab' + tabId.charAt(0).toUpperCase() + tabId.slice(1));
        });
    },

    /**
     * Generate sort title from title
     */
    generateSortTitle() {
        const titleField = document.getElementById('gemTitle_field');
        const sortTitleField = document.getElementById('gemSortTitle');

        if (!titleField.value) return;

        // Same as the server's generate_sort_title: the article stays where
        // the title has it, which the article_placement setting decides (PASS-59-454).
        const sortTitle = sortTitleFor(titleField.value.trim());

        sortTitleField.value = sortTitle;
    },

    /**
     * The window's fields, as a save sends them
     */
    collectFields() {
        return {
            title: document.getElementById('gemTitle_field').value.trim(),
            title_locked: document.getElementById('gemTitleLocked').checked,
            sort_title: document.getElementById('gemSortTitle').value.trim(),
            franchise: document.getElementById('gemFranchise').value.trim(),
            similar_games: document.getElementById('gemSimilarGames').value.trim(),
            edition: document.getElementById('gemEdition').value.trim(),
            release_date: document.getElementById('gemReleaseDate').value.trim(),
            region: document.getElementById('gemRegion').value.trim(),
            publisher: document.getElementById('gemPublisher').value.trim(),
            developer: document.getElementById('gemDeveloper').value.trim(),
            units_sold: document.getElementById('gemUnitsSold').value.trim(),
            genre: document.getElementById('gemGenreHidden').value.trim(),
            modes: document.getElementById('gemModesHidden').value.trim(),
            players: parseInt(document.getElementById('gemPlayers').value) || null,
            game_structure: document.getElementById('gemGameStructureHidden').value.trim(),
            perspective: document.getElementById('gemPerspectiveHidden').value.trim(),
            dimension: document.getElementById('gemDimensionHidden').value.trim(),
            campaign: document.getElementById('gemCampaign').value,
            controller_support: document.getElementById('gemControllerHidden').value.trim(),
            save_type: document.getElementById('gemSaveTypeHidden').value.trim(),
            other_platforms: this.getOtherPlatformsValue(),
            ...Object.fromEntries(Object.entries(RATING_COLUMNS).map(
                ([sysKey, col]) => [col, document.getElementById(_ratingFieldId(sysKey)).value])),
            description: document.getElementById('gemDescription').value.trim(),
            // The typed play times; the server writes them only when a box
            // differs from what the window showed (playtime_loaded).
            playtime_main: document.getElementById('gemPlaytimeMain').value.trim(),
            playtime_extra: document.getElementById('gemPlaytimeExtra').value.trim(),
            playtime_complete: document.getElementById('gemPlaytimeComplete').value.trim(),
            playtime_loaded: document.getElementById('gemPlaytimeLoaded').value
        };
    },

    /**
     * Save game edits
     */
    save() {
        if (!this.currentData) return;
        // Closing the window mid-save empties currentData (PASS-59-454).
        const game = this.currentData;

        // What the window showed at opening goes too: the server keeps the
        // stored value of a field left as it was.
        const formData = {...this.collectFields(), loaded: this.loadedFields};

        // Show saving state
        const saveBtn = document.querySelector('.gem-footer-right .btn-primary');
        const originalText = saveBtn.innerHTML;
        saveBtn.innerHTML = `<span class="btn-icon">⏳</span> ${t('Saving...')}`;
        saveBtn.disabled = true;

        API.post(`/api/game/${game.id}/edit`, formData)
        .then(data => {
            saveBtn.innerHTML = originalText;
            saveBtn.disabled = false;

            if (data.success) {
                // Invalidate cache so next open re-fetches fresh data
                GameDetailModal.cache.delete(game.id);

                // Update the detail modal display (live update for current view)
                document.getElementById('gdmTitle').textContent = formData.title;
                document.getElementById('gdmDeveloper').textContent = formData.developer || '-';
                document.getElementById('gdmPublisher').textContent = formData.publisher || '-';
                document.getElementById('gdmGenre').textContent = tField(formData.genre) || '-';
                document.getElementById('gdmFranchise').textContent = formData.franchise || '-';

                // A cleared description shows the empty text, as on open.
                const desc = formData.description || t('No description available.');
                document.getElementById('gdmDescription').textContent =
                    desc.length > 300 ? desc.substring(0, 300) + '...' : desc;

                // Update ratings in detail modal — admin sees all, users see preferred
                const ratingsEl = document.getElementById('gdmRatings');
                ratingsEl.innerHTML = ageRatingBadgesHtml(formData)
                    + _buildScoreBadgesHtml(game);

                // Refresh the game card in the list page with fresh data
                if (typeof AllGamesController !== 'undefined' && AllGamesController.refreshCards) {
                    AllGamesController.refreshCards(game.id);
                }

                // Close edit modal
                this.close();

                // Show success message
                const _ti = typeof getThemedIcon === 'function' ? getThemedIcon : (k) => ({ save: '✅', error: '❌' }[k] || k);
                if (typeof showModal === 'function') {
                    showModal(_ti('save') + ' ' + t('Saved'), t('Game details updated successfully.'));
                }
            } else {
                const _ti = typeof getThemedIcon === 'function' ? getThemedIcon : (k) => ({ error: '❌' }[k] || k);
                showModal(_ti('error') + ' ' + t('Save Failed'), t('Failed to save: {error}', {error: data.error || t('Unknown error')}));
            }
        })
        .catch(err => {
            saveBtn.innerHTML = originalText;
            saveBtn.disabled = false;
            const _ti = typeof getThemedIcon === 'function' ? getThemedIcon : (k) => ({ error: '❌' }[k] || k);
            showModal(_ti('error') + ' ' + t('Error'), t('Error saving game: {error}', {error: err.message}));
        });
    },

    /**
     * Close the edit modal
     */
    close() {
        const editModal = document.getElementById('gameEditModal');
        editModal.classList.remove('active');
        this.currentData = null;
        if (this._dropdownAbortController) {
            this._dropdownAbortController.abort();
            this._dropdownAbortController = null;
        }
        if (window.ModalFocusTrap) ModalFocusTrap.deactivate();
    },

    /**
     * Put a game's stored play times in the three hand-entry boxes. playtime_loaded
     * remembers the stored text, so a save can tell which boxes were typed in.
     * @param {Object} game - The game data (playtime_boxes, playtime_estimate)
     */
    fillPlayTimeBoxes(game) {
        const boxes = game.playtime_boxes || {};
        const show = value => (value ? String(value) : '');
        document.getElementById('gemPlaytimeMain').value = show(boxes.main);
        document.getElementById('gemPlaytimeExtra').value = show(boxes.extra);
        document.getElementById('gemPlaytimeComplete').value = show(boxes.complete);
        document.getElementById('gemPlaytimeLoaded').value = game.playtime_estimate || '';
    },

    /**
     * Fill the boxes again from the server, after a lookup in this window saved
     * or cleared the time. A window closed or moved on meanwhile is left alone.
     * @param {number} gameId
     */
    loadPlayTimeBoxes(gameId) {
        API.get(`/api/game/${gameId}/detail`).then(data => {
            const game = data && (data.game || data);
            if (game && this.currentData && this.currentData.id === gameId) {
                this.currentData.playtime_boxes = game.playtime_boxes;
                this.fillPlayTimeBoxes(game);
            }
        }).catch(() => {});
    },

    /**
     * Update HLTB display in the edit modal
     * @param {Object} game - The game data
     */
    updateHltbDisplay(game) {
        const savedDiv = document.getElementById('gemHltbSaved');
        let display = document.getElementById('gemHltbDisplay');

        // Recreate display div if it was destroyed by updateSavedDisplay
        if (!display && savedDiv) {
            savedDiv.innerHTML = `
                <div id="gemHltbDisplay" class="hltb-compact"></div>
                <div class="hltb-actions" style="margin-top: var(--spacing-sm);">
                    <button class="btn btn-danger btn-sm" data-on-click="clearHltbFromModal">✕ ${escapeHtml(t('Clear'))}</button>
                </div>`;
            display = document.getElementById('gemHltbDisplay');
        }

        if (!display || !savedDiv) return;

        if (game.playtime_estimate) {
            // Parse playtime string into tabular format
            const parts = game.playtime_estimate.split(' | ');
            const times = { main: '--', extras: '--', complete: '--' };

            parts.forEach(part => {
                const [key, val] = part.split(': ');
                if (key === 'Average') times.average = val;
                else if (key === 'Main') times.main = val;
                else if (key === 'Main+Extras') times.extras = val;
                else if (key === '100%') times.complete = val;
            });

            // Build match header if available
            let matchHeader = '';
            if (game.hltb_match_name) {
                const confidence = game.hltb_match_confidence ? Math.min(Math.round(game.hltb_match_confidence * 100), 100) : null;
                matchHeader = `
                    <div class="hltb-match-header">
                        <span class="hltb-match-title">${escapeHtml(game.hltb_match_name)}</span>
                        ${game.hltb_match_platform ? `<span class="hltb-match-platform">${escapeHtml(game.hltb_match_platform)}</span>` : ''}
                        ${confidence ? `<span class="hltb-match-confidence">${escapeHtml(t('{confidence}% match', {confidence: confidence}))}</span>` : ''}
                    </div>`;
            }

            display.innerHTML = `
                ${matchHeader}
                ${HLTBManager.timeRowsHtml({average: times.average, main_story: times.main,
                    main_extra: times.extras, completionist: times.complete})}
                ${playTimeSourceHtml(game.playtime_source, game.playtime_reports)}`;
            savedDiv.style.display = 'block';
        } else {
            display.innerHTML = `<div class="hltb-empty">${escapeHtml(t('No playtime data'))}</div>`;
            savedDiv.style.display = 'none';
        }
    },

    /**
     * Update game completion status
     */
    updateCompletion() {
        if (!this.currentData) return;

        const status = document.getElementById('gemCompletionStatus').value;

        API.post(`/api/game/${this.currentData.id}/completion`, { status: status })
        .then(data => {
            if (data.success) {
                // Update cached game data
                this.currentData.completion_status = status;
                GameDetailModal.cache.set(this.currentData.id, this.currentData);

                // Update the detail modal display
                const completionEl = document.getElementById('gdmCompletion');
                const html = completionBadgeHtml(status);
                if (html) completionEl.innerHTML = html;
                completionEl.style.display = html ? 'block' : 'none';

                // Update the game card completion badge
                const card = document.querySelector(`.game-card-new[data-game-id="${this.currentData.id}"]`);
                if (card) {
                    const badgeContainer = card.querySelector('.rating-badges');
                    let completionBadge = card.querySelector('.game-badge.completion');
                    const badge = completionCardBadge(status);

                    if (badge) {
                        if (completionBadge) {
                            completionBadge.className = badge.className;
                            completionBadge.textContent = badge.text;
                        } else if (badgeContainer) {
                            completionBadge = document.createElement('span');
                            completionBadge.className = badge.className;
                            completionBadge.title = badge.title;
                            completionBadge.textContent = badge.text;
                            badgeContainer.insertBefore(completionBadge, badgeContainer.firstChild);
                        }
                    } else if (completionBadge) {
                        completionBadge.remove();
                    }
                }
            } else {
                const _ei = typeof getThemedIcon === 'function' ? getThemedIcon('error') : '❌';
                showModal(_ei + ' ' + t('Update Failed'), t('Failed to update completion status: {error}', {error: data.error || t('Unknown error')}));
            }
        })
        .catch(err => {
            const _ei = typeof getThemedIcon === 'function' ? getThemedIcon('error') : '❌';
            if (err.data) {
                showModal(_ei + ' ' + t('Update Failed'), t('Failed to update completion status: {error}', {error: err.message}));
            } else {
                showModal(_ei + ' ' + t('Error'), t('Error updating completion status'));
            }
        });
    },

    // =========================================================================
    // TAG PICKERS
    // =========================================================================
    // The seven pickers (genre, modes, save type, controller, game structure,
    // perspective, dimension) are one TagPicker each; their methods are made
    // from TAG_KINDS below the object: load<Group>Dropdown, update<Group>Dropdown,
    // init<Group>Tags, add<One>, remove<One>. A new picker is a new TAG_KINDS row.

    _createTag(container, className, value, onRemove) {
        TagPicker.chip(container, className, value, onRemove);
    },

    // =========================================================================
    // CAMPAIGN TOGGLE
    // =========================================================================

    initCampaignToggle(value) {
        const toggle = document.getElementById('gemCampaignToggle');
        const hidden = document.getElementById('gemCampaign');
        const label = document.getElementById('gemCampaignLabel');

        hidden.value = value || '';

        if (value === 'Yes' || value === '1' || value === 1) {
            toggle.checked = true;
            toggle.indeterminate = false;
            label.textContent = t('Yes');
        } else if (value === 'No' || value === '0' || value === 0) {
            toggle.checked = false;
            toggle.indeterminate = false;
            label.textContent = t('No');
        } else {
            toggle.checked = false;
            toggle.indeterminate = true;
            label.textContent = t('Unknown');
        }
    },

    updateCampaignLabel() {
        const toggle = document.getElementById('gemCampaignToggle');
        const hidden = document.getElementById('gemCampaign');
        const label = document.getElementById('gemCampaignLabel');

        if (toggle.indeterminate) {
            // First click from indeterminate goes to checked
            toggle.indeterminate = false;
            toggle.checked = true;
        }

        if (toggle.checked) {
            hidden.value = 'Yes';
            label.textContent = t('Yes');
        } else {
            hidden.value = 'No';
            label.textContent = t('No');
        }
    },

    // =========================================================================
    // EXCLUSIVE TOGGLE (Platform Availability)
    // =========================================================================

    initExclusiveToggle(otherPlatforms) {
        const toggle = document.getElementById('gemExclusiveToggle');
        const label = document.getElementById('gemExclusiveLabel');
        const input = document.getElementById('gemOtherPlatforms');

        // Check if game is exclusive (no other platforms or "Exclusive")
        const isExclusive = !otherPlatforms || otherPlatforms.toLowerCase() === 'exclusive';
        // A blank value is unknown, not exclusive: it stays blank on save
        // until the user flips the switch.
        this._otherPlatformsUnknown = !otherPlatforms;

        toggle.checked = isExclusive;
        label.textContent = isExclusive ? t('Exclusive') : t('Multi-platform');
        input.style.display = isExclusive ? 'none' : 'block';
        input.value = isExclusive ? '' : otherPlatforms;
    },

    updateExclusiveToggle() {
        const toggle = document.getElementById('gemExclusiveToggle');
        const label = document.getElementById('gemExclusiveLabel');
        const input = document.getElementById('gemOtherPlatforms');

        this._otherPlatformsUnknown = false;
        if (toggle.checked) {
            label.textContent = t('Exclusive');
            input.style.display = 'none';
        } else {
            label.textContent = t('Multi-platform');
            input.style.display = 'block';
        }
    },

    getOtherPlatformsValue() {
        const toggle = document.getElementById('gemExclusiveToggle');
        if (toggle.checked) {
            return this._otherPlatformsUnknown ? '' : 'Exclusive';
        }
        return document.getElementById('gemOtherPlatforms').value.trim();
    },

    // =========================================================================
    // FRANCHISE / SERIES TOGGLE
    // =========================================================================

    initFranchiseToggle(franchise) {
        const toggle = document.getElementById('gemFranchiseToggle');
        const label = document.getElementById('gemFranchiseLabel');
        const input = document.getElementById('gemFranchise');

        if (!toggle || !input) return;

        const isStandalone = !franchise || franchise.toLowerCase() === 'standalone';

        toggle.checked = isStandalone;
        label.textContent = isStandalone ? t('Standalone') : t('Part of a Series');
        input.style.display = isStandalone ? 'none' : 'block';
        if (isStandalone) input.value = '';
    },

    updateFranchiseToggle() {
        const toggle = document.getElementById('gemFranchiseToggle');
        const label = document.getElementById('gemFranchiseLabel');
        const input = document.getElementById('gemFranchise');

        if (toggle.checked) {
            label.textContent = t('Standalone');
            input.style.display = 'none';
            input.value = '';
        } else {
            label.textContent = t('Part of a Series');
            input.style.display = 'block';
        }
    },
};

// The pop-up's seven pickers, as the methods its markup and tests name:
// load<Group>Dropdown, update<Group>Dropdown, init<Group>Tags, add<One>, remove<One>.
for (const kind of TAG_KINDS) {
    const picker = () => TagPicker.forModal(kind.key);
    GameEditModal['load' + kind.group + 'Dropdown'] = function (systemId) {
        const abort = this._dropdownAbortController;
        return picker().load({signal: abort ? abort.signal : undefined, systemId});
    };
    GameEditModal['update' + kind.group + 'Dropdown'] = () => picker().refreshDropdown();
    GameEditModal['init' + kind.group + 'Tags'] = (valueString) => picker().init(valueString);
    GameEditModal['add' + kind.one] = (value) => picker().add(value);
    GameEditModal['remove' + kind.one] = (value) => picker().remove(value);
}

// =============================================================================
// KEYBOARD AND BFCACHE SUPPORT
// =============================================================================

// Pass 36.8 — arrow keys for the lightbox now route through
// ModalFocusTrap's onArrowLeft/onArrowRight callbacks (wired in
// openLightbox()). The standalone document-level keydown handler that
// used to live here has been removed.

window.addEventListener('pageshow', function(event) {
    if (event.persisted) {
        GameDetailModal.clearCache();
    }
});

// =============================================================================
// REGISTER WITH RETRODB NAMESPACE
// =============================================================================

RetroDB.GameDetailModal = GameDetailModal;
RetroDB.GameEditModal = GameEditModal;
RetroDB.HLTBManager = HLTBManager;
RetroDB.gameDetailUrl = gameDetailUrl;
RetroDB.saveGameNavContext = saveGameNavContext;

// =============================================================================
// LEGACY FUNCTION EXPORTS (Backward Compatibility)
// =============================================================================

// Game Detail Modal

window.rpcs3CompatBadgeHtml = rpcs3CompatBadgeHtml;
window.RATING_COLUMNS = RATING_COLUMNS;
window.scoreBadgeClass = scoreBadgeClass;
window.achievementBadgeHtml = achievementBadgeHtml;
window.trophyBadgesHtml = trophyBadgesHtml;
window.ageRatingBadgesHtml = ageRatingBadgesHtml;
window.completionCardBadge = completionCardBadge;
window.openGameDetailModal = (gameId) => GameDetailModal.open(gameId);
window.closeGameDetailModal = () => GameDetailModal.close();

// HLTB Manager
window.HLTBManager = HLTBManager;

// Game Edit Modal

window.openGameEditModal = () => GameEditModal.open();
window.switchEditTab = (tabId) => GameEditModal.switchTab(tabId);
window.generateModalSortTitle = () => GameEditModal.generateSortTitle();
window.saveGameEdits = () => GameEditModal.save();
window.closeGameEditModal = () => GameEditModal.close();
window.updateGameCompletion = () => GameEditModal.updateCompletion();

// HLTB modal functions
window.lookupHltbFromModal = () => HLTBManager.lookup(GameEditModal.hltbContext);
window.saveHltbFromModal = () => HLTBManager.save(GameEditModal.hltbContext);
window.cancelHltbFromModal = () => HLTBManager.cancel(GameEditModal.hltbContext);
window.clearHltbFromModal = () => HLTBManager.clear(GameEditModal.hltbContext);

// Genre tag functions
window.addModalGenre = (g) => GameEditModal.addGenre(g);

// Modes tag functions
window.addModalMode = (m) => GameEditModal.addMode(m);

// Save type tag functions
window.addModalSaveType = (t) => GameEditModal.addSaveType(t);

// Controller tag functions
window.addModalController = (c) => GameEditModal.addController(c);

// Campaign toggle functions
window.updateModalCampaignLabel = () => GameEditModal.updateCampaignLabel();

// Exclusive toggle functions
window.updateModalExclusiveToggle = () => GameEditModal.updateExclusiveToggle();
window.getOtherPlatformsValue = () => GameEditModal.getOtherPlatformsValue();
window.updateGemFranchiseToggle = () => GameEditModal.updateFranchiseToggle();

// Game structure tag system
window.addModalGameStructure = (v) => GameEditModal.addGameStructure(v);

// Perspective tag system
window.addModalPerspective = (v) => GameEditModal.addPerspective(v);

// Dimension tag system
window.addModalDimension = (v) => GameEditModal.addDimension(v);

// Format helper

// Clear modal cache on page unload to free memory
window.addEventListener('beforeunload', () => {
    GameDetailModal.cache.clear();
});

// Export for ES modules if needed
window.GameDetailModal = GameDetailModal;
window.GameEditModal = GameEditModal;

// =========================================================================
// DATE INPUT MASK & VALIDATION
// =========================================================================

/**
 * Initialize a date text input with auto-formatting and validation.
 * - Auto-inserts - after YYYY and MM when only digits are typed
 * - On blur, pads a one-digit month or day; the server judges the date
 * - Stops a form submit on a date that does not exist, unless it is the value
 *   the page was served with (PASS-59-812)
 * - Syncs with a companion hidden date picker if present
 * @param {string} textId - ID of the text input
 * @param {string} [pickerId] - ID of the hidden date picker input
 */
window.initDateMask = function(textId, pickerId) {
    const input = document.getElementById(textId);
    if (!input) return;

    // The server refuses an impossible date and redirects, losing the other
    // edits, so the browser stops the submit first. The stored value sent back
    // untouched is accepted there, so neither check applies to it here.
    const pattern = input.getAttribute('pattern');
    const check = () => {
        const stored = input.value === input.defaultValue;
        if (pattern) {
            if (stored) input.removeAttribute('pattern');
            else input.setAttribute('pattern', pattern);
        }
        const m = input.value.match(/^(\d{4})(?:[-/](\d{1,2})(?:[-/](\d{1,2}))?)?$/);
        let real = true;
        if (m && !stored) {
            const [, year, month, day] = m.map(part => Number(part ?? 1));
            const date = new Date(0);
            date.setUTCFullYear(year, month - 1, day);
            real = year > 0 && date.getUTCMonth() === month - 1 && date.getUTCDate() === day;
        }
        input.setCustomValidity(real ? '' : t('That date does not exist.'));
    };

    // Auto-format: insert the hyphen a digit would overrun, keeping the ones
    // typed. Anything else is left as typed, for the save to refuse
    // (PASS-59-812).
    const format = () => {
        if (/[^\d\-/]/.test(input.value)) return;
        const parts = input.value.split(/[-/]/);
        const widths = [4, 2, 2];
        for (let i = 0; i < parts.length && i < widths.length - 1; i++) {
            if (parts[i].length > widths[i]) {
                parts.splice(i, 1, parts[i].slice(0, widths[i]), parts[i].slice(widths[i]));
            }
        }
        const joined = parts.join('-');
        if (joined !== input.value) input.value = joined;
    };
    input.addEventListener('input', () => {
        format();
        check();
    });

    // Blur: write a real date out in full. A year, or a year and month, is
    // kept: scrapers store one when that is all a source knows (PASS-59-164).
    // Anything else stays, so the save refuses it with a message instead of
    // reading an emptied box as "clear the date".
    input.addEventListener('blur', function() {
        const m = this.value.match(/^(\d{4})(?:-(\d{1,2})(?:-(\d{1,2}))?)?$/);
        if (!m) return;
        this.value = m.slice(1).filter(Boolean)
            .map(part => part.padStart(2, '0')).join('-');
        check();
    });

    // Sync hidden date picker → text field (picker returns YYYY-MM-DD natively)
    if (pickerId) {
        const picker = document.getElementById(pickerId);
        if (picker) {
            picker.addEventListener('change', function() {
                input.value = this.value;
                check();
            });
        }
    }
    check();
};

// Init modal date input (deferred — script loads in <head> before modal DOM exists)
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function() {
        initDateMask('gemReleaseDate', 'gemReleaseDatePicker');
    });
} else {
    initDateMask('gemReleaseDate', 'gemReleaseDatePicker');
}

// =============================================================================
// AI FILL
// =============================================================================

/**
 * Trigger AI metadata fill for the currently open game detail modal.
 * POSTs to /api/game/{id}/ai-fill, refreshes modal on success.
 */
window.triggerAiFill = function() {
    const gameId = GameDetailModal.currentId;
    if (!gameId) return;

    const btn = document.getElementById('gdmAiFill');
    if (!btn) return;

    // Loading state
    const originalHtml = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<span class="btn-icon">⏳</span> Filling...';

    API.post(`/api/game/${gameId}/ai-fill`)
        .then(data => {
            if (data.success) {
                const count = data.filled_count || 0;
                if (count > 0) {
                    showNotification(t('Fields the AI filled ({count}): {fields}', {count: count, fields: data.filled_fields.join(', ')}), 'success');
                    // Clear cache and refresh modal
                    GameDetailModal.cache.delete(gameId);
                    // Only if the modal still shows this game: the fill can
                    // finish after the user closed it or opened another.
                    if (GameDetailModal.currentId === gameId) GameDetailModal.open(gameId);
                    // Refresh the game card in the list page
                    if (typeof AllGamesController !== 'undefined' && AllGamesController.refreshCards) {
                        AllGamesController.refreshCards(gameId);
                    }
                } else {
                    showNotification(t('AI found no missing fields to fill'), 'info');
                }
            } else {
                showNotification(data.error || t('AI fill failed'), 'error');
            }
        })
        .catch(err => {
            showNotification(t('AI fill request failed: {error}', {error: err.message}), 'error');
        })
        .finally(() => {
            btn.disabled = false;
            btn.innerHTML = originalHtml;
        });
};
