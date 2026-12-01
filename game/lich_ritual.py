"""Interruptible two-action lich ritual inside the shared melee battle."""
import math
import ctypes
from types import SimpleNamespace

import pico2d as p2d
from pico2d import pico2d as backend

from game import drawing
from game.audio import play_sound, stop_sound
from game.enemies import Lich, LichImpact
from game.config import SCALE, NATIVE_WIDTH, NATIVE_HEIGHT

RITUAL_DAMAGE = 30
RAISE_SECONDS = .70
CIRCLE_FRAME_SECONDS = .10
CIRCLE_FRAME_COUNT = 17
CIRCLE_HOLD_SECONDS = .50
CONTRACT_SECONDS = .15
SHATTER_SECONDS = .45
BURST_SECONDS = .42
COMPLETE_SECONDS = CIRCLE_FRAME_COUNT * CIRCLE_FRAME_SECONDS + CIRCLE_HOLD_SECONDS
LOWER_SECONDS = .40
FLOOR = 245


class LichRituals:
    def __init__(self, battle):
        self.battle = battle
        self.states = {}
        self.normal_attacks = {}
        self.normal_charge_sound = None
        self.cooldowns = {}
        self.player_attacks = 0
        self.action = None
        self.impact_age = None
        self.shatters = []
        self.tutorial_actor = None
        self.tutorial_stage = 'pending'
        self.tutorial_direction = None

    def tutorial_force_guard(self, actor):
        state = self.states.get(actor)
        return (actor is self.tutorial_actor and state is not None
                and state.phase == 'holding'
                and self.tutorial_stage in ('guarding', 'help_pending'))

    def tutorial_attack_chance(self, actor, direction):
        """The guide opens one direction during the first tutorial ritual."""
        state = self.states.get(actor)
        if actor is not self.tutorial_actor or state is None or state.phase != 'holding':
            return None
        if self.tutorial_stage == 'assisted' and direction == self.tutorial_direction:
            return 1.0
        return None

    @property
    def busy(self):
        return self.action is not None

    @property
    def charging(self):
        return any(state.phase in ('raising', 'holding') for state in self.states.values())

    def normal_attack_finished(self, actor):
        if isinstance(actor, Lich):
            stop_sound(self.battle.app, self.normal_charge_sound, fade_ms=180)
            self.normal_charge_sound = None
            self.normal_attacks[actor] = self.normal_attacks.get(actor, 0) + 1

    def normal_attack_started(self, actor):
        if isinstance(actor, Lich):
            self.normal_charge_sound = play_sound(self.battle.app, 'charge',
                                                  loop=True, fade_in_ms=100)

    def try_action(self, actor):
        if not isinstance(actor, Lich):
            return False
        state = self.states.get(actor)
        if state is not None:
            if state.phase != 'holding':
                return False
            if actor is self.tutorial_actor and self.tutorial_stage == 'guarding':
                # One tutorial-only guarded round precedes the final chance.
                # Other encounters retain their normal two-action ritual.
                state.remaining = 1
                self.tutorial_stage = 'help_pending'
                kind = 'tutorial_hold'
            else:
                state.remaining = 0
                kind = 'complete'
            self.battle.record('리치가 집중하며 주문을 이어간다.')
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
            if (self.battle.tutorial_lich and self.tutorial_stage == 'pending'
                    and actor is self.battle.enemy):
                self.tutorial_actor = actor
                self.tutorial_stage = 'guarding'
            kind = 'start'
            state.charge_sound = play_sound(self.battle.app, 'charge',
                                            loop=True, fade_in_ms=100)
            self.battle.record('리치가 지팡이를 들고 집중하기 시작했다.')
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
        stop_sound(self.battle.app, getattr(state, 'charge_sound', None), fade_ms=180)
        play_sound(self.battle.app, 'interrupt')
        if actor is self.tutorial_actor:
            self.tutorial_stage = 'done'
            self.tutorial_direction = None
            self.battle.tutorial_events.add('lich_interrupted')
        self.cooldowns[actor] = 1
        if self.action is not None and self.action.actor is actor:
            self.action.kind, self.action.elapsed = 'cancel', 0.0
        self.battle.record('리치가 피해를 받아 마법진 연성이 끊겼다!')

    def tick_impact(self, dt):
        for shard in self.shatters:
            shard.age += dt
        self.shatters = [shard for shard in self.shatters if shard.age < SHATTER_SECONDS]
        if self.impact_age is not None:
            self.impact_age += dt
            if self.impact_age >= max(LichImpact.DURATION, BURST_SECONDS):
                self.impact_age = None

    def normal_attack_impact(self, actor, landed):
        stop_sound(self.battle.app, self.normal_charge_sound, fade_ms=180)
        self.normal_charge_sound = None
        play_sound(self.battle.app, 'ritual_complete')
        self.shatters.append(SimpleNamespace(x=self.battle.enemy_x(actor), age=0.0))
        if landed:
            self.impact_age = 0.0

    def update(self, dt):
        for actor, state in tuple(self.states.items()):
            if actor.hp < state.hp:
                self.interrupt(actor)
            state.hp = actor.hp
            state.elapsed += dt
            if actor.hp <= 0 or (state.phase == 'lowering' and state.elapsed >= LOWER_SECONDS):
                stop_sound(self.battle.app, getattr(state, 'charge_sound', None), fade_ms=180)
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
            if self.battle.cause == 'debug' and state is not None:
                # Preview the complete spell in one enemy action; ordinary
                # encounters still give the player a turn to interrupt it.
                state.remaining = 0
                action.kind, action.elapsed = 'complete', 0.0
            else:
                self.finish_action()
        elif action.kind == 'cancel' and action.elapsed >= LOWER_SECONDS:
            self.finish_action()
        elif action.kind == 'tutorial_hold' and action.elapsed >= .35:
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
                    stop_sound(self.battle.app, getattr(state, 'charge_sound', None), fade_ms=180)
                play_sound(self.battle.app, 'ritual_complete')
                self.shatters.append(SimpleNamespace(x=self.battle.enemy_x(actor), age=0.0))
                if actor is self.tutorial_actor:
                    self.tutorial_stage = 'done'
                    self.tutorial_direction = None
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

    def steady_hand(self, actor):
        state = self.states.get(actor)
        return actor.hp > 0 and state is not None and state.phase == 'holding'

    def status(self, actor):
        state = self.states.get(actor)
        if state is None or state.phase == 'lowering':
            return None
        return '집중'

    def draw_aura(self, actor, zoom):
        state = self.states.get(actor)
        if actor.hp <= 0 or state is None or state.phase not in ('raising', 'holding'):
            return
        cx = self.battle.enemy_x(actor)
        time = self.battle.idle_elapsed
        previous = ctypes.c_int()
        p2d.SDL_GetRenderDrawBlendMode(backend.renderer, ctypes.byref(previous))
        p2d.SDL_SetRenderDrawBlendMode(backend.renderer, p2d.SDL_BLENDMODE_BLEND)
        try:
            # Soft, chunky purple wisps sit behind the body. Their movement
            # depends only on animation time, never on remaining ritual turns.
            for band in range(3):
                for index in range(28):
                    angle = index * math.tau / 28
                    wave = math.sin(time * 2.4 + angle * 3 + band) * 3
                    px = cx + (35 + band * 5 + wave) * math.cos(angle)
                    py = FLOOR - 76 + (61 + band * 5) * math.sin(angle)
                    x, y = self.battle.zoom_point(round(px / 2) * 2, round(py / 2) * 2, zoom)
                    size = (7 - band) * zoom
                    alpha = round((34 - band * 8) * (.8 + .2 * math.sin(time * 3 + angle)))
                    drawing.rectangle((x - size / 2, y - size / 2, x + size / 2, y + size / 2),
                                      (155, 86, 200, alpha), filled=True)
            for index in range(10):
                rise = (time * 22 + index * 15) % 145
                side = -1 if index % 2 else 1
                px = cx + side * (27 + 10 * math.sin(time * 1.7 + index))
                py = FLOOR - 8 - rise
                x, y = self.battle.zoom_point(round(px / 2) * 2, round(py / 2) * 2, zoom)
                alpha = round(135 * math.sin(math.pi * rise / 145))
                drawing.rectangle((x - 2 * zoom, y, x + 2 * zoom, y + 6 * zoom),
                                  (187, 124, 222, alpha), filled=True)
                drawing.rectangle((x, y + 2 * zoom, x + zoom, y + 4 * zoom),
                                  (225, 185, 244, alpha), filled=True)
        finally:
            p2d.SDL_SetRenderDrawBlendMode(backend.renderer, previous.value)

    def draw_circles(self, zoom):
        art = self.battle.field.assets.lich_art
        circles = []
        for actor, state in self.states.items():
            if actor.hp <= 0:
                continue
            action = self.action
            completing = (action is not None and action.actor is actor
                          and action.kind == 'complete' and not action.hit
                          and state.phase == 'holding')
            if not completing:
                continue
            circles.append((actor, action.elapsed))
        actor = self.battle.active_enemy
        elapsed = self.battle.enemy_elapsed
        if (isinstance(actor, Lich) and actor.hp > 0 and elapsed is not None
                and RAISE_SECONDS <= elapsed < self.battle.enemy_impact_time):
            circles.append((actor, elapsed - RAISE_SECONDS))
        for actor, circle_elapsed in circles:
            frame = min(CIRCLE_FRAME_COUNT - 1, int(circle_elapsed / CIRCLE_FRAME_SECONDS))
            sprite = art.ritual_circle_frames[frame]
            actor_zoom = self.battle.render_zoom(actor, zoom)
            # Approved preview: lich at (181,-1), circle at (159,65), size 108.
            # Match its offset against the padded 128x224 ritual source, using
            # exactly the same body scale and floor anchor as draw_lich.
            sx = art.FRAME_WIDTH * 2 / 128
            sy = art.FRAME_HEIGHT * 2 / 171
            cx = self.battle.enemy_x(actor) - 32 * sx
            cy = FLOOR - 72 + (119 - 45 - 171 / 2) * sy
            x, y = self.battle.zoom_point(cx, cy, actor_zoom)
            contraction = max(0.0, min(1.0,
                (circle_elapsed - (COMPLETE_SECONDS - CONTRACT_SECONDS)) / CONTRACT_SECONDS))
            size = 1 - .22 * contraction
            sprite.clip_composite_draw(0, 0, sprite.w, sprite.h, 0, '',
                                       round(x * SCALE), round((NATIVE_HEIGHT - y) * SCALE),
                                       round(108 * sx * actor_zoom * SCALE * size),
                                       round(108 * sy * actor_zoom * SCALE * size))
            if contraction:
                # Additive redraw brightens the actual glyph lines, leaving
                # their transparent interior empty. Restore texture state.
                previous = ctypes.c_int()
                alpha = ctypes.c_ubyte()
                p2d.SDL_GetTextureBlendMode(sprite.texture, ctypes.byref(previous))
                p2d.SDL_GetTextureAlphaMod(sprite.texture, ctypes.byref(alpha))
                p2d.SDL_SetTextureBlendMode(sprite.texture, p2d.SDL_BLENDMODE_ADD)
                p2d.SDL_SetTextureAlphaMod(sprite.texture, round(210 * contraction))
                try:
                    sprite.clip_composite_draw(0, 0, sprite.w, sprite.h, 0, '',
                        round(x * SCALE), round((NATIVE_HEIGHT - y) * SCALE),
                        round(108 * sx * actor_zoom * SCALE * size),
                        round(108 * sy * actor_zoom * SCALE * size))
                finally:
                    p2d.SDL_SetTextureBlendMode(sprite.texture, previous.value)
                    p2d.SDL_SetTextureAlphaMod(sprite.texture, alpha.value)
        self.draw_shatters(zoom)

    def draw_shatters(self, zoom):
        if not self.shatters:
            return
        art = self.battle.field.assets.lich_art
        sprite = art.ritual_circle_frames[-1]
        alpha = ctypes.c_ubyte()
        p2d.SDL_GetTextureAlphaMod(sprite.texture, ctypes.byref(alpha))
        try:
            for shatter in self.shatters:
                progress = shatter.age / SHATTER_SECONDS
                p2d.SDL_SetTextureAlphaMod(sprite.texture, round(255 * (1 - progress) ** 1.5))
                sx, sy = art.FRAME_WIDTH * 2 / 128, art.FRAME_HEIGHT * 2 / 171
                cx = shatter.x - 32 * sx
                cy = FLOOR - 72 + (119 - 45 - 171 / 2) * sy
                # Break the approved glyph itself into tiles, not a filled disk.
                for row in range(8):
                    for col in range(8):
                        dx, dy = col * 8 + 4 - 32, row * 8 + 4 - 32
                        angle = math.atan2(dy, dx)
                        travel = (28 + (row * 7 + col * 11) % 19) * progress
                        px = cx + dx * 108 / 64 * sx * .78 + math.cos(angle) * travel
                        py = cy + dy * 108 / 64 * sy * .78 + math.sin(angle) * travel + 13 * progress ** 2
                        x, y = self.battle.zoom_point(px, py, zoom)
                        size = 108 / 8 * .78 * (1 - .35 * progress) * zoom * SCALE
                        sprite.clip_composite_draw(col * 8, 64 - (row + 1) * 8, 8, 8,
                            (1 if (row + col) % 2 else -1) * progress * .9, '',
                            round(x * SCALE), round((NATIVE_HEIGHT - y) * SCALE),
                            round(size * sx), round(size * sy))
        finally:
            p2d.SDL_SetTextureAlphaMod(sprite.texture, alpha.value)

    def draw_impact(self, zoom):
        if self.impact_age is None:
            return
        x, y = self.battle.zoom_point(self.battle.player_x + 5, FLOOR - 60, zoom)
        if self.impact_age < LichImpact.DURATION:
            effect = SimpleNamespace(x=x, y=y, elapsed=self.impact_age, DURATION=LichImpact.DURATION)
            self.battle.field.assets.lich_art.draw_impact(effect, 0, SCALE, NATIVE_WIDTH)
        previous = ctypes.c_int()
        p2d.SDL_GetRenderDrawBlendMode(backend.renderer, ctypes.byref(previous))
        p2d.SDL_SetRenderDrawBlendMode(backend.renderer, p2d.SDL_BLENDMODE_BLEND)
        try:
            progress = min(1.0, self.impact_age / BURST_SECONDS)
            fading = round(230 * (1 - progress))
            # An expanding broken ring and sharp chunky rays erupt at the
            # mercenary's torso at the exact damage frame, without a projectile.
            for index in range(24):
                angle = index * math.tau / 24
                radius = 9 + 42 * (1 - (1 - progress) ** 2)
                px = self.battle.player_x + 5 + math.cos(angle) * radius
                py = FLOOR - 60 + math.sin(angle) * radius * .85
                bx, by = self.battle.zoom_point(round(px / 2) * 2, round(py / 2) * 2, zoom)
                size = (3 if index % 3 else 5) * zoom
                drawing.rectangle((bx, by, bx + size, by + size),
                                  (181, 112, 226, fading), filled=True)
            for index in range(8):
                angle = index * math.tau / 8 + .2
                for step in range(5):
                    radius = 5 + step * 5 + progress * 20
                    px = self.battle.player_x + 5 + math.cos(angle) * radius
                    py = FLOOR - 60 + math.sin(angle) * radius * 1.2
                    bx, by = self.battle.zoom_point(round(px / 2) * 2, round(py / 2) * 2, zoom)
                    size = (5 - step * .65) * zoom
                    color = (237, 199, 255, fading) if step < 2 else (153, 75, 205, fading)
                    drawing.rectangle((bx, by, bx + size, by + size), color, filled=True)
            if self.impact_age < .09:
                size = (12 * (1 - self.impact_age / .09) + 2) * zoom
                drawing.rectangle((x - size, y - size, x + size, y + size),
                                  (243, 215, 255, 225), filled=True)
        finally:
            p2d.SDL_SetRenderDrawBlendMode(backend.renderer, previous.value)
