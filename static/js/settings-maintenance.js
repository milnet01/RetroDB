/**
 * RetroDB Settings page - data maintenance
 *
 * The System tab's clearing of scraped data, orphaned-media cleanup, missing
 * media references and database optimise. Loaded by templates/settings.html;
 * each function is called from a button in _settings_tabs/system.html.
 *
 * Deferred page script, run after core.bundle.js. It still calls t() and
 * the other helpers only from button handlers, never while the file itself
 * loads (tests/test_pass59_rom_tools_js.py).
 */

// The alert box a result area shows. kind: info, success, warning or error.
function resultBoxHtml(kind, html, style = 'margin: 0;') {
    return `<div class="alert alert-${kind}" style="${style}">${html}</div>`;
}

// Shows a box in a result area; `before` is markup placed above it.
function showResultBox(resultDiv, kind, html, before = '') {
    resultDiv.style.display = 'block';
    resultDiv.innerHTML = before + resultBoxHtml(kind, html);
}

function showResultError(resultDiv, message) {
    showResultBox(resultDiv, 'error', '❌ ' + escapeHtml(message));
}

// ============================================
// CLEAR SCRAPED DATA FUNCTIONS
// ============================================

async function previewClearScrapedData() {
    const systemSelect = document.getElementById('clearScrapedSystemSelect');
    const systemId = systemSelect.value;
    const resultDiv = document.getElementById('clearScrapedResult');
    
    try {
        const url = systemId === 'all' 
            ? '/api/clear-scraped-data/preview'
            : `/api/clear-scraped-data/preview?system_id=${systemId}`;
        
        const response = await fetch(url);
        const data = await response.json();
        
        if (data.success) {
            showResultBox(resultDiv, 'info', `<strong>${escapeHtml(t('Preview:'))}</strong> ${systemId !== 'all'
                ? tn('This will clear scraped data from {count} game in {system}.', 'This will clear scraped data from {count} games in {system}.', data.count, {count: '<strong>' + data.count + '</strong>', system: escapeHtml(systemSelect.options[systemSelect.selectedIndex].text)})
                : tn('This will clear scraped data from {count} game (all systems).', 'This will clear scraped data from {count} games (all systems).', data.count, {count: '<strong>' + data.count + '</strong>'})}
                <br><small class="text-muted">${escapeHtml(t('Fields: description, genre, publisher, developer, players, modes, ratings, scores, images, etc.'))}</small>`);
        } else {
            showResultError(resultDiv, data.error || t('Failed to preview'));
        }
    } catch (error) {
        console.error('Error previewing clear:', error);
        showResultError(resultDiv, t('Network error'));
    }
}

async function clearScrapedData() {
    const systemSelect = document.getElementById('clearScrapedSystemSelect');
    const systemId = systemSelect.value;
    const deleteImages = document.getElementById('clearImagesCheckbox').checked;
    const resultDiv = document.getElementById('clearScrapedResult');
    const btn = document.getElementById('clearScrapedBtn');
    
    // Confirm first
    const systemName = systemId === 'all' ? t('ALL SYSTEMS') : systemSelect.options[systemSelect.selectedIndex].text;
    
    // Pass 45.4 — escape system name; opt in to HTML for the formatting.
    showConfirm(
        '⚠️ ' + t('Clear Scraped Data'),
        t('This will clear all scraped metadata from games in {system}.', {system: '<strong>' + escapeHtml(systemName) + '</strong>'}) + '<br><br>'
         + (deleteImages ? '<strong style="color: var(--neon-red-text);">⚠️ ' + t('Downloaded images will also be deleted!') + '</strong><br><br>' : '')
         + t('This cannot be undone. Are you sure?'),
        async () => {
            const restoreButton = setButtonBusy(btn, t('Clearing...'));
            
            try {
                const response = await fetch('/api/clear-scraped-data', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        system_id: systemId === 'all' ? null : parseInt(systemId),
                        delete_images: deleteImages
                    })
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showResultBox(resultDiv, 'success', `✅ ${tn('Cleared scraped data from {count} game.', 'Cleared scraped data from {count} games.', data.cleared, {count: '<strong>' + formatNumber(data.cleared) + '</strong>'})}${data.images_deleted ? ' ' + tn('Deleted {count} image file.', 'Deleted {count} image files.', data.images_deleted, {count: '<strong>' + data.images_deleted + '</strong>'}) : ''}`);
                } else {
                    showResultError(resultDiv, data.error || t('Failed to clear data'));
                }
            } catch (error) {
                console.error('Error clearing scraped data:', error);
                showResultError(resultDiv, t('Network error'));
            } finally {
                restoreButton();
            }
        },
        {allowHtml: true}
    );
}

// Orphaned Media Cleanup
let orphanedMediaList = null;

async function previewOrphanedMedia() {
    const btn = document.getElementById('previewOrphanedBtn');
    const resultDiv = document.getElementById('orphanedMediaResult');
    const cleanBtn = document.getElementById('cleanOrphanedBtn');
    
    const restoreButton = setButtonBusy(btn, t('Scanning...'));
    resultDiv.style.display = 'none';
    cleanBtn.style.display = 'none';
    
    try {
        const response = await fetch('/api/orphaned-media/preview');
        const data = await response.json();
        
        if (data.success) {
            orphanedMediaList = data.files;
            const totalSize = data.total_size_mb ? data.total_size_mb.toFixed(2) : '0';
            if (data.files.length === 0) {
                showResultBox(resultDiv, 'success', `✅ ${escapeHtml(t('No orphaned media files found. All files are linked to existing games.'))}`);
            } else {
                // Group by type for summary
                const byType = {};
                data.files.forEach(f => {
                    const type = f.type || 'other';
                    if (!byType[type]) byType[type] = [];
                    byType[type].push(f);
                });
                
                let summaryHtml = Object.entries(byType).map(([type, files]) => 
                    `<li><strong>${escapeHtml(type)}</strong>: ${escapeHtml(tn('{count} file', '{count} files', files.length))}</li>`
                ).join('');
                
                showResultBox(resultDiv, 'warning', `<strong>${escapeHtml(tn('Found {count} orphaned file ({size} MB)', 'Found {count} orphaned files ({size} MB)', data.files.length, {size: formatNumber(totalSize)}))}</strong>
                <ul style="margin: 0.5rem 0 0 1rem; padding: 0;">
                ${summaryHtml}
                </ul>`);
                cleanBtn.style.display = 'inline-flex';
            }
        } else {
            showResultError(resultDiv, data.error || t('Failed to scan for orphaned files'));
        }
    } catch (error) {
        console.error('Error scanning orphaned media:', error);
        showResultError(resultDiv, t('Network error'));
    } finally {
        restoreButton();
    }
}

async function cleanOrphanedMedia() {
    if (!orphanedMediaList || orphanedMediaList.length === 0) {
        showModal('⚠️ ' + t('No Files'), t('Please scan for orphaned files first.'));
        return;
    }
    
    showConfirm(
        '⚠️ ' + t('Delete Orphaned Files'),
        t('Orphaned media files to delete permanently: {count}. This action cannot be undone.<br><br>Proceed?', {count: orphanedMediaList.length}),
        async function() {
            const btn = document.getElementById('cleanOrphanedBtn');
            const resultDiv = document.getElementById('orphanedMediaResult');
            
            const restoreButton = setButtonBusy(btn, t('Deleting...'));
            
            try {
                // Pass 48.4 — echo back the scan-start time from the preview
                // so the server skips files a scraper touched during the
                // preview→clean window (the orphan dicts all carry the same
                // scan_started_at recorded when /preview ran).
                const previewScanStart = orphanedMediaList[0] && orphanedMediaList[0].scan_started_at;
                const response = await fetch('/api/orphaned-media/clean', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ scan_started_at: previewScanStart })
                });
                const data = await response.json();
                
                if (data.success) {
                    showResultBox(resultDiv, 'success', `✅ ${tn('Deleted {count} orphaned file.', 'Deleted {count} orphaned files.', data.deleted, {count: '<strong>' + formatNumber(data.deleted) + '</strong>'})}${data.freed_mb ? ' ' + t('Freed {size} MB of disk space.', {size: '<strong>' + formatNumber(data.freed_mb.toFixed(2)) + '</strong>'}) : ''}${data.errors > 0 ? ` <span style="color: var(--neon-orange);">⚠️ ${escapeHtml(tn('{count} file could not be deleted.', '{count} files could not be deleted.', data.errors))}</span>` : ''}`);
                    orphanedMediaList = null;
                    btn.style.display = 'none';
                } else {
                    showResultError(resultDiv, data.error || t('Failed to delete files'));
                }
            } catch (error) {
                console.error('Error cleaning orphaned media:', error);
                showResultError(resultDiv, t('Network error'));
            } finally {
                restoreButton();
            }
        },
        // showConfirm shows text by default; this message embeds <br> tags
        // (and only a numeric count — no user input), so it opts into HTML.
        {allowHtml: true}
    );
}

// Missing Media References (inverse of orphaned-media: DB refs with no file)
let missingMediaRefsCount = 0;

function _escMediaField(f) {
    return escapeHtml(String(f == null ? '' : f));
}

async function previewMissingMediaRefs() {
    const btn = document.getElementById('previewMissingRefsBtn');
    const resultDiv = document.getElementById('missingMediaRefsResult');
    const clearBtn = document.getElementById('clearMissingRefsBtn');

    const restoreButton = setButtonBusy(btn, t('Scanning...'));
    resultDiv.style.display = 'none';
    clearBtn.style.display = 'none';

    try {
        const response = await fetch('/api/missing-media-refs/preview');
        const data = await response.json();

        if (data.success) {
            missingMediaRefsCount = data.ref_count || 0;
            const guarded = data.guarded || [];

            let guardHtml = '';
            if (guarded.length > 0) {
                const items = guarded.map(g =>
                    `<li><strong>${_escMediaField(g.field)}</strong>: ${escapeHtml(tn('{count} reference', '{count} references', g.count))}</li>`
                ).join('');
                guardHtml = resultBoxHtml('warning', `⚠️ ${ t('Some media folders or files could not be checked: they look missing or empty, or cannot be read (possibly an unmounted drive, a bulk deletion or a permission problem). Their references were <strong>kept, not cleared</strong>, to protect against wiping your whole library by accident:') }
                    <ul style="margin: 0.5rem 0 0 1rem; padding: 0;">${items}</ul>
                    ${escapeHtml(t('Re-mount the media folder or fix its permissions (or re-scrape) and scan again.'))}`, 'margin: 0 0 var(--spacing-md) 0;');
            }

            if (missingMediaRefsCount === 0) {
                showResultBox(resultDiv, 'success', `✅ ${escapeHtml(t('No clearable missing-media references found.'))}`, guardHtml);
            } else {
                showResultBox(resultDiv, 'warning', `${t('References to files no longer on disk: {refs}. Games affected: {games}.', {refs: '<strong>' + formatNumber(missingMediaRefsCount) + '</strong>', games: data.game_count})}`, guardHtml);
                clearBtn.style.display = 'inline-flex';
            }
        } else {
            showResultError(resultDiv, data.error || t('Failed to scan for missing media references'));
        }
    } catch (error) {
        console.error('Error scanning missing media references:', error);
        showResultError(resultDiv, t('Network error'));
    } finally {
        restoreButton();
    }
}

async function clearMissingMediaRefs() {
    if (!missingMediaRefsCount) {
        showModal('⚠️ ' + t('Nothing to Clear'), t('Please scan for missing media references first.'));
        return;
    }

    showConfirm(
        '⚠️ ' + t('Clear Missing References'),
        t('Database references to clear: {count}. They point to media files that no longer exist on disk, so scrapers can download them again. Your game entries are not affected.<br><br>Proceed?', {count: missingMediaRefsCount}),
        async function() {
            const btn = document.getElementById('clearMissingRefsBtn');
            const resultDiv = document.getElementById('missingMediaRefsResult');

            const restoreButton = setButtonBusy(btn, t('Clearing...'));

            try {
                const response = await fetch('/api/missing-media-refs/clear', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: '{}'
                });
                const data = await response.json();

                if (data.success) {
                    const guarded = data.guarded || [];
                    const guardNote = guarded.length > 0
                        ? ` <span style="color: var(--neon-orange);">⚠️ ${escapeHtml(tn('{count} reference in a missing, empty or unreadable folder was preserved.', '{count} references in missing, empty or unreadable folders were preserved.', guarded.reduce((n, g) => n + g.count, 0)))}</span>`
                        : '';
                    showResultBox(resultDiv, 'success', `✅ ${t('References cleared: {refs}. Games affected: {games}.', {refs: '<strong>' + formatNumber(data.cleared) + '</strong>', games: '<strong>' + data.game_count + '</strong>'})}${guardNote}`);
                    missingMediaRefsCount = 0;
                    btn.style.display = 'none';
                } else {
                    showResultError(resultDiv, data.error || t('Failed to clear references'));
                }
            } catch (error) {
                console.error('Error clearing missing media references:', error);
                showResultError(resultDiv, t('Network error'));
            } finally {
                restoreButton();
            }
        },
        {allowHtml: true}
    );
}

async function optimizeDatabase() {
    const btn = document.getElementById('optimizeDbBtn');
    const resultDiv = document.getElementById('optimizeDbResult');

    const restoreButton = setButtonBusy(btn, t('Optimizing...'));
    resultDiv.style.display = 'none';

    try {
        const response = await fetch('/api/database/optimize', { method: 'POST' });
        const data = await response.json();
        if (data.success) {
            const saved = (data.size_before_mb - data.size_after_mb).toFixed(2);
            showResultBox(resultDiv, 'success', `✅ ${t('Database optimized successfully in {seconds}s.', {seconds: '<strong>' + formatNumber(data.duration_seconds) + '</strong>'})}<br>
                ${t('Size: {before} MB → {after} MB', {before: '<strong>' + formatNumber(data.size_before_mb) + '</strong>', after: '<strong>' + formatNumber(data.size_after_mb) + '</strong>'})}
                ${saved > 0 ? ' ' + t('(saved {size} MB)', {size: '<strong>' + formatNumber(saved) + '</strong>'}) : ''}`);
        } else {
            showResultError(resultDiv, data.error || t('Failed to optimize database'));
        }
    } catch (error) {
        console.error('Error optimizing database:', error);
        showResultError(resultDiv, t('Network error'));
    } finally {
        restoreButton();
    }
}
