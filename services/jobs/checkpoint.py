"""Saved progress for the per-game sync jobs (Steam, Xbox, PSN, RA Sync, RA
Refresh): when to save it, and how a resumed run reads its games back."""

import time


def sync_checkpoint(job, i, total, last_saved):
    """(progress, time saved) before item `i` runs: progress is due every 10
    items or 30 seconds, never at item 0. When none is due, (None, last_saved).

    'current' is `i`, the finished count: item `i` has not run yet, and resume
    slices ids[current:].
    """
    now = time.time()
    if not ((i % 10 == 0 or now - last_saved >= 30) and i > 0):
        return None, last_saved
    with job._lock:
        progress = {
            'current': i, 'total': total,
            'success': job.success_count, 'failed': job.failed_count,
            'skipped': job.skipped_count,
            'current_item': job.current_game_title,
        }
    return progress, now


def resume_rows(conn, query, game_ids):
    """The game rows for a resumed run's `game_ids`, in that order: None for a
    None placeholder (already processed) or a game `query` no longer returns.

    `query` selects the column `id` and filters on `IN ({ids})`.
    """
    real_ids = [gid for gid in game_ids if gid is not None]
    rows = {}
    # In batches: SQLite limits the placeholders in one statement.
    for start in range(0, len(real_ids), 500):
        batch = real_ids[start:start + 500]
        sql = query.replace('{ids}', ','.join('?' * len(batch)))
        rows.update((row['id'], dict(row)) for row in conn.execute(sql, batch))
    return [None if gid is None else rows.get(gid) for gid in game_ids]
