"""Once-per-run guide lessons driven by real field and battle events."""
import json
from random import randrange

from game.config import ROOT
from game.enemies import Lich, Slime
from game.items import KEY, POTION
from game import drawing

PRACTICE_ACTIONS = {
    'potion_registered': '물약 등록 완료',
    'first_attack': '공격 선택 완료',
    'first_defense': '방어 선택 완료',
    'first_battle': '첫 전투 완료',
}

VICTORY_LESSONS = {
    'after_single': {'single_victory', 'group_battle', 'first_strike'},
    'after_group': {'group_victory', 'lich_field', 'lich_projectile', 'lich_approach'},
}


class TutorialProgress:
    def __init__(self, field):
        self.field = field
        self.map_id = field.layout.get('mapId', 'dungeon_01')
        self.enabled = field.layout.get('tutorialBird') is not None
        self.lessons = json.loads((ROOT / 'data' / 'tutorial_lessons.json').read_text(encoding='utf-8'))
        data = field.app.storage.read('tutorial-progress.json', {}) if not field.new_game else {}
        if data.get('scene') != self.map_id:
            data = {}
        seen = data.get('seen', [])
        self.seen = {key for key in seen if isinstance(key, str) and key in self.lessons} if isinstance(seen, list) else set()
        wins = data.get('wins', [])
        self.wins = set(wins).intersection(('single', 'group', 'lich')) if isinstance(wins, list) and all(isinstance(v, str) for v in wins) else set()
        self.completed = data.get('completed') is True and 'lich' in self.wins
        self.field_pause = 0.0
        self.last_battle_context = None
        actions = data.get('actions', [])
        self.actions = {key for key in actions if isinstance(key, str) and key in PRACTICE_ACTIONS} if isinstance(actions, list) else set()
        self.action_notice = None
        # Old saves that already heard all the equivalent explanations should
        # not replay the same material under its new lesson id.
        for lesson, covered in VICTORY_LESSONS.items():
            if covered <= self.seen:
                self.seen.add(lesson)

    @property
    def ready(self):
        return self.enabled and self.field.tutorial_bird.state == 'following'

    def save(self):
        if self.enabled:
            self.field.app.storage.write('tutorial-progress.json', {
                'version': 3, 'scene': self.map_id, 'completed': self.completed,
                'seen': sorted(self.seen), 'wins': sorted(self.wins),
                'actions': sorted(self.actions)})

    @property
    def can_finish(self):
        return self.enabled and 'lich' in self.wins and 'after_lich' in self.seen

    def finish(self):
        if self.can_finish:
            self.completed = True
            self.save()

    def tick(self, dt):
        if self.action_notice is not None:
            label, remaining = self.action_notice
            remaining -= max(0.0, dt)
            self.action_notice = (label, remaining) if remaining > 0 else None

    def complete_action(self, key):
        if not self.ready or key in self.actions:
            return
        self.actions.add(key)
        self.action_notice = (PRACTICE_ACTIONS[key], 2.5)
        self.save()

    def observe_inventory(self):
        if self.ready and POTION in self.field.chests.quick_slots:
            self.complete_action('potion_registered')

    def begin_battle(self, battle):
        battle.tutorial_lich = (self.ready and battle.cause != 'debug'
                               and battle.companion is not None and 'lich' not in self.wins
                               and any(isinstance(actor, Lich) for actor in [battle.enemy, *battle.reserve]))
        battle.tutorial_first = (self.ready and battle.cause != 'debug'
                                 and battle.companion is not None
                                 and isinstance(battle.enemy, Slime) and not battle.reserve
                                 and 'single' not in self.wins and 'first_battle' not in self.actions)
        if battle.tutorial_first and battle.enemy.hp <= 0:
            # A strong field opening must not skip the first attack/guard practice.
            battle.enemy.hp = 1
            battle.death_elapsed = None
        if battle.tutorial_lich and isinstance(battle.enemy, Lich) and battle.enemy.hp < 2:
            battle.enemy.hp = 2
            battle.death_elapsed = None

    def battle_action(self, battle, key):
        if battle.tutorial_first:
            self.complete_action(key)

    def preserve_first_practice(self, battle):
        if battle.tutorial_first and 'first_defense' not in self.actions:
            battle.enemy.hp = max(1, battle.enemy.hp)
        if (battle.tutorial_lich and isinstance(battle.enemy, Lich)
                and battle.rituals.tutorial_stage != 'done'):
            # Keep one real point of HP available for the assisted interrupt,
            # even if opening damage would otherwise leave the lich at 1 HP.
            minimum = 1 if battle.rituals.tutorial_stage == 'assisted' else 2
            battle.enemy.hp = max(minimum, battle.enemy.hp)

    def objective(self, battle=None):
        if battle is not None:
            if not battle.tutorial_first:
                return None
            if battle.enemy_direction is not None and 'first_defense' not in self.actions:
                return '방어 방향 고르기  1 / 2 / 3'
            if 'first_attack' not in self.actions:
                return '공격 방향 고르기  1 / 2 / 3'
            if 'first_defense' not in self.actions:
                return '공격 후 상대 턴에서 방어해 보기'
            return '슬라임을 쓰러뜨려 첫 전투 끝내기'
        field = self.field
        if self.completed:
            return None
        if 'lich' in self.wins and 'after_lich' in self.seen:
            return '출구를 지나 다음 여정으로  F 문 열기'
        if ('potion_registered' not in self.actions
                and (POTION in field.chests.bag or 'potion_register' in self.seen)):
            return '물약을 주머니에 등록하기  I · 드래그'
        if 'single' in self.wins or 'first_battle' in self.actions:
            return None
        locked = [gate for gate in field.passages.gates if gate.spec.get('requiredKey')]
        if KEY not in field.chests.bag and any(gate.state == 'closed' for gate in locked):
            return '상자에서 열쇠와 물약 챙기기  F'
        if any(gate.state == 'closed' for gate in locked):
            return '열쇠로 잠긴 문 열기  F'
        return '앞의 슬라임과 전투하기  C 공격'

    def draw_objective(self, battle=None):
        if not self.ready or (battle is not None and not battle.tutorial_first):
            return
        label = self.objective(battle)
        complete = self.action_notice is not None
        if complete:
            label = self.action_notice[0]
        if label is None:
            return
        color = (159, 214, 166) if complete else (227, 193, 130)
        drawing.rectangle((340, 8, 630, 42), (18, 19, 26), filled=True)
        drawing.rectangle((340, 8, 630, 42), (99, 104, 88) if complete else (135, 107, 68))
        font = self.field.app.resources.compact
        drawing.text(font, 350, 18, '튜토리얼 · 완료' if complete else '튜토리얼 · 목표', color)
        drawing.text(font, 350, 33, label, (233, 231, 220))

    def show(self, dialogue, key):
        if not self.ready or key in self.seen or dialogue.active:
            return False

        def complete():
            self.seen.add(key)
            self.seen.update(VICTORY_LESSONS.get(key, ()))
            self.save()

        self.field.keys.clear()
        self.field.player.moving = False
        dialogue.open_lines(self.lessons[key], complete)
        self.field_pause = 3.0
        return True

    def show_potion_intro(self):
        field = self.field
        if (self.ready and (POTION in field.chests.bag or POTION in field.chests.quick_slots)):
            return self.show(field.dialogue, 'potion_register')
        return False

    def update_field(self, dt):
        field = self.field
        if not self.ready:
            return False
        if 'lich' in self.wins and self.show(field.dialogue, 'after_lich'):
            return True
        # Owning a potion and having the guide are the only intro conditions.
        # Do not delay it behind door distance, other lessons or field pauses.
        if self.show_potion_intro():
            return True
        self.field_pause = max(0.0, self.field_pause - dt)
        # A real victory queues the next lesson; returning from the battle fade
        # presents it before movement resumes, irrespective of map coordinates.
        if 'single' in self.wins and self.show(field.dialogue, 'after_single'):
            return True
        if 'group' in self.wins and self.show(field.dialogue, 'after_group'):
            return True
        if self.field_pause > 0:
            return False
        if self.show(field.dialogue, 'keys'):
            return True
        if KEY in field.chests.bag and self.show(field.dialogue, 'key_obtained'):
            return True
        if (POTION in field.chests.quick_slots
                and self.show(field.dialogue, 'potion_ready')):
            return True
        return False

    def update_battle(self, battle):
        if (not self.ready or battle.cause == 'debug' or battle.companion is None
                or battle.player.hp <= 0):
            return False
        # Never interrupt an attack, a join or a formation move halfway through.
        if (battle.attack_elapsed is not None or battle.enemy_elapsed is not None
                or battle.rituals.busy
                or battle.enemy_motions or battle.move_elapsed is not None
                or battle.death_elapsed is not None):
            return False
        participants = [actor for actor in battle.enemy_slots if actor is not None] + battle.reserve
        lineup = [actor for actor in battle.enemy_slots if actor is not None]
        context = (id(battle), battle.tutorial_turn, battle.enemy_direction is not None,
                   len(lineup), battle.item_page, battle.inspected_actor, battle.rituals.charging)
        # One automatic explanation per action context. Closing a line alone
        # must not immediately open the next lecture over the same choice.
        if context == self.last_battle_context:
            return False

        def explain(key):
            if self.show(battle.dialogue, key):
                self.last_battle_context = context
                return True
            return False

        rituals = battle.rituals
        if (battle.tutorial_lich and rituals.tutorial_stage == 'help_pending'
                and battle.enemy_direction is None and not battle.pending_enemy_actions):
            direction = randrange(3)
            names = ('상단', '중단', '하단')
            entries = [dict(entry, text=entry['text'].replace('{direction}', names[direction]))
                       for entry in self.lessons['lich_channel_help']]

            def help_player():
                state = rituals.states.get(rituals.tutorial_actor)
                if state is not None and state.phase == 'holding':
                    rituals.tutorial_direction = direction
                    rituals.tutorial_stage = 'assisted'
                    battle.item_page = False
                    battle.preview_index = direction
                self.seen.add('lich_channel_help')
                self.save()

            self.field.keys.clear()
            self.field.player.moving = False
            battle.dialogue.open_lines(entries, help_player)
            self.last_battle_context = context
            return True
        if ('lich_interrupted' in battle.tutorial_events
                and explain('lich_interrupt_success')):
            return True
        if (battle.tutorial_lich and rituals.tutorial_stage == 'guarding'
                and battle.enemy_direction is None and explain('lich_channel_guard')):
            return True
        if not battle.tutorial_lich and battle.rituals.charging and explain('lich_channel'):
            return True
        if battle.item_page:
            return explain('battle_items')
        if battle.inspected_actor in lineup and battle.inspected_actor is not battle.enemy:
            if explain('enemy_info'):
                return True
        if 'slime_healed' in battle.tutorial_events and explain('slime_heal'):
            return True
        if battle.recovering_slimes and explain('slime_retreat'):
            return True
        if len(lineup) > 1 and explain('reinforcement'):
            return True
        if battle.support_bonus > 0 and explain('slime_support'):
            return True
        if battle.enemy_direction is not None:
            if isinstance(battle.active_enemy, Lich) and explain('lich_defense'):
                return True
            if explain('defense'):
                return True
            if battle.tutorial_turn >= 2:
                if len(lineup) > 1 and explain('enemy_actions'):
                    return True
                return explain('defense_chance')
            return False
        if any(isinstance(actor, Slime) for actor in participants):
            if explain('basic_battle'):
                return True
        if len(participants) > 1 and explain('group_battle'):
            return True
        if any(isinstance(actor, Lich) for actor in participants):
            if explain('lich_battle'):
                return True
        if len(lineup) > 1 and explain('front_target'):
            return True
        if battle.pointer is not None:
            x, y = battle.pointer
            if 170 <= x <= 287 and 255 <= y <= 290:
                return explain('attack_chance')
        return False

    def battle_won(self, battle):
        if not self.ready or battle.cause == 'debug':
            return
        if battle.tutorial_first:
            self.complete_action('first_battle')
        if any(isinstance(actor, Lich) for actor in battle.defeated):
            self.wins.add('lich')
        if any(isinstance(actor, Slime) for actor in battle.defeated):
            self.wins.add('group' if len(battle.defeated) > 1 else 'single')
        self.save()
