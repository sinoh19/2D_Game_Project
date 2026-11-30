"""Once-per-run guide lessons driven by real field and battle events."""
import json

from game.config import ROOT
from game.enemies import Lich, Slime
from game.items import KEY, POTION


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
        self.field_pause = 0.0
        self.last_battle_context = None

    @property
    def ready(self):
        return self.enabled and self.field.tutorial_bird.state == 'following'

    def save(self):
        if self.enabled:
            self.field.app.storage.write('tutorial-progress.json', {
                'version': 1, 'scene': self.map_id,
                'seen': sorted(self.seen), 'wins': sorted(self.wins)})

    def show(self, dialogue, key):
        if not self.ready or key in self.seen or dialogue.active:
            return False

        def complete():
            self.seen.add(key)
            self.save()

        self.field.keys.clear()
        self.field.player.moving = False
        dialogue.open_lines(self.lessons[key], complete)
        self.field_pause = 3.0
        return True

    def update_field(self, dt):
        field = self.field
        if not self.ready:
            return False
        self.field_pause = max(0.0, self.field_pause - dt)
        if self.field_pause > 0:
            return False
        if self.show(field.dialogue, 'keys'):
            return True
        if KEY in field.chests.bag and self.show(field.dialogue, 'key_obtained'):
            return True
        if POTION in field.chests.bag and POTION not in field.chests.quick_slots:
            if self.show(field.dialogue, 'potion_register'):
                return True
        if POTION in field.chests.quick_slots and self.show(field.dialogue, 'potion_ready'):
            return True
        if 'single' in self.wins and self.show(field.dialogue, 'single_victory'):
            return True
        if 'group' in self.wins and self.show(field.dialogue, 'group_victory'):
            return True
        if 'single' in self.wins and any(
                enemy.hp > 0 and abs(enemy.x - field.x) <= 150 for enemy in field.enemies):
            if self.show(field.dialogue, 'first_strike'):
                return True
        if field.lich_projectiles and self.show(field.dialogue, 'lich_projectile'):
            return True
        for lich in field.liches:
            if (lich.hp > 0 and abs(lich.x - field.x) <= Lich.ATTACK_RANGE + 80
                    and abs(lich.y - field.y) <= 72):
                if self.show(field.dialogue, 'lich_field'):
                    return True
                if abs(lich.x - field.x) <= 100:
                    return self.show(field.dialogue, 'lich_approach')
        return False

    def update_battle(self, battle):
        if (not self.ready or battle.cause == 'debug' or battle.companion is None
                or battle.player.hp <= 0):
            return False
        # Never interrupt an attack, a join or a formation move halfway through.
        if (battle.attack_elapsed is not None or battle.enemy_elapsed is not None
                or battle.enemy_motions or battle.move_elapsed is not None
                or battle.death_elapsed is not None):
            return False
        participants = [actor for actor in battle.enemy_slots if actor is not None] + battle.reserve
        lineup = [actor for actor in battle.enemy_slots if actor is not None]
        context = (id(battle), battle.tutorial_turn, battle.enemy_direction is not None,
                   len(lineup), battle.item_page, battle.inspected_actor)
        # One automatic explanation per action context. Closing a line alone
        # must not immediately open the next lecture over the same choice.
        if context == self.last_battle_context:
            return False

        def explain(key):
            if self.show(battle.dialogue, key):
                self.last_battle_context = context
                return True
            return False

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
        if any(isinstance(actor, Lich) for actor in battle.defeated):
            self.wins.add('lich')
        if any(isinstance(actor, Slime) for actor in battle.defeated):
            self.wins.add('group' if len(battle.defeated) > 1 else 'single')
        self.save()
