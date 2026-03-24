from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple


CATEGORY_WEAPON = "Arma"
CATEGORY_HELMET = "Casca"
CATEGORY_ARMOR = "Armura"
CATEGORY_RING = "Inel"
CATEGORY_CONSUMABLE = "Consumabil"

RARITY_COMMON = "Common"
RARITY_EPIC = "Epic"
RARITY_LEGENDARY = "Legendary"

EFFECT_NONE = ""
EFFECT_ADD_RANDOM_BONUS = "ADD_RANDOM_BONUS"
EFFECT_REROLL_BONUSES = "REROLL_BONUSES"

BONUS_STAT_TYPES = ("Atac", "Agilitate", "Inteligenta", "Vitalitate", "Stamina", "Armura")
MAX_ITEM_BONUSES = 5

SLOT_HEAD = "head"
SLOT_CHEST = "chest"
SLOT_LEFT_HAND = "left_hand"
SLOT_RIGHT_HAND = "right_hand"

EQUIPMENT_SLOTS = (SLOT_HEAD, SLOT_CHEST, SLOT_LEFT_HAND, SLOT_RIGHT_HAND)


@dataclass(frozen=True)
class ItemBonus:
    stat_type: str
    stat_value: int


@dataclass(frozen=True)
class Item:
    id: int
    name: str
    description: str
    category: str
    rarity: str
    stat_type: str
    stat_value: int
    icon_path: str
    effect_type: str = EFFECT_NONE
    bonus_min_count: int = 0
    bonus_max_count: int = 0
    bonus_min_value: int = 0
    bonus_max_value: int = 0
    bonuses: Tuple[ItemBonus, ...] = ()


def item_fits_slot(item: Item, slot: str) -> bool:
    if slot == SLOT_HEAD:
        return item.category == CATEGORY_HELMET
    if slot == SLOT_CHEST:
        return item.category == CATEGORY_ARMOR
    if slot in (SLOT_LEFT_HAND, SLOT_RIGHT_HAND):
        return item.category in (CATEGORY_WEAPON, CATEGORY_RING)
    return False


def slot_label(slot: str) -> str:
    labels = {
        SLOT_HEAD: "Cap",
        SLOT_CHEST: "Piept",
        SLOT_LEFT_HAND: "Mana Stanga",
        SLOT_RIGHT_HAND: "Mana Dreapta",
    }
    return labels.get(slot, slot)


def normalize_icon_path(icon_path: Optional[str]) -> str:
    return icon_path or ""


def is_bonus_consumable(item: Item) -> bool:
    return item.effect_type in (EFFECT_ADD_RANDOM_BONUS, EFFECT_REROLL_BONUSES)


def allowed_bonus_stats_for_category(category: str) -> Tuple[str, ...]:
    # Category-specific rules: weapons get offense stats, armor pieces get defensive stats.
    category_map = {
        CATEGORY_WEAPON: ("Atac", "Agilitate"),
        CATEGORY_HELMET: ("Inteligenta", "Vitalitate", "Stamina", "Armura"),
        CATEGORY_ARMOR: ("Armura", "Vitalitate", "Stamina"),
        CATEGORY_RING: ("Atac", "Agilitate", "Inteligenta", "Vitalitate", "Stamina"),
    }
    return category_map.get(category, BONUS_STAT_TYPES)
