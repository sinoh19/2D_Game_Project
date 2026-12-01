"""Main-thread dungeon loading with a black screen and animated dot ring."""
import ctypes
import math
import time

import pico2d as p2d
from pico2d import pico2d as backend
from game import drawing
from game.config import NATIVE_WIDTH, NATIVE_HEIGHT


class LoadingScene:
    def __init__(self, app, factory):
        self.app = app
        self.factory = factory
        self.started = time.perf_counter()
        self.presented = False
        self.destination = None
        self.error = None
        self.last_pulse = 0.0

    def update(self, dt):
        if not self.presented or self.error:
            return
        if self.factory is not None:
            factory, self.factory = self.factory, None
            resources = self.app.resources
            previous = getattr(resources, 'loading_progress', None)
            resources.loading_progress = self.pulse
            try:
                self.destination = factory()
            except Exception as error:
                self.error = error
                print('Dungeon loading failed:', repr(error))
            finally:
                resources.loading_progress = previous
        if (self.destination is not None and self.app.running
                and time.perf_counter() - self.started >= .45):
            self.destination.on_enter()
            self.app.scene = self.destination

    def pulse(self):
        """Refresh between load stages; SDL stays on the rendering thread."""
        now = time.perf_counter()
        if now - self.last_pulse < 1 / 30:
            return
        self.last_pulse = now
        for event in p2d.get_events():
            if event.type == p2d.SDL_QUIT:
                self.app.running = False
        renderer = backend.renderer
        target = p2d.SDL_GetRenderTarget(renderer)
        sx, sy = ctypes.c_float(), ctypes.c_float()
        p2d.SDL_RenderGetScale(renderer, ctypes.byref(sx), ctypes.byref(sy))
        viewport = p2d.SDL_Rect()
        p2d.SDL_RenderGetViewport(renderer, ctypes.byref(viewport))
        try:
            self.app.begin_native_frame()
            self.draw()
            self.app.present()
        finally:
            p2d.SDL_SetRenderTarget(renderer, target)
            p2d.SDL_RenderSetScale(renderer, sx.value, sy.value)
            p2d.SDL_RenderSetViewport(renderer, ctypes.byref(viewport))

    def handle_event(self, event):
        if (self.error and event.type == p2d.SDL_KEYDOWN
                and event.key == p2d.SDLK_ESCAPE):
            self.app.show_title()

    def draw(self):
        drawing.rectangle((0, 0, NATIVE_WIDTH - 1, NATIVE_HEIGHT - 1),
                          (0, 0, 0), filled=True)
        center_x, center_y = NATIVE_WIDTH / 2, NATIVE_HEIGHT / 2
        phase = (time.perf_counter() - self.started) * 1.1
        for index in range(12):
            angle = index * math.tau / 12 - math.pi / 2
            age = (phase - index / 12) % 1
            shade = round(45 + 210 * (1 - age) ** 3)
            x = round(center_x + math.cos(angle) * 17)
            y = round(center_y + math.sin(angle) * 17)
            # Filled circles on the logical pixel grid.
            for dy in range(-2, 3):
                half = 2 if abs(dy) < 2 else 1
                drawing.rectangle((x - half, y + dy, x + half, y + dy),
                                  (shade, shade, shade), filled=True)
        if self.error:
            drawing.text(self.app.resources.small, 165, center_y + 48,
                         '던전을 불러오지 못했습니다. ESC: 메인 화면')
        self.presented = True
