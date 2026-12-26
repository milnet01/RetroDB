// =============================================================================
// RETRODB - Settings → Emulators page
// =============================================================================
// Pass 44 — wires the RetroArch auto-detect button, lists emulators in the
// registry, and lists per-system mappings.  Page-specific JS (not bundled).
//
// Pass 44.1 — adds: AppImage scanner (POST /api/settings/emulators/detect
// with apply=true|false), per-row Edit button → emuEditModal, save via
// PUT /api/emulators/<id>.
//
// PASS-59-91 stage 2 — the Emulator folders list (the editable form of the
// emulator_scan_paths setting; adding one scans with apply=true) and the
// per-system mapping table, filled from GET /api/system_emulators.
//
// The section bar under the tabs scrolls to a card (scrollToSection, utils.js)
// and marks the one in view, as on the Settings tabs. Each download's progress shows beside its button.
// =============================================================================

(function () {
    'use strict';

    const $ = (sel) => document.querySelector(sel);
    // base.html's fetch wrapper adds the CSRF token to every same-site request that changes something.
    const fetchJSON = async (url, opts = {}) => {
        opts.headers = Object.assign(
            {'Content-Type': 'application/json'},
            opts.headers || {}
        );
        const rv = await fetch(url, opts);
        const body = await rv.json().catch(() => ({}));
        if (!rv.ok || body.success === false) {
            throw new Error(body.error || rv.statusText);
        }
        return body;
    };

    // PASS-59-157 — on a phone a `stack-narrow` table shows each row as a
    // card (tables.css); each cell names its column there. A row with fewer
    // cells than columns (a message, a settings panel) spans the card.
    const labelCells = (table) => {
        const names = [...table.tHead.rows[0].cells].map(th => th.textContent.trim());
        for (const tr of table.tBodies[0].rows) {
            if (tr.cells.length !== names.length) continue;
            [...tr.cells].forEach((td, i) => { if (names[i]) td.dataset.label = names[i]; });
        }
    };

    // ----- RetroArch panel ---------------------------------------------------

    const detectBtn = $('#ra-detect-btn');
    const saveBtn = $('#ra-save-btn');
    const statusLine = $('#ra-status');

    if (detectBtn) {
        detectBtn.addEventListener('click', async () => {
            statusLine.textContent = t('Detecting…');
            try {
                const out = await fetchJSON(
                    '/api/settings/retroarch/detect?validate=true',
                    {method: 'POST'}
                );
                $('#ra-binary').value = out.binary.path || '';
                $('#ra-cores-dir').value = out.cores_dir.path || '';
                const bv = out.binary.version || out.binary.error || '';
                const cn = out.cores_dir.core_count
                    ? tn('{n} core', '{n} cores', out.cores_dir.core_count)
                    : (out.cores_dir.error || '');
                statusLine.textContent = `${bv} · ${cn}`;
            } catch (e) {
                statusLine.textContent = t('Detect failed: {error}', {error: e.message});
            }
        });
    }

    if (saveBtn) {
        saveBtn.addEventListener('click', async () => {
            statusLine.textContent = t('Saving…');
            try {
                await fetchJSON('/api/settings', {
                    method: 'POST',
                    body: JSON.stringify({
                        retroarch_binary:    $('#ra-binary').value.trim(),
                        retroarch_cores_dir: $('#ra-cores-dir').value.trim(),
                    }),
                });
                statusLine.textContent = t('Saved.');
            } catch (e) {
                statusLine.textContent = t('Save failed: {error}', {error: e.message});
            }
        });
    }

    // ----- Pass 44.1B — AppImage scanner -------------------------------------

    const emuDetectBtn = $('#emu-detect-btn');
    const emuApplyBtn = $('#emu-apply-btn');
    const emuDetectStatus = $('#emu-detect-status');
    const emuDetectResults = $('#emu-detect-results');

    function renderSuggestions(suggestions) {
        if (!suggestions || suggestions.length === 0) {
            emuDetectResults.innerHTML = '<span class="text-muted">' + escapeHtml(t('No emulator AppImages found in the scan paths.')) + '</span>';
            emuApplyBtn.disabled = true;
            return;
        }
        const wrap = document.createElement('table');
        wrap.className = 'data-table';
        wrap.innerHTML = '<thead><tr><th>' + escapeHtml(t('Emulator')) + '</th><th>'
        + escapeHtml(t('Detected path')) + '</th><th>' + escapeHtml(t('Systems'))
        + '</th><th>' + escapeHtml(t('Currently set'))
        + '</th><th>' + escapeHtml(t('Will change?')) + '</th></tr></thead>';
        const tbody = document.createElement('tbody');
        for (const s of suggestions) {
            const tr = document.createElement('tr');
            const name = document.createElement('td');
            name.textContent = s.emulator_name;
            const path = document.createElement('td');
            const code = document.createElement('code');
            code.textContent = s.preferred_path;
            path.appendChild(code);
            if (s.has_portable_script) {
                const tag = document.createElement('span');
                tag.style.cssText = 'margin-left:0.4rem;color:var(--neon-green);font-size:0.8rem;';
                tag.textContent = '(portable.sh)';
                path.appendChild(tag);
            }
            const systems = document.createElement('td');
            systems.textContent = (s.systems || []).join(', ');
            const cur = document.createElement('td');
            cur.textContent = s.current_override || t('(not set)');
            cur.style.color = 'var(--text-muted)';
            const chg = document.createElement('td');
            chg.textContent = s.would_change ? t('Yes') : t('No (already set)');
            chg.style.color = s.would_change ? 'var(--neon-green)' : 'var(--text-muted)';
            tr.appendChild(name);
            tr.appendChild(path);
            tr.appendChild(systems);
            tr.appendChild(cur);
            tr.appendChild(chg);
            tbody.appendChild(tr);
        }
        wrap.appendChild(tbody);
        wrap.classList.add('stack-narrow');
        labelCells(wrap);
        emuDetectResults.innerHTML = '';
        emuDetectResults.appendChild(wrap);
        emuApplyBtn.disabled = !suggestions.some(s => s.would_change);
    }

    if (emuDetectBtn) {
        emuDetectBtn.addEventListener('click', async () => {
            emuDetectStatus.textContent = t('Scanning…');
            emuDetectResults.innerHTML = '';
            emuApplyBtn.disabled = true;
            try {
                const out = await fetchJSON('/api/settings/emulators/detect', {method: 'POST'});
                emuDetectStatus.textContent = t('Scanned {paths} paths · found {found} matches.',
                    {paths: (out.scanned_paths || []).length, found: out.found_count || 0});
                renderSuggestions(out.suggestions);
            } catch (e) {
                emuDetectStatus.textContent = t('Scan failed: {error}', {error: e.message});
            }
        });
    }

    // Scan with apply=true: set each found emulator's path and wire it to
    // its systems. Also run when a folder is added.
    async function applyScan() {
        emuApplyBtn.disabled = true;
        emuDetectStatus.textContent = t('Applying…');
        try {
            const out = await fetchJSON('/api/settings/emulators/detect?apply=true', {method: 'POST'});
            emuDetectStatus.textContent = tn('Applied {n} update.', 'Applied {n} updates.', (out.applied || []).length);
            renderSuggestions(out.suggestions);
            refreshEmulators();
            refreshMappings();
        } catch (e) {
            emuDetectStatus.textContent = t('Apply failed: {error}', {error: e.message});
            emuApplyBtn.disabled = false;
        }
    }

    if (emuApplyBtn) {
        emuApplyBtn.addEventListener('click', applyScan);
    }

    // ----- Pass 44.1C — Edit-emulator modal ----------------------------------

    function openEmuEditModal(row) {
        $('#emu_edit_id').value = row.id;
        $('#emu_edit_name').value = row.name || '';
        $('#emu_edit_binary_name').value = row.binary_name || '';
        $('#emu_edit_binary_path_override').value = row.binary_path_override || '';
        $('#emu_edit_args_template').value = row.args_template || '';
        $('#emu_edit_description').value = row.description || '';
        $('#emu_edit_is_retroarch').checked = !!row.is_retroarch;
        $('#emu_edit_enabled').checked = !!row.enabled;
        $('#emuEditModal').classList.add('active');
        document.body.style.overflow = 'hidden';
    }

    function closeEmuEditModal() {
        $('#emuEditModal').classList.remove('active');
        document.body.style.overflow = '';
    }
    window.closeEmuEditModal = closeEmuEditModal;

    const editForm = $('#emuEditForm');
    if (editForm) {
        editForm.addEventListener('submit', async (ev) => {
            ev.preventDefault();
            const id = $('#emu_edit_id').value;
            const payload = {
                name:                 $('#emu_edit_name').value.trim(),
                binary_name:          $('#emu_edit_binary_name').value.trim(),
                binary_path_override: $('#emu_edit_binary_path_override').value.trim() || null,
                args_template:        $('#emu_edit_args_template').value,
                description:          $('#emu_edit_description').value.trim() || null,
                is_retroarch:         $('#emu_edit_is_retroarch').checked,
                enabled:              $('#emu_edit_enabled').checked,
            };
            try {
                await fetchJSON(`/api/emulators/${id}`, {
                    method: 'PUT',
                    body: JSON.stringify(payload),
                });
                closeEmuEditModal();
                refreshEmulators();
            } catch (e) {
                showNotification(t('Save failed: {error}', {error: e.message}), 'error');
            }
        });
    }

    // ----- Emulators list ----------------------------------------------------

    let _lastEmulators = [];

    async function refreshEmulators() {
        const tbody = $('#emu-tbody');
        try {
            const out = await fetchJSON('/api/emulators');
            _lastEmulators = out.emulators || [];
            if (_lastEmulators.length === 0) {
                tbody.innerHTML = '<tr><td colspan="7" class="text-muted">' + escapeHtml(t('No emulators registered.')) + '</td></tr>';
                return;
            }
            tbody.innerHTML = '';
            for (const e of _lastEmulators) {
                const tr = document.createElement('tr');
                const name = document.createElement('td');
                name.textContent = e.name || '';
                const bin = document.createElement('td');
                const code = document.createElement('code');
                code.textContent = e.binary_name || '';
                bin.appendChild(code);
                const override = document.createElement('td');
                if (e.binary_path_override) {
                    const c = document.createElement('code');
                    c.textContent = e.binary_path_override;
                    c.style.fontSize = '0.8rem';
                    override.appendChild(c);
                } else {
                    override.textContent = t('(none)');
                    override.style.color = 'var(--text-muted)';
                }
                const args = document.createElement('td');
                const codeArgs = document.createElement('code');
                codeArgs.textContent = e.args_template || '';
                codeArgs.style.fontSize = '0.8rem';
                args.appendChild(codeArgs);
                const type = document.createElement('td');
                type.textContent = e.is_retroarch ? 'RetroArch' : t('Standalone');
                const enabled = document.createElement('td');
                enabled.textContent = e.enabled ? '✓' : '✗';
                const actions = document.createElement('td');
                const editBtn = document.createElement('button');
                editBtn.className = 'btn btn-sm btn-secondary';
                editBtn.innerHTML = '<span class="btn-icon">✏️</span> ' + escapeHtml(t('Edit'));
                editBtn.addEventListener('click', () => openEmuEditModal(e));
                actions.appendChild(editBtn);

                tr.appendChild(name);
                tr.appendChild(bin);
                tr.appendChild(override);
                tr.appendChild(args);
                tr.appendChild(type);
                tr.appendChild(enabled);
                tr.appendChild(actions);
                tbody.appendChild(tr);
            }
            labelCells($('#emulator-table'));
        } catch (err) {
            tbody.innerHTML = `<tr><td colspan="7" class="text-danger">${escapeHtml(t('Failed: {error}', {error: err.message}))}</td></tr>`;
        }
    }

    // ----- PASS-59-91 — Emulator folders ------------------------------------

    const folderList = $('#emu-folders');
    const folderInput = $('#emu-folder-input');
    // The server's list separator: ':' here, ';' on Windows (C:\ has a ':').
    const pathSep = (folderList && folderList.dataset.sep) || ':';
    let folders = folderList
        ? (folderList.dataset.paths || '').split(pathSep).map(p => p.trim()).filter(Boolean)
        : [];

    // A remove button asks once more on the button itself, without opening
    // a dialog.
    function armedClick(btn, action) {
        const label = btn.textContent;
        btn.addEventListener('click', () => {
            if (btn.dataset.armed) {
                action();
                return;
            }
            btn.dataset.armed = '1';
            btn.textContent = t('Click again to remove');
            setTimeout(() => {
                delete btn.dataset.armed;
                btn.textContent = label;
            }, 6000);
        });
    }

    function renderFolders() {
        folderList.innerHTML = '';
        if (folders.length === 0) {
            const li = document.createElement('li');
            li.className = 'text-muted';
            li.textContent = t('No folders yet.');
            folderList.appendChild(li);
            return;
        }
        for (const folder of folders) {
            const li = document.createElement('li');
            const code = document.createElement('code');
            code.textContent = folder;
            const btn = document.createElement('button');
            btn.className = 'btn btn-sm btn-secondary';
            btn.textContent = t('Remove');
            armedClick(btn, () => saveFolders(folders.filter(f => f !== folder), false));
            li.appendChild(code);
            li.appendChild(btn);
            folderList.appendChild(li);
        }
    }

    async function saveFolders(next, scan) {
        emuDetectStatus.textContent = t('Saving…');
        try {
            await fetchJSON('/api/settings', {
                method: 'POST',
                body: JSON.stringify({emulator_scan_paths: next.join(pathSep)}),
            });
        } catch (e) {
            emuDetectStatus.textContent = t('Save failed: {error}', {error: e.message});
            return;
        }
        folders = next;
        renderFolders();
        emuDetectStatus.textContent = t('Saved.');
        if (scan) applyScan();
    }

    const folderAddBtn = $('#emu-folder-add');
    if (folderAddBtn) {
        const add = () => {
            const folder = folderInput.value.trim();
            if (!folder || folder.includes(pathSep)) {
                emuDetectStatus.textContent = t('Enter one folder path.');
                return;
            }
            folderInput.value = '';
            if (folders.includes(folder)) {
                applyScan();
                return;
            }
            saveFolders(folders.concat([folder]), true);
        };
        folderAddBtn.addEventListener('click', add);
        folderInput.addEventListener('keydown', (ev) => {
            if (ev.key === 'Enter') add();
        });
        renderFolders();
    }

    // ----- PASS-59-91 — Per-system mapping ----------------------------------

    function biosText(bios) {
        if (!bios || bios.state === 'unknown') return t('Unknown');
        if (bios.state === 'ok') return t('OK');
        return t('Missing: {files}', {files: bios.missing.join(', ')});
    }

    const SETTING_LABELS = () => ({
        resolution_scale: t('Resolution scale'),
        aspect_ratio: t('Aspect ratio'),
        fullscreen: t('Fullscreen'),
    });

    async function renderSystemSettings(cell, m) {
        const url = `/api/systems/${m.system_id}/emulator-settings/${m.emulator_id}`;
        let view;
        try {
            view = (await fetchJSON(url)).data;
        } catch (e) {
            cell.textContent = t('Failed: {error}', {error: e.message});
            return;
        }
        const labels = SETTING_LABELS();
        const intro = document.createElement('p');
        intro.className = 'text-muted';
        intro.textContent = t('Used for every {system} game unless the game sets its own. Applied when you press Play.',
            {system: m.system_name});
        const boxes = view.settings.map((s) => {
            const label = document.createElement('label');
            label.style.marginRight = 'var(--spacing-md)';
            label.textContent = (labels[s.setting] || s.setting) + ' ';
            const select = document.createElement('select');
            select.className = 'form-input';
            for (const v of s.values) {
                const opt = document.createElement('option');
                opt.value = v;
                opt.textContent = v;
                select.appendChild(opt);
            }
            select.value = s.value;
            let saved = s.value;
            select.addEventListener('change', async () => {
                try {
                    await fetchJSON(url, {method: 'PUT', body: JSON.stringify({[s.setting]: select.value})});
                    saved = select.value;
                    showNotification(t('Saved. It applies the next time you press Play.'), 'success');
                } catch (e) {
                    select.value = saved;  // show what is stored, as playerToggle does
                    showNotification(t('Save failed: {error}', {error: e.message}), 'error');
                }
            });
            label.appendChild(select);
            return label;
        });
        cell.replaceChildren(intro, ...boxes);
    }

    async function refreshMappings() {
        const body = $('#mapping-body');
        if (!body) return;
        let mappings;
        try {
            mappings = (await fetchJSON('/api/system_emulators')).mappings || [];
        } catch (e) {
            body.textContent = t('Failed: {error}', {error: e.message});
            return;
        }
        if (mappings.length === 0) {
            body.innerHTML = '<span class="text-muted">'
                + escapeHtml(t('No mappings yet. Add an emulator folder above.')) + '</span>';
            return;
        }
        const table = document.createElement('table');
        table.className = 'data-table';
        table.innerHTML = '<thead><tr><th>' + escapeHtml(t('System')) + '</th><th>'
            + escapeHtml(t('Emulator')) + '</th><th>' + escapeHtml(t('Works'))
            + '</th><th>' + escapeHtml(t('BIOS')) + '</th><th></th></tr></thead>';
        const tbody = document.createElement('tbody');
        // One row per system. Its dropdown lists the emulators linked to it
        // (a folder scan links them); the one chosen is the system's default.
        const bySystem = new Map();
        for (const m of mappings) {
            if (!bySystem.has(m.system_id)) bySystem.set(m.system_id, []);
            bySystem.get(m.system_id).push(m);
        }
        for (const group of bySystem.values()) {
            const m = group.find((g) => g.is_default) || group[0];
            const tr = document.createElement('tr');
            const name = document.createElement('td');
            name.textContent = m.system_name;
            const pick = document.createElement('td');
            const select = document.createElement('select');
            select.className = 'form-input';
            select.setAttribute('aria-label',
                t('Default emulator for {system}', {system: m.system_name}));
            for (const g of group) {
                const opt = document.createElement('option');
                opt.value = String(g.emulator_id);
                opt.textContent = g.resolves ? (g.emulator_name || '?')
                    : t('{emulator} (not found)', {emulator: g.emulator_name || '?'});
                select.appendChild(opt);
            }
            select.value = String(m.emulator_id);
            select.addEventListener('change', async () => {
                const chosen = group.find((g) => String(g.emulator_id) === select.value);
                try {
                    await fetchJSON('/api/system_emulators', {
                        method: 'POST',
                        body: JSON.stringify({
                            system_id: chosen.system_id,
                            emulator_id: chosen.emulator_id,
                            is_default: true,
                            retroarch_core: chosen.retroarch_core,
                            extra_args: chosen.extra_args,
                        }),
                    });
                } catch (e) {
                    showNotification(t('Save failed: {error}', {error: e.message}), 'error');
                }
                refreshMappings();
            });
            pick.appendChild(select);
            const works = document.createElement('td');
            works.textContent = m.resolves ? t('Yes') : t('No');
            works.style.color = m.resolves ? 'var(--neon-green)' : 'var(--text-muted)';
            const bios = document.createElement('td');
            bios.textContent = biosText(m.bios);
            if (m.bios && m.bios.state === 'missing') bios.className = 'text-danger';
            // Remove unlinks the chosen emulator from this system.
            const actions = document.createElement('td');
            const btn = document.createElement('button');
            btn.className = 'btn btn-sm btn-secondary';
            btn.textContent = t('Remove');
            armedClick(btn, async () => {
                try {
                    await fetchJSON(`/api/system_emulators/${m.id}`, {method: 'DELETE'});
                } catch (e) {
                    btn.textContent = t('Failed: {error}', {error: e.message});
                    return;
                }
                refreshMappings();
            });
            actions.appendChild(btn);
            for (const td of [name, pick, works, bios, actions]) tr.appendChild(td);
            tbody.appendChild(tr);
            if (m.has_settings) {
                // PASS-59-91 §4.6 — the system-level choices for this emulator.
                const settingsRow = document.createElement('tr');
                settingsRow.hidden = true;
                const cell = document.createElement('td');
                cell.colSpan = 5;
                settingsRow.appendChild(cell);
                const toggle = document.createElement('button');
                toggle.className = 'btn btn-sm btn-secondary';
                toggle.textContent = t('Settings');
                toggle.setAttribute('aria-expanded', 'false');
                toggle.addEventListener('click', async () => {
                    settingsRow.hidden = !settingsRow.hidden;
                    toggle.setAttribute('aria-expanded', String(!settingsRow.hidden));
                    if (!settingsRow.hidden) await renderSystemSettings(cell, m);
                });
                actions.prepend(toggle, document.createTextNode(' '));
                tbody.appendChild(settingsRow);
            }
        }
        table.appendChild(tbody);
        table.classList.add('stack-narrow');
        labelCells(table);
        const wrap = document.createElement('div');
        wrap.style.overflowX = 'auto';
        wrap.appendChild(table);
        body.innerHTML = '';
        body.appendChild(wrap);
    }

    // ----- PASS-59-139 — Get RetroArch for the player ------------------------

    // The core job's queue name for RetroArch (services/jobs/player_cores.py).
    const RETROARCH_ITEM = '_retroarch';

    // How far the core job has got: the items finished plus the share of
    // the current download, where the server sent its size.
    function jobPercent(st) {
        const part = st.item_size ? Math.min(st.item_bytes / st.item_size, 1) : 0;
        return st.total ? Math.floor((st.processed + part) / st.total * 100) : 0;
    }

    // The note's name for a job's queue item: RetroArch, a cheat pack, or a core.
    function itemLabel(queueName) {
        if (queueName === RETROARCH_ITEM) return 'RetroArch';
        if (queueName && queueName.startsWith(CHEATS_PREFIX)) {
            const pack = queueName.slice(CHEATS_PREFIX.length);
            return PACK_LABELS()[pack] || pack;
        }
        return queueName;
    }

    // Follow the core job until it has settled one queue item, writing its
    // progress into `note`. Resolves {outcome: 'done'}, {outcome: 'failed',
    // error} or {outcome: 'stopped'} (the job ended without settling it).
    async function waitForCoreItem(queueName, note) {
        for (;;) {
            await new Promise((r) => setTimeout(r, 1000));
            const st = (await fetchJSON('/api/player/cores/status')).data || {};
            note.textContent = progressText(st, itemLabel(queueName));
            const error = (st.errors || {})[queueName];
            if (error) return {outcome: 'failed', error};
            if ((st.success || []).includes(queueName)) return {outcome: 'done'};
            if (!st.running) return {outcome: 'stopped'};
        }
    }

    // One line for the note beside a download button. A single file sent
    // without a size (GitHub's cheat zips) shows the amount so far instead.
    function progressText(st, item) {
        if (st.item_size && st.item_bytes >= st.item_size && st.total === 1) {
            return t('Unpacking {item}…', {item});
        }
        if (!st.item_size && st.total === 1) {
            return t('Downloading {item}… {size}', {item, size: formatBytes(st.item_bytes || 0)});
        }
        return t('Downloading {item}… {percent}%', {item, percent: jobPercent(st)});
    }

    const raInstall = $('#player-retroarch-install');
    const raStatus = $('#player-retroarch-status');
    if (raInstall) {
        raInstall.addEventListener('click', async () => {
            raInstall.disabled = true;
            raStatus.textContent = t('Starting…');
            try {
                await fetchJSON('/api/player/retroarch/install', {method: 'POST'});
                const result = await waitForCoreItem(RETROARCH_ITEM, raStatus);
                if (result.outcome === 'done') {
                    raStatus.textContent = t('RetroArch is installed.');
                    window.location.reload();
                    return;
                }
                raStatus.textContent = result.outcome === 'failed'
                    ? t('RetroArch was not installed: {error}', {error: result.error})
                    : t('RetroArch was not installed.');
            } catch (e) {
                raStatus.textContent = e.message;
            }
            raInstall.disabled = false;
        });
    }

    // ----- PASS-59-155 — cheat packs and imports ----------------------------

    // The core job's queue name for a pack is this prefix plus the pack
    // (services/jobs/player_cores.py).
    const CHEATS_PREFIX = '_cheats_';
    const PACK_LABELS = () => ({
        retroarch: t('RetroArch cheats (libretro)'),
        duckstation: t('DuckStation cheats'),
        pcsx2: t('PCSX2 cheats (community collection)'),
        fbneo: t('FinalBurn Neo arcade cheats'),
    });
    const cheatPacks = $('#cheat-packs');
    const cheatStatus = $('#cheat-status');

    async function renderCheatPacks() {
        const packs = (await fetchJSON('/api/cheats/packs')).packs || [];
        const labels = PACK_LABELS();
        cheatPacks.replaceChildren(...packs.map((p) => {
            const row = document.createElement('div');
            row.style.cssText = 'display: flex; gap: var(--spacing-sm); align-items: center; flex-wrap: wrap;';
            const name = document.createElement('strong');
            name.textContent = labels[p.pack] || p.pack;
            const state = document.createElement('span');
            state.className = 'text-muted';
            state.textContent = p.downloaded_at
                ? tn('Downloaded {date}, {n} file', 'Downloaded {date}, {n} files', p.files, {date: p.downloaded_at})
                : t('Not downloaded');
            const btn = document.createElement('button');
            btn.className = 'btn btn-secondary btn-sm';
            btn.textContent = p.downloaded_at ? t('Download again') : t('Download');
            const note = document.createElement('span');
            note.className = 'download-status';
            note.setAttribute('aria-live', 'polite');
            btn.addEventListener('click', () => downloadCheatPack(p.pack, btn, note));
            row.append(name, state, btn, note);
            return row;
        }));
    }

    async function downloadCheatPack(pack, btn, note) {
        btn.disabled = true;
        note.textContent = t('Starting…');
        try {
            await fetchJSON(`/api/cheats/packs/${pack}`, {method: 'POST'});
            const result = await waitForCoreItem(CHEATS_PREFIX + pack, note);
            if (result.outcome === 'done') {
                await renderCheatPacks();
                return;
            }
            note.textContent = result.outcome === 'failed'
                ? t('The cheats were not downloaded: {error}', {error: result.error})
                : t('The cheats were not downloaded.');
        } catch (e) {
            note.textContent = e.message;
        }
        btn.disabled = false;
    }

    const cheatImport = $('#cheat-import');
    if (cheatPacks) {
        renderCheatPacks().catch((e) => { cheatStatus.textContent = e.message; });
        cheatImport.addEventListener('click', async () => {
            cheatImport.disabled = true;
            cheatStatus.textContent = t('Importing…');
            try {
                const out = (await fetchJSON('/api/cheats/import', {
                    method: 'POST',
                    body: JSON.stringify({path: $('#cheat-import-path').value}),
                })).data;
                const copied = Object.values(out.copied).reduce((a, b) => a + b, 0);
                cheatStatus.textContent = t('Copied {copied} files; {unchanged} were already there; {skipped} skipped.',
                    {copied: formatNumber(copied), unchanged: formatNumber(out.unchanged),
                     skipped: formatNumber(out.skipped.length)});
            } catch (e) {
                cheatStatus.textContent = e.message;
            }
            cheatImport.disabled = false;
        });
    }

    // ----- PASS-59-81 — the player's cores ----------------------------------

    const playerStatus = $('#player-cores-status');
    const playerToggle = $('#player-core-downloads');

    if (playerToggle) {
        playerToggle.addEventListener('change', async () => {
            try {
                await fetchJSON('/api/settings', {
                    method: 'POST',
                    body: JSON.stringify({player_core_downloads: playerToggle.checked}),
                });
                playerStatus.textContent = t('Saved.');
            } catch (e) {
                playerToggle.checked = !playerToggle.checked;
                playerStatus.textContent = t('Save failed: {error}', {error: e.message});
            }
        });
    }

    async function watchPlayerCores() {
        for (;;) {
            const out = await fetchJSON('/api/player/cores/status');
            const st = out.data || {};
            if (!st.running) {
                const failed = Object.entries(st.errors || {})
                    .map(([core, msg]) => `${core}: ${msg}`);
                playerStatus.textContent = failed.length
                    ? tn('Installed {n} core. Failed: {failed}', 'Installed {n} cores. Failed: {failed}', (st.success || []).length, {failed: failed.join('; ')})
                    : tn('Installed {n} core.', 'Installed {n} cores.', (st.success || []).length);
                refreshMappings();
                return;
            }
            const item = itemLabel(st.current_item);
            playerStatus.textContent = t('Downloading {core} ({done} of {total})… {percent}%',
                {core: item || '…', done: st.processed, total: st.total, percent: jobPercent(st)});
            await new Promise((r) => setTimeout(r, 1000));
        }
    }

    for (const [id, url] of [['#player-cores-install', '/api/player/cores/install'],
                             ['#player-cores-update', '/api/player/cores/update']]) {
        const btn = $(id);
        if (!btn) continue;
        btn.addEventListener('click', async () => {
            btn.disabled = true;
            playerStatus.textContent = t('Starting…');
            try {
                const out = await fetchJSON(url, {method: 'POST'});
                if (out.job_id) {
                    await watchPlayerCores();
                } else {
                    playerStatus.textContent = out.message || '';
                }
            } catch (e) {
                playerStatus.textContent = e.message;
            } finally {
                btn.disabled = false;
            }
        });
    }

    // ----- The section bar ----------------------------------------------------

    const sectionLinks = [...document.querySelectorAll('#subnav-emulators .subnav-link')];
    const markSection = (id) => sectionLinks.forEach(
        (a) => a.classList.toggle('active', a.getAttribute('href') === `#${id}`));

    // The section in view is the last one whose top has reached the bar.
    // Measured from the bar itself, because the bars above it are taller
    // on a phone.
    const sections = sectionLinks
        .map((a) => document.getElementById(a.getAttribute('href').slice(1)))
        .filter(Boolean);
    const subnav = $('#subnav-emulators');
    function markSectionInView() {
        const line = subnav.getBoundingClientRect().bottom + 30;
        let current = sections[0];
        for (const s of sections) {
            if (s.getBoundingClientRect().top <= line) current = s;
        }
        if (current) markSection(current.id);
    }
    // Once per frame, and always after the last scroll event.
    let queued = false;
    if (subnav) window.addEventListener('scroll', () => {
        if (queued) return;
        queued = true;
        requestAnimationFrame(() => { queued = false; markSectionInView(); });
    }, {passive: true});

    refreshEmulators();
    refreshMappings();
})();
