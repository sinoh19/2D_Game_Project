"""Interruptible two-action lich ritual inside the shared melee battle."""
import math
from types import SimpleNamespace

from game import drawing
from game.enemies import Lich, LichImpact
from game.config import SCALE, NATIVE_WIDTH

RITUAL_DAMAGE = 30
RAISE_SECONDS = .70
COMPLETE_SECONDS = .65
LOWER_SECONDS = .40
FLOOR = 245


class LichRituals:
    def __init__(self, battle):
        self.battle = battle
        self.states = {}
        self.normal_attacks = {}
        self.cooldowns = {}
        self.player_attacks = 0
        self.action = None
        self.impact_age = None

    @property
    def busy(self):
        return self.action is not None

    @property
    def charging(self):
        return any(state.phase in ('raising', 'holding') for state in self.states.values())

    def normal_attack_finished(self, actor):
        if isinstance(actor, Lich):
            self.normal_attacks[actor] = self.normal_attacks.get(actor, 0) + 1

    def try_action(self, actor):
        if not isinstance(actor, Lich):
            return False
        state = self.states.get(actor)
        if state is not None:
            if state.phase != 'holding':
                return False
            state.remaining = 0
            kind = 'complete'
            self.battle.record('리치가 두 번째 차례에도 마법진 연성을 이어간다.')
        else:
            # First exchange uses the usual projectile attack. The ritual
            # replaces a later action; it never grants an extra enemy action.
            if self.player_attacks == 0 or self.normal_attacks.get(actor, 0) == 0:
                return False
            if self.cooldowns.get(actor, 0) > 0:
                self.cooldowns[actor] -= 1
                return False
            state = SimpleNamespace(phase='raising', elapsed=0.0, remaining=1,
                                    hp=actor.hp, completed=False)
            self.states[actor] = state
            kind = 'start'
            self.battle.record('리치가 지팡이를 들었다. 마법진 연성 1/2 · 피해를 주면 중단')
        self.battle.active_enemy = actor
        self.battle.enemy_direction = None
        self.battle.enemy_forecast = None
        self.battle.item_page = False
        self.battle.pointer = None
        self.action = SimpleNamespace(actor=actor, kind=kind, elapsed=0.0, hit=False)
        return True

    def interrupt(self, actor):
        state = self.states.get(actor)
        if state is None or state.phase not in ('raising', 'holding'):
            return
        state.phase, state.elapsed = 'lowering', 0.0
        self.cooldowns[actor] = 1
        if self.action is not None and self.action.actor is actor:
            self.action.kind, self.action.elapsed = 'cancel', 0.0
        self.battle.record('리치가 피해를 받아 마법진 연성이 끊겼다!')

    def tick_impact(self, dt):
        if self.impact_age is not None:
            self.impact_age += dt
            if self.impact_age >= LichImpact.DURATION:
                self.impact_age = None

    def update(self, dt):
        for actor, state in tuple(self.states.items()):
            if actor.hp < state.hp:
                self.interrupt(actor)
            state.hp = actor.hp
            state.elapsed += dt
            if actor.hp <= 0 or (state.phase == 'lowering' and state.elapsed >= LOWER_SECONDS):
                self.states.pop(actor, None)
        action = self.action
        if action is None:
            return
        action.elapsed += dt
        actor = action.actor
        state = self.states.get(actor)
        if actor.hp <= 0:
            self.finish_action()
            return
        if action.kind == 'start' and action.elapsed >= RAISE_SECONDS:
            if state is not None:
                state.phase, state.elapsed = 'holding', 0.0
            self.finish_action()
        elif action.kind == 'cancel' and action.elapsed >= LOWER_SECONDS:
            self.finish_action()
        elif action.kind == 'complete':
            if not action.hit and action.elapsed >= COMPLETE_SECONDS:
                action.hit = True
                # Two channel actions have elapsed. Completion is direct magic
                # damage, not a second normal projectile or direction choice.
                hp_before = self.battle.player.hp
                self.battle.player.take_damage(RITUAL_DAMAGE, damage_type='magic')
                damage = hp_before - self.battle.player.hp
                self.battle.combat_popup = (f'-{damage}', self.battle.player_x, FLOOR - 110, 0.0)
                self.battle.hit_stop_left = .18
                self.impact_age = 0.0
                if state is not None:
                    state.phase, state.elapsed = 'lowering', 0.0
                    state.completed = True
                self.cooldowns[actor] = 1
                self.battle.record(f'마법진 완성! 강력한 마법 · 용병 HP -{damage}')
                # Render the contact pose even if a slow frame passed its start.
                action.elapsed = COMPLETE_SECONDS
                return
            if action.elapsed >= COMPLETE_SECONDS + LOWER_SECONDS:
                self.finish_action()

    def finish_action(self):
        self.action = None
        if self.battle.player.hp <= 0:
            self.battle.pending_enemy_actions.clear()
            self.battle.active_enemy = None
            self.battle.enemy_direction = None
            self.battle.enemy_forecast = None
            self.battle.record('용병이 쓰러졌다!')
        else:
            self.battle.next_enemy_action()

    def frame(self, actor):
        state = self.states.get(actor)
        if state is None:
            return None
        if state.phase == 'raising':
            return min(6, int(state.elapsed / RAISE_SECONDS * 7))
        if state.phase == 'holding':
            return 6 + int(state.elapsed * 6) % 3
        return min(12, 9 + int(state.elapsed / LOWER_SECONDS * 4))

    def status(self, actor):
        state = self.states.get(actor)
        if state is None or state.phase == 'lowering':
            return None
        return f'마법진 연성 {2 - state.remaining}/2 · 피해 시 중단'

    def draw_circles(self, zoom):
        for actor, state in self.states.items():
            if actor.hp <= 0:
                continue
            if state.phase == 'lowering' and (not state.completed or state.elapsed >= .18):
                continue
            progress = .5
            if state.completed:
                progress = 1.0
            elif state.phase == 'raising':
                progress *= min(1.0, state.elapsed / RAISE_SECONDS)
            elif state.remaining == 0 and self.action is not None:
                progress += .5 * min(1.0, self.action.elapsed / COMPLETE_SECONDS)
            actor_zoom = self.battle.render_zoom(actor, zoom)
            cx = self.battle.enemy_x(actor)
            for index in range(max(1, int(32 * progress))):
                angle = index * math.tau / 32
                x, y = self.battle.zoom_point(cx + 42 * math.cos(angle),
                                             FLOOR - 8 + 8 * math.sin(angle), actor_zoom)
                drawing.rectangle((x, y, x + 2 * actor_zoom, y + 2 * actor_zoom),
                                  (173, 114, 208), filled=True)
            for index in range(int(6 * progress)):
                angle = index * math.tau / 6
                x, y = self.battle.zoom_point(cx + 29 * math.cos(angle),
                                             FLOOR - 8 + 4 * math.sin(angle), actor_zoom)
                drawing.rectangle((x, y - 3 * actor_zoom, x + 3 * actor_zoom, y + 3 * actor_zoom),
                                  (211, 166, 234), filled=True)
            x, y = self.battle.zoom_point(cx, FLOOR - 153, actor_zoom)
            font = self.battle.app.resources.compact
            label = '마법진 완성' if state.completed else f'연성 {2 - state.remaining}/2'
            drawing.text(font, x - font.measure(label)[0] / 2, y, label, (218, 177, 237))

    def draw_impact(self, zoom):
        if self.impact_age is None:
            return
        x, y = self.battle.zoom_point(self.battle.player_x + 5, FLOOR - 60, zoom)
        effect = SimpleNamespace(x=x, y=y, elapsed=self.impact_age, DURATION=LichImpact.DURATION)
        self.battle.field.assets.lich_art.draw_impact(effect, 0, SCALE, NATIVE_WIDTH)
