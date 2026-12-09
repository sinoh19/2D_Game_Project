"""A perched skeletal guide that awakens on interaction, then follows."""
import math

import pico2d as p2d

from game import drawing
from game.config import ASSETS, NATIVE_WIDTH, WINDOW_HEIGHT
from game.pixel_style import simplify


class TutorialBird:
    FRAME_SIZE = 64
    WAKE_FRAMES = 17
    WAKE_COLUMNS = 5
    WAKE_FPS = 12
    SHAKE_SECONDS = .35
    FLY_FRAMES = 9
    FLY_COLUMNS = 3
    FPS = 24
    DRAW_SCALE = .5
    # At half size, four source pixels become the field's two-pixel grid.
    PIXEL_BLOCK = 4
    PERCH_FEET_ROW = 52
    FOLLOW_DISTANCE = 30
    FOLLOW_HEIGHT = 58
    FOLLOW_RATE = 7
    JOIN_RATE = 2.5
    JOIN_SECONDS = 1.6

    def __init__(self, field):
        self.field = field
        self.map_id = field.layout.get('mapId', 'dungeon_01')
        self.elapsed = 0.0
        self.join_elapsed = self.JOIN_SECONDS
        spec = field.layout.get('tutorialBird')
        self.state = 'hidden'
        if spec is None:
            return
        self.home_x, self.home_feet = spec['x'], spec['y']
        folder = ASSETS / 'dungeon' / 'companions'
        self.wake_sheet = simplify(p2d.load_image(str(folder / 'skeleton-bird-awaken.png')),
                                   block=self.PIXEL_BLOCK)
        self.fly_sheet = simplify(p2d.load_image(str(folder / 'skeleton-bird-hover.png')),
                                  block=self.PIXEL_BLOCK)
        data = field.app.storage.read('tutorial-bird.json', {}) if not field.new_game else {}
        self.state = ('following' if field.layout.get('birdStartsFollowing')
                      or data.get('scene') == self.map_id and data.get('activated') else 'perched')
        self.reset()

    def target(self):
        player = self.field.player
        x = player.x - player.facing * self.FOLLOW_DISTANCE
        y = player.y - self.FOLLOW_HEIGHT
        return (max(16, min(self.field.width - 16, x)),
                max(16, min(self.field.layout['height'] - 16, y)))

    def reset(self):
        if self.state == 'hidden':
            return
        if self.state in ('shaking', 'awakening', 'hovering', 'following'):
            self.state = 'following'
            self.x, self.y = self.target()
            self.facing = self.field.player.facing
            self.join_elapsed = self.JOIN_SECONDS
        else:
            self.x = self.home_x
            # Anchor the visible bone toes after the block treatment, ignoring
            # the black outline beneath them that blends into the background.
            self.y = self.home_feet - (self.PERCH_FEET_ROW - self.FRAME_SIZE / 2) * self.DRAW_SCALE
            self.facing = 1
        self.elapsed = 0.0

    def nearby(self):
        player = self.field.player
        return (self.state == 'perched' and player.grounded
                and abs(player.x - self.home_x) <= 52
                and abs(player.y - self.home_feet) <= 44)

    def interact(self):
        if not self.nearby():
            return False
        self.field.keys.clear()
        self.field.player.moving = False
        self.field.dialogue.open(self.begin_awakening, self.begin_following)
        return True

    def begin_awakening(self):
        from game.audio import play_sound
        play_sound(self.field.app, 'stone')
        self.state = 'shaking'
        self.elapsed = 0.0
        self.save()

    def begin_following(self):
        if self.state != 'hovering':
            return
        self.state = 'following'
        self.elapsed = 0.0
        self.join_elapsed = 0.0
        self.save()

    def save(self):
        if self.state != 'hidden':
            self.field.app.storage.write('tutorial-bird.json', {
                'scene': self.map_id, 'activated': self.state in ('shaking', 'awakening', 'hovering', 'following')})

    def update(self, dt):
        if self.state in ('hidden', 'perched'):
            return
        dt = max(0.0, dt)
        self.elapsed += dt
        if self.state == 'shaking':
            if self.elapsed >= self.SHAKE_SECONDS:
                self.state = 'awakening'
                self.elapsed = 0.0
            return
        if self.state == 'awakening':
            if self.elapsed >= self.WAKE_FRAMES / self.WAKE_FPS:
                self.state = 'hovering'
                self.elapsed = 0.0
            return
        if self.state == 'hovering':
            # Dialogue holds the bird above its pedestal; only wingbeats advance.
            return
        target_x, target_y = self.target()
        self.facing = self.field.player.facing
        if math.hypot(target_x - self.x, target_y - self.y) > 160:
            self.reset()
            return
        # Only the initial approach is slower; regular following stays responsive.
        self.join_elapsed = min(self.JOIN_SECONDS, self.join_elapsed + dt)
        rate = self.JOIN_RATE if self.join_elapsed < self.JOIN_SECONDS else self.FOLLOW_RATE
        blend = 1 - math.exp(-rate * dt)
        self.x += (target_x - self.x) * blend
        self.y += (target_y - self.y) * blend

    def draw(self, camera):
        if self.state == 'hidden':
            return
        size = self.FRAME_SIZE * self.DRAW_SCALE
        if self.x + size / 2 < camera or self.x - size / 2 > camera + self.field.view_width:
            return
        if self.state in ('hovering', 'following'):
            sheet, columns = self.fly_sheet, self.FLY_COLUMNS
            frame = int(self.elapsed * self.FPS) % self.FLY_FRAMES
        else:
            sheet, columns = self.wake_sheet, self.WAKE_COLUMNS
            frame = min(self.WAKE_FRAMES - 1, int(self.elapsed * self.WAKE_FPS)) if self.state == 'awakening' else 0
        scale = self.field.assets.scale
        shake_x = (1 if int(self.elapsed * 30) % 2 else -1) if self.state == 'shaking' else 0
        sheet.clip_composite_draw(
            (frame % columns) * self.FRAME_SIZE,
            sheet.h - (frame // columns + 1) * self.FRAME_SIZE,
            self.FRAME_SIZE, self.FRAME_SIZE, 0, 'h' if self.facing < 0 else '',
            round((self.x + shake_x - camera) * scale), round(WINDOW_HEIGHT - self.y * scale),
            round(size * scale), round(size * scale))

    def draw_hint(self, camera):
        if not self.nearby():
            return False
        font = self.field.app.resources.small
        width, height = font.measure('F')
        x = max(5, min(NATIVE_WIDTH - width - 5, round(self.x - camera - width / 2)))
        y = max(30, round(self.home_feet - 38))
        drawing.rectangle((x - 5, y - height // 2 - 3, x + width + 4, y + height // 2 + 2),
                          (20, 19, 22), filled=True)
        drawing.text(font, x, y, 'F')
        return True
