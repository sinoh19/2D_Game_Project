"""Battle-only summoned skeleton, using a temporary single-pose sprite."""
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
