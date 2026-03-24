from __future__ import annotations

from database import connect_db, initialize_schema


SAMPLE_ITEMS = [
    (
        1,
        "Sabie de Fier",
        "O sabie simpla, dar fiabila.",
        "Arma",
        "Common",
        "Atac",
        5,
        "assets/icons/iron_sword.png",
        "",
        0,
        0,
        0,
        0,
    ),
    (
        2,
        "Casca de Piele",
        "Protejeaza usor capul.",
        "Casca",
        "Common",
        "Stamina",
        3,
        "assets/icons/leather_helmet.png",
        "",
        0,
        0,
        0,
        0,
    ),
    (
        3,
        "Armura Regala",
        "Armura rara pentru luptatori de elita.",
        "Armura",
        "Epic",
        "Stamina",
        12,
        "assets/icons/royal_armor.png",
        "",
        0,
        0,
        0,
        0,
    ),
    (
        4,
        "Inelul Vantului",
        "Creste reflexele purtatorului.",
        "Inel",
        "Legendary",
        "Agilitate",
        9,
        "assets/icons/wind_ring.png",
        "",
        0,
        0,
        0,
        0,
    ),
    (
        5,
        "Topor de Razboi",
        "Lovituri grele, ritm lent.",
        "Arma",
        "Epic",
        "Atac",
        11,
        "assets/icons/war_axe.png",
        "",
        0,
        0,
        0,
        0,
    ),
    (
        100,
        "Scroll al Maestrului",
        "Adauga exact 1 bonus random pe un item (maxim 5 bonusuri).",
        "Consumabil",
        "Epic",
        "Atac",
        0,
        "assets/icons/bonus_scroll.png",
        "ADD_RANDOM_BONUS",
        1,
        1,
        1,
        5,
    ),
    (
        101,
        "Orbul Haosului",
        "Schimba toate bonusurile itemului tinta (drag pe tinta).",
        "Consumabil",
        "Legendary",
        "Agilitate",
        0,
        "assets/icons/chaos_orb.png",
        "REROLL_BONUSES",
        1,
        4,
        2,
        7,
    ),
]


def seed_items() -> None:
    initialize_schema()
    with connect_db() as connection:
        connection.execute("DELETE FROM item_bonuses")
        connection.executemany(
            """
            INSERT OR REPLACE INTO items
            (
                id, name, description, category, rarity, stat_type, stat_value, icon_path,
                effect_type, bonus_min_count, bonus_max_count, bonus_min_value, bonus_max_value
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            SAMPLE_ITEMS,
        )
        connection.commit()


if __name__ == "__main__":
    seed_items()
    print("Iteme seed-uited cu succes.")
