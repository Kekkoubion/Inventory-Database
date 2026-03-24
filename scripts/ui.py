from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pygame

from models import (
    CATEGORY_CONSUMABLE,
    EQUIPMENT_SLOTS,
    Item,
    MAX_ITEM_BONUSES,
    SLOT_CHEST,
    SLOT_HEAD,
    SLOT_LEFT_HAND,
    SLOT_RIGHT_HAND,
    is_bonus_consumable,
    slot_label,
)
from systems import EquipmentSystem, InventorySystem, StatCalculator


class GameUI:
    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir
        self.icon_root = root_dir / "assets" / "icons"

        self.inventory_origin = (40, 90)
        self.inventory_columns = 6
        self.inventory_rows = 3
        self.cell_size = 72
        self.cell_padding = 8
        self.inventory_rects: List[pygame.Rect] = []

        self.sheet_rect = pygame.Rect(560, 70, 260, 520)
        self.slot_rects: Dict[str, pygame.Rect] = self._build_slot_rects()

        self.icon_cache: Dict[str, pygame.Surface] = {}
        self.dragged_item: Optional[Item] = None
        self.drag_from_inventory_index: Optional[int] = None
        self.drag_from_slot: Optional[str] = None
        self.mouse_pos = (0, 0)

        self.font = pygame.font.SysFont("arial", 18)
        self.small_font = pygame.font.SysFont("arial", 15)
        self.mini_font = pygame.font.SysFont("consolas", 14)

        self.console_rect = pygame.Rect(20, 600, 860, 140)
        self.console_active = True
        self.console_input = ""
        self.console_logs: List[str] = [
            "Console ready. Type 'help' for commands.",
            "Press ` to toggle focus on console.",
        ]

    def _rarity_color(self, rarity: str) -> Tuple[int, int, int]:
        rarity_map = {
            "Common": (155, 155, 155),
            "Epic": (170, 90, 255),
            "Legendary": (250, 215, 80),
        }
        return rarity_map.get(rarity, (235, 235, 245))

    def _build_slot_rects(self) -> Dict[str, pygame.Rect]:
        center_x = self.sheet_rect.centerx
        top = self.sheet_rect.top + 80
        return {
            SLOT_HEAD: pygame.Rect(center_x - 30, top, 60, 60),
            SLOT_CHEST: pygame.Rect(center_x - 35, top + 115, 70, 70),
            SLOT_LEFT_HAND: pygame.Rect(center_x - 120, top + 145, 60, 60),
            SLOT_RIGHT_HAND: pygame.Rect(center_x + 60, top + 145, 60, 60),
        }

    def _inventory_capacity(self) -> int:
        return self.inventory_columns * self.inventory_rows

    def _build_inventory_rects(self) -> List[pygame.Rect]:
        rects: List[pygame.Rect] = []
        ox, oy = self.inventory_origin
        for row in range(self.inventory_rows):
            for col in range(self.inventory_columns):
                x = ox + col * (self.cell_size + self.cell_padding)
                y = oy + row * (self.cell_size + self.cell_padding)
                rects.append(pygame.Rect(x, y, self.cell_size, self.cell_size))
        return rects

    def _load_icon(self, icon_path: str) -> pygame.Surface:
        cache_key = icon_path or "__placeholder__"
        cached = self.icon_cache.get(cache_key)
        if cached is not None:
            return cached

        icon_surface = pygame.Surface((self.cell_size - 10, self.cell_size - 10))
        icon_surface.fill((70, 70, 70))

        full_path = (self.root_dir / icon_path).resolve() if icon_path else None
        if full_path and full_path.exists():
            try:
                loaded = pygame.image.load(str(full_path))
                loaded = pygame.transform.smoothscale(loaded, icon_surface.get_size())
                icon_surface = loaded.convert_alpha()
            except pygame.error:
                pass

        self.icon_cache[cache_key] = icon_surface
        return icon_surface

    def on_mouse_down(
        self, inventory_system: InventorySystem, equipment_system: EquipmentSystem, pos: Tuple[int, int]
    ) -> None:
        if self.console_rect.collidepoint(pos):
            self.console_active = True
            return
        self.mouse_pos = pos
        for index, rect in enumerate(self.inventory_rects):
            item = inventory_system.get_item_at(index)
            if rect.collidepoint(pos) and item is not None:
                self.dragged_item = item
                self.drag_from_inventory_index = index
                self.drag_from_slot = None
                return

        for slot, rect in self.slot_rects.items():
            item = equipment_system.slots.get(slot)
            if rect.collidepoint(pos) and item is not None:
                self.dragged_item = item
                self.drag_from_slot = slot
                self.drag_from_inventory_index = None
                return

    def _inventory_index_at_pos(self, pos: Tuple[int, int]) -> Optional[int]:
        for index, rect in enumerate(self.inventory_rects):
            if rect.collidepoint(pos):
                return index
        return None

    def on_mouse_up(
        self, inventory_system: InventorySystem, equipment_system: EquipmentSystem, pos: Tuple[int, int]
    ) -> Optional[Dict[str, int]]:
        self.mouse_pos = pos
        if self.dragged_item is None:
            return None

        target_slot = None
        for slot, rect in self.slot_rects.items():
            if rect.collidepoint(pos):
                target_slot = slot
                break
        target_inventory_index = self._inventory_index_at_pos(pos)

        # Special handling for consumables that modify bonuses on target items.
        if self.drag_from_inventory_index is not None and is_bonus_consumable(self.dragged_item):
            target_item: Optional[Item] = None
            if target_slot is not None:
                target_item = equipment_system.slots.get(target_slot)
            elif target_inventory_index is not None:
                target_item = inventory_system.get_item_at(target_inventory_index)

            if (
                target_item is not None
                and target_item.id != self.dragged_item.id
                and target_item.category != CATEGORY_CONSUMABLE
            ):
                inventory_system.remove_one_at(self.drag_from_inventory_index)
                action = {
                    "type": "apply_consumable",
                    "consumable_id": self.dragged_item.id,
                    "target_item_id": target_item.id,
                }
                self.dragged_item = None
                self.drag_from_inventory_index = None
                self.drag_from_slot = None
                return action

        if target_slot is not None:
            if equipment_system.can_equip(target_slot, self.dragged_item):
                previous_item = equipment_system.equip_item(target_slot, self.dragged_item)
                if self.drag_from_inventory_index is not None:
                    inventory_system.remove_one_at(self.drag_from_inventory_index)
                if self.drag_from_slot is not None:
                    equipment_system.slots[self.drag_from_slot] = None
                if previous_item is not None:
                    inventory_system.add_item(previous_item)
        else:
            inventory_drop_zone = pygame.Rect(
                self.inventory_origin[0],
                self.inventory_origin[1],
                self.inventory_columns * (self.cell_size + self.cell_padding),
                self.inventory_rows * (self.cell_size + self.cell_padding),
            )
            if inventory_drop_zone.collidepoint(pos) and self.drag_from_slot is not None:
                inventory_system.add_item(self.dragged_item)
                equipment_system.unequip_item(self.drag_from_slot)

        self.dragged_item = None
        self.drag_from_inventory_index = None
        self.drag_from_slot = None
        return None

    def on_mouse_move(self, pos: Tuple[int, int]) -> None:
        self.mouse_pos = pos

    def handle_console_event(self, event: pygame.event.Event) -> Tuple[bool, Optional[str]]:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_BACKQUOTE:
            self.console_active = not self.console_active
            return True, None

        if not self.console_active:
            return False, None

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RETURN:
                command = self.console_input.strip()
                self.console_input = ""
                if command:
                    self.add_console_log(f"> {command}")
                    return True, command
                return True, None
            elif event.key == pygame.K_BACKSPACE:
                self.console_input = self.console_input[:-1]
                return True, None
            elif event.key == pygame.K_ESCAPE:
                self.console_active = False
                return True, None
            elif event.unicode and event.unicode.isprintable():
                self.console_input += event.unicode
                return True, None
        return False, None

    def add_console_log(self, message: str) -> None:
        self.console_logs.append(message)
        self.console_logs = self.console_logs[-7:]

    def clear_console_logs(self) -> None:
        self.console_logs = []

    def draw(self, surface: pygame.Surface, inventory_system: InventorySystem, equipment_system: EquipmentSystem) -> None:
        surface.fill((25, 25, 31))
        self.inventory_rects = self._build_inventory_rects()

        self._draw_inventory(surface, inventory_system)
        self._draw_character_sheet(surface, equipment_system)
        self._draw_stats(surface, equipment_system)
        self._draw_tooltip(surface, inventory_system, equipment_system)
        self._draw_drag_item(surface)
        self._draw_console(surface)

    def _draw_inventory(self, surface: pygame.Surface, inventory_system: InventorySystem) -> None:
        title = self.font.render("Inventory", True, (230, 230, 230))
        surface.blit(title, (self.inventory_origin[0], self.inventory_origin[1] - 35))

        for index, rect in enumerate(self.inventory_rects):
            pygame.draw.rect(surface, (48, 48, 60), rect, border_radius=6)
            pygame.draw.rect(surface, (88, 88, 110), rect, 2, border_radius=6)
            item = inventory_system.get_item_at(index)
            if item is not None:
                icon = self._load_icon(item.icon_path)
                icon_rect = icon.get_rect(center=rect.center)
                surface.blit(icon, icon_rect)
                quantity = inventory_system.get_quantity_at(index)
                if quantity > 1:
                    qty_text = self.small_font.render(str(quantity), True, (240, 240, 240))
                    qty_bg = pygame.Rect(rect.right - 26, rect.bottom - 22, 22, 18)
                    pygame.draw.rect(surface, (20, 20, 26), qty_bg, border_radius=4)
                    surface.blit(qty_text, (rect.right - 24, rect.bottom - 22))

    def _draw_character_sheet(self, surface: pygame.Surface, equipment_system: EquipmentSystem) -> None:
        pygame.draw.rect(surface, (35, 35, 44), self.sheet_rect, border_radius=10)
        pygame.draw.rect(surface, (100, 100, 130), self.sheet_rect, 2, border_radius=10)
        title = self.font.render("Character Sheet", True, (230, 230, 230))
        surface.blit(title, (self.sheet_rect.left + 16, self.sheet_rect.top + 12))

        body_rect = pygame.Rect(self.sheet_rect.centerx - 25, self.sheet_rect.top + 180, 50, 170)
        pygame.draw.rect(surface, (66, 66, 80), body_rect, border_radius=20)
        head_rect = pygame.Rect(self.sheet_rect.centerx - 18, self.sheet_rect.top + 135, 36, 36)
        pygame.draw.circle(surface, (66, 66, 80), head_rect.center, 18)

        for slot in EQUIPMENT_SLOTS:
            rect = self.slot_rects[slot]
            pygame.draw.rect(surface, (52, 52, 66), rect, border_radius=8)
            pygame.draw.rect(surface, (110, 110, 140), rect, 2, border_radius=8)
            label = self.small_font.render(slot_label(slot), True, (200, 200, 220))
            surface.blit(label, (rect.left, rect.bottom + 4))

            item = equipment_system.slots.get(slot)
            if item is not None:
                icon = self._load_icon(item.icon_path)
                icon_rect = icon.get_rect(center=rect.center)
                surface.blit(icon, icon_rect)

    def _draw_stats(self, surface: pygame.Surface, equipment_system: EquipmentSystem) -> None:
        stats = StatCalculator(equipment_system)
        x = self.sheet_rect.left + 16
        y = self.sheet_rect.bottom - 130
        label = self.font.render("Total Stats", True, (230, 230, 230))
        surface.blit(label, (x, y))

        line_y = y + 28
        if not stats:
            none_text = self.small_font.render("No bonuses yet.", True, (190, 190, 205))
            surface.blit(none_text, (x, line_y))
            return

        for stat_name, stat_value in sorted(stats.items()):
            stat_line = self.small_font.render(f"{stat_name}: +{stat_value}", True, (200, 230, 200))
            surface.blit(stat_line, (x, line_y))
            line_y += 20

    def _hovered_item(
        self, inventory_system: InventorySystem, equipment_system: EquipmentSystem
    ) -> Optional[Item]:
        for index, rect in enumerate(self.inventory_rects):
            if rect.collidepoint(self.mouse_pos):
                return inventory_system.get_item_at(index)
        for slot, rect in self.slot_rects.items():
            if rect.collidepoint(self.mouse_pos):
                return equipment_system.slots.get(slot)
        return None

    def _draw_tooltip(self, surface: pygame.Surface, inventory_system: InventorySystem, equipment_system: EquipmentSystem) -> None:
        item = self._hovered_item(inventory_system, equipment_system)
        if item is None:
            return

        line_specs = [
            (item.name, (235, 235, 245)),
            (item.description, (235, 235, 245)),
            (f"Category: {item.category}", (235, 235, 245)),
            (f"Rarity: {item.rarity}", self._rarity_color(item.rarity)),
            (f"{item.stat_type}: +{item.stat_value}", (235, 235, 245)),
        ]
        if item.bonuses:
            line_specs.append((f"Bonus slots: {len(item.bonuses)}/{MAX_ITEM_BONUSES}", (145, 220, 250)))
        for bonus in item.bonuses:
            line_specs.append((f"Bonus {bonus.stat_type}: +{bonus.stat_value}", (145, 220, 250)))
        rendered = [self.small_font.render(text, True, color) for text, color in line_specs]

        width = max(r.get_width() for r in rendered) + 16
        height = sum(r.get_height() for r in rendered) + 14
        tooltip_rect = pygame.Rect(self.mouse_pos[0] + 16, self.mouse_pos[1] + 16, width, height)

        screen_rect = surface.get_rect()
        if tooltip_rect.right > screen_rect.right:
            tooltip_rect.x = self.mouse_pos[0] - width - 16
        if tooltip_rect.bottom > screen_rect.bottom:
            tooltip_rect.y = self.mouse_pos[1] - height - 16

        pygame.draw.rect(surface, (30, 30, 36), tooltip_rect, border_radius=6)
        pygame.draw.rect(surface, (120, 120, 140), tooltip_rect, 2, border_radius=6)

        y = tooltip_rect.top + 7
        for rendered_line in rendered:
            surface.blit(rendered_line, (tooltip_rect.left + 8, y))
            y += rendered_line.get_height()

    def _draw_drag_item(self, surface: pygame.Surface) -> None:
        if self.dragged_item is None:
            return
        icon = self._load_icon(self.dragged_item.icon_path)
        icon_rect = icon.get_rect(center=self.mouse_pos)
        surface.blit(icon, icon_rect)

    def _draw_console(self, surface: pygame.Surface) -> None:
        bg_color = (22, 22, 28) if self.console_active else (18, 18, 22)
        border_color = (120, 180, 255) if self.console_active else (85, 85, 105)
        pygame.draw.rect(surface, bg_color, self.console_rect, border_radius=8)
        pygame.draw.rect(surface, border_color, self.console_rect, 2, border_radius=8)

        title = self.small_font.render("Terminal", True, (220, 220, 230))
        surface.blit(title, (self.console_rect.left + 10, self.console_rect.top + 8))

        log_y = self.console_rect.top + 30
        for line in self.console_logs:
            rendered = self.mini_font.render(line, True, (190, 230, 190))
            surface.blit(rendered, (self.console_rect.left + 10, log_y))
            log_y += 16

        input_prefix = ">" if self.console_active else "(inactive)>"
        input_text = f"{input_prefix} {self.console_input}"
        input_rect = pygame.Rect(self.console_rect.left + 8, self.console_rect.bottom - 30, self.console_rect.width - 16, 22)
        pygame.draw.rect(surface, (12, 12, 16), input_rect, border_radius=4)
        rendered_input = self.mini_font.render(input_text, True, (230, 230, 240))
        surface.blit(rendered_input, (input_rect.left + 6, input_rect.top + 3))
