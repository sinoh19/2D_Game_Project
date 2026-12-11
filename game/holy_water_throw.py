"""One illustrated throw pose, emphasized by the shared battle camera."""
import math

import pico2d as p2d

from game import drawing
from game.config import ASSETS, NATIVE_HEIGHT, SCALE


class HolyWaterThrow:
    IMPACT_TIME = .75
    RELEASE_TIME = .34
    POSE_END = 1.02

    def __init__(self):
        self.pose = p2d.load_image(str(ASSETS / 'dungeon/character/holy-water-throw.png'))
        self.bottle = p2d.load_image(str(ASSETS / 'dungeon/items/holy-water.png'))

    def age(self, battle):
        return battle.item_action.elapsed + self.IMPACT_TIME

    def strength(self, battle):
        if battle.item_action is None:
            return 0.0
        age = self.age(battle)
        if age < .18:
            progress = max(0.0, age / .18)
        else:
            progress = max(0.0, min(1.0, (self.POSE_END - age) / .27))
        return progress * progress * (3 - 2 * progress)

    def draw_pose(self, battle, zoom, feet):
        if battle.item_action is None or self.age(battle) >= self.POSE_END:
            return False
        # Native 80x80 cell, common ground at row 76. No dash or return motion.
        x, y = battle.zoom_point(battle.player_x, feet - 36 * 2, zoom)
        self.pose.draw(round(x * SCALE), round((NATIVE_HEIGHT - y) * SCALE),
                       round(160 * zoom * SCALE), round(160 * zoom * SCALE))
        return True

    def draw_effect(self, battle, zoom, feet):
        if battle.item_action is None:
            return
        age = self.age(battle)
        target = battle.item_action.actor
        target_x = battle.enemy_x(target)
        target_y = battle.enemy_light_y(target)
        if age < self.IMPACT_TIME:
            progress = max(0.0, (age - self.RELEASE_TIME) / (self.IMPACT_TIME - self.RELEASE_TIME))
            # The approved PixelLab hand/bottle location in the padded native cell.
            # Use the actual item both before release and throughout its flight.
            start_x, start_y = battle.player_x + 60, feet - 60
            x = start_x + (target_x - start_x) * progress
            y = start_y + (target_y - start_y) * progress - 35 * math.sin(math.pi * progress)
            x, y = battle.zoom_point(x, y, zoom)
            self.bottle.composite_draw(-progress * math.tau, '', round(x * SCALE),
                                       round((NATIVE_HEIGHT - y) * SCALE),
                                       round(self.bottle.w * 2 * zoom * SCALE),
                                       round(self.bottle.h * 2 * zoom * SCALE))
        impact_age = age - self.IMPACT_TIME
        if 0 <= impact_age < .28:
            fade = 1 - impact_age / .28
            # Sparse pale-blue droplets and a white center, on the logical grid.
            for index in range(10):
                angle = index * math.tau / 10
                radius = 6 + impact_age * 115
                x, y = battle.zoom_point(target_x + math.cos(angle) * radius,
                                          target_y + math.sin(angle) * radius * .75, zoom)
                size = max(1, round(3 * fade)) * zoom
                drawing.rectangle((x, y, x + size, y + size), (164, 212, 231), filled=True)
            if impact_age < .07:
                x, y = battle.zoom_point(target_x - 5, target_y - 6, zoom)
                drawing.rectangle((x, y, x + 10 * zoom, y + 12 * zoom),
                                  (231, 246, 247), filled=True)
