"""Paused fusion workbench for bag/equipped rings and drag-and-drop inventory."""
import pico2d as p2d

from game import drawing
from game.audio import play_sound
from game.config import NATIVE_HEIGHT, SCALE
from game.items import Accessory, ITEMS, combine_rings
from game.loot_ui import GOLD, draw_drag_icon, draw_item_tooltip, panel, slot_bounds, slots

PANEL = (76, 38, 564, 325)
CLOSE = (534, 46, 555, 68)
BAG_SLOTS = tuple(slot_bounds(104, 180, 5, index) for index in range(10))
MATERIALS = ((118, 91, 166, 139), (230, 91, 278, 139))
FUSE = (357, 236, 535, 269)
EQUIPPED = 10
EQUIPPED_SLOT = (286, 91, 330, 139)
IVORY = (240, 231, 207)


class RingFusion:
    def __init__(self, field):
        self.field = field
        self.is_open = False
        self.selected = [None, None]
        self.pointer = None
        self.cursor = 0
        self.message = ''
        self.held = set()
        self.press = None
        self.drag = None

    def open(self):
        self.field.inventory.close()
        self.field.keys.clear()
        self.is_open = True
        self.selected = [None, None]
        self.pointer = None
        self.cursor = 0
        self.held = {p2d.SDLK_t}
        self.press = self.drag = None
        self.message = '가방·장착 반지를 클릭하거나 재료 칸으로 드래그하세요.'

    def close(self):
        self.is_open = False
        self.selected = [None, None]
        self.pointer = None
        self.field.keys.clear()
        self.press = self.drag = None

    def ring(self, index):
        if index == EQUIPPED:
            item = self.field.player.accessory
            return item if isinstance(item, Accessory) else None
        if index is None:
            return None
        item = ITEMS.get(self.field.chests.bag[index])
        return item if isinstance(item, Accessory) else None

    def preview(self):
        if None in self.selected or self.selected[0] == self.selected[1]:
            return None
        first, second = (self.ring(index) for index in self.selected)
        return combine_rings(first, second) if first is not None and second is not None else None

    def select(self, index):
        self.cursor = index
        if index in self.selected:
            self.selected[self.selected.index(index)] = None
        elif self.ring(index) is None:
            self.message = '반지만 합성 재료로 사용할 수 있습니다.'
            return
        elif None not in self.selected:
            self.message = '선택한 반지를 다시 눌러 해제할 수 있습니다.'
            return
        else:
            self.selected[self.selected.index(None)] = index
        self.message = '합성 결과는 가방으로 들어갑니다. 장착 재료는 소모됩니다.'

    def set_material(self, ref, target):
        if self.ring(ref) is None:
            self.message = '반지만 합성 재료로 사용할 수 있습니다.'
            return
        if ref in self.selected:
            previous = self.selected.index(ref)
            self.selected[previous], self.selected[target] = self.selected[target], ref
        else:
            self.selected[target] = ref
        self.message = '재료를 밖으로 드래그하면 선택이 해제됩니다.'

    def remap(self, first, second):
        self.selected = [second if ref == first else first if ref == second else ref
                         for ref in self.selected]

    def move_item(self, source, target):
        if source == target:
            return True
        chests = self.field.chests
        if source == EQUIPPED or target == EQUIPPED:
            bag_index = target if source == EQUIPPED else source
            incoming = ITEMS.get(chests.bag[bag_index])
            equipped = self.field.player.accessory
            if incoming is not None and not isinstance(incoming, Accessory):
                self.message = '장신구 칸에는 반지만 놓을 수 있습니다.'
                return False
            self.field.player.accessory = incoming
            chests.bag[bag_index] = equipped.id if equipped is not None else None
            chests.bag_counts[bag_index] = 1 if equipped is not None else 0
        else:
            chests.move_bag_slot(source, target)
        self.remap(source, target)
        self.field.save()
        self.message = '아이템 위치를 옮겼습니다.'
        return True

    def fuse(self):
        result = self.preview()
        if result is None:
            self.message = '반지 두 개를 선택해 주세요.'
            return
        first, second = self.selected
        chests = self.field.chests
        # At least one input comes from the bag, so the result always has a free slot.
        destination = first if first != EQUIPPED else second
        for source in (first, second):
            if source == EQUIPPED:
                self.field.player.accessory = None
            else:
                chests.bag[source], chests.bag_counts[source] = None, 0
        chests.bag[destination], chests.bag_counts[destination] = result.id, 1
        self.selected = [None, None]
        self.press = self.drag = None
        self.field.save()
        play_sound(self.field.app, 'item')
        self.message = '가방에 합성 반지 획득 · ' + ' / '.join(f'{name} +{value}' for name, value in result.stats)

    def handle_event(self, event):
        if event.type == p2d.SDL_KEYUP:
            self.field.keys.discard(event.key)
            self.held.discard(event.key)
        elif event.type == p2d.SDL_WINDOWEVENT and getattr(event, 'event', None) == p2d.SDL_WINDOWEVENT_FOCUS_LOST:
            self.field.keys.clear()
            self.held.clear()
            self.pointer = None
            self.press = self.drag = None
        elif event.type == p2d.SDL_KEYDOWN and not getattr(event, 'repeat', False):
            if event.key in self.held:
                return
            self.held.add(event.key)
            self.press = self.drag = None
            if event.key in (p2d.SDLK_t, p2d.SDLK_ESCAPE):
                self.close()
            elif event.key in (p2d.SDLK_LEFT, p2d.SDLK_RIGHT, p2d.SDLK_UP, p2d.SDLK_DOWN):
                step = {p2d.SDLK_LEFT: -1, p2d.SDLK_RIGHT: 1,
                        p2d.SDLK_UP: -5, p2d.SDLK_DOWN: 5}[event.key]
                self.cursor = (self.cursor + step) % 11
                self.pointer = None
            elif event.key == p2d.SDLK_SPACE:
                self.select(self.cursor)
            elif event.key == p2d.SDLK_RETURN:
                self.fuse()
        elif event.type == p2d.SDL_MOUSEMOTION:
            self.pointer = (event.x / SCALE, event.y / SCALE)
            self.move_pointer()
        elif event.type == p2d.SDL_MOUSEBUTTONDOWN and event.button == p2d.SDL_BUTTON_LEFT:
            self.pointer = (event.x / SCALE, event.y / SCALE)
            if drawing.contains(CLOSE, *self.pointer):
                self.close()
            elif drawing.contains(FUSE, *self.pointer):
                self.fuse()
            else:
                source = self.source_at(*self.pointer)
                if source is not None:
                    kind, index = source
                    self.press = (kind, index, *self.pointer)
                    self.drag = None
        elif event.type == p2d.SDL_MOUSEBUTTONUP and event.button == p2d.SDL_BUTTON_LEFT:
            self.pointer = (event.x / SCALE, event.y / SCALE)
            self.release_pointer()

    @staticmethod
    def slot_at(bounds_list, x, y):
        return next((i for i, bounds in enumerate(bounds_list) if drawing.contains(bounds, x, y)), None)

    def source_at(self, x, y):
        material = self.slot_at(MATERIALS, x, y)
        if material is not None and self.selected[material] is not None:
            return 'material', material
        if drawing.contains(EQUIPPED_SLOT, x, y) and self.ring(EQUIPPED) is not None:
            return 'item', EQUIPPED
        bag_index = self.slot_at(BAG_SLOTS, x, y)
        if bag_index is not None and self.field.chests.bag[bag_index] is not None:
            return 'item', bag_index
        return None

    def pressed_ref(self):
        if self.press is None:
            return None
        kind, index = self.press[:2]
        return self.selected[index] if kind == 'material' else index

    def move_pointer(self):
        if self.press is None:
            return
        _, _, x, y = self.press
        if self.drag is not None or (self.pointer[0] - x)**2 + (self.pointer[1] - y)**2 >= 9:
            self.drag = self.pointer

    def release_pointer(self):
        if self.press is None:
            return
        self.move_pointer()
        kind, origin = self.press[:2]
        source = self.pressed_ref()
        dragging = self.drag is not None
        self.press = self.drag = None
        if source is None:
            return
        if not dragging:
            self.select(source)
            return
        material = self.slot_at(MATERIALS, *self.pointer)
        if material is not None:
            self.set_material(source, material)
            return
        target = self.slot_at(BAG_SLOTS, *self.pointer)
        if drawing.contains(EQUIPPED_SLOT, *self.pointer):
            target = EQUIPPED
        if target is not None:
            if self.move_item(source, target) and kind == 'material':
                # Remapping follows the actual item, then releases its reservation.
                if target in self.selected:
                    self.selected[self.selected.index(target)] = None
            return
        if kind == 'material':
            self.selected[origin] = None
            self.message = '재료 선택을 해제했습니다.'

    def text(self, x, y, label, color=IVORY, width=440, *, centered=False, compact=False):
        resources = self.field.app.resources
        font = resources.compact if compact else resources.small
        size = min(width, font.measure(label)[0])
        font.draw(round((x - size / 2 if centered else x) * SCALE),
                  round((NATIVE_HEIGHT - y) * SCALE), label, color, max_width=width)

    def icon(self, ring, x, y, size=36):
        self.field.chests.icons[ring.id].draw(round(x * SCALE), round((NATIVE_HEIGHT - y) * SCALE),
                                             size * SCALE, size * SCALE)

    def draw(self):
        drawing.black_overlay(.70)
        panel(PANEL, (23, 24, 33), GOLD)
        drawing.rectangle((81, 43, 559, 320), (70, 62, 65))
        self.text(96, 64, '반지 합성', GOLD)
        self.text(479, 63, 'T / ESC', width=90, centered=True, compact=True)
        panel(CLOSE, (42, 33, 35), (119, 94, 68))
        self.text(545, 62, '×', GOLD, width=20, centered=True)
        self.text(198, 82, '재료 반지', width=200, centered=True)
        for number, bounds in enumerate(MATERIALS):
            ring = self.ring(self.selected[number])
            panel(bounds, (19, 20, 28), GOLD if ring is not None else (77, 73, 82))
            left, top, right, bottom = bounds
            hidden = (self.drag is not None and self.press[:2] == ('material', number))
            if ring is not None and not hidden:
                self.icon(ring, (left + right) / 2, (top + bottom) / 2)
            else:
                self.text((left + right) / 2, top + 29, str(number + 1), (112, 106, 109), centered=True)
        self.text(198, 122, '+', GOLD, centered=True)
        self.text(308, 82, '장착', GOLD, width=44, centered=True, compact=True)
        equipped = self.ring(EQUIPPED)
        panel(EQUIPPED_SLOT, (37, 31, 36), GOLD if EQUIPPED in self.selected else (99, 83, 68))
        if equipped is not None and not (self.drag is not None and self.press[:2] == ('item', EQUIPPED)):
            self.icon(equipped, 308, 115, 32)
        self.text(104, 164, '가방 · 드래그로 이동 / 반지 장착', width=220, compact=True)
        hover = None
        visible_bag = self.field.chests.bag.copy()
        if self.drag is not None and self.press[0] == 'item' and self.press[1] != EQUIPPED:
            visible_bag[self.press[1]] = None
        slots(BAG_SLOTS, visible_bag, self.field.chests.icons, self.field.app.resources.small,
              counts=self.field.chests.bag_counts)
        for index, bounds in enumerate(BAG_SLOTS):
            highlighted = (drawing.contains(bounds, *self.pointer) if self.pointer is not None
                           else index == self.cursor)
            if highlighted or index in self.selected:
                drawing.rectangle(bounds, GOLD)
            left, top, right, bottom = bounds
            if highlighted and self.pointer is not None:
                hover = ITEMS.get(visible_bag[index])
            if index in self.selected:
                self.text(left + 3, top + 11, str(self.selected.index(index) + 1), GOLD, width=12)
        if EQUIPPED in self.selected:
            self.text(EQUIPPED_SLOT[0] + 3, EQUIPPED_SLOT[1] + 11,
                      str(self.selected.index(EQUIPPED) + 1), GOLD, width=12)
        if self.pointer is not None and self.drag is None:
            if drawing.contains(EQUIPPED_SLOT, *self.pointer):
                hover = equipped
            material = self.slot_at(MATERIALS, *self.pointer)
            if material is not None:
                hover = self.ring(self.selected[material])
        panel((344, 80, 548, 225), (28, 28, 39), (99, 83, 68))
        self.text(446, 97, '합성 결과', GOLD, centered=True)
        result = self.preview()
        if result is not None:
            self.icon(result, 446, 125, 34)
            self.text(446, 157, result.name, width=188, centered=True)
            for index, (label, value) in enumerate(result.stats):
                self.text(369, 174 + 14 * index, f'{label} +{value}', (147, 207, 184), width=160)
        else:
            self.text(446, 155, '반지 두 개를 선택하세요', (157, 151, 151), width=185, centered=True)
        panel(FUSE, (67, 48, 32) if result else (32, 32, 42), GOLD if result else (83, 76, 74))
        self.text(446, 258, '합성하기', GOLD if result else (135, 130, 132), centered=True)
        self.text(96, 287, self.message, GOLD, width=448, compact=True)
        self.text(96, 309, '클릭·드래그로 재료 등록 / 해제 · Enter 합성 · 결과는 가방으로', width=448, compact=True)
        if self.drag is not None:
            source = self.pressed_ref()
            item = self.ring(source) if source == EQUIPPED else ITEMS.get(self.field.chests.bag[source])
            if item is not None:
                item_id = item.id if hasattr(item, 'id') else self.field.chests.bag[source]
                draw_drag_icon(self.field.chests.icons[item_id], *self.drag)
        elif hover is not None:
            draw_item_tooltip(self.field.app.resources, hover, self.pointer)
