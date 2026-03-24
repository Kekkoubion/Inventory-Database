from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

import pygame

from database import LoadItems, apply_consumable_to_item
from models import EFFECT_ADD_RANDOM_BONUS, EFFECT_REROLL_BONUSES
from seed_items import seed_items
from systems import EquipmentSystem, InventorySystem, StatCalculator
from ui import GameUI


WIDTH = 900
HEIGHT = 760
FPS = 60


def bootstrap_data() -> None:
    loaded = LoadItems()
    has_modifier_items = any(
        item.effect_type in (EFFECT_ADD_RANDOM_BONUS, EFFECT_REROLL_BONUSES) for item in loaded
    )
    if not loaded or not has_modifier_items:
        seed_items()


def refresh_runtime_items(inventory_system: InventorySystem, equipment_system: EquipmentSystem) -> None:
    loaded_items = LoadItems()
    items_by_id: Dict[int, object] = {item.id: item for item in loaded_items}
    inventory_system.refresh_from_loaded_items(loaded_items)
    for slot, equipped_item in equipment_system.slots.items():
        if equipped_item is not None:
            equipment_system.slots[slot] = items_by_id.get(equipped_item.id, equipped_item)


def execute_console_command(
    command: str, ui: GameUI, inventory_system: InventorySystem, equipment_system: EquipmentSystem
) -> None:
    parts = command.split()
    if not parts:
        return
    cmd = parts[0].lower()

    if cmd == "help":
        ui.add_console_log("Commands: help, items, inv, give <id> [qty], apply <consumable_id> <target_id>, stats, clear")
        return

    if cmd == "clear":
        ui.clear_console_logs()
        return

    if cmd == "items":
        loaded = LoadItems()
        for item in loaded[:8]:
            ui.add_console_log(f"{item.id}: {item.name} [{item.category}]")
        ui.add_console_log(f"Total item definitions: {len(loaded)}")
        return

    if cmd == "inv":
        if inventory_system.slot_count() == 0:
            ui.add_console_log("Inventory is empty.")
            return
        for index, stack in enumerate(inventory_system.stacks[:8]):
            ui.add_console_log(f"slot {index}: {stack.item.id} {stack.item.name} x{stack.quantity}")
        return

    if cmd == "give":
        if len(parts) < 2:
            ui.add_console_log("Usage: give <item_id> [qty]")
            return
        try:
            item_id = int(parts[1])
            qty = int(parts[2]) if len(parts) >= 3 else 1
        except ValueError:
            ui.add_console_log("Invalid number for give.")
            return
        if qty < 1:
            ui.add_console_log("Quantity must be >= 1.")
            return
        loaded = LoadItems()
        item = next((it for it in loaded if it.id == item_id), None)
        if item is None:
            ui.add_console_log(f"Item id {item_id} not found.")
            return
        inventory_system.add_item(item, qty)
        ui.add_console_log(f"Added {item.name} x{qty}.")
        return

    if cmd == "apply":
        if len(parts) < 3:
            ui.add_console_log("Usage: apply <consumable_id> <target_item_id>")
            return
        try:
            consumable_id = int(parts[1])
            target_item_id = int(parts[2])
        except ValueError:
            ui.add_console_log("Invalid number for apply.")
            return

        if inventory_system.get_quantity_by_item_id(consumable_id) <= 0:
            ui.add_console_log("You do not have that consumable in inventory.")
            return

        result = apply_consumable_to_item(consumable_id, target_item_id)
        if not result:
            ui.add_console_log("Apply failed (check ids/effect type).")
            return
        inventory_system.consume_one_by_item_id(consumable_id)
        refresh_runtime_items(inventory_system, equipment_system)
        ui.add_console_log(f"Applied consumable {consumable_id} to item {target_item_id}.")
        return

    if cmd == "stats":
        stats = StatCalculator(equipment_system)
        if not stats:
            ui.add_console_log("No equipped stats.")
            return
        formatted = ", ".join(f"{name}:{value}" for name, value in sorted(stats.items()))
        ui.add_console_log(formatted)
        return

    ui.add_console_log(f"Unknown command: {cmd}. Type 'help'.")


def main() -> None:
    root_dir = Path(__file__).resolve().parents[1]
    bootstrap_data()

    pygame.init()
    pygame.display.set_caption("2D Inventory + Equipment")
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    clock = pygame.time.Clock()

    inventory_system = InventorySystem(LoadItems())
    equipment_system = EquipmentSystem()
    ui = GameUI(root_dir=root_dir)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                continue

            console_handled, command = ui.handle_console_event(event)
            if command:
                execute_console_command(command, ui, inventory_system, equipment_system)
            if console_handled:
                continue

            if event.type == pygame.MOUSEMOTION:
                ui.on_mouse_move(event.pos)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                ui.on_mouse_down(inventory_system, equipment_system, event.pos)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                action = ui.on_mouse_up(inventory_system, equipment_system, event.pos)
                if action and action.get("type") == "apply_consumable":
                    apply_consumable_to_item(
                        consumable_id=int(action["consumable_id"]),
                        target_item_id=int(action["target_item_id"]),
                    )
                    refresh_runtime_items(inventory_system, equipment_system)
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False

        ui.draw(screen, inventory_system, equipment_system)
        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
