CREATE TABLE IF NOT EXISTS items (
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
);

CREATE TABLE IF NOT EXISTS item_bonuses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL,
    stat_type TEXT NOT NULL,
    stat_value INTEGER NOT NULL,
    FOREIGN KEY (item_id) REFERENCES items(id) ON DELETE CASCADE
);
