/**
 * RetroDB All-Games Controller
 * API-driven game list with infinite scroll.
 * Used by both /games (all games) and /system/<id> (per-system) pages.
 * Version: 2.2.0
 */

const AllGamesController = (function() {
    'use strict';

    // =========================================================================
    // STATE
    // =========================================================================
    let currentPage = 0;
    let totalFiltered = 0;
    let loadedCount = 0;
    let isLoading = false;
    let hasMore = true;
    const PER_PAGE = 100;
    const ALPHABET_MIN_GAMES = 30;  // fewer games → no A–Z strip

    // Current filters (sent as query params)
    let filters = {};

    // Exclude filters (sent as not_* query params)
    let excludeFilters = {};

    // PASS-53-11 — these filters hold a list of values (any of them
    // matches); MULTI_FILTER_FIELDS in services/game_query.py.
    const MULTI_FIELDS = ['genre', 'franchise', 'developer', 'publisher', 'modes', 'perspective', 'dimension', 'arcade_category'];

    // PASS-59-299 — "Nintendo Co., Ltd." is one company: a suffix after a comma
    // stays with the name before it. Kept in step with _COMPANY_SUFFIX in
    // services/normalization.py.
    const COMPANY_SUFFIX = /^(?:ltd|limited|inc|incorporated|co|corp|corporation|llc|l\.l\.c|plc|gmbh|ag|s\.?a|s\.?a\.?s|s\.?l|s\.?r\.?l|b\.?v|n\.?v|pty|k\.?k|oy|ab)\.?$/i;

    // A comma inside () or [] is part of the name: "Majesco (licensed from
    // Konami, Disney)" (PASS-59-301). Same rule as _split_outside_brackets.
    function splitOutsideBrackets(text) {
        const parts = [];
        let start = 0, depth = 0;
        for (let i = 0; i < text.length; i++) {
            const ch = text[i];
            if (ch === '(' || ch === '[') depth++;
            else if (ch === ')' || ch === ']') depth = Math.max(depth - 1, 0);
            else if (ch === ',' && depth === 0) { parts.push(text.slice(start, i)); start = i + 1; }
        }
        parts.push(text.slice(start));
        return parts;
    }

    function firstCompany(text) {
        const parts = splitOutsideBrackets(text).map(p => p.trim()).filter(p => p);
        let name = parts[0] || '';
        for (const part of parts.slice(1)) {
            if (!COMPANY_SUFFIX.test(part)) break;
            name += ', ' + part;
        }
        return name;
    }
    const isMulti = type => MULTI_FIELDS.includes(type);
    // A filter value as a list; a single value saved by an older build
    // becomes a one-item list.
    const asList = v => (Array.isArray(v) ? v : (v ? [v] : []));

    // Ticks in the open filter window, per mode, kept until Apply.
    let pendingPicks = null;  // {include: Set, exclude: Set}

    // PASS-53-2 — sort order (a GAME_SORTS key in services/game_query.py).
    // Kept apart from `filters` so Clear filters leaves it alone.
    let sortOrder = 'name';

    // Filter modal mode: false = IS (include), true = IS NOT (exclude)
    let filterModalExcludeMode = false;

    // Current filter type open in the modal (for mode toggle callback)
    let currentFilterType = null;

    // Configuration (set via init)
    let cfg = {
        systemId: null,         // Lock to a specific system (null = all systems)
        showSystemBadge: true,  // Show system badge on cards
        pageKey: 'retrodb_all_games_api',  // sessionStorage key for state persistence
    };

    // Letter navigation state (scroll-to, not a filter)
    let activeLetterJump = null;

    // Bulk selection
    let bulkMode = false;
    const selectedGames = new Set();

    // Infinite scroll observer
    let scrollObserver = null;

    // Debounce timer for search
    let searchTimeout = null;

    // AbortController for cancelling stale fetch requests
    let currentFetchController = null;

    // =========================================================================
    // RATING SYSTEM HELPERS
    // =========================================================================

    // Map system key → db_column (API property name)
    const _RATING_COLUMNS = {
        esrb: 'esrb_rating', pegi: 'pegi_rating', cero: 'cero_rating',
        usk: 'usk_rating', acb: 'acb_rating', fpb: 'fpb_rating',
        grac: 'grac_rating', classind: 'classind_rating', china: 'china_rating'
    };

    /**
     * Get the preferred rating for a game, cross-mapping if needed.
     * @param {Object} game - Game object from API
     * @returns {Object|null} {system, value, image, crossmapped} or null
     */
    function _getPreferredRating(game) {
        const pref = window.PREFERRED_RATING_SYSTEM || 'esrb';
        const imgMap = window.RATING_IMAGE_MAP || {};
        const keys = window.RATING_SYSTEM_KEYS || Object.keys(_RATING_COLUMNS);

        // Direct value in preferred system
        const prefCol = _RATING_COLUMNS[pref];
        if (prefCol && game[prefCol]) {
            return {
                system: pref,
                value: game[prefCol],
                image: imgMap[`${pref}:${game[prefCol]}`] || '',
                crossmapped: false
            };
        }

        // Cross-map from any available rating
        const r2t = window.RATING_TO_TIER || {};
        const t2r = window.TIER_TO_RATING || {};
        for (const sysKey of keys) {
            if (sysKey === pref) continue;
            const col = _RATING_COLUMNS[sysKey];
            const val = game[col];
            if (val) {
                const tier = r2t[`${sysKey}:${val}`];
                if (tier !== undefined) {
                    const mapped = t2r[`${pref}:${tier}`];
                    if (mapped) {
                        return {
                            system: pref,
                            value: mapped,
                            image: imgMap[`${pref}:${mapped}`] || '',
                            crossmapped: true
                        };
                    }
                }
            }
        }
        return null;
    }

    /**
     * Get all direct (non-cross-mapped) ratings for a game (admin view).
     * @param {Object} game - Game object from API
     * @returns {Array} Array of {system, value, image} objects
     */
    function _getAllRatings(game) {
        const imgMap = window.RATING_IMAGE_MAP || {};
        const keys = window.RATING_SYSTEM_KEYS || Object.keys(_RATING_COLUMNS);
        const names = window.RATING_SYSTEM_NAMES || {};
        const ratings = [];
        for (const sysKey of keys) {
            const col = _RATING_COLUMNS[sysKey];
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

    // =========================================================================
    // LETTER NAVIGATION HELPER
    // =========================================================================

    /** Clear any active letter jump (called when other filters change) */
    function clearLetterJump() {
        if (activeLetterJump) {
            activeLetterJump = null;
            delete filters.letter;
            document.querySelectorAll('.alphabet-btn.active').forEach(b => b.classList.remove('active'));
        }
    }

    // =========================================================================
    // INITIALIZATION
    // =========================================================================

    function init(config) {
        config = config || {};
        cfg.systemId = config.systemId || null;
        cfg.showSystemBadge = config.showSystemBadge !== undefined ? config.showSystemBadge : true;
        cfg.pageKey = config.pageKey || 'retrodb_all_games_api';

        // When locked to a system, always include system filter
        if (cfg.systemId) {
            filters.system = cfg.systemId;
        }

        // Init shared controllers from game-list.js
        FanartController.init();
        BackToTopController.init();

        // Delegated event listeners on game grid (replaces per-card inline handlers)
        const grid = document.getElementById('gamesGrid');
        if (grid) {
            // Click → open game detail modal
            grid.addEventListener('click', (e) => {
                if (e.target.closest('.bulk-select-checkbox') || e.target.closest('.meta-clickable')) return;
                const card = e.target.closest('.game-card-new');
                if (card) openGameDetailModal(parseInt(card.dataset.gameId));
            });
            // Mouseover → show fanart (bubbles, so no capture needed)
            grid.addEventListener('mouseover', (e) => {
                const wrapper = e.target.closest && e.target.closest('.game-card-wrapper');
                if (!wrapper) return;
                const fanart = wrapper.dataset.fanart;
                if (fanart && window.showFanart) window.showFanart(fanart);
            });
            // Mouseout → hide fanart only when truly leaving the card
            grid.addEventListener('mouseout', (e) => {
                const wrapper = e.target.closest && e.target.closest('.game-card-wrapper');
                if (!wrapper) return;
                const related = e.relatedTarget;
                if (!related || !wrapper.contains(related)) {
                    if (window.hideFanart) window.hideFanart();
                }
            });
        }

        // Setup search
        const searchInput = document.getElementById('gameSearch');
        if (searchInput) {
            searchInput.addEventListener('input', function() {
                clearTimeout(searchTimeout);
                searchTimeout = setTimeout(() => {
                    clearLetterJump();
                    const val = searchInput.value.trim();
                    if (val) filters.search = val;
                    else delete filters.search;
                    resetAndFetch();
                }, 300);
            });
        }

        // System dropdown (only present on all-games page)
        const sysFilter = document.getElementById('systemFilter');
        if (sysFilter) {
            sysFilter.addEventListener('change', () => {
                clearLetterJump();
                if (sysFilter.value) filters.system = sysFilter.value;
                else delete filters.system;
                resetAndFetch();
            });
        }

        // System type dropdown (only present on all-games page)
        const typeFilter = document.getElementById('systemTypeFilter');
        if (typeFilter) {
            typeFilter.addEventListener('change', () => {
                clearLetterJump();
                if (typeFilter.value) filters.system_type = typeFilter.value;
                else delete filters.system_type;
                resetAndFetch();
            });
        }

        const sortSelect = document.getElementById('gamesSort');
        if (sortSelect) {
            sortSelect.addEventListener('change', () => {
                clearLetterJump();
                sortOrder = sortSelect.value;
                updateAlphabetVisibility();
                resetAndFetch();
            });
        }

        // Alphabet nav
        setupAlphabetNav();

        // Setup infinite scroll
        setupInfiniteScroll();

        // ?q= comes from the global search's "See all results" (PASS-53-1):
        // a fresh search replaces the saved filters, which could hide its
        // results. The parameter is then dropped so a reload restores state.
        // ?no_boxart=1 comes from the dashboard's Quick Fixes (PASS-59-284),
        // and replaces the saved filters the same way.
        const urlParams = new URLSearchParams(window.location.search);
        const urlSearch = (urlParams.get('q') || '').trim();
        if (urlSearch && searchInput) {
            filters.search = urlSearch;
            searchInput.value = urlSearch;
            history.replaceState(null, '', window.location.pathname);
            keepSavedSort();
            saveState();
        } else if (urlParams.get('no_boxart') === '1') {
            for (const k of Object.keys(filters)) delete filters[k];
            for (const k of Object.keys(excludeFilters)) delete excludeFilters[k];
            filters.no_boxart = '1';
            history.replaceState(null, '', window.location.pathname);
            keepSavedSort();
            saveState();
        } else {
            restoreState();
        }
        // Sets Clear's enabled state from `filters`; a browser can restore
        // a stale `disabled` on reload, so the markup's value is not trusted.
        updateFilterDisplay();

        // Load first page
        fetchGames(1, false);
    }

    // =========================================================================
    // DATA FETCHING
    // =========================================================================

    /** The filters as query params; a list becomes a repeated param
     *  (?genre=A&genre=B), since a value may itself contain a comma. */
    function filterParams() {
        const params = new URLSearchParams();
        const add = (prefix, store) => {
            for (const [k, v] of Object.entries(store)) {
                for (const one of asList(v)) params.append(prefix + k, one);
            }
        };
        add('', filters);
        add('not_', excludeFilters);
        return params;
    }

    function buildQueryString(page) {
        const params = filterParams();
        params.set('page', page);
        params.set('per_page', PER_PAGE);
        if (sortOrder !== 'name') params.set('sort', sortOrder);
        return params.toString();
    }

    /** The A–Z strip jumps through a name-ordered grid, so under any other
     *  sort it greys out in place (PASS-59-158: nothing moves). */
    function updateAlphabetVisibility() {
        const nav = document.getElementById('alphabetNav');
        if (!nav) return;
        const off = sortOrder !== 'name';
        nav.inert = off;
        nav.classList.toggle('is-disabled', off);
    }

    /** Phone layout: the filter buttons fold behind one Filters button and
     *  open over the page, not into it. */
    function toggleFilterButtons(open) {
        const bar = document.querySelector('.filter-bar-new');
        const btn = document.getElementById('filtersToggleBtn');
        if (!bar) return;
        const isOpen = typeof open === 'boolean' ? open : !bar.classList.contains('filters-open');
        bar.classList.toggle('filters-open', isOpen);
        btn?.setAttribute('aria-expanded', String(isOpen));
    }

    /** Show the "no games" panel, or hide it (show=false). Called only
     *  once a fresh fetch has finished, never while one is in flight. */
    function setEmptyState(show) {
        const panel = document.getElementById('gamesEmpty');
        if (!panel) return;
        panel.style.display = show ? '' : 'none';
        if (!show) return;
        const filtered = hasActiveFilters();
        document.getElementById('gamesEmptyFiltered').style.display = filtered ? '' : 'none';
        document.getElementById('gamesEmptyNone').style.display = filtered ? 'none' : '';
        document.getElementById('gamesEmptyClear').style.display = filtered ? '' : 'none';
    }

    async function fetchGames(page, append) {
        // For infinite scroll (append), skip if already loading to prevent duplicate pages
        if (append && isLoading) return;

        // For fresh fetches (non-append), cancel any in-flight request so the
        // new filter/search always takes effect (prevents "stuck" results)
        if (!append && currentFetchController) {
            currentFetchController.abort();
        }

        isLoading = true;
        const controller = new AbortController();
        currentFetchController = controller;

        const loadingEl = document.getElementById('gamesLoading');
        if (!append && loadingEl) loadingEl.style.display = '';

        try {
            const qs = buildQueryString(page);
            // A signal of our own turns off API's 30 s timeout, so add it back:
            // a hung server would otherwise leave the spinner up for good.
            const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(30000)]);
            const data = await API.get(`/api/games?${qs}`, { signal });

            if (data.error) throw new Error(data.error);

            currentPage = data.page;
            totalFiltered = data.total;
            hasMore = data.has_more;

            // The game page's Previous / Next links step through this list.
            if (!append) {
                const navParams = filterParams();
                if (sortOrder !== 'name') navParams.set('sort', sortOrder);
                window.RetroDB?.saveGameNavContext?.(cfg.systemId, navParams);
            }

            renderGames(data.games, append);
            if (!append) setEmptyState(data.total === 0);
            loadedCount = append
                ? loadedCount + data.games.length
                : data.games.length;

            updateCounts();

            // Re-observe the trigger for next page
            observeTrigger();
        } catch (err) {
            if (err.name === 'AbortError') return; // Cancelled by newer request
            console.error('Failed to fetch games:', err);
            showNotification(t('Could not load the games. Try again.'), 'error');
        } finally {
            // Only clear loading state if this is still the active request
            if (currentFetchController === controller) {
                isLoading = false;
                currentFetchController = null;
                if (loadingEl) loadingEl.style.display = 'none';
            }
        }
    }

    function resetAndFetch() {
        currentPage = 0;
        loadedCount = 0;
        hasMore = true;
        const grid = document.getElementById('gamesGrid');
        if (grid) grid.innerHTML = '';
        setEmptyState(false);
        fetchGames(1, false);
        saveState();
        updateFilterDisplay();
    }

    // =========================================================================
    // RENDERING
    // =========================================================================

    function renderGames(games, append) {
        const grid = document.getElementById('gamesGrid');
        if (!grid) return;

        if (!append) grid.innerHTML = '';

        const fragment = document.createDocumentFragment();
        const newWrappers = [];
        games.forEach(game => {
            const wrapper = renderGameCard(game);
            newWrappers.push(wrapper);
            fragment.appendChild(wrapper);
        });
        grid.appendChild(fragment);

        // Masonry: measure card heights and assign explicit grid positions
        requestAnimationFrame(() => layoutMasonryItems(newWrappers, append));
    }

    // Masonry state
    let masonryColumnEnds = [];
    let masonryItemCount = 0;
    let _imageRelayoutTimer = null;
    let _filterBarResizeObserver = null;

    // A card can grow after it is placed: its rating icons get their size
    // as they load and wrap onto a second row, and an off-screen card is
    // only drawn once scrolled to. Waiting for every image never finished
    // (lazy box art below the fold), so the card ran over the one beneath
    // (PASS-59-323). Re-place the cards whenever one's height changes.
    // Only the cards below a grown card, in its own column, move: a full
    // re-layout of 1,600 cards took 1.4 s, this 12 ms (PASS-59-425).
    const _resizedCards = new Set();
    const _cardResizeObserver = typeof ResizeObserver === 'undefined' ? null
        : new ResizeObserver(entries => {
            entries.forEach(e => {
                const placed = e.target.dataset.masonryHeight;
                if (placed !== undefined
                    && Math.ceil(e.target.getBoundingClientRect().height) !== Number(placed)) {
                    _resizedCards.add(e.target);
                }
            });
            if (_resizedCards.size === 0) return;
            clearTimeout(_imageRelayoutTimer);
            _imageRelayoutTimer = setTimeout(() => {
                const cards = Array.from(_resizedCards);
                _resizedCards.clear();
                if (!cards.every(shiftColumnBelow)) window.relayoutMasonry();
            }, 50);
        });

    // Grow or shrink one placed card's rows and move the cards under it in
    // its column by the same amount. Cards go round the columns in page
    // order, so those are every `columns`-th card after it. False when the
    // grid is not as placed (one column, or a card out of turn): the caller
    // then re-lays out everything.
    function shiftColumnBelow(card) {
        const grid = document.getElementById('gamesGrid');
        const wrapper = card.closest('.game-card-wrapper');
        const columns = masonryColumnEnds.length;
        if (!grid || !wrapper || !card.isConnected) return true;
        if (!wrapper.style.gridColumn || columns <= 1) return false;
        const gap = 16;
        const h = Math.ceil(card.getBoundingClientRect().height);
        const start = Number(wrapper.style.gridRowStart);
        const end = Number(wrapper.style.gridRowEnd);
        const delta = (h > 0 ? h + gap : 296) - (end - start);
        card.dataset.masonryHeight = String(h);
        if (delta === 0) return true;
        const wrappers = Array.from(grid.querySelectorAll('.game-card-wrapper'));
        const index = wrappers.indexOf(wrapper);
        const column = wrapper.style.gridColumn;
        const below = [];
        for (let i = index + columns; i < wrappers.length; i += columns) {
            if (wrappers[i].style.gridColumn !== column) return false;
            below.push(wrappers[i]);
        }
        wrapper.style.gridRowEnd = String(end + delta);
        below.forEach(w => {
            w.style.gridRowStart = String(Number(w.style.gridRowStart) + delta);
            w.style.gridRowEnd = String(Number(w.style.gridRowEnd) + delta);
        });
        masonryColumnEnds[Number(column) - 1] += delta;
        return true;
    }

    function layoutMasonryItems(items, append) {
        const grid = document.getElementById('gamesGrid');
        if (!grid || items.length === 0) return;
        if (_gridResizeObserver) _gridResizeObserver.observe(grid);

        const gap = 16;
        // The computed track list includes implicit columns that the cards'
        // own inline placement created (overlapping row lines spill into
        // extra columns too), so a full layout clears it first; otherwise a
        // grid narrowed to one column still reads as two.
        if (!append) {
            if (_cardResizeObserver) _cardResizeObserver.disconnect();
            items.forEach(w => {
                w.style.gridColumn = w.style.gridRowStart = w.style.gridRowEnd = '';
            });
        }
        const columns = getComputedStyle(grid).gridTemplateColumns.split(' ').length;

        // Reset on fresh render or column count change
        if (!append || masonryColumnEnds.length !== columns) {
            masonryColumnEnds = new Array(columns).fill(1);
            masonryItemCount = 0;

            // Column count changed during append — re-layout all items
            if (append) {
                items = Array.from(grid.querySelectorAll('.game-card-wrapper'));
                masonryItemCount = 0;
            }
        }

        // One column (the phone layout): the CSS stacks the cards with
        // auto rows, which inline row lines would override, leaving a
        // row-gap per 1px line between cards.
        if (columns <= 1) {
            items.forEach(w => {
                w.style.gridColumn = w.style.gridRowStart = w.style.gridRowEnd = '';
            });
            return;
        }

        // Measure every card before placing any, so the loop forces one
        // layout rather than one per card.
        const heights = items.map(wrapper => {
            const card = wrapper.querySelector('.game-card-new');
            return card ? card.getBoundingClientRect().height : null;
        });

        items.forEach((wrapper, i) => {
            const h = heights[i];
            if (h === null) return;
            const span = h > 0 ? Math.ceil(h) + gap : 296;
            const card = wrapper.querySelector('.game-card-new');
            card.dataset.masonryHeight = String(Math.ceil(h));
            if (_cardResizeObserver) _cardResizeObserver.observe(card);

            const col = masonryItemCount % columns;
            wrapper.style.gridColumn = String(col + 1);
            wrapper.style.gridRowStart = String(masonryColumnEnds[col]);
            wrapper.style.gridRowEnd = String(masonryColumnEnds[col] + span);

            masonryColumnEnds[col] += span;
            masonryItemCount++;
        });
    }

    // A grid width change re-places every card: the old inline columns
    // would otherwise point past the grid's last column. The column count
    // can't be compared first (the implicit tracks above keep the old
    // count), so any width change re-lays out. The grid itself is observed,
    // not the window: the sidebar animates across a breakpoint, and a
    // layout taken mid-animation reads the wrong column count; the observer
    // fires every frame, so the timer settles only once the width does.
    let _resizeRelayoutTimer;
    let _observedGridWidth = null;
    const _gridResizeObserver = typeof ResizeObserver === 'undefined' ? null
        : new ResizeObserver(entries => {
            const width = Math.round(entries[0].contentRect.width);
            const first = _observedGridWidth === null;
            if (width === _observedGridWidth) return;
            _observedGridWidth = width;
            if (first) return;
            clearTimeout(_resizeRelayoutTimer);
            _resizeRelayoutTimer = setTimeout(() => window.relayoutMasonry(), 150);
        });

    // Expose a full re-layout function for external use (e.g. after card edits)
    window.relayoutMasonry = function() {
        const grid = document.getElementById('gamesGrid');
        if (!grid) return;
        const allWrappers = Array.from(grid.querySelectorAll('.game-card-wrapper'));
        masonryColumnEnds = [];
        masonryItemCount = 0;
        layoutMasonryItems(allWrappers, false);
    };

    function renderGameCard(game) {
        const prefer3d = window.PREFERRED_BOXART === '3d';
        const use3d = prefer3d && game.boxart_3d;
        const boxartToShow = use3d ? game.boxart_3d : game.boxart;
        const boxartFolder = use3d ? 'boxart_3d' : 'boxart';
        const fallbackBoxart = (use3d && game.boxart) ? game.boxart : '';

        const importSource = game.import_source;
        const isClz = importSource === 'clz';
        const isBonus = game.is_bonus_disc;

        const wrapper = document.createElement('div');
        const wrapperClasses = ['game-card-wrapper'];
        if (importSource) wrapperClasses.push(`${importSource}-import`);
        if (isBonus) wrapperClasses.push('bonus-disc');
        wrapper.className = wrapperClasses.join(' ');
        wrapper.dataset.gameId = game.id;
        wrapper.dataset.systemId = game.system_id;
        wrapper.dataset.systemFolder = game.system_folder || '';
        wrapper.dataset.systemType = game.system_type || '';
        wrapper.dataset.scraped = game.scraped ? '1' : '0';
        wrapper.dataset.clz = isClz ? '1' : '0';
        wrapper.dataset.bonusDisc = isBonus ? '1' : '0';
        wrapper.dataset.title = game.title || '';
        wrapper.dataset.sortTitle = game.sort_title || game.title || '';
        wrapper.dataset.fanart = game.fanart || '';
        wrapper.dataset.ra = game.has_retroachievements ? 'true' : 'false';

        // Boxart HTML
        let boxartHtml;
        if (boxartToShow) {
            const fallbackAttr = fallbackBoxart
                ? ` data-on-error="src" data-on-error-remove-class="boxart-3d" data-on-error-src="/static/images/boxart/${esc(encodeURIComponent(fallbackBoxart))}"`
                : ` data-on-error="hide-show-next"`;
            // Pass FU.2 — pre-computed srcset (boxart 160 w / 320 w variants
            // plus the original) shipped from build_game_card(). `sizes`
            // mirrors the card-boxart-section CSS: 100 px on the ≤768 px
            // breakpoint, 135 px above it. Falls through to the legacy
            // single-source img when the field is absent (e.g. card data
            // produced before this pass).
            const srcset = use3d ? game.boxart_3d_srcset : game.boxart_srcset;
            const responsiveAttr = srcset
                ? ` srcset="${esc(srcset)}" sizes="(max-width: 768px) 100px, 135px"`
                : '';
            boxartHtml = `
                <img src="/static/images/${boxartFolder}/${esc(encodeURIComponent(boxartToShow))}"${responsiveAttr}
                     alt="${esc(game.title)}"
                     class="game-boxart-img${use3d ? ' boxart-3d' : ''}"
                     loading="lazy"
                     decoding="async"${fallbackAttr}>
                <div class="game-boxart-placeholder" style="display: none;">
                    <span class="placeholder-icon">&#127918;</span>
                </div>`;
        } else {
            boxartHtml = `<div class="game-boxart-placeholder"><span class="placeholder-icon">&#127918;</span></div>`;
        }

        // Title badges
        let badges = '';
        if (isBonus) badges += `<span class="bonus-badge" title="${esc(t('Bonus/Extra Disc'))}">&#127873;</span>`;
        if (game.version_count > 1) {
            const versionsTitle = t('{count} regional versions', { count: game.version_count });
            badges += `<span class="versions-badge" title="${esc(versionsTitle)}" aria-label="${esc(versionsTitle)}">&#127760;${game.version_count}</span>`;
        }
        if (game.bonus_count > 0) {
            const bonusTitle = game.bonus_count === 1 ? t('Has 1 bonus disc')
                : t('Has {count} bonus discs', { count: game.bonus_count });
            badges += `<span class="has-bonus-badge" title="${esc(bonusTitle)}">&#127873;+</span>`;
        }
        if (isClz) badges += `<img class="import-badge clz-badge" src="/static/images/trophies/clz-games-web.svg" title="${esc(t('CLZ Import (No ROM file)'))}" alt="CLZ">`;
        if (importSource === 'steam') badges += `<img class="import-badge steam-badge" src="/static/images/trophies/steam.png" title="${esc(t('Steam Import'))}" alt="Steam">`;
        if (importSource === 'xbox') badges += `<img class="import-badge xbox-badge" src="/static/images/trophies/xbox.png" title="${esc(t('Xbox Import'))}" alt="Xbox">`;
        if (importSource === 'psn') badges += `<img class="import-badge psn-badge" src="/static/images/trophies/psn.png" title="${esc(t('PSN Import'))}" alt="PlayStation">`;
        if (game.has_retroachievements) badges += `<img class="import-badge ra-badge" src="/static/images/trophies/ra.webp" title="${esc(t('Has RetroAchievements'))}" alt="RetroAchievements">`;

        // Meta grid
        let metaHtml = '';
        if (game.genre) {
            const firstGenre = game.genre.split(',')[0].trim();
            metaHtml += `<div class="meta-item"><span class="meta-label">${esc(t('Genre'))}</span><button type="button" class="meta-value meta-clickable" data-on-click="AllGamesController.metaFilterClick" data-args="${actionArgs('genre', firstGenre, '$event')}" data-stop data-prevent aria-label="${esc(t('Filter by {field}: {value}', {field: t('Genre'), value: tField(firstGenre)}))}" title="${esc(t('Click to filter, Shift+click to exclude'))}">${esc(tField(firstGenre))}</button></div>`;
        }
        if (game.franchise) {
            metaHtml += `<div class="meta-item"><span class="meta-label">${esc(t('Series'))}</span><button type="button" class="meta-value meta-clickable" data-on-click="AllGamesController.metaFilterClick" data-args="${actionArgs('franchise', game.franchise, '$event')}" data-stop data-prevent aria-label="${esc(t('Filter by {field}: {value}', {field: t('Series'), value: game.franchise}))}" title="${esc(t('Click to filter, Shift+click to exclude'))}">${esc(game.franchise.substring(0, 20))}${game.franchise.length > 20 ? '...' : ''}</button></div>`;
        }
        if (game.developer) {
            const firstDev = firstCompany(game.developer);
            metaHtml += `<div class="meta-item"><span class="meta-label">${esc(t('Developer'))}</span><button type="button" class="meta-value meta-clickable" data-on-click="AllGamesController.metaFilterClick" data-args="${actionArgs('developer', firstDev, '$event')}" data-stop data-prevent aria-label="${esc(t('Filter by {field}: {value}', {field: t('Developer'), value: firstDev}))}" title="${esc(t('Click to filter, Shift+click to exclude'))}">${esc(firstDev.substring(0, 20))}${firstDev.length > 20 ? '...' : ''}</button></div>`;
        }
        if (game.publisher) {
            const firstPub = firstCompany(game.publisher);
            metaHtml += `<div class="meta-item"><span class="meta-label">${esc(t('Publisher'))}</span><button type="button" class="meta-value meta-clickable" data-on-click="AllGamesController.metaFilterClick" data-args="${actionArgs('publisher', firstPub, '$event')}" data-stop data-prevent aria-label="${esc(t('Filter by {field}: {value}', {field: t('Publisher'), value: firstPub}))}" title="${esc(t('Click to filter, Shift+click to exclude'))}">${esc(firstPub.substring(0, 20))}${firstPub.length > 20 ? '...' : ''}</button></div>`;
        }
        if (game.release_date) {
            metaHtml += `<div class="meta-item"><span class="meta-label">${esc(t('Year'))}</span><span class="meta-value">${esc(game.release_date.substring(0, 4))}</span></div>`;
        }

        // Rating badges — age ratings first so they group on their own row
        let ratingBadges = '';
        // Age rating badges — admin sees all, users see preferred only
        if (window.IS_ADMIN) {
            const allRatings = _getAllRatings(game);
            for (const r of allRatings) {
                const tooltip = `${r.name}: ${r.value}`;
                if (r.image) {
                    ratingBadges += `<span class="game-badge age-rating-badge" title="${esc(tooltip)}"><img src="/static/images/ratings/${r.image}" alt="${esc(r.value)}" class="age-rating-img"></span>`;
                } else {
                    ratingBadges += `<span class="game-badge age-rating-badge" title="${esc(tooltip)}">${esc(r.name.split(' (')[0])} ${esc(r.value)}</span>`;
                }
            }
        } else {
            const ageRating = _getPreferredRating(game);
            if (ageRating) {
                const sysName = (window.RATING_SYSTEM_NAMES || {})[ageRating.system] || ageRating.system.toUpperCase();
                const tooltip = ageRating.crossmapped
                    ? t('{system}: {value} (cross-mapped)', { system: sysName, value: ageRating.value })
                    : `${sysName}: ${ageRating.value}`;
                if (ageRating.image) {
                    ratingBadges += `<span class="game-badge age-rating-badge${ageRating.crossmapped ? ' crossmapped' : ''}" title="${esc(tooltip)}"><img src="/static/images/ratings/${ageRating.image}" alt="${esc(ageRating.value)}" class="age-rating-img"></span>`;
                } else {
                    ratingBadges += `<span class="game-badge age-rating-badge${ageRating.crossmapped ? ' crossmapped' : ''}" title="${esc(tooltip)}">${esc(sysName.split(' (')[0])} ${esc(ageRating.value)}</span>`;
                }
            }
        }
        if (game.completion_status && game.completion_status !== 'not_started') {
            const csClass = game.completion_status === '100_percent' ? 'hundred-percent' : game.completion_status.replace(/_/g, '-');
            const csLabels = { in_progress: '&#127918; ' + esc(t('In Progress')), played: '&#128377;&#65039; ' + esc(t('Played')), completed: '&#9989; ' + esc(t('Completed')), '100_percent': '&#127942; 100%' };
            ratingBadges += `<span class="game-badge completion ${csClass}" title="${esc(t('Completion status'))}">${csLabels[game.completion_status] || ''}</span>`;
        }
        if (game.critic_score) {
            const cs = Math.round(game.critic_score);
            const csClass = cs >= 75 ? 'score-good' : cs >= 50 ? 'score-mixed' : 'score-bad';
            ratingBadges += `<span class="game-badge score-badge critic-score ${csClass}" title="${esc(t('Critic Score ({count} reviews)', {count: game.critic_score_count || '?'}))}">&#11088; ${cs}</span>`;
        }
        if (game.user_score) {
            const us = Math.round(game.user_score);
            const usClass = us >= 75 ? 'score-good' : us >= 50 ? 'score-mixed' : 'score-bad';
            ratingBadges += `<span class="game-badge score-badge user-score ${usClass}" title="${esc(t('User Score ({count} ratings)', {count: game.user_score_count || '?'}))}">&#128100; ${us}</span>`;
        }
        ratingBadges += window.rpcs3CompatBadgeHtml(game.rpcs3_compat);
        if (game.achievement_total > 0 && game.achievement_earned != null) {
            const earned = game.achievement_earned;
            const pct = Math.round((earned / game.achievement_total) * 100);
            const pctClass = pct >= 100 ? 'ach-complete' : pct >= 50 ? 'ach-good' : 'ach-low';
            const srcImages = { ra: '/static/images/trophies/ra.webp', steam: '/static/images/trophies/steam.png', xbox: '/static/images/trophies/xbox.png' };
            const srcLabels = { ra: 'RetroAchievements', steam: 'Steam', xbox: 'Xbox' };
            const src = game.achievement_source || 'ra';
            const iconImg = `<img class="ach-icon" src="${srcImages[src] || srcImages.ra}" alt="${srcLabels[src] || 'Achievements'}">`;
            const label = srcLabels[src] || 'Achievements';
            ratingBadges += `<span class="game-badge achievement-progress ${src} ${pctClass}" title="${label}: ${earned}/${game.achievement_total} (${pct}%)">${iconImg} ${earned}/${game.achievement_total}<span class="ach-bar"><span class="ach-fill" style="width:${pct}%"></span></span></span>`;
        }
        if (game.psn_total > 0 && game.psn_earned != null) {
            const psnPct = game.psn_total > 0 ? Math.round((game.psn_earned / game.psn_total) * 100) : 0;
            const psnClass = psnPct >= 100 ? 'ach-complete' : psnPct >= 50 ? 'ach-good' : 'ach-low';
            ratingBadges += `<span class="game-badge achievement-progress psn ${psnClass}" title="PSN Trophies: ${game.psn_earned}/${game.psn_total} (${psnPct}%)"><img class="ach-icon" src="/static/images/trophies/platinum.png" alt="PSN"> ${game.psn_earned}/${game.psn_total}<span class="ach-bar"><span class="ach-fill" style="width:${psnPct}%"></span></span></span>`;
        }
        if (game.rpcs3_total > 0 && game.rpcs3_earned != null) {
            const rpcs3Pct = Math.round((game.rpcs3_earned / game.rpcs3_total) * 100);
            const rpcs3Class = rpcs3Pct >= 100 ? 'ach-complete' : rpcs3Pct >= 50 ? 'ach-good' : 'ach-low';
            ratingBadges += `<span class="game-badge achievement-progress rpcs3 ${rpcs3Class}" title="RPCS3 Trophies: ${game.rpcs3_earned}/${game.rpcs3_total} (${rpcs3Pct}%)"><img class="ach-icon" src="/static/images/trophies/rpcs3.png" alt="RPCS3"> ${game.rpcs3_earned}/${game.rpcs3_total}<span class="ach-bar"><span class="ach-fill" style="width:${rpcs3Pct}%"></span></span></span>`;
        }

        // PASS-59-91 §4.5 — Play from the card without opening the game page,
        // from the card's top-right corner (hidden in bulk-select mode).
        const playHtml = game.can_launch
            ? `<button type="button" class="card-play-btn" data-game-id="${game.id}"
                       data-game-title="${esc(game.title)}" data-logo="${esc(game.game_logo)}" data-fanart="${esc(game.fanart)}"
                       title="${esc(t('Play'))}" aria-label="${esc(t('Play'))}"
                       data-on-click="launchGame" data-args="${actionArgs('$this')}" data-stop data-prevent><svg viewBox="0 0 100 100" aria-hidden="true" focusable="false"><polygon points="35,24 35,76 80,50"/></svg></button>`
            : '';

        // Bulk checkbox
        const checkboxDisplay = bulkMode ? 'block' : 'none';
        const isSelected = selectedGames.has(game.id);

        // Card info section — system badge row vs title row layout
        let infoSectionHtml;
        if (cfg.showSystemBadge) {
            // All-games layout: system badge row with badges, then title
            infoSectionHtml = `
                    <div class="system-badge-row">
                        <span class="system-badge ${esc((game.system_folder || '').toLowerCase().replace(/ /g, '-'))}">${esc(game.system_name)}</span>
                        <div class="title-badges">${badges}</div>
                    </div>
                    <h3 class="game-card-title"><button type="button" class="game-card-open">${esc(game.title)}</button></h3>`;
        } else {
            // System-games layout: title row with inline badges (no system badge)
            infoSectionHtml = `
                    <div class="title-row">
                        <h3 class="game-card-title"><button type="button" class="game-card-open">${esc(game.title)}</button></h3>
                        <div class="title-badges">${badges}</div>
                    </div>`;
        }

        wrapper.innerHTML = `
            <div class="bulk-select-checkbox" style="display: ${checkboxDisplay};">
                <input type="checkbox" class="game-checkbox" aria-label="${esc(t('Select {name}', {name: game.title}))}" data-game-id="${game.id}" ${isSelected ? 'checked' : ''}
                       data-on-click="AllGamesController.toggleGameSelection" data-args="${actionArgs(game.id)}" data-stop>
            </div>
            <div class="game-card-new glass-card${playHtml ? ' has-play' : ''}"
                 data-game-id="${game.id}"
                 style="cursor: pointer;">
                <div class="card-glow"></div>
                ${playHtml}
                <div class="card-boxart-section">
                    <div class="game-card-image">${boxartHtml}</div>
                </div>
                <div class="card-info-section">
                    ${infoSectionHtml}
                    <div class="meta-grid">${metaHtml}</div>
                    <div class="rating-badges">${ratingBadges}</div>
                </div>
                <div class="scan-lines"></div>
            </div>`;

        if (isSelected) wrapper.classList.add('selected');

        return wrapper;
    }

    // =========================================================================
    // INFINITE SCROLL
    // =========================================================================

    function setupInfiniteScroll() {
        const trigger = document.getElementById('infiniteScrollTrigger');
        if (!trigger || !('IntersectionObserver' in window)) return;

        scrollObserver = new IntersectionObserver((entries) => {
            if (entries[0].isIntersecting && hasMore && !isLoading) {
                fetchGames(currentPage + 1, true);
            }
        }, { rootMargin: '600px' });
    }

    function observeTrigger() {
        const trigger = document.getElementById('infiniteScrollTrigger');
        if (!scrollObserver || !trigger) return;
        scrollObserver.disconnect();
        if (hasMore) {
            scrollObserver.observe(trigger);
        }
    }

    // =========================================================================
    // COUNTS & DISPLAY
    // =========================================================================

    function updateCounts() {
        const visibleEl = document.getElementById('visibleCount');
        const totalEl = document.getElementById('totalFilteredCount');
        if (visibleEl) visibleEl.textContent = formatNumber(loadedCount);
        if (totalEl) totalEl.textContent = formatNumber(totalFiltered);
    }

    // =========================================================================
    // FILTER HANDLERS
    // =========================================================================

    // A value is included or excluded, never both: that matches no game.
    function dropFromOther(store, type, value) {
        if (!(type in store)) return;
        const left = asList(store[type]).filter(v => v !== value);
        if (left.length && isMulti(type)) store[type] = left;
        else if (!left.length || String(store[type]) === String(value)) delete store[type];
    }

    function applyFilterDirect(type, value) {
        clearLetterJump();
        dropFromOther(excludeFilters, type, value);
        filters[type] = isMulti(type) ? [value] : value;
        resetAndFetch();
    }

    function openFilterModal(filterType) {
        toggleFilterButtons(false);
        const modal = document.getElementById('filterModal');
        const title = document.getElementById('filterModalTitle');
        const optionsEl = document.getElementById('filterOptions');
        if (!modal || !optionsEl) return;

        // Reset mode toggle state
        filterModalExcludeMode = false;
        currentFilterType = filterType;
        modal.classList.remove('exclude-mode');
        pendingPicks = isMulti(filterType)
            ? {include: new Set(asList(filters[filterType])), exclude: new Set(asList(excludeFilters[filterType]))}
            : null;
        const footer = document.getElementById('filterModalFooter');
        if (footer) footer.hidden = !pendingPicks;

        const titles = {
            genre: t('Select Genre'), franchise: t('Select Series'),
            publisher: t('Select Publisher'), developer: t('Select Developer'),
            modes: t('Select Play Mode'), perspective: t('Select Perspective'),
            dimension: t('Select Dimension'), arcade_category: t('Select Category'),
            rating: t('Select Rating'), source: t('Select Source')
        };
        if (title) title.textContent = titles[filterType] || t('Select Filter');

        // Show/hide mode toggle (not for source)
        const toggleEl = document.getElementById('filterModeToggle');
        if (toggleEl) {
            toggleEl.style.display = (filterType === 'source') ? 'none' : 'flex';
            // Reset toggle button states
            toggleEl.querySelectorAll('.filter-mode-btn').forEach(btn => {
                const on = btn.dataset.mode === 'include';
                btn.classList.toggle('active', on);
                btn.setAttribute('aria-pressed', String(on));
            });
        }

        // Special: source (include only, no exclude support)
        if (filterType === 'source') {
            optionsEl.innerHTML = `
                <button type="button" class="filter-option" data-on-click="AllGamesController.applyFilter" data-args="${actionArgs('source', 'rom')}">
                    <span class="filter-option-name">${esc(t('ROM Files'))}</span>
                </button>
                <button type="button" class="filter-option" data-on-click="AllGamesController.applyFilter" data-args="${actionArgs('source', 'clz')}">
                    <span class="filter-option-name">${esc(t('CLZ Imports'))}</span>
                </button>
                <button type="button" class="filter-option" data-on-click="AllGamesController.applyFilter" data-args="${actionArgs('source', 'steam')}">
                    <span class="filter-option-name">${esc(t('Steam Imports'))}</span>
                </button>
                <button type="button" class="filter-option" data-on-click="AllGamesController.applyFilter" data-args="${actionArgs('source', 'xbox')}">
                    <span class="filter-option-name">${esc(t('Xbox Imports'))}</span>
                </button>
                <button type="button" class="filter-option" data-on-click="AllGamesController.applyFilter" data-args="${actionArgs('source', 'psn')}">
                    <span class="filter-option-name">${esc(t('PSN Imports'))}</span>
                </button>`;
            modal.classList.add('active');
            _activateFilterModalTrap(modal);
            return;
        }

        // Special: rating — show all rating systems with subheadings
        if (filterType === 'rating') {
            const opts = window.FILTER_OPTIONS || {};
            const sysNames = window.RATING_SYSTEM_NAMES || {};
            const keys = window.RATING_SYSTEM_KEYS || Object.keys(_RATING_COLUMNS);
            let html = '';
            for (const sysKey of keys) {
                const items = opts[sysKey] || [];
                if (items.length === 0) continue;
                const label = sysNames[sysKey] || sysKey.toUpperCase();
                html += `<div class="filter-subheading">${esc(label)}</div>`;
                items.forEach(([val, cnt]) => {
                    html += `<button type="button" class="filter-option" data-on-click="AllGamesController.handleFilterOptionClick" data-args="${actionArgs('rating', val)}">${esc(val)} <span class="filter-option-count">(${formatNumber(cnt)})</span></button>`;
                });
            }
            optionsEl.innerHTML = html || `<div class="filter-empty">${esc(t('No ratings available'))}</div>`;
            modal.classList.add('active');
            _activateFilterModalTrap(modal);
            return;
        }

        // Generic: use FILTER_OPTIONS from server
        const opts = (window.FILTER_OPTIONS || {})[filterType] || [];
        if (opts.length === 0) {
            optionsEl.innerHTML = `<div class="filter-empty">${esc(t('No options available'))}</div>`;
        } else {
            optionsEl.innerHTML = opts.map(([val, cnt]) =>
                `<button type="button" class="filter-option" role="checkbox" aria-checked="false" data-value="${esc(val)}" data-on-click="AllGamesController.handleFilterOptionClick" data-args="${actionArgs(String(filterType), val)}">
                    <span class="filter-option-name">${esc(tField(val))}</span>
                    <span class="filter-option-count">(${formatNumber(cnt)})</span>
                </button>`
            ).join('');
            markPicks();
        }
        modal.classList.add('active');
        _activateFilterModalTrap(modal);
    }

    // Pass 29.3: shared helper so every openFilterModal branch activates
    // the focus trap once, idempotently. Deactivated in closeFilterModal.
    let _filterModalTrapActive = false;
    function _activateFilterModalTrap(modal) {
        if (!window.ModalFocusTrap || _filterModalTrapActive) return;
        ModalFocusTrap.activate(modal, document.activeElement, {
            onEscape: () => closeFilterModal(),
        });
        _filterModalTrapActive = true;
    }

    function closeFilterModal() {
        pendingPicks = null;  // closing without Apply drops the ticks
        const modal = document.getElementById('filterModal');
        if (modal) modal.classList.remove('active');
        // Pass 29.3: Deactivate the trap we activated in openFilterModal.
        // Safe to call even if activation never happened — deactivate()
        // pops the top of the stack and no-ops on empty.
        if (window.ModalFocusTrap && _filterModalTrapActive) {
            ModalFocusTrap.deactivate();
            _filterModalTrapActive = false;
        }
    }

    function applyFilter(type, value) {
        clearLetterJump();
        dropFromOther(excludeFilters, type, value);
        filters[type] = value;
        closeFilterModal();
        resetAndFetch();
    }

    function removeFilter(type) {
        // Don't allow removing the locked system filter
        if (type === 'system' && cfg.systemId) return;

        clearLetterJump();
        delete filters[type];
        // Also reset corresponding UI control
        if (type === 'system') {
            const el = document.getElementById('systemFilter');
            if (el) el.value = '';
        }
        if (type === 'system_type') {
            const el = document.getElementById('systemTypeFilter');
            if (el) el.value = '';
        }
        if (type === 'search') {
            const el = document.getElementById('gameSearch');
            if (el) el.value = '';
        }
        resetAndFetch();
    }

    // =========================================================================
    // EXCLUDE FILTER HANDLERS
    // =========================================================================

    /** Tick the options chosen for the window's current mode (IS / IS NOT). */
    function markPicks() {
        if (!pendingPicks) return;
        const picks = filterModalExcludeMode ? pendingPicks.exclude : pendingPicks.include;
        document.querySelectorAll('#filterOptions .filter-option[data-value]').forEach(opt => {
            opt.setAttribute('aria-checked', String(picks.has(opt.dataset.value)));
        });
    }

    /** Apply: the window's ticks replace both lists for its filter. */
    function applyFilterSelection() {
        if (!pendingPicks) return;
        const type = currentFilterType;
        for (const [store, picks] of [[filters, pendingPicks.include], [excludeFilters, pendingPicks.exclude]]) {
            if (picks.size) store[type] = [...picks];
            else delete store[type];
        }
        clearLetterJump();
        closeFilterModal();
        resetAndFetch();
    }

    /** Route modal option clicks: a multi-value filter ticks the option
     *  (a value is never both shown and hidden); others apply at once,
     *  by the current mode (IS vs IS NOT). */
    function handleFilterOptionClick(type, value) {
        if (pendingPicks) {
            const [picks, other] = filterModalExcludeMode
                ? [pendingPicks.exclude, pendingPicks.include]
                : [pendingPicks.include, pendingPicks.exclude];
            if (picks.has(value)) picks.delete(value);
            else { picks.add(value); other.delete(value); }
            markPicks();
            return;
        }
        if (filterModalExcludeMode) {
            applyExcludeFilter(type, value);
        } else {
            applyFilter(type, value);
        }
    }

    /** Toggle modal between IS (include) and IS NOT (exclude) mode */
    function setFilterMode(excludeMode) {
        filterModalExcludeMode = excludeMode;
        const modal = document.getElementById('filterModal');
        const toggleEl = document.getElementById('filterModeToggle');
        if (modal) modal.classList.toggle('exclude-mode', excludeMode);
        if (toggleEl) {
            toggleEl.querySelectorAll('.filter-mode-btn').forEach(btn => {
                const isExcludeBtn = btn.dataset.mode === 'exclude';
                const on = excludeMode ? isExcludeBtn : !isExcludeBtn;
                btn.classList.toggle('active', on);
                btn.setAttribute('aria-pressed', String(on));
            });
        }
        markPicks();
    }

    function applyExcludeFilter(type, value) {
        clearLetterJump();
        dropFromOther(filters, type, value);
        excludeFilters[type] = value;
        closeFilterModal();
        resetAndFetch();
    }

    // A card's genre / series / developer / publisher: click filters to it,
    // Shift+click excludes it.
    function metaFilterClick(type, value, event) {
        if (event.shiftKey) applyExcludeFilterDirect(type, value);
        else applyFilterDirect(type, value);
    }

    function applyExcludeFilterDirect(type, value) {
        clearLetterJump();
        dropFromOther(filters, type, value);
        excludeFilters[type] = isMulti(type) ? [value] : value;
        resetAndFetch();
    }

    function removeExcludeFilter(type) {
        clearLetterJump();
        delete excludeFilters[type];
        resetAndFetch();
    }

    /** A filter tag's ✕ on a multi-value filter drops just that value. */
    function removeFilterValue(type, value, exclude) {
        const store = exclude ? excludeFilters : filters;
        const left = asList(store[type]).filter(v => v !== value);
        if (left.length) store[type] = left;
        else delete store[type];
        clearLetterJump();
        resetAndFetch();
    }

    function clearFilters() {
        // Clear letter navigation
        activeLetterJump = null;

        // Preserve locked system filter
        const lockedSystem = cfg.systemId ? cfg.systemId : null;
        filters = {};
        excludeFilters = {};
        if (lockedSystem) filters.system = lockedSystem;

        const searchInput = document.getElementById('gameSearch');
        if (searchInput) searchInput.value = '';
        const sysFilter = document.getElementById('systemFilter');
        if (sysFilter) sysFilter.value = '';
        const typeFilter = document.getElementById('systemTypeFilter');
        if (typeFilter) typeFilter.value = '';

        // Reset RA and bonus button states
        setFilterBtnPressed(document.querySelector('.ra-filter-btn'), false);
        setFilterBtnPressed(document.querySelector('.bonus-filter-btn'), false);
        setFilterBtnPressed(document.querySelector('.unscraped-filter-btn'), false);

        // Remove active alphabet button
        document.querySelectorAll('.alphabet-btn.active').forEach(b => b.classList.remove('active'));

        resetAndFetch();
    }

    // Keep the visual state and the screen-reader state of a filter toggle together.
    function setFilterBtnPressed(btn, on) {
        if (!btn) return;
        btn.classList.toggle('active', on);
        btn.setAttribute('aria-pressed', String(on));
    }

    function toggleRAFilter() {
        clearLetterJump();
        const btn = document.querySelector('.ra-filter-btn');
        if (filters.ra_only === '1') {
            delete filters.ra_only;
            setFilterBtnPressed(btn, false);
        } else {
            filters.ra_only = '1';
            setFilterBtnPressed(btn, true);
        }
        resetAndFetch();
    }

    function toggleBonusDiscFilter() {
        clearLetterJump();
        const btn = document.querySelector('.bonus-filter-btn');
        if (filters.show_bonus === '1') {
            delete filters.show_bonus;
            setFilterBtnPressed(btn, false);
        } else {
            filters.show_bonus = '1';
            setFilterBtnPressed(btn, true);
        }
        resetAndFetch();
    }

    function toggleUnscrapedFilter() {
        clearLetterJump();
        const btn = document.querySelector('.unscraped-filter-btn');
        if (filters.unscraped === '1') {
            delete filters.unscraped;
            setFilterBtnPressed(btn, false);
        } else {
            filters.unscraped = '1';
            setFilterBtnPressed(btn, true);
        }
        resetAndFetch();
    }

    // Filters with their own toggle button (or implicit), so no tag is drawn
    function displayedFilters() {
        const hiddenKeys = ['show_bonus', 'ra_only', 'unscraped', 'letter'];
        if (cfg.systemId) hiddenKeys.push('system');
        return Object.entries(filters).filter(([k]) => !hiddenKeys.includes(k));
    }

    /** True when anything the user chose changes the grid. The letter
     *  jump counts unless `letter: false` (it is navigation, so the
     *  filter bar's Clear button ignores it). */
    function hasActiveFilters({ letter = true } = {}) {
        return displayedFilters().length > 0
            || Object.keys(excludeFilters).length > 0
            || filters.ra_only === '1' || filters.show_bonus === '1'
            || filters.unscraped === '1' || (letter && !!filters.letter);
    }

    function updateFilterDisplay() {
        const tags = document.getElementById('activeFilterTags');
        const clearBtn = document.getElementById('clearFiltersBtn');

        const displayFilters = displayedFilters();
        const displayExcludeFilters = Object.entries(excludeFilters);
        const hasAny = hasActiveFilters({ letter: false });

        // PASS-59-158 — Clear keeps its place, greyed out when there is
        // nothing to clear; the tags sit in the one-line count bar.
        if (clearBtn) clearBtn.disabled = !hasAny;

        if (tags) {
            if (hasAny) {

                const icons = {
                    system: '&#128421;&#65039;', system_type: '&#128241;', genre: '&#127917;',
                    franchise: '&#128218;', publisher: '&#127970;', developer: '&#128104;&#8205;&#128187;',
                    modes: '&#128101;', perspective: '&#128065;&#65039;', dimension: '&#128208;', arcade_category: '&#128377;&#65039;',
                    rating: '&#11088;', source: '&#128203;', no_boxart: '&#128444;&#65039;',
                    search: '&#128269;', letter: '&#128289;'
                };

                // What a single-value filter shows: a system's name, not its
                // id; the picker's own label for a type; a named source.
                const sourceLabels = {rom: t('ROM Files'), clz: t('CLZ Imports'), steam: t('Steam Imports'),
                                      xbox: t('Xbox Imports'), psn: t('PSN Imports')};
                const pickerIds = {system: 'systemFilter', system_type: 'systemTypeFilter'};
                const filterLabel = (k, v) => {
                    const picker = pickerIds[k] && document.getElementById(pickerIds[k]);
                    const opt = picker && Array.from(picker.options).find(o => o.value === String(v));
                    // The tag has its own icon: drop the option's leading emoji.
                    if (opt) return opt.textContent.replace(/^[^\p{L}\p{N}]+/u, '').trim();
                    if (k === 'source' && sourceLabels[v]) return sourceLabels[v];
                    if (k === 'no_boxart') return t('Missing box art');
                    return String(v);
                };

                // One tag per value; a multi-value filter's ✕ drops one value
                // (PASS-53-11). Exclude tags are red, with a NOT prefix.
                const tagHtml = (entries, exclude) => entries.flatMap(([k, v]) => {
                    const cls = exclude ? 'filter-tag filter-tag-exclude' : 'filter-tag';
                    const not = exclude ? `${esc(t('NOT'))} ` : '';
                    if (!isMulti(k)) {
                        const fn = exclude ? 'removeExcludeFilter' : 'removeFilter';
                        const label = filterLabel(k, v);
                        return [`<span class="${cls}">${icons[k] || ''} ${not}${esc(label)}
                            <button type="button" class="filter-tag-remove btn-bare" aria-label="${esc(t('Remove {name}', {name: label}))}" data-on-click="AllGamesController.${fn}" data-args="${actionArgs(String(k))}">&#215;</button></span>`];
                    }
                    return asList(v).map(one => `<span class="${cls}">${icons[k] || ''} ${not}${esc(tField(one))}
                        <button type="button" class="filter-tag-remove btn-bare" aria-label="${esc(t('Remove {name}', {name: tField(one)}))}" data-on-click="AllGamesController.removeFilterValue" data-args="${actionArgs(String(k), one, exclude)}">&#215;</button></span>`);
                }).join('');
                let html = tagHtml(displayFilters, false) + tagHtml(displayExcludeFilters, true);

                if (filters.ra_only === '1') {
                    html += `<span class="filter-tag ra-tag">&#127942; ${esc(t('Has Achievements'))}
                        <button type="button" class="filter-tag-remove btn-bare" aria-label="${esc(t('Remove {name}', {name: t('Has Achievements')}))}" data-on-click="AllGamesController.toggleRAFilter">&#215;</button></span>`;
                }
                if (filters.show_bonus === '1') {
                    html += `<span class="filter-tag" style="background:rgba(168,85,247,0.15);border-color:#a855f7;color:#a855f7;">
                        &#127873; ${esc(t('Showing Bonus Discs'))}
                        <button type="button" class="filter-tag-remove btn-bare" aria-label="${esc(t('Remove {name}', {name: t('Showing Bonus Discs')}))}" data-on-click="AllGamesController.toggleBonusDiscFilter">&#215;</button></span>`;
                }
                if (filters.unscraped === '1') {
                    html += `<span class="filter-tag">&#128237; ${esc(t('Unscraped'))}
                        <button type="button" class="filter-tag-remove btn-bare" aria-label="${esc(t('Remove {name}', {name: t('Unscraped')}))}" data-on-click="AllGamesController.toggleUnscrapedFilter">&#215;</button></span>`;
                }

                DOM.keepFocus(tags, () => { tags.innerHTML = html; }, document.getElementById('gameSearch'));
            } else {
                DOM.keepFocus(tags, () => { tags.innerHTML = ''; }, document.getElementById('gameSearch'));
            }
        }
    }

    // =========================================================================
    // ALPHABET NAV
    // =========================================================================

    function setupAlphabetNav() {
        const nav = document.getElementById('alphabetNav');
        if (!nav) return;

        // Only show alphabet nav when there are enough games to warrant it
        const totalGames = window.TOTAL_GAMES || 0;
        if (totalGames < ALPHABET_MIN_GAMES) {
            nav.style.display = 'none';
            return;
        }

        // Position below filter bar — use ResizeObserver to track height changes
        // (e.g. bulk mode toggle, filter tags appearing, window resize)
        const filterBar = document.querySelector('.filter-bar-new');
        if (filterBar && nav) {
            const updateNavTop = () => {
                nav.style.top = (StickyScroll.baseTop() +
                    (StickyScroll.isPinned(filterBar) ? filterBar.offsetHeight : 0)) + 'px';
            };
            requestAnimationFrame(() => {
                requestAnimationFrame(updateNavTop);
            });
            if (typeof ResizeObserver !== 'undefined') {
                if (_filterBarResizeObserver) _filterBarResizeObserver.disconnect();
                _filterBarResizeObserver = new ResizeObserver(updateNavTop);
                _filterBarResizeObserver.observe(filterBar);
            }
        }

        // Determine which letters have games (from server-provided data)
        const available = window.AVAILABLE_LETTERS || [];
        // Normalize: non-alpha first chars map to '#'
        const letterSet = new Set();
        available.forEach(l => {
            if (/^[A-Z]$/i.test(l)) letterSet.add(l.toUpperCase());
            else letterSet.add('#');
        });

        nav.querySelectorAll('.alphabet-btn').forEach(btn => {
            const letter = btn.dataset.letter;
            if (!letter) {
                // "All": undo a letter jump. A jump to a letter not yet loaded
                // filters the list to that letter, and the filter bar's Clear
                // ignores letters, so this is the way back.
                btn.addEventListener('click', () => {
                    const wasFiltered = !!filters.letter;
                    activeLetterJump = null;
                    delete filters.letter;
                    nav.querySelectorAll('.alphabet-btn.active').forEach(b => b.classList.remove('active'));
                    if (wasFiltered) resetAndFetch();
                    window.scrollTo({ top: 0, behavior: scrollMotion() });
                });
                return;
            }
            const hasGames = letterSet.size === 0 || letterSet.has(letter);

            if (hasGames) {
                btn.classList.remove('disabled');
            } else {
                btn.classList.add('disabled');
            }

            btn.addEventListener('click', () => {
                if (btn.classList.contains('disabled')) return;

                // Highlight active button
                nav.querySelectorAll('.alphabet-btn.active').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                activeLetterJump = letter;

                // Try to scroll to the first loaded card matching this letter
                const grid = document.getElementById('gamesGrid');
                if (grid) {
                    const cards = grid.querySelectorAll('.game-card-wrapper');
                    let targetCard = null;

                    for (const card of cards) {
                        const sortTitle = (card.dataset.sortTitle || card.dataset.title || '').toUpperCase();
                        if (!sortTitle) continue;
                        const firstChar = sortTitle.charAt(0);
                        const cardLetter = /[A-Z]/.test(firstChar) ? firstChar : '#';
                        if (cardLetter === letter) {
                            targetCard = card;
                            break;
                        }
                    }

                    if (targetCard) {
                        scrollToJumpTarget(targetCard);
                        return;
                    }
                }

                // Not in DOM yet — use API letter param as a transparent navigation jump
                filters.letter = letter;
                currentPage = 0;
                loadedCount = 0;
                hasMore = true;
                const gridEl = document.getElementById('gamesGrid');
                if (gridEl) gridEl.innerHTML = '';
                fetchGames(1, false).then(() => {
                    // The reload starts at this letter: bring its first game
                    // into view, unless another click came first (PASS-59-333).
                    const first = activeLetterJump === letter &&
                        document.querySelector('#gamesGrid .game-card-wrapper');
                    if (first) scrollToJumpTarget(first);
                });
                saveState();
                updateFilterDisplay();
            });
        });

        /** Scroll a card to just below the bars stuck at the top, and flash it. */
        function scrollToJumpTarget(card) {
            // baseTop: the phone's fixed header covers the top too.
            const offset = (window.StickyScroll ? StickyScroll.baseTop() : 0) +
                           (StickyScroll.isPinned(filterBar) ? filterBar.offsetHeight : 0) +
                           (nav ? nav.offsetHeight : 0) + 20;
            const targetPos = card.getBoundingClientRect().top + window.pageYOffset - offset;
            window.scrollTo({ top: targetPos, behavior: scrollMotion() });
            card.classList.add('highlight-jump');
            card.addEventListener('animationend', () => {
                card.classList.remove('highlight-jump');
            }, { once: true });
        }
    }

    // =========================================================================
    // BULK MODE
    // =========================================================================

    function toggleBulkMode() {
        bulkMode = !bulkMode;

        const btn = document.getElementById('bulkModeBtn');
        const bar = document.getElementById('bulkActionBar');
        const checkboxes = document.querySelectorAll('.bulk-select-checkbox');
        // The checkbox takes the Play button's corner while selecting.
        document.getElementById('gamesGrid')?.classList.toggle('bulk-mode', bulkMode);

        // PASS-59-158 — the Select tools live in one bar stuck to the window's
        // bottom edge, so the filter panel never changes size.
        btn?.classList.toggle('active', bulkMode);
        btn?.setAttribute('aria-pressed', String(bulkMode));
        if (bar) bar.hidden = !bulkMode;

        if (bulkMode) {
            checkboxes.forEach(cb => cb.style.display = 'block');
        } else {
            checkboxes.forEach(cb => cb.style.display = 'none');
            selectedGames.clear();
            document.querySelectorAll('.game-card-wrapper.selected').forEach(w => w.classList.remove('selected'));
            document.querySelectorAll('.game-checkbox:checked').forEach(cb => { cb.checked = false; });
            updateSelectedCount();
        }
    }

    function toggleGameSelection(gameId) {
        const wrapper = document.querySelector(`.game-card-wrapper[data-game-id="${gameId}"]`);
        if (!wrapper) return;
        const checkbox = wrapper.querySelector('.game-checkbox');

        if (selectedGames.has(gameId)) {
            selectedGames.delete(gameId);
            wrapper.classList.remove('selected');
            if (checkbox) checkbox.checked = false;
        } else {
            selectedGames.add(gameId);
            wrapper.classList.add('selected');
            if (checkbox) checkbox.checked = true;
        }
        updateSelectedCount();
    }

    async function selectAllVisible() {
        // Use the /api/games/ids endpoint to get ALL IDs matching current filters
        // (not just the ones loaded in the DOM via infinite scroll)
        try {
            const params = filterParams();

            const data = await API.get(`/api/games/ids?${params.toString()}`);

            if (data.ids) {
                // Clear current selection
                selectedGames.clear();
                document.querySelectorAll('.game-card-wrapper.selected').forEach(w => w.classList.remove('selected'));
                document.querySelectorAll('.game-checkbox:checked').forEach(cb => { cb.checked = false; });

                // Add all returned IDs
                data.ids.forEach(id => selectedGames.add(id));

                // Mark loaded cards that are in the selection
                document.querySelectorAll('.game-card-wrapper').forEach(wrapper => {
                    const gid = parseInt(wrapper.dataset.gameId);
                    if (selectedGames.has(gid)) {
                        wrapper.classList.add('selected');
                        const cb = wrapper.querySelector('.game-checkbox');
                        if (cb) cb.checked = true;
                    }
                });

                updateSelectedCount();

                if (typeof showNotification === 'function') {
                    showNotification(data.truncated
                        ? t('Selected the first {count} of {total} games. Narrow the filters to select the rest.', {count: data.ids.length, total: data.total})
                        : t('Selected {count} games across all pages', {count: data.ids.length}),
                        data.truncated ? 'warning' : 'info');
                }
            }
        } catch (err) {
            console.error('Failed to select all:', err);
            showNotification(t('Could not select the games: {error}', {error: err.message}), 'error');
        }
    }

    async function selectAllUnscraped() {
        // Use the /api/games/ids endpoint to get ALL unscraped IDs matching current filters
        try {
            const params = filterParams();
            params.set('unscraped', '1');

            const data = await API.get(`/api/games/ids?${params.toString()}`);

            if (data.ids) {
                // Clear current selection
                selectedGames.clear();
                document.querySelectorAll('.game-card-wrapper.selected').forEach(w => w.classList.remove('selected'));
                document.querySelectorAll('.game-checkbox:checked').forEach(cb => { cb.checked = false; });

                // Add all returned IDs
                data.ids.forEach(id => selectedGames.add(id));

                // Mark visible cards that are in the selection
                document.querySelectorAll('.game-card-wrapper').forEach(wrapper => {
                    const gid = parseInt(wrapper.dataset.gameId);
                    if (selectedGames.has(gid)) {
                        wrapper.classList.add('selected');
                        const cb = wrapper.querySelector('.game-checkbox');
                        if (cb) cb.checked = true;
                    }
                });

                updateSelectedCount();

                if (typeof showNotification === 'function') {
                    showNotification(data.truncated
                        ? t('Selected the first {count} of {total} games. Narrow the filters to select the rest.', {count: data.ids.length, total: data.total})
                        : t('Selected {count} unscraped games across all pages', {count: data.ids.length}),
                        data.truncated ? 'warning' : 'info');
                }
            }
        } catch (err) {
            console.error('Failed to select all unscraped:', err);
            showNotification(t('Could not select the games: {error}', {error: err.message}), 'error');
        }
    }

    function updateSelectedCount() {
        const el = document.getElementById('selectedCount');
        if (el) el.textContent = selectedGames.size;
        const editEl = document.getElementById('selectedEditCount');
        if (editEl) editEl.textContent = selectedGames.size;
    }

    function startBulkScrape() {
        if (selectedGames.size === 0) {
            if (typeof showModal === 'function') {
                showModal(t('No Games Selected'), t('Please select at least one game to scrape.'));
            }
            return;
        }
        const toggle = document.getElementById('scrapeModeToggle');
        const keepMedia = document.getElementById('keepMediaToggle')?.checked;
        const mode = toggle && toggle.checked ? 'fill_missing'
            : (keepMedia ? 'full_rescrape_keep_media' : 'full_rescrape');
        BulkScrapeController.start(Array.from(selectedGames), cfg.systemId || filters.system || null, mode);
    }

    function startBulkEdit() {
        if (selectedGames.size === 0) {
            if (typeof showModal === 'function') {
                showModal(t('No Games Selected'), t('Please select at least one game to edit.'));
            }
            return;
        }
        BulkEditController.open(Array.from(selectedGames));
    }

    // =========================================================================
    // STATE PERSISTENCE
    // =========================================================================

    function getStateKey() {
        return cfg.pageKey;
    }

    function saveState() {
        try {
            sessionStorage.setItem(getStateKey(), JSON.stringify({
                filters: filters,
                excludeFilters: excludeFilters,
                sort: sortOrder,
                scrollY: window.scrollY
            }));
        } catch (e) { /* ignore */ }
    }

    function applySort(sort) {
        const ss = document.getElementById('gamesSort');
        // An unknown saved value leaves the select on Name; follow it
        if (ss) { ss.value = sort; sortOrder = ss.value || 'name'; ss.value = sortOrder; }
        updateAlphabetVisibility();
    }

    // A ?q= or ?no_boxart visit replaces the saved filters but keeps the
    // saved sort (PASS-59-454).
    function keepSavedSort() {
        const state = safeParseJSON(getStateKey(), null, sessionStorage);
        if (state && state.sort) applySort(state.sort);
    }

    function restoreState() {
        try {
            // Pass 36.5 — route through safeParseJSON so a corrupt entry
            // (DevTools edit, schema drift from a prior build) gets cleared
            // on first read instead of re-throwing every page load.
            const state = safeParseJSON(getStateKey(), null, sessionStorage);
            if (!state) return;

            if (state.filters) {
                filters = state.filters;
                excludeFilters = state.excludeFilters || {};

                // Ensure locked system filter is always present
                if (cfg.systemId) filters.system = cfg.systemId;

                // Restore UI elements
                if (filters.search) {
                    const si = document.getElementById('gameSearch');
                    if (si) si.value = filters.search;
                }
                if (filters.system && !cfg.systemId) {
                    const sf = document.getElementById('systemFilter');
                    if (sf) sf.value = filters.system;
                }
                if (filters.system_type) {
                    const tf = document.getElementById('systemTypeFilter');
                    if (tf) tf.value = filters.system_type;
                }
                if (filters.ra_only === '1') {
                    setFilterBtnPressed(document.querySelector('.ra-filter-btn'), true);
                }
                if (filters.unscraped === '1') {
                    setFilterBtnPressed(document.querySelector('.unscraped-filter-btn'), true);
                }
                if (filters.show_bonus === '1') {
                    setFilterBtnPressed(document.querySelector('.bonus-filter-btn'), true);
                }
                if (filters.letter) {
                    activeLetterJump = filters.letter;
                    const btn = document.querySelector(`.alphabet-btn[data-letter="${filters.letter}"]`);
                    if (btn) btn.classList.add('active');
                }

                updateFilterDisplay();
            }

            if (state.sort) applySort(state.sort);

            // Restore scroll after data loads
            if (state.scrollY) {
                const savedScroll = state.scrollY;
                const tryRestore = () => {
                    if (!isLoading) {
                        setTimeout(() => window.scrollTo(0, savedScroll), 100);
                    } else {
                        setTimeout(tryRestore, 200);
                    }
                };
                setTimeout(tryRestore, 200);
            }
        } catch (e) { /* ignore */ }
    }

    // Save on scroll (debounced) — store reference for cleanup in destroy()
    let scrollSaveTimer;
    function _onScrollSave() {
        clearTimeout(scrollSaveTimer);
        scrollSaveTimer = setTimeout(saveState, 300);
    }
    window.addEventListener('scroll', _onScrollSave, { passive: true });

    // =========================================================================
    // HELPERS
    // =========================================================================

    function esc(str) {
        return escapeHtml(String(str || ''));
    }

    // =========================================================================
    // GLOBAL EXPORTS (for onclick handlers in HTML)
    // =========================================================================

    // Override globals from game-list.js for this page
    window.filterGames = () => resetAndFetch();
    window.openFilterModal = (type) => openFilterModal(type);
    window.closeFilterModal = () => closeFilterModal();
    window.applyFilter = (type, value) => applyFilter(type, value);
    window.applyFilterDirect = (type, value) => applyFilterDirect(type, value);
    window.removeFilter = (type) => removeFilter(type);
    window.setFilterMode = (excludeMode) => setFilterMode(excludeMode);
    window.clearFilters = () => clearFilters();
    window.toggleRAFilter = () => toggleRAFilter();
    window.toggleBonusDiscFilter = () => toggleBonusDiscFilter();
    window.toggleUnscrapedFilter = () => toggleUnscrapedFilter();
    window.toggleFilterButtons = () => toggleFilterButtons();
    window.clearSearch = () => {
        clearLetterJump();
        const si = document.getElementById('gameSearch');
        if (si) si.value = '';
        delete filters.search;
        resetAndFetch();
    };

    window.toggleBulkMode = () => toggleBulkMode();
    window.exitBulkMode = () => { if (bulkMode) toggleBulkMode(); };
    window.selectAllVisible = () => selectAllVisible();
    window.selectAllUnscraped = () => selectAllUnscraped();
    window.toggleGameSelection = (id) => toggleGameSelection(id);
    window.startBulkScrape = () => startBulkScrape();
    window.startBulkEdit = () => startBulkEdit();

    // =========================================================================
    // EVENT LISTENERS (non-init)
    // =========================================================================

    // Close filter modal on backdrop click.
    // Pass 29.3: Escape handling is now owned by ModalFocusTrap (activated
    // inside openFilterModal / deactivated inside closeFilterModal), which
    // stacks correctly with any parent modal trap. The standalone document
    // keydown listener from the pre-29.3 implementation has been removed.
    function _onFilterBackdropClick(e) {
        const modal = document.getElementById('filterModal');
        if (e.target === modal) closeFilterModal();
        // A tap outside the filter panel closes the phone drop-down
        if (!e.target.closest('.filter-bar-new')) toggleFilterButtons(false);
    }
    document.addEventListener('click', _onFilterBackdropClick);

    // =========================================================================
    // PUBLIC API
    // =========================================================================

    function destroy() {
        if (scrollObserver) { scrollObserver.disconnect(); scrollObserver = null; }
        if (_filterBarResizeObserver) { _filterBarResizeObserver.disconnect(); _filterBarResizeObserver = null; }
        if (currentFetchController) { currentFetchController.abort(); currentFetchController = null; }
        clearTimeout(searchTimeout);
        clearTimeout(scrollSaveTimer);
        clearTimeout(_imageRelayoutTimer);
        if (_cardResizeObserver) _cardResizeObserver.disconnect();
        window.removeEventListener('scroll', _onScrollSave);
        clearTimeout(_resizeRelayoutTimer);
        if (_gridResizeObserver) _gridResizeObserver.disconnect();
        _observedGridWidth = null;
        document.removeEventListener('click', _onFilterBackdropClick);
        selectedGames.clear();
    }

    // Only when the page is discarded: one kept for Back resumes as it was (PASS-59-422).
    window.addEventListener('pagehide', (e) => { if (!e.persisted) destroy(); });

    // Bulk Scrape: re-render each card as its game finishes scraping, from
    // the shared job poller (toast-controller.js), so the Library and system
    // pages update live whether or not the Bulk Scrape window is open.
    const _liveRefreshed = new Set();  // "<job id>:<game id>" already refreshed
    document.addEventListener('retrodb:job-status', (e) => {
        const {type, data} = e.detail || {};
        if (type !== 'bulk-scrape' || !data || !Array.isArray(data.recently_scraped_ids)) return;
        const fresh = data.recently_scraped_ids.filter(id => !_liveRefreshed.has(`${data.job_id}:${id}`));
        if (!fresh.length) return;
        fresh.forEach(id => _liveRefreshed.add(`${data.job_id}:${id}`));
        // The server keeps the last 20 ids. Drop only the oldest entries
        // (a Set iterates in insertion order): clearing it all would make
        // the ids still in that list look new and re-render their cards.
        for (const key of _liveRefreshed) {
            if (_liveRefreshed.size <= 500) break;
            _liveRefreshed.delete(key);
        }
        refreshCards(fresh);
    });

    /**
     * Refresh one or more game cards with fresh data from the server.
     * Fetches card-compatible data and fully re-renders each card in-place.
     * @param {number|number[]} gameIds - Single game ID or array of IDs
     */
    async function refreshCards(gameIds) {
        if (!cfg) return; // Controller not initialized
        const ids = Array.isArray(gameIds) ? gameIds : [gameIds];
        if (ids.length === 0) return;

        // Only refresh IDs that have cards on the page
        const visibleIds = ids.filter(id =>
            document.querySelector(`.game-card-wrapper[data-game-id="${id}"]`)
        );
        if (visibleIds.length === 0) return;

        try {
            const data = await API.get(`/api/games/card-data?ids=${visibleIds.join(',')}`);
            if (!data.success || !data.games) return;

            for (const game of data.games) {
                const oldWrapper = document.querySelector(`.game-card-wrapper[data-game-id="${game.id}"]`);
                if (!oldWrapper) continue;

                const newWrapper = renderGameCard(game);
                // The scrape changed this game: an Edit opened next must load
                // it fresh, or Save would post the old values back (B02#3).
                if (window.GameDetailModal) {
                    window.GameDetailModal.cache.delete(game.id);
                    window.GameDetailModal.cache.delete(String(game.id));
                }

                // Preserve bulk selection state
                if (oldWrapper.classList.contains('selected')) {
                    newWrapper.classList.add('selected');
                }

                // Replace in DOM (click handler is delegated on the grid, no re-attach needed)
                oldWrapper.parentNode.replaceChild(newWrapper, oldWrapper);
            }

            // Re-layout masonry after cards changed
            if (typeof window.relayoutMasonry === 'function') {
                requestAnimationFrame(() => window.relayoutMasonry());
            }
        } catch (e) {
            console.debug('Card refresh failed:', e.message);
        }
    }

    return {
        init,
        applyFilter,
        applyFilterDirect,
        removeFilter,
        handleFilterOptionClick,
        setFilterMode,
        applyExcludeFilter,
        applyExcludeFilterDirect,
        metaFilterClick,
        removeExcludeFilter,
        removeFilterValue,
        applyFilterSelection,
        toggleRAFilter,
        toggleBonusDiscFilter,
        toggleUnscrapedFilter,
        toggleGameSelection,
        selectAllUnscraped,
        refreshCards,
        destroy,
    };

})();

window.AllGamesController = AllGamesController;
