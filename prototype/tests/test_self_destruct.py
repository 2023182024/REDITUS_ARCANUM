"""Scripted self-destruction waits for its dedicated motion and blast."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battle import Battle, SelfDestructEffectState
from final_boss import BASILEUS_ID, ENCOUNTER_ID
from ui import BattleScreen, DESIGN_HEIGHT, EnemySprite


class FakeImage:
    def __init__(self):
        self.opacities = []

    def opacify(self, opacity):
        self.opacities.append(opacity)


class SelfDestructTest(unittest.TestCase):
    def _detonate(self, battle, source, skill):
        delayed = skill.effect_key == "swan_versailles"
        original_hp = {hero.unit_id: hero.hp for hero in battle.party}
        battle.phase = "defense_timing"
        battle.incoming_source = source
        battle.incoming_target = battle.party[0]
        battle.incoming_skill = skill
        with patch("battle.time.monotonic", return_value=100.0):
            battle._resolve_enemy_attack("PERFECT")
        self.assertEqual(source.alive, delayed)
        self.assertEqual(battle.phase, "self_destruct" if delayed else "result")
        self.assertEqual(source.unit_id in battle.self_destructed_ids, not delayed)
        self.assertNotIn("self_destruct", battle.sfx_events)
        effect = battle.self_destruct_effect
        self.assertEqual(effect.started_at, 100.0 if delayed else battle.result_until)
        if delayed:
            self.assertEqual(effect.quality, "PERFECT")
            self.assertEqual({hero.unit_id: hero.hp for hero in battle.party}, original_hp)

        battle.update(effect.started_at - 0.01)
        self.assertEqual(battle.phase, "self_destruct" if delayed else "result")
        battle.update(effect.started_at)
        self.assertEqual(battle.phase, "self_destruct")
        battle.update(effect.blast_at - 0.01)
        self.assertNotIn("self_destruct", battle.sfx_events)
        if delayed:
            self.assertEqual({hero.unit_id: hero.hp for hero in battle.party}, original_hp)
        battle.update(effect.blast_at)
        if delayed:
            self.assertFalse(source.alive)
            self.assertIn(source.unit_id, battle.self_destructed_ids)
            self.assertTrue(all(hero.hp < original_hp[hero.unit_id] for hero in battle.party))
            self.assertEqual(battle.result_started_at, effect.blast_at)
        battle.update(effect.blast_at + 0.01)
        self.assertEqual(battle.sfx_events.count("self_destruct"), 1)
        battle.update(effect.ends_at)
        self.assertIsNone(battle.self_destruct_effect)
        self.assertNotEqual(battle.phase, "self_destruct")

    def test_pawn_promotion(self):
        battle = Battle(["A"], "floor3_pieces")
        pawn = next(enemy for enemy in battle.enemies if enemy.sprite_id == "pawn")
        battle.promotion_rounds[pawn.unit_id] = battle.round
        battle.order_index = next(i for i, entry in enumerate(battle.order) if entry.actor is pawn)
        battle._enemy_action(pawn)
        self.assertEqual(battle.incoming_skill.effect_key, "promotion")
        self._detonate(battle, pawn, battle.incoming_skill)

    def test_basileus_versailles_and_revival(self):
        battle = Battle(["A", "C"], ENCOUNTER_ID)
        battle.enemies = battle.final_boss.start_second_stage(battle.round)
        basileus = next(enemy for enemy in battle.enemies if enemy.unit_id == BASILEUS_ID)
        skill = next(card for card in basileus.skills if card.effect_key == "swan_versailles")
        self._detonate(battle, basileus, skill)
        battle.round = battle.final_boss.revive_at[BASILEUS_ID]
        battle._begin_round()
        self.assertTrue(basileus.alive)
        self.assertNotIn(BASILEUS_ID, battle.self_destructed_ids)

    def test_visuals_move_then_blast_without_defeat_sprite(self):
        screen = BattleScreen.__new__(BattleScreen)
        calls = []
        screen.image = lambda image, x, y, w, h: calls.append((image, x, y, w, h))
        screen.party_display_positions = {"A": (230, 450)}
        screen._hero_visual_position = lambda hero, x, y, battle: (x, y, 1)
        screen.self_destruct_boom = FakeImage()
        screen.final_dark_boom = FakeImage()
        sprite = EnemySprite(FakeImage(), 100, 80, 1, False)

        for encounter, source_id, key, blast_image, blast_x in (
            ("floor3_pieces", "pawn", "promotion", screen.self_destruct_boom, 230),
            (ENCOUNTER_ID, BASILEUS_ID, "swan_versailles", screen.final_dark_boom, 500),
        ):
            with self.subTest(key=key):
                battle = Battle(["A"], encounter)
                if key == "promotion":
                    source = next(e for e in battle.enemies if e.sprite_id == "pawn")
                else:
                    battle.enemies = battle.final_boss.start_second_stage(battle.round)
                    source = next(e for e in battle.enemies if e.unit_id == source_id)
                effect = SelfDestructEffectState(source.unit_id, "A", key, 100.0)
                battle.self_destruct_effect = effect
                calls.clear()
                screen._draw_self_destruct(battle, source, 100.0, 800, 400, sprite)
                self.assertEqual(calls[-1][0], sprite.image)
                self.assertEqual(calls[-1][1], 800)
                screen._draw_self_destruct(battle, source, effect.blast_at - 0.001, 800, 400, sprite)
                self.assertLess(abs(calls[-1][1] - (230 if key == "promotion" else 500)), 1)
                screen._draw_self_destruct(battle, source, effect.blast_at + effect.blast_duration * 0.99, 800, 400, sprite)
                self.assertIs(calls[-1][0], blast_image)
                self.assertEqual(calls[-1][1], blast_x)
                self.assertEqual(calls[-1][2], 450 if key == "promotion" else 440)
                if key == "swan_versailles":
                    self.assertGreater(calls[-1][3], DESIGN_HEIGHT * 1.34)
                self.assertLess(blast_image.opacities[-2], 1)
                self.assertEqual(blast_image.opacities[-1], 1)
                previous = len(calls)
                screen._draw_self_destruct(battle, source, effect.ends_at, 800, 400, sprite)
                self.assertEqual(len(calls), previous)


if __name__ == "__main__":
    unittest.main()
