import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from game.healing_aura import HealingAura
from game.items import heal


class HealingAuraTests(unittest.TestCase):
    def setUp(self):
        self.aura = HealingAura()
        self.player = SimpleNamespace(hp=85, max_hp=100, healing_aura=self.aura)

    def test_successful_potion_starts_aura_and_keeps_existing_heal_amount(self):
        consumed, message = heal(self.player)
        self.assertTrue(consumed)
        self.assertEqual(self.player.hp, 95)
        self.assertEqual(self.aura.elapsed, 0.0)

    def test_full_hp_does_not_start_aura(self):
        self.player.hp = 100
        self.assertFalse(heal(self.player)[0])
        self.assertIsNone(self.aura.elapsed)

    def test_partial_heal_still_triggers_aura(self):
        self.player.hp = 99
        self.assertTrue(heal(self.player)[0])
        self.assertEqual(self.player.hp, 100)
        self.assertIsNotNone(self.aura.elapsed)

    def test_aura_fades_and_expires(self):
        self.aura.start()
        self.aura.update(.9)
        middle_alpha = max(color[3] for bounds, color in self.aura.shapes())
        self.aura.update(.94)
        late_alpha = max(color[3] for bounds, color in self.aura.shapes())
        self.assertLess(late_alpha, middle_alpha)
        self.aura.update(.02)
        self.assertIsNone(self.aura.elapsed)
        self.assertEqual(self.aura.shapes(), [])

    def test_aura_rises_from_feet(self):
        self.aura.start()
        self.aura.update(.1)
        early_top = min(bounds[1] for bounds, color in self.aura.shapes())
        self.aura.update(1.0)
        late_top = min(bounds[1] for bounds, color in self.aura.shapes())
        self.assertLess(late_top, early_top - 20)

    def test_another_potion_restarts_effect(self):
        heal(self.player)
        self.aura.update(.8)
        heal(self.player)
        self.assertEqual(self.aura.elapsed, 0.0)

    def test_effect_follows_actor_and_camera_transform(self):
        self.aura.start()
        self.aura.update(.8)
        with patch('game.healing_aura.p2d.SDL_GetRenderDrawBlendMode'), \
                patch('game.healing_aura.p2d.SDL_SetRenderDrawBlendMode'), \
                patch('game.healing_aura.backend.renderer', None, create=True), \
                patch('game.healing_aura.drawing.rectangle') as draw:
            self.aura.draw(100, 200, actor_scale=2,
                           transform=lambda x, y: (x - 40, y - 10))
        first_bounds, color = next((bounds, color) for bounds, color in self.aura.shapes() if color[3])
        self.assertEqual(draw.call_args_list[0].args[0],
                         tuple(value * 2 + (60 if index % 2 == 0 else 190)
                               for index, value in enumerate(first_bounds)))


if __name__ == '__main__':
    unittest.main()
