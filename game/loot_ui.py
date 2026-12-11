"""Temporary side-by-side chest and bag panel."""
import pico2d as p2d

from game import drawing
from game.config import SCALE, WINDOW_HEIGHT
from game.items import BAG_SIZE, ITEMS, Equipment

CLOSE_BUTTON = (545, 65, 570, 88)


def slot_bounds(x, y, columns, index):
    left = x + index % columns * 41
    top = y + index // columns * 41
    return left, top, left + 35, top + 35


CHEST_SLOTS = tuple(slot_bounds(85, 130, 3, index) for index in range(6))
CHEST_SLOT = CHEST_SLOTS[0]
BAG_SLOTS = tuple(slot_bounds(352, 130, 5, i) for i in range(BAG_SIZE))
GOLD = (197, 155, 95)


def bag_slot_at(x, y):
    return next((i for i, bounds in enumerate(BAG_SLOTS)
                 if drawing.contains(bounds, x, y)), None)


def chest_slot_at(x, y):
    return next((i for i, bounds in enumerate(CHEST_SLOTS)
                 if drawing.contains(bounds, x, y)), None)


def panel(bounds, fill, border):
    drawing.rectangle(bounds, fill, filled=True)
    drawing.rectangle(bounds, border)


def slots(bounds_list, items, icons, font, hover=None, counts=None):
    for index, (bounds, item) in enumerate(zip(bounds_list, items)):
        left, top, _, _ = bounds
        filled = item in icons
        panel(bounds, (39, 31, 32) if filled or hover == index else (17, 18, 25),
              GOLD if filled or hover == index else (65, 66, 79))
        if filled:
            icons[item].draw((left + 17.5) * SCALE, WINDOW_HEIGHT - (top + 17) * SCALE,
                        30 * SCALE, 30 * SCALE)
            if not isinstance(ITEMS[item], Equipment):
                label = str(counts[index] if counts is not None else 1)
                width, _ = font.measure(label)
                drawing.text(font, left + 33 - width, top + 29, label)


def draw_loot(resources, icons, chest_items, bag, message, drag=None, bag_source=None, pointer=None, chest_source=None,
              *, bag_counts=None, chest_counts=None):
    small, normal = resources.small, resources.normal
    drawing.black_overlay(.45)
    panel((52, 54, 587, 265), (25, 25, 34), (92, 80, 68))
    drawing.rectangle((57, 59, 582, 260), (59, 53, 54))
    drawing.text(normal, 74, 77, '보물상자 루팅', GOLD)
    drawing.text(small, 488, 77, 'ESC  닫기')
    panel(CLOSE_BUTTON, (41, 34, 38), (115, 89, 68))
    drawing.text(normal, 553, 77, '×', GOLD)
    panel((71, 95, 302, 223), (29, 29, 39), (75, 73, 83))
    panel((338, 95, 568, 223), (29, 29, 39), (75, 73, 83))
    drawing.text(normal, 85, 111, '보물상자')
    drawing.text(normal, 352, 111, '가방')
    chest_items = list(chest_items or [])[:6]
    drawing.text(small, 255, 111, f'{len(chest_items)} / 6')
    drawing.text(small, 515, 111, f'{sum(item is not None for item in bag)} / {BAG_SIZE}')
    visible_chest = chest_items.copy()
    if drag is not None and chest_source is not None and chest_source < len(visible_chest):
        visible_chest[chest_source] = None
    visible_chest.extend([None] * (6 - len(visible_chest)))
    chest_hover = None
    if pointer is not None and drag is None:
        chest_hover = next((i for i, bounds in enumerate(CHEST_SLOTS)
                            if drawing.contains(bounds, *pointer) and visible_chest[i] is not None), None)
    visible_counts = list(chest_counts or [])[:6]
    visible_counts.extend([1] * (6 - len(visible_counts)))
    slots(CHEST_SLOTS, visible_chest, icons, small, chest_hover, visible_counts)
    hover = bag_slot_at(*pointer) if pointer is not None and drag is None else None
    if hover is not None and bag[hover] is None:
        hover = None
    visible_bag = bag
    if drag is not None and bag_source is not None:
        visible_bag = bag.copy()
        visible_bag[bag_source] = None
    slots(BAG_SLOTS, visible_bag, icons, small, hover, bag_counts)
    drawing.text(normal, 311, 169, '→', GOLD)
    drawing.text(small, 73, 245, message)
    if chest_items:
        drawing.text(small, 401, 245, '클릭 또는 드래그로 옮기기')
    elif any(bag):
        drawing.text(small, 401, 245, '드래그로 가방 정리')
    if pointer is not None and drag is None:
        item_id = None
        if chest_hover is not None:
            item_id = visible_chest[chest_hover]
        elif hover is not None:
            item_id = bag[hover]
        if item_id is not None:
            draw_item_tooltip(resources, ITEMS[item_id], pointer)
    if drag is not None:
        item_id = chest_items[chest_source] if chest_source is not None else bag[bag_source]
        draw_drag_icon(icons[item_id], *drag)


def draw_item_tooltip(resources, item, pointer):
    description = item.description
    stats = item.stats if isinstance(item, Equipment) else ()
    width = 166
    height = 38 + 12 * len(stats)
    px, py = pointer
    left = px - width - 10 if px + width + 10 > 635 else px + 10
    top = min(max(8, py + 8), 352 - height)
    bounds = (left, top, left + width, top + height)
    panel(bounds, (18, 19, 27), GOLD)
    drawing.text(resources.small, left + 7, top + 13, item.name, GOLD)
    drawing.text(resources.small, left + 7, top + 26, description)
    for index, (label, value) in enumerate(stats):
        drawing.text(resources.small, left + 7, top + 39 + index * 12,
                     f'{label}  +{value}', (132, 206, 195))


def draw_drag_icon(icon, x, y):
    p2d.SDL_SetTextureAlphaMod(icon.texture, 155)
    try:
        icon.draw(x * SCALE, WINDOW_HEIGHT - y * SCALE, 30 * SCALE, 30 * SCALE)
    finally:
        p2d.SDL_SetTextureAlphaMod(icon.texture, 255)
