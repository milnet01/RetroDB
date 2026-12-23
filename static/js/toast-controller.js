/**
 * RetroDB Unified Toast Controller
 * Handles all job toast notifications: Bulk Scrape, RA Sync, RA Refresh,
 * PSN Refresh, Image Resize, Build 3D Boxes, AI Fill, Bulk HLTB Lookup and
 * Alternate Titles. Their colours are the theme's (CSS variables).
 * Version: 1.21.0
 *
 * Polling strategy (v1.21.0):
 *   - On page load: one-time burst poll of all endpoints to detect in-progress jobs
 *   - Active jobs: 2s polling until complete
 *   - No idle polling — cross-tab events use BroadcastChannel
 *   - Tab re-focus: burst poll to catch anything missed while hidden
 */

window.RetroDB = window.RetroDB || {};

// =============================================================================
// TOAST TYPES
// One record per job type. Everything the controller knows about a job lives
// here: its colours, its status and cancel URLs, its stack position, the stats
// its card shows and which status fields fill the card's lines. To add a job,
// add a record (and a ThemeIcons entry per theme); no other list needs it.
//
//   id             the type key used by the status endpoints and broadcasts
//   endpoint       status URL, polled while the job runs
//   cancelUrl      POST here to cancel the job
//   pause          {pause, resume} URLs, for jobs that can be paused
//   priority       stack position: lower sits higher, and each type has its
//                  own number (CSS order = 100 - priority)
//   editorOnly     the status route needs an editor, so viewers do not poll it
//   countsProcessing  the "current" count is the server's `processing`
//   stats          the counters under the progress bar (see the sets below)
//   subtitleFields status fields tried in turn for the subtitle
//   systemName     the line under the title, from the status
//   extraLine      the line under the subtitle, from the status
// =============================================================================

// Counters under the progress bar. `name` is the status field; `icon` is a
// themed icon key and `glyph` a fixed symbol; `css` colours the counter.
const SCRAPE_STATS = [
    { name: 'success', css: 'success', icon: 'stat-success' },
    { name: 'failed', css: 'failed', icon: 'stat-failed' },
    { name: 'skipped', css: 'skipped', icon: 'stat-skipped' }
];
const FOUND_STATS = [
    { name: 'success', css: 'success', icon: 'ra-sync', label: () => t('found') }
];
const RESIZE_STATS = [
    { name: 'upscaled', css: 'success', glyph: '⬆️' },
    { name: 'downscaled', css: 'failed', glyph: '⬇️' },
    { name: 'skipped', css: 'skipped', icon: 'stat-skipped' }
];

const GAME_OR_SYSTEM = ['current_game', 'current_system'];
const NO_LINE = () => '';
const SYSTEM_NAME = (d) => d.system_name || '';
const CURRENT_SYSTEM = (d) => d.current_system || '';

const ToastTypes = {
    BULK_SCRAPE: {
        id: 'bulk-scrape',
        get name() { return t('Bulk Scrape'); },
        endpoint: '/api/bulk-scrape-job/status',
        cancelUrl: '/api/bulk-scrape-job/cancel',
        pause: { pause: '/api/bulk-scrape-job/pause', resume: '/api/bulk-scrape-job/resume' },
        priority: 100,
        countsProcessing: true,
        stats: SCRAPE_STATS,
        subtitleFields: GAME_OR_SYSTEM,
        systemName: SYSTEM_NAME,
        extraLine: NO_LINE,
        icon: '⏳',
        activeColor: 'var(--neon-cyan)',
        queuedColor: 'var(--primary-cyan-dark)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    RA_SYNC: {
        id: 'ra-sync',
        get name() { return t('RA Sync'); },
        endpoint: '/api/achievements/sync-status',
        cancelUrl: '/api/achievements/sync-cancel',
        priority: 101,
        stats: SCRAPE_STATS,
        subtitleFields: GAME_OR_SYSTEM,
        systemName: SYSTEM_NAME,
        extraLine: NO_LINE,
        icon: '🏆',
        activeColor: 'var(--neon-orange)',
        queuedColor: 'color-mix(in srgb, var(--neon-orange) 80%, black)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    RA_REFRESH: {
        id: 'ra-refresh',
        get name() { return t('RA Refresh'); },
        endpoint: '/api/refresh-retroachievements/status',
        cancelUrl: '/api/refresh-retroachievements/cancel',
        priority: 102,
        stats: FOUND_STATS,
        subtitleFields: ['current_game'],
        systemName: CURRENT_SYSTEM,
        extraLine: NO_LINE,
        icon: '🔄',
        activeColor: 'var(--neon-purple)',
        queuedColor: 'color-mix(in srgb, var(--neon-purple) 80%, black)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    PSN_REFRESH: {
        id: 'psn-refresh',
        get name() { return t('PSN Refresh'); },
        endpoint: '/api/psn/bulk-refresh/status',
        cancelUrl: '/api/psn/bulk-refresh/cancel',
        pause: { pause: '/api/psn/bulk-refresh/pause', resume: '/api/psn/bulk-refresh/resume' },
        priority: 103,
        stats: SCRAPE_STATS,
        subtitleFields: ['current_game'],
        systemName: NO_LINE,
        extraLine: (d) => d.current_npwr || '',
        icon: '🏆',
        activeColor: 'var(--accent-psn)',
        queuedColor: 'color-mix(in srgb, var(--accent-psn) 70%, black)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    IMAGE_RESIZE: {
        id: 'image-resize',
        get name() { return t('Image Resize'); },
        endpoint: '/api/maintenance/image-resize/status',
        cancelUrl: '/api/maintenance/image-resize/cancel',
        priority: 104,
        stats: RESIZE_STATS,
        subtitleFields: ['current_game', 'current_file'],
        systemName: (d) => (d.current_type
            ? (d.current_system ? `${d.current_system} · ${d.current_type}` : d.current_type) : ''),
        // The image file, when the subtitle names the game it belongs to.
        extraLine: (d) => (d.current_game ? (d.current_file || '') : ''),
        icon: '🖼️',
        activeColor: 'var(--neon-green)',
        queuedColor: 'color-mix(in srgb, var(--neon-green) 80%, black)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    BOX_BUILD: {
        id: 'box-build',
        get name() { return t('Build 3D Boxes'); },
        endpoint: '/api/maintenance/box-build/status',
        cancelUrl: '/api/maintenance/box-build/cancel',
        priority: 106,
        stats: SCRAPE_STATS,
        subtitleFields: GAME_OR_SYSTEM,
        systemName: CURRENT_SYSTEM,
        extraLine: NO_LINE,
        icon: '📦',
        activeColor: 'var(--neon-green)',
        queuedColor: 'color-mix(in srgb, var(--neon-green) 80%, black)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    AI_FILL: {
        id: 'ai-fill',
        get name() { return t('AI Fill'); },
        endpoint: '/api/ai-fill-bulk/status',
        cancelUrl: '/api/ai-fill-bulk/cancel',
        priority: 105,
        editorOnly: true,
        countsProcessing: true,
        stats: SCRAPE_STATS,
        subtitleFields: GAME_OR_SYSTEM,
        systemName: SYSTEM_NAME,
        extraLine: NO_LINE,
        icon: '🤖',
        activeColor: 'var(--secondary-magenta)',
        queuedColor: 'var(--secondary-magenta-dark)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    HLTB_BULK: {
        id: 'hltb-bulk',
        get name() { return t('Look Up Play Times'); },
        endpoint: '/api/hltb/bulk/status',
        cancelUrl: '/api/hltb/bulk/cancel',
        priority: 107,
        stats: [],
        subtitleFields: GAME_OR_SYSTEM,
        systemName: NO_LINE,
        extraLine: NO_LINE,
        icon: '⏱',
        activeColor: 'var(--neon-cyan)',
        queuedColor: 'var(--primary-cyan-dark)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    },
    ALT_TITLES: {
        id: 'alt-titles-backfill',
        get name() { return t('Alternate Titles'); },
        endpoint: '/api/maintenance/alt-titles-backfill/status',
        cancelUrl: '/api/maintenance/alt-titles-backfill/cancel',
        priority: 108,
        stats: [],
        subtitleFields: GAME_OR_SYSTEM,
        systemName: NO_LINE,
        extraLine: NO_LINE,
        icon: '🌐',
        activeColor: 'var(--neon-cyan)',
        queuedColor: 'var(--primary-cyan-dark)',
        completedColor: 'var(--toast-success)',
        pausedColor: 'var(--toast-warning)'
    }
};

// The records by type id.
const ToastTypeById = Object.fromEntries(
    Object.values(ToastTypes).map((config) => [config.id, config]));

// =============================================================================
// THEME-AWARE TOAST ICONS
// Each theme gets unique icons that match its aesthetic
// =============================================================================

const ThemeIcons = {
    cyberpunk: {
        // Job types
        'bulk-scrape': '⏳', 'ra-sync': '🏆', 'ra-refresh': '🔄',
        'psn-refresh': '🏆', 'image-resize': '🖼️', 'box-build': '📦', 'ai-fill': '🤖',
        'hltb-bulk': '⏱', 'alt-titles-backfill': '🌐',
        // Job states
        paused: '⏸️', resume: '▶️', complete: '✅', queued: '📋',
        cancelled: '❌', background: '🔽',
        // Notification types
        success: '✅', error: '❌', warning: '⚠️', info: 'ℹ️',
        // Stats
        'stat-success': '✅', 'stat-failed': '❌', 'stat-skipped': '⏭️',
        // Actions
        starting: '⏳', running: '⏳', cancel: '❌', save: '✅',
        loading: '🔄'
    },
    matrix: {
        'bulk-scrape': '⟩⟩', 'ra-sync': '◈', 'ra-refresh': '⟳',
        'psn-refresh': '◈', 'image-resize': '⊞', 'box-build': '⊞', 'ai-fill': '◎',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▮▮', resume: '▶', complete: '✓', queued: '≡',
        cancelled: '✗', background: '▼',
        success: '✓', error: '✗', warning: '▲', info: '◆',
        'stat-success': '✓', 'stat-failed': '✗', 'stat-skipped': '▷',
        starting: '▶', running: '▶', cancel: '✗', save: '✓',
        loading: '⟳'
    },
    amber: {
        'bulk-scrape': '►', 'ra-sync': '★', 'ra-refresh': '↻',
        'psn-refresh': '★', 'image-resize': '▦', 'box-build': '▦', 'ai-fill': '◘',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◦',
        paused: '‖', resume: '►', complete: '●', queued: '░',
        cancelled: '■', background: '▾',
        success: '●', error: '■', warning: '▲', info: '◦',
        'stat-success': '●', 'stat-failed': '■', 'stat-skipped': '▻',
        starting: '►', running: '►', cancel: '■', save: '●',
        loading: '↻'
    },
    ocean: {
        'bulk-scrape': '≋', 'ra-sync': '⚓', 'ra-refresh': '↺',
        'psn-refresh': '⚓', 'image-resize': '◇', 'box-build': '◇', 'ai-fill': '❂',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '∿', resume: '▶', complete: '◉', queued: '⊕',
        cancelled: '⊘', background: '▿',
        success: '◉', error: '⊘', warning: '◈', info: '◎',
        'stat-success': '◉', 'stat-failed': '⊘', 'stat-skipped': '▹',
        starting: '≋', running: '≋', cancel: '⊘', save: '◉',
        loading: '↺'
    },
    christian: {
        'bulk-scrape': '✦', 'ra-sync': '☩', 'ra-refresh': '❋',
        'psn-refresh': '☩', 'image-resize': '✥', 'box-build': '✥', 'ai-fill': '✺',
        'hltb-bulk': '✠', 'alt-titles-backfill': '✣',
        paused: '◆', resume: '▶', complete: '✧', queued: '⚜',
        cancelled: '✘', background: '▽',
        success: '✧', error: '✘', warning: '◈', info: '✦',
        'stat-success': '✧', 'stat-failed': '✘', 'stat-skipped': '▸',
        starting: '✦', running: '✦', cancel: '✘', save: '✧',
        loading: '❋'
    },
    bladerunner: {
        'bulk-scrape': '▸▸', 'ra-sync': '◆', 'ra-refresh': '⟲',
        'psn-refresh': '◆', 'image-resize': '⬡', 'box-build': '⬡', 'ai-fill': '◬',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▪▪', resume: '▶', complete: '◉', queued: '▫',
        cancelled: '✕', background: '▾',
        success: '◉', error: '✕', warning: '◈', info: '◇',
        'stat-success': '◉', 'stat-failed': '✕', 'stat-skipped': '▹',
        starting: '▸▸', running: '▸▸', cancel: '✕', save: '◉',
        loading: '⟲'
    },
    elite: {
        'bulk-scrape': '>>>', 'ra-sync': '*', 'ra-refresh': '~',
        'psn-refresh': '*', 'image-resize': '#', 'box-build': '#', 'ai-fill': 'AI',
        'hltb-bulk': 'T', 'alt-titles-backfill': 'A',
        paused: '||', resume: '>', complete: 'OK', queued: '...',
        cancelled: 'X', background: 'v',
        success: 'OK', error: 'X', warning: '!', info: '>',
        'stat-success': 'OK', 'stat-failed': 'X', 'stat-skipped': '-',
        starting: '>>>', running: '>>>', cancel: 'X', save: 'OK',
        loading: '~'
    },
    arcade: {
        'bulk-scrape': '▶▶', 'ra-sync': '★', 'ra-refresh': '↻',
        'psn-refresh': '★', 'image-resize': '▦', 'box-build': '▦', 'ai-fill': '◘',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◦',
        paused: '‖', resume: '►', complete: '★', queued: '◌',
        cancelled: '■', background: '▾',
        success: '●', error: '■', warning: '▲', info: '◦',
        'stat-success': '●', 'stat-failed': '■', 'stat-skipped': '▻',
        starting: '▶▶', running: '▶▶', cancel: '■', save: '●',
        loading: '◐'
    },
    pocketlcd: {
        'bulk-scrape': '>>>', 'ra-sync': '*', 'ra-refresh': '~',
        'psn-refresh': '*', 'image-resize': '#', 'box-build': '#', 'ai-fill': 'AI',
        'hltb-bulk': 'T', 'alt-titles-backfill': 'A',
        paused: '||', resume: '>', complete: 'OK', queued: '...',
        cancelled: 'X', background: 'v',
        success: 'OK', error: 'X', warning: '!', info: '>',
        'stat-success': 'OK', 'stat-failed': 'X', 'stat-skipped': '-',
        starting: '>>>', running: '>>>', cancel: 'X', save: 'OK',
        loading: '~'
    },
    sunset: {
        'bulk-scrape': '►', 'ra-sync': '★', 'ra-refresh': '↻',
        'psn-refresh': '★', 'image-resize': '▦', 'box-build': '▦', 'ai-fill': '◘',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◦',
        paused: '‖', resume: '►', complete: '☀', queued: '░',
        cancelled: '■', background: '▾',
        success: '☀', error: '■', warning: '▲', info: '◦',
        'stat-success': '☀', 'stat-failed': '■', 'stat-skipped': '▻',
        starting: '►', running: '►', cancel: '■', save: '☀',
        loading: '↻'
    },
    vector: {
        'bulk-scrape': '>>>', 'ra-sync': '*', 'ra-refresh': '~',
        'psn-refresh': '*', 'image-resize': '#', 'box-build': '#', 'ai-fill': 'AI',
        'hltb-bulk': 'T', 'alt-titles-backfill': 'A',
        paused: '||', resume: '>', complete: '+', queued: '...',
        cancelled: 'X', background: 'v',
        success: '+', error: 'X', warning: '/!\\', info: '>',
        'stat-success': '+', 'stat-failed': 'X', 'stat-skipped': '-',
        starting: '>>>', running: '>>>', cancel: 'X', save: '+',
        loading: '~'
    },
    pacman: {
        'bulk-scrape': '►', 'ra-sync': '◆', 'ra-refresh': '↻',
        'psn-refresh': '◆', 'image-resize': '▦', 'box-build': '▦', 'ai-fill': '◘',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◦',
        paused: '‖', resume: '►', complete: '●', queued: '· · ·',
        cancelled: '■', background: '▾',
        success: '●', error: '■', warning: '▲', info: '◦',
        'stat-success': '●', 'stat-failed': '■', 'stat-skipped': '▻',
        starting: '►', running: '►', cancel: '■', save: '●',
        loading: '◔'
    },
    castlevania: {
        'bulk-scrape': '▸▸', 'ra-sync': '✝', 'ra-refresh': '⟲',
        'psn-refresh': '✝', 'image-resize': '⬡', 'box-build': '⬡', 'ai-fill': '◬',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▪▪', resume: '▶', complete: '✦', queued: '▫',
        cancelled: '✕', background: '▾',
        success: '✦', error: '✕', warning: '◈', info: '◇',
        'stat-success': '✦', 'stat-failed': '✕', 'stat-skipped': '▹',
        starting: '▸▸', running: '▸▸', cancel: '✕', save: '✦',
        loading: '⟲'
    },
    metroid: {
        'bulk-scrape': '◎', 'ra-sync': '⚓', 'ra-refresh': '↺',
        'psn-refresh': '⚓', 'image-resize': '◇', 'box-build': '◇', 'ai-fill': '❂',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '∿', resume: '▶', complete: '◉', queued: '⊕',
        cancelled: '⊘', background: '▿',
        success: '◉', error: '⊘', warning: '◈', info: '◎',
        'stat-success': '◉', 'stat-failed': '⊘', 'stat-skipped': '▹',
        starting: '◎', running: '◎', cancel: '⊘', save: '◉',
        loading: '◌'
    },
    zelda: {
        'bulk-scrape': '▸▸', 'ra-sync': '▲', 'ra-refresh': '⟲',
        'psn-refresh': '▲', 'image-resize': '⬡', 'box-build': '⬡', 'ai-fill': '◬',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▪▪', resume: '▶', complete: '▲', queued: '▫',
        cancelled: '✕', background: '▾',
        success: '▲', error: '✕', warning: '!', info: '◇',
        'stat-success': '▲', 'stat-failed': '✕', 'stat-skipped': '▹',
        starting: '▸▸', running: '▸▸', cancel: '✕', save: '▲',
        loading: '⟲'
    },
    mario: {
        'bulk-scrape': '►', 'ra-sync': '★', 'ra-refresh': '↻',
        'psn-refresh': '★', 'image-resize': '▦', 'box-build': '▦', 'ai-fill': '◘',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◦',
        paused: '‖', resume: '►', complete: '★', queued: '░',
        cancelled: '■', background: '▾',
        success: '★', error: '■', warning: '▲', info: '◦',
        'stat-success': '★', 'stat-failed': '■', 'stat-skipped': '▻',
        starting: '►', running: '►', cancel: '■', save: '★',
        loading: '↻'
    },
    sonic: {
        'bulk-scrape': '»', 'ra-sync': '⚓', 'ra-refresh': '↺',
        'psn-refresh': '⚓', 'image-resize': '◇', 'box-build': '◇', 'ai-fill': '❂',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '∿', resume: '▶', complete: '◯', queued: '⊕',
        cancelled: '⊘', background: '▿',
        success: '◯', error: '⊘', warning: '◈', info: '◎',
        'stat-success': '◯', 'stat-failed': '⊘', 'stat-skipped': '▹',
        starting: '»', running: '»', cancel: '⊘', save: '◯',
        loading: '↺'
    },
    doom: {
        'bulk-scrape': '►', 'ra-sync': '★', 'ra-refresh': '↻',
        'psn-refresh': '★', 'image-resize': '▦', 'box-build': '▦', 'ai-fill': '◘',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◦',
        paused: '‖', resume: '►', complete: '●', queued: '░',
        cancelled: '✖', background: '▾',
        success: '●', error: '✖', warning: '☠', info: '◦',
        'stat-success': '●', 'stat-failed': '✖', 'stat-skipped': '▻',
        starting: '►', running: '►', cancel: '✖', save: '●',
        loading: '↻'
    },
    wipeout: {
        'bulk-scrape': '⟫', 'ra-sync': '◆', 'ra-refresh': '⟲',
        'psn-refresh': '◆', 'image-resize': '⬡', 'box-build': '⬡', 'ai-fill': '◬',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▪▪', resume: '▶', complete: '◉', queued: '▫',
        cancelled: '✕', background: '▾',
        success: '◉', error: '✕', warning: '◈', info: '◇',
        'stat-success': '◉', 'stat-failed': '✕', 'stat-skipped': '▹',
        starting: '⟫', running: '⟫', cancel: '✕', save: '◉',
        loading: '⟲'
    },
    crash: {
        'bulk-scrape': '►', 'ra-sync': '★', 'ra-refresh': '↻',
        'psn-refresh': '★', 'image-resize': '▣', 'box-build': '▣', 'ai-fill': '◘',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◦',
        paused: '‖', resume: '►', complete: '●', queued: '▣',
        cancelled: '■', background: '▾',
        success: '●', error: '■', warning: '▲', info: '◦',
        'stat-success': '●', 'stat-failed': '■', 'stat-skipped': '▻',
        starting: '►', running: '►', cancel: '■', save: '●',
        loading: '↻'
    },
    spyro: {
        'bulk-scrape': '✦', 'ra-sync': '◆', 'ra-refresh': '❋',
        'psn-refresh': '◆', 'image-resize': '✥', 'box-build': '✥', 'ai-fill': '✺',
        'hltb-bulk': '✠', 'alt-titles-backfill': '✣',
        paused: '◆', resume: '▶', complete: '◆', queued: '⚜',
        cancelled: '✘', background: '▽',
        success: '◆', error: '✘', warning: '◈', info: '✦',
        'stat-success': '◆', 'stat-failed': '✘', 'stat-skipped': '▸',
        starting: '✦', running: '✦', cancel: '✘', save: '◆',
        loading: '❋'
    },
    ffvii: {
        'bulk-scrape': '≋', 'ra-sync': '⚓', 'ra-refresh': '↺',
        'psn-refresh': '⚓', 'image-resize': '◇', 'box-build': '◇', 'ai-fill': '◍',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '∿', resume: '▶', complete: '◍', queued: '⊕',
        cancelled: '⊘', background: '▿',
        success: '◍', error: '⊘', warning: '◈', info: '◎',
        'stat-success': '◍', 'stat-failed': '⊘', 'stat-skipped': '▹',
        starting: '≋', running: '≋', cancel: '⊘', save: '◍',
        loading: '↺'
    },
    halo: {
        'bulk-scrape': '⟩⟩', 'ra-sync': '⬢', 'ra-refresh': '⟳',
        'psn-refresh': '⬢', 'image-resize': '⊞', 'box-build': '⊞', 'ai-fill': '◎',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▮▮', resume: '▶', complete: '✓', queued: '≡',
        cancelled: '✗', background: '▼',
        success: '✓', error: '✗', warning: '▲', info: '◆',
        'stat-success': '✓', 'stat-failed': '✗', 'stat-skipped': '▷',
        starting: '▶', running: '▶', cancel: '✗', save: '✓',
        loading: '◐'
    },
    gears: {
        'bulk-scrape': '⟩⟩', 'ra-sync': '⚙', 'ra-refresh': '⟳',
        'psn-refresh': '⚙', 'image-resize': '⊞', 'box-build': '⚙', 'ai-fill': '◎',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▮▮', resume: '▶', complete: '✓', queued: '≡',
        cancelled: '✗', background: '▼',
        success: '✓', error: '✗', warning: '▲', info: '◆',
        'stat-success': '✓', 'stat-failed': '✗', 'stat-skipped': '▷',
        starting: '▶', running: '▶', cancel: '✗', save: '✓',
        loading: '⚙'
    },
    forza: {
        'bulk-scrape': '»»', 'ra-sync': '◆', 'ra-refresh': '⟲',
        'psn-refresh': '◆', 'image-resize': '⬡', 'box-build': '⬡', 'ai-fill': '◬',
        'hltb-bulk': '◷', 'alt-titles-backfill': '◌',
        paused: '▪▪', resume: '▶', complete: '⚑', queued: '▫',
        cancelled: '✕', background: '▾',
        success: '⚑', error: '✕', warning: '◈', info: '◇',
        'stat-success': '⚑', 'stat-failed': '✕', 'stat-skipped': '▹',
        starting: '»»', running: '»»', cancel: '✕', save: '⚑',
        loading: '⟲'
    },
    fable: {
        'bulk-scrape': '✦', 'ra-sync': '☩', 'ra-refresh': '❋',
        'psn-refresh': '☩', 'image-resize': '✥', 'box-build': '✥', 'ai-fill': '✺',
        'hltb-bulk': '✠', 'alt-titles-backfill': '✣',
        paused: '◆', resume: '▶', complete: '✧', queued: '⚜',
        cancelled: '✘', background: '▽',
        success: '✧', error: '✘', warning: '◈', info: '✦',
        'stat-success': '✧', 'stat-failed': '✘', 'stat-skipped': '▸',
        starting: '✦', running: '✦', cancel: '✘', save: '✧',
        loading: '❋'
    }
};

/**
 * Get a themed icon by key.
 * @param {string} key - Icon key (job type, state, or notification type)
 * @param {string} [fallback] - Fallback if key not found
 * @returns {string} Themed icon character(s)
 */
function getThemedIcon(key, fallback) {
    const theme = document.documentElement.getAttribute('data-theme') || 'cyberpunk';
    const icons = ThemeIcons[theme] || ThemeIcons.cyberpunk;
    return icons[key] || fallback || ThemeIcons.cyberpunk[key] || key;
}

// =============================================================================
// UNIFIED TOAST CONTROLLER
// =============================================================================

const UnifiedToastController = {
    container: null,
    activeToasts: new Map(),  // Map of jobId -> toast element
    pollingIntervals: new Map(),  // Map of type -> interval
    pollingEndpoints: new Map(),  // Map of type -> endpoint URL
    activeOperations: new Map(),  // Map of type -> boolean (is running)
    pollCallbacks: new Map(),     // Map of type -> callback fn (external consumers of poll data)
    _pollAbortControllers: new Map(),  // Map of type -> AbortController (cancel in-flight fetches)
    _initialized: false,          // Guard against duplicate init
    _resizeHandler: null,         // Stored for cleanup

    _visibilityHandler: null,     // Stored for cleanup
    _broadcastChannel: null,      // BroadcastChannel for cross-tab communication
    activePollIntervalMs: 2000,   // 2 seconds when operation is active
    callbackPollIntervalMs: 1500, // while a page's callback watches the job

    /**
     * Initialize the toast controller
     */
    init() {
        if (this._initialized) return;  // Prevent duplicate initialization
        this._initialized = true;
        this.createContainer();
        this.cleanupOldCompletionKeys();
        this.setupBroadcastChannel();
        // Pass 59.84: every job-status endpoint answers 401 without a session,
        // so polling from the login page only fills the console with errors.
        if (window.IS_LOGGED_IN === false) return;
        this.startPolling();
        this.restoreSavedState();
        this.setupVisibilityHandler();
    },
    
    /**
     * Clean up old completion tracking keys from localStorage.
     * Each key's value is the time it was written (ms); keep the last hour.
     * A value that is not a time (older pages wrote 'true') is dropped.
     */
    cleanupOldCompletionKeys() {
        const hourAgo = Date.now() - 3600 * 1000;
        const keysToRemove = [];
        for (let i = 0; i < localStorage.length; i++) {
            const key = localStorage.key(i);
            if (key && key.startsWith('toast_completion_')) {
                const written = parseInt(localStorage.getItem(key), 10);
                if (!(written >= hourAgo)) keysToRemove.push(key);
            }
        }
        keysToRemove.forEach(key => localStorage.removeItem(key));
    },

    /**
     * True the first time any tab sees this job's completion; records it so
     * other tabs and later page loads do not announce it again.
     */
    claimCompletion(type, data) {
        const key = `toast_completion_${type}_${data.job_id || data.start_time || Date.now()}`;
        if (localStorage.getItem(key)) return false;
        localStorage.setItem(key, String(Date.now()));
        return true;
    },

    // =========================================================================
    // BROADCAST CHANNEL — cross-tab job notifications
    // =========================================================================

    /**
     * Set up BroadcastChannel for cross-tab communication.
     * Messages: job-started, job-completed, job-cancelled
     */
    setupBroadcastChannel() {
        try {
            this._broadcastChannel = new BroadcastChannel('retrodb-jobs');
            this._broadcastChannel.onmessage = (event) => {
                this._handleBroadcast(event.data);
            };
        } catch (e) {
            // BroadcastChannel not supported — fall back to polling only
            console.debug('BroadcastChannel not available:', e.message);
        }
    },

    /**
     * Broadcast a job event to all other tabs.
     * @param {string} event - Event type: 'job-started', 'job-completed', 'job-cancelled'
     * @param {string} jobType - Operation type (e.g. 'bulk-scrape', 'ra-sync')
     * @param {Object} [data] - Optional status data to include
     */
    broadcast(event, jobType, data) {
        if (!this._broadcastChannel) return;
        try {
            this._broadcastChannel.postMessage({ event, jobType, data: data || {} });
        } catch (e) {
            // Channel may be closed; ignore
        }
    },

    /**
     * Handle an incoming broadcast from another tab.
     */
    _handleBroadcast(msg) {
        if (!msg || !msg.event || !msg.jobType) return;
        const { event, jobType, data } = msg;

        switch (event) {
            case 'job-started': {
                // Another tab started a job — create toast and begin active polling
                this.activeOperations.set(jobType, true);
                const config = this.getTypeConfig(jobType);
                if (config && data && !this.activeToasts.has(`active-${jobType}`)) {
                    this.showActiveToast(jobType, config, data);
                }
                this._startActivePolling(jobType);
                break;
            }
            case 'job-completed': {
                // Another tab's poll saw the job stop (it finished, or ended
                // without finishing) — poll once more to settle our toast
                this.activeOperations.set(jobType, false);
                const endpoint = this.pollingEndpoints.get(jobType);
                if (endpoint) {
                    // Do one final poll to get accurate completion data
                    this.pollStatus(jobType, endpoint);
                }
                break;
            }
            case 'job-cancelled': {
                this.activeOperations.set(jobType, false);
                this.hideActiveToast(jobType);
                this._stopTypePolling(jobType);
                break;
            }
        }
    },

    /**
     * Handle tab visibility changes - pause polling when hidden
     */
    setupVisibilityHandler() {
        if (this._visibilityHandlerSet) return;
        this._visibilityHandlerSet = true;
        this._visibilityHandler = () => {
            if (document.hidden) {
                // Tab is hidden - stop all polling to save resources
                this.stopAllPolling();
            } else {
                // Tab is visible again — burst poll to catch anything that
                // started/completed while hidden, then resume active-only polling
                this._burstPollAll();
                // Restart active polling for any operations still marked as active
                // (stopAllPolling cleared intervals but not activeOperations)
                for (const [type, isActive] of this.activeOperations) {
                    if (isActive && !this.pollingIntervals.has(type)) {
                        this._startActivePolling(type);
                    }
                }
            }
        };
        document.addEventListener('visibilitychange', this._visibilityHandler);
    },
    
    /**
     * Stop all polling intervals and abort in-flight requests
     */
    stopAllPolling() {
        for (const intervalId of this.pollingIntervals.values()) {
            clearInterval(intervalId);
        }
        this.pollingIntervals.clear();
        // Abort any in-flight fetch requests
        for (const ac of this._pollAbortControllers.values()) {
            ac.abort();
        }
        this._pollAbortControllers.clear();
    },
    
    /**
     * Create the unified toast container
     */
    createContainer() {
        // Check for and remove any duplicate containers
        const existingContainers = document.querySelectorAll('.unified-toast-container, #unifiedToastContainer');
        if (existingContainers.length > 1) {
            console.warn(`Found ${existingContainers.length} toast containers, cleaning up...`);
            // Keep only the first one
            for (let i = 1; i < existingContainers.length; i++) {
                existingContainers[i].remove();
            }
        }
        
        if (document.getElementById('unifiedToastContainer')) {
            this.container = document.getElementById('unifiedToastContainer');
            this.positionContainer();
            this.positionBackToTop();
            this.watchRoom();
            return;
        }
        
        this.container = document.createElement('div');
        this.container.id = 'unifiedToastContainer';
        this.container.className = 'unified-toast-container';
        document.body.appendChild(this.container);
        this.watchRoom();

        // Pass 45.4 — single delegated click handler routes the active toasts'
        // actions (navigate / pause / cancel) and the RA queue's cancel
        // button. A queued bulk-scrape card binds its own listeners
        // (data-open-queue-manager, data-cancel-queued). Replaces
        // the inline `onclick` UnifiedToastController.foo('${value}')
        // pattern that interpolated values directly into a JS-string-in-
        // HTML-attribute context (XSS sink: a malicious return_url could
        // break out of the quotes and execute arbitrary JS at parse time,
        // before the runtime _isSafeReturnUrl guard ever fired).
        this.container.addEventListener('click', (e) => {
            const target = e.target.closest('[data-toast-action]');
            if (!target) return;
            const action = target.dataset.toastAction;
            const type = target.dataset.toastType;
            if (action === 'navigate') {
                this.navigateTo(type, target.dataset.toastReturnUrl || '');
                return;
            }
            // All button actions stop propagation so the parent
            // toast-main navigate doesn't also fire.
            e.stopPropagation();
            if (action === 'pause') {
                this.togglePause(type);
            } else if (action === 'cancel') {
                this.cancel(type);
            } else if (action === 'cancel-ra-queued') {
                this.cancelRAQueued(Number(target.dataset.raQueueId));
            }
        });

        // The navigate area is a role="link": Enter opens it from the keyboard.
        this.container.addEventListener('keydown', (e) => {
            if (e.key !== 'Enter') return;
            const target = e.target.closest('[data-toast-action="navigate"]');
            if (!target || target !== e.target) return;
            e.preventDefault();
            this.navigateTo(target.dataset.toastType, target.dataset.toastReturnUrl || '');
        });

        // Position container dynamically - try multiple times to ensure layout is ready
        this.positionContainer();
        this.positionBackToTop();

        // Guard against duplicate window listeners (only add once)
        if (!this._containerListenersSet) {
            this._containerListenersSet = true;

            // Also position after window load (when all CSS is applied)
            window.addEventListener('load', () => {
                this.positionContainer();
                this.positionBackToTop();
            });

            // And after a short delay for good measure
            setTimeout(() => {
                this.positionContainer();
                this.positionBackToTop();
            }, 500);

            // Reposition on resize (debounced to avoid layout thrashing during drag)
            let resizeTimer;
            this._resizeHandler = () => {
                clearTimeout(resizeTimer);
                resizeTimer = setTimeout(() => {
                    this.positionContainer();
                    this.positionBackToTop();
                    // Crossing the phone width moves the notice without
                    // resizing it, which the size observer does not see.
                    this.reserveRoom();
                }, 150);
            };
            window.addEventListener('resize', this._resizeHandler, { passive: true });
        }
    },
    
    /**
     * The box the page's content occupies. An adaptive page (PASS-59-104)
     * spans the whole main area with .content-wrapper, so its content box is
     * the .page-box inside; any other page's is the wrapper itself.
     */
    _contentBox() {
        return document.querySelector('.content-wrapper.adaptive > .page-box')
            || document.querySelector('.content-wrapper');
    },

    /**
     * Position the toast container based on the content box's position.
     * Toast sits to the LEFT of content with a 10px gap between toast right edge and content left edge.
     * Dynamically adjusts toast width to fit the available space; with no room
     * it overlaps the content's left edge.
     */
    positionContainer() {
        // Wait for DOM if content wrapper isn't ready yet
        const contentWrapper = this._contentBox();
        if (!contentWrapper) {
            if (!this._positionRetryCount) this._positionRetryCount = 0;
            if (this._positionRetryCount < 10) {
                this._positionRetryCount++;
                setTimeout(() => this.positionContainer(), 100);
            }
            return;
        }
        
        if (!this.container) return;
        
        this._positionRetryCount = 0;
        
        const contentRect = contentWrapper.getBoundingClientRect();
        const gap = 10;
        const maxToastWidth = 360;
        const minToastWidth = 260;
        
        // Calculate sidebar right edge
        const sidebar = document.querySelector('.sidebar');
        const sidebarRight = sidebar ? sidebar.getBoundingClientRect().right : 260;
        const sidebarGap = 10;  // Minimum gap from sidebar
        const minLeft = sidebarRight + sidebarGap;
        
        // Available space between sidebar and content
        const availableSpace = contentRect.left - minLeft - gap;
        
        // Determine toast width - fit within available space, clamped to min/max
        let toastWidth = Math.min(maxToastWidth, Math.max(minToastWidth, availableSpace));
        
        // Calculate left position so right edge is {gap}px from content left edge
        let leftPos = contentRect.left - toastWidth - gap;
        
        // Ensure not behind sidebar
        if (leftPos < minLeft) {
            leftPos = minLeft;
            // Recalculate toast width to maintain gap from content
            const fitWidth = contentRect.left - leftPos - gap;
            toastWidth = Math.max(minToastWidth, Math.min(maxToastWidth, fitWidth));
        }
        
        // Apply positioning
        this.container.style.setProperty('left', leftPos + 'px', 'important');
        this.container.style.setProperty('width', toastWidth + 'px', 'important');
        
        // Update individual toast widths to match container
        this.container.querySelectorAll('.unified-toast').forEach(card => {
            card.style.width = toastWidth + 'px';
        });
        
        // Store current width for new toasts
        this._currentToastWidth = toastWidth;
    },
    
    /** Keep --toast-room right as notices come, go and change size. */
    watchRoom() {
        if (this._roomObserver || typeof ResizeObserver !== 'function') return;
        this._roomObserver = new ResizeObserver(() => this.reserveRoom());
        this._roomObserver.observe(this.container);
    },

    /**
     * Tell the page how much of the window's bottom the notices take, as
     * --toast-room, so it can be scrolled clear of them.
     */
    reserveRoom() {
        const box = this.container.getBoundingClientRect();
        const room = box.height ? Math.ceil(window.innerHeight - box.top) + 8 : 0;
        document.documentElement.style.setProperty('--toast-room', room + 'px');
    },

    /**
     * Position the Back to Top button 10px to the right of the content box's right edge.
     * Falls back to right: 20px, over the content, if it would go off-screen.
     */
    positionBackToTop() {
        const btn = document.getElementById('backToTopBtn');
        if (!btn) return;
        
        const contentWrapper = this._contentBox();
        if (!contentWrapper) return;
        
        const contentRect = contentWrapper.getBoundingClientRect();
        const gap = 10;
        const btnSize = 50;
        
        const leftPos = contentRect.right + gap;
        
        // Ensure button doesn't go off screen (10px safety margin)
        if (leftPos + btnSize > window.innerWidth - 10) {
            btn.style.left = 'auto';
            btn.style.right = '20px';
        } else {
            btn.style.right = 'auto';
            btn.style.left = leftPos + 'px';
        }
    },
    
    /**
     * Register endpoints and run a one-time burst poll to detect in-progress jobs.
     * No idle polling is started — only active jobs get polled.
     */
    startPolling() {
        for (const config of Object.values(ToastTypes)) {
            // An editor-only route would only log a 403 for a viewer (PASS-59-297).
            if (config.editorOnly && !window.IS_EDITOR) continue;
            this.pollingEndpoints.set(config.id, config.endpoint);
        }

        // Initialize all as inactive
        for (const type of this.pollingEndpoints.keys()) {
            this.activeOperations.set(type, false);
        }

        // One-time burst poll to detect any already-running jobs
        this._burstPollAll();
    },

    /**
     * Burst poll all endpoints once (no recurring interval).
     * If a job is found active, starts active polling for that type.
     */
    _burstPollAll() {
        for (const [type, endpoint] of this.pollingEndpoints) {
            this.pollStatus(type, endpoint);
        }
    },

    /**
     * Start active (2s) polling for a specific type.
     * @param {string} type - Operation type
     */
    _startActivePolling(type) {
        // A hidden tab waits: the visibility handler starts it when shown
        // (PASS-59-425).
        if (document.hidden) return;
        // Clear existing interval (idempotent)
        if (this.pollingIntervals.has(type)) {
            clearInterval(this.pollingIntervals.get(type));
        }
        const endpoint = this.pollingEndpoints.get(type);
        if (!endpoint) return;

        // A watching page keeps its faster rate (registerPollCallback).
        const ms = this.pollCallbacks.has(type)
            ? this.callbackPollIntervalMs : this.activePollIntervalMs;
        const intervalId = setInterval(() => {
            this.pollStatus(type, endpoint);
        }, ms);
        this.pollingIntervals.set(type, intervalId);
    },

    /**
     * Stop polling for a specific type.
     */
    _stopTypePolling(type) {
        const intervalId = this.pollingIntervals.get(type);
        if (intervalId) {
            clearInterval(intervalId);
            this.pollingIntervals.delete(type);
        }
    },

    /**
     * Mark a job active or not. Active starts its 2s polling; not active
     * stops its polling.
     */
    adjustPollingSpeed(type, isActive) {
        this.activeOperations.set(type, isActive);
        if (isActive) {
            this._startActivePolling(type);
        } else {
            this._stopTypePolling(type);
        }
    },

    /**
     * Immediately poll all types so toasts appear without waiting.
     * Polls twice (now + 2s) to handle the race where a just-started job
     * hasn't registered with its status endpoint yet on the first poll.
     */
    pollAllNow() {
        this._burstPollAll();
        // Second poll after a short delay to catch jobs that needed a moment to start
        setTimeout(() => {
            this._burstPollAll();
        }, 2000);
    },

    /**
     * Register a callback to receive poll data for a type.
     * This makes the toast controller the single poller — the callback
     * receives the same data the toast uses, so both stay perfectly in sync.
     * Also switches to a faster poll rate while a callback is registered.
     */
    registerPollCallback(type, callback) {
        this.pollCallbacks.set(type, callback);
        // Switch to faster polling for responsive modal updates
        const endpoint = this.pollingEndpoints.get(type);
        if (endpoint) {
            this._stopTypePolling(type);
            this.pollStatus(type, endpoint);
            this.pollingIntervals.set(type, setInterval(() => {
                this.pollStatus(type, endpoint);
            }, this.callbackPollIntervalMs));
        }
    },

    /**
     * Unregister a poll callback and revert to normal polling speed
     */
    unregisterPollCallback(type) {
        this.pollCallbacks.delete(type);
        // Revert: active jobs keep polling, inactive stop
        const isActive = this.activeOperations.get(type) || false;
        if (isActive) {
            this._startActivePolling(type);
        } else {
            this._stopTypePolling(type);
        }
    },

    /**
     * Say once that a service has stopped at its limit (PASS-59-215).
     */
    sayServiceStops(sentences) {
        this._saidServiceStops = this._saidServiceStops || new Set();
        for (const said of sentences || []) {
            if (this._saidServiceStops.has(said)) continue;
            this._saidServiceStops.add(said);
            showNotification(said, 'warning');
        }
    },

    /**
     * Poll status for a specific type
     */
    async pollStatus(type, endpoint) {
        // One request per type at a time. A tick that finds one in flight
        // lets it land (its reply is just as fresh): aborting it instead
        // meant a status reply slower than the poll interval never arrived
        // and the toast froze. Only a request stuck past 10 s is replaced.
        const prevAbort = this._pollAbortControllers.get(type);
        if (prevAbort) {
            if (Date.now() - prevAbort._startedAt < 10000) return;
            prevAbort.abort();
        }
        const ac = new AbortController();
        ac._startedAt = Date.now();
        this._pollAbortControllers.set(type, ac);
        try {
            let data;
            try {
                data = await API.get(endpoint, { signal: ac.signal });
            } finally {
                if (this._pollAbortControllers.get(type) === ac) {
                    this._pollAbortControllers.delete(type);
                }
            }

            // Different endpoints have different response formats
            // bulk-scrape-job/status returns { success: true, running: ..., ... }
            // achievements/sync-status returns { running: ..., ... } directly
            // Only skip if explicitly success: false
            if (data.success === false) return;

            // Read before updateToasts, which records the new state.
            const wasActive = this.activeOperations.get(type) || false;
            this.updateToasts(type, data);
            this.sayServiceStops(data.service_stops);

            // Manage polling lifecycle based on active state
            const isActive = data.running && !data.completed;
            const hasToast = this.activeToasts.has(`active-${type}`);

            if (isActive && (!wasActive || !this.pollingIntervals.has(type))) {
                // Job is active but polling isn't running (new discovery, or
                // interval lost to visibility change / stopAllPolling)
                this._startActivePolling(type);
            } else if (!isActive && wasActive && data.completed) {
                // Job completed normally — stop polling, broadcast
                this._stopTypePolling(type);
                this.broadcast('job-completed', type, data);
            } else if (!isActive && wasActive && !data.completed && hasToast) {
                // Job stopped without completing (server restart) but toast still visible.
                // Keep polling at a slower rate to detect auto-resume.
                this._stopTypePolling(type);
                const endpoint2 = this.pollingEndpoints.get(type);
                if (endpoint2) {
                    this.pollingIntervals.set(type, setInterval(() => {
                        this.pollStatus(type, endpoint2);
                    }, 5000));
                }
            } else if (!isActive && wasActive) {
                // Job stopped without completing and no toast shows: stop polling.
                // Other tabs still get 'job-completed', whose handler does one
                // last poll of this job.
                this._stopTypePolling(type);
                this.broadcast('job-completed', type, data);
            } else if (!isActive && !this.pollCallbacks.has(type) && !hasToast) {
                // Not active, no callback, no toast — ensure no interval is running
                this._stopTypePolling(type);
            }

            // Forward to registered callback (e.g. bulk scrape modal)
            const callback = this.pollCallbacks.get(type);
            if (callback) callback(data);

            // Every poll, for any page that follows a job whether or not its
            // modal is open (the library's live card refresh).
            document.dispatchEvent(new CustomEvent('retrodb:job-status', {detail: {type, data}}));

        } catch (e) {
            if (e.name === 'AbortError') return;  // Expected when aborting stale requests
            console.debug(`Toast poll error for ${type}:`, e.message || e);
        }
    },
    
    /**
     * Update toasts based on status data
     * Creates active toasts if an operation is running but no toast exists (self-healing).
     * Toast removal is handled by completion or explicit cancel.
     */
    updateToasts(type, data) {
        const typeConfig = this.getTypeConfig(type);
        if (!typeConfig) return;

        // Determine if operation is active
        const isActive = data.running && !data.completed;

        // Track active state (polling lifecycle managed by pollStatus)
        this.activeOperations.set(type, isActive);

        // If active toast exists, update it with new data
        const toastId = `active-${type}`;
        const existingToast = this.activeToasts.get(toastId);

        if (isActive && !existingToast) {
            // Self-healing: create toast if operation is running but no toast exists
            this.showActiveToast(type, typeConfig, data);
        } else if (existingToast && (isActive || data.completed)) {
            // Update the existing toast with fresh data (including final update on completion)
            this.updateActiveToastContent(existingToast, type, typeConfig, data);
        }

        // Handle completion - this is the ONLY place that removes active toasts
        if (data.completed && existingToast) {
            this.handleCompletion(type, data);
        }

        // If the job completed before a toast was ever shown (e.g. fast failure),
        // show a one-shot notification so the user gets feedback
        if (data.completed && !existingToast) {
            if (this.claimCompletion(type, data)) {
                if (data.error) {
                    showNotification(t('{job} failed: {error}', {job: typeConfig.name, error: data.error}), 'error');
                } else if (data.notice) {
                    showNotification(`${typeConfig.name}: ${data.notice}`, 'info');
                } else if (data.cancelled) {
                    showNotification(t('{job} cancelled', {job: typeConfig.name}), 'warning');
                } else {
                    const total = this.successCount(data) || data.processed || 0;
                    showNotification(t('{job} completed ({n} processed)', {job: typeConfig.name, n: total}), 'success');
                }
            }
        }
        
        // Handle queue (bulk scrape specific - server-side queue)
        if (type === 'bulk-scrape' && data.queue) {
            this.updateQueuedToasts(type, data.queue);
        }
        
        // RA jobs waiting on the server (PASS-59-268)
        if ((type === 'ra-sync' || type === 'ra-refresh') && Array.isArray(data.ra_queue)) {
            this.updateRAQueuedToasts(data.ra_queue);
        }
    },
    
    /**
     * Draw the RA jobs waiting on the server (PASS-59-268). Every ra-sync and
     * ra-refresh status reply carries `ra_queue`; the server starts each job
     * itself, so the page only shows the list, on any device.
     */
    updateRAQueuedToasts(queue) {
        if (!this.container) this.createContainer();
        const wanted = new Set();
        queue.forEach((item, index) => {
            const toastId = `queued-ra-${item.id}`;
            wanted.add(toastId);
            let toast = this.activeToasts.get(toastId);
            if (!toast) {
                toast = this.createRAQueuedToast(item);
                this.activeToasts.set(toastId, toast);
                this.container.appendChild(toast);
            }
            const posEl = toast.querySelector('.queue-position');
            if (posEl) posEl.textContent = `#${index + 1}`;
        });
        for (const [toastId, toast] of this.activeToasts) {
            if (toastId.startsWith('queued-ra-') && !wanted.has(toastId)) {
                toast.remove();
                this.activeToasts.delete(toastId);
            }
        }
        this._raQueueWaiting = queue.length > 0;
    },

    /**
     * A queued toast for one waiting RA job: {id, kind, system_name}.
     */
    createRAQueuedToast(item) {
        const config = item.kind === 'sync' ? ToastTypes.RA_SYNC : ToastTypes.RA_REFRESH;
        const toast = document.createElement('div');
        toast.className = `unified-toast queued-toast ra-${item.kind === 'sync' ? 'sync' : 'refresh'}-queued-toast`;
        toast.dataset.priority = '10';
        toast.style.order = 90;
        toast.style.setProperty('--toast-color', config.queuedColor);

        const title = item.kind === 'sync'
            ? `${getThemedIcon('ra-sync')} ${this.escapeHtml(t('Sync: {system}', {system: item.system_name}))}`
            : `${getThemedIcon('ra-refresh')} ${this.escapeHtml(t('Refresh: {system}', {system: item.system_name || t('All Systems')}))}`;

        toast.innerHTML = `
            <div class="toast-content">
                <div class="toast-main">
                    <div class="toast-icon">${getThemedIcon('queued')}</div>
                    <div class="toast-info">
                        <div class="toast-title">${title}</div>
                        <div class="toast-subtitle"><span class="queue-position"></span> ${this.escapeHtml(t('in queue'))}</div>
                    </div>
                </div>
                <div class="toast-controls">
                    <button class="toast-btn cancel" data-toast-action="cancel-ra-queued" data-ra-queue-id="${this.escapeHtml(String(item.id))}" title="${this.escapeHtml(t('Remove from queue'))}" aria-label="${this.escapeHtml(t('Remove from queue'))}">
                        ✕
                    </button>
                </div>
            </div>
        `;
        return toast;
    },

    /**
     * A page's RA request came back `queued`: the server holds it, so say so
     * in the server's words and poll to draw the waiting list.
     */
    raJobQueued(data) {
        showNotification(data.message || t('Added to queue - will start when current operation completes'), 'info');
        this.pollAllNow();
    },

    /**
     * Take a waiting RA job out of the server's queue.
     */
    async cancelRAQueued(queueId) {
        try {
            const result = await API.post(`/api/ra-queue/${queueId}/cancel`);
            if (result.success) {
                this.updateRAQueuedToasts(result.queue || []);
            } else {
                showNotification(result.error || t('Could not remove it from the queue'), 'error');
                this.pollAllNow();
            }
        } catch (e) {
            console.error('Could not cancel the queued RA job:', e);
            showNotification(t('Could not remove it from the queue'), 'error');
        }
    },

    /**
     * A page has just started a job: draw its card now with `initialData`,
     * poll fast, and tell the other tabs. The first poll then takes over.
     */
    startJobCard(type, initialData) {
        this.showActiveToast(type, this.getTypeConfig(type), initialData);
        this.adjustPollingSpeed(type, true);
        this.broadcast('job-started', type, initialData);
    },

    /**
     * Get type configuration
     */
    getTypeConfig(type) {
        return ToastTypeById[type] || null;
    },

    /**
     * Everything a job's card draws, worked out from its status. The card is
     * built from this when it is created and rewritten from it on each poll,
     * and the update is skipped when it has not changed since the last poll.
     */
    _cardView(config, data) {
        const stats = config.stats.map((stat) => ({
            ...stat,
            value: stat.name === 'success' ? this.successCount(data) : (data[stat.name] || 0),
        }));
        let currentItem = '';
        for (const field of config.subtitleFields) {
            currentItem = currentItem || data[field];
        }
        return {
            isPaused: !!data.paused,  // classList.toggle flips on undefined
            isComplete: !!data.completed,
            // A job that ended with an error text stopped or failed; it did not complete.
            failedText: data.completed && data.error ? String(data.error) : '',
            // currentItem below also carries a plain note from a run that finished
            // without failing (nothing to do): the card stays Complete.
            percent: data.percent || 0,
            total: data.total || 0,
            current: config.countsProcessing ? (data.processing || 1) : (data.current || 0),
            currentItem: (data.completed && (data.error || data.notice) ? String(data.error || data.notice) : currentItem) || t('Processing...'),
            systemName: config.systemName(data),
            extraLine: config.extraLine(data),
            stats,
        };
    },

    /**
     * Show or update an active toast
     */
    showActiveToast(type, config, data) {
        const toastId = `active-${type}`;
        let toast = this.activeToasts.get(toastId);
        
        if (!toast) {
            toast = this.createActiveToast(type, config, data);
            // CSS order is set in createActiveToast based on priority
            this.activeToasts.set(toastId, toast);
            this.container.appendChild(toast);
            // Position container only on first toast creation
            if (this.activeToasts.size === 1) {
                this.positionContainer();
            }
        }
        
        this.updateActiveToastContent(toast, type, config, data);
    },
    
    /**
     * Create an active toast element
     */
    createActiveToast(type, config, data) {
        const toast = document.createElement('div');
        toast.className = `unified-toast active-toast ${type}-toast`;
        toast.dataset.type = type;
        toast.dataset.priority = String(config.priority);
        // A higher priority number gets a lower CSS order, so it sits nearer
        // the bottom: priority 100 -> order 0, 101 -> -1, 102 -> -2.
        toast.style.order = 100 - config.priority;
        
        const borderColor = data.paused ? config.pausedColor : config.activeColor;
        toast.style.setProperty('--toast-color', borderColor);
        // A status looks the same in every theme, progress bar and all.
        toast.style.setProperty('--toast-fill-end', data.paused ? 'var(--toast-status-fill-end)' : '');
        
        toast.innerHTML = this.getActiveToastHTML(type, config, data);
        
        return toast;
    },
    
    /**
     * Get HTML for active toast
     */
    getActiveToastHTML(type, config, data) {
        const view = this._cardView(config, data);
        const { isPaused, percent, total, current, currentItem } = view;
        const fmt = (n) => this.fmtNum(n);
        const statsHTML = view.stats.length ? `
                <div class="toast-stats">
                    ${view.stats.map((stat) => `<span class="stat ${stat.css}">${stat.glyph || getThemedIcon(stat.icon)} <span class="stat-value" data-stat="${stat.name}">${fmt(stat.value)}</span>${stat.label ? ' ' + this.escapeHtml(stat.label()) : ''}</span>`).join('\n                    ')}
                </div>
            ` : '';

        const systemNameHTML = view.systemName
            ? `<div class="toast-system-name" data-system-name>${this.escapeHtml(view.systemName)}</div>`
            : '';

        const extraLineHTML = view.extraLine
            ? `<div class="toast-system-name" data-extra-line>${this.escapeHtml(view.extraLine)}</div>`
            : '';

        return `
            <div class="toast-content">
                <div class="toast-main" role="link" tabindex="0" data-toast-action="navigate" data-toast-type="${this.escapeHtml(type)}" data-toast-return-url="${this.escapeHtml(data.return_url || '')}">
                    <div class="toast-icon ${isPaused ? 'paused' : ''}">${isPaused ? getThemedIcon('paused') : getThemedIcon(type)}</div>
                    <div class="toast-info">
                        <div class="toast-title ${isPaused ? 'paused' : ''}">${this.escapeHtml(config.name)} ${isPaused ? t('(Paused)') : t('Running')}</div>
                        ${systemNameHTML}
                        <div class="toast-subtitle" data-subtitle>${this.escapeHtml(currentItem)}</div>
                        ${extraLineHTML}
                        <div class="toast-progress-bar">
                            <div class="toast-progress-fill" data-progress style="width: ${percent}%"></div>
                        </div>
                        <div class="toast-progress-text">
                            <span><span data-current>${fmt(current)}</span> / <span data-total>${fmt(total)}</span></span>
                            <span>(<span data-percent>${percent}</span>%)</span>
                        </div>
                        ${statsHTML}
                    </div>
                </div>
                <div class="toast-controls">
                    ${config.pause ? `
                    <button class="toast-btn pause" data-toast-action="pause" data-toast-type="${this.escapeHtml(type)}" title="${this.escapeHtml(isPaused ? t('Resume') : t('Pause'))}" aria-label="${this.escapeHtml(isPaused ? t('Resume') : t('Pause'))}">
                        <span data-pause-icon aria-hidden="true">${getThemedIcon(isPaused ? 'resume' : 'paused')}</span>
                    </button>
                    ` : ''}
                    <button class="toast-btn cancel" data-toast-action="cancel" data-toast-type="${this.escapeHtml(type)}" title="${this.escapeHtml(t('Cancel'))}" aria-label="${this.escapeHtml(t('Cancel'))}">
                        ✕
                    </button>
                </div>
            </div>
        `;
    },
    
    /**
     * Update active toast content
     */
    updateActiveToastContent(toast, type, config, data) {
        const view = this._cardView(config, data);
        const { isPaused, isComplete, percent, total, current, currentItem, failedText } = view;

        // Skip the rewrite when nothing the card draws has changed.
        const stateSignature = JSON.stringify([type, view.isPaused, view.isComplete, view.failedText, view.percent,
            view.total, view.current, view.currentItem, view.systemName, view.extraLine,
            view.stats.map((stat) => stat.value)]);
        if (toast.dataset.lastState === stateSignature) {
            return;
        }
        toast.dataset.lastState = stateSignature;

        // Update color
        const borderColor = failedText ? 'var(--toast-error)' : isComplete ? config.completedColor : (isPaused ? config.pausedColor : config.activeColor);
        toast.style.setProperty('--toast-color', borderColor);
        const isStatus = failedText || isComplete || isPaused;
        toast.style.setProperty('--toast-fill-end', isStatus ? 'var(--toast-status-fill-end)' : '');

        // Update icon (theme-aware)
        const icon = toast.querySelector('.toast-icon');
        if (icon) {
            icon.textContent = failedText ? getThemedIcon('error') : isComplete ? getThemedIcon('complete') : (isPaused ? getThemedIcon('paused') : getThemedIcon(type));
            icon.classList.toggle('paused', isPaused);
        }

        // Update title
        const title = toast.querySelector('.toast-title');
        if (title) {
            const statusText = failedText ? t('Stopped') : isComplete ? t('Complete') : (isPaused ? t('(Paused)') : t('Running'));
            title.textContent = `${config.name} ${statusText}`;
            title.classList.toggle('paused', isPaused);
        }
        
        // Update system name
        let systemNameEl = toast.querySelector('[data-system-name]');
        const systemNameValue = view.systemName;
        if (systemNameValue) {
            if (systemNameEl) {
                systemNameEl.textContent = systemNameValue;
            } else {
                // Create element if it wasn't in the initial HTML
                const titleEl = toast.querySelector('.toast-title');
                if (titleEl) {
                    const nameDiv = document.createElement('div');
                    nameDiv.className = 'toast-system-name';
                    nameDiv.setAttribute('data-system-name', '');
                    nameDiv.textContent = systemNameValue;
                    titleEl.insertAdjacentElement('afterend', nameDiv);
                }
            }
        }

        // Update subtitle
        const subtitle = toast.querySelector('[data-subtitle]');
        if (subtitle) subtitle.textContent = currentItem;

        // Update the line under the subtitle
        const extraLine = view.extraLine;
        let extraEl = toast.querySelector('[data-extra-line]');
        if (extraLine) {
            if (extraEl) {
                extraEl.textContent = extraLine;
            } else if (subtitle) {
                const extraDiv = document.createElement('div');
                extraDiv.className = 'toast-system-name';
                extraDiv.setAttribute('data-extra-line', '');
                extraDiv.textContent = extraLine;
                subtitle.insertAdjacentElement('afterend', extraDiv);
            }
        } else if (extraEl) {
            extraEl.remove();
        }

        // Update progress
        const progressFill = toast.querySelector('[data-progress]');
        if (progressFill) progressFill.style.width = `${percent}%`;
        
        const currentEl = toast.querySelector('[data-current]');
        if (currentEl) currentEl.textContent = this.fmtNum(current);

        const totalEl = toast.querySelector('[data-total]');
        if (totalEl) totalEl.textContent = this.fmtNum(total);

        const percentEl = toast.querySelector('[data-percent]');
        if (percentEl) percentEl.textContent = percent;

        // Update stats
        for (const stat of view.stats) {
            const statEl = toast.querySelector(`[data-stat="${stat.name}"]`);
            if (statEl) statEl.textContent = this.fmtNum(stat.value);
        }

        // Update pause button
        const pauseIcon = toast.querySelector('[data-pause-icon]');
        if (pauseIcon) pauseIcon.textContent = getThemedIcon(isPaused ? 'resume' : 'paused');

        const pauseBtn = toast.querySelector('.toast-btn.pause');
        if (pauseBtn) {
            pauseBtn.title = isPaused ? t('Resume') : t('Pause');
            pauseBtn.setAttribute('aria-label', pauseBtn.title);
            pauseBtn.classList.toggle('is-paused', isPaused);
        }

        // Pass 52.2 — speak progress to screen readers. Everything above updates
        // the toast DOM silently; announce throttled running-milestones and a
        // forced completion line through the visually-hidden live region. Pause
        // is user-initiated (they clicked the button) so it's left to the visual
        // toast. This block only runs when the state signature changed (the
        // early return at the top of this method), so it never fires on an idle
        // poll — the announce() throttle then thins rapid ticks to milestones.
        if (failedText) {
            Notifications.announce(`${config.name} ${t('Stopped')}: ${failedText}`, { force: true });
        } else if (isComplete) {
            Notifications.announce(`${config.name} ${t('Complete')}`, { force: true });
        } else if (!isPaused && total > 0) {
            Notifications.announce(t('{job}: {current} of {total} ({percent}%)', {
                job: config.name,
                current: this.fmtNum(current),
                total: this.fmtNum(total),
                percent: percent,
            }));
        }
    },

    /**
     * Hide active toast
     */
    hideActiveToast(type) {
        const toastId = `active-${type}`;
        const toast = this.activeToasts.get(toastId);
        if (toast) {
            toast.remove();
            this.activeToasts.delete(toastId);
        }
    },
    
    /**
     * Handle completion - removes toast and processes queue
     * This is the ONLY place that removes active toasts (besides cancel)
     */
    handleCompletion(type, data) {
        // Every tab hides its own toast; only the first tab to see the
        // completion records it (the hide is per tab, so never skip it).
        this._hidingCompletion = this._hidingCompletion || new Set();
        if (this._hidingCompletion.has(type)) return;
        this._hidingCompletion.add(type);
        this.claimCompletion(type, data);

        console.debug(`Handling completion for ${type}`, data.job_id);
        
        // Hide the toast after a brief delay to show completion state; a
        // stop or failure stays long enough to read its reason.
        setTimeout(() => {
            this._hidingCompletion.delete(type);
            this.hideActiveToast(type);
            // A run's failed and skipped games get a card of their own (PASS-59-338).
            if (type === 'bulk-scrape' && window.BulkScrapeOutcomes) BulkScrapeOutcomes.refresh();
            
            // The server starts the next waiting RA job by itself (PASS-59-268);
            // poll so its toast appears, whichever kind it is.
            if ((type === 'ra-sync' || type === 'ra-refresh') && this._raQueueWaiting) {
                setTimeout(() => this.pollAllNow(), 1000);
            }
        }, data.error ? 10000 : 2000);
    },
    
    /**
     * Update queued toasts
     */
    updateQueuedToasts(type, queue) {
        // Skip if queue hasn't changed
        const queueSignature = JSON.stringify(queue.map(j => j.job_id));
        const signatureKey = `_lastQueueSig_${type}`;
        if (this[signatureKey] === queueSignature) {
            return;  // No changes, skip all DOM operations
        }
        this[signatureKey] = queueSignature;
        
        // Remove toasts for jobs no longer in queue
        const queueJobIds = new Set(queue.map(j => j.job_id));
        
        this.activeToasts.forEach((toast, toastId) => {
            if (toastId.startsWith(`queued-${type}-`)) {
                const jobId = toastId.replace(`queued-${type}-`, '');
                if (!queueJobIds.has(jobId)) {
                    toast.remove();
                    this.activeToasts.delete(toastId);
                }
            }
        });
        
        // Add/update queued toasts
        queue.forEach((job, index) => {
            const toastId = `queued-${type}-${job.job_id}`;
            let toast = this.activeToasts.get(toastId);
            
            if (!toast) {
                toast = this.createQueuedToast(type, job, index + 1);
                // Order is set in createQueuedToast
                this.activeToasts.set(toastId, toast);
                this.container.appendChild(toast);
            } else {
                // Only update position number, not recreate
                const posEl = toast.querySelector('.queue-position');
                if (posEl && posEl.textContent !== `#${index + 1}`) {
                    posEl.textContent = `#${index + 1}`;
                }
            }
            // Queued toasts sit above the running one, in queue order.
            toast.style.order = 90 + index;
        });
    },
    
    /**
     * Create a queued toast
     */
    createQueuedToast(type, job, position) {
        const config = this.getTypeConfig(type);
        const toast = document.createElement('div');
        toast.className = `unified-toast queued-toast ${type}-queued-toast`;
        toast.dataset.type = type;
        toast.dataset.jobId = job.job_id;
        toast.dataset.priority = '10';  // Queued toasts above active (lower priority = higher in stack)
        // Set CSS order at creation time (queued = order 90)
        toast.style.order = 90;
        toast.style.setProperty('--toast-color', config.queuedColor);

        // Pass 40.12 — escape every user-controlled value before
        // interpolating into innerHTML.  job.system_name was previously
        // rendered raw — a system named `<img src=x onerror=alert(1)>`
        // fired in admin context (CWE-79).  type / job.job_id flowed
        // through an inline `onclick` JS-string-in-HTML-attribute
        // double-decode context which can't be sanitized inline; we
        // replace the onclick with an addEventListener wired off
        // data-* attributes.
        const subtitleText = job.system_name || t('Multi-System');
        toast.innerHTML = `
            <div class="toast-content queued">
                <div class="toast-main">
                    <div class="toast-icon">${getThemedIcon('queued')}</div>
                    <div class="toast-info">
                        <div class="toast-title">${this.escapeHtml(config.name)} <span class="queue-position">#${position}</span></div>
                        <div class="toast-subtitle">${this.escapeHtml(subtitleText)}</div>
                        <div class="toast-meta">${this.escapeHtml(t('{n} games', {n: this.fmtNum(job.total)}))} · ${this.escapeHtml(t('in queue'))}</div>
                    </div>
                </div>
                <div class="toast-controls">
                    <button type="button" class="toast-btn" data-open-queue-manager title="${this.escapeHtml(t('Reorder queue'))}" aria-label="${this.escapeHtml(t('Reorder queue'))}">
                        ⇅
                    </button>
                    <button type="button" class="toast-btn cancel" data-cancel-queued aria-label="${this.escapeHtml(t('Remove from queue'))}" title="${this.escapeHtml(t('Remove from queue'))}">
                        ✕
                    </button>
                </div>
            </div>
        `;

        const reorderBtn = toast.querySelector('[data-open-queue-manager]');
        if (reorderBtn && typeof window.openQueueManager === 'function') {
            reorderBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                window.openQueueManager();
            });
        } else if (reorderBtn) {
            reorderBtn.remove();
        }

        const cancelBtn = toast.querySelector('[data-cancel-queued]');
        if (cancelBtn) {
            cancelBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                UnifiedToastController.cancelQueued(type, job.job_id);
            });
        }

        return toast;
    },
    
    /**
     * Toggle pause for an operation
     */
    async togglePause(type) {
        try {
            const config = this.getTypeConfig(type);
            if (!config || !config.pause) return;
            const status = await API.get(config.endpoint);
            await API.post(status.paused ? config.pause.resume : config.pause.pause);
        } catch (e) {
            console.error(`Error toggling pause for ${type}:`, e);
            showNotification(e.message || t('Could not pause or resume it'), 'error');
        }
    },
    
    /**
     * Cancel an operation
     */
    cancel(type) {
        const config = this.getTypeConfig(type);
        if (typeof showConfirm === 'function') {
            showConfirm(t('⚠️ Cancel {job}', {job: config.name}), t('Are you sure you want to cancel?'), async () => {
                await this.performCancel(type);
            });
        } else {
            this.performCancel(type);
        }
    },
    
    /**
     * Perform cancellation
     */
    async performCancel(type) {
        try {
            const config = this.getTypeConfig(type);
            if (config) {
                await API.post(config.cancelUrl);
                this._clearCancelled(type);
            }
        } catch (e) {
            // PASS-59-264: 409 means nothing is running (the job already
            // ended), so the toast is stale and goes; 403 is another user's
            // job, which stays and says why.
            if (e.status === 409) {
                this._clearCancelled(type);
            } else if (e.status === 403) {
                showNotification(e.message, 'error');
            } else {
                console.error(`Error cancelling ${type}:`, e);
                showNotification(e.message || t('Could not cancel it'), 'error');
            }
        }
    },

    _clearCancelled(type) {
        this.hideActiveToast(type);
        this._stopTypePolling(type);
        this.activeOperations.set(type, false);
        this.broadcast('job-cancelled', type);
    },
    
    /**
     * Cancel a queued job
     */
    async cancelQueued(type, jobId) {
        try {
            if (type === 'bulk-scrape') {
                try {
                    await API.post(`/api/bulk-scrape-job/cancel-queued/${jobId}`);
                } catch (e) {
                    // PASS-59-264: 409 means the job is no longer queued,
                    // so its toast is stale and still goes.
                    if (e.status !== 409) throw e;
                }

                const toastId = `queued-${type}-${jobId}`;
                const toast = this.activeToasts.get(toastId);
                if (toast) {
                    toast.remove();
                    this.activeToasts.delete(toastId);
                }
            }
        } catch (e) {
            console.error(`Error cancelling queued job ${jobId}:`, e);
            showNotification(e.message || t('Could not remove it from the queue'), 'error');
        }
    },
    
    /**
     * Navigate to the appropriate page.
     *
     * Pass 41.12.B — open-redirect guard. The `returnUrl` argument flows
     * from `localStorage.getItem('bulkScrapeReturnUrl')` and similar
     * sources. localStorage is writable from any same-origin script, so
     * an XSS payload (or a stale value left by a malicious extension)
     * could land an attacker-controlled absolute URL here. Without
     * validation, `window.location.href = 'https://evil.example/...'`
     * would fire on the user's next toast click. Accept only:
     *   (a) same-origin paths starting with `/` (e.g. `/all-games`)
     *   (b) absolute URLs whose parsed origin matches the current page
     */
    navigateTo(type, returnUrl) {
        if (type === 'bulk-scrape') {
            localStorage.setItem('showBulkScrapeModal', 'true');
        }

        if (returnUrl && window.location.pathname !== returnUrl) {
            if (UnifiedToastController._isSafeReturnUrl(returnUrl)) {
                window.location.href = returnUrl;
            } else {
                console.warn('navigateTo: rejecting unsafe returnUrl', returnUrl);
            }
        } else if (type === 'ra-sync' || type === 'ra-refresh') {
            window.location.href = '/achievements';
        } else if (type === 'psn-refresh') {
            window.location.href = '/psn-trophies';
        } else if (type === 'hltb-bulk' || type === 'alt-titles-backfill') {
            window.location.href = '/tools/';
        }
    },

    /**
     * Pass 41.12.B — Validate that a navigation target is same-origin.
     */
    _isSafeReturnUrl(url) {
        if (typeof url !== 'string' || !url) return false;
        // Always parse: a browser reads `/\evil.example` or `/<tab>/evil.example`
        // as `//evil.example`, so "starts with one slash" is no test (PASS-59-276).
        try {
            const parsed = new URL(url, window.location.origin);
            return parsed.origin === window.location.origin &&
                   (parsed.protocol === 'http:' || parsed.protocol === 'https:');
        } catch (e) {
            return false;
        }
    },
    
    /**
     * Remove the browser-storage keys older versions left behind. Nothing is
     * restored: a job's state comes from its status endpoint.
     */
    restoreSavedState() {
        // Clean up legacy localStorage key (replaced by BroadcastChannel)
        localStorage.removeItem('bulkScrapeJustStarted');
        localStorage.removeItem('bulkScrapeToastState');

        // The RA queue lives on the server now (PASS-59-268); drop the old
        // browser copies so nothing re-sends them.
        localStorage.removeItem('raOperationsQueue');
        localStorage.removeItem('raSyncQueue');
    },
    
    
    
    /**
     * Format a number with thin-space thousands separators (delegates to global formatNumber)
     */
    fmtNum(n) {
        return typeof formatNumber === 'function' ? formatNumber(n || 0) : String(n || 0);
    },

    /**
     * A job's success count. Bulk scrape reports it as `success_count`, because
     * its status shares the response envelope's `success` flag (Pass 59.75);
     * the other jobs still report it as a numeric `success`.
     */
    successCount(data) {
        if (typeof data.success_count === 'number') return data.success_count;
        return typeof data.success === 'number' ? data.success : 0;
    },

    /**
     * Escape HTML
     */
    escapeHtml(text) {
        return window.escapeHtml ? window.escapeHtml(text) : (text || '');
    },
    
    /**
     * Cleanup - call on page unload
     */
    cleanup() {
        // Stop all polling intervals
        this.pollingIntervals.forEach(interval => clearInterval(interval));
        this.pollingIntervals.clear();
        // Abort in-flight fetch requests
        this._pollAbortControllers.forEach(ac => ac.abort());
        this._pollAbortControllers.clear();
        // Close BroadcastChannel
        if (this._broadcastChannel) {
            this._broadcastChannel.close();
            this._broadcastChannel = null;
        }
        // Remove window/document event listeners
        if (this._resizeHandler) {
            window.removeEventListener('resize', this._resizeHandler);
            this._resizeHandler = null;
        }
        if (this._visibilityHandler) {
            document.removeEventListener('visibilitychange', this._visibilityHandler);
            this._visibilityHandler = null;
        }
        // Clear all toast references
        this.activeToasts.clear();
        // Clear callback references
        this.pollCallbacks.clear();
        this.activeOperations.clear();
        // Lets init() run again if anything calls it after cleanup
        this._initialized = false;
        this._containerListenersSet = false;
        this._visibilityHandlerSet = false;
    }
};

// =============================================================================
// COMPATIBILITY WRAPPERS
// =============================================================================

// Bulk scrape compatibility
function goToBulkScrape() {
    UnifiedToastController.navigateTo('bulk-scrape', localStorage.getItem('bulkScrapeReturnUrl') || '/all-games');
}

function toggleToastPause() {
    UnifiedToastController.togglePause('bulk-scrape');
}

function cancelFromToast() {
    UnifiedToastController.cancel('bulk-scrape');
}

// RA sync compatibility
function cancelRASync() {
    UnifiedToastController.cancel('ra-sync');
}

// =============================================================================
// INITIALIZATION
// =============================================================================

document.addEventListener('DOMContentLoaded', () => {
    UnifiedToastController.init();
});

// Cleanup on page unload, only when the page is discarded: one kept for Back resumes as it was (PASS-59-422).
window.addEventListener('pagehide', (e) => {
    if (!e.persisted) UnifiedToastController.cleanup();
});

// Register with RetroDB namespace
RetroDB.UnifiedToastController = UnifiedToastController;
RetroDB.ToastController = UnifiedToastController;
RetroDB.ToastTypes = ToastTypes;
RetroDB.ThemeIcons = ThemeIcons;
RetroDB.getThemedIcon = getThemedIcon;

// Export (backward compatibility)
window.UnifiedToastController = UnifiedToastController;
window.ToastController = UnifiedToastController;
window.ToastTypes = ToastTypes;
window.ThemeIcons = ThemeIcons;
window.getThemedIcon = getThemedIcon;
