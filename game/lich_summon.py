"""A lich raises its staff, summons a front guard and retreats in formation."""
import math
from types import SimpleNamespace

from game import drawing
from game.audio import play_sound, stop_sound
from game.enemies import Lich
from game.skeleton import SkeletonSoldier, SkeletonArt

RAISE_SECONDS = .70
APPEAR_SECONDS = 1.15
LOWER_START = 1.35
END_SECONDS = 1.75
COOLDOWN_TURNS = 3
DEFEAT_COOLDOWN_TURNS = 3


class LichSummons:
    def __init__(self, battle):
        self.battle = battle
        self.action = None
        self.next_turn = {}
        self.arrivals = {}
        self.guards = {}

    @property
    def busy(self):
        return self.action is not None

    def placement(self, actor):
        slots = self.battle.enemy_slots[:]
        if actor not in slots or None not in slots:
            return None
        slots[slots.index(actor)] = None
        rear = max(index for index, occupant in enumerate(slots) if occupant is None)
        front = next((index for index in range(rear) if slots[index] is None), None)
        return (front, rear) if front is not None else None

    def try_action(self, actor):
        battle = self.battle
        if not isinstance(actor, Lich) or self.busy or actor.hp <= 0:
            return False
        if actor in battle.rituals.states:
            return False
        # Preserve the first tutorial ritual and the guide's guaranteed opening.
        if battle.tutorial_lich and battle.rituals.tutorial_stage != 'done':
            return False
        # Debug starts with the summon on the first enemy action for review.
        if battle.cause != 'debug' and battle.rituals.normal_attacks.get(actor, 0) < 1:
            return False
        if battle.tutorial_turn < self.next_turn.get(actor, 0):
            return False
        if any(isinstance(ally, SkeletonSoldier) and ally.summoner is actor and ally.hp > 0
               for ally in battle.enemy_slots):
            return False
        if self.placement(actor) is None:
            return False
        battle.active_enemy = actor
        battle.enemy_direction = battle.enemy_forecast = None
        battle.item_page = False
        battle.pointer = None
        sound = play_sound(battle.app, 'charge', loop=True, fade_in_ms=100)
        self.action = SimpleNamespace(actor=actor, elapsed=0.0, spawned=False, sound=sound)
        battle.record('리치가 지팡이를 들고 해골 병사를 부른다!')
        return True

    def tick_arrivals(self, dt):
        for actor in tuple(self.arrivals):
            self.arrivals[actor] += dt
            if self.arrivals[actor] >= SkeletonArt.SUMMON_DURATION or actor.hp <= 0:
                del self.arrivals[actor]

    def update(self, dt):
        # Start a fresh cooldown at death, even if the original summon cooldown expired.
        for summoner, soldier in tuple(self.guards.items()):
            if soldier.hp <= 0:
                self.next_turn[summoner] = max(
                    self.next_turn.get(summoner, 0),
                    self.battle.tutorial_turn + DEFEAT_COOLDOWN_TURNS + 1)
                del self.guards[summoner]
        action = self.action
        if action is None:
            return
        action.elapsed += dt
        battle = self.battle
        if action.actor.hp <= 0:
            self.finish()
            return
        if not action.spawned and action.elapsed >= APPEAR_SECONDS:
            action.spawned = True
            placement = self.placement(action.actor)
            if placement is not None:
                front, rear = placement
                old = battle.enemy_slots.index(action.actor)
                start_x = battle.enemy_x(action.actor)
                battle.enemy_slots[old] = None
                battle.enemy_slots[rear] = action.actor
                soldier = SkeletonSoldier(action.actor)
                self.guards[action.actor] = soldier
                battle.enemy_slots[front] = soldier
                # The pending-action snapshot was taken before this summon.
                # Do not append the new soldier: it first acts next enemy turn.
                self.arrivals[soldier] = max(0.0, action.elapsed - APPEAR_SECONDS)
                battle.start_enemy_motion(action.actor, start_x, battle.enemy_slot_x(rear), .45)
                battle.set_front()
                self.next_turn[action.actor] = battle.tutorial_turn + COOLDOWN_TURNS
                battle.record('해골 병사가 나타났다! 리치가 뒤로 물러난다.')
            stop_sound(battle.app, action.sound, fade_ms=180)
        if battle.enemy_motions:
            battle.update_enemy_motions(dt)
        if action.elapsed >= END_SECONDS and not battle.enemy_motions and not self.arrivals:
            self.finish()

    def finish(self):
        stop_sound(self.battle.app, self.action.sound, fade_ms=180)
        self.action = None
        self.battle.next_enemy_action()

    def frame(self, actor):
        action = self.action
        if action is None or action.actor is not actor:
            return None
        elapsed = action.elapsed
        if elapsed < RAISE_SECONDS:
            return min(6, int(elapsed / RAISE_SECONDS * 7))
        if elapsed < LOWER_START:
            return 6 + int((elapsed - RAISE_SECONDS) * 6) % 3
        return min(12, 9 + int((elapsed - LOWER_START) / (END_SECONDS - LOWER_START) * 4))

    def holding(self, actor):
        return (self.action is not None and self.action.actor is actor
                and RAISE_SECONDS <= self.action.elapsed < LOWER_START)

    def status(self, actor):
        if self.action is not None and self.action.actor is actor:
            return '소환 중'
        if actor in self.arrivals:
            return '소환됨 · 다음 상대 턴부터 행동'
        return None

    def draw(self, zoom):
        circles = [(actor, age) for actor, age in self.arrivals.items()]
        if self.action is not None and not self.action.spawned:
            placement = self.placement(self.action.actor)
            if placement is not None:
                circles.append((self.battle.enemy_slot_x(placement[0]), self.action.elapsed))
        for actor, age in circles:
            cx = actor if isinstance(actor, (int, float)) else self.battle.enemy_x(actor)
            pulse = 1 + .08 * math.sin(age * 12)
            for index in range(24):
                angle = index * math.tau / 24
                x, y = self.battle.zoom_point(cx + math.cos(angle) * 25 * pulse,
                                             242 + math.sin(angle) * 7, zoom)
                drawing.rectangle((x, y, x + 2 * zoom, y + zoom),
                                  (155, 104, 190), filled=True)
