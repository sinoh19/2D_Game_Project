"""Party combatants with slot, selection data and independent animation state."""
import pico2d as p2d

from game.config import ASSETS
from game.pixel_style import simplify


class RavenCombatant:
    id = 'tutorial-raven'
    side = 'player'
    melee_name = '해골 새'
    can_act = False
    targetable = False
    hp = max_hp = None
    strength = agility = intelligence = luck = None
    statuses = ('행동 없음',)
    # Knight: native 1px at x2; raven: native 2px at x1. Both are 2px in battle.
    PIXEL_BLOCK = 2
    DRAW_SCALE = 1

    def __init__(self, guide, slot):
        self.source = guide
        self.slot = slot
        self.elapsed = 0.0
        self.frame_size = guide.FRAME_SIZE
        self.columns = guide.FLY_COLUMNS
        self.frame_count = guide.FLY_FRAMES
        self.fps = guide.FPS
        # Always derive battle art from the original, not the coarser field copy.
        image = p2d.load_image(str(ASSETS / 'dungeon' / 'companions' / 'skeleton-bird-hover.png'))
        self.sheet = simplify(image, block=self.PIXEL_BLOCK)

    def update(self, dt):
        self.elapsed += max(0.0, dt)

    @property
    def frame(self):
        return int(self.elapsed * self.fps) % self.frame_count
