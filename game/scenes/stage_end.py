"""Fade out of the field and present the tutorial completion screen."""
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
        self.completion_sound_played = False
        # A future stage provides factory(app, field) to carry the expedition
        # forward. Until then, the only visible destination is the title.
        self.next_scene_factory = next_scene_factory
        self.tutorial_complete = field is not None and field.tutorial.can_finish
        if self.tutorial_complete:
            field.tutorial.finish()
        self.save()

    def update(self, dt):
        self.elapsed += max(0.0, dt)
        if (self.tutorial_complete and not self.completion_sound_played
                and self.elapsed >= FADE_OUT_SECONDS + BLACK_SECONDS):
            from game.audio import play_sound
            play_sound(self.app, 'complete')
            self.completion_sound_played = True

    def save(self):
        if self.field is not None:
            self.field.save()

    def continue_journey(self):
        if self.elapsed < READY_SECONDS:
            return
        self.save()
        if self.tutorial_complete and self.next_scene_factory is not None:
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
        if not self.tutorial_complete or self.elapsed < FADE_OUT_SECONDS + BLACK_SECONDS:
            return
        drawing.rectangle((142, 73, 498, 296), (18, 20, 29), filled=True)
        drawing.rectangle((142, 73, 498, 296), (174, 134, 81))
        drawing.rectangle((149, 80, 491, 289), (62, 58, 68))
        self.centered(self.app.resources.small, 108, '용병의 첫 여정', (170, 153, 129))
        self.centered(self.app.resources.heading, 151, '튜토리얼 완료', (231, 196, 128))
        drawing.rectangle((195, 172, 445, 173), (112, 88, 62), filled=True)
        self.centered(self.app.resources.normal, 200, '이곳에서의 수련을 마쳤습니다.', (235, 229, 215))
        self.centered(self.app.resources.small, 222, '여정은 계속됩니다.', (165, 163, 173))
        drawing.rectangle(CONTINUE_BUTTON, (61, 46, 33) if self.hovered else (29, 31, 43), filled=True)
        drawing.rectangle(CONTINUE_BUTTON, (224, 189, 121) if self.hovered else (145, 116, 77))
        label = '다음 구역으로' if self.next_scene_factory is not None else '메인 화면으로'
        self.centered(self.app.resources.normal, 264, label, (240, 231, 207))
        self.centered(self.app.resources.small, 322, 'Enter / Space · 계속', (153, 151, 163))
        progress = (self.elapsed - FADE_OUT_SECONDS - BLACK_SECONDS) / FADE_IN_SECONDS
        drawing.black_overlay(1 - min(1.0, progress))
