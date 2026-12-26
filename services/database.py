# =============================================================================
# RETRODB - Database Service
# =============================================================================
# Provides database connection management and query helpers.
# All database operations should use these functions for consistency.
# =============================================================================

import logging
import os
import re
import sqlite3
import time

import config
from flask import g, has_app_context

# One copy of the fsync helper (PASS-49-7); the old private name stays.
from services.atomic_io import fsync_path as _fsync_path

logger = logging.getLogger(__name__)

_WHITESPACE_RE = re.compile(r'\s+')


def _log_if_slow(sql, args, start):
    """Log a WARNING if (now - start) exceeds config.SLOW_QUERY_MS.

    Args:
        sql: The SQL string that was executed.
        args: The parameter sequence (used only for arg-count logging —
            values themselves stay out of the log to avoid PII leaks).
        start: perf_counter() timestamp captured before execute.
    """
    threshold = getattr(config, 'SLOW_QUERY_MS', 0) or 0
    if threshold <= 0:
        return
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    if elapsed_ms < threshold:
        return
    compact_sql = _WHITESPACE_RE.sub(' ', sql).strip()
    if len(compact_sql) > 500:
        compact_sql = compact_sql[:497] + '...'
    try:
        arg_count = len(args) if args is not None else 0
    except TypeError:
        arg_count = -1
    logger.warning(
        "slow_query elapsed_ms=%.1f args=%d sql=%s",
        elapsed_ms, arg_count, compact_sql,
    )


def safe_column(name, allowed):
    """
    Validate a column/order-by/field name against an allowlist before
    interpolating into an SQL string.

    Use this any time a request-derived value needs to end up inside a raw
    SQL fragment — column lists, ORDER BY, dynamic WHERE field references.
    Prevents both injection and typo-induced silent mismatches.

    Args:
        name: The untrusted string (e.g. request.args.get('sort')).
        allowed: An iterable of permitted values.

    Returns:
        The validated string, guaranteed to be equal to one of `allowed`.

    Raises:
        ValueError: If `name` is not in `allowed`.

    Example:
        column = safe_column(request.args.get('sort'), {'title', 'year', 'rating'})
        sql = f"SELECT * FROM games ORDER BY {column}"
    """
    # PASS-59-63 — a str allowlist would turn `in` into substring matching.
    if isinstance(allowed, str) or name not in allowed:
        raise ValueError(f"Invalid column name: {name!r}")
    return name


def configure_connection(conn, busy_timeout_ms, wal=False, cache_kb=None):
    """Set the connection settings every RetroDB connection shares.

    get_db(), scraper.base_scraper.get_scraper_conn() and
    services.jobs.base._get_conn() all call this, so a connection fix is made
    once. `busy_timeout_ms` is how long a locked database is waited for;
    `wal` sets journal_mode=WAL, which is a file-level setting that
    init_database() applies once (background connections repeat it);
    `cache_kb` sets the page cache, SQLite's own default when None.

    journal_size_limit is NOT file-level despite sitting next to journal_mode
    in the docs: it is connection-scoped, and a fresh connection gets -1 (no
    limit) regardless of what init set. Without it a connection runs with an
    unbounded WAL that keeps its high-water mark after any large write.
    Pinned by test_35_4_get_db_bounds_wal_size.
    """
    if wal:
        conn.execute("PRAGMA journal_mode = WAL")
    conn.execute(f"PRAGMA busy_timeout = {int(busy_timeout_ms)}")
    conn.execute("PRAGMA synchronous = NORMAL")
    if cache_kb is not None:
        conn.execute(f"PRAGMA cache_size = -{int(cache_kb)}")
    conn.execute("PRAGMA foreign_keys = ON")  # PASS-59-63
    conn.execute("PRAGMA temp_store = MEMORY")
    conn.execute("PRAGMA mmap_size = 268435456")
    conn.execute("PRAGMA journal_size_limit = 67108864")


def get_db():
    """
    Get a database connection.
    
    Returns a sqlite3 connection with Row factory enabled for dict-like access.
    The caller is responsible for closing the connection.

    Two more connection openers set up the same way: services/jobs/base.py
    _get_conn() (background jobs) and scraper/base_scraper.py
    get_scraper_conn() (scrapers). All three share configure_connection();
    they differ in busy timeout, WAL and cache size, and
    the jobs one also runs PRAGMA optimize=0x10002. A change to how a
    connection is opened goes in all three.

    Returns:
        sqlite3.Connection: Database connection object
    """
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    # Pass 35.4 — journal_mode=WAL is a DB-file-level setting (stored in the
    # SQLite header). It's applied once at init by init_database();
    # re-issuing it per connection wastes a parse round-trip.
    configure_connection(conn, busy_timeout_ms=5000, cache_kb=64000)
    return conn


def get_request_db():
    """
    Get a request-scoped database connection.

    Within a Flask request context, reuses the same connection (stored on flask.g)
    so that multiple queries in one request share a single connection + PRAGMAs.
    Outside a request context (e.g. background jobs), falls back to get_db().

    The connection is automatically closed by the teardown_appcontext handler
    registered in app.py.

    Returns:
        sqlite3.Connection: Database connection object
    """
    if not has_app_context():
        return get_db()
    if 'db' not in g:
        g.db = get_db()
    return g.db


def _rollback_quietly(conn):
    """Roll back `conn`, ignoring a failure of the rollback itself so it can't
    mask the exception the caller is about to re-raise (callers catch e.g.
    sqlite3.IntegrityError on the bare `raise`)."""
    try:
        conn.rollback()
    except Exception:
        pass


def _borrow_db():
    """(connection, owned) for one helper call. Outside an app context
    get_request_db() hands out a fresh connection nobody else holds; the
    helper must close it (`owned`), or every background-job query leaves an
    unclosed connection for the garbage collector (a ResourceWarning on
    Python 3.13+)."""
    if has_app_context():
        return get_request_db(), False
    return get_db(), True


def query(sql, args=(), one=False):
    """
    Execute a SELECT query and return results as dictionaries.
    
    This is the primary way to read data from the database. Results are
    automatically converted to dicts so .get() method works properly.
    
    Args:
        sql: SQL query string with ? placeholders
        args: Tuple of arguments to substitute into query
        one: If True, return only the first result (or None)
    
    Returns:
        If one=False: List of dicts representing rows
        If one=True: Single dict or None if no results
    
    Examples:
        # Get all games
        games = query("SELECT * FROM games")
        
        # Get single game by ID
        game = query("SELECT * FROM games WHERE id = ?", (game_id,), one=True)
        
        # Get games with parameters
        games = query("SELECT * FROM games WHERE system_id = ? AND title LIKE ?", 
                     (system_id, f"%{search}%"))
    """
    conn, owned = _borrow_db()
    try:
        _t0 = time.perf_counter()
        rows = conn.execute(sql, args).fetchall()
        _log_if_slow(sql, args, _t0)
    finally:
        if owned:
            conn.close()

    # Convert sqlite3.Row objects to dicts so .get() works
    if one:
        return dict(rows[0]) if rows else None
    return [dict(row) for row in rows]


def execute(sql, args=()):
    """
    Execute a SQL statement (INSERT, UPDATE, DELETE).
    
    This handles connection management and commits automatically.
    
    Args:
        sql: SQL statement string with ? placeholders
        args: Tuple of arguments to substitute into statement
    
    Returns:
        int: The lastrowid from the cursor (useful for INSERT statements)
    
    Examples:
        # Insert a new game
        game_id = execute(
            "INSERT INTO games (title, system_id) VALUES (?, ?)",
            (title, system_id)
        )
        
        # Update a game
        execute(
            "UPDATE games SET title = ? WHERE id = ?",
            (new_title, game_id)
        )
        
        # Delete a game
        execute("DELETE FROM games WHERE id = ?", (game_id,))
    """
    conn, owned = _borrow_db()
    _t0 = time.perf_counter()
    try:
        cur = conn.execute(sql, args)
        conn.commit()
    except Exception:
        # The connection is request-scoped (shared on flask.g) and reused for
        # every query in the request. Roll back the failed statement's implicit
        # transaction so a later same-request execute() can't commit half-open
        # state left behind by this failure.
        _rollback_quietly(conn)
        raise
    finally:
        if owned:
            conn.close()
    _log_if_slow(sql, args, _t0)
    return cur.lastrowid


def execute_many(sql, args_list):
    """
    Execute a SQL statement multiple times with different arguments.
    
    More efficient than calling execute() in a loop when inserting
    or updating many rows.
    
    Args:
        sql: SQL statement string with ? placeholders
        args_list: List of tuples, each containing arguments for one execution
    
    Returns:
        int: Number of rows affected
    
    Example:
        # Insert multiple games
        games_data = [
            ('Game 1', 1),
            ('Game 2', 1),
            ('Game 3', 2),
        ]
        count = execute_many(
            "INSERT INTO games (title, system_id) VALUES (?, ?)",
            games_data
        )
    """
    conn, owned = _borrow_db()
    _t0 = time.perf_counter()
    try:
        cur = conn.executemany(sql, args_list)
        conn.commit()
    except Exception:
        # See execute(): roll back so a failed batch can't leave the shared
        # request connection in a half-open transaction.
        _rollback_quietly(conn)
        raise
    finally:
        if owned:
            conn.close()
    _log_if_slow(sql, args_list, _t0)
    return cur.rowcount


def execute_script(sql_script):
    """
    Execute multiple SQL statements from a script.

    Useful for running migrations or initialization scripts.

    NOT ATOMIC: SQLite's ``executescript`` COMMITs any pending transaction
    before it runs and auto-commits as it goes, so a failure midway leaves the
    already-executed statements committed — the except-branch rollback below
    cannot undo them. Make each script idempotent (``IF NOT EXISTS`` etc.) and
    don't rely on all-or-nothing semantics (Pass 48.5).

    Args:
        sql_script: String containing multiple SQL statements separated by semicolons
    
    Example:
        execute_script('''
            CREATE TABLE IF NOT EXISTS new_table (id INTEGER PRIMARY KEY);
            CREATE INDEX IF NOT EXISTS idx_new ON new_table(id);
        ''')
    """
    conn, owned = _borrow_db()
    try:
        conn.executescript(sql_script)
        conn.commit()
    except Exception:
        # executescript implicitly commits pending work first, then runs the
        # statements; on a mid-script failure roll back so the shared request
        # connection isn't left in a half-open transaction (matches execute()).
        # Note: this can't undo statements executescript already auto-committed
        # before the failure — see roadmap Pass 48.5.
        _rollback_quietly(conn)
        raise
    finally:
        if owned:
            conn.close()


def backups_dir():
    """The folder holding database backups, next to the database file."""
    return os.path.join(os.path.dirname(config.DB_PATH), 'backups')


_STALE_PARTIAL_SECONDS = 3600


def _remove_stale_partials(directory):
    """Delete the `.partial` copies a killed process or a power cut left: each
    is a full database, and nothing else lists or prunes them. A newer one may
    be another backup still being written."""
    cutoff = time.time() - _STALE_PARTIAL_SECONDS
    try:
        names = os.listdir(directory)
    except OSError:
        return
    for name in names:
        if not (name.startswith('.') and name.endswith('.partial')):
            continue
        path = os.path.join(directory, name)
        try:
            if os.path.getmtime(path) < cutoff:
                os.remove(path)
        except OSError as e:
            logger.warning(f"Could not remove the unfinished backup {path}: {e}")


def backup_database(src_path, dst_path):
    """
    Create a consistent snapshot of a SQLite database using the online
    backup API. Coordinates with WAL mode and concurrent writers, unlike
    `shutil.copy2` which can produce a torn file. Verifies the result with
    `PRAGMA integrity_check`, so callers never receive a corrupt backup.

    updater_apply.backup_database() holds a second copy of this snapshot
    sequence: that file must stay standard-library only (see
    .claude/rules/updater.md), so it cannot import this one. A hardening
    change here goes there too.

    The snapshot is written to a hidden `.partial` file beside `dst_path`,
    created owner-only (0o600) before a byte is written, and renamed into
    place only once it passes the check (PASS-59-240). The backup holds
    password hashes, sessions and tokens, so it is never readable by other
    accounts, and a failed backup leaves any earlier file at `dst_path` as it
    was.

    Args:
        src_path: Path to the live SQLite database file.
        dst_path: Path where the backup will be written.

    Raises:
        RuntimeError: if the backup fails its post-write integrity check.
        sqlite3.Error: on any underlying SQLite failure.
    """
    import tempfile
    directory = os.path.dirname(dst_path) or '.'
    _remove_stale_partials(directory)
    try:
        fd, tmp_path = tempfile.mkstemp(
            prefix=f".{os.path.basename(dst_path)}.", suffix='.partial', dir=directory)
    except OSError as e:
        # Same error a direct sqlite3.connect(dst_path) gave (callers and
        # tests/test_database_backup.py rely on it).
        raise sqlite3.OperationalError('unable to open database file') from e
    os.close(fd)   # mkstemp creates it 0o600; SQLite writes into it
    try:
        src = sqlite3.connect(src_path)
        try:
            dst = sqlite3.connect(tmp_path)
            try:
                with dst:
                    src.backup(dst)
            finally:
                dst.close()
        finally:
            src.close()

        verify = sqlite3.connect(tmp_path)
        try:
            # Pass 45.10 — match the migration runner's busy_timeout. A
            # backup-verify connection competing with a peer reader on the
            # same file would otherwise fail-fast under SQLite's default
            # zero timeout.
            verify.execute("PRAGMA busy_timeout = 5000")
            result = verify.execute("PRAGMA integrity_check").fetchone()
        finally:
            verify.close()
        if not result or result[0] != 'ok':
            raise RuntimeError(
                f"backup failed integrity check: {result[0] if result else 'no result'}")

        # Pass 35.1 — fsync the file before the rename and the directory
        # after it, so a power loss can't leave a name pointing at empty
        # contents.
        try:
            _fsync_path(tmp_path)
        except OSError:
            pass   # fsync can fail on some network filesystems
        os.replace(tmp_path, dst_path)
    except BaseException:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise
    try:
        _fsync_path(directory)
    except OSError:
        pass


def get_db_with_context():
    """
    Get a database connection as a context manager.

    Despite the name this has nothing to do with a Flask app context: it opens
    a new connection with get_db() on entry, commits on a clean exit, rolls
    back on an error, and closes either way.
    
    Use this when you need to perform multiple operations in a single
    transaction or need more control over the connection lifecycle.
    
    Usage:
        with get_db_with_context() as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO games (title) VALUES (?)", (title,))
            game_id = cursor.lastrowid
            cursor.execute("INSERT INTO game_metadata (game_id) VALUES (?)", (game_id,))
            conn.commit()
    
    Returns:
        sqlite3.Connection: Database connection (auto-closes on exit)
    """
    class DBContextManager:
        def __init__(self):
            self.conn = None
        
        def __enter__(self):
            self.conn = get_db()
            return self.conn
        
        def __exit__(self, exc_type, exc_val, exc_tb):
            # Pass 48.4 — explicit rollback on the error path (legibility, rather
            # than relying on close()'s implicit rollback) and close() in finally
            # so a commit that itself raises can't leak the connection.
            if self.conn:
                try:
                    if exc_type is None:
                        self.conn.commit()
                    else:
                        self.conn.rollback()
                finally:
                    self.conn.close()
            return False  # Don't suppress exceptions
    
    return DBContextManager()
