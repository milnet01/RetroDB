/**
 * PASS-59-341 — an editor's own pictures of what is inside the box.
 *
 * Each row in the edit modal adds, replaces or removes one kind: the inside
 * of the cover, the disc or cartridge, the manual. It saves at once, and the
 * open box in the cover zoom (box-viewer.js) follows without a reload.
 */
(function () {
    'use strict';

    async function send(row, method, body) {
        try {
            const resp = await fetch(`/api/games/${row.dataset.gameId}/box-scans/${row.dataset.ownScan}`, {method, body});
            return await resp.json();
        } catch (e) {
            console.error('Box picture request failed:', e);
            return {};
        }
    }

    function apply(row, data) {
        if (window.BoxViewer) BoxViewer.setScans(data.box_scans);
        const has = data.own_kinds.includes(row.dataset.ownScan);
        const pick = row.querySelector('[data-own-scan-pick]');
        const remove = row.querySelector('[data-own-scan-remove]');
        pick.textContent = has ? t('Replace') : t('Add');
        if (!has && document.activeElement === remove) pick.focus();
        remove.hidden = !has;
    }

    async function upload(row, file) {
        const form = new FormData();
        form.append('file', file, file.name);
        const done = setButtonBusy(row.querySelector('[data-own-scan-pick]'), t('Uploading…'));
        const reply = await send(row, 'POST', form);
        done();
        if (reply.success) {
            apply(row, reply.data);
            showNotification(t('Picture saved.'), 'success');
        } else {
            showNotification(reply.error || t('The picture could not be saved.'), 'error');
        }
    }

    async function remove(row) {
        const reply = await send(row, 'DELETE');
        if (reply.success) {
            apply(row, reply.data);
            showNotification(t('Picture removed.'), 'success');
        } else {
            showNotification(reply.error || t('The picture could not be removed.'), 'error');
        }
    }

    function init() {
        for (const row of document.querySelectorAll('[data-own-scan]')) {
            const input = row.querySelector('input[type="file"]');
            row.querySelector('[data-own-scan-pick]').addEventListener('click', () => input.click());
            input.addEventListener('change', () => {
                const file = input.files[0];
                input.value = '';  // so picking the same file again still fires
                if (file) upload(row, file);
            });
            row.querySelector('[data-own-scan-remove]').addEventListener('click', () => {
                showConfirm(t('Remove this picture?'),
                    t('Your picture is deleted. A scraped one shows again if the game has one.'),
                    () => remove(row));
            });
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
