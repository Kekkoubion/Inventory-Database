from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

from models import CATEGORY_CONSUMABLE, EQUIPMENT_SLOTS, Item, item_fits_slot

MAX_CONSUMABLE_STACK = 200


@dataclass
class InventoryStack:
    item: Item
    quantity: int = 1


class InventorySystem:
    def __init__(self, items: Optional[List[Item]] = None) -> None:
        self.stacks: List[InventoryStack] = []
        for item in list(items or []):
            self.add_item(item)

    @property
    def items(self) -> List[Item]:
        return [stack.item for stack in self.stacks]

    def slot_count(self) -> int:
        return len(self.stacks)

    def get_item_at(self, index: int) -> Optional[Item]:
        if 0 <= index < len(self.stacks):
            return self.stacks[index].item
        return None

    def get_quantity_at(self, index: int) -> int:
        if 0 <= index < len(self.stacks):
            return self.stacks[index].quantity
        return 0

    def add_item(self, item: Item, quantity: int = 1) -> None:
        remaining = max(1, quantity)
        if item.category == CATEGORY_CONSUMABLE:
            for stack in self.stacks:
                if stack.item.id == item.id and stack.quantity < MAX_CONSUMABLE_STACK:
                    free_space = MAX_CONSUMABLE_STACK - stack.quantity
                    to_add = min(remaining, free_space)
                    stack.quantity += to_add
                    remaining -= to_add
                    if remaining <= 0:
                        return

            while remaining > 0:
                to_add = min(remaining, MAX_CONSUMABLE_STACK)
                self.stacks.append(InventoryStack(item=item, quantity=to_add))
                remaining -= to_add
            return

        for _ in range(remaining):
            self.stacks.append(InventoryStack(item=item, quantity=1))

    def remove_item(self, item: Item, quantity: int = 1) -> bool:
        for index, stack in enumerate(self.stacks):
            if stack.item.id != item.id:
                continue
            to_remove = max(1, quantity)
            if stack.quantity > to_remove:
                stack.quantity -= to_remove
            else:
                self.stacks.pop(index)
            return True
        return False

    def remove_one_at(self, index: int) -> Optional[Item]:
        if index < 0 or index >= len(self.stacks):
            return None
        stack = self.stacks[index]
        item = stack.item
        if stack.quantity > 1:
            stack.quantity -= 1
        else:
            self.stacks.pop(index)
        return item

    def consume_one_by_item_id(self, item_id: int) -> bool:
        for index, stack in enumerate(self.stacks):
            if stack.item.id != item_id:
                continue
            if stack.quantity > 1:
                stack.quantity -= 1
            else:
                self.stacks.pop(index)
            return True
        return False

    def get_quantity_by_item_id(self, item_id: int) -> int:
        return sum(stack.quantity for stack in self.stacks if stack.item.id == item_id)

    def refresh_from_loaded_items(self, loaded_items: List[Item]) -> None:
        items_by_id = {item.id: item for item in loaded_items}
        for stack in self.stacks:
            stack.item = items_by_id.get(stack.item.id, stack.item)


class EquipmentSystem:
    def __init__(self) -> None:
        self.slots: Dict[str, Optional[Item]] = {slot: None for slot in EQUIPMENT_SLOTS}

    def can_equip(self, slot: str, item: Item) -> bool:
        return item_fits_slot(item, slot)

    def equip_item(self, slot: str, item: Item) -> Optional[Item]:
        if not self.can_equip(slot, item):
            return None
        previous_item = self.slots[slot]
        self.slots[slot] = item
        return previous_item

    def unequip_item(self, slot: str) -> Optional[Item]:
        previous_item = self.slots.get(slot)
        self.slots[slot] = None
        return previous_item


def StatCalculator(equipment_system: EquipmentSystem) -> Dict[str, int]:
    total_stats: Dict[str, int] = {}
    for item in equipment_system.slots.values():
        if item is None:
            continue
        total_stats[item.stat_type] = total_stats.get(item.stat_type, 0) + item.stat_value
        for bonus in item.bonuses:
            total_stats[bonus.stat_type] = total_stats.get(bonus.stat_type, 0) + bonus.stat_value
    return total_stats
