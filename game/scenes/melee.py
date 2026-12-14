"""Directional attack and guard turns in the melee arena."""
import ctypes
from random import randrange
from types import SimpleNamespace

import pico2d as p2d

from game import drawing
from game.hp_ui import draw_hp_bar
from game.holy_water_throw import HolyWaterThrow
from game.combat import apply_strength, roll_player_damage
from game.config import ASSETS, NATIVE_HEIGHT, NATIVE_WIDTH, SCALE
from game.dungeon import MERCENARY_REACTION_DURATION
from game.enemies import Lich, LichImpact, Slime, SlimeArt
from game.items import ITEMS, TargetedItem
from game.skeleton import SkeletonSoldier, SkeletonArt
from game.lich_summon import LichSummons
from game.loot_ui import panel
from game.pixel_style import simplify
from game.quick_slot_ui import draw_bag_quick_slots
from game.lighting import WorldDarkness
from game.battle_allies import RavenCombatant
from game.field_dialogue import FieldDialogue
from game.lich_ritual import LichRituals, LOWER_SECONDS, RAISE_SECONDS
from game.audio import play_sound, SWING_PEAK_SECONDS

DIRECTIONS = ('상단', '중단', '하단')
COMBAT_POPUP_SECONDS = .85
DODGE_FADE_SECONDS = .24
BUTTONS = ((170, 255, 205, 290), (211, 255, 246, 290), (252, 255, 287, 290))
SPEED_BUTTONS = ((1, (20, 5, 49, 19)), (2, (54, 5, 83, 19)))
KEYS = (p2d.SDLK_1, p2d.SDLK_2, p2d.SDLK_3)
FLOOR = 245
HUD_TOP = 264
HOME_X = 215
PLAYER_SLOTS = (125, 170, HOME_X)
COMPANION_SLOT = 1
ENEMY_SLOTS = (425, 485, 545)
MOVE_SECONDS = .28
ENEMY_STEP_SECONDS = .42
JOIN_START_X = NATIVE_WIDTH + 48
JOIN_SPEED = 240
RETREAT_HEAL = 2
REINFORCEMENT_RANGE = 224
STRIKE_X = 350
PLAYER_FOCUS_ENTER_SECONDS = .28
PLAYER_FOCUS_EXIT_SECONDS = .28
UPPER_ATTACK = 0
MIDDLE_ATTACK = 1
LOWER_ATTACK = 2
SLASH_HIGHLIGHTS = {
    MIDDLE_ATTACK: ('melee-mid-slash.png', (35, 54)),
    LOWER_ATTACK: ('melee-low-slash.png', (42, 54)),
}
SLASH_PREP_FRAMES = 6
UPPER_HIGHLIGHT_FRAME = 8
SLASH_HIGHLIGHT_SECONDS = .20
SLASH_ZOOM_FACTOR = .18
SLASH_ZOOM_FOCUS = (388, 194)
IMPACT_HIT_STOP = .075
PLAYER_FOCUS_ZOOM = .32
PLAYER_HIT_STOP = .13
PLAYER_BLOCK_STOP = .10
ENEMY_FOCUS_DISTANCE = 70
SLIME_HIGHLIGHT_ANGLE = .26  # Lean toward the player by approximately 15 degrees.
SLIME_JUMP_HEIGHT = 32
SLIME_CONTACT_HEIGHT = 66
SLIME_CONTACT_OFFSET_X = 42
SLIME_SHAKE_SECONDS = .28
SLASH_RECOIL_SECONDS = .24
SLASH_RECOIL_PIXELS = 12
GOLD = (190, 145, 82)
ITEM_BUTTON = (295, 255, 330, 290)
SLIME_HOME_X = 425


def centered(font, x, y, label, color=(240, 231, 207)):
    width = ctypes.c_int()
    height = ctypes.c_int()
    p2d.TTF_SizeUTF8(font.font, label.encode('utf-8'), ctypes.byref(width), ctypes.byref(height))
    drawing.text(font, x - width.value / 2, y, label, color)


def draw_battle_background(background, *, zoom=1.0, transform=None):
    """Draw clean wall sections over the chamber's baked candles and glow."""
    def point(x, y):
        return transform(x, y, zoom) if transform is not None else (x, y)

    x, y = point(NATIVE_WIDTH / 2, NATIVE_HEIGHT / 2)
    background.draw(round(x * SCALE), round((NATIVE_HEIGHT - y) * SCALE),
                    round(NATIVE_WIDTH * zoom * SCALE), round(NATIVE_HEIGHT * zoom * SCALE))
    for source_x, target_x in ((96, 48), (448, 592)):
        x, y = point(target_x, 187)
        background.clip_draw(source_x, background.h - 246, 96, 118,
                             round(x * SCALE), round((NATIVE_HEIGHT - y) * SCALE),
                             round(96 * zoom * SCALE), round(118 * zoom * SCALE))


class MeleeScene:
    def __init__(self, app, field, enemy, cause):
        self.app = app
        self.field = field
        self.player = field.player
        self.enemy = enemy
        self.inspected_actor = enemy
        self.encounter_enemy = enemy
        self.active_enemy = None
        self.enemy_slots = [enemy, None, None]
        self.player_slot = 2
        guide = field.tutorial_bird
        self.companion = RavenCombatant(guide, COMPANION_SLOT) if guide.state == 'following' else None
        # Slot occupancy is separate from turn order: the guide has no action.
        self.ally_slots = [None, self.companion, self.player]
        self.move_elapsed = None
        self.move_from = HOME_X
        self.move_to = HOME_X
        self.pending_enemy_actions = []
        self.enemy_motions = {}
        self.enemy_motion_next = None
        self.prepared_rear = None
        self.recovering_slimes = set()
        self.defeated = []
        self.reserve = (sorted((monster for monster in (*field.enemies, *field.liches)
                                if monster is not enemy and monster.hp > 0
                                and abs(monster.x - enemy.x) <= REINFORCEMENT_RANGE
                                and abs(monster.y - enemy.y) <= 32),
                               key=lambda monster: abs(monster.x - enemy.x))
                        if cause != 'debug' else [])
        self.cause = cause
        self.is_lich = isinstance(enemy, Lich)
        self.enemy_name = enemy.melee_name
        self.enemy_home_x = enemy.melee_home_x
        self.enemy_impact_time = enemy.melee_impact_time
        self.enemy_attack_duration = enemy.melee_attack_duration
        self.log = []
        self.pointer = None
        if cause == 'debug':
            self.record('디버그 전투 시작')
        else:
            self.record('선제공격 성공' if cause == 'player_attack' else
                        '리치 투사체 적중  ·  근접 전투 시작' if cause == 'lich_projectile' else
                        '리치에게 접근  ·  근접 전투 시작' if self.is_lich else '슬라임 접촉 피격')
        self.attack_elapsed = None
        self.death_elapsed = 0.0 if enemy.hp == 0 else None
        self.attack_blocked = False
        self.player_attack_landed = False
        self.player_attack_evaded = False
        self.hit_stop_left = 0.0
        self.player_impact_elapsed = None
        self.player_impact_critical = False
        self.enemy_impact_elapsed = None
        self.enemy_impact_critical = False
        self.idle_elapsed = 0.0
        self.combat_popup = None
        self.enemy_direction = None
        self.enemy_forecast = None
        self.enemy_elapsed = None
        self.enemy_attack_evaded = False
        self.debug_dodge_pending = cause == 'debug'
        self.debug_critical_pending = cause == 'debug'
        self.item_page = False
        self.item_message = ''
        self.item_action = None
        self.selected = 1
        self.preview_index = 1
        self.background = p2d.load_image(str(ASSETS / 'dungeon' / 'melee-chamber.png'))
        self.darkness = WorldDarkness(None)
        self.hud = p2d.load_image(str(ASSETS / 'ui' / 'pixellab-melee-hud.png'))
        self.switch_icon = p2d.load_image(str(ASSETS / 'ui' / 'battle-switch.png'))
        character_art = ASSETS / 'dungeon' / 'character'
        self.slash_highlights = {
            direction: (simplify(p2d.load_image(str(character_art / filename)), block=1, preserve_white=True),
                        pivot)
            for direction, (filename, pivot) in SLASH_HIGHLIGHTS.items()
        }
        self.slime_pose = SimpleNamespace(x=SLIME_HOME_X, y=FLOOR, scale=2, facing=-1, frame=0)
        self.dialogue = FieldDialogue(app)
        self.tutorial_turn = 0
        self.tutorial_events = set()
        self.rituals = LichRituals(self)
        self.summons = LichSummons(self)
        self.skeleton_art = SkeletonArt()
        self.holy_water_throw = HolyWaterThrow()
        self.field.tutorial.begin_battle(self)

    @property
    def player_x(self):
        if self.move_elapsed is None:
            return PLAYER_SLOTS[self.player_slot]
        progress = min(1.0, self.move_elapsed / MOVE_SECONDS)
        return self.move_from + (self.move_to - self.move_from) * progress

    def set_front(self):
        if self.enemy_slots[0] is None:
            for slot in (1, 2):
                if self.enemy_slots[slot] is not None:
                    self.enemy_slots[0], self.enemy_slots[slot] = self.enemy_slots[slot], None
                    self.start_enemy_motion(self.enemy_slots[0], ENEMY_SLOTS[slot], ENEMY_SLOTS[0])
                    break
        front = self.enemy_slots[0]
        if front is not None:
            self.recovering_slimes.discard(front)
            self.enemy = front
            self.is_lich = isinstance(front, Lich)
            self.enemy_name = front.melee_name
            self.enemy_home_x = front.melee_home_x
            self.enemy_impact_time = front.melee_impact_time
            self.enemy_attack_duration = front.melee_attack_duration

    @staticmethod
    def enemy_slot_x(slot):
        return ENEMY_SLOTS[slot]

    def start_enemy_motion(self, actor, start_x, target_x, duration=ENEMY_STEP_SECONDS):
        if start_x == target_x:
            return
        self.enemy_motions[actor] = SimpleNamespace(start=start_x, target=target_x,
                                                     elapsed=0.0, duration=duration)

    def enemy_x(self, actor):
        motion = self.enemy_motions.get(actor)
        if motion is None:
            return ENEMY_SLOTS[self.enemy_slots.index(actor)]
        progress = min(1.0, motion.elapsed / motion.duration)
        return motion.start + (motion.target - motion.start) * progress

    def update_enemy_motions(self, dt):
        for actor, motion in tuple(self.enemy_motions.items()):
            motion.elapsed += dt
            if motion.elapsed >= motion.duration:
                del self.enemy_motions[actor]
        if self.enemy_motions:
            return
        continuation = self.enemy_motion_next
        self.enemy_motion_next = None
        if continuation == 'start_turn':
            self.start_enemy_turn()
        elif continuation == 'next_action':
            self.next_enemy_action()

    def move_player(self, step):
        if not self.can_act():
            return
        target = max(0, min(2, self.player_slot + step))
        if target == self.player_slot:
            return
        if self.ally_slots[target] is not None:
            self.record('해골 새가 있는 칸으로는 이동할 수 없습니다.')
            return
        self.move_from = PLAYER_SLOTS[self.player_slot]
        self.move_to = PLAYER_SLOTS[target]
        self.ally_slots[self.player_slot] = None
        self.ally_slots[target] = self.player
        self.player_slot = target
        self.move_elapsed = 0.0
        self.record(f'용병 {target + 1}번 칸으로 이동')

    def enemy_hit_duration(self, actor):
        if isinstance(actor, SkeletonSoldier):
            return self.skeleton_art.HIT_DURATION
        return 0.0 if isinstance(actor, Lich) else SlimeArt.HIT_DURATION

    def enemy_death_duration(self, actor):
        if isinstance(actor, SkeletonSoldier):
            return self.skeleton_art.DEATH_DURATION
        return (self.field.assets.lich_art.DEATH_DURATION
                if isinstance(actor, Lich) else SlimeArt.DEATH_DURATION)

    def retire_front(self):
        fallen = self.enemy_slots[0]
        if fallen is None or fallen.hp > 0:
            return
        self.defeated.append(fallen)
        self.recovering_slimes.discard(fallen)
        self.enemy_slots[0] = None
        self.death_elapsed = None
        self.set_front()
        if self.inspected_actor is fallen:
            self.inspected_actor = self.enemy_slots[0]
        if self.enemy_slots[0] is not None or self.reserve:
            if self.enemy_motions:
                self.enemy_motion_next = 'start_turn'
            else:
                self.start_enemy_turn()
            return
        if self.cause == 'debug':
            self.app.show_title()
            destination = self.app.scene
        else:
            from game.victory_rewards import make_rewards
            from game.scenes.victory_reward import VictoryRewardScene
            self.field.tutorial.battle_won(self)
            self.field.chests.victory_rewards = make_rewards()
            self.field.resume_after_victory(self.encounter_enemy, self.defeated)
            # Persist the defeated encounter and pending offer before showing its cards.
            self.field.save()
            destination = VictoryRewardScene(self.app, self.field)
        self.fade_to(destination)

    def record(self, message):
        self.message = message
        self.log.append(message)

    def hovered(self, bounds):
        return self.pointer is not None and drawing.contains(bounds, *self.pointer)

    def enemy_at(self, x, y):
        for actor in self.enemy_slots:
            if actor is None:
                continue
            zoom = self.render_zoom(actor, self.impact_zoom())
            center_x, half, top, bottom = self.selection_bounds(actor)
            center_x, top = self.zoom_point(center_x, top, zoom)
            _, bottom = self.zoom_point(0, bottom, zoom)
            if abs(x - center_x) <= half * zoom and top <= y <= bottom:
                return actor
        return None

    def ally_at(self, x, y):
        for actor in reversed(self.ally_slots):
            if actor is None:
                continue
            zoom = self.render_zoom(actor, self.impact_zoom())
            center, half, top, bottom = self.selection_bounds(actor)
            center, top = self.zoom_point(center, top, zoom)
            _, bottom = self.zoom_point(0, bottom, zoom)
            if abs(x - center) <= half * zoom and top <= y <= bottom:
                return actor
        return None

    def selection_bounds(self, actor):
        if actor is self.player:
            return self.player_draw_x(), 32, FLOOR - 105, FLOOR - 13
        if actor is self.companion:
            return PLAYER_SLOTS[actor.slot], 34, FLOOR - 88, FLOOR - 20
        if isinstance(actor, SkeletonSoldier):
            return self.enemy_draw_x(actor), 32, FLOOR - 96, FLOOR - 2
        if isinstance(actor, Slime) and self.enemy_uses_focus() and actor is self.active_enemy:
            attack = self.slime_attack_pose(actor)
            return attack.x, 32 * attack.scale, attack.y - 64 * attack.scale, attack.y
        return (self.enemy_draw_x(actor), 46 if isinstance(actor, Lich) else 29,
                FLOOR - (136 if isinstance(actor, Lich) else 68), FLOOR - 13)

    def enemy_status(self, actor):
        if actor is self.companion:
            return ' · '.join(actor.statuses)
        if actor is self.player:
            return '상태 없음'
        statuses = []
        summon_status = self.summons.status(actor)
        if summon_status:
            statuses.append(summon_status)
        if isinstance(actor, SkeletonSoldier) and actor in self.enemy_slots[1:]:
            statuses.append('후열 대기')
        ritual_status = self.rituals.status(actor)
        if ritual_status:
            statuses.append(ritual_status)
        if actor in self.recovering_slimes and actor in self.enemy_slots[1:]:
            statuses.append(f'후열 회복 +{RETREAT_HEAL} HP/턴')
        if actor is self.prepared_rear:
            statuses.append('교대 준비')
        return ' · '.join(statuses) if statuses else '상태 없음'

    @staticmethod
    def fit_text(font, label, width):
        if font.measure(label)[0] <= width:
            return label
        while label and font.measure(label + '…')[0] > width:
            label = label[:-1]
        return label + '…'

    def hud_text(self, x, y, label, width, color, *, center=False, compact=False, height=None):
        resources = self.app.resources
        font = resources.compact if compact else resources.small
        if font.measure(label)[0] > width:
            font = resources.compact
        text_width, text_height = font.measure(label)
        factor = min(1.0, width / text_width) if text_width else 1.0
        if height is not None and text_height:
            factor = min(factor, height / text_height)
        measured = text_width * factor
        if center:
            x -= measured / 2
        font.draw(round(x * SCALE), round((NATIVE_HEIGHT - y) * SCALE), label, color,
                  max_width=width, max_height=height)

    def can_choose(self):
        return (self.attack_elapsed is None and self.enemy_elapsed is None
                and not self.rituals.busy and not self.summons.busy and not self.dialogue.active
                and self.move_elapsed is None and self.death_elapsed is None
                and not self.enemy_motions and self.item_action is None
                and self.player.hp > 0 and self.enemy.hp > 0)

    def can_act(self):
        return self.can_choose() and self.enemy_direction is None

    def start_attack(self, index):
        if not self.can_act():
            return
        self.field.tutorial.battle_action(self, 'first_attack')
        self.selected = index
        self.preview_index = index
        self.attack_frames = self.field.assets.animations['clips']['attack']['frames']
        self.slash_prep_duration = self.attack_frames[SLASH_PREP_FRAMES]['time']
        self.attack_duration = 2 * self.slash_prep_duration + SLASH_HIGHLIGHT_SECONDS
        self.impact_time = PLAYER_FOCUS_ENTER_SECONDS + self.slash_prep_duration
        self.attack_elapsed = 0.0
        self.player_impact_elapsed = None
        self.player_impact_critical = False
        self.hit_stop_left = 0.0
        self.pointer = None
        self.attack_blocked = not self.debug_critical_pending and index == randrange(len(DIRECTIONS))
        guided_chance = self.rituals.tutorial_attack_chance(self.enemy, index)
        if self.rituals.tutorial_force_guard(self.enemy):
            self.attack_blocked = True
        elif guided_chance is not None:
            self.attack_blocked = False
        self.player_attack_landed = False
        self.player_attack_evaded = False
        self.record(f'{DIRECTIONS[index]} 공격!')

    def start_enemy_turn(self):
        self.tutorial_turn += 1
        self.item_page = False
        self.pointer = None
        if self.enemy_slots[0] is None:
            self.set_front()
        for slime in tuple(self.recovering_slimes):
            if slime not in self.enemy_slots[1:] or slime.hp == 0:
                self.recovering_slimes.discard(slime)
                continue
            healed = min(RETREAT_HEAL, slime.max_hp - slime.hp)
            if healed > 0:
                slime.hp += healed
                self.tutorial_events.add('slime_healed')
                self.record(f'뒤로 물러난 슬라임 HP +{healed}  ({slime.hp}/{slime.max_hp})')
        if (self.prepared_rear is not None and self.prepared_rear is self.enemy_slots[2]
                and self.enemy_slots[0] is not None
                and self.enemy_slots[0].hp <= self.enemy_slots[0].max_hp // 2
                and self.enemy_slots[2].hp > self.enemy_slots[0].hp):
            self.enemy_slots[0], self.enemy_slots[2] = self.enemy_slots[2], self.enemy_slots[0]
            if isinstance(self.enemy_slots[2], Slime):
                self.recovering_slimes.add(self.enemy_slots[2])
            self.start_enemy_motion(self.enemy_slots[0], ENEMY_SLOTS[2], ENEMY_SLOTS[0])
            self.start_enemy_motion(self.enemy_slots[2], ENEMY_SLOTS[0], ENEMY_SLOTS[2])
            self.set_front()
            self.record('뒷줄 슬라임이 앞줄과 교대했다!')
        self.prepared_rear = None
        # The lineup snapshot precedes joining: a newcomer first acts next turn.
        self.pending_enemy_actions = [actor for actor in self.enemy_slots if actor is not None and actor.hp > 0]
        if self.reserve:
            for slot in range(3):
                if self.enemy_slots[slot] is None:
                    joined = self.reserve.pop(0)
                    self.enemy_slots[slot] = joined
                    duration = max(ENEMY_STEP_SECONDS, (JOIN_START_X - ENEMY_SLOTS[slot]) / JOIN_SPEED)
                    self.start_enemy_motion(joined, JOIN_START_X, ENEMY_SLOTS[slot], duration)
                    self.set_front()
                    self.record(f'{joined.melee_name}이(가) {slot + 1}번 칸에 합류했다!')
                    break
        if self.enemy_motions:
            self.enemy_motion_next = 'next_action'
        else:
            self.next_enemy_action()

    def next_enemy_action(self):
        while self.pending_enemy_actions:
            actor = self.pending_enemy_actions.pop(0)
            if actor.hp == 0 or actor not in self.enemy_slots:
                continue
            slot = self.enemy_slots.index(actor)
            if slot == 1 and isinstance(actor, Slime):
                front = self.enemy_slots[0]
                if front is not None and front.hp <= front.max_hp // 2 and actor.hp > front.hp:
                    self.enemy_slots[0], self.enemy_slots[1] = actor, front
                    if isinstance(front, Slime):
                        self.recovering_slimes.add(front)
                    self.start_enemy_motion(actor, ENEMY_SLOTS[1], ENEMY_SLOTS[0])
                    self.start_enemy_motion(front, ENEMY_SLOTS[0], ENEMY_SLOTS[1])
                    self.set_front()
                    self.record('중간 슬라임이 앞줄과 교대했다!')
                    self.enemy_direction = None
                    self.enemy_forecast = None
                    self.enemy_motion_next = 'next_action'
                    return
                continue
            if slot == 2 and isinstance(actor, Slime):
                self.prepared_rear = actor
                self.record('뒷줄 슬라임이 교대를 준비한다!')
                continue
            if isinstance(actor, SkeletonSoldier) and slot > 0:
                self.record('해골 병사가 앞줄로 나설 때를 기다린다.')
                continue
            if self.summons.try_action(actor):
                return
            if self.rituals.try_action(actor):
                return
            self.prepare_enemy_attack(actor)
            return
        self.active_enemy = None
        self.enemy_direction = None
        self.enemy_forecast = None
        self.pointer = None

    def prepare_enemy_attack(self, actor):
        self.active_enemy = actor
        self.enemy_impact_time = actor.melee_impact_time
        self.enemy_attack_duration = actor.melee_attack_duration
        self.enemy_direction = randrange(len(DIRECTIONS))
        intelligence = max(0, min(20, self.player.stat_value('intelligence')))
        # 50/150 at intelligence 0, increasing to 90/150 at intelligence 20.
        correct_weight = 50 + 2 * intelligence
        predicted = self.enemy_direction
        if randrange(150) >= correct_weight:
            predicted = (predicted + randrange(1, len(DIRECTIONS))) % len(DIRECTIONS)
        chance = correct_weight / 150
        self.enemy_forecast = tuple(chance if i == predicted else (1 - chance) / 2
                                    for i in range(len(DIRECTIONS)))

    def choose_direction(self, index):
        if (self.enemy_motions or self.rituals.busy or self.summons.busy or self.dialogue.active
                or self.enemy.hp == 0 or self.player.hp == 0):
            return
        if self.enemy_direction is None:
            if self.item_page:
                self.use_item(index)
            else:
                self.start_attack(index)
        elif self.enemy_elapsed is None:
            play_sound(self.app, 'ui')
            self.field.tutorial.battle_action(self, 'first_defense')
            self.selected = index
            self.preview_index = index
            self.enemy_elapsed = 0.0
            self.rituals.normal_attack_started(self.active_enemy)
            self.enemy_impact_elapsed = None
            self.enemy_impact_critical = False
            self.enemy_attack_evaded = False
            self.pointer = None
            self.record(f'{DIRECTIONS[index]} 방어!')

    def update_enemy_attack(self, dt):
        previous = self.enemy_elapsed
        self.enemy_elapsed += dt
        if previous < self.enemy_impact_time <= self.enemy_elapsed:
            actor = self.active_enemy
            direction = DIRECTIONS[self.enemy_direction]
            force_dodge = self.debug_dodge_pending
            self.debug_dodge_pending = False
            guarded = self.selected == self.enemy_direction
            dodge_weight = min(250, 5 * self.player.stat_value('agility') + self.player.stat_value('luck'))
            if force_dodge or (not guarded and dodge_weight > 0
                               and randrange(1000) < dodge_weight):
                self.enemy_attack_evaded = True
                play_sound(self.app, 'dash')
                self.combat_popup = ('MISS', self.player_x, FLOOR - 109, 0.0)
                self.record(f'{actor.melee_name} {direction} 공격 회피  ·  피해 0')
            elif guarded:
                play_sound(self.app, 'guard')
                self.combat_popup = ('방어', self.player_x, FLOOR - 109, 0.0)
                self.record(f'{actor.melee_name} {direction} 공격 방어 성공  ·  피해 0')
            else:
                play_sound(self.app, 'slam' if isinstance(actor, Slime) else
                           'greatsword_hit' if isinstance(actor, SkeletonSoldier) else 'spell_hit')
                hp_before = self.player.hp
                damage, critical = actor.roll_damage()
                self.enemy_impact_critical = critical
                self.player.take_damage(damage, damage_type=actor.melee_damage_type)
                damage = hp_before - self.player.hp
                label = f'-{damage}!' if critical else f'-{damage}'
                self.combat_popup = (label, self.player_x, FLOOR - 109, 0.0)
                result = '치명타!' if critical else '명중'
                self.record(f'{actor.melee_name} {direction} 공격 {result}  ·  용병 HP -{damage}')
                if isinstance(actor, Lich):
                    self.rituals.normal_attack_impact(actor, landed=True)
                if not self.enemy_uses_focus():
                    self.enemy_elapsed = self.enemy_impact_time
                    self.hit_stop_left = IMPACT_HIT_STOP
                    return
            if isinstance(actor, Lich) and (guarded or self.enemy_attack_evaded):
                self.rituals.normal_attack_impact(actor, landed=False)
            if self.enemy_uses_focus():
                self.enemy_impact_elapsed = 0.0
                self.enemy_elapsed = self.enemy_impact_time
                if not self.enemy_attack_evaded:
                    self.hit_stop_left = self.enemy_contact_stop()
                return
        if self.enemy_elapsed >= self.enemy_attack_duration:
            self.rituals.normal_attack_finished(self.active_enemy)
            self.enemy_elapsed = None
            if self.player.hp == 0:
                self.enemy_direction = None
                self.pending_enemy_actions.clear()
                self.record('용병이 쓰러졌다!')
            else:
                self.next_enemy_action()

    def update(self, dt):
        if self.player.hp <= 0:
            self.app.show_death(self)
            return
        self.player.healing_aura.update(max(0.0, dt) * self.app.battle_speed)
        self.field.tutorial.tick(dt)
        if self.dialogue.active:
            self.dialogue.update(dt)
            if self.companion is not None:
                self.companion.update(max(0.0, dt))
            return
        if self.field.tutorial.update_battle(self):
            self.pointer = None
            return
        dt = max(0.0, dt) * self.app.battle_speed
        self.rituals.tick_impact(dt)
        self.summons.tick_arrivals(dt)
        # Camera shake advances during hit stop; combat animation stays frozen.
        if self.player_impact_elapsed is not None:
            self.player_impact_elapsed += dt
        if self.enemy_impact_elapsed is not None:
            self.enemy_impact_elapsed += dt
        if self.combat_popup is not None:
            label, x, y, elapsed = self.combat_popup
            elapsed += dt
            self.combat_popup = ((label, x, y, elapsed) if elapsed < COMBAT_POPUP_SECONDS else None)
        if self.hit_stop_left > 0:
            paused = min(dt, self.hit_stop_left)
            self.hit_stop_left -= paused
            dt -= paused
        self.idle_elapsed += dt
        if self.companion is not None:
            self.companion.update(dt)
        ritual_busy = self.rituals.busy
        self.rituals.update(dt)
        if ritual_busy or self.rituals.busy:
            return
        summon_busy = self.summons.busy
        self.summons.update(dt)
        if summon_busy or self.summons.busy:
            return
        if self.item_action is not None:
            action = self.item_action
            action.elapsed += dt
            if not action.applied and action.elapsed >= 0:
                consumed, message = self.field.chests.use_quick_slot(
                    action.index, persist=self.cause != 'debug', target=action.actor)
                self.item_message = message
                self.record(message)
                action.applied = True
                if not consumed:
                    self.item_action = None
                    return
                self.rituals.interrupt(action.actor)
                if action.actor.hp == 0:
                    action.duration = (self.enemy_hit_duration(action.actor)
                                       + self.enemy_death_duration(action.actor))
                self.combat_popup = (f'-{action.item.damage}', self.enemy_x(action.actor),
                                     FLOOR - 58, 0.0)
                self.hit_stop_left = PLAYER_HIT_STOP
            if action.elapsed >= action.duration:
                self.item_action = None
                actor = action.actor
                if actor.hp == 0 and actor is self.enemy_slots[0]:
                    self.retire_front()
                else:
                    if actor.hp == 0:
                        self.defeated.append(actor)
                        self.recovering_slimes.discard(actor)
                        self.enemy_slots[self.enemy_slots.index(actor)] = None
                        if self.inspected_actor is actor:
                            self.inspected_actor = self.enemy_slots[0]
                    self.start_enemy_turn()
            return
        if self.death_elapsed is not None:
            self.death_elapsed += dt
        if self.move_elapsed is not None:
            self.move_elapsed += dt
            if self.move_elapsed >= MOVE_SECONDS:
                self.move_elapsed = None
                self.start_enemy_turn()
            return
        if self.enemy_motions:
            self.update_enemy_motions(dt)
            return
        if self.enemy_elapsed is not None:
            self.update_enemy_attack(dt)
            return
        if self.attack_elapsed is None:
            if self.death_elapsed is not None and self.death_elapsed >= self.enemy_death_duration(self.enemy):
                self.retire_front()
            return
        previous = self.attack_elapsed
        self.attack_elapsed += dt
        # WAV playback stays at normal speed even when combat runs at x2.
        swing_time = max(0.0, self.impact_time - SWING_PEAK_SECONDS * self.app.battle_speed)
        if previous <= swing_time < self.attack_elapsed:
            play_sound(self.app, 'swing')
        if previous < self.impact_time <= self.attack_elapsed:
            force_critical = self.debug_critical_pending
            self.debug_critical_pending = False
            if self.attack_blocked:
                play_sound(self.app, 'guard')
                self.combat_popup = ('방어', self.enemy_home_x, FLOOR - 58, 0.0)
                self.record(f'{self.enemy_name}이(가) {DIRECTIONS[self.selected]} 공격을 막았다  ·  피해 0')
            elif (not force_critical
                  and not self.is_lich
                  and randrange(1000) < min(250, 5 * self.enemy.agility + self.enemy.luck)):
                self.player_attack_evaded = True
                play_sound(self.app, 'dash')
                self.combat_popup = ('MISS', self.enemy_home_x, FLOOR - 58, 0.0)
                self.record(f'{self.enemy_name}이(가) {DIRECTIONS[self.selected]} 공격을 피했다  ·  피해 0')
            else:
                hp_before = self.enemy.hp
                damage, critical = roll_player_damage(
                    self.player.stat_value('strength'), self.player.stat_value('luck'),
                    base_attack=self.player.base_attack, force_critical=force_critical)
                self.enemy.take_damage(damage)
                self.field.tutorial.preserve_first_practice(self)
                if self.enemy.hp == 0:
                    self.death_elapsed = -self.enemy_hit_duration(self.enemy)
                damage = hp_before - self.enemy.hp
                self.player_attack_landed = damage > 0
                if damage > 0:
                    play_sound(self.app, 'greatsword_hit')
                    self.rituals.interrupt(self.enemy)
                self.player_impact_critical = critical
                label = f'-{damage}!' if critical else f'-{damage}'
                self.combat_popup = (label, self.enemy_home_x, FLOOR - 58, 0.0)
                result = '치명타!' if critical else '공격 성공!'
                self.record(f'{DIRECTIONS[self.selected]} {result}  {self.enemy_name} HP -{damage}')
            # Render the contact frame even if a slow update crossed its start.
            self.rituals.player_attacks += 1
            self.attack_elapsed = self.impact_time
            self.player_impact_elapsed = 0.0
            if self.attack_blocked:
                self.hit_stop_left = PLAYER_BLOCK_STOP
            elif not self.player_attack_evaded:
                self.hit_stop_left = .18 if self.player_impact_critical else PLAYER_HIT_STOP
            return

        if self.attack_elapsed >= PLAYER_FOCUS_ENTER_SECONDS + self.attack_duration + PLAYER_FOCUS_EXIT_SECONDS:
            self.attack_elapsed = None
            if self.enemy.hp == 0:
                self.record(f'{self.enemy_name}를 쓰러뜨렸다!')
            else:
                self.start_enemy_turn()

    def slash_impact_strength(self):
        if (self.attack_elapsed is None or self.attack_blocked or self.player_attack_evaded
                or self.attack_elapsed < self.impact_time):
            return 0.0
        return max(0.0, 1 - (self.attack_elapsed - self.impact_time) / SLASH_RECOIL_SECONDS)

    def slash_attack_time(self, time):
        if time < self.slash_prep_duration - 1e-8:
            return time
        recovery = time - self.slash_prep_duration - SLASH_HIGHLIGHT_SECONDS
        if recovery < -1e-8:
            return None
        # Sample just below the next frame boundary so the first reverse pose is frame 6.
        return max(0.0, self.slash_prep_duration - recovery - 1e-6)

    def player_focus_strength(self):
        if self.attack_elapsed is None:
            return 0.0
        elapsed = self.attack_elapsed
        if elapsed < PLAYER_FOCUS_ENTER_SECONDS:
            progress = elapsed / PLAYER_FOCUS_ENTER_SECONDS
            return progress * progress * (3 - 2 * progress)
        release_start = PLAYER_FOCUS_ENTER_SECONDS + self.attack_duration
        if elapsed <= release_start:
            return 1.0
        progress = min(1.0, (elapsed - release_start) / PLAYER_FOCUS_EXIT_SECONDS)
        return 1 - progress * progress * (3 - 2 * progress)

    def render_zoom(self, actor, zoom):
        if self.melee_focus_strength() and actor is not self.player and actor is not self.focus_actor():
            return 1.0
        return zoom

    def enemy_uses_focus(self):
        return (self.enemy_elapsed is not None and self.active_enemy is not None
                and getattr(self.active_enemy, 'melee_attack_style', 'contact') == 'contact')

    def enemy_focus_strength(self):
        if not self.enemy_uses_focus():
            return 0.0
        if isinstance(self.active_enemy, Slime):
            elapsed = self.enemy_elapsed
            if elapsed < self.active_enemy.melee_prep_time:
                progress = elapsed / self.active_enemy.melee_prep_time
                return progress * progress * (3 - 2 * progress)
            release_start = self.enemy_impact_time + self.active_enemy.melee_highlight_time
            progress = max(0.0, min(1.0, (elapsed - release_start) / self.active_enemy.melee_return_time))
            return 1 - progress * progress * (3 - 2 * progress)
        if self.enemy_elapsed < PLAYER_FOCUS_ENTER_SECONDS:
            progress = self.enemy_elapsed / PLAYER_FOCUS_ENTER_SECONDS
            return progress * progress * (3 - 2 * progress)
        release_start = self.enemy_attack_duration - PLAYER_FOCUS_EXIT_SECONDS
        if self.enemy_elapsed <= release_start:
            return 1.0
        progress = min(1.0, (self.enemy_elapsed - release_start) / PLAYER_FOCUS_EXIT_SECONDS)
        return 1 - progress * progress * (3 - 2 * progress)

    def melee_focus_strength(self):
        if self.item_action is not None:
            return self.holy_water_throw.strength(self)
        return self.player_focus_strength() if self.attack_elapsed is not None else self.enemy_focus_strength()

    def focus_actor(self):
        if self.item_action is not None:
            return self.item_action.actor
        return self.enemy if self.attack_elapsed is not None else self.active_enemy

    def enemy_draw_x(self, actor):
        home_x = self.enemy_x(actor)
        if self.enemy_uses_focus() and actor is self.active_enemy:
            if isinstance(actor, Slime):
                return self.slime_attack_pose(actor).x
            target_x = self.player_x + ENEMY_FOCUS_DISTANCE
            return home_x + (target_x - home_x) * self.enemy_focus_strength()
        return home_x

    def slime_attack_pose(self, actor):
        """Presentation coordinates; field position and formation slots stay intact."""
        elapsed = self.enemy_elapsed
        home_x = self.enemy_x(actor)
        landing_x = self.player_x + SLIME_CONTACT_OFFSET_X
        landing_y = FLOOR - SLIME_CONTACT_HEIGHT
        apex_x = landing_x + 34
        release_start = self.enemy_impact_time + actor.melee_highlight_time
        if elapsed < actor.melee_prep_time:
            # Compress first, then leap while the camera closes in.
            jump = max(0.0, (elapsed / actor.melee_prep_time - .35) / .65)
            jump = 1 - (1 - jump) ** 2
            return SimpleNamespace(x=home_x + (apex_x - home_x) * jump,
                                   y=FLOOR + (landing_y - SLIME_JUMP_HEIGHT - FLOOR) * jump,
                                   scale=1.0,
                                   angle=0.0, frame=0)
        if elapsed < self.enemy_impact_time:
            fall = min(1.0, (elapsed - actor.melee_prep_time) / actor.melee_dive_time)
            fall *= fall
            return SimpleNamespace(x=apex_x + (landing_x - apex_x) * fall,
                                   y=landing_y - SLIME_JUMP_HEIGHT * (1 - fall),
                                   scale=1.0,
                                   angle=SLIME_HIGHLIGHT_ANGLE * fall, frame=1)
        if elapsed < release_start:
            return SimpleNamespace(x=landing_x, y=landing_y, scale=1.0,
                                   angle=SLIME_HIGHLIGHT_ANGLE, frame=1)
        progress = min(1.0, (elapsed - release_start) / actor.melee_return_time)
        smooth = progress * progress * (3 - 2 * progress)
        return SimpleNamespace(x=landing_x + (home_x - landing_x) * smooth,
                               y=landing_y + (FLOOR - landing_y) * smooth,
                               scale=1.0,
                               angle=SLIME_HIGHLIGHT_ANGLE * (1 - smooth),
                               frame=2 if progress < .65 else 0)

    def impact_zoom(self):
        if self.item_action is not None:
            return 1 + .26 * self.holy_water_throw.strength(self)
        if self.attack_elapsed is not None:
            amount = PLAYER_FOCUS_ZOOM + (.06 if self.player_impact_critical else 0)
            return 1 + amount * self.player_focus_strength()
        elif self.enemy_uses_focus():
            amount = PLAYER_FOCUS_ZOOM + (.06 if self.enemy_impact_critical else 0)
            return 1 + amount * self.enemy_focus_strength()
        elif self.rituals.impact_age is not None and self.rituals.impact_age < .30:
            return 1 + .12 * (1 - self.rituals.impact_age / .30)
        elif (self.enemy_elapsed is not None and self.selected != self.enemy_direction
              and not self.enemy_attack_evaded):
            elapsed = self.enemy_elapsed - self.enemy_impact_time
        else:
            return 1.0
        if not 0 <= elapsed < SLASH_HIGHLIGHT_SECONDS:
            return 1.0
        release = min(1.0, (SLASH_HIGHLIGHT_SECONDS - elapsed) / .10)
        return 1 + SLASH_ZOOM_FACTOR * release**2

    def zoom_point(self, x, y, zoom):
        if self.item_action is not None:
            focus_x, focus_y = (self.player_x + self.enemy_x(self.item_action.actor)) / 2, FLOOR
        elif self.attack_elapsed is not None:
            focus_x, focus_y = (STRIKE_X + self.enemy_x(self.enemy)) / 2, FLOOR
        elif self.enemy_uses_focus():
            focus_x, focus_y = self.player_x + ENEMY_FOCUS_DISTANCE / 2, FLOOR
        elif self.rituals.impact_age is not None and self.rituals.impact_age < .30:
            focus_x, focus_y = self.player_x + 50, FLOOR
        elif self.enemy_elapsed is None:
            focus_x, focus_y = SLASH_ZOOM_FOCUS
        elif isinstance(self.active_enemy, Lich):
            focus_x, focus_y = (self.player_x + self.actor_x(self.active_enemy)) / 2, FLOOR - 51
        else:
            focus_x, focus_y = self.player_x + 15.5, FLOOR - 51
        shake_x = shake_y = 0
        elapsed = self.player_impact_elapsed
        if (self.attack_elapsed is not None and elapsed is not None
                and elapsed < .18 and not self.player_attack_evaded):
            amount = (1 if self.attack_blocked else 4 if self.player_impact_critical else 3) * (1 - elapsed / .18)
            shake_x = round(amount) * (1 if int(elapsed * 60) % 2 else -1)
            shake_y = round(amount / 2) * (1 if int(elapsed * 45) % 2 else -1)
        elif (self.enemy_uses_focus() and self.enemy_impact_elapsed is not None
              and not self.enemy_attack_evaded):
            elapsed = self.enemy_impact_elapsed
            guarded = self.selected == self.enemy_direction
            slam = isinstance(self.active_enemy, Slime)
            duration = SLIME_SHAKE_SECONDS if slam else .18
            if elapsed < duration:
                strength = (3 if guarded else 8 if self.enemy_impact_critical else 6) if slam else (
                    1 if guarded else 4 if self.enemy_impact_critical else 3)
                amount = strength * (1 - elapsed / duration)
                shake_x = round(amount) * (1 if int(elapsed * 60) % 2 else -1)
                shake_y = round(amount if slam else amount / 2) * (1 if int(elapsed * 45) % 2 else -1)
        if (self.rituals.impact_age is not None and self.rituals.impact_age < .25
                and self.attack_elapsed is None):
            elapsed = self.rituals.impact_age
            amount = 5 * (1 - elapsed / .25)
            shake_x = round(amount) * (1 if int(elapsed * 60) % 2 else -1)
            shake_y = round(amount / 2) * (1 if int(elapsed * 45) % 2 else -1)
        return (focus_x + (x - focus_x) * zoom + shake_x,
                focus_y + (y - focus_y) * zoom + shake_y)

    def actor_x(self, actor):
        return self.enemy_draw_x(actor)

    def enemy_light_y(self, actor):
        if isinstance(actor, Slime) and self.enemy_uses_focus() and actor is self.active_enemy:
            attack = self.slime_attack_pose(actor)
            return attack.y - 45 * attack.scale
        return FLOOR - 45

    def draw_slime(self, art, zoom=1.0, actor=None, slot=0):
        actor = self.enemy if actor is None else actor
        front = actor is self.enemy
        casting = actor is self.active_enemy and self.enemy_elapsed is not None
        hit_elapsed = None
        death_elapsed = self.death_elapsed if front else None
        alpha = 255
        if front and self.attack_elapsed is not None:
            elapsed_since_hit = self.attack_elapsed - self.impact_time
            if self.player_attack_evaded:
                progress = min(1.0, elapsed_since_hit / DODGE_FADE_SECONDS)
                alpha = round(105 + 150 * progress)
            elif 0 <= elapsed_since_hit < art.HIT_DURATION:
                hit_elapsed = elapsed_since_hit
        if (self.item_action is not None and self.item_action.actor is actor
                and self.item_action.elapsed >= 0):
            hit_elapsed = self.item_action.elapsed
            death_elapsed = (hit_elapsed - art.HIT_DURATION if actor.hp == 0 else None)
        if death_elapsed is not None:
            if death_elapsed < 0:
                death_elapsed = None
            elif death_elapsed >= art.DEATH_DURATION:
                return
            else:
                hit_elapsed = None
        pose = self.slime_pose
        home_x = self.enemy_x(actor)
        pose.x, pose.y, pose.frame, pose.facing, pose.scale = home_x, FLOOR, 0, -1, 2
        motion = self.enemy_motions.get(actor)
        if motion is not None:
            pose.frame = int(motion.elapsed * art.motion['fps']) % art.motion['frameCount']
            pose.facing = -1 if motion.target < motion.start else 1
        if front:
            pose.x += SLASH_RECOIL_PIXELS * self.slash_impact_strength() ** 2
        attack_pose = None
        attack_angle = 0.0
        if casting:
            attack = self.slime_attack_pose(actor)
            pose.x, pose.y = attack.x, attack.y
            pose.scale *= attack.scale
            attack_pose, attack_angle = attack.frame, attack.angle
        pose.x, pose.y = self.zoom_point(pose.x, pose.y, zoom)
        pose.scale *= zoom
        art.draw(pose, 0, SCALE, NATIVE_WIDTH, hit_elapsed=hit_elapsed,
                 attack_pose=attack_pose, attack_angle=attack_angle,
                 death_elapsed=death_elapsed,
                 guarded=front and self.attack_blocked and self.item_action is None, alpha=alpha)

    def draw_lich(self, art, zoom=1.0, actor=None, slot=0):
        actor = self.enemy if actor is None else actor
        front = actor is self.enemy
        death_elapsed = self.death_elapsed if front else None
        item_hit = (self.item_action is not None and self.item_action.actor is actor
                    and self.item_action.elapsed >= 0)
        if item_hit and actor.hp == 0:
            death_elapsed = self.item_action.elapsed
        if death_elapsed is not None and death_elapsed >= art.DEATH_DURATION:
            return
        hit_elapsed = (self.item_action.elapsed if item_hit else
                       self.attack_elapsed - self.impact_time
                       if front and self.attack_elapsed is not None else -1)
        recoil = (12 * max(0.0, 1 - hit_elapsed / .24) ** 2
                  if hit_elapsed >= 0 and self.player_attack_landed else 0)
        attacking = self.enemy_elapsed is not None and actor is self.active_enemy and death_elapsed is None
        ritual_frame = self.rituals.frame(actor)
        holding = self.rituals.steady_hand(actor)
        summon_frame = self.summons.frame(actor)
        if summon_frame is not None:
            ritual_frame = summon_frame
            holding = self.summons.holding(actor)
        if attacking and ritual_frame is None:
            lower_start = self.enemy_attack_duration - LOWER_SECONDS
            if self.enemy_elapsed < RAISE_SECONDS:
                ritual_frame = min(6, int(self.enemy_elapsed / RAISE_SECONDS * 7))
            elif self.enemy_elapsed < lower_start:
                ritual_frame = 6 + int((self.enemy_elapsed - RAISE_SECONDS) * 6) % 3
                holding = True
            else:
                ritual_frame = min(12, 9 + int((self.enemy_elapsed - lower_start) / LOWER_SECONDS * 4))
        height = art.FRAME_HEIGHT
        center_offset_y = 0.0
        if death_elapsed is not None:
            frame = min(art.DEATH_FRAME_COUNT - 1, int(death_elapsed * art.DEATH_FPS))
            sprite = art.melee_death_frames[frame]
            width = art.FRAME_WIDTH
        elif ritual_frame is not None:
            sprite = art.melee_ritual_frames[ritual_frame]
            width = art.FRAME_WIDTH
            # Same original body pixels, with 45px top and 8px bottom padding.
            # Scale and anchor the body exactly like the 128x171 hover source.
            height *= sprite.h / 171
            center_offset_y = (sprite.h / 2 - 45 - 171 / 2) * art.FRAME_HEIGHT * 2 / 171
        else:
            frame = int(self.idle_elapsed * 10) % art.FRAME_COUNT
            hover_frame = frame if frame < len(art.melee_frames) else art.FRAME_COUNT - frame
            sprite = art.melee_frames[hover_frame]
            width = art.FRAME_WIDTH
        home_x = self.enemy_x(actor)
        center_x, center_y = self.zoom_point(home_x + recoil,
                                             FLOOR - 72 + center_offset_y, zoom)
        blue_guard = not item_hit and self.attack_blocked and 0 <= hit_elapsed < .12
        red_hit = 0 <= hit_elapsed < .18 and (self.player_attack_landed or item_hit)
        self.rituals.draw_aura(actor, zoom)
        if blue_guard:
            p2d.SDL_SetTextureColorMod(sprite.texture, 100, 105, 255)
        elif red_hit:
            p2d.SDL_SetTextureColorMod(sprite.texture, 255, 64, 55)
        try:
            if ritual_frame is not None and death_elapsed is None and holding:
                tint = (100, 105, 255) if blue_guard else (255, 64, 55) if red_hit else (255, 255, 255)
                art.draw_ritual_holding(ritual_frame, center_x * SCALE, center_y * SCALE,
                                        round(width * 2 * zoom * SCALE),
                                        round(height * 2 * zoom * SCALE), tint)
            else:
                sprite.clip_composite_draw(0, 0, sprite.w, sprite.h, 0, '',
                                           round(center_x * SCALE), round((NATIVE_HEIGHT - center_y) * SCALE),
                                           round(width * 2 * zoom * SCALE),
                                           round(height * 2 * zoom * SCALE))
        finally:
            if blue_guard or red_hit:
                p2d.SDL_SetTextureColorMod(sprite.texture, 255, 255, 255)

    def player_in_hit_stop(self):
        return self.enemy_elapsed is not None and self.hit_stop_left > 0

    def enemy_contact_stop(self):
        if not self.enemy_uses_focus():
            return IMPACT_HIT_STOP
        slam = isinstance(self.active_enemy, Slime)
        if self.selected == self.enemy_direction:
            return .13 if slam else PLAYER_BLOCK_STOP
        if self.enemy_impact_critical:
            return .22 if slam else .18
        return .18 if slam else PLAYER_HIT_STOP

    def player_draw_x(self):
        # Presentation-only spacing follows the zoom; the party slot never moves.
        return self.player_x + (STRIKE_X - self.player_x) * self.player_focus_strength()

    def draw_companion(self, zoom=1.0):
        if self.companion is None:
            return
        actor = self.companion
        frame = actor.frame
        sheet = actor.sheet
        x, y = self.zoom_point(PLAYER_SLOTS[actor.slot], FLOOR - 54, zoom)
        size = actor.frame_size * actor.DRAW_SCALE * zoom
        sheet.clip_composite_draw(
            (frame % actor.columns) * actor.frame_size,
            sheet.h - (frame // actor.columns + 1) * actor.frame_size,
            actor.frame_size, actor.frame_size, 0, '',
            round(x * SCALE), round((NATIVE_HEIGHT - y) * SCALE),
            round(size * SCALE), round(size * SCALE))

    def draw_mercenary(self, zoom=1.0):
        if self.holy_water_throw.draw_pose(self, zoom, FLOOR):
            return
        if self.rituals.impact_age is not None and self.rituals.impact_age < MERCENARY_REACTION_DURATION:
            x, y = self.zoom_point(self.player_x, FLOOR, zoom)
            self.field.assets.draw_mercenary_hit(x, y, 1, 0, self.rituals.impact_age,
                                                 actor_scale=2 * zoom, guarded=False)
            return
        if (self.enemy_elapsed is not None and self.enemy_elapsed >= self.enemy_impact_time
                and not self.enemy_attack_evaded):
            since_contact = self.enemy_elapsed - self.enemy_impact_time
            guarded = self.selected == self.enemy_direction
            contact_stop = self.enemy_contact_stop()
            elapsed = since_contact if guarded else max(0.0, since_contact + contact_stop - self.hit_stop_left)
            if elapsed < MERCENARY_REACTION_DURATION:
                x, y = self.zoom_point(self.player_x, FLOOR, zoom)
                self.field.assets.draw_mercenary_hit(x, y, 1, 0, elapsed,
                                                     actor_scale=2 * zoom, guarded=guarded)
                return
        elapsed = self.attack_elapsed
        x = self.player_draw_x()
        if elapsed is None:
            if self.move_elapsed is not None:
                clip, time = 'walk', self.move_elapsed
                facing = 1 if self.move_to > self.move_from else -1
            else:
                clip, time, facing = 'idle', self.idle_elapsed, 1
        elif elapsed < PLAYER_FOCUS_ENTER_SECONDS:
            clip, time, facing = 'idle', self.idle_elapsed, 1
        elif elapsed < PLAYER_FOCUS_ENTER_SECONDS + self.attack_duration:
            clip = 'attack'
            time, facing = self.slash_attack_time(elapsed - PLAYER_FOCUS_ENTER_SECONDS), 1
        else:
            clip, time, facing = 'idle', self.idle_elapsed, 1
        x, y = self.zoom_point(x, FLOOR, zoom)
        if time is None:
            if self.selected != UPPER_ATTACK:
                image, (pivot_x, pivot_y) = self.slash_highlights[self.selected]
                scale = 2 * zoom * SCALE
                image.draw(round(x * SCALE + (image.w / 2 - pivot_x) * scale),
                           round((NATIVE_HEIGHT - y) * SCALE - (image.h / 2 - pivot_y) * scale),
                           round(image.w * scale), round(image.h * scale))
                return
            time = self.attack_frames[UPPER_HIGHLIGHT_FRAME]['time']
        alpha = 255
        if self.enemy_attack_evaded and self.enemy_elapsed is not None:
            progress = min(1.0, (self.enemy_elapsed - self.enemy_impact_time) / DODGE_FADE_SECONDS)
            alpha = round(105 + 150 * progress)
        self.field.assets.draw_character(
            clip, time, x, y, facing, 0, actor_scale=2 * zoom, melee_detail=True, alpha=alpha)

    def save(self):
        if self.cause != 'debug':
            self.field.save()

    def fade_to(self, destination):
        from game.scenes.melee_exit import MeleeExitScene
        self.app.scene = MeleeExitScene(self.app, self, destination)

    def use_item(self, index):
        if not self.can_act():
            return
        self.preview_index = index
        item = ITEMS.get(self.field.chests.quick_slots[index])
        target = None
        if isinstance(item, TargetedItem):
            target = self.inspected_actor
            if target not in self.enemy_slots or target is None or target.hp <= 0:
                target = self.enemy_slots[0]
        if isinstance(item, TargetedItem) and target is not None and target.hp > 0:
            # Reserve the action now; consume and apply damage only on bottle impact.
            self.item_action = SimpleNamespace(
                actor=target, index=index, item=item, applied=False,
                elapsed=-HolyWaterThrow.IMPACT_TIME, duration=.5)
            self.item_page = False
            self.pointer = None
            return
        consumed, message = self.field.chests.use_quick_slot(
            index, persist=self.cause != 'debug', target=target)
        self.item_message = message
        if consumed:
            self.record(message)
            self.start_enemy_turn()

    def handle_event(self, event):
        if self.dialogue.active:
            self.dialogue.handle_event(event)
            self.pointer = None
            return
        if event.type == p2d.SDL_MOUSEMOTION:
            self.pointer = (event.x / SCALE, event.y / SCALE)
        elif (event.type == p2d.SDL_WINDOWEVENT
              and getattr(event, 'event', None) == p2d.SDL_WINDOWEVENT_FOCUS_LOST):
            self.pointer = None
        elif event.type == p2d.SDL_KEYDOWN:
            if event.key == p2d.SDLK_ESCAPE:
                if self.item_page:
                    self.item_page = False
                else:
                    self.save()
                    self.app.show_title()
                    self.fade_to(self.app.scene)
            elif event.key in KEYS:
                self.choose_direction(KEYS.index(event.key))
            elif event.key in (p2d.SDLK_LEFT, p2d.SDLK_a):
                self.move_player(-1)
            elif event.key in (p2d.SDLK_RIGHT, p2d.SDLK_d):
                self.move_player(1)
        elif event.type == p2d.SDL_MOUSEBUTTONDOWN and event.button == p2d.SDL_BUTTON_LEFT:
            x, y = event.x / SCALE, event.y / SCALE
            for speed, bounds in SPEED_BUTTONS:
                if drawing.contains(bounds, x, y):
                    self.app.battle_speed = speed
                    return
            if y < FLOOR:
                actor = self.ally_at(x, y) or self.enemy_at(x, y)
                if actor is not None:
                    self.inspected_actor = actor
                    return
            if drawing.contains(ITEM_BUTTON, x, y) and self.can_act():
                self.item_page = not self.item_page
                self.item_message = ''
                if self.item_page:
                    self.preview_index = next((slot for slot, item in enumerate(self.field.chests.quick_slots)
                                               if item is not None), self.preview_index)
            else:
                for index, bounds in enumerate(BUTTONS):
                    if drawing.contains(bounds, x, y):
                        self.choose_direction(index)
                        break

    def draw_skeleton(self, actor, zoom):
        art = self.skeleton_art
        front = actor is self.enemy
        death_age = self.death_elapsed if front else None
        reaction_age = None
        guarded = False
        if front and self.attack_elapsed is not None and not self.player_attack_evaded:
            since_contact = self.attack_elapsed - self.impact_time
            if since_contact >= 0 and (self.attack_blocked or self.player_attack_landed):
                reaction_age = since_contact
                guarded = self.attack_blocked
        if (self.item_action is not None and self.item_action.actor is actor
                and self.item_action.elapsed >= 0):
            reaction_age = self.item_action.elapsed
            guarded = False
            if actor.hp == 0:
                death_age = reaction_age - art.HIT_DURATION

        motion = self.enemy_motions.get(actor)
        arriving = self.summons.arrivals.get(actor)
        attacking = self.enemy_elapsed is not None and self.active_enemy is actor
        tint = (255, 255, 255)
        if death_age is not None and death_age >= 0:
            clip, elapsed = 'death', death_age
        elif reaction_age is not None and reaction_age < (art.GUARD_DURATION if guarded else art.HIT_DURATION):
            clip, elapsed = ('guard' if guarded else 'hit'), reaction_age
            if reaction_age < (.12 if guarded else .18):
                tint = (100, 105, 255) if guarded else (255, 64, 55)
        elif arriving is not None:
            clip, elapsed = 'summon', arriving
        elif attacking:
            clip, elapsed = 'attack', self.enemy_elapsed
        elif motion is not None:
            clip, elapsed = 'walk', motion.elapsed
        else:
            clip, elapsed = 'idle', self.idle_elapsed

        x = self.enemy_draw_x(actor)
        if front:
            x += SLASH_RECOIL_PIXELS * self.slash_impact_strength() ** 2
        art.draw(clip, elapsed, x, FLOOR, zoom, self.zoom_point, tint)

    def draw_enemy_actor(self, actor, zoom, slot):
        if isinstance(actor, Lich):
            self.draw_lich(self.field.assets.lich_art, zoom, actor, slot)
        elif isinstance(actor, SkeletonSoldier):
            self.draw_skeleton(actor, zoom)
        else:
            self.draw_slime(self.field.assets.slime_art, zoom, actor, slot)

    def draw_enemies(self, zoom, *, exclude=None):
        for slot in (2, 1, 0):
            actor = self.enemy_slots[slot]
            if actor is None or actor is exclude:
                continue
            self.draw_enemy_actor(actor, zoom, slot)

    def draw_selection(self, zoom):
        actor = self.inspected_actor
        if actor is None or (actor not in self.enemy_slots and actor not in self.ally_slots):
            return
        zoom = self.render_zoom(actor, zoom)
        x, half, top, bottom = self.selection_bounds(actor)
        if x < -48 or x > NATIVE_WIDTH + 48:
            return
        for side in (-1, 1):
            for edge_y, vertical in ((top, 1), (bottom, -1)):
                corner_x, corner_y = self.zoom_point(x + side * half, edge_y, zoom)
                inner_x = corner_x - side * 8 * zoom
                drawing.rectangle((min(corner_x, inner_x), corner_y,
                                   max(corner_x, inner_x), corner_y + 2 * zoom),
                                  GOLD, filled=True)
                vertical_x = corner_x if side < 0 else corner_x - 2 * zoom
                drawing.rectangle((vertical_x,
                                   corner_y if vertical > 0 else corner_y - 8 * zoom,
                                   vertical_x + 2 * zoom,
                                   corner_y + 8 * zoom if vertical > 0 else corner_y),
                                  GOLD, filled=True)

    def draw_enemy_hp(self):
        for actor in self.enemy_slots:
            if actor is None:
                continue
            slot = self.enemy_slots.index(actor)
            x = (ENEMY_SLOTS[slot] if actor is self.active_enemy and self.enemy_elapsed is not None
                 else self.enemy_x(actor))
            if x < -28 or x > NATIVE_WIDTH + 28:
                continue
            y = FLOOR + 11
            half = 27
            top, bottom = y - 7, y + 7
            drawing.rectangle((x - half, top, x + half, bottom),
                              GOLD if actor is self.inspected_actor else (90, 80, 80), filled=True)
            drawing.rectangle((x - half + 1, top + 1, x + half - 1, bottom - 1),
                              (69, 37, 43), filled=True)
            fill = (2 * half - 4) * max(0, actor.hp) / actor.max_hp
            if fill > 0:
                drawing.rectangle((x - half + 2, top + 2,
                                   x - half + 2 + fill, bottom - 2),
                                  (179, 57, 72), filled=True)
            label = f'{actor.hp}/{actor.max_hp}'
            self.hud_text(x + 1, y + 1, label, 48, (30, 17, 23), center=True, compact=True)
            self.hud_text(x, y, label, 48, (250, 240, 223), center=True, compact=True)

    def attack_hit_chance(self, index=None):
        index = self.preview_index if index is None else index
        guided_chance = self.rituals.tutorial_attack_chance(self.enemy, index)
        if guided_chance is not None:
            return guided_chance
        if self.player.base_attack == 0:
            return 0.0
        if self.debug_critical_pending:
            return 1.0
        dodge = (0.0 if self.is_lich else
                 min(250, 5 * self.enemy.agility + self.enemy.luck) / 1000)
        return (2 / 3) * (1 - dodge)

    def action_preview(self):
        hovered_index = next((index for index, bounds in enumerate(BUTTONS)
                              if self.hovered(bounds)), None)
        if hovered_index is not None and self.can_choose():
            self.preview_index = hovered_index
        index = self.preview_index
        if self.player.hp == 0:
            return '전투 패배', 'ESC를 눌러 메인으로 이동'
        if self.summons.busy:
            return '해골 병사 소환', '리치가 병사를 부르고 있습니다'
        if self.rituals.busy:
            if self.rituals.action.kind == 'complete' and self.rituals.action.hit:
                return '마법 공격', '강력한 마법 발동 중'
            if self.rituals.action.kind == 'cancel':
                return '시전 중단', '리치의 집중이 끊겼다'
            return '집중', '리치가 주문을 외운다'
        if self.enemy_direction is not None:
            probability = (self.enemy_forecast[index] if self.enemy_forecast else 1 / 3)
            return f'{DIRECTIONS[index]} 방어', f'방어 확률 {probability:.1%}'
        if self.enemy_motions:
            return '몬스터 이동 중', '이동이 끝나면 행동 선택'
        if self.attack_elapsed is not None:
            return f'{DIRECTIONS[self.selected]} 공격', '공격 진행 중'
        if self.item_action is not None:
            return '성수 사용', '선택한 적에게 고정 피해 30'
        if self.item_page:
            item_id = self.field.chests.quick_slots[index]
            if item_id is None:
                return '아이템 선택', self.item_message or '등록된 아이템이 없습니다'
            item = ITEMS[item_id]
            return item.name, self.item_message or item.description
        return f'{DIRECTIONS[index]} 공격', f'적중 확률 {self.attack_hit_chance(index):.1%}'

    def draw_combat_hud(self):
        ivory = (240, 231, 207)
        muted = (181, 174, 169)
        # Match the left frame to the current layout instead of the baked two-row skin.
        panel((8, 250, 336, 355), (29, 29, 41), (174, 134, 81))
        drawing.rectangle((10, 252, 334, 353), (76, 70, 77))
        drawing.rectangle((16, 255, 330, 315), (29, 29, 41), filled=True)
        title, detail = self.action_preview()
        self.hud_text(88, 271, title, 140, GOLD, center=True)
        self.hud_text(88, 289, detail, 140, ivory, center=True)

        can_choose = self.can_choose()
        guarding = self.enemy_direction is not None
        displayed_items = (self.field.chests.quick_slots if self.item_page and not guarding
                           else (None, None, None))
        hover_index = next((index for index, bounds in enumerate(BUTTONS)
                            if can_choose and self.hovered(bounds)), None)
        draw_bag_quick_slots(self.field.field_quick_hud, self.field.inventory.quick_badges,
                             BUTTONS, self.field.chests.icons, displayed_items, hovered=hover_index,
                             counts=self.field.chests.quick_counts, font=self.app.resources.small)
        for index, (bounds, direction) in enumerate(zip(BUTTONS, DIRECTIONS)):
            left, top, right, bottom = bounds
            if ((self.attack_elapsed is not None or self.enemy_elapsed is not None)
                    and self.selected == index):
                drawing.rectangle(bounds, GOLD)
            color = ivory if can_choose else muted
            if self.item_page and not guarding:
                continue
            if guarding and self.enemy_forecast is not None:
                self.hud_text((left + right) / 2, top + 10, direction,
                              right - left - 6, color, center=True, compact=True)
                self.hud_text((left + right) / 2, top + 21,
                              f'{self.enemy_forecast[index]:.1%}', right - left - 6,
                              GOLD, center=True, compact=True)
            elif self.rituals.tutorial_attack_chance(self.enemy, index) is not None:
                chance = self.attack_hit_chance(index)
                if chance == 1.0:
                    drawing.rectangle(bounds, GOLD)
                self.hud_text((left + right) / 2, top + 10, direction,
                              right - left - 6, color, center=True, compact=True)
                self.hud_text((left + right) / 2, top + 21,
                              f'{chance:.0%}', right - left - 6,
                              GOLD if chance == 1.0 else muted, center=True, compact=True)
            else:
                self.hud_text((left + right) / 2, top + 17, direction,
                              right - left - 6, color, center=True)
        # Reuse the slot artwork edges without its numbered badge.
        left, top, right, bottom = ITEM_BUTTON
        sheet = self.field.field_quick_hud
        drawing.rectangle(ITEM_BUTTON, (17, 21, 32), filled=True)
        for sx, sy, sw, sh, x, y, width, height in (
                (14, 33, 47, 4, left + 17.5, top + 1.5, 35, 3),
                (14, 37, 4, 36, left + 1.5, top + 18, 3, 29),
                (57, 37, 4, 36, right - 1.5, top + 18, 3, 29),
                (18, 77, 10, 3, left + 17.5, bottom - 1, 35, 2)):
            sheet.clip_draw(sx, sheet.h - sy - sh, sw, sh,
                            round(x * SCALE), round((NATIVE_HEIGHT - y) * SCALE),
                            width * SCALE, height * SCALE)
        self.switch_icon.draw(round((ITEM_BUTTON[0] + ITEM_BUTTON[2]) / 2 * SCALE),
                              round((NATIVE_HEIGHT - (ITEM_BUTTON[1] + ITEM_BUTTON[3]) / 2) * SCALE),
                              24 * SCALE, 24 * SCALE)

        base = self.player.base_attack
        strength = self.player.stat_value('strength')
        luck = self.player.stat_value('luck')
        agility = self.player.stat_value('agility')
        middle = apply_strength(base, strength) if base else 0
        damage = f'{max(0, middle - 2)}~{middle + 2}' if base else '0'
        critical = min(200, max(0, 4 + luck)) / 2 if base else 0
        dodge = min(250, max(0, 5 * agility + luck)) / 10
        # Use the whole lower-left area for the four combat stats.
        panel((14, 300, 330, 352), (20, 20, 29), (82, 78, 90))
        rows = (
            ('공격력', damage),
            ('방어력', f'물리 {self.player.physical_defense} · 마법 {self.player.magic_defense}'),
            ('치명타', f'{critical:.1f}%'),
            ('회피', f'{dodge:.1f}%'),
        )
        for row, (label, value) in enumerate(rows):
            y = 307 + row * 12
            self.hud_text(20, y, label, 90, ivory, compact=True)
            text_width = self.app.resources.compact.measure(value)[0]
            self.hud_text(324 - min(208, text_width), y, value, 208, ivory, compact=True)

        actor = self.inspected_actor
        if actor is None or (actor not in self.enemy_slots and actor not in self.ally_slots):
            actor = self.enemy_slots[0]
            self.inspected_actor = actor
        if actor is None:
            return
        self.hud_text(489, 285, '용병' if actor is self.player else actor.melee_name, 260, ivory, center=True)
        self.hud_text(352, 317, 'HP', 22, ivory, compact=True)
        drawing.rectangle((377, 313, 621, 319), (40, 33, 43), filled=True)
        has_hp = actor.hp is not None and actor.max_hp is not None and actor.max_hp > 0
        if has_hp and actor.hp > 0:
            drawing.rectangle((377, 313, 377 + 244 * actor.hp / actor.max_hp, 319),
                              (156, 54, 70), filled=True)
        self.hud_text(500, 316, f'{actor.hp}/{actor.max_hp}' if has_hp else '—', 236, ivory, center=True, compact=True)
        for cx, name, attribute in ((382, '힘', 'strength'), (451, '민첩', 'agility'),
                                    (520, '지능', 'intelligence'), (589, '운', 'luck')):
            value = self.player.stat_value(attribute) if actor is self.player else getattr(actor, attribute, None)
            value = '—' if value is None else value
            self.hud_text(cx, 331, f'{name} {value}', 60, ivory, center=True, compact=True)
        self.hud_text(353, 345, '상태·버프', 64, GOLD, compact=True)
        self.hud_text(422, 345, self.enemy_status(actor), 128, (168, 211, 169), compact=True)

    def draw_player_hit_accent(self, zoom):
        elapsed = self.player_impact_elapsed
        if (self.attack_elapsed is None or elapsed is None or elapsed >= .12
                or self.player_attack_evaded):
            return
        x = self.enemy_x(self.enemy) - 12
        y = FLOOR - (64 if self.is_lich else 56 if isinstance(self.enemy, SkeletonSoldier) else 26)
        color = (170, 210, 255) if self.attack_blocked else (255, 226, 166)
        length = 1 - elapsed / .12
        for step in range(-3, 4):
            for direction in (-1, 1):
                px, py = self.zoom_point(x + step * 4 * length, y + direction * step * 5 * length, zoom)
                drawing.rectangle((px, py, px + 3 * zoom, py + 3 * zoom), color, filled=True)

    def draw_slime_hit_accent(self, zoom):
        elapsed = self.enemy_impact_elapsed
        if (not self.enemy_uses_focus() or not isinstance(self.active_enemy, Slime)
                or elapsed is None or elapsed >= .24 or self.enemy_attack_evaded):
            return
        guarded = self.selected == self.enemy_direction
        color = (155, 215, 255) if guarded else (255, 205, 117)
        center_x, center_y = self.player_x + 5, FLOOR - 85
        progress = elapsed / .24
        # Chunky rays burst from the helmet; a longer vertical ray sells the slam.
        reach = (20 if guarded else 29) * (1 - progress)
        for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1), (0, -1), (0, 1)):
            for step in range(1, 4):
                distance = reach * step / 3
                x, y = self.zoom_point(center_x + dx * distance,
                                       center_y + dy * distance * (1.35 if dx == 0 else .7), zoom)
                size = (4 if step < 3 else 3) * zoom
                drawing.rectangle((x, y, x + size, y + size), color, filled=True)
        if elapsed < .08:
            x, y = self.zoom_point(center_x - 4, center_y - 5, zoom)
            drawing.rectangle((x, y, x + 9 * zoom, y + 11 * zoom),
                              (225, 245, 255) if guarded else (255, 248, 215), filled=True)

    def draw(self):
        zoom = self.impact_zoom()
        focus = self.melee_focus_strength()
        background_zoom = 1 + .035 * focus if focus else zoom
        draw_battle_background(self.background, zoom=background_zoom, transform=self.zoom_point)
        if focus:
            # Reserve actors stay in the arena, behind the darkened focus layer.
            self.draw_companion(1.0)
            focused_enemy = self.focus_actor()
            self.draw_enemies(1.0, exclude=focused_enemy)
            drawing.black_overlay(.64 * focus)
            drawing.rectangle((0, 44, NATIVE_WIDTH - 1, 44 + round(9 * focus)), (9, 10, 15), filled=True)
            drawing.rectangle((0, FLOOR + 2, NATIVE_WIDTH - 1, FLOOR + 2 + round(9 * focus)), (9, 10, 15), filled=True)
            if self.enemy_uses_focus():
                self.draw_mercenary(zoom)
                self.draw_enemy_actor(focused_enemy, zoom, self.enemy_slots.index(focused_enemy))
            else:
                self.draw_enemy_actor(focused_enemy, zoom, self.enemy_slots.index(focused_enemy))
                self.draw_mercenary(zoom)
        elif self.attack_elapsed is not None:
            self.draw_companion(zoom)
            self.draw_enemies(zoom)
            self.draw_mercenary(zoom)
        else:
            impact = (zoom - 1) / SLASH_ZOOM_FACTOR
            if impact:
                drawing.black_overlay(.38 * impact)
            self.draw_companion(zoom)
            self.draw_mercenary(zoom)
            self.draw_enemies(zoom)
        self.summons.draw(zoom)
        self.rituals.draw_circles(zoom)
        lights = [(self.player_draw_x(), FLOOR - 55, 180, 148, zoom)]
        if self.companion is not None:
            lights.append((PLAYER_SLOTS[self.companion.slot], FLOOR - 54, 100, 120,
                           self.render_zoom(self.companion, zoom)))
        lights.extend((self.actor_x(actor), self.enemy_light_y(actor), 155, 148, self.render_zoom(actor, zoom))
                      for actor in self.enemy_slots if actor is not None)
        sources = []
        for lx, ly, radius, clearing, actor_zoom in lights:
            lx, ly = self.zoom_point(lx, ly, actor_zoom)
            sources.append((lx, ly, radius * actor_zoom, clearing))
        self.darkness.draw_sources(0, sources, ambient=158)
        self.player.healing_aura.draw(self.player_draw_x(), FLOOR, actor_scale=2,
                                      transform=lambda x, y: self.zoom_point(x, y, zoom))
        self.rituals.draw_impact(zoom)
        self.holy_water_throw.draw_effect(self, zoom, FLOOR)
        self.draw_player_hit_accent(zoom)
        self.draw_slime_hit_accent(zoom)
        self.hud.draw(320 * SCALE, round((NATIVE_HEIGHT - HUD_TOP - self.hud.h / 2) * SCALE),
                      NATIVE_WIDTH * SCALE, self.hud.h * SCALE)
        self.draw_selection(zoom)
        self.draw_combat_hud()
        self.draw_enemy_hp()
        if (self.hit_stop_left > 0 and self.attack_elapsed is None
                and self.item_action is None
                and not isinstance(self.active_enemy, Slime) and self.rituals.impact_age is None):
            # Stepped highlight at the point of contact, on the logical pixel grid.
            x, y = ((self.player_x + 9, FLOOR - 51) if self.player_in_hit_stop()
                    else (self.enemy_home_x - 13, FLOOR - 26))
            for step in range(5):
                left, top = self.zoom_point(x + 3 * step, y + 3 * step, zoom)
                color = ((170, 210, 255) if self.enemy_uses_focus()
                         and self.selected == self.enemy_direction else (255, 221, 165))
                drawing.rectangle((left, top, left + 4 * zoom, top + 2 * zoom),
                                  color, filled=True)

        small, normal = self.app.resources.small, self.app.resources.normal
        if self.combat_popup is not None:
            label, x, y, elapsed = self.combat_popup
            progress = elapsed / COMBAT_POPUP_SECONDS
            x, y = self.zoom_point(x, y - 20 * progress, zoom)
            alpha = round(255 * min(1.0, (1 - progress) / .75))
            color = (195, 226, 255) if label in ('MISS', '방어') else (255, 139, 108)
            font = self.app.resources.heading if self.attack_elapsed is not None or self.enemy_uses_focus() else normal
            if label.endswith('!'):
                color = (255, 72, 65)
                font = self.app.resources.heading
            centered(font, x + 1, y + 1, label, (32, 20, 24, alpha))
            centered(font, x, y, label, (*color, alpha))
        for speed, bounds in SPEED_BUTTONS:
            left, top, right, bottom = bounds
            selected = self.app.battle_speed == speed
            highlighted = selected or self.hovered(bounds)
            panel(bounds, (67, 48, 35) if selected else (30, 33, 44),
                  GOLD if highlighted else (76, 75, 86))
            centered(small, (left + right) / 2, (top + bottom) / 2, f'x{speed}')
        draw_hp_bar(small, 20, 22, self.player.hp, self.player.max_hp)
        if not self.dialogue.active:
            self.field.tutorial.draw_objective(self)
        if self.dialogue.active:
            self.dialogue.draw()
