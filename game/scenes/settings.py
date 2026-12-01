import pico2d as p2d
from game.config import SCALE, RESOLUTIONS
from game import drawing


class SettingsScene:
    TOGGLE = (168, 63, 472, 90)
    RESOLUTION_BUTTONS = tuple((168, 96 + i * 29, 472, 121 + i * 29)
                               for i in range(3))
    SOUND_ROWS = ((168, 188, 472, 225), (168, 235, 472, 272))
    TRACK_LEFT, TRACK_RIGHT = 190, 450
    BACK = (168, 297, 472, 327)

    def __init__(self, app, previous):
        self.app, self.previous = app, previous
        self.selected = 1 + RESOLUTIONS.index(app.resolution)
        self.dragging = None
        self.volume_dirty = False
        self.save_delay = 0.0

    def persist_volumes(self):
        if self.volume_dirty:
            audio = self.app.audio
            self.app.storage.save_sound_volumes(audio.sfx_volume, audio.bgm_volume)
            self.volume_dirty = False

    def leave(self):
        self.persist_volumes()
        self.app.scene = self.previous

    def volume(self, row):
        return self.app.audio.sfx_volume if row == 0 else self.app.audio.bgm_volume

    def change_volume(self, row, value):
        value = max(0, min(100, round(value)))
        if value == self.volume(row):
            return
        self.app.audio.set_volumes(**({'sfx': value} if row == 0 else {'bgm': value}))
        self.volume_dirty = True
        self.save_delay = .25

    def drag_volume(self, row, x):
        self.change_volume(row, (x - self.TRACK_LEFT) * 100 / (self.TRACK_RIGHT - self.TRACK_LEFT))

    def activate(self, index):
        if index == 0:
            self.app.animation = not self.app.animation
            self.app.storage.save_settings(self.app.animation)
        elif 1 <= index <= 3:
            self.app.set_resolution(RESOLUTIONS[index - 1])
        elif index in (4, 5):
            row = index - 4
            self.change_volume(row, self.volume(row) + 5)
        else:
            self.leave()

    def handle_event(self, event):
        bounds_list = (self.TOGGLE, *self.RESOLUTION_BUTTONS, *self.SOUND_ROWS, self.BACK)
        if event.type == p2d.SDL_KEYDOWN:
            if event.key == p2d.SDLK_ESCAPE:
                self.leave()
            elif event.key in (p2d.SDLK_DOWN, p2d.SDLK_s):
                self.selected = (self.selected + 1) % len(bounds_list)
            elif event.key in (p2d.SDLK_UP, p2d.SDLK_w):
                self.selected = (self.selected - 1) % len(bounds_list)
            elif self.selected in (4, 5) and event.key in (p2d.SDLK_LEFT, p2d.SDLK_RIGHT):
                row = self.selected - 4
                self.change_volume(row, self.volume(row) + (-5 if event.key == p2d.SDLK_LEFT else 5))
            elif event.key in (p2d.SDLK_RETURN, p2d.SDLK_SPACE):
                self.activate(self.selected)
        elif event.type == p2d.SDL_MOUSEBUTTONUP and event.button == p2d.SDL_BUTTON_LEFT:
            if self.dragging is not None:
                self.drag_volume(self.dragging, event.x / SCALE)
                self.dragging = None
                self.persist_volumes()
        elif event.type in (p2d.SDL_MOUSEMOTION, p2d.SDL_MOUSEBUTTONDOWN):
            x, y = event.x / SCALE, event.y / SCALE
            if self.dragging is not None:
                self.drag_volume(self.dragging, x)
                return
            index = next((i for i, bounds in enumerate(bounds_list)
                          if drawing.contains(bounds, x, y)), None)
            if index is not None:
                self.selected = index
                if event.type == p2d.SDL_MOUSEBUTTONDOWN and event.button == p2d.SDL_BUTTON_LEFT:
                    if index in (4, 5):
                        row = index - 4
                        if y >= self.SOUND_ROWS[row][1] + 17:
                            self.dragging = row
                            self.drag_volume(row, x)
                    else:
                        self.activate(index)
        elif (event.type == p2d.SDL_WINDOWEVENT
              and getattr(event, 'event', None) == p2d.SDL_WINDOWEVENT_FOCUS_LOST):
            self.dragging = None
            self.persist_volumes()

    def update(self, dt):
        from game.scenes.title import TitleScene
        if isinstance(self.previous, TitleScene):
            self.previous.update(dt)
        if self.volume_dirty and self.dragging is None:
            self.save_delay = max(0.0, self.save_delay - dt)
            if self.save_delay == 0:
                self.persist_volumes()

    def save(self):
        self.persist_volumes()
        if hasattr(self.previous, 'save'):
            self.previous.save()

    def draw(self):
        self.previous.draw()
        drawing.black_overlay(.5)
        drawing.rectangle((148, 24, 492, 340), (17, 23, 33), filled=True)
        drawing.rectangle((148, 24, 492, 340), (159, 119, 62))
        drawing.text(self.app.resources.heading, 290, 49, '설정')
        labels = [('배경 애니메이션: 켜짐' if self.app.animation else '배경 애니메이션: 꺼짐'),
                  *(f'{w} × {h}' + ('  · 적용 중' if (w, h) == self.app.resolution else '')
                    for w, h in RESOLUTIONS)]
        for index, (bounds, label) in enumerate(zip((self.TOGGLE, *self.RESOLUTION_BUTTONS), labels)):
            self.draw_button(index, bounds, label)
        for row, bounds in enumerate(self.SOUND_ROWS):
            active = self.selected == row + 4
            drawing.rectangle(bounds, (50, 39, 30) if active else (27, 30, 42), filled=True)
            drawing.rectangle(bounds, (220, 180, 107) if active else (113, 91, 65))
            value = self.volume(row)
            drawing.text(self.app.resources.small, 179, bounds[1] + 12,
                         '효과음' if row == 0 else '배경음')
            label = f'{value}%'
            width = self.app.resources.small.measure(label)[0]
            drawing.text(self.app.resources.small, 460 - width, bounds[1] + 12, label)
            y = bounds[1] + 25
            x = round(self.TRACK_LEFT + (self.TRACK_RIGHT - self.TRACK_LEFT) * value / 100)
            drawing.rectangle((self.TRACK_LEFT, y - 2, self.TRACK_RIGHT, y + 2), (11, 15, 23), filled=True)
            drawing.rectangle((self.TRACK_LEFT, y - 2, x, y + 2), (173, 133, 73), filled=True)
            drawing.rectangle((x - 3, y - 5, x + 3, y + 5), (232, 203, 143), filled=True)
        drawing.text(self.app.resources.compact, 183, 286, '← → 음량 조절 · 막대를 드래그')
        self.draw_button(6, self.BACK, '돌아가기')

    def draw_button(self, index, bounds, label):
        active = index == self.selected
        drawing.rectangle(bounds, (50, 39, 30) if active else (27, 30, 42), filled=True)
        drawing.rectangle(bounds, (220, 180, 107) if active else (113, 91, 65))
        width = self.app.resources.small.measure(label)[0]
        drawing.text(self.app.resources.small, 320 - width / 2,
                     (bounds[1] + bounds[3]) / 2 + 4, label)
