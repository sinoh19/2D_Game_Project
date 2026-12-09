"""Fade out of the field, show completion and continue to the next stage."""
import pico2d as p2d

from game import drawing
from game.config import NATIVE_WIDTH, NATIVE_HEIGHT, SCALE

FADE_OUT_SECONDS = .45
BLACK_SECONDS = .15
FADE_IN_SECONDS = .35
READY_SECONDS = FADE_OUT_SECONDS + BLACK_SECONDS + FADE_IN_SECONDS
CONTINUE_BUTTON = (220, 239, 420, 278)


class StageEndScene:
    def __init__(self, app, field=None, *, next_scene_factory=None):
        self.app = app
        self.field = field
        self.elapsed = 0.0
        self.hovered = False
        if next_scene_factory is None and field is not None and field.layout.get('nextStage'):
            next_scene_factory = lambda app, source: app.next_stage(source)
        self.next_scene_factory = next_scene_factory
        self.stage_complete = (field is not None and field.layout.get('stageNumber', 0) > 0
                               and not any(actor.hp > 0 for actor in field.liches))
        self.tutorial_complete = field is not None and field.tutorial.can_finish
        if self.tutorial_complete:
            field.tutorial.finish()
        self.save()

    def update(self, dt):
        self.elapsed += max(0.0, dt)

    def save(self):
        if self.field is not None:
            self.field.save()

    def continue_journey(self):
        if self.elapsed < READY_SECONDS:
            return
        self.save()
        if (self.stage_complete or self.tutorial_complete) and self.next_scene_factory is not None:
            self.app.scene = self.next_scene_factory(self.app, self.field)
        else:
            self.app.show_title()

    def handle_event(self, event):
        if event.type == p2d.SDL_KEYDOWN:
            if event.key in (p2d.SDLK_RETURN, p2d.SDLK_SPACE):
                self.continue_journey()
            elif event.key == p2d.SDLK_ESCAPE:
                self.app.show_title()
        elif event.type in (p2d.SDL_MOUSEMOTION, p2d.SDL_MOUSEBUTTONDOWN):
            self.hovered = drawing.contains(CONTINUE_BUTTON, event.x / SCALE, event.y / SCALE)
            if (self.hovered and event.type == p2d.SDL_MOUSEBUTTONDOWN
                    and event.button == p2d.SDL_BUTTON_LEFT):
                self.continue_journey()

    def centered(self, font, y, label, color):
        width = font.measure(label)[0]
        drawing.text(font, (NATIVE_WIDTH - width) / 2, y, label, color)

    def draw(self):
        if self.field is not None and self.elapsed < FADE_OUT_SECONDS:
            self.field.draw()
            drawing.black_overlay(self.elapsed / FADE_OUT_SECONDS)
            return
        drawing.rectangle((0, 0, NATIVE_WIDTH - 1, NATIVE_HEIGHT - 1),
                          (0, 0, 0), filled=True)
        if not (self.tutorial_complete or self.stage_complete) or self.elapsed < FADE_OUT_SECONDS + BLACK_SECONDS:
            return
        drawing.rectangle((142, 73, 498, 296), (18, 20, 29), filled=True)
        drawing.rectangle((142, 73, 498, 296), (174, 134, 81))
        drawing.rectangle((149, 80, 491, 289), (62, 58, 68))
        self.centered(self.app.resources.small, 108,
                      self.field.layout.get('name', '용병의 여정'), (170, 153, 129))
        self.centered(self.app.resources.heading, 151,
                      f'스테이지 {self.field.layout["stageNumber"]} 완료'
                      if self.stage_complete else '튜토리얼 완료', (231, 196, 128))
        drawing.rectangle((195, 172, 445, 173), (112, 88, 62), filled=True)
        drawing.rectangle(CONTINUE_BUTTON, (61, 46, 33) if self.hovered else (29, 31, 43), filled=True)
        drawing.rectangle(CONTINUE_BUTTON, (224, 189, 121) if self.hovered else (145, 116, 77))
        label = '다음 구역으로' if self.next_scene_factory is not None else '메인 화면으로'
        self.centered(self.app.resources.normal, 264, label, (240, 231, 207))
        self.centered(self.app.resources.small, 322, 'Enter / Space · 계속', (153, 151, 163))
        progress = (self.elapsed - FADE_OUT_SECONDS - BLACK_SECONDS) / FADE_IN_SECONDS
        drawing.black_overlay(1 - min(1.0, progress))
