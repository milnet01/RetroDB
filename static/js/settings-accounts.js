/**
 * RetroDB Settings page - account sign-ins and avatar
 *
 * PlayStation (NPSSO), Xbox (OpenXBL key) and the avatar picker on the
 * Account tab. Loaded by templates/settings.html; the buttons are in
 * _settings_tabs/account.html. The page's own values come from data
 * attributes on #profileAvatar (data-saved-avatar, data-role-icon).
 *
 * Deferred page script, run after core.bundle.js. It still calls t() and
 * the other helpers only from handlers and page-load code, never while the
 * file itself loads (tests/test_pass59_rom_tools_js.py).
 */

// =============================================================================
// PSN NPSSO WIZARD
// =============================================================================

/** Extract NPSSO from JSON string or raw token */
function extractNpsso(text) {
    text = text.trim();
    // Try parsing as JSON (the full ssocookie response)
    try {
        const obj = JSON.parse(text);
        if (obj.npsso) return obj.npsso;
    } catch {
        // Not JSON: try the patterns below.
    }
    // Try extracting npsso from partial JSON-like string
    const match = text.match(/"npsso"\s*:\s*"([A-Za-z0-9!@#$%^&*()_+=-]{32,})"/);
    if (match) return match[1];
    // If it looks like a raw 64-char token, use as-is
    if (/^[A-Za-z0-9!@#$%^&*()_+=-]{32,}$/.test(text)) return text;
    return null;
}

// Pass 50.3 — wire the drag-to-bookmarks NPSSO bookmarklet. The href is set
// here (not in the template) so we don't embed a javascript: URL in markup
// (CSP / HTML-escaping). Clicking it inside RetroDB does nothing
// (onclick="return false"); it is meant to be dragged to the bookmarks bar and
// clicked while viewing the Sony ssocookie JSON page, where it extracts and
// copies the npsso in one step.
(function setupPsnBookmarklet() {
    const link = document.getElementById('psnBookmarkletLink');
    if (!link) return;
    link.href = `javascript:(function(){var m=document.body.innerText.match(/"npsso"\\s*:\\s*"([^"]+)"/);if(!m){alert('NPSSO not found. Open https://ca.account.sony.com/api/v1/ssocookie while signed in to PlayStation, then click this bookmark.');return;}navigator.clipboard.writeText(m[1]).then(function(){alert('NPSSO copied \\u2014 paste it into RetroDB.');},function(){window.prompt('Copy your NPSSO:',m[1]);});})();`;  // i18n-skip: runs on Sony's page, no translations there
})();

/** Auto-detect on input change */
function psnNpssoAutoDetect(input) {
    const resultEl = document.getElementById('psnNpssoDetectResult');
    const val = input.value.trim();
    if (!val) { resultEl.innerHTML = ''; return; }
    const token = extractNpsso(val);
    if (token && token !== val) {
        input.value = token;
        resultEl.innerHTML = '<span style="color: var(--neon-green);">' + escapeHtml(t('Token extracted from the pasted page')) + '</span>';
    } else if (token) {
        resultEl.innerHTML = '<span style="color: var(--neon-green);">' + escapeHtml(t('Token detected')) + '</span>';
    } else {
        resultEl.innerHTML = '<span style="color: var(--neon-orange);">' + escapeHtml(t('Could not detect a valid NPSSO token')) + '</span>';
    }
}

/** Put the cursor in the token box. Reading the clipboard from a script
 *  makes the browser ask for permission; Ctrl+V into the box does not, and
 *  psnNpssoAutoDetect pulls the token out of what is pasted (PASS-59-111). */
function psnFocusNpssoBox() {
    const input = document.getElementById('userPsnNpsso');
    input.focus();
    input.select();
    document.getElementById('psnNpssoDetectResult').innerHTML =
        '<span style="color: var(--text-secondary);">' + escapeHtml(t('Now press Ctrl+V to paste.')) + '</span>';
}

/** Save NPSSO + test in one step */
// Saves a new NPSSO and signs in with it; returns whether Sony took it.
async function psnSaveAndTest(npsso) {
    const resultSpan = document.getElementById('psnTestResult');
    const username = document.getElementById('userPsnUsername').value.trim();
    resultSpan.innerHTML = '<span style="color: var(--text-secondary);">' + escapeHtml(t('Saving and connecting...')) + '</span>';

    try {
        const resp = await fetch('/api/psn/save-npsso', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ npsso, username })
        });
        const data = await resp.json();

        if (data.success) {
            const msg = t('Connected as %(name)s').replace('%(name)s', data.username || '');
            resultSpan.innerHTML = '<span style="color: var(--neon-green);">' + escapeHtml(msg) + '</span>';
            if (data.username && !username) {
                document.getElementById('userPsnUsername').value = data.username;
            }
            loadPsnTokenStatus();
            return true;
        }
        resultSpan.innerHTML = '<span style="color: var(--neon-red-text);">' + escapeHtml(data.error || t('Connection failed')) + '</span>';
    } catch (e) {
        resultSpan.innerHTML = '<span style="color: var(--neon-red-text);">' + escapeHtml(t('Error: %(msg)s').replace('%(msg)s', e.message)) + '</span>';
    }
    return false;
}

/** Show whether the user must act on their PSN sign-in. Sony's own 10-day
 *  session is not shown: RetroDB signs in again from the saved NPSSO when it
 *  lapses, so only a refused NPSSO needs the user (PASS-59-111). */
async function loadPsnTokenStatus() {
    const statusEl = document.getElementById('psnTokenStatus');
    try {
        const resp = await fetch('/api/psn/token-info');
        const data = await resp.json();
        let color, textColor, bg, icon, msg;
        if (data.refused) {
            const when = new Date(data.refused_at * 1000).toLocaleDateString(document.documentElement.lang || undefined, { year: 'numeric', month: 'short', day: 'numeric' });
            color = 'var(--neon-red)'; textColor = 'var(--neon-red-text)'; bg = 'color-mix(in srgb, var(--neon-red) 10%, transparent)'; icon = '&#10007;';
            msg = t('Sony refused your saved NPSSO token on %(date)s. Get a new one with the steps below.').replace('%(date)s', when);
        } else if (data.has_token) {
            color = 'var(--neon-green)'; textColor = color; bg = 'color-mix(in srgb, var(--neon-green) 10%, transparent)'; icon = '&#10003;';
            msg = t('Connected to PSN. RetroDB keeps the sign-in going by itself. You need a new token only if Sony refuses this one.');
        } else {
            statusEl.style.display = 'none';
            return;
        }
        statusEl.style.display = 'flex';
        statusEl.style.background = bg;
        statusEl.style.border = '1px solid ' + color;
        statusEl.innerHTML = '<span style="color:' + textColor + '; font-weight: 600;">' + icon + '</span>' +
            '<span style="color: var(--text-primary);">' + escapeHtml(msg) + '</span>';
    } catch (e) {
        statusEl.style.display = 'none';
    }
}

// Load PSN token status on page load
document.addEventListener('DOMContentLoaded', loadPsnTokenStatus);

// =============================================================================
// XBOX (OpenXBL key, PASS-59-261). The saved key is never sent back to the page.
// =============================================================================

async function loadXboxKeyStatus() {
    const statusEl = document.getElementById('xboxKeyStatus');
    if (!statusEl) return;
    try {
        const data = await (await fetch('/api/xbox/status')).json();
        document.getElementById('xboxRemoveKeyBtn').style.display = data.connected ? '' : 'none';
        statusEl.textContent = data.connected
            ? t('Key saved. Connected as %(name)s.').replace('%(name)s', data.gamertag || '?')
            : t('No key saved.');
    } catch (e) {
        statusEl.textContent = '';
    }
}

async function xboxSaveKey(apiKey) {
    const input = document.getElementById('userXboxKey');
    const result = document.getElementById('xboxKeyResult');
    result.innerHTML = '<span style="color: var(--text-secondary);">' + escapeHtml(t('Saving and connecting...')) + '</span>';
    try {
        const data = await (await fetch('/api/xbox/key', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ api_key: apiKey })
        })).json();
        if (data.success) {
            input.value = '';
            const msg = t('Connected as %(name)s').replace('%(name)s', data.gamertag || '');
            result.innerHTML = '<span style="color: var(--neon-green);">' + escapeHtml(msg) + '</span>';
            loadXboxKeyStatus();
        } else {
            result.innerHTML = '<span style="color: var(--neon-red-text);">' + escapeHtml(data.error || t('Connection failed')) + '</span>';
        }
    } catch (e) {
        result.innerHTML = '<span style="color: var(--neon-red-text);">' + escapeHtml(t('Error: %(msg)s').replace('%(msg)s', e.message)) + '</span>';
    }
}

function xboxRemoveKey() {
    showConfirm(t('Remove Xbox key'), t('Remove your OpenXBL key? Your imported games and achievements stay.'), async () => {
        try {
            await API.post('/api/xbox/disconnect');
            document.getElementById('xboxKeyResult').textContent = '';
        } catch (e) {
            showNotification(e.message || t('Could not remove the Xbox key.'), 'error');
        }
        loadXboxKeyStatus();
    });
}
window.xboxRemoveKey = xboxRemoveKey;
document.addEventListener('DOMContentLoaded', loadXboxKeyStatus);

// =============================================================================
// AVATAR PICKER
// =============================================================================

let selectedDefaultAvatar = null;
// The saved avatar, kept current by each change below, so the picker
// preselects the one in use rather than the one the page loaded with
// (PASS-59-571). The page's value is on #profileAvatar (data-saved-avatar).
let currentAvatar = '';
document.addEventListener('DOMContentLoaded', () => {
    currentAvatar = document.getElementById('profileAvatar')?.dataset.savedAvatar || '';
});

function openAvatarPicker() {
    const trigger = document.activeElement;
    selectedDefaultAvatar = null;
    document.querySelectorAll('.avatar-option').forEach(opt => {
        opt.classList.remove('selected');
        opt.setAttribute('aria-pressed', 'false');
    });
    if (currentAvatar.startsWith('default_')) {
        const opt = document.querySelector('.avatar-option[data-avatar="' + currentAvatar + '"]');
        if (opt) {
            opt.classList.add('selected');
            opt.setAttribute('aria-pressed', 'true');
            selectedDefaultAvatar = currentAvatar;
        }
    }
    const overlay = document.getElementById('avatarPickerOverlay');
    overlay.classList.add('active');
    if (window.ModalFocusTrap) {
        ModalFocusTrap.activate(overlay, trigger, { onEscape: closeAvatarPicker });
    }
}

function closeAvatarPicker() {
    document.getElementById('avatarPickerOverlay').classList.remove('active');
    if (window.ModalFocusTrap) ModalFocusTrap.deactivate();
}

function selectDefaultAvatar(name, el) {
    document.querySelectorAll('.avatar-option').forEach(opt => {
        opt.classList.remove('selected');
        opt.setAttribute('aria-pressed', 'false');
    });
    el.classList.add('selected');
    el.setAttribute('aria-pressed', 'true');
    selectedDefaultAvatar = name;
}

function updateAllAvatars(url) {
    // Update profile avatar
    const profileAvatar = document.getElementById('profileAvatar');
    // The picture shown when no avatar is set: the role's icon (role_icon in the template).
    const roleIcon = profileAvatar.dataset.roleIcon;
    if (url) {
        profileAvatar.innerHTML = '<img src="' + escapeHtml(url) + '" alt="" style="width:100%;height:100%;border-radius:50%;object-fit:cover;">';
    } else {
        profileAvatar.innerHTML = roleIcon;
    }
    // Update sidebar avatar
    const sidebarAvatar = document.querySelector('.user-indicator-avatar');
    if (sidebarAvatar) {
        if (url) {
            sidebarAvatar.innerHTML = '<img src="' + escapeHtml(url) + '" alt="" class="user-avatar-img">';
        } else {
            sidebarAvatar.innerHTML = roleIcon;
        }
    }
    // Show/hide remove link
    const removeRow = document.getElementById('avatarRemoveRow');
    if (removeRow) removeRow.style.display = url ? '' : 'none';
}

async function uploadCustomAvatar(fileInput) {
    if (!fileInput.files.length) return;
    const formData = new FormData();
    formData.append('avatar', fileInput.files[0]);
    try {
        const resp = await fetch('/api/users/avatar', { method: 'POST', body: formData });
        const data = await resp.json();
        if (data.success) {
            currentAvatar = '';   // an upload, not one of the defaults
            updateAllAvatars(data.avatar_url);
            closeAvatarPicker();
            showNotification(t('Avatar updated!'), 'success');
        } else {
            showNotification(data.error || t('Upload failed'), 'error');
        }
    } catch (e) {
        showNotification(t('Upload failed: {error}', {error: e.message}), 'error');
    }
    fileInput.value = '';
}

async function removeAvatar() {
    try {
        const resp = await fetch('/api/users/avatar/remove', { method: 'POST', headers: { 'Content-Type': 'application/json' } });
        const data = await resp.json();
        if (data.success) {
            selectedDefaultAvatar = null;
            currentAvatar = '';
            document.querySelectorAll('.avatar-option').forEach(opt => {
                opt.classList.remove('selected');
                opt.setAttribute('aria-pressed', 'false');
            });
            updateAllAvatars(null);
            closeAvatarPicker();
            showNotification(t('Avatar removed'), 'success');
        } else {
            showNotification(data.error || t('Failed to remove avatar'), 'error');
        }
    } catch (e) {
        showNotification(t('Failed to remove avatar'), 'error');
    }
}

async function saveAvatarChoice() {
    if (!selectedDefaultAvatar) {
        closeAvatarPicker();
        return;
    }
    try {
        const resp = await fetch('/api/users/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ avatar: selectedDefaultAvatar })
        });
        const data = await resp.json();
        if (data.success) {
            currentAvatar = selectedDefaultAvatar;
            const url = document.querySelector('.avatar-option[data-avatar="' + selectedDefaultAvatar + '"] img').getAttribute('src');
            updateAllAvatars(url);
            closeAvatarPicker();
            showNotification(t('Avatar updated!'), 'success');
        } else {
            showNotification(data.error || t('Failed to save avatar'), 'error');
        }
    } catch (e) {
        showNotification(t('Failed to save avatar'), 'error');
    }
}
