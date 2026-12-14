"""Item definitions shared by the bag, loot panel and field drops."""
from dataclasses import dataclass
from math import sin, tau
from typing import Callable

import pico2d as p2d

from game.config import SCALE, WINDOW_HEIGHT
from game.terrain import slope_surfaces

POTION = 'health-potion'
HOLY_WATER = 'holy-water'
KEY = 'dungeon-key'
SWORD = 'mercenary-sword'
LEATHER_ARMOR = 'mercenary-leather-armor'
RING_STRENGTH = 'starting-wood-ring-strength'
RING_AGILITY = 'starting-wood-ring-agility'
RING_INTELLIGENCE = 'starting-wood-ring-intelligence'
RING_LUCK = 'starting-wood-ring-luck'
RING_IDS = (RING_STRENGTH, RING_AGILITY, RING_INTELLIGENCE, RING_LUCK)
RING_STATS = ('strength', 'agility', 'intelligence', 'luck')
STAT_NAMES = {'strength': '힘', 'agility': '민첩', 'intelligence': '지능', 'luck': '행운'}
FUSED_RING_PREFIX = 'fused-wood-ring:'
BAG_SIZE = 10


@dataclass(frozen=True)
class Item:
    name: str
    icon: str
    use: Callable[[object], tuple[bool, str]]
    description: str = ''


@dataclass(frozen=True)
class TargetedItem(Item):
    damage: int = 30

    def use_on(self, target):
        if target is None or target.hp <= 0:
            return False, '살아 있는 적을 선택해 주세요.'
        # Fixed damage bypasses direction guards, dodge, critical and defense.
        target.hp = max(0, target.hp - self.damage)
        return True, f'{self.name} 사용  ·  {target.melee_name}에게 고정 피해 {self.damage}'


@dataclass(frozen=True)
class Key:
    id: str
    name: str
    icon: str
    description: str


@dataclass(frozen=True)
class Equipment:
    id: str
    name: str
    icon: str
    description: str



@dataclass(frozen=True)
class Weapon(Equipment):
    base_attack: int
    slot = 'weapon'

    @property
    def stats(self):
        return (('기본 공격력', self.base_attack),)


@dataclass(frozen=True)
class Armor(Equipment):
    physical_defense: int
    magic_defense: int
    slot = 'armor'

    @property
    def stats(self):
        return (('물리 방어력', self.physical_defense), ('마법 방어력', self.magic_defense))


@dataclass(frozen=True)
class Accessory(Equipment):
    stat: str
    bonus: int = 2
    bonuses: tuple = ()
    slot = 'accessory'

    @property
    def stats(self):
        return tuple((STAT_NAMES[name], value) for name, value in self.stat_bonuses)

    @property
    def stat_bonuses(self):
        return self.bonuses or ((self.stat, self.bonus),)

    def stat_bonus(self, name):
        return sum(value for stat, value in self.stat_bonuses if stat == name)


STARTER_SWORD = Weapon(SWORD, '용병의 검', 'mercenary-sword.png', '용병이 처음부터 지닌 검.', 7)

STARTER_ARMOR = Armor(LEATHER_ARMOR, '용병의 가죽 갑옷', 'mercenary-leather-armor.png', '낡은 가죽으로 만든 기본 갑옷.', 0, 0)
STARTING_RINGS = {
    RING_STRENGTH: Accessory(RING_STRENGTH, '시작의 나무반지', 'starting-ring-strength.png',
                             '힘을 2 올려 주는 나무반지.', 'strength'),
    RING_AGILITY: Accessory(RING_AGILITY, '시작의 나무반지', 'starting-ring-agility.png',
                            '민첩을 2 올려 주는 나무반지.', 'agility'),
    RING_INTELLIGENCE: Accessory(RING_INTELLIGENCE, '시작의 나무반지', 'starting-ring-intelligence.png',
                                 '지능을 2 올려 주는 나무반지.', 'intelligence'),
    RING_LUCK: Accessory(RING_LUCK, '시작의 나무반지', 'starting-ring-luck.png',
                         '행운을 2 올려 주는 나무반지.', 'luck'),
}

def heal(player):
    amount = min(10, player.max_hp - player.hp)
    if amount <= 0:
        return False, '이미 체력이 가득 찼습니다.'
    player.hp += amount
    aura = getattr(player, 'healing_aura', None)
    if aura is not None:
        aura.start()
    return True, f'회복 포션 사용  ·  HP +{amount}'


def combat_item_only(player):
    return False, '전투에서 적을 선택한 뒤 사용해 주세요.'


DUNGEON_KEY = Key(KEY, '낡은 열쇠', 'dungeon-key.png', '황동으로 만든 낡은 열쇠.')


class ItemCatalog(dict):
    """Composite IDs encode all four bonuses, so every save is self-contained."""
    def __missing__(self, item_id):
        if not isinstance(item_id, str) or not item_id.startswith(FUSED_RING_PREFIX):
            raise KeyError(item_id)
        parts = item_id[len(FUSED_RING_PREFIX):].split(':')
        if len(parts) != 4 or any(not part.isascii() or not part.isdigit() or len(part) > 12 for part in parts):
            raise KeyError(item_id)
        values = tuple(int(part) for part in parts)
        if not any(values) or item_id != FUSED_RING_PREFIX + ':'.join(map(str, values)):
            raise KeyError(item_id)
        bonuses = tuple((name, value) for name, value in zip(RING_STATS, values) if value)
        stat, bonus = bonuses[0]
        # Reuse the original gem matching the strongest bonus; no new art is invented.
        dominant = max(range(4), key=lambda index: values[index])
        icon = STARTING_RINGS[RING_IDS[dominant]].icon
        item = Accessory(item_id, '합성 나무반지', icon,
                         '재료의 능력치를 합친 반지.', stat, bonus, bonuses)
        self[item_id] = item
        return item

    def get(self, key, default=None):
        try:
            return self[key]
        except (KeyError, TypeError):
            return default

    def __contains__(self, key):
        return self.get(key) is not None


ITEMS = ItemCatalog({HOLY_WATER: TargetedItem('성수', 'holy-water.png', combat_item_only,
                                '위치에 관계없이 선택한 적에게 고정 피해 30'), POTION: Item('회복 포션', 'health-potion.png', heal, 'HP를 최대 10 회복'), KEY: DUNGEON_KEY, SWORD: STARTER_SWORD,
         LEATHER_ARMOR: STARTER_ARMOR, **STARTING_RINGS})


def combine_rings(first, second):
    if not isinstance(first, Accessory) or not isinstance(second, Accessory):
        raise ValueError('반지 두 개를 선택해 주세요.')
    values = [first.stat_bonus(name) + second.stat_bonus(name) for name in RING_STATS]
    return ITEMS[FUSED_RING_PREFIX + ':'.join(map(str, values))]


@dataclass(eq=False)
class DroppedItem:
    item_id: str
    x: float
    feet: float
    velocity: float = 0.0
    grounded: bool = False

    def update(self, dt, field):
        self.velocity = min(350.0, self.velocity + 640 * dt)
        next_feet = self.feet + self.velocity * dt
        surfaces = [top for left, top, right, bottom in field.solids + field.platforms
                    if left <= self.x <= right]
        surfaces.extend(slope_surfaces(field, self.x, 0))
        landing = min((y for y in surfaces if self.feet <= y <= next_feet), default=None)
        self.grounded = landing is not None
        if self.grounded:
            self.feet = landing
            self.velocity = 0.0
        else:
            self.feet = next_feet

    def draw(self, icon, camera, elapsed):
        size = 22 if isinstance(ITEMS[self.item_id], Equipment) else 14
        hover = 5 + round(2 * sin(tau * elapsed / 1.4)) if self.grounded else 0
        center_y = self.feet - (size / 2 - 1) - hover
        tint = (145, 145, 145) if isinstance(ITEMS[self.item_id], Accessory) else (176, 196, 202)
        p2d.SDL_SetTextureColorMod(icon.texture, *tint)
        try:
            icon.draw((self.x - camera) * SCALE, WINDOW_HEIGHT - center_y * SCALE,
                      size * SCALE, size * SCALE)
        finally:
            p2d.SDL_SetTextureColorMod(icon.texture, 255, 255, 255)
