from __future__ import annotations

import sqlite3
import random
from pathlib import Path
from typing import Dict, List, Sequence

from models import (
    BONUS_STAT_TYPES,
    EFFECT_ADD_RANDOM_BONUS,
    EFFECT_REROLL_BONUSES,
    Item,
    ItemBonus,
    MAX_ITEM_BONUSES,
    allowed_bonus_stats_for_category,
    normalize_icon_path,
)


ROOT_DIR = Path(__file__).resolve().parents[1]
DATABASE_PATH = ROOT_DIR / "database" / "game_data.db"
SCHEMA_PATH = ROOT_DIR / "database" / "schema.sql"


def connect_db() -> sqlite3.Connection:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DATABASE_PATH)


def initialize_schema() -> None:
    with connect_db() as connection:
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        connection.executescript(schema_sql)
        _ensure_items_table_structure(connection)
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS item_bonuses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL,
                stat_type TEXT NOT NULL,
                stat_value INTEGER NOT NULL,
                FOREIGN KEY (item_id) REFERENCES items(id) ON DELETE CASCADE
            )
            """
        )
        connection.commit()


def _ensure_items_table_structure(connection: sqlite3.Connection) -> None:
    table_sql_row = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'items'"
    ).fetchone()
    table_sql = (table_sql_row[0] if table_sql_row else "") or ""
    should_rebuild_for_category_constraint = "'Consumabil'" not in table_sql

    cursor = connection.execute("PRAGMA table_info(items)")
    existing_columns = {row[1] for row in cursor.fetchall()}
    missing_required_columns = {
        "effect_type",
        "bonus_min_count",
        "bonus_max_count",
        "bonus_min_value",
        "bonus_max_value",
    } - existing_columns

    if should_rebuild_for_category_constraint:
        _rebuild_items_table(connection, existing_columns)
        return

    required_columns = {
        "effect_type": "TEXT NOT NULL DEFAULT ''",
        "bonus_min_count": "INTEGER NOT NULL DEFAULT 0",
        "bonus_max_count": "INTEGER NOT NULL DEFAULT 0",
        "bonus_min_value": "INTEGER NOT NULL DEFAULT 0",
        "bonus_max_value": "INTEGER NOT NULL DEFAULT 0",
    }
    for column_name in missing_required_columns:
        column_definition = required_columns[column_name]
        connection.execute(f"ALTER TABLE items ADD COLUMN {column_name} {column_definition}")


def _rebuild_items_table(connection: sqlite3.Connection, existing_columns: set[str]) -> None:
    select_effect_type = "COALESCE(effect_type, '')" if "effect_type" in existing_columns else "''"
    select_bonus_min_count = "COALESCE(bonus_min_count, 0)" if "bonus_min_count" in existing_columns else "0"
    select_bonus_max_count = "COALESCE(bonus_max_count, 0)" if "bonus_max_count" in existing_columns else "0"
    select_bonus_min_value = "COALESCE(bonus_min_value, 0)" if "bonus_min_value" in existing_columns else "0"
    select_bonus_max_value = "COALESCE(bonus_max_value, 0)" if "bonus_max_value" in existing_columns else "0"

    connection.execute(
        """
        CREATE TABLE items_new (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            category TEXT NOT NULL CHECK (category IN ('Arma', 'Casca', 'Armura', 'Inel', 'Consumabil')),
            rarity TEXT NOT NULL CHECK (rarity IN ('Common', 'Epic', 'Legendary')),
            stat_type TEXT NOT NULL,
            stat_value INTEGER NOT NULL DEFAULT 0,
            icon_path TEXT NOT NULL,
            effect_type TEXT NOT NULL DEFAULT '',
            bonus_min_count INTEGER NOT NULL DEFAULT 0,
            bonus_max_count INTEGER NOT NULL DEFAULT 0,
            bonus_min_value INTEGER NOT NULL DEFAULT 0,
            bonus_max_value INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    connection.execute(
        f"""
        INSERT INTO items_new (
            id, name, description, category, rarity, stat_type, stat_value, icon_path,
            effect_type, bonus_min_count, bonus_max_count, bonus_min_value, bonus_max_value
        )
        SELECT
            id, name, description, category, rarity, stat_type, stat_value, icon_path,
            {select_effect_type},
            {select_bonus_min_count},
            {select_bonus_max_count},
            {select_bonus_min_value},
            {select_bonus_max_value}
        FROM items
        """
    )
    connection.execute("DROP TABLE items")
    connection.execute("ALTER TABLE items_new RENAME TO items")


def LoadItems() -> List[Item]:
    initialize_schema()
    with connect_db() as connection:
        cursor = connection.execute(
            """
            SELECT
                id, name, description, category, rarity, stat_type, stat_value, icon_path,
                effect_type, bonus_min_count, bonus_max_count, bonus_min_value, bonus_max_value
            FROM items
            ORDER BY id ASC
            """
        )
        rows = cursor.fetchall()
        bonus_rows = connection.execute(
            """
            SELECT item_id, stat_type, stat_value
            FROM item_bonuses
            ORDER BY id ASC
            """
        ).fetchall()

    bonuses_by_item_id: Dict[int, List[ItemBonus]] = {}
    for item_id, stat_type, stat_value in bonus_rows:
        bonuses_by_item_id.setdefault(int(item_id), []).append(
            ItemBonus(stat_type=stat_type, stat_value=int(stat_value))
        )

    return [
        Item(
            id=row[0],
            name=row[1],
            description=row[2],
            category=row[3],
            rarity=row[4],
            stat_type=row[5],
            stat_value=int(row[6]),
            icon_path=normalize_icon_path(row[7]),
            effect_type=row[8] or "",
            bonus_min_count=int(row[9] or 0),
            bonus_max_count=int(row[10] or 0),
            bonus_min_value=int(row[11] or 0),
            bonus_max_value=int(row[12] or 0),
            bonuses=tuple(bonuses_by_item_id.get(int(row[0]), [])),
        )
        for row in rows
    ]


def apply_consumable_to_item(consumable_id: int, target_item_id: int) -> Sequence[ItemBonus]:
    initialize_schema()
    with connect_db() as connection:
        consumable_row = connection.execute(
            """
            SELECT effect_type, bonus_min_count, bonus_max_count, bonus_min_value, bonus_max_value
            FROM items
            WHERE id = ?
            """,
            (consumable_id,),
        ).fetchone()
        if consumable_row is None:
            return ()

        effect_type = consumable_row[0] or ""
        if effect_type not in (EFFECT_ADD_RANDOM_BONUS, EFFECT_REROLL_BONUSES):
            return ()

        target_row = connection.execute(
            "SELECT category FROM items WHERE id = ?",
            (target_item_id,),
        ).fetchone()
        if target_row is None:
            return ()

        allowed_stats = allowed_bonus_stats_for_category(target_row[0] or "")
        if not allowed_stats:
            allowed_stats = BONUS_STAT_TYPES

        existing_bonus_rows = connection.execute(
            "SELECT stat_type, stat_value FROM item_bonuses WHERE item_id = ? ORDER BY id ASC",
            (target_item_id,),
        ).fetchall()
        existing_bonuses = [ItemBonus(stat_type=row[0], stat_value=int(row[1])) for row in existing_bonus_rows]

        bonus_min_value = int(consumable_row[3] or 1)
        bonus_max_value = int(consumable_row[4] or bonus_min_value)
        if bonus_max_value < bonus_min_value:
            bonus_min_value, bonus_max_value = bonus_max_value, bonus_min_value

        if effect_type == EFFECT_REROLL_BONUSES:
            # Keep existing bonus slot count when rerolling, so previously added slots do not disappear.
            if existing_bonuses:
                bonus_count = min(MAX_ITEM_BONUSES, len(existing_bonuses))
            else:
                bonus_count = _random_int_range(consumable_row[1], consumable_row[2], fallback=1)
                bonus_count = max(1, min(MAX_ITEM_BONUSES, bonus_count))
            generated_bonuses = _generate_random_bonuses(
                allowed_stats=allowed_stats,
                count=bonus_count,
                min_value=bonus_min_value,
                max_value=bonus_max_value,
            )
            connection.execute("DELETE FROM item_bonuses WHERE item_id = ?", (target_item_id,))
        else:
            if len(existing_bonuses) >= MAX_ITEM_BONUSES:
                return ()
            generated_bonuses = _generate_random_bonuses(
                allowed_stats=allowed_stats,
                count=1,
                min_value=bonus_min_value,
                max_value=bonus_max_value,
            )

        connection.executemany(
            "INSERT INTO item_bonuses (item_id, stat_type, stat_value) VALUES (?, ?, ?)",
            [(target_item_id, bonus.stat_type, bonus.stat_value) for bonus in generated_bonuses],
        )
        connection.commit()
        return tuple(generated_bonuses)


def _random_int_range(min_value: int, max_value: int, fallback: int = 1) -> int:
    min_int = int(min_value or fallback)
    max_int = int(max_value or min_int)
    if max_int < min_int:
        min_int, max_int = max_int, min_int
    return random.randint(min_int, max_int)


def _generate_random_bonuses(
    allowed_stats: Sequence[str], count: int, min_value: int, max_value: int
) -> List[ItemBonus]:
    if not allowed_stats:
        return []

    if count <= len(allowed_stats):
        chosen_stats = random.sample(list(allowed_stats), count)
    else:
        chosen_stats = list(allowed_stats)
        while len(chosen_stats) < count:
            chosen_stats.append(random.choice(allowed_stats))

    return [
        ItemBonus(stat_type=stat_type, stat_value=random.randint(min_value, max_value))
        for stat_type in chosen_stats
    ]
