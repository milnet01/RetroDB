/**
 * PASS-59-155 §4.6 — the game page's Cheats panel.
 *
 * Lists the cheats RetroDB found for this game, one on/off switch each.
 * For the player (RetroDB's RetroArch) a save writes the game's own cheat
 * list, copied in place at the next Play; for DuckStation and PCSX2 it
 * writes straight into the emulator's settings for this game. The panel
 * re-reads those files each time, so a switch flipped inside the emulator
 * shows here. MAME keeps no record of its own, so its switches are saved by
 * RetroDB and MAME saves its in-game changes back as it stops (PASS-59-314).
 * Switches for the player on a system with cheats, DuckStation, PCSX2 and
 * MAME; any other game gets the reason alone (PASS-59-197). FinalBurn Neo,
 * where the player runs arcade games with achievements, gets the names
 * without switches: it turns every cheat off at each start (PASS-59-318).
 *
 * Contract: docs/specs/PASS-59-155-cheats.md §4.6, §4.7.
 */
(function () {
    'use strict';

    const HARDCORE = () => ({
        player: t('A cheat that is on pauses RetroAchievements hardcore mode for that session.'),
        fbneo: t('A cheat that is on pauses RetroAchievements hardcore mode for that session.'),
        duckstation: t('DuckStation ignores cheats in hardcore mode.'),
        pcsx2: t('PCSX2 ignores cheats in hardcore mode.'),
    });

    // Above this many cheats the panel offers a search box.
    const FILTER_FROM = 12;

    // Open or folded, remembered across games.
    const OPEN_KEY = 'cheatsPanelOpen';

    const csrfToken = () => {
        const m = document.querySelector('meta[name="csrf-token"]');
        return m ? m.getAttribute('content') : '';
    };

    async function put(panel, body) {
        const resp = await fetch(`/api/games/${panel.dataset.gameId}/cheats`, {
            method: 'PUT',
            headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrfToken()},
            body: JSON.stringify(body),
        });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok || !data.success) throw new Error(data.error || resp.statusText);
        return data.data;
    }

    function switchRow(name, checked, disabled, title) {
        const li = document.createElement('li');
        const toggle = document.createElement('label');
        toggle.className = 'toggle-switch';
        const input = document.createElement('input');
        input.type = 'checkbox';
        input.checked = checked;
        input.disabled = disabled;
        input.dataset.name = name;
        input.setAttribute('aria-label', name);
        const slider = document.createElement('span');
        slider.className = 'toggle-slider';
        toggle.append(input, slider);
        const label = document.createElement('span');
        label.className = 'cheat-name' + (title ? ' cheat-locked' : '');
        label.textContent = name;
        if (title) li.title = title;
        li.append(toggle, label);
        return li;
    }

    // FBNeo has no switches to show (PASS-59-318): the name alone.
    function nameRow(name) {
        const li = document.createElement('li');
        const label = document.createElement('span');
        label.className = 'cheat-name';
        label.textContent = name;
        li.append(label);
        return li;
    }

    function renderNote(panel, view) {
        const note = document.getElementById('cheatsNote');
        note.replaceChildren();
        if (view.reason) {
            note.append(view.reason);
            if (view.emulator && !view.cheats.length && panel.dataset.settingsUrl) {
                const link = document.createElement('a');
                link.href = `${panel.dataset.settingsUrl}#cheats`;
                link.textContent = t('Get cheats in Settings > Emulators');
                note.append(' ', link);
            }
            return;
        }
        const notes = {
            player: t('Switched-on cheats apply the next time you press Play.'),
            mame: t('Switched-on cheats apply the next time you press Play. Changes made in MAME\'s menu show here after you quit.'),
            fbneo: t('FinalBurn Neo turns every cheat off each time the game starts. To switch one on while you play, press F1 (or the PS or Xbox button on most controllers) for RetroArch\'s menu, then choose Core Options, then Cheat.'),
        };
        note.textContent = notes[view.emulator]
            || t('Saved in the emulator\'s settings for this game. Changes made inside the emulator show here.');
    }

    function renderPicker(panel, view) {
        const picker = document.getElementById('cheatsPicker');
        const select = document.getElementById('cheatsSource');
        const canEdit = panel.dataset.canEdit === 'true';
        picker.hidden = !(view.emulator === 'player' && view.candidates.length > 1);
        if (picker.hidden) return;
        select.replaceChildren(...view.candidates.map((c) => {
            const opt = document.createElement('option');
            opt.value = c.source;
            opt.textContent = c.name;
            return opt;
        }));
        select.value = view.source;
        select.disabled = !canEdit;
        select.onchange = () => {
            const source = select.value;
            select.value = view.source;
            showConfirm(t('Use another cheat list?'),
                t('The switches go back to the new list\'s own settings.'),
                async () => {
                    select.disabled = true;
                    try {
                        render(panel, await put(panel, {source}));
                        showNotification(t('Cheat list changed.'), 'success');
                    } catch (err) {
                        showNotification((err && err.message) || t('Could not change the cheat list.'), 'error');
                        select.disabled = false;
                    }
                });
        };
    }

    function render(panel, view) {
        const list = document.getElementById('cheatsList');
        const canEdit = panel.dataset.canEdit === 'true';
        renderNote(panel, view);
        renderPicker(panel, view);

        const rows = [];
        if (view.always_on) {
            rows.push(switchRow(t('Always on while cheats are on'), true, true,
                t('PCSX2 applies these lines whenever any cheat is on.')));
        }
        // A locked MAME cheat takes a value or acts once: MAME's menu sets it.
        const lockedWhy = view.emulator === 'mame'
            ? t('Set this one in MAME while you play: press Tab, then Plugin Options, then Cheat.')
            : t('This name holds "=", which the emulator\'s settings cannot hold.');
        for (const c of view.cheats) {
            rows.push(view.emulator === 'fbneo'
                ? nameRow(c.name)
                : switchRow(c.name, c.enabled, !canEdit || c.locked, c.locked ? lockedWhy : ''));
        }
        list.replaceChildren(...rows);
        const filter = document.getElementById('cheatsFilter');
        filter.hidden = view.cheats.length <= FILTER_FROM;
        const applyFilter = () => {
            const want = filter.value.trim().toLowerCase();
            for (const li of rows) {
                li.hidden = !!want && !li.textContent.toLowerCase().includes(want);
            }
        };
        filter.oninput = applyFilter;
        applyFilter();
        list.onchange = async (event) => {
            const inputs = [...list.querySelectorAll('input[data-name]')]
                .filter((i) => !i.disabled);
            if (!inputs.includes(event.target)) return;
            const enabled = inputs.filter((i) => i.checked).map((i) => i.dataset.name);
            // Disabling drops focus and render() rebuilds the rows, so put
            // the keyboard back on the same switch afterwards.
            const name = event.target.dataset.name;
            inputs.forEach((i) => { i.disabled = true; });
            try {
                render(panel, await put(panel, {enabled}));
                list.querySelector(`input[data-name="${CSS.escape(name)}"]`)?.focus();
                showNotification(t('Cheats saved.'), 'success');
            } catch (err) {
                showNotification((err && err.message) || t('Could not save the cheats.'), 'error');
                event.target.checked = !event.target.checked;
                inputs.forEach((i) => { i.disabled = false; });
            }
        };
        document.getElementById('cheatsHardcore').textContent =
            view.cheats.length ? HARDCORE()[view.emulator] || '' : '';
    }

    function setOpen(open) {
        document.getElementById('cheatsBody').hidden = !open;
        document.getElementById('cheatsArrow').textContent = open ? '▼' : '▶';
        document.getElementById('cheatsToggle').setAttribute('aria-expanded', String(open));
    }

    document.addEventListener('DOMContentLoaded', async () => {
        const panel = document.getElementById('cheatsPanel');
        if (!panel) return;
        setOpen(Storage.get(OPEN_KEY) === true);
        document.getElementById('cheatsToggle').addEventListener('click', () => {
            const open = document.getElementById('cheatsBody').hidden;
            setOpen(open);
            Storage.set(OPEN_KEY, open);
        });
        try {
            const data = await API.get(`/api/games/${panel.dataset.gameId}/cheats`);
            render(panel, data.data);
            panel.hidden = false;
        } catch (err) {
            // A game with no emulator set up gets an empty answer, not an
            // error, so an error here is a real failure worth saying.
            showNotification(t('Could not load the cheats: {error}', {error: err.message}), 'error');
        }
    });
})();
