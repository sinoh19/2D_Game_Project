"""T opens a paused field workbench that consumes two bag rings for one result."""
import pico2d as p2d

from game import drawing
from game.audio import play_sound
from game.config import NATIVE_HEIGHT, SCALE
from game.items import Accessory, ITEMS, combine_rings
from game.loot_ui import GOLD, draw_item_tooltip, panel, slot_bounds

PANEL = (76, 38, 564, 325)
CLOSE = (534, 46, 555, 68)
BAG_SLOTS = tuple(slot_bounds(104, 180, 5, index) for index in range(10))
MATERIALS = ((118, 91, 166, 139), (230, 91, 278, 139))
FUSE = (357, 236, 535, 269)
IVORY = (240, 231, 207)


class RingFusion:
    def __init__(self, field):
        self.field = field
        self.is_open = False
        self.selected = []
        self.pointer = None
        self.cursor = 0
        self.message = ''
        self.held = set()

    def open(self):
        self.field.inventory.close()
        self.field.keys.clear()
        self.is_open = True
        self.selected = []
        self.pointer = None
        self.cursor = 0
        self.held = {p2d.SDLK_t}
        self.message = '가방에서 합성할 반지 두 개를 선택하세요.'

    def close(self):
        self.is_open = False
        self.selected = []
        self.pointer = None
        self.field.keys.clear()

    def ring(self, index):
        item = ITEMS.get(self.field.chests.bag[index])
        return item if isinstance(item, Accessory) else None

    def preview(self):
        if len(self.selected) != 2:
            return None
        first, second = (self.ring(index) for index in self.selected)
        return combine_rings(first, second) if first is not None and second is not None else None

    def select(self, index):
        self.cursor = index
        if index in self.selected:
            self.selected.remove(index)
        elif self.ring(index) is None:
            self.message = '가방에 있는 반지만 재료로 사용할 수 있습니다.'
            return
        elif len(self.selected) >= 2:
            self.message = '선택한 반지를 다시 눌러 해제할 수 있습니다.'
            return
        else:
            self.selected.append(index)
        self.message = ('서로 다른 능력치도 유지됩니다. 같은 능력치는 더해집니다.'
                        if len(self.selected) == 2 else '두 번째 반지를 선택하세요.'
                        if self.selected else '가방에서 합성할 반지 두 개를 선택하세요.')

    def fuse(self):
        result = self.preview()
        if result is None:
            self.message = '반지 두 개를 선택해 주세요.'
            return
        first, second = self.selected
        chests = self.field.chests
        # Consume the two selected instances only; the equipped ring is never a source.
        chests.bag[first], chests.bag_counts[first] = result.id, 1
        chests.bag[second], chests.bag_counts[second] = None, 0
        self.selected = []
        self.field.save()
        play_sound(self.field.app, 'item')
        self.message = '합성 완료 · ' + ' / '.join(f'{name} +{value}' for name, value in result.stats)

    def handle_event(self, event):
        if event.type == p2d.SDL_KEYUP:
            self.field.keys.discard(event.key)
            self.held.discard(event.key)
        elif event.type == p2d.SDL_WINDOWEVENT and getattr(event, 'event', None) == p2d.SDL_WINDOWEVENT_FOCUS_LOST:
            self.field.keys.clear()
            self.held.clear()
            self.pointer = None
        elif event.type == p2d.SDL_KEYDOWN and not getattr(event, 'repeat', False):
            if event.key in self.held:
                return
            self.held.add(event.key)
            if event.key in (p2d.SDLK_t, p2d.SDLK_ESCAPE):
                self.close()
            elif event.key in (p2d.SDLK_LEFT, p2d.SDLK_RIGHT, p2d.SDLK_UP, p2d.SDLK_DOWN):
                step = {p2d.SDLK_LEFT: -1, p2d.SDLK_RIGHT: 1,
                        p2d.SDLK_UP: -5, p2d.SDLK_DOWN: 5}[event.key]
                self.cursor = (self.cursor + step) % 10
                self.pointer = None
            elif event.key == p2d.SDLK_SPACE:
                self.select(self.cursor)
            elif event.key == p2d.SDLK_RETURN:
                self.fuse()
        elif event.type in (p2d.SDL_MOUSEMOTION, p2d.SDL_MOUSEBUTTONDOWN):
            self.pointer = (event.x / SCALE, event.y / SCALE)
            if event.type != p2d.SDL_MOUSEBUTTONDOWN or event.button != p2d.SDL_BUTTON_LEFT:
                return
            if drawing.contains(CLOSE, *self.pointer):
                self.close()
            elif drawing.contains(FUSE, *self.pointer):
                self.fuse()
            else:
                for index, bounds in enumerate(BAG_SLOTS):
                    if drawing.contains(bounds, *self.pointer):
                        self.select(index)
                        return
                for index, bounds in enumerate(MATERIALS):
                    if index < len(self.selected) and drawing.contains(bounds, *self.pointer):
                        self.select(self.selected[index])
                        return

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
            panel(bounds, (19, 20, 28), GOLD if number < len(self.selected) else (77, 73, 82))
            left, top, right, bottom = bounds
            if number < len(self.selected):
                self.icon(self.ring(self.selected[number]), (left + right) / 2, (top + bottom) / 2)
            else:
                self.text((left + right) / 2, top + 29, str(number + 1), (112, 106, 109), centered=True)
        self.text(198, 122, '+', GOLD, centered=True)
        self.text(104, 164, '가방의 반지 · 장착 중인 반지는 제외', width=220, compact=True)
        hover = None
        for index, bounds in enumerate(BAG_SLOTS):
            ring = self.ring(index)
            highlighted = (drawing.contains(bounds, *self.pointer) if self.pointer is not None
                           else index == self.cursor)
            panel(bounds, (50, 38, 34) if index in self.selected else (17, 19, 27),
                  GOLD if highlighted or index in self.selected else (63, 62, 73))
            left, top, right, bottom = bounds
            if ring is not None:
                self.icon(ring, (left + right) / 2, (top + bottom) / 2, 30)
                if highlighted and self.pointer is not None:
                    hover = ring
            if index in self.selected:
                self.text(left + 3, top + 11, str(self.selected.index(index) + 1), GOLD, width=12)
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
        self.text(96, 309, '클릭 / Space 선택 · Enter 합성 · 재료 2개 소모', width=448, compact=True)
        if hover is not None:
            draw_item_tooltip(self.field.app.resources, hover, self.pointer)
