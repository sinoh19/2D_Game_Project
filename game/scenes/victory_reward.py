"""Frozen-field reward cards, followed by the existing return fade."""
import pico2d as p2d

from game import drawing
from game.audio import play_sound
from game.config import NATIVE_HEIGHT, SCALE
from game.items import Equipment, ITEMS, POTION
from game.loot_ui import GOLD, panel

CARDS = tuple((72 + i * 172, 108, 224 + i * 172, 258) for i in range(3))
IVORY = (240, 231, 207)


class VictoryRewardScene:
    def __init__(self, app, field):
        self.app, self.field = app, field
        self.rewards = field.chests.victory_rewards
        self.selected = 0
        self.elapsed = 0.0
        self.claimed = False
        field.keys.clear()

    def update(self, dt):
        self.elapsed += max(0.0, dt)

    def save(self):
        self.field.save()

    def choose(self, index):
        if self.claimed or self.elapsed < .25 or not 0 <= index < len(self.rewards):
            return
        reward = self.rewards[index]
        item_id, count = reward['item'], reward['count']
        # Settle once, and save the selected item and cleared pending choice together.
        self.claimed = True
        stored = self.field.chests.add_to_bag(item_id, count)
        if not stored:
            for _ in range(count):
                self.field.drop_item(item_id)
        self.field.chests.victory_rewards = None
        self.field.map_notice = (f'전투 보상 · {ITEMS[item_id].name} ×{count}'
                                 + ('' if stored else ' · 가방이 가득 차 발밑에 놓았습니다.'))
        self.field.map_notice_time = 3.0
        self.field.save()
        play_sound(self.app, 'loot')
        from game.scenes.melee_exit import MeleeExitScene
        self.app.scene = MeleeExitScene(self.app, self, self.field)

    def handle_event(self, event):
        if self.claimed or self.elapsed < .25:
            return
        if event.type == p2d.SDL_KEYDOWN and not getattr(event, 'repeat', False):
            if event.key in (p2d.SDLK_1, p2d.SDLK_2, p2d.SDLK_3):
                self.choose(event.key - p2d.SDLK_1)
            elif event.key in (p2d.SDLK_LEFT, p2d.SDLK_a):
                self.selected = (self.selected - 1) % 3
            elif event.key in (p2d.SDLK_RIGHT, p2d.SDLK_d):
                self.selected = (self.selected + 1) % 3
            elif event.key in (p2d.SDLK_RETURN, p2d.SDLK_SPACE):
                self.choose(self.selected)
        elif event.type in (p2d.SDL_MOUSEMOTION, p2d.SDL_MOUSEBUTTONDOWN):
            index = next((i for i, bounds in enumerate(CARDS)
                          if drawing.contains(bounds, event.x / SCALE, event.y / SCALE)), None)
            if index is not None:
                self.selected = index
                if event.type == p2d.SDL_MOUSEBUTTONDOWN and event.button == p2d.SDL_BUTTON_LEFT:
                    self.choose(index)

    @staticmethod
    def centered(font, x, y, label, color=IVORY, width=144):
        measured = min(width, font.measure(label)[0])
        font.draw(round((x - measured / 2) * SCALE), round((NATIVE_HEIGHT - y) * SCALE),
                  label, color, max_width=width)

    def draw(self):
        self.field.draw()
        drawing.black_overlay(.78)
        panel((48, 46, 592, 314), (21, 22, 31), GOLD)
        drawing.rectangle((53, 51, 587, 309), (64, 58, 62))
        resources = self.app.resources
        self.centered(resources.heading, 320, 77, '전투 승리', GOLD, width=300)
        self.centered(resources.small, 320, 96, '보상을 하나 선택하세요', width=300)
        for index, (bounds, reward) in enumerate(zip(CARDS, self.rewards)):
            left, top, right, bottom = bounds
            center = (left + right) / 2
            selected = index == self.selected
            item_id, count = reward['item'], reward['count']
            item = ITEMS[item_id]
            panel(bounds, (48, 37, 33) if selected else (29, 29, 40),
                  (235, 196, 123) if selected else (99, 84, 68))
            if selected:
                drawing.rectangle((left + 3, top + 3, right - 3, bottom - 3), GOLD)
            self.centered(resources.small, center, top + 20, str(index + 1), GOLD)
            self.field.chests.icons[item_id].draw(round(center * SCALE),
                                                round((NATIVE_HEIGHT - 161) * SCALE),
                                                42 * SCALE, 42 * SCALE)
            self.centered(resources.small, center, 200, item.name)
            self.centered(resources.small, center, 218, f'×{count}', GOLD)
            if isinstance(item, Equipment):
                detail = ' · '.join(f'{label} +{value}' for label, value in item.stats)
            else:
                detail = '한 개당 HP +10' if item_id == POTION else '선택한 적에게 고정 피해 30'
            self.centered(resources.compact, center, 240, detail, (179, 198, 186), width=136)
        self.centered(resources.compact, 320, 282,
                      '클릭 / 1·2·3 선택 · ← → 이동 / Enter 확인', width=490)
        item_id = self.rewards[self.selected]['item']
        note = ('가방이 가득 차면 선택한 보상을 발밑에 놓습니다.'
                if not self.field.chests.can_add(item_id) else '선택한 보상만 획득합니다.')
        self.centered(resources.compact, 320, 301, note, (162, 156, 151), width=490)
