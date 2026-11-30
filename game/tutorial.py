"""Once-per-run guide lessons driven by real field and battle events."""
import json

from game.config import ROOT
from game.enemies import Lich, Slime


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
        return True

    def update_field(self):
        field = self.field
        if not self.ready:
            return False
        if self.show(field.dialogue, 'keys'):
            return True
        if 'single' in self.wins and self.show(field.dialogue, 'single_victory'):
            return True
        if 'group' in self.wins and self.show(field.dialogue, 'group_victory'):
            return True
        # Pause before the lich can fire its first projectile at the player.
        for lich in field.liches:
            if (lich.hp > 0 and abs(lich.x - field.x) <= Lich.ATTACK_RANGE + 80
                    and abs(lich.y - field.y) <= 72):
                return self.show(field.dialogue, 'lich_field')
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
        if any(isinstance(actor, Slime) for actor in participants):
            if self.show(battle.dialogue, 'basic_battle'):
                return True
        if len(participants) > 1 and self.show(battle.dialogue, 'group_battle'):
            return True
        if any(isinstance(actor, Lich) for actor in participants):
            if self.show(battle.dialogue, 'lich_battle'):
                return True
        if battle.enemy_direction is not None and self.show(battle.dialogue, 'defense'):
            return True
        return False

    def battle_won(self, battle):
        if not self.ready or battle.cause == 'debug':
            return
        if any(isinstance(actor, Lich) for actor in battle.defeated):
            self.wins.add('lich')
        if any(isinstance(actor, Slime) for actor in battle.defeated):
            self.wins.add('group' if len(battle.defeated) > 1 else 'single')
        self.save()
