"""SQLite persistence: connection setup, migrations and the engine's moment/publication store.

``from vicecut.adapters.storage.sqlite import SqliteStore`` keeps working from before the
module became a package.
"""

from vicecut.adapters.storage.sqlite.connection import (
    BUSY_TIMEOUT_MS,
    Database,
    StorageError,
    open_connection,
)
from vicecut.adapters.storage.sqlite.migrator import (
    Migration,
    MigrationError,
    apply_migrations,
    packaged_migrations,
)
from vicecut.adapters.storage.sqlite.store import SqliteStore

__all__ = [
    "BUSY_TIMEOUT_MS",
    "Database",
    "Migration",
    "MigrationError",
    "SqliteStore",
    "StorageError",
    "apply_migrations",
    "open_connection",
    "packaged_migrations",
]
