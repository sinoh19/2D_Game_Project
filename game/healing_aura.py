import ctypes
import math
from random import Random

import pico2d as p2d
from pico2d import pico2d as backend

from game import drawing


class HealingAura:
    DURATION = 1.85

    def __init__(self):
        self.elapsed = None
        randomizer = Random(27)
        self.particles = [(randomizer.uniform(-15, 15), randomizer.random(),
                           randomizer.uniform(.8, 1.3)) for _ in range(32)]

    def start(self):
        self.elapsed = 0.0

    def update(self, dt):
        if self.elapsed is not None:
            self.elapsed += max(0.0, dt)
            if self.elapsed >= self.DURATION:
                self.elapsed = None

    def shapes(self):
        if self.elapsed is None:
            return []
        progress = self.elapsed / self.DURATION
        strength = math.sin(math.pi * progress) ** .65
        shapes = []
        for radius in range(18, 0, -1):
            shapes.append(((-radius, -2 - radius / 3, radius, 2.5 + radius / 3),
                           (255, 45, 56, int((2 + 18 - radius) * strength))))
        rise = 7 + 49.5 * progress
        for lane in range(9):
            for step in range(18):
                height = rise * step / 17
                sway = math.sin(height * 2 / 15 + lane * 1.7 - self.elapsed * 4) * 2
                left = (lane - 4) * 3.5 + sway
                shapes.append(((left, -height - 1, left + .5, -height + rise / 17),
                               (244, 40, 57, int(65 * strength))))
        for offset, phase, rate in self.particles:
            travel = (self.elapsed * rate / 1.5 + phase) % 1
            height = travel * (12.5 + progress * 50)
            left = offset + math.sin(travel * 7 + phase * 10) * 1.5
            alpha = int(220 * strength * math.sin(math.pi * travel))
            shapes.append(((left, -height, left + .5, -height + 2), (255, 78, 88, alpha)))
            if phase < .18:
                shapes.append(((left - .5, -height + .5, left + 1, -height + 1),
                               (255, 166, 153, alpha)))
        ring_y = -progress * 51
        for step in range(25):
            angle = math.pi * step / 24
            left = math.cos(angle) * 14.5
            top = ring_y + math.sin(angle) * 2.5
            shapes.append(((left, top, left + .5, top + .5),
                           (255, 80, 89, int(115 * strength))))
        return shapes

    def draw(self, x, feet, *, actor_scale=1.0, transform=None):
        if self.elapsed is None:
            return
        previous = ctypes.c_int()
        p2d.SDL_GetRenderDrawBlendMode(backend.renderer, ctypes.byref(previous))
        p2d.SDL_SetRenderDrawBlendMode(backend.renderer, p2d.SDL_BLENDMODE_BLEND)
        try:
            for bounds, color in self.shapes():
                if not color[3]:
                    continue
                left, top, right, bottom = bounds
                left, top = x + left * actor_scale, feet + top * actor_scale
                right, bottom = x + right * actor_scale, feet + bottom * actor_scale
                if transform is not None:
                    left, top = transform(left, top)
                    right, bottom = transform(right, bottom)
                drawing.rectangle((left, top, right, bottom), color, filled=True)
        finally:
            p2d.SDL_SetRenderDrawBlendMode(backend.renderer, previous.value)
