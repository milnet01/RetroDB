/**
 * PASS-59-354 — ROM Tools > Duplicate Entries (#duplicateEntries).
 *
 * Lists games entered twice on one system. Per group: pick the entry to
 * keep, then Merge (the others fold into it and are removed) or
 * Not duplicates (the group stops showing). Rules: services/duplicate_entries.py.
 */
(function () {
    'use strict';

    const SOURCE_LABELS = {
        clz: () => t('CLZ list'),
        steam: () => t('Steam'),
        xbox: () => t('Xbox'),
        psn: () => t('PlayStation'),
        file: () => t('ROM file'),
    };

    function init() {
        const list = document.getElementById('duplicateGroups');
        const status = document.getElementById('duplicateStatus');
        const systemSelect = document.getElementById('duplicateSystem');
        const findBtn = document.getElementById('duplicateFindBtn');
        let shown = 0;

        function setCount() {
            if (!shown) status.textContent = t('No duplicate entries found.');
            else if (shown === 1) status.textContent = t('1 game is listed more than once.');
            else status.textContent = t('{count} games are listed more than once.', { count: formatNumber(shown) });
        }

        async function load() {
            findBtn.disabled = true;
            status.textContent = t('Looking for duplicates…');
            list.innerHTML = '';
            try {
                const qs = new URLSearchParams(systemSelect.value ? { system_id: systemSelect.value } : {});
                const data = await API.get(`/api/duplicate-entries?${qs}`);
                shown = data.groups.length;
                data.groups.forEach((group, i) => list.appendChild(renderGroup(group, i)));
                setCount();
            } catch (err) {
                status.textContent = failMessage(err, t('Could not load duplicates.'));
            } finally {
                findBtn.disabled = false;
            }
        }

        function renderGroup(group, index) {
            const card = document.createElement('li');
            card.className = 'card duplicate-group';

            const heading = document.createElement('div');
            heading.className = 'duplicate-signals';
            const chip = document.createElement('span');
            chip.className = 'duplicate-signal';
            chip.textContent = group.system || '';
            heading.appendChild(chip);

            const games = document.createElement('ul');
            games.className = 'duplicate-group-games';
            for (const game of group.games) {
                const li = document.createElement('li');
                const label = document.createElement('label');
                const radio = document.createElement('input');
                radio.type = 'radio';
                radio.name = `duplicateKeep${index}`;
                radio.value = game.id;
                radio.className = 'duplicate-keep';
                radio.checked = game.id === group.suggested_keep;
                const link = document.createElement('a');
                link.href = `/game/${game.id}`;
                link.textContent = game.title;
                const source = document.createElement('span');
                source.className = 'duplicate-source';
                source.textContent = (SOURCE_LABELS[game.source] || (() => game.source))();
                const file = document.createElement('span');
                file.className = 'duplicate-file';
                file.textContent = game.source === 'file' ? game.file : '';
                label.append(radio, ' ', link, source, ' ', file);
                li.appendChild(label);
                games.appendChild(li);
            }

            const hint = document.createElement('p');
            hint.className = 'duplicate-file';
            hint.textContent = t('The ticked entry is kept.');

            const actions = document.createElement('div');
            actions.className = 'duplicate-group-actions';
            const mergeBtn = document.createElement('button');
            mergeBtn.type = 'button';
            mergeBtn.className = 'btn btn-primary btn-sm';
            mergeBtn.textContent = t('Merge into the ticked entry');
            const rejectBtn = document.createElement('button');
            rejectBtn.type = 'button';
            rejectBtn.className = 'btn btn-secondary btn-sm';
            rejectBtn.textContent = t('Not duplicates');
            actions.append(mergeBtn, rejectBtn);

            const allIds = group.games.map(g => g.id);
            const act = async (url, body, done, fail) => {
                mergeBtn.disabled = rejectBtn.disabled = true;
                try {
                    await API.post(url, body);
                    showNotification(done, 'success');
                    // The buttons were disabled above, so keepFocus has no focused
                    // control to follow: move focus by hand to the next pair's
                    // first button, or to the status line when none is left.
                    const neighbour = card.nextElementSibling || card.previousElementSibling;
                    card.remove();
                    shown -= 1;
                    setCount();
                    const target = neighbour ? neighbour.querySelector('button') : status;
                    if (target === status) status.tabIndex = -1;
                    target.focus();
                } catch (err) {
                    showNotification(failMessage(err, fail), 'error');
                    mergeBtn.disabled = rejectBtn.disabled = false;
                }
            };
            mergeBtn.addEventListener('click', () => {
                const keep = Number(games.querySelector('input:checked').value);
                const keepTitle = group.games.find(g => g.id === keep).title;
                showConfirm(t('Merge entries'),
                    t('Merge into "{title}" and remove the other entries? This cannot be undone.', { title: keepTitle }),
                    () => act('/api/duplicate-entries/merge',
                        { keep_id: keep, remove_ids: allIds.filter(id => id !== keep) },
                        t('Entries merged.'), t('Could not merge these entries.')));
            });
            rejectBtn.addEventListener('click', () => act('/api/duplicate-entries/reject',
                { game_ids: allIds },
                t('Marked as not duplicates.'), t('Could not save that.')));

            card.append(heading, games, hint, actions);
            return card;
        }

        findBtn.addEventListener('click', load);
    }

    document.addEventListener('DOMContentLoaded', () => {
        if (document.getElementById('duplicateEntries')) init();
    });
})();
