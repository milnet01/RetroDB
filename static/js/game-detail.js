// The game page's own script (templates/game_detail.html). The page sets
// GAME_PAGE, the values only the server knows, just before it loads this file.
// Loaded without defer: core.bundle.js runs later, so its globals (t, escapeHtml,
// showNotification) are only touched inside functions.

const gameId = GAME_PAGE.id;
const systemFolder = GAME_PAGE.systemFolder;

// The edit modal's media Delete buttons. (The Clear and Reset buttons share
// confirmClearMetadata, far below.)
function confirmRemoveMedia(field, title, message) {
    showConfirm(title, message, function() {
        document.querySelector(`input[name=${field}]`).value = '1';
        document.getElementById('editMetadataForm').submit();
    });
}

// ============================================
// SCRAPE HISTORY TOGGLE
// ============================================

function toggleScrapeHistory() {
    const content = document.getElementById('scrapeHistoryContent');
    const arrow = document.getElementById('scrapeHistoryArrow');
    const btn = document.querySelector('.scrape-history-toggle');
    if (content.style.display === 'none') {
        content.style.display = 'block';
        arrow.textContent = '▼';
        if (btn) btn.setAttribute('aria-expanded', 'true');
    } else {
        content.style.display = 'none';
        arrow.textContent = '▶';
        if (btn) btn.setAttribute('aria-expanded', 'false');
    }
}

// ============================================
// RENAME ROM FILE
// ============================================

let currentRomPath = GAME_PAGE.romPath;
let currentRomFilename = GAME_PAGE.romFilename;

function openRenameModal() {
    const modal = document.getElementById('renameModal');
    const currentNameEl = document.getElementById('renameCurrentName');
    const newFilenameInput = document.getElementById('newFilename');
    const errorEl = document.getElementById('renameError');
    
    // Display current filename
    currentNameEl.textContent = currentRomFilename;
    
    // Pre-fill with current name (without extension)
    const lastDot = currentRomFilename.lastIndexOf('.');
    const nameWithoutExt = lastDot > 0 ? currentRomFilename.substring(0, lastDot) : currentRomFilename;
    newFilenameInput.value = nameWithoutExt;
    
    // Clear any previous error
    errorEl.classList.remove('show');
    errorEl.textContent = '';
    
    modal.classList.add('active');
    newFilenameInput.focus();
    newFilenameInput.select();
}

function closeRenameModal() {
    document.getElementById('renameModal').classList.remove('active');
}

async function confirmRename() {
    const newFilename = document.getElementById('newFilename').value.trim();
    const errorEl = document.getElementById('renameError');
    
    // Validation
    if (!newFilename) {
        errorEl.textContent = t('Please enter a filename.');
        errorEl.classList.add('show');
        return;
    }
    
    // Check for invalid characters
    const invalidChars = /[<>:"/\\|?*]/;
    if (invalidChars.test(newFilename)) {
        errorEl.textContent = t('Filename contains invalid characters:') + ' < > : " / \\ | ? *';
        errorEl.classList.add('show');
        return;
    }
    
    // Get extension from current filename
    const lastDot = currentRomFilename.lastIndexOf('.');
    const extension = lastDot > 0 ? currentRomFilename.substring(lastDot) : '';
    const fullNewFilename = newFilename + extension;
    
    // Don't rename if it's the same
    if (fullNewFilename === currentRomFilename) {
        closeRenameModal();
        return;
    }
    
    try {
        const response = await fetch(`/api/rename-rom/${gameId}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ new_filename: fullNewFilename })
        });
        // A sign-in page or proxy error is not JSON: say so, as deleteScreenshot does.
        if (!(response.headers.get('content-type') || '').includes('application/json')) {
            errorEl.textContent = isSessionExpired(response)
                ? t('Session expired — please log in again')
                : t('Server error — please try again');
            errorEl.classList.add('show');
            return;
        }
        const data = await response.json();
        
        if (data.success) {
            // Update displayed filename and path
            document.getElementById('currentFilename').textContent = fullNewFilename;
            document.getElementById('currentPath').textContent = data.new_path;
            document.getElementById('currentPath').title = data.new_path;
            
            // Update local variables
            currentRomFilename = fullNewFilename;
            currentRomPath = data.new_path;
            
            closeRenameModal();
            
            // Show success message
            showModal('✅ ' + t('Success'), t('ROM file renamed successfully!'));
        } else {
            errorEl.textContent = data.error || t('Failed to rename file.');
            errorEl.classList.add('show');
        }
    } catch (err) {
        errorEl.textContent = t('Error: {error}', {error: err.message});
        errorEl.classList.add('show');
    }
}


// ============================================
// TAG PICKERS (genre, modes, save type, controller, structure, perspective, dimension)
// ============================================
// All seven are one shared TagPicker (static/js/game-modals.js, also behind the
// edit pop-up). games.bundle.js loads after this script, so TagPicker is only
// touched inside functions, never at the top. The add...FromDropdown names are
// the ones templates/_modals/edit_modal.html calls.

function initializeTagPickers() {
    TagPicker.kinds.forEach(kind => {
        const picker = TagPicker.forPage(kind.key);
        const hidden = document.getElementById(kind.page[1]);
        picker.init(hidden ? hidden.value : '');
        picker.ensureLoaded({systemId: GAME_PAGE.systemId});
    });
}

function addGenreFromDropdown() { TagPicker.forPage('genre').addFromDropdown(); }
function addModeFromDropdown() { TagPicker.forPage('modes').addFromDropdown(); }
function addSaveTypeFromDropdown() { TagPicker.forPage('save_type').addFromDropdown(); }
function addControllerFromDropdown() { TagPicker.forPage('controller').addFromDropdown(); }
function addGameStructureFromDropdown() { TagPicker.forPage('game_structure').addFromDropdown(); }
function addPerspectiveFromDropdown() { TagPicker.forPage('perspective').addFromDropdown(); }
function addDimensionFromDropdown() { TagPicker.forPage('dimension').addFromDropdown(); }

function addCustomController() {
    const input = document.getElementById('controllerCustomInput');
    if (!input || !input.value.trim()) return;
    TagPicker.forPage('controller').add(input.value);
    input.value = '';
}

// ============================================
// PLATFORM AVAILABILITY TOGGLE (Exclusive)
// ============================================

function initEditExclusiveToggle() {
    const toggle = document.getElementById('edit_exclusive_toggle');
    const label = document.getElementById('edit_exclusive_label');
    const input = document.getElementById('edit_other_platforms');

    if (!toggle || !input) return;

    const currentValue = input.value.trim();
    const isExclusive = !currentValue || currentValue.toLowerCase() === 'exclusive';

    toggle.checked = isExclusive;
    label.textContent = isExclusive ? t('Exclusive') : t('Multi-platform');
    input.style.display = isExclusive ? 'none' : 'block';
    // A blank value is unknown, not exclusive: it stays blank on save until
    // the user flips the switch.
    if (isExclusive && currentValue) input.value = 'Exclusive';
}

function updateEditExclusiveToggle() {
    const toggle = document.getElementById('edit_exclusive_toggle');
    const label = document.getElementById('edit_exclusive_label');
    const input = document.getElementById('edit_other_platforms');

    if (toggle.checked) {
        label.textContent = t('Exclusive');
        input.style.display = 'none';
        input.value = 'Exclusive';
    } else {
        label.textContent = t('Multi-platform');
        input.style.display = 'block';
        if (input.value.toLowerCase() === 'exclusive') {
            input.value = '';
        }
    }
}

// ============================================
// FRANCHISE / SERIES TOGGLE
// ============================================

function initEditFranchiseToggle() {
    const toggle = document.getElementById('edit_franchise_toggle');
    const label = document.getElementById('edit_franchise_label');
    const input = document.getElementById('edit_franchise');

    if (!toggle || !input) return;

    const currentValue = input.value.trim();
    const isStandalone = !currentValue || currentValue.toLowerCase() === 'standalone';

    toggle.checked = isStandalone;
    label.textContent = isStandalone ? t('Standalone') : t('Part of a Series');
    input.style.display = isStandalone ? 'none' : 'block';
    if (isStandalone) input.value = '';
}

function updateEditFranchiseToggle() {
    const toggle = document.getElementById('edit_franchise_toggle');
    const label = document.getElementById('edit_franchise_label');
    const input = document.getElementById('edit_franchise');

    if (toggle.checked) {
        label.textContent = t('Standalone');
        input.style.display = 'none';
        input.value = '';
    } else {
        label.textContent = t('Part of a Series');
        input.style.display = 'block';
    }
}

// Load dropdowns when page loads
document.addEventListener('DOMContentLoaded', function() {
    initEditExclusiveToggle();
    initEditFranchiseToggle();

    // Date input mask + picker sync
    if (window.initDateMask) initDateMask('edit_release_date', 'editReleaseDatePicker');

    // Deep-link from the detail modal's Scrape action (PASS-53-4): arrive with
    // ?scrape=1 and open the scrape modal straight away. Strip the param first
    // so a reload / back-button doesn't re-trigger it.
    const params = new URLSearchParams(window.location.search);
    if (params.get('scrape') === '1') {
        params.delete('scrape');
        const qs = params.toString();
        history.replaceState(null, '', window.location.pathname + (qs ? '?' + qs : '') + window.location.hash);
        openScrapeModal();
    }
});

// ============================================
// SCREENSHOT SCROLLING
// ============================================

function scrollScreenshots(direction) {
    const row = document.getElementById('screenshotsRow');
    if (row) {
        const scrollAmount = 300;
        row.scrollBy({ left: direction * scrollAmount, behavior: scrollMotion() });
    }
}

// Check if screenshots row needs scrolling and show/hide scrollbar accordingly
function updateScreenshotsScrollable() {
    const row = document.getElementById('screenshotsRow');
    if (row) {
        // Check if content overflows (needs scrolling)
        const isScrollable = row.scrollWidth > row.clientWidth;
        if (isScrollable) {
            row.classList.add('is-scrollable');
        } else {
            row.classList.remove('is-scrollable');
        }
    }
}

// Run on page load and window resize
document.addEventListener('DOMContentLoaded', updateScreenshotsScrollable);
window.addEventListener('resize', updateScreenshotsScrollable);

// ============================================
// CLEAR METADATA
// ============================================
// The page's Clear button and the scrape window's Reset button both come here:
// one warning for the one "reset" action the server runs.

function confirmClearMetadata() {
    showConfirm(
        '🗑️ ' + t('Clear Metadata'),
        t('Clear all metadata including boxart, screenshots, and videos? This cannot be undone.'),
        function() {
            const form = document.createElement('form');
            form.method = 'POST';
            const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || '';
            form.innerHTML = '<input type="hidden" name="_csrf_token" value="' + csrfToken + '"><input type="hidden" name="action" value="reset">';
            document.body.appendChild(form);
            form.submit();
        }
    );
}

// ============================================
// AI FILL (page-level)
// ============================================

function triggerPageAiFill(btn) {
    if (!btn) return;
    const originalHtml = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<span class="btn-icon">⏳</span> Filling...';

    fetch(`/api/game/${gameId}/ai-fill`, { method: 'POST' })
        .then(r => r.json())
        .then(data => {
            if (data.success) {
                const count = data.filled_count || 0;
                if (count > 0) {
                    showNotification(t('Fields the AI filled ({count}): {fields}', {count: count, fields: data.filled_fields.join(", ")}), 'success');
                    setTimeout(() => location.reload(), 1200);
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
}

// ============================================
// EDIT MODAL
// ============================================

function openEditModal() {
    document.getElementById('editModal').classList.add('active');
    document.body.style.overflow = 'hidden';
    
    // Auto-focus first field after modal animation
    setTimeout(() => {
        const firstField = document.getElementById('edit_title');
        if (firstField) firstField.focus();
    }, 100);
    
    // Show the saved genre, mode, controller, save type, structure, perspective
    // and dimension chips, and fill their "+ Add" lists (asked for once).
    initializeTagPickers();

    // Initialize campaign toggle state
    initializeCampaignToggle();

    // Pass 44 — populate the emulator override dropdown.
    populateEmulatorOverrides();
}

// Pass 44 — multi-emulator launch: load the per-system emulator list into
// the override dropdown.  Honors data-current-override so the saved value
// is pre-selected.
async function populateEmulatorOverrides() {
    const sel = document.getElementById('edit_emulator_override_id');
    if (!sel) return;
    const sysId = sel.dataset.systemId;
    const current = sel.dataset.currentOverride;
    // Reset to (auto) only — the option from server-rendered HTML.
    while (sel.options.length > 1) sel.remove(1);
    // The saved choice stays selected until the list arrives, and if it never
    // does, so a save meanwhile keeps it instead of clearing it.
    let placeholder = null;
    if (current) {
        placeholder = new Option(t('Saved emulator'), String(current), true, true);
        sel.appendChild(placeholder);
    }
    try {
        const rv = await fetch(`/api/emulators/for-system/${sysId}`);
        const body = await rv.json();
        if (!body.success) return;
        if (placeholder) placeholder.remove();
        for (const e of (body.emulators || [])) {
            const opt = document.createElement('option');
            opt.value = String(e.id);
            opt.textContent = e.name + (e.is_default ? ' (default)' : '');
            if (current && String(current) === String(e.id)) opt.selected = true;
            sel.appendChild(opt);
        }
    } catch (err) {
        console.error('emulator override fetch failed:', err);
    }
}

function closeEditModal() {
    document.getElementById('editModal').classList.remove('active');
    document.body.style.overflow = '';
}

// Campaign toggle functionality
function initializeCampaignToggle() {
    const toggle = document.getElementById('edit_campaign_toggle');
    const hiddenInput = document.getElementById('edit_campaign');
    
    if (!toggle || !hiddenInput) return;
    
    // Set initial state based on hidden input
    const currentValue = hiddenInput.value;
    toggle.checked = currentValue === 'Yes';
    updateCampaignLabel();
    
    // One listener, however often the window opens (PF09a#7).
    if (toggle.dataset.bound) return;
    toggle.dataset.bound = '1';
    toggle.addEventListener('change', function() {
        hiddenInput.value = this.checked ? 'Yes' : 'No';
        updateCampaignLabel();
    });
}

function updateCampaignLabel() {
    const toggle = document.getElementById('edit_campaign_toggle');
    const label = document.getElementById('campaignToggleLabel');
    
    if (toggle && label) {
        label.textContent = toggle.checked ? t('Yes') : t('No');
    }
}

// Close edit modal on backdrop click
document.getElementById('editModal')?.addEventListener('click', function(e) {
    if (e.target === this) closeEditModal();
});

// ============================================
// SCRAPE MODAL
// ============================================

function openScrapeModal() {
    // The S key and ?scrape=1 reach here too; a role that cannot scrape gets nothing.
    if (!GAME_PAGE.canScrape) return;
    document.getElementById('scrapeModal').classList.add('active');
    document.getElementById('scrapeSearchInput').focus();
    document.body.style.overflow = 'hidden';
}

function closeScrapeModal() {
    document.getElementById('scrapeModal').classList.remove('active');
    document.body.style.overflow = '';
}

// Delete game from database
function deleteGame(gameId) {
    const gameTitle = document.querySelector('.game-page-title')?.textContent?.trim() || 'this game';
    // Remember where user came from (for redirect after delete)
    // Only a page of this site: a referrer merely naming our host elsewhere in
    // its address must not send the user off-site after the delete.
    // Never back to this game's own page, which no longer exists.
    const sameSite = (() => {
        try {
            const ref = new URL(document.referrer);
            return ref.origin === window.location.origin
                && !new RegExp('^/game/' + gameId + '(/|$)').test(ref.pathname);
        }
        catch (e) { return false; }
    })();
    const returnUrl = sameSite ? document.referrer : GAME_PAGE.libraryUrl;

    showConfirm(
        '🗑️ ' + t('Delete Game'),
        t('Are you sure you want to delete "{title}" from the database?', {title: gameTitle}) + '\n\n'
            + t('This will remove the game entry from RetroDB but will NOT delete the actual ROM file.'),
        async function() {
            try {
                const response = await fetch(`/api/delete-game/${gameId}`, {
                    method: 'DELETE',
                    headers: {
                        'Content-Type': 'application/json'
                    }
                });

                const data = await response.json();

                if (data.success) {
                    showModal('✅ ' + t('Game Deleted'), t('Game "{title}" has been removed from the database.', {title: gameTitle}), function() {
                        window.location.href = returnUrl;
                    });
                } else {
                    showModal('❌ ' + t('Error'), data.error || t('Failed to delete game'));
                }
            } catch (error) {
                console.error('Delete error:', error);
                showModal('❌ ' + t('Error'), t('An error occurred while deleting the game.'));
            }
        }
    );
}

// Close on backdrop click
document.getElementById('scrapeModal')?.addEventListener('click', function(e) {
    if (e.target === this) closeScrapeModal();
});

// Escape: scrapeModal and editModal close through their focus traps
// (data-focus-trap-onescape).

// Apply buttons and the one-tick-per-column boxes in the search results.
// Bound once: performSearch runs per search, and a listener added there
// fired once per search made, so one Apply click started several applies
// whose gauges drew over each other (the bar went back and forth).
document.addEventListener('DOMContentLoaded', function() {
    const resultsDiv = document.getElementById('scrapeResults');
    if (!resultsDiv) return;
    resultsDiv.addEventListener('click', function(e) {
        if (e.target.classList.contains('apply-btn')) {
            const source = e.target.dataset.source;
            const id = e.target.dataset.id;
            applyMetadata(source + '_' + id);
        }
    });

    // Radio-like behavior: only one checkbox per column
    resultsDiv.addEventListener('change', function(e) {
        if (e.target.classList.contains('scrape-select-input') && e.target.checked) {
            const column = e.target.closest('.scrape-column');
            if (column) {
                column.querySelectorAll('.scrape-select-input').forEach(cb => {
                    if (cb !== e.target) cb.checked = false;
                });
            }
        }
    });
});

// The scrapers a search shows: column icon and title, and the result "source"
// values each one answers with. The key is also the column header's CSS class.
const SCRAPER_SOURCES = {
    esde: { icon: '📁', title: 'ES-DE', sourceMatch: ['esde'] },
    tgdb: { icon: '🎮', title: 'TheGamesDB', sourceMatch: ['thegamesdb', 'tgdb'] },
    igdb: { icon: '🌐', title: 'IGDB', sourceMatch: ['igdb'] },
    rawg: { icon: '🎲', title: 'RAWG', sourceMatch: ['rawg'] },
    mobygames: { icon: '🕹️', title: 'MobyGames', sourceMatch: ['mobygames'] },
    screenscraper: { icon: '🖥️', title: 'ScreenScraper', sourceMatch: ['screenscraper'] }
};

// The server's platform-name table (PLATFORM_NAME_MAP in services/game_utils.py),
// so a platform is renamed in one place.
const PLATFORM_NAME_MAP = GAME_PAGE.platformNames;

function normalizePlatformName(platformName) {
    if (!platformName) return 'Unknown';
    return PLATFORM_NAME_MAP[platformName.toLowerCase().trim()] || platformName.trim();
}

// The platform chip of one search result: the matched platform if the scraper
// gave one (with a check mark), else its first platform.
function scrapeResultPlatformHtml(result) {
    let platformName = '';
    let matchMark = '';
    if (result.platform_match) {
        matchMark = '✓ ';
        if (result.matched_platform) platformName = result.matched_platform;
    }
    if (!platformName) {
        if (result.platforms && result.platforms.length > 0) {
            platformName = result.platforms[0].name || result.platforms[0].abbreviation || '';
        } else if (result.platform) {
            platformName = result.platform;
        }
    }
    if (!platformName) return '';
    const matchClass = result.platform_match ? ' platform-match' : '';
    return `<span class="result-platform${matchClass}">🎮 ${matchMark}${escapeHtml(normalizePlatformName(platformName))}</span>`;
}

// The region chip: the scraper's region, else one read from the platform
// name (e.g. "ps2 (USA)").
function scrapeResultRegionHtml(result) {
    if (result.region) {
        return `<span class="result-region">🌍 ${escapeHtml(result.region)}</span>`;
    }
    const regionMatch = result.platform ? result.platform.match(/\(([A-Z]{2,3})\)/i) : null;
    return regionMatch ? `<span class="result-region">🌍 ${escapeHtml(regionMatch[1].toUpperCase())}</span>` : '';
}

function scrapeResultHtml(result) {
    let year = '';
    if (result.release_date) {
        year = result.release_date.substring(0, 4);
    } else if (result.first_release_date) {
        year = new Date(result.first_release_date * 1000).getUTCFullYear();  // IGDB dates are UTC midnight
    }
    const encodedId = encodeURIComponent(result.id).replace(/'/g, '%27');
    return `
        <div class="scrape-result-item-compact">
            <label class="scrape-select-checkbox" title="${escapeHtml(t('Select for hybrid scraping'))}">
                <input type="checkbox" class="scrape-select-input" aria-label="${escapeHtml(t('Select for hybrid scraping'))}"
                       data-source="${result.source}" data-id="${encodedId}" data-name="${escapeHtml(result.name)}" />
                <span class="scrape-select-mark"></span>
            </label>
            <div class="result-info-compact">
                <div class="result-title-compact">${escapeHtml(result.name)}</div>
                <div class="result-meta-compact">
                    ${scrapeResultPlatformHtml(result)}
                    ${scrapeResultRegionHtml(result)}
                    ${year ? `<span class="result-year">📅 ${year}</span>` : ''}
                </div>
            </div>
            <button class="btn btn-success btn-xs apply-btn"
                    data-source="${result.source}"
                    data-id="${encodedId}">
                ${escapeHtml(t('Apply'))}
            </button>
        </div>
    `;
}

// One column per enabled scraper (in priority order), best score first.
function scrapeColumnsHtml(data, enabledScrapers) {
    return enabledScrapers.map(key => {
        const config = SCRAPER_SOURCES[key];
        const results = data.results
            .filter(r => config.sourceMatch.includes(r.source))
            .sort((a, b) => (b.score || 0) - (a.score || 0));
        const emptyMsg = (data.late || []).includes(key)
            ? t('{source} did not answer in time', {source: config.title})
            : t('No {source} results', {source: config.title});
        return `
            <div class="scrape-column">
                <div class="scrape-column-header ${key}">
                    <span class="column-icon">${config.icon}</span>
                    <span class="column-title">${config.title}</span>
                    <span class="column-count">${results.length}</span>
                </div>
                <div class="scrape-column-results">
                    ${results.length === 0
                        ? `<div class="scrape-column-empty">${emptyMsg}</div>`
                        : results.map(scrapeResultHtml).join('')}
                </div>
            </div>
        `;
    }).join('');
}

// Fill the results area with the columns, and size the window to fit them.
function showScrapeColumns(resultsDiv, data, enabledScrapers) {
    // One row of columns at least 260px wide where the screen has room,
    // else even rows (3 + 3, not 5 + 1); the window fits what it holds.
    const columnCount = enabledScrapers.length;
    const room = Math.min(window.innerWidth * 0.95, 1760) - 80;
    const perRow = Math.max(1, Math.min(columnCount, Math.floor(room / 260)));
    const gridColumns = Math.ceil(columnCount / Math.ceil(columnCount / perRow));
    const modalContent = document.querySelector('#scrapeModal .scrape-modal-content');
    if (modalContent) {
        modalContent.style.maxWidth = `${Math.max(gridColumns, 2) * 280 + 80}px`;
    }
    resultsDiv.innerHTML = `
        <div class="scrape-results-grid" style="grid-template-columns: repeat(${gridColumns}, 1fr);">
            ${scrapeColumnsHtml(data, enabledScrapers)}
        </div>
    `;
}

// Perform search via AJAX
async function performSearch(event) {
    event.preventDefault();

    const searchInput = document.getElementById('scrapeSearchInput');
    const resultsDiv = document.getElementById('scrapeResults');
    const title = searchInput.value.trim();

    if (!title) return;

    // Show loading
    resultsDiv.innerHTML = '<div class="scrape-results-loading">🔍 ' + escapeHtml(t('Searching all sources...')) + '</div>';

    try {
        // First, get scraper settings for priority and enabled status
        const settingsResponse = await fetch('/api/scraper-settings');
        const scraperSettings = await settingsResponse.json();

        const priority = scraperSettings.priority || ['screenscraper', 'esde', 'tgdb', 'igdb', 'rawg', 'mobygames'];
        const enabled = scraperSettings.enabled || {};
        const enabledScrapers = priority.filter(s => enabled[s] && SCRAPER_SOURCES[s]);

        // Update subtitle with enabled scrapers
        document.getElementById('scrapeModalSubtitle').textContent =
            t('Search {sources} for metadata and boxart.',
              {sources: enabledScrapers.map(s => SCRAPER_SOURCES[s].title).join(', ')});

        // Now search
        const systemName = GAME_PAGE.systemName;
        const response = await fetch(`/api/games/search?title=${encodeURIComponent(title)}&system=${encodeURIComponent(systemName)}&folder=${encodeURIComponent(systemFolder)}&rom_path=${encodeURIComponent(currentRomPath || '')}`);
        const data = await response.json();
        // An error reply is not "no results": the catch below says so.
        if (!response.ok || data.success === false) throw new Error(data.error || 'HTTP ' + response.status);

        if (data.results && data.results.length > 0) {
            showScrapeColumns(resultsDiv, data, enabledScrapers);
        } else if (data.late && data.late.length) {
            // PASS-59-387: the search stops waiting after a few seconds.
            resultsDiv.innerHTML = '<div class="scrape-results-placeholder">' + escapeHtml(
                t('No results yet. Still searching when the time ran out: {sources}. Try again.',
                  {sources: data.late.map(k => SCRAPER_SOURCES[k] ? SCRAPER_SOURCES[k].title : k).join(', ')})) + '</div>';
        } else {
            resultsDiv.innerHTML = '<div class="scrape-results-placeholder">' + escapeHtml(t('No results found. Try a different search term.')) + '</div>';
        }
    } catch (error) {
        resultsDiv.innerHTML = '<div class="scrape-results-placeholder">' + escapeHtml(t('Error searching. Please try again.')) + '</div>';
        console.error('Search error:', error);
    }
}

function applyMetadata(gameSource) {
    // Decode the URI-encoded source (for ES-DE paths with special characters)
    const decodedSource = decodeURIComponent(gameSource);

    // Determine primary source from gameSource (format: "source_id")
    const primarySource = decodedSource.split('_')[0];

    // Collect explicitly selected secondary sources (from other columns)
    const selections = [];
    document.querySelectorAll('#scrapeResults .scrape-select-input:checked').forEach(cb => {
        const src = cb.dataset.source;
        if (src !== primarySource) {
            selections.push({
                source: src,
                id: decodeURIComponent(cb.dataset.id),
                name: cb.dataset.name || ''
            });
        }
    });

    // PASS-59-108 — runs in the background behind a progress gauge.
    ApplyProgress.run(gameId, decodedSource, selections.length ? selections : null);
}

// ============================================
// SORT TITLE GENERATION
// ============================================

function generateSortTitle() {
    const titleInput = document.getElementById('edit_title');
    const sortTitleInput = document.getElementById('edit_sort_title');

    if (!titleInput || !sortTitleInput) return;

    // The edit window's rule (game-modals.js), so both agree with the server.
    const sortTitle = sortTitleFor(titleInput.value);
    sortTitleInput.value = sortTitle;
    
    // Show a brief notification
    if (typeof showNotification === 'function') {
        showNotification(t('Sort title generated'), 'success');
    }
}

// ============================================
// FILTER MODAL
// ============================================

// Store current filter state for re-sorting
let currentFilterType = '';
let currentFilterValue = '';
let currentFilterSort = 'title';
// Each request's number: a slower, older reply never overwrites a newer one.
let filterRequestSeq = 0;

function openGameDetailFilterModal(filterType, filterValue, sortBy = null) {
    const modal = document.getElementById('filterModal');
    const titleEl = document.getElementById('filterModalTitle');
    const subtitleEl = document.getElementById('filterModalSubtitle');
    const resultsEl = document.getElementById('filterResults');
    
    // Default sort: 'release_date' for franchise/series, 'title' for others
    if (sortBy === null) {
        sortBy = (filterType === 'franchise' || filterType === 'series') ? 'release_date' : 'title';
    }
    
    // Store current filter for re-sorting
    currentFilterType = filterType;
    currentFilterValue = filterValue;
    currentFilterSort = sortBy;
    
    // Update sort button states
    document.querySelectorAll('.sort-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.sort === sortBy);
    });
    
    // Set title based on filter type
    const titles = {
        'genre': t('Games by Genre'),
        'publisher': t('Games by Publisher'), 
        'developer': t('Games by Developer'),
        'modes': t('Games by Player Mode'),
        'franchise': t('Games in Series'),
        'series': t('Games in Series')
    };
    
    titleEl.textContent = titles[filterType] || t('Filter Games');
    subtitleEl.textContent = t('Showing all games with “{value}”', {value: tField(filterValue)});
    resultsEl.innerHTML = `<div class="scrape-results-loading">${escapeHtml(t('Loading games...'))}</div>`;

    modal.classList.add('active');
    document.body.style.overflow = 'hidden';

    // Fetch filtered games with sort parameter
    const fetchUrl = `/api/filter-games?type=${encodeURIComponent(filterType)}&value=${encodeURIComponent(filterValue)}&sort=${sortBy}`;
    const seq = ++filterRequestSeq;
    fetch(fetchUrl)
        .then(response => response.json().then(data => {
            // An error reply is not an empty list.
            if (!response.ok || data.success === false) throw new Error(data.error || 'HTTP ' + response.status);
            return data;
        }))
        .then(data => {
            if (seq !== filterRequestSeq) return;
            if (data.games && data.games.length > 0) {
                const n = data.games.length;
                // A cut list says so, in place of "Showing all games".
                if (data.truncated) {
                    subtitleEl.textContent = t('Showing the first {shown} of {total} games with “{value}”',
                        {shown: n, total: data.total, value: tField(filterValue)});
                }
                const found = tn('Found {n} game', 'Found {n} games', n);
                let html = data.truncated ? '' : `<div class="filter-results-count">${escapeHtml(found)}</div>`;
                
                data.games.forEach(game => {
                    const thumbUrl = game.boxart 
                        ? `/static/images/boxart/${encodeURIComponent(game.boxart)}` 
                        : '/static/images/placeholder.png';
                    
                    html += `
                        <a href="/game/${game.id}" class="filter-game-item">
                            <img src="${thumbUrl}" alt="${escapeHtml(game.title)}" class="filter-game-thumb"
                                 loading="lazy" decoding="async"
                                 data-on-error="hide">
                            <div class="filter-game-info">
                                <div class="filter-game-title">${escapeHtml(game.title)}</div>
                                <div class="filter-game-system">${escapeHtml(game.system_name || t('Unknown System'))}</div>
                                <div class="filter-game-meta">
                                    ${game.release_date ? '📅 ' + escapeHtml(game.release_date) + ' ' : ''}
                                    ${game.genre ? '• ' + escapeHtml(tField(game.genre)) : ''}
                                </div>
                            </div>
                        </a>
                    `;
                });
                
                resultsEl.innerHTML = html;
            } else {
                resultsEl.innerHTML = `<div class="scrape-results-placeholder">${escapeHtml(t('No games found matching this filter.'))}</div>`;
            }
        })
        .catch(error => {
            if (seq !== filterRequestSeq) return;
            console.error('Filter error:', error);
            resultsEl.innerHTML = `<div class="scrape-results-placeholder">${escapeHtml(t('Error loading games.'))}</div>`;
        });
}

function changeFilterSort(sortBy) {
    // Re-fetch with new sort
    if (currentFilterType && currentFilterValue) {
        openGameDetailFilterModal(currentFilterType, currentFilterValue, sortBy);
    }
}

function closeGameDetailFilterModal() {
    document.getElementById('filterModal').classList.remove('active');
    document.body.style.overflow = '';
}

// Close filter modal on backdrop click
document.getElementById('filterModal')?.addEventListener('click', function(e) {
    if (e.target === this) closeGameDetailFilterModal();
});


// ============================================
// HLTB LOOKUP
// ============================================

// HLTB Lookup - stores pending data for confirmation
let pendingHltbData = null;

// Show the pending match's header and times.
function showPendingHltb() {
    // Build match header with title, platform, year, developer, and confidence
    const confidence = Math.round(pendingHltbData.confidence);
    let headerHtml = `<span class="hltb-match-title">${escapeHtml(pendingHltbData.match_name)}</span>`;
    if (pendingHltbData.match_platform) {
        headerHtml += `<span class="hltb-match-platform">${escapeHtml(pendingHltbData.match_platform)}</span>`;
    }
    if (pendingHltbData.platform_mismatch) {
        headerHtml += `<span class="hltb-match-warning">${escapeHtml(t('Platform not found'))}</span>`;
    }
    if (pendingHltbData.release_year) {
        headerHtml += `<span class="hltb-match-year">${escapeHtml(String(pendingHltbData.release_year))}</span>`;
    }
    if (confidence > 0) {
        headerHtml += `<span class="hltb-match-confidence">${escapeHtml(t('{confidence}% match', {confidence: confidence}))}</span>`;
    }
    if (pendingHltbData.matched_via_alternate && pendingHltbData.search_term_used) {
        headerHtml += `<span class="hltb-match-alt-notice" title="${escapeHtml(t('Matched using this alternate/regional title — confirm it refers to the same game before saving.'))}">⚡ ${ t('via “{term}”').replace('{term}', () => escapeHtml(pendingHltbData.search_term_used)) }</span>`;
    }
    document.getElementById('hltbMatchHeader').innerHTML = headerHtml;

    // Show pending results
    document.getElementById('hltbPendingMain').textContent = playTimeValue(pendingHltbData.main_story);
    document.getElementById('hltbPendingExtra').textContent = playTimeValue(pendingHltbData.main_extra);
    document.getElementById('hltbPendingComplete').textContent = playTimeValue(pendingHltbData.completionist);

    // RAWG gives one average instead of the three times.
    document.getElementById('hltbPendingAverage').textContent = playTimeValue(pendingHltbData.average) || '--';
    document.getElementById('hltbPendingAverageRow').hidden = !pendingHltbData.average;
    for (const id of ['hltbPendingMain', 'hltbPendingExtra', 'hltbPendingComplete']) {
        document.getElementById(id).parentElement.hidden = !!pendingHltbData.average;
    }
    document.getElementById('hltbPendingSource').innerHTML = playTimeSourceHtml(pendingHltbData.source, pendingHltbData.reports);
}

// The edit window's three boxes follow a time saved or cleared from this section.
async function syncPlayTimeBoxes() {
    try {
        const reply = await fetch(`/api/game/${gameId}/detail`);
        const game = (await reply.json()).game || {};
        const boxes = game.playtime_boxes || {};
        for (const [id, key] of [['edit_playtime_main', 'main'], ['edit_playtime_extra', 'extra'], ['edit_playtime_complete', 'complete']]) {
            document.getElementById(id).value = boxes[key] ? String(boxes[key]) : '';
        }
        document.getElementById('edit_playtime_loaded').value = game.playtime_estimate || '';
    } catch (error) {
        // The boxes keep what they showed; the next save then writes only a box typed in.
    }
}

async function lookupHLTB() {
    const query = document.getElementById('hltbSearchQuery').value.trim();
    if (!query) {
        showNotification(t('Please enter a game title'), 'warning');
        return;
    }

    const btn = document.getElementById('hltbLookupBtn');
    btn.disabled = true;
    btn.innerHTML = '⏳ Searching...';

    try {
        // Extract year hint from ROM filename for disambiguation
        const yearMatch = (currentRomPath || '').match(/\((\d{4})\)/);
        const hintYear = yearMatch ? yearMatch[1] : '';

        const response = await fetch('/api/hltb/search', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                query: query,
                system_folder: systemFolder || '',
                year: hintYear,
                game_id: gameId
            })
        });

        const data = await response.json();

        if (data.success && data.result) {
            // Store pending data for confirmation
            pendingHltbData = HLTBManager.pendingFrom(data.result, query);
            showPendingHltb();

            // Several same-named games, none on this console: the person picks (PASS-59-358).
            HLTBManager.renderChoices(
                HLTBManager.choicesBox(document.getElementById('hltbPending')),
                data.result.choices, 0, choice => {
                    pendingHltbData = {
                        ...HLTBManager.pendingFrom(choice, query),
                        search_term_used: pendingHltbData.search_term_used,
                        matched_via_alternate: pendingHltbData.matched_via_alternate
                    };
                    showPendingHltb();
                });

            // Show pending section, hide saved section
            document.getElementById('hltbPending').style.display = 'block';
            document.getElementById('hltbSaved').style.display = 'none';

            if (pendingHltbData.matched_via_alternate && pendingHltbData.search_term_used) {
                showNotification(
                    t('Matched via alternate title "{term}" — the source lists it as "{name}". Confirm before saving.', {term: pendingHltbData.search_term_used, name: pendingHltbData.match_name}),
                    'warning',
                    9000
                );
            } else {
                showNotification(t('Match found - please confirm to save'), 'info');
            }
        } else {
            showNotification(data.error || t('No play time found'), 'warning');
        }
    } catch (error) {
        showNotification(t('Error looking up play time'), 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = '🔍 ' + t('Look Up Play Time');
    }
}

async function confirmHLTB() {
    if (!pendingHltbData) return;

    try {
        // Build playtime string
        const playtime = formatHltbPlaytime(pendingHltbData);

        // Save HLTB data to database
        const response = await fetch(`/api/hltb-save/${gameId}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                playtime: playtime,
                match_name: pendingHltbData.match_name,
                match_platform: pendingHltbData.match_platform,
                confidence: pendingHltbData.confidence,
                // The save writes both; left out, they were wiped (PASS-59-283).
                hltb_id: pendingHltbData.hltb_id,
                players: pendingHltbData.players,
                source: pendingHltbData.source,
                source_id: pendingHltbData.source_id,
                reports: pendingHltbData.reports
            })
        });

        const data = await response.json();
        if (data.success) {
            // The one shared saved-panel builder (game-modals.js), escaping every value.
            HLTBManager.updateSavedDisplay({savedDivId: 'hltbSaved', clearFnName: 'clearHLTB'}, pendingHltbData);
            const savedSection = document.getElementById('hltbSaved');

            // Hide pending, show saved
            document.getElementById('hltbPending').style.display = 'none';
            savedSection.style.display = 'block';

            showNotification(t('Play time saved'), 'success');
            pendingHltbData = null;
            syncPlayTimeBoxes();
        } else {
            showNotification(data.error || t('Failed to save play time'), 'error');
        }
    } catch (error) {
        showNotification(t('Error saving play time'), 'error');
    }
    // A failed save keeps the match, so Save can be pressed again.
}

function cancelHLTB() {
    pendingHltbData = null;
    document.getElementById('hltbPending').style.display = 'none';
    // Show saved section if there was previously saved data
    const savedSection = document.getElementById('hltbSaved');
    // Any saved time counts, not only Main Story.
    const hasData = [...savedSection.querySelectorAll('.hltb-results .hltb-value')]
        .some(el => el.textContent.trim() !== '--');
    if (hasData) {
        savedSection.style.display = 'block';
    }
    showNotification(t('Play time lookup cancelled'), 'info');
}

async function clearHLTB() {
    showConfirm('🗑️ ' + t('Clear Play Time'), t('Clear the play time for this game?'), async () => {
        try {
            const response = await fetch(`/api/hltb-clear/${gameId}`, { method: 'POST' });
            const data = await response.json();

            if (data.success) {
                // Emptied too, so a later lookup's Cancel cannot bring it back.
                const saved = document.getElementById('hltbSaved');
                saved.style.display = 'none';
                saved.innerHTML = '';
                showNotification(t('Play time cleared'), 'success');
                syncPlayTimeBoxes();
            } else {
                showNotification(data.error || t('Failed to clear play time'), 'error');
            }
        } catch (error) {
            showNotification(t('Error clearing play time'), 'error');
        }
    });
}

// ============================================
// BOXART ZOOM
// ============================================

// A game with Slipcase faces zooms to the turnable box, whichever cover was
// clicked; otherwise the clicked picture (PASS-59-143, user 2026-10-23).
function openBoxartZoom(imageUrl, plainPicture) {
    const modal = document.getElementById('boxartZoomModal');
    const img = document.getElementById('boxartZoomImage');
    // The page's .content-wrapper (z-index 1) caps any z-index inside it, so
    // left there the sidebar and the phone bars cover the zoom and its close
    // button. At body level it stacks above the page, as the screenshot
    // viewer does (main.js).
    document.body.appendChild(modal);
    modal.classList.add('active');
    // The box back (PASS-59-225) is a plain picture, never the 3D box.
    const showsBox = !plainPicture && window.BoxViewer ? BoxViewer.show() : false;
    img.style.display = showsBox ? 'none' : '';
    if (!showsBox) img.src = imageUrl;
}

function closeBoxartZoom(event) {
    if (event) {
        // Only close if clicking on background or close button. Stop only that
        // click: the page's click listener runs first, so stopping every click
        // here would starve the controls inside the zoom (PASS-59-325).
        if (event.target === document.getElementById('boxartZoomModal') ||
            event.target.classList.contains('modal-close')) {
            event.stopPropagation();
            document.getElementById('boxartZoomModal').classList.remove('active');
        }
    } else {
        document.getElementById('boxartZoomModal').classList.remove('active');
    }
}

// 3D Boxart Toggle - initialize based on user preference
let showing3DBoxart = GAME_PAGE.show3DBoxart;

// The toggle's "2D" / "3D" and its icons are the same in every language, so
// they are written here and in the button's markup, not translated.
function toggleBoxartView() {
    const boxart2d = document.getElementById('boxart2d');
    const boxart3d = document.getElementById('boxart3d');
    const toggleBtn = document.querySelector('.boxart-toggle-btn');
    const toggleIcon = document.getElementById('boxartToggleIcon');
    const toggleText = document.getElementById('boxartToggleText');
    
    showing3DBoxart = !showing3DBoxart;
    
    if (showing3DBoxart) {
        // Show 3D
        if (boxart2d) boxart2d.style.display = 'none';
        if (boxart3d) boxart3d.style.display = 'block';
        if (toggleIcon) toggleIcon.textContent = '📷';
        if (toggleText) toggleText.textContent = '2D';
        if (toggleBtn) toggleBtn.classList.add('active');
    } else {
        // Show 2D
        if (boxart2d) boxart2d.style.display = 'block';
        if (boxart3d) boxart3d.style.display = 'none';
        if (toggleIcon) toggleIcon.textContent = '🎲';
        if (toggleText) toggleText.textContent = '3D';
        if (toggleBtn) toggleBtn.classList.remove('active');
    }
}

// PASS-59-225 — Back shows the back of the box in the cover's place; pressed
// again it brings back whichever front (2D or 3D) was showing.
let showingBoxBack = false;
let frontBeforeBack = null;

function toggleBoxartBack() {
    const back = document.getElementById('boxartBack');
    const btn = document.getElementById('boxartBackBtn');
    const frontToggle = document.querySelector('.boxart-toggle-btn');
    if (!back || !btn) return;
    showingBoxBack = !showingBoxBack;
    if (showingBoxBack) {
        frontBeforeBack = ['boxart2d', 'boxart3d']
            .map(id => document.getElementById(id))
            .find(img => img && img.style.display !== 'none') || null;
        if (frontBeforeBack) frontBeforeBack.style.display = 'none';
        back.style.display = 'block';
    } else {
        back.style.display = 'none';
        if (frontBeforeBack) frontBeforeBack.style.display = 'block';
    }
    if (frontToggle) frontToggle.style.display = showingBoxBack ? 'none' : '';
    btn.classList.toggle('active', showingBoxBack);
    btn.setAttribute('aria-pressed', String(showingBoxBack));
    // The Back / Front labels are translated in the button's markup (data-label-*,
    // data-title-*) and only read here.
    btn.title = showingBoxBack ? btn.dataset.titleFront : btn.dataset.titleBack;
    document.getElementById('boxartBackText').textContent =
        showingBoxBack ? btn.dataset.labelFront : btn.dataset.labelBack;
}

// A back whose file is gone takes its button with it, and the front returns.
document.addEventListener('DOMContentLoaded', function() {
    const back = document.getElementById('boxartBack');
    if (!back) return;
    back.addEventListener('error', function() {
        if (showingBoxBack) toggleBoxartBack();
        const btn = document.getElementById('boxartBackBtn');
        if (btn) btn.remove();
        back.remove();
    }, { once: true });
});

// FU.1 — per-page error handler for the 3D boxart. Two-step fallback (hide
// 3D → swap to 2D if present → else show the shared placeholder) doesn't
// fit the generic main.js delegated actions, so it lives here as a one-shot
// listener wired at DOMContentLoaded. Inline `onerror=…` would be blocked
// once CSP flips to enforcing.
document.addEventListener('DOMContentLoaded', function() {
    const boxart3d = document.getElementById('boxart3d');
    if (!boxart3d || boxart3d.dataset.onError !== 'hide-3d-fallback-2d') return;
    boxart3d.addEventListener('error', function() {
        this.style.display = 'none';
        const b2d = document.getElementById('boxart2d');
        if (b2d) {
            b2d.style.display = 'block';
        } else {
            const p = document.getElementById('boxartPlaceholder');
            if (p) p.style.display = 'flex';
        }
    }, { once: true });
});

// ============================================
// SCREENSHOT DELETION
// ============================================

// A reply that is not JSON because the sign-in page (or a 401) answered.
function isSessionExpired(response) {
    return response.redirected || response.status === 401;
}

async function deleteScreenshot(filename) {
    showConfirm(
        '🗑️ ' + t('Delete Screenshot'),
        t('Are you sure you want to delete this screenshot?'),
        async function() {
            try {
                const response = await fetch(`/api/delete-screenshot/${gameId}`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ screenshot: filename })
                });

                // Handle non-JSON responses (e.g. login redirect on session expiry)
                const contentType = response.headers.get('content-type') || '';
                if (!contentType.includes('application/json')) {
                    if (isSessionExpired(response)) {
                        showNotification(t('Session expired — please log in again'), 'warning');
                        return;
                    }
                    showNotification(t('Server error — please try again'), 'error');
                    return;
                }

                const data = await response.json();

                if (data.success) {
                    // Remove the thumbnail from DOM
                    const thumb = document.querySelector(`.screenshot-thumb[data-filename="${CSS.escape(filename)}"]`);
                    if (thumb) {
                        thumb.remove();
                    }

                    // Update count in header
                    const titleEl = document.querySelector('.screenshots-section .media-title');
                    if (titleEl) {
                        titleEl.textContent = `📸 Screenshots (${data.remaining})`;
                    }

                    // The viewer follows the thumbnails left (main.js).
                    syncScreenshotModal();

                    // Hide screenshots section if none remain
                    if (data.remaining === 0) {
                        const section = document.querySelector('.screenshots-section');
                        if (section) section.style.display = 'none';
                    }

                    showNotification(t('Screenshot deleted'), 'success');
                } else {
                    showNotification(data.error || t('Failed to delete screenshot'), 'error');
                }
            } catch (error) {
                console.error('Delete screenshot error:', error);
                showNotification(t('Failed to delete screenshot: {error}', {error: error.message}), 'error');
            }
        }
    );
}

// Event listeners for filter links (using data attributes for safety)
document.querySelectorAll('.filter-link').forEach(link => {
    link.addEventListener('click', function(e) {
        e.preventDefault();
        const filterType = this.dataset.filterType;
        const filterValue = this.dataset.filterValue;
        if (filterType && filterValue) {
            openGameDetailFilterModal(filterType, filterValue);
        }
    });
});

// Fetch similar game recommendations
// After DOMContentLoaded: core.bundle.js (escapeHtml) loads deferred (PASS-59-327).
// Asked only when the panel comes near the screen: the search scans the
// whole library, and many views never scroll that far (PF09a#4).
document.addEventListener('DOMContentLoaded', function watchSimilarGames() {
    const grid = document.getElementById('similarGamesGrid');
    if (!grid) return;
    if (!('IntersectionObserver' in window)) { loadSimilarGames(grid); return; }
    const observer = new IntersectionObserver(entries => {
        if (!entries.some(e => e.isIntersecting)) return;
        observer.disconnect();
        loadSimilarGames(grid);
    }, { rootMargin: '300px' });
    observer.observe(grid);
});

async function loadSimilarGames(grid) {
    try {
        const resp = await fetch(`/api/games/${gameId}/similar`);
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || 'HTTP ' + resp.status);
        if (data.games && data.games.length > 0) {
            grid.innerHTML = data.games.map(g => {
                const boxart = g.boxart ? `/static/images/boxart/${encodeURIComponent(g.boxart)}` : '/static/images/placeholder.png';
                return `<a href="/game/${g.id}" class="similar-game-card" title="${escapeHtml(g.reason || '')}">
                    <img src="${boxart}" alt="" loading="lazy">
                    <div class="sg-info">
                        <span class="sg-title">${escapeHtml(g.title)}</span>
                        <span class="sg-system">${escapeHtml(g.system_name)}</span>
                    </div>
                </a>`;
            }).join('');
        } else {
            grid.innerHTML = '<span style="color: var(--text-muted); font-size: 0.85rem;">' + escapeHtml(t('No similar games found in library')) + '</span>';
        }
    } catch (e) {
        console.error('Similar games failed to load:', e);
        grid.innerHTML = '<span style="color: var(--text-muted); font-size: 0.85rem;">' + escapeHtml(t('Could not load similar games.')) + '</span>';
    }
}
