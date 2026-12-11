"""Battle-only summoned skeleton and its shared-pivot pixel animation clips."""
import json
import pico2d as p2d
from game.config import ASSETS, NATIVE_HEIGHT, SCALE
from game.combat import Vitals


class SkeletonSoldier(Vitals):
    melee_name = '해골 병사'
    melee_attack_style = 'contact'
    melee_damage_type = 'physical'
    melee_home_x = 425
    melee_impact_time = .55
    melee_attack_duration = 1.05

    def __init__(self, summoner):
        super().__init__(max_hp=20)
        self.summoner = summoner
        self.x, self.y = summoner.x, summoner.y
        self.strength, self.agility = 8, 10
        self.intelligence, self.luck = 0, 0

    def roll_damage(self):
        return 5, False


class SkeletonArt:
    HIT_DURATION = .28
    GUARD_DURATION = .28
    DEATH_DURATION = .80
    SUMMON_DURATION = .60

    def __init__(self):
        folder = ASSETS / 'dungeon' / 'monsters' / 'skeleton'
        self.metadata = json.loads((folder / 'animation.json').read_text(encoding='utf-8'))
        self.width = self.metadata['frame_width']
        self.height = self.metadata['frame_height']
        self.pivot_x, self.pivot_y = self.metadata['pivot']
        self.scale = self.metadata['draw_scale']
        self.clips = self.metadata['clips']
        self.sheets = {}
        for name, clip in self.clips.items():
            image = p2d.load_image(str(folder / clip['sheet']))
            if (image.w, image.h) != (self.width * clip['frame_count'], self.height):
                raise ValueError('해골 병사 애니메이션 시트 크기 오류: ' + name)
            self.sheets[name] = image

    def frame(self, name, elapsed):
        clip = self.clips[name]
        duration = sum(clip['durations'])
        time = max(0.0, elapsed)
        if clip['loop']:
            time %= duration
        end = 0.0
        for index, seconds in enumerate(clip['durations']):
            end += seconds
            if time < end - 1e-9:
                return index
        return clip['frame_count'] - 1

    def draw(self, name, elapsed, x, feet, zoom, transform, tint=(255, 255, 255)):
        sheet = self.sheets[name]
        frame = self.frame(name, elapsed)
        cx = x + (self.width / 2 - self.pivot_x) * self.scale
        cy = feet + (self.height / 2 - self.pivot_y) * self.scale
        cx, cy = transform(cx, cy, zoom)
        p2d.SDL_SetTextureColorMod(sheet.texture, *tint)
        try:
            sheet.clip_composite_draw(frame * self.width, 0, self.width, self.height,
                                      0, '', round(cx * SCALE),
                                      round((NATIVE_HEIGHT - cy) * SCALE),
                                      round(self.width * self.scale * zoom * SCALE),
                                      round(self.height * self.scale * zoom * SCALE))
        finally:
            p2d.SDL_SetTextureColorMod(sheet.texture, 255, 255, 255)
