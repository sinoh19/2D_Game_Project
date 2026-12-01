import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from game.enemies import Lich
from game.scenes.melee import MeleeScene
from game.lich_ritual import LichRituals, RAISE_SECONDS


class LichAttackAnimationTests(unittest.TestCase):
    def setUp(self):
        self.actor = SimpleNamespace(hp=35)
        self.battle = SimpleNamespace(
            enemy=self.actor, active_enemy=self.actor, death_elapsed=None,
            attack_elapsed=None, enemy_elapsed=0.0, player_attack_landed=False,
            attack_blocked=False, idle_elapsed=0.0, player_x=215,
            enemy_attack_duration=Lich.melee_attack_duration,
            enemy_impact_time=Lich.melee_impact_time, enemy_attack_evaded=False,
            enemy_x=lambda actor: 425, zoom_point=lambda x, y, zoom: (x, y),
            rituals=SimpleNamespace(frame=Mock(return_value=None),
                                    steady_hand=Mock(return_value=False), draw_aura=Mock(),
                                    normal_attack_impact=Mock()))
        self.frames = [Mock(w=128, h=224) for _ in range(13)]
        self.idle = [Mock(w=128, h=171) for _ in range(6)]
        self.art = SimpleNamespace(
            FRAME_WIDTH=64, FRAME_HEIGHT=85.5, FRAME_COUNT=6,
            melee_ritual_frames=self.frames, melee_frames=self.idle,
            draw_ritual_holding=Mock(), draw_projectile=Mock(), draw_impact=Mock())

    def draw(self, elapsed):
        self.battle.enemy_elapsed = elapsed
        MeleeScene.draw_lich(self.battle, self.art)

    def test_normal_attack_raises_and_lowers_using_ritual_frames(self):
        for elapsed, frame in ((0.0, 0), (.35, 3), (2.91, 9), (3.21, 12)):
            with self.subTest(elapsed=elapsed):
                self.draw(elapsed)
                self.frames[frame].clip_composite_draw.assert_called_once()
                self.frames[frame].clip_composite_draw.reset_mock()

    def test_normal_attack_holds_ritual_pose_and_hits_without_projectile(self):
        self.draw(RAISE_SECONDS)
        self.assertEqual(self.art.draw_ritual_holding.call_args.args[0], 6)
        self.art.draw_projectile.assert_not_called()
        self.art.draw_impact.assert_not_called()
        self.assertAlmostEqual(self.battle.enemy_impact_time, 2.9)

    def test_projectile_does_not_launch_during_raise(self):
        self.draw(Lich.melee_impact_time - .001)
        self.art.draw_projectile.assert_not_called()
        self.art.draw_impact.assert_not_called()

    def test_no_projectile_during_any_attack_phase(self):
        for elapsed in (0, .2, .35, .6, 1.2, 1.9):
            self.draw(elapsed)
        self.art.draw_projectile.assert_not_called()

    def test_instant_hit_uses_normal_damage_once(self):
        actor = Lich.__new__(Lich)
        actor.melee_name = '리치'
        actor.roll_damage = Mock(return_value=(7, False))
        self.battle.active_enemy = self.battle.enemy = actor
        self.battle.enemy_elapsed = Lich.melee_impact_time - .01
        self.battle.enemy_direction = 0
        self.battle.selected = 1
        self.battle.debug_dodge_pending = False
        self.battle.support_bonus = 0
        self.battle.app = None
        self.battle.record = Mock()
        self.battle.enemy_uses_focus = lambda: False
        self.battle.player = SimpleNamespace(hp=100, stat_value=lambda name: 0)

        def take_damage(damage, **kwargs):
            self.battle.player.hp -= damage

        self.battle.player.take_damage = Mock(side_effect=take_damage)
        with patch('game.scenes.melee.play_sound'):
            MeleeScene.update_enemy_attack(self.battle, .02)
            self.assertEqual(self.battle.player.hp, 93)
            MeleeScene.update_enemy_attack(self.battle, .02)
        actor.roll_damage.assert_called_once()
        self.battle.player.take_damage.assert_called_once_with(7, damage_type='magic')
        self.battle.rituals.normal_attack_impact.assert_called_once_with(actor, landed=True)

    def test_first_attack_draws_circle_without_concentration_state(self):
        actor = Lich.__new__(Lich)
        actor.hp = 35
        self.battle.active_enemy = actor
        self.battle.enemy_elapsed = RAISE_SECONDS + .21
        self.battle.render_zoom = lambda actor, zoom: zoom
        self.art.ritual_circle_frames = [Mock(w=64, h=64) for _ in range(17)]
        self.battle.field = SimpleNamespace(assets=SimpleNamespace(lich_art=self.art))
        rituals = LichRituals(self.battle)
        rituals.draw_circles(1.0)
        self.art.ritual_circle_frames[2].clip_composite_draw.assert_called_once()
        self.assertEqual(rituals.states, {})

    def test_normal_hit_starts_shared_burst_shatter_and_screen_effects(self):
        self.battle.app = None
        rituals = LichRituals(self.battle)
        with patch('game.lich_ritual.play_sound') as sound:
            rituals.normal_attack_impact(self.actor, landed=True)
        self.assertEqual(rituals.impact_age, 0.0)
        self.assertEqual(len(rituals.shatters), 1)
        sound.assert_called_once_with(None, 'ritual_burst')

    def test_guarded_or_evaded_spell_shatters_without_damage_reaction(self):
        self.battle.app = None
        rituals = LichRituals(self.battle)
        with patch('game.lich_ritual.play_sound'):
            rituals.normal_attack_impact(self.actor, landed=False)
        self.assertIsNone(rituals.impact_age)
        self.assertEqual(len(rituals.shatters), 1)

    def test_existing_concentration_pose_has_priority(self):
        self.battle.rituals.frame.return_value = 8
        self.battle.rituals.steady_hand.return_value = True
        self.draw(.1)
        self.assertEqual(self.art.draw_ritual_holding.call_args.args[0], 8)

    def test_idle_keeps_original_hover_animation(self):
        self.draw(None)
        self.idle[0].clip_composite_draw.assert_called_once()
        self.art.draw_ritual_holding.assert_not_called()
        self.art.draw_projectile.assert_not_called()


if __name__ == '__main__':
    unittest.main()
