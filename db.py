import aiosqlite

from config import DB_RELATIVE_PATH
from utils import ensure_path_exists, get_abspath


class Database:
    def __init__(self, db_file_path: str) -> None:
        self.db_file_path = db_file_path
        self._conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self._conn = await aiosqlite.connect(self.db_file_path)
        await self._create_tables()

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()
            self._conn = None

    async def _create_tables(self) -> None:
        self._require_connection()
        await self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS blacklist (
                user_id TEXT NOT NULL UNIQUE
            )
            """
        )
        await self._conn.commit()

    def _require_connection(self) -> None:
        if self._conn is None:
            raise RuntimeError("Database is not connected. Call connect() first.")

    async def add_to_blacklist(self, user_id: str) -> None:
        self._require_connection()
        try:
            await self._conn.execute(
                "INSERT INTO blacklist (user_id) VALUES (?)", (user_id,)
            )
            await self._conn.commit()
        except aiosqlite.IntegrityError:
            pass  # already exists — safe to ignore

    async def remove_from_blacklist(self, user_id: str) -> None:
        self._require_connection()
        await self._conn.execute(
            "DELETE FROM blacklist WHERE user_id = ?", (user_id,)
        )
        await self._conn.commit()

    async def get_all_users(self) -> list[str]:
        self._require_connection()
        cursor = await self._conn.execute("SELECT user_id FROM blacklist")
        rows = await cursor.fetchall()
        return [row[0] for row in rows]


def create_db() -> Database:
    ensure_path_exists(DB_RELATIVE_PATH)
    return Database(get_abspath(DB_RELATIVE_PATH))
