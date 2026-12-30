/* =============================================================================
   RETRODB - Museum Page JavaScript
   Page-specific (NOT bundled) — handles AI generation, controller images,
   timeline filtering, and tab navigation.
   ============================================================================= */

// =============================================================================
// BULK GENERATION
// =============================================================================

let _pollTimer = null;

// AI writing and background removal can run for minutes: these requests wait
// that long rather than the usual 30 s, so a slow job is not reported as
// failed (and paid for twice) while the server finishes it.
const MUSEUM_LONG_REQUEST_MS = 5 * 60 * 1000;
function _longRequest() {
    return { signal: AbortSignal.timeout(MUSEUM_LONG_REQUEST_MS) };
}

function startBulkGenerate() {
    showConfirm(
        t('Generate All Museum Content'),
        t('This will use your configured AI provider to generate history and top games for all systems. This may take several minutes and use API credits. Continue?'),
        function () {
            _doBulkGenerate(false);
        }
    );
}

function _doBulkGenerate(overwrite) {
    const btn = document.getElementById('generateAllBtn');
    if (btn) btn.disabled = true;

    API.post('/api/museum/generate-all', { overwrite: overwrite })
        .then(function (data) {
            if (data.success) {
                showNotification(t('Museum generation started'), 'info');
                _showProgress();
                _startPolling();
            } else {
                showNotification(data.error || t('Failed to start generation'), 'error');
                if (btn) btn.disabled = false;
            }
        })
        .catch(function (err) {
            showNotification((err && err.data && err.data.error) || t('Failed to start generation'), 'error');
            if (btn) btn.disabled = false;
        });
}

function cancelBulkGenerate() {
    API.post('/api/museum/cancel-generate')
        .then(function (data) {
            if (data.success) {
                showNotification(t('Cancellation requested'), 'warning');
            }
        })
        .catch(function (err) {
            // API.post rejects on HTTP error / 30s timeout; surface it instead
            // of leaving an unhandled rejection and no user feedback.
            showNotification((err && err.data && err.data.error) || t('Cancel request failed'), 'warning');
        });
}

function _showProgress() {
    var el = document.getElementById('generateProgress');
    if (el) el.style.display = '';
    // A finished run disables Cancel; a new run needs it back (PASS-59-277).
    var cancelBtn = document.getElementById('cancelGenBtn');
    if (cancelBtn) cancelBtn.disabled = false;
}

function _hideProgress() {
    var el = document.getElementById('generateProgress');
    if (el) el.style.display = 'none';
}

var _pollMisses = 0;

function _startPolling() {
    if (_pollTimer) clearInterval(_pollTimer);
    _pollMisses = 0;
    _pollTimer = setInterval(_pollStatus, 2000);
}

function _stopPolling() {
    if (_pollTimer) {
        clearInterval(_pollTimer);
        _pollTimer = null;
    }
}

function _pollStatus() {
    API.get('/api/museum/generate-status')
        .then(function (s) {
            // A reply still in flight when an earlier one stopped polling
            // would announce the finished run a second time.
            if (!_pollTimer) return;
            _pollMisses = 0;
            // Update UI
            var pct = s.total_systems > 0
                ? Math.round((s.current_index / s.total_systems) * 100)
                : 0;

            var bar = document.getElementById('progressBar');
            if (bar) bar.style.width = pct + '%';

            var cur = document.getElementById('progressCurrent');
            if (cur) cur.textContent = formatNumber(s.current_index);

            var tot = document.getElementById('progressTotal');
            if (tot) tot.textContent = formatNumber(s.total_systems);

            var suc = document.getElementById('progressSuccess');
            if (suc) suc.textContent = formatNumber(s.success_count);

            var skip = document.getElementById('progressSkipped');
            if (skip) skip.textContent = formatNumber(s.skipped_count);

            var fail = document.getElementById('progressFailed');
            if (fail) fail.textContent = formatNumber(s.failed_count);

            var sys = document.getElementById('progressSystem');
            if (sys) sys.textContent = s.current_system_name || '...';

            var title = document.getElementById('progressTitle');
            if (title) {
                if (s.cancelled) {
                    title.textContent = t('Cancelled');
                } else if (s.completed) {
                    title.textContent = t('Complete!');
                } else {
                    title.textContent = t('Generating content...');
                }
            }

            // Stop polling when done
            if (!s.running) {
                _stopPolling();
                var btn = document.getElementById('generateAllBtn');
                if (btn) btn.disabled = false;

                var cancelBtn = document.getElementById('cancelGenBtn');
                if (cancelBtn) cancelBtn.disabled = true;

                if (s.error_message) {
                    showNotification(s.error_message, 'error');
                } else if (s.cancelled) {
                    showNotification(t('Generation cancelled'), 'warning');
                } else {
                    showNotification(
                        t('Generation complete: {generated} generated, {skipped} skipped, {failed} failed', {
                            generated: formatNumber(s.success_count),
                            skipped: formatNumber(s.skipped_count),
                            failed: formatNumber(s.failed_count)
                        }),
                        'success'
                    );
                    // Reload to show updated content indicators
                    setTimeout(function () { location.reload(); }, 2000);
                }
            }
        })
        .catch(function () {
            // A blip is ignored; if RetroDB stays unreachable, stop and say
            // so rather than polling behind a frozen bar (PASS-59-277).
            if (_pollTimer && ++_pollMisses >= 15) {
                _stopPolling();
                showNotification(t('Lost contact with RetroDB. Reload the page to see the generation progress.'), 'error');
                var btn = document.getElementById('generateAllBtn');
                if (btn) btn.disabled = false;
            }
        });
}


// =============================================================================
// SINGLE SYSTEM GENERATION
// =============================================================================

function generateContent(systemId) {
    var btn = document.getElementById('generateBtn');
    if (btn) {
        btn.disabled = true;
        btn.textContent = t('Generating...');
    }

    API.post('/api/museum/generate/' + systemId, {}, _longRequest())
        .then(function (data) {
            if (data.success) {
                showNotification(t('Content generated successfully'), 'success');
                // Reload to display new content
                setTimeout(function () { location.reload(); }, 1000);
            } else {
                showNotification(data.error || t('Generation failed'), 'error');
                if (btn) {
                    btn.disabled = false;
                    btn.textContent = t('Generate Content');
                }
            }
        })
        .catch(function (err) {
            showNotification(err.status ? err.message : t('Generation request failed'), 'error');
            if (btn) {
                btn.disabled = false;
                btn.textContent = t('Generate Content');
            }
        });
}


// =============================================================================
// CONTROLLER IMAGES
// =============================================================================

// The controller's card, or null. Only a whole-number ID is put into the
// selector.
function _controllerCard(controllerId) {
    var id = parseInt(controllerId, 10);
    if (!Number.isFinite(id)) return null;
    return document.querySelector('[data-controller-id="' + id + '"]');
}

// Pass 36.3 — rebuilt via DOM API + addEventListener so an attacker-
// controlled controller ID or filename can't close the attribute or
// smuggle a JS payload. Event listeners close over the coerced integer,
// which means no stringification and no opportunity for injection.
function _updateControllerImage(controllerId, imageFilename) {
    var card = _controllerCard(controllerId);
    if (!card) return;
    var safeControllerId = parseInt(controllerId, 10);
    var imgContainer = card.querySelector('.museum-controller-image');
    if (!imgContainer) return;

    var fileInput = imgContainer.querySelector('input[type="file"]');

    var img = document.createElement('img');
    img.setAttribute('src', '/static/images/controllers/' + encodeURIComponent(imageFilename) + '?t=' + Date.now());
    var nameEl = card.querySelector('.museum-controller-name');
    var name = nameEl ? nameEl.textContent : t('Controller');
    img.setAttribute('alt', name);
    img.setAttribute('title', imageFilename);
    img.setAttribute('loading', 'lazy');
    img.setAttribute('role', 'button');
    img.setAttribute('tabindex', '0');
    img.setAttribute('aria-label', t('Enlarge {name}', {name: name}));
    img.addEventListener('click', function () { openControllerLightbox(img); });

    // The same three buttons the page draws for a card with a picture
    // (templates/museum/_parts/controllers.html).
    var actions = document.createElement('div');
    actions.className = 'museum-controller-image-actions';
    [
        [t('Remove BG'), t('Remove background'), removeControllerBg],
        [t('Search'), t('Search for a new image'), fetchControllerImage],
        [t('Upload'), t('Upload your own image'), uploadControllerImage]
    ].forEach(function (spec) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'btn btn-xs btn-ghost';
        b.textContent = spec[0];
        b.title = spec[1];
        b.addEventListener('click', function (e) {
            e.stopPropagation();
            spec[2](safeControllerId);
        });
        actions.appendChild(b);
    });

    imgContainer.replaceChildren(img, actions);
    if (fileInput) imgContainer.appendChild(fileInput);
}

function _resetPlaceholder(controllerId) {
    var card = _controllerCard(controllerId);
    if (!card) return;
    var safeControllerId = parseInt(controllerId, 10);
    var imgContainer = card.querySelector('.museum-controller-image');
    if (!imgContainer) return;

    // A card that already has a picture keeps it: just clear the progress.
    var overlay = imgContainer.querySelector('.museum-controller-upload-overlay');
    if (overlay) overlay.remove();
    if (imgContainer.querySelector('img')) return;

    var fileInput = imgContainer.querySelector('input[type="file"]');
    var placeholder = imgContainer.querySelector('.museum-controller-placeholder');
    if (!placeholder) {
        placeholder = document.createElement('div');
        placeholder.className = 'museum-controller-placeholder';
        imgContainer.insertBefore(placeholder, fileInput);
    }

    var icon = document.createElement('span');
    // 🕹️ — controller glyph with variation selector
    icon.textContent = '🕹️';

    var actions = document.createElement('div');
    actions.className = 'museum-controller-image-actions';
    var searchBtn = document.createElement('button');
    searchBtn.type = 'button';
    searchBtn.className = 'btn btn-sm btn-ghost';
    searchBtn.textContent = t('Search');
    searchBtn.addEventListener('click', function () { fetchControllerImage(safeControllerId); });
    var uploadBtn = document.createElement('button');
    uploadBtn.type = 'button';
    uploadBtn.className = 'btn btn-sm btn-ghost';
    uploadBtn.textContent = t('Upload');
    uploadBtn.addEventListener('click', function () { uploadControllerImage(safeControllerId); });
    actions.append(searchBtn, uploadBtn);

    placeholder.replaceChildren(icon, actions);
}

function _showControllerOverlay(controllerId, message) {
    var card = _controllerCard(controllerId);
    var imgContainer = card ? card.querySelector('.museum-controller-image') : null;
    if (!imgContainer) return;
    // Remove any existing overlay
    var existing = imgContainer.querySelector('.museum-controller-upload-overlay');
    if (existing) existing.remove();
    var overlay = document.createElement('div');
    overlay.className = 'museum-controller-upload-overlay';
    overlay.innerHTML = '<div class="loading-spinner-small"></div><span class="museum-controller-upload-text">' + escapeHtml(message) + '</span>';
    imgContainer.appendChild(overlay);
}

function _removeControllerOverlay(controllerId) {
    var card = _controllerCard(controllerId);
    if (!card) return;
    var overlay = card.querySelector('.museum-controller-upload-overlay');
    if (overlay) overlay.remove();
}

function removeControllerBg(controllerId) {
    _showControllerOverlay(controllerId, t('Removing background\u2026'));

    API.post('/api/museum/controller-image-removebg/' + controllerId, {}, _longRequest())
        .then(function (data) {
            _removeControllerOverlay(controllerId);
            if (data.success && data.image) {
                showNotification(t('Background removed'), 'success');
                _updateControllerImage(controllerId, data.image);
            } else {
                // The picture is unchanged; a reload here wiped this message.
                showNotification(data.error || t('Background removal failed'), 'error');
            }
        })
        .catch(function (err) {
            _removeControllerOverlay(controllerId);
            showNotification((err && err.data && err.data.error) || t('Background removal failed'), 'error');
        });
}

function fetchControllerImage(controllerId) {
    var card = _controllerCard(controllerId);
    var placeholder = card ? card.querySelector('.museum-controller-placeholder') : null;
    if (placeholder) {
        placeholder.innerHTML = `<span class="spinner"></span><span class="text-muted" style="font-size:0.75rem">${escapeHtml(t('Searching & removing background...'))}</span>`;
    } else {
        // A card with a picture shows its progress over the picture.
        _showControllerOverlay(controllerId, t('Searching & removing background...'));
    }

    API.post('/api/museum/controller-image/' + controllerId, {}, _longRequest())
        .then(function (data) {
            if (data.success && data.image) {
                showNotification(t('Controller image saved'), 'success');
                _updateControllerImage(controllerId, data.image);
            } else {
                showNotification(data.error || t('Failed to fetch image'), 'error');
                _resetPlaceholder(controllerId);
            }
        })
        .catch(function (err) {
            showNotification((err && err.data && err.data.error) || t('Failed to fetch controller image'), 'error');
            _resetPlaceholder(controllerId);
        });
}

function uploadControllerImage(controllerId) {
    var fileInput = document.getElementById('ctrlUpload' + controllerId);
    if (fileInput) fileInput.click();
}

function handleControllerUpload(controllerId, input) {
    if (!input.files || !input.files[0]) return;

    var file = input.files[0];
    var maxBytes = Number(input.dataset.maxBytes);
    if (file.size > maxBytes) {
        showNotification(t('Image must be under {size}', {size: formatBytes(maxBytes)}), 'error');
        input.value = '';
        return;
    }

    // OK uploads, with or without the background removed; Cancel and
    // Escape upload nothing (PASS-59-283: both used to upload).
    showConfirm(
        t('Upload Controller Image'),
        '<label style="display: inline-flex; gap: var(--spacing-sm); align-items: center;"><input type="checkbox" id="ctrlUploadRemoveBg" checked> '
            + escapeHtml(t('Remove background from the uploaded image?')) + '</label>',
        function () {
            var box = document.getElementById('ctrlUploadRemoveBg');
            _doUpload(controllerId, file, !box || box.checked);
        },
        {allowHtml: true}
    );
    input.value = '';
}

function _doUpload(controllerId, file, removeBg) {
    var msg = removeBg ? t('Uploading & removing background\u2026') : t('Uploading\u2026');
    _showControllerOverlay(controllerId, msg);

    var formData = new FormData();
    formData.append('image', file);
    formData.append('remove_bg', removeBg ? 'true' : 'false');

    API.postForm('/api/museum/controller-image-upload/' + controllerId, formData, _longRequest())
        .then(function (data) {
            _removeControllerOverlay(controllerId);
            if (data.success && data.image) {
                if (data.warning) showNotification(data.warning, 'warning');
                else showNotification(t('Controller image uploaded'), 'success');
                _updateControllerImage(controllerId, data.image);
            } else {
                showNotification(data.error || t('Upload failed'), 'error');
                _resetPlaceholder(controllerId);
            }
        })
        .catch(function (err) {
            _removeControllerOverlay(controllerId);
            showNotification((err && err.data && err.data.error) || t('Upload failed'), 'error');
            _resetPlaceholder(controllerId);
        });

    // Clear the file input for potential re-use
    var fileInput = document.getElementById('ctrlUpload' + controllerId);
    if (fileInput) fileInput.value = '';
}

function fetchAllControllerImages(systemId) {
    showConfirm(
        t('Fetch All Controller Images'),
        t('This will search for and download images for all controllers without images. Continue?'),
        function () {
            API.post('/api/museum/controller-images-bulk/' + systemId)
                .then(function (data) {
                    if (data.success) {
                        _ctrlFetchShow(true);
                        _ctrlFetchPoll();
                    } else {
                        showNotification(data.error || t('Bulk fetch failed'), 'error');
                    }
                })
                .catch(function (err) {
                    showNotification((err && err.message) || t('Bulk fetch request failed'), 'error');
                });
        }
    );
}

// PASS-59-116 — the fetch runs as a background job; poll its status.
var _ctrlFetchTimer = null;
var _ctrlFetchMisses = 0;
var CTRL_FETCH_MAX_MISSES = 6;   // about 30 s of failed status reads

function _ctrlFetchShow(running) {
    var btn = document.getElementById('ctrlFetchAllBtn');
    var progress = document.getElementById('ctrlFetchProgress');
    var cancel = document.getElementById('ctrlFetchCancelBtn');
    if (btn) btn.disabled = running;
    if (progress) progress.style.display = running ? '' : 'none';
    if (cancel) cancel.style.display = running ? '' : 'none';
}

function _ctrlFetchPoll() {
    clearTimeout(_ctrlFetchTimer);
    API.get('/api/museum/controller-images-bulk/status')
        .then(function (s) {
            _ctrlFetchMisses = 0;
            var progress = document.getElementById('ctrlFetchProgress');
            if (s.running) {
                if (progress) {
                    progress.textContent = t('Fetching images: {done} of {total}', {
                        done: formatNumber(s.processed), total: formatNumber(s.total)
                    });
                }
                _ctrlFetchTimer = setTimeout(_ctrlFetchPoll, 2000);
                return;
            }
            _ctrlFetchShow(false);
            if (s.error) {
                showNotification(s.error, 'error');
                return;
            }
            showNotification(
                (s.cancelled ? t('Image fetch cancelled.') + ' ' : '') +
                t('{fetched} fetched, {skipped} skipped, {failed} failed', {fetched: s.success, skipped: s.skipped, failed: s.failed}),
                s.success > 0 ? 'success' : 'warning'
            );
            if (s.success > 0) {
                setTimeout(function () { location.reload(); }, 1500);
            }
        })
        .catch(function () {
            if (++_ctrlFetchMisses >= CTRL_FETCH_MAX_MISSES) {
                _ctrlFetchMisses = 0;
                _ctrlFetchShow(false);
                showNotification(t('Lost touch with the image fetch. Reload the page to see how it went.'), 'error');
                return;
            }
            _ctrlFetchTimer = setTimeout(_ctrlFetchPoll, 5000);
        });
}

function cancelControllerImageFetch() {
    API.post('/api/museum/controller-images-bulk/cancel')
        .then(function (data) {
            if (!data.success) showNotification(data.error || t('Cancel failed'), 'error');
        })
        .catch(function () {
            showNotification(t('Cancel failed'), 'error');
        });
}

function _ctrlFetchResume() {
    var btn = document.getElementById('ctrlFetchAllBtn');
    if (!btn) return;
    API.get('/api/museum/controller-images-bulk/status')
        .then(function (s) {
            if (s.running && String(s.system_id) === btn.dataset.systemId) {
                _ctrlFetchShow(true);
                _ctrlFetchPoll();
            }
        })
        .catch(function () { /* nothing running */ });
}


// =============================================================================
// TIMELINE FILTERING (Landing Page)
// =============================================================================

function filterMuseumSystems() {
    var search = (document.getElementById('museumSearch') || {}).value || '';
    search = search.toLowerCase().trim();

    var typeFilter = (document.getElementById('museumTypeFilter') || {}).value || '';

    // Persist filter state
    Storage.set('museum_search', search);
    Storage.set('museum_type_filter', typeFilter);

    // PASS-59-181 — each view marks its groups (a hall, a gallery, a family
    // line) and the systems in them; a group with nothing left is hidden.
    var shown = 0;
    document.querySelectorAll('[data-museum-group]').forEach(function (group) {
        var visibleCount = 0;
        group.querySelectorAll('[data-museum-item]').forEach(function (card) {
            var name = card.getAttribute('data-name') || '';
            var type = card.getAttribute('data-type') || '';

            var matchSearch = !search || name.indexOf(search) !== -1;
            var matchType = !typeFilter || type === typeFilter;

            card.style.display = matchSearch && matchType ? '' : 'none';
            if (matchSearch && matchType) visibleCount++;
        });
        group.style.display = visibleCount > 0 ? '' : 'none';
        shown += visibleCount;
    });
    var none = document.getElementById('museumNoMatch');
    if (none) none.hidden = shown > 0 || !document.querySelector('[data-museum-item]');
}

// The gallery's order (PASS-59-181): each wall keeps its exhibits, re-sorted.
function sortMuseumExhibits() {
    var order = (document.getElementById('museumSort') || {}).value || 'old';
    Storage.set('museum_sort', order);
    var byYear = function (a, b) { return Number(a.dataset.year) - Number(b.dataset.year); };
    // An undated exhibit carries year 9999 (museum/_parts/item_attrs.html), so it
    // sorts last oldest-first; newest-first must not put it at the top.
    var undated = function (el) { return el.dataset.year === '9999'; };
    var compare = {
        old: byYear,
        new: function (a, b) { return (undated(a) - undated(b)) || byYear(b, a); },
        maker: function (a, b) { return a.dataset.maker.localeCompare(b.dataset.maker) || byYear(a, b); },
        games: function (a, b) { return Number(b.dataset.games) - Number(a.dataset.games); }
    }[order] || byYear;
    document.querySelectorAll('[data-museum-sortable]').forEach(function (wall) {
        Array.prototype.slice.call(wall.children).sort(compare).forEach(function (item) {
            wall.appendChild(item);
        });
    });
}

function _restoreMuseumFilters() {
    var savedSearch = Storage.get('museum_search', '');
    var savedType = Storage.get('museum_type_filter', '');
    var sortSelect = document.getElementById('museumSort');
    var savedSort = Storage.get('museum_sort', 'old');
    if (sortSelect && savedSort !== 'old') {
        sortSelect.value = savedSort;
        sortMuseumExhibits();
    }

    var searchInput = document.getElementById('museumSearch');
    var typeSelect = document.getElementById('museumTypeFilter');

    if (searchInput && savedSearch) searchInput.value = savedSearch;
    if (typeSelect && savedType) typeSelect.value = savedType;

    // Apply filters if any were restored
    if (savedSearch || savedType) filterMuseumSystems();
}

function _saveScrollPosition() {
    if (document.getElementById('museumTimeline')) {
        Storage.set('museum_scroll_y', window.scrollY);
    }
}

function _restoreScrollPosition() {
    var savedY = Storage.get('museum_scroll_y', 0);
    if (savedY > 0) {
        // Use requestAnimationFrame to ensure layout is complete
        requestAnimationFrame(function () {
            window.scrollTo(0, savedY);
        });
    }
}


// =============================================================================
// CONTROLLER IMAGE LIGHTBOX
// =============================================================================

var _lightboxImages = [];
var _lightboxIndex = 0;

function _collectControllerImages() {
    _lightboxImages = [];
    // Each view lays its controllers out differently (PASS-59-181); all mark
    // the item with data-controller-id and the picture's alt is its name.
    document.querySelectorAll('[data-controller-id]').forEach(function (card) {
        var img = card.querySelector('.museum-controller-image > img');
        if (img) _lightboxImages.push({ src: img.src, title: img.alt || '' });
    });
}

function openControllerLightbox(imgEl) {
    _collectControllerImages();
    var clickedSrc = imgEl.src;
    _lightboxIndex = 0;
    for (var i = 0; i < _lightboxImages.length; i++) {
        if (_lightboxImages[i].src === clickedSrc) {
            _lightboxIndex = i;
            break;
        }
    }
    _updateControllerLightbox();
    var lb = document.getElementById('museumControllerLightbox');
    if (lb) {
        lb.classList.add('active');
        if (window.ModalFocusTrap) {
            // Pass 36.8 — arrow navigation hosted by the focus trap.
            ModalFocusTrap.activate(lb, imgEl, {
                onEscape: closeControllerLightbox,
                onArrowLeft: function () { navigateControllerLightbox(-1); },
                onArrowRight: function () { navigateControllerLightbox(1); },
            });
        }
    }
}

function closeControllerLightbox() {
    var lb = document.getElementById('museumControllerLightbox');
    if (lb) lb.classList.remove('active');
    if (window.ModalFocusTrap) ModalFocusTrap.deactivate();
}

function navigateControllerLightbox(delta) {
    if (_lightboxImages.length === 0) return;
    _lightboxIndex += delta;
    if (_lightboxIndex < 0) _lightboxIndex = _lightboxImages.length - 1;
    if (_lightboxIndex >= _lightboxImages.length) _lightboxIndex = 0;
    _updateControllerLightbox();
}

function _updateControllerLightbox() {
    var img = document.getElementById('museumLightboxImage');
    var title = document.getElementById('museumLightboxTitle');
    var prevBtn = document.querySelector('.museum-lightbox-nav.prev');
    var nextBtn = document.querySelector('.museum-lightbox-nav.next');

    if (_lightboxImages.length === 0) return;

    var entry = _lightboxImages[_lightboxIndex];
    if (img) img.src = entry.src;
    if (title) title.textContent = entry.title;

    var showNav = _lightboxImages.length > 1;
    if (prevBtn) prevBtn.style.display = showNav ? '' : 'none';
    if (nextBtn) nextBtn.style.display = showNav ? '' : 'none';
}

// =============================================================================
// HARDWARE IMAGE LIGHTBOX
// =============================================================================

function openHardwareLightbox(imgEl) {
    var lb = document.getElementById('museumHardwareLightbox');
    var lbImg = document.getElementById('museumHwLightboxImage');
    var lbTitle = document.getElementById('museumHwLightboxTitle');
    if (!lb || !lbImg) return;

    // A hall card's zoom button names its picture in data-src / data-title.
    lbImg.src = imgEl.dataset.src || imgEl.src;
    if (lbTitle) lbTitle.textContent = imgEl.dataset.title || imgEl.alt || '';
    lb.classList.add('active');
    if (window.ModalFocusTrap) {
        ModalFocusTrap.activate(lb, imgEl, { onEscape: closeHardwareLightbox });
    }
}

function closeHardwareLightbox() {
    var lb = document.getElementById('museumHardwareLightbox');
    if (lb) lb.classList.remove('active');
    if (window.ModalFocusTrap) ModalFocusTrap.deactivate();
}

// =============================================================================
// TURNABLE 3D MODEL (PASS-59-345, drawn by hardware-model.js)
// =============================================================================

// The page has one viewer (#hardwareModel). The hall and the encyclopedia
// show the console's model on the page, the gallery on its plinth; a
// controller's model still opens in the dialog, so the viewer moves there and
// back (PASS-59-181).
function _modelToDialog() {
    var viewer = document.getElementById('hardwareModel');
    var dialog = document.getElementById('museumModelDialog');
    if (viewer && dialog && viewer.parentNode !== dialog) {
        dialog.insertBefore(viewer, dialog.querySelector('.museum-model-footer'));
    }
}

function showInlineModel(stageId, url, spin) {
    var viewer = document.getElementById('hardwareModel');
    var stage = document.getElementById(stageId);
    if (!viewer || !stage || !window.HardwareModel) return;
    if (viewer.parentNode !== stage) stage.appendChild(viewer);
    HardwareModel.show(url, {spin: !!spin, focus: false});
}

// Photo / 3D tabs beside a console's picture (hall and encyclopedia).
function showHardwareTab(button, which) {
    var box = button.closest('[data-hw-tabs]');
    if (!box) return;
    box.querySelectorAll('[data-hw]').forEach(function (b) {
        b.setAttribute('aria-selected', b.dataset.hw === which ? 'true' : 'false');
    });
    box.querySelectorAll('[data-hw-panel]').forEach(function (panel) {
        panel.hidden = panel.dataset.hwPanel !== which;
    });
    if (which === '3d') {
        showInlineModel(box.dataset.modelStage, box.dataset.modelUrl, false);
    } else if (window.HardwareModel) {
        HardwareModel.hide();
    }
}

function openHardwareModel(button) {
    var dialog = document.getElementById('museumModelDialog');
    if (!dialog || !window.HardwareModel) return;
    _modelToDialog();
    var key = button.dataset.modelKey;
    document.getElementById('museumModelTitle').textContent = button.dataset.modelName || '';
    dialog.querySelectorAll('.museum-model-credit').forEach(function (p) {
        p.hidden = p.dataset.modelKey !== key;
    });
    dialog.classList.add('active');
    if (window.ModalFocusTrap) {
        ModalFocusTrap.activate(dialog, button, { onEscape: closeHardwareModel });
    }
    HardwareModel.show(button.dataset.modelUrl);
}

function closeHardwareModel() {
    var dialog = document.getElementById('museumModelDialog');
    if (dialog) dialog.classList.remove('active');
    if (window.HardwareModel) HardwareModel.hide();
    if (window.ModalFocusTrap) ModalFocusTrap.deactivate();
    _restoreInlineModel();
}

// After a controller's model closes, the console's own model goes back on
// the page where it was showing: the gallery's plinth or an open 3D tab.
function _restoreInlineModel() {
    var auto = document.querySelector('[data-autoshow-model]');
    if (auto) {
        showInlineModel(auto.id, auto.dataset.modelUrl, auto.dataset.spin === '1');
        return;
    }
    var tab = document.querySelector('[data-hw-tabs] [data-hw="3d"][aria-selected="true"]');
    if (tab) showHardwareTab(tab, '3d');
}

// =============================================================================
// VIEW SWITCH AND CONSOLE FACTS (PASS-59-181)
// =============================================================================

// Saves the person's view, then shows the page in it. If the save fails the
// page still shows the view once, through ?view=.
function setMuseumView(view) {
    API.post('/api/users/settings', { museum_view: view })
        .then(function () { window.location.href = window.location.pathname + window.location.hash; })
        .catch(function () { window.location.href = window.location.pathname + '?view=' + encodeURIComponent(view); });
}

function openFactsEditor(button) {
    var dialog = document.getElementById('museumFactsDialog');
    if (!dialog) return;
    dialog.classList.add('active');
    if (window.ModalFocusTrap) {
        ModalFocusTrap.activate(dialog, button, { onEscape: closeFactsEditor });
    }
}

function closeFactsEditor() {
    var dialog = document.getElementById('museumFactsDialog');
    if (dialog) dialog.classList.remove('active');
    if (window.ModalFocusTrap) ModalFocusTrap.deactivate();
}

function _wholeNumber(value) {
    value = String(value || '').replace(/[\s,]/g, '');
    return value === '' ? null : Number(value);
}

function saveFacts(form) {
    var body = {
        discontinued: _wholeNumber(form.discontinued.value),
        units_sold: _wholeNumber(form.units_sold.value),
        launch_price: form.launch_price.value,
        rival: form.rival.value
    };
    if ([body.discontinued, body.units_sold].some(function (n) { return n !== null && !Number.isInteger(n); })) {
        showNotification(t('Use whole numbers for the year and units sold.'), 'error');
        return;
    }
    API.post('/api/museum/facts/' + form.dataset.systemId, body)
        .then(function () { window.location.reload(); })
        .catch(function (err) {
            showNotification((err && err.data && err.data.error) || t('The facts could not be saved.'), 'error');
        });
}

// =============================================================================
// ENCYCLOPEDIA COMPARISON (PASS-59-181)
// =============================================================================

var MUSEUM_COMPARE_MAX = 3;

function _comparedBoxes() {
    var seen = {};
    return Array.prototype.filter.call(
        document.querySelectorAll('.museum-compare-tick input:checked'),
        function (box) { return seen[box.value] ? false : (seen[box.value] = true); });
}

// A system shows in its family line and in the A to Z list; both of its
// boxes follow the one that was ticked.
function toggleMuseumCompare(box) {
    if (box.checked && _comparedBoxes().filter(function (b) { return b.value !== box.value; }).length >= MUSEUM_COMPARE_MAX) {
        box.checked = false;
        showNotification(t('You can compare up to {max} systems.', {max: MUSEUM_COMPARE_MAX}), 'info');
        return;
    }
    document.querySelectorAll('.museum-compare-tick input[value="' + box.value + '"]').forEach(function (twin) {
        twin.checked = box.checked;
    });
    var count = _comparedBoxes().length;
    var tray = document.getElementById('museumCompareTray');
    if (tray) tray.hidden = count === 0;
    var text = document.getElementById('museumCompareText');
    if (text) text.textContent = t('{n} of {max} systems ticked.', { n: count, max: MUSEUM_COMPARE_MAX });
}

function clearMuseumCompare() {
    document.querySelectorAll('.museum-compare-tick input:checked').forEach(function (box) { box.checked = false; });
    var tray = document.getElementById('museumCompareTray');
    if (tray) tray.hidden = true;
    var panel = document.getElementById('museumCompare');
    if (panel) panel.hidden = true;
}

function showMuseumCompare() {
    var picked = _comparedBoxes().map(function (box) {
        var d = box.dataset;
        var years = d.start && d.end ? Number(d.end) - Number(d.start) + 1 : null;
        return { name: d.name, tone: d.tone, cpu: Number(d.cpu) || null, ram: Number(d.ram) || null,
                 units: Number(d.units) || null, years: years };
    });
    var metrics = [
        { key: 'cpu', label: t('Processor speed'), unit: ' MHz' },
        { key: 'ram', label: t('Memory'), unit: ' KB' },
        { key: 'units', label: t('Units sold'), unit: '' },
        { key: 'years', label: t('Years on sale'), unit: '' }
    ];
    var html = metrics.map(function (m) {
        var top = Math.max.apply(null, picked.map(function (p) { return p[m.key] || 0; }));
        if (!top) return '';
        return '<div class="museum-metric"><h3>' + escapeHtml(m.label) + '</h3>' + picked.map(function (p) {
            var value = p[m.key];
            var width = value ? Math.round(value / top * 1000) / 10 : 0;
            return '<div class="museum-bar-row"><span class="museum-bar-name">' + escapeHtml(p.name) + '</span>' +
                '<span class="museum-bar-track"><span class="museum-bar-fill museum-tone-' + escapeHtml(p.tone) +
                '" style="width:' + width + '%"></span></span><span class="museum-bar-value">' +
                (value ? escapeHtml(formatNumber(value) + m.unit) : escapeHtml(t('not known'))) + '</span></div>';
        }).join('') + '</div>';
    }).join('');
    var grid = document.getElementById('museumCompareGrid');
    var panel = document.getElementById('museumCompare');
    if (!grid || !panel) return;
    grid.innerHTML = html || '<p class="text-muted">' + escapeHtml(t('None of these numbers are known for the systems you ticked.')) + '</p>';
    panel.hidden = false;
    panel.scrollIntoView({ behavior: scrollMotion(), block: 'start' });
}

// =============================================================================
// TAB NAVIGATION (System Page)
// =============================================================================

// `tab` is the clicked link ("$this"). main.js delegates clicks from
// document, so an event's currentTarget would be document, not the link.
function switchMuseumTab(tab, tabId) {
    // Update nav active state
    var navItems = document.querySelectorAll('.museum-nav-item');
    navItems.forEach(function (item) {
        item.classList.remove('active');
        item.removeAttribute('aria-current');
    });

    if (tab) {
        tab.classList.add('active');
        tab.setAttribute('aria-current', 'page');
    }

    // Show/hide sections
    var sections = document.querySelectorAll('.museum-section');
    sections.forEach(function (section) {
        section.style.display = section.id === tabId ? '' : 'none';
    });

    // Update URL hash
    if (history.replaceState) {
        history.replaceState(null, null, '#' + tabId);
    }

    // Recalculate sticky positions
    if (typeof StickyScroll !== 'undefined') {
        StickyScroll.stackPositions();
        StickyScroll.updateMargins();
    }
}

// =============================================================================
// PAGE INIT
// =============================================================================

document.addEventListener('DOMContentLoaded', function () {
    // --- System page: pick up a controller-image fetch still running ---
    _ctrlFetchResume();

    // --- Gallery console page: the model turns on its plinth. hardware-model.js
    // finds its viewer on DOMContentLoaded too, after this handler. ---
    var autoModel = document.querySelector('[data-autoshow-model]');
    if (autoModel) {
        setTimeout(function () {
            showInlineModel(autoModel.id, autoModel.dataset.modelUrl, autoModel.dataset.spin === '1');
        }, 0);
    }

    // --- System page: handle hash-based tab navigation ---
    var hash = window.location.hash.replace('#', '');
    if (hash && document.getElementById(hash)) {
        var navItems = document.querySelectorAll('.museum-nav-item');
        navItems.forEach(function (item) {
            if (item.getAttribute('href') === '#' + hash) {
                switchMuseumTab(item, hash);
            }
        });
    }

    // Pass 36.8 — lightbox keyboard navigation (ESC + arrows) now routes
    // through ModalFocusTrap.activate() in openControllerLightbox /
    // openHardwareLightbox. The standalone document-level keydown handler
    // that used to live here has been removed.

    // --- A console's versions: bring the one shown into the row's view (PASS-59-876) ---
    var shownVersion = document.querySelector('.museum-version-rail .active');
    if (shownVersion) shownVersion.scrollIntoView({ block: 'nearest', inline: 'center' });

    // --- Landing page: restore filters, scroll, and check generation status ---
    if (document.getElementById('museumTimeline')) {
        _restoreMuseumFilters();
        _restoreScrollPosition();

        // Save scroll position and stop polling on navigate away
        window.addEventListener('beforeunload', function() {
            _saveScrollPosition();
            _stopPolling();
        });
        // Also save when clicking any link (beforeunload doesn't always fire on SPA-like navigations)
        document.addEventListener('click', function (e) {
            var link = e.target.closest('a[href]');
            if (link && !link.getAttribute('href').startsWith('#')) {
                _saveScrollPosition();
            }
        });

        // Check if bulk generation is already running (user navigated away and back)
        _checkRunningGeneration();
    }
});

function _checkRunningGeneration() {
    API.get('/api/museum/generate-status')
        .then(function (s) {
            if (s.running) {
                // Generation is still going — show progress and resume polling
                var btn = document.getElementById('generateAllBtn');
                if (btn) btn.disabled = true;
                _showProgress();
                _pollStatus();      // Immediately update UI with current state
                _startPolling();    // Then continue polling
            }
        })
        .catch(function () {
            // Ignore — no generation running
        });
}
