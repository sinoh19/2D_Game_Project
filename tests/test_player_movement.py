import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from game.dungeon import Knight
from game.scenes.field import FieldScene


class PlayerMovementTests(unittest.TestCase):
    def setUp(self):
        animations = json.loads((ROOT / 'assets/dungeon/character.json').read_text(encoding='utf-8'))
        self.scene = SimpleNamespace(
            solids=[(0, 288, 1000, 360)], platforms=[], slopes=[], width=1000,
            layout={'height': 360}, assets=SimpleNamespace(animations=animations))
        self.player = Knight(self.scene, (100, 288))

    def test_landing_allows_immediate_movement(self):
        self.player.land_time = 0.0
        self.player.step(1 / 120, 1)
        self.assertGreater(self.player.x, 100)
        self.assertIsNone(self.player.land_time)

    def test_landing_allows_buffered_jump(self):
        self.player.land_time = 0.0
        self.player.jump()
        for _ in range(12):
            self.player.step(1 / 120, 0)
        self.assertLess(self.player.y, 288)
        self.assertLess(self.player.vy, 0)

    def test_takeoff_keeps_horizontal_motion(self):
        self.player.jump()
        self.player.step(1 / 120, 1)
        self.assertIsNotNone(self.player.prepare_time)
        self.assertAlmostEqual(self.player.x, 100 + 140 / 120)

    def test_dash_recovery_connects_to_movement_and_jump(self):
        for jumping in (False, True):
            with self.subTest(jumping=jumping):
                self.setUp()
                self.player.dash_time = self.player.DASH_PUSH_END
                if jumping:
                    self.player.jump()
                self.player.step(1 / 120, 1)
                self.assertIsNone(self.player.dash_time)
                self.assertGreater(self.player.x, 100)
                if jumping:
                    self.assertIsNotNone(self.player.prepare_time)

    def test_dash_push_cannot_be_cancelled_early(self):
        self.player.dash_time = .2
        self.player.jump()
        self.player.step(1 / 120, -1)
        self.assertIsNotNone(self.player.dash_time)
        self.assertIsNone(self.player.prepare_time)
        self.assertGreater(self.player.x, 100)

    def test_attack_recovery_connects_to_movement_and_jump(self):
        for jumping in (False, True):
            with self.subTest(jumping=jumping):
                self.setUp()
                self.player.attack_time = self.player.ATTACK_RECOVERY_START
                if jumping:
                    self.player.jump()
                self.player.step(1 / 120, 1)
                self.assertIsNone(self.player.attack_time)
                self.assertGreater(self.player.x, 100)
                if jumping:
                    self.assertIsNotNone(self.player.prepare_time)

    def test_active_attack_retains_movement_lock(self):
        self.player.attack_time = .8
        self.player.step(1 / 120, 1)
        self.assertEqual(self.player.x, 100)
        self.assertIsNotNone(self.player.attack_time)

    def test_terrain_still_blocks_movement(self):
        self.scene.solids.append((120, 180, 152, 288))
        for _ in range(60):
            self.player.step(1 / 120, 1)
        self.assertAlmostEqual(self.player.x, 120 - self.player.HALF_WIDTH)

    def test_idle_landing_animation_is_preserved(self):
        self.player.land_time = 0.0
        self.player.step(1 / 120, 0)
        self.assertEqual(self.player.clip[0], 'land')

    def test_moving_touchdown_immediately_uses_walk_clip(self):
        self.player.y = 287.5
        self.player.vy = 100
        self.player.grounded = False
        self.player.step(1 / 120, 1)
        self.assertTrue(self.player.grounded)
        self.assertEqual(self.player.clip[0], 'walk')

    def test_stationary_touchdown_uses_landing_clip(self):
        self.player.y = 287.5
        self.player.vy = 100
        self.player.grounded = False
        self.player.step(1 / 120, 0)
        self.assertEqual(self.player.clip[0], 'land')

    def test_walk_entry_skips_held_contact_pose_and_keeps_advancing(self):
        for was_grounded in (False, True):
            with self.subTest(was_grounded=was_grounded):
                self.setUp()
                field = SimpleNamespace(player=self.player, assets=self.scene.assets,
                                        app=None, walk_sound_active=False)
                self.player.moving = True
                self.player.x += 1
                with patch('game.scenes.field.play_sound') as sound:
                    FieldScene.update_walk_audio(field, 1 / 120, 100, was_grounded)
                    sound.assert_called_once_with(None, 'step0')
                    self.assertEqual(self.player.walk_time, .125)
                    self.player.x += 1
                    FieldScene.update_walk_audio(field, 1 / 120, 101, True)
                    self.assertAlmostEqual(self.player.walk_time, .125 + 1 / 120)

    def test_walk_clock_and_footstep_stay_in_sync(self):
        field = SimpleNamespace(player=self.player, assets=self.scene.assets,
                                app=None, walk_sound_active=True, footstep_index=0)
        self.player.moving = True
        self.player.walk_time = .49
        self.player.x += 1
        with patch('game.scenes.field.play_sound') as sound:
            FieldScene.update_walk_audio(field, .02, 100, True)
            sound.assert_called_once_with(None, 'step1')
            self.assertAlmostEqual(self.player.walk_time, .51)


if __name__ == '__main__':
    unittest.main()
