"""Turn order, card play, timing commands and battle resolution."""

from __future__ import annotations

from copy import deepcopy
import random
import time
from dataclasses import dataclass, replace

from cards import SkillCard
from final_boss import (
    ALL_PARTY_ATTACKS, COLLAPSE_DURATION, ENCOUNTER_ID, FINAL_DEATH_DURATION, GAGIEL_SPEED,
    REVIVAL_DURATION, ROAR_FPS, ROAR_FRAMES, ROAR_IMPACT_FRAME, SPLASH, SUPPORT_EFFECTS, FinalBoss,
)
from status_effects import StatusEffect
from traits import LUMIEL_TARGET_WEIGHT, NEIRA_NEXT_ROUND_ATTACK_BONUS, NEIRA_TARGET_WEIGHT
from units import Combatant, Enemy, PlayerCharacter, create_enemies, create_party


@dataclass
class TurnEntry:
    actor: Combatant
    die: int
    speed: int
    action_number: int = 1
    actions_this_round: int = 1
    previous_index: int | None = None
    previous_speed: int | None = None
    extra_action: bool = False
    forced_card: SkillCard | None = None


@dataclass(frozen=True)
class AttackEffectState:
    source_id: str
    target_id: str
    source_side: str
    quality: str
    started_at: float


@dataclass(frozen=True)
class DefenseEffectState:
    target_id: str
    effect_key: str
    started_at: float


@dataclass(frozen=True)
class SelfDestructEffectState:
    source_id: str
    target_id: str
    skill_key: str
    started_at: float
    quality: str | None = None

    @property
    def move_duration(self) -> float:
        return 0.30 if self.skill_key == "promotion" else 0.48

    @property
    def blast_duration(self) -> float:
        return 0.72 if self.skill_key == "promotion" else 0.90

    @property
    def blast_at(self) -> float:
        return self.started_at + self.move_duration

    @property
    def ends_at(self) -> float:
        return self.blast_at + self.blast_duration


class Battle:
    ROUND_INTRO_DURATION = 1.0
    ENEMY_SKILL_REVEAL_DURATION = 1.5
    MULTI_HIT_GAP = 0.42
    PLAYER_SPEED_SHIFT = 15
    FOCUS_TIMING_SPEED_SCALE = 0.75
    LUMIEL_GUARD_REDUCTION = 0.25
    HEART_DEFEAT_HEAL_RATIO = 0.40
    TWIN_SURVIVOR_REDUCTION = 0.30
    PAWN_PROMOTION_ACTIONS = 3
    VULNERABLE_AMOUNT = 0.25
    CONFIDENCE_DAMAGE_BONUS = 0.30
    BLEED_AMOUNT = 7
    BLEED_TURNS = 2
    PERFECT_MULTIPLIER = 1.6
    GOOD_MULTIPLIER = 1.0
    MISS_MULTIPLIER = 0.5

    def __init__(
        self,
        character_ids: list[str] | None = None,
        encounter_id: str = "corridor",
        decks: dict[str, list[SkillCard]] | None = None,
        relic_ids: list[str] | None = None,
        roster: list[PlayerCharacter] | None = None,
    ) -> None:
        self.character_ids = (
            [hero.unit_id for hero in roster]
            if roster is not None
            else list(character_ids) if character_ids is not None else list("ABCD")
        )
        self.encounter_id = encounter_id
        self.relic_ids = list(relic_ids or [])
        self.deck_templates = {
            character_id: [replace(card) for card in decks[character_id]]
            for character_id in self.character_ids
            if decks and character_id in decks
        }
        if roster is None:
            self.party = create_party(self.character_ids, self.deck_templates)
            self.retry_roster = deepcopy(self.party)
        else:
            # Battle setup shuffles and moves cards between zones. Keep the
            # campaign state from immediately before that mutation.
            self.retry_roster = deepcopy(roster)
            self.party = roster
            for hero in self.party:
                hero.deck.extend(hero.hand)
                hero.deck.extend(hero.discard)
                for template in self.deck_templates.get(hero.unit_id, []):
                    if template.ultimate_owner_id and not any(
                        card.ultimate_owner_id == template.ultimate_owner_id for card in hero.deck
                    ):
                        hero.deck.append(replace(template))
                random.shuffle(hero.deck)
                hero.hand.clear()
                hero.discard.clear()
                hero.draw_opening_hand()
                hero.alive = hero.hp > 0
                hero.clear_battle_effects()
        for hero in self.party:
            if "karmina_start_stack" in hero.bonus_traits:
                hero.perfect_stacks = 1
        self.final_boss = FinalBoss() if encounter_id == ENCOUNTER_ID else None
        self.enemies = self.final_boss.enemies if self.final_boss else create_enemies(encounter_id)
        self._initialize_enemy_hands()
        self.round = 1
        self.order: list[TurnEntry] = []
        self.order_index = 0
        self.active: PlayerCharacter | None = None
        self.selected_card: SkillCard | None = None
        self.attack_target: Enemy | None = None
        self.incoming_target: PlayerCharacter | None = None
        self.incoming_source: Enemy | None = None
        self.incoming_skill: SkillCard | None = None
        self.enemy_skill_reveal_started_at = 0.0
        self.timing_start = time.monotonic()
        self.timing_speed = 1.0
        self.timing_center = 0.5
        self.perfect_window = 0.055
        self.good_window = 0.17
        self.timing_bonus = 0.0
        self.attack_hit_index = 0
        self.attack_hit_qualities: list[str] = []
        self.card_damage_scale = 1.0
        self.card_uses: dict[tuple[str, str], int] = {}
        self.promotion_rounds: dict[str, int] = {}
        self.attack_internal_bonus = 0.0
        self.attack_weak_scale = 1.0
        self.attack_base_bonus_pct = 0.0
        self.attack_timing_speed_scale = 1.0
        self.next_attack_timing_speed_scale: dict[str, float] = {}
        self.next_speed_adjustments: dict[str, int] = {}
        self.round_speed_adjustments: dict[str, int] = {}
        self.stopped_this_round: set[str] = set()
        self.guard_reduction_by_id: dict[str, tuple[int, float]] = {}
        self.multi_hit_next_at = 0.0
        self.result_quality = "GOOD"
        self.result_color = (240, 236, 218)
        self.result_target_id: str | None = None
        self.result_damage = 0
        self.result_stun_blocked = False
        self.result_extra_hits: list[tuple[Combatant, int]] = []
        self.result_started_at = 0.0
        self.attack_effect: AttackEffectState | None = None
        self.defense_effect: DefenseEffectState | None = None
        self.self_destruct_effect: SelfDestructEffectState | None = None
        self.self_destructed_ids: set[str] = set()
        self.self_destruct_sound_played = False
        self.sfx_events: list[str] = []
        self.boss_roar_sound_played = False
        self.result_until = 0.0
        self.log_lines: list[str] = []
        self.roll_by_id: dict[str, int] = {}
        self.rng = random.Random()
        self.pending_speed_bonus_ids: set[str] = set()
        self.first_allied_actor_id: str | None = None
        self.first_ally_attack_used = False
        self.first_enemy_kill_extra_used = False
        self.empty_hand_relic_used = False
        self.fortune_coin_used = False
        self.pending_extra_actions: list[PlayerCharacter] = []
        self.immortal_goblet_used = False
        self.life_crystal_used_ids: set[str] = set()
        self.time_shard_used_ids: set[str] = set()
        self.next_attack_bonus_pct: dict[str, float] = {}
        self.used_ultimate_ids: set[str] = set()
        self.damaged_this_round: set[str] = set()
        self.neira_attack_bonus_round = 0
        self.neira_draw_round = 0
        self.karmina_third_stack_used = False
        self.ultimate_perfect_until: dict[str, int] = {}
        self.ultimate_evasion_until: dict[str, int] = {}
        self.pending_onslaught_ids: set[str] = set()
        self.pending_confidence_round: dict[str, int] = {}
        self.fresh_taunt_ids: set[str] = set()
        self._note("전투 시작 · 캐릭터별 덱에서 손패 3장을 뽑았습니다.")
        if self.encounter_id == "floor2_boss":
            self._note("1턴에 보스가 2회 행동합니다.")
        if not self._check_battle_end():
            self._begin_round()

    @property
    def living_enemies(self) -> list[Enemy]:
        return [enemy for enemy in self.enemies if enemy.alive]

    def twin_survivor_reduction(self, target: Combatant) -> float:
        if (
            self.encounter_id == "floor3_twins"
            and isinstance(target, Enemy)
            and target.alive
            and len(self.enemies) == 2
            and any(enemy is target for enemy in self.enemies)
            and any(enemy is not target and not enemy.alive for enemy in self.enemies)
        ):
            return self.TWIN_SURVIVOR_REDUCTION
        return 0.0

    def _initialize_enemy_hands(self) -> None:
        higher_tier = (
            "elite" in self.encounter_id or "boss" in self.encounter_id
            or self.encounter_id in {
                "floor3_twins", "floor3_jester", "floor3_clock",
                "floor3_rematch_1", "floor3_rematch_2",
            }
        )
        capacity = (3 if higher_tier else 2) + int(self.encounter_id.startswith("floor3_"))
        for enemy in self.enemies:
            if self.final_boss and enemy is self.final_boss.boss:
                continue
            enemy.hand_capacity = capacity
            enemy.refill_hand()

    @property
    def living_party(self) -> list[PlayerCharacter]:
        return [hero for hero in self.party if hero.alive]

    @property
    def round_label(self) -> str:
        return "???" if self.final_boss and self.final_boss.stage == 2 else f"{self.round}턴"

    def attack_targets(self, source: Combatant) -> list[Combatant]:
        opponents = self.living_enemies if source.side == "player" else self.living_party
        hidden = source.statuses.get("swan_hide")
        if hidden and len(opponents) > 1:
            opponents = [unit for unit in opponents if unit.unit_id != hidden.target_id]
        blind = source.statuses.get("blind")
        if blind:
            forced = next((unit for unit in opponents if unit.unit_id == blind.target_id), None)
            if forced:
                return [forced]
            if not hidden or hidden.target_id != blind.target_id:
                source.statuses.consume("blind")
        return opponents

    def _note(self, message: str) -> None:
        self.log_lines.insert(0, message)
        self.log_lines = self.log_lines[:4]

    def _has_relic(self, relic_id: str) -> bool:
        return relic_id in self.relic_ids

    def _queue_extra_action(self, hero: PlayerCharacter, source: str = "유물 효과") -> None:
        if not self.order or self.order_index >= len(self.order):
            self.pending_extra_actions.append(hero)
        else:
            original = next(entry for entry in self.order if entry.actor is hero)
            self.order.insert(
                self.order_index + 1,
                TurnEntry(hero, original.die, original.speed),
            )
        self._note(f"{hero.name} · {source}로 추가 행동을 얻었습니다.")

    def _check_karmina_third_stack(self, hero: PlayerCharacter) -> None:
        if (
            hero.unit_id == "D" and "karmina_third_stack" in hero.bonus_traits
            and hero.perfect_stacks >= 3 and not self.karmina_third_stack_used
        ):
            self.karmina_third_stack_used = True
            drawn = hero.draw(1)
            self._queue_extra_action(hero, "삼중 절정")
            self._note(f"삼중 절정 · {hero.name} 카드 {drawn}장 드로우")

    def _receive_hit(
        self, target: Combatant, damage: float, *, guardable: bool = True,
        attacker: Combatant | None = None, fixed: bool = False,
    ) -> int:
        previous_hp = target.hp
        if damage > 0 and target.statuses.consume("immunity"):
            self._note(f"{target.name} · 호신술로 피해를 막았습니다.")
            return 0
        boss = self.final_boss
        guard = self.guard_reduction_by_id.get(target.unit_id)
        if not fixed and guardable and guard and guard[0] == self.round:
            damage *= 1 - guard[1]
        if not fixed:
            damage *= 1 - self.twin_survivor_reduction(target)
        if boss and not fixed:
            damage *= boss.damage_scale(target, self.round)
        if isinstance(target, PlayerCharacter) and "adeline_armor" in target.bonus_traits:
            damage *= 0.90
        amount = target.receive_hit(damage, fixed=fixed)
        if isinstance(target, PlayerCharacter) and target.hp < previous_hp:
            self.damaged_this_round.add(target.unit_id)
        if (
            boss and target is boss.boss and attacker and attacker.side == "player"
            and attacker.alive and boss.active("swan_golachab", self.round) and previous_hp
        ):
            reflected = self._receive_hit(attacker, min(amount, previous_hp) * 0.3)
            self._note(f"골라캅 · {attacker.name}에게 {reflected} 피해 반사")
        if not isinstance(target, PlayerCharacter):
            if previous_hp > 0 and not target.alive:
                self._enemy_defeated(target)
            return amount

        if not target.alive and self._has_relic("immortal_goblet") and not self.immortal_goblet_used:
            self.immortal_goblet_used = True
            target.hp = min(target.max_hp, 1 + round(target.max_hp * 0.1))
            target.alive = True
            self._note(f"불멸의 성배 · {target.name}이 치명상을 버티고 회복했습니다.")

        crossed_low_health = (
            amount > 0
            and previous_hp > target.max_hp * 0.3
            and target.hp > 0
            and target.hp <= target.max_hp * 0.3
        )
        if crossed_low_health and self._has_relic("life_crystal") and target.unit_id not in self.life_crystal_used_ids:
            self.life_crystal_used_ids.add(target.unit_id)
            recovery = round(target.max_hp * 0.3)
            target.hp = min(target.max_hp, target.hp + recovery)
            self._note(f"생명의 수정 · {target.name} 체력 {recovery} 회복")
        if crossed_low_health and self._has_relic("time_shard") and target.unit_id not in self.time_shard_used_ids:
            self.time_shard_used_ids.add(target.unit_id)
            self._queue_extra_action(target)
            self._note(f"시간의 파편 · {target.name}이 다음 행동을 얻었습니다.")
        return amount

    def _enemy_defeated(self, enemy: Combatant) -> None:
        if self.final_boss:
            self.final_boss.enemy_defeated(enemy, self.round)
        if not isinstance(enemy, Enemy) or enemy.sprite_id != "heart":
            return
        for ally in self.living_enemies:
            restored = round(ally.max_hp * self.HEART_DEFEAT_HEAL_RATIO)
            ally.hp = min(ally.max_hp, ally.hp + restored)
        self._note(f"헌신 · 생존한 적 동료의 체력을 {self.HEART_DEFEAT_HEAL_RATIO:.0%} 회복했습니다.")

    def _begin_round(self) -> None:
        if self.final_boss:
            fallen_support_ids = {enemy.unit_id for enemy in self.enemies[1:] if not enemy.alive}
            self.final_boss.start_round(self)
            for enemy in self.enemies[1:]:
                if enemy.unit_id in fallen_support_ids and enemy.alive:
                    enemy.refill_hand()
                    self.self_destructed_ids.discard(enemy.unit_id)
        self._build_order()
        self.active = None
        self.selected_card = None
        self.phase = "round_intro"
        self.round_intro_until = time.monotonic() + self.ROUND_INTRO_DURATION
        self._note(f"{self.round}턴 시작 · 속도 순서가 정해졌습니다.")

    def _next_speed_bonus(self, unit: Combatant) -> int:
        compass = round(unit.speed * 0.1) if unit.unit_id in self.pending_speed_bonus_ids else 0
        return self.next_speed_adjustments.get(unit.unit_id, 0) + compass

    def effective_speed(self, unit: Combatant, *, next_round: bool = False) -> int:
        if next_round:
            stopped = unit.statuses.get("time_stop")
            if stopped and stopped.turns == 2:
                return 1
        elif unit.unit_id in self.stopped_this_round:
            return 1
        bonus = self._next_speed_bonus(unit) if next_round else self.round_speed_adjustments.get(unit.unit_id, 0)
        return max(1, unit.effective_speed(next_round=next_round) + bonus)

    def effective_attack(self, unit: Combatant) -> float:
        weak_scale = unit.weak_attack_scale()
        using_card = unit is self.active and self.selected_card is not None and self.phase in (
            "player", "attack_timing", "hold_wait", "hold_timing", "multi_hit_pause",
        )
        if using_card and self.phase != "player" and self.attack_hit_index > 0:
            weak_scale = self.attack_weak_scale
        stack_scale = 1.0
        if isinstance(unit, PlayerCharacter) and unit.unit_id == "D":
            stack_rate = 0.18 if using_card and self.selected_card.effect_key == "karmina_karma" else 0.12
            stack_scale += unit.perfect_stacks * stack_rate
        if isinstance(unit, PlayerCharacter):
            if unit.unit_id != "A" and any(
                ally.alive and ally.unit_id == "A" and "adeline_aura" in ally.bonus_traits
                for ally in self.party
            ):
                stack_scale *= 1.05
            if unit.unit_id == "B" and self.neira_attack_bonus_round == self.round:
                stack_scale *= 1 + NEIRA_NEXT_ROUND_ATTACK_BONUS
        boss_scale = self.final_boss.attack_scale(unit, self.round) if self.final_boss else 1.0
        return unit.attack * weak_scale * stack_scale * boss_scale

    def _build_order(self) -> None:
        old_slots: dict[str, list[tuple[int, int]]] = {}
        for index, entry in enumerate(self.order):
            old_slots.setdefault(entry.actor.unit_id, []).append((index, entry.speed))
        actors = [unit for unit in (*self.party, *self.enemies) if unit.alive]
        self.stopped_this_round = {unit.unit_id for unit in actors if unit.statuses.has("time_stop")}
        self.roll_by_id = {unit.unit_id: self.rng.randint(1, 6) for unit in actors}
        self.round_speed_adjustments = {unit.unit_id: self._next_speed_bonus(unit) for unit in actors}
        self.order = [TurnEntry(unit, self.roll_by_id[unit.unit_id], self.effective_speed(unit)) for unit in actors]
        self.order.sort(key=lambda entry: (-entry.speed, -entry.die))
        base_order = self.order
        self.order = []
        for entry in base_order:
            actions = entry.actor.actions_per_round if isinstance(entry.actor, Enemy) else 1
            if self.encounter_id == "floor2_boss" and self.round == 1 and entry.actor.unit_id == "veil_archivist":
                actions = 2
            self.order.extend(
                replace(entry, action_number=index, actions_this_round=actions) for index in range(1, actions + 1)
            )
        if self.round == 1:
            self.first_allied_actor_id = next(
                (entry.actor.unit_id for entry in self.order if isinstance(entry.actor, PlayerCharacter)),
                None,
            )
            if "fortune_coin" in self.relic_ids and not self.fortune_coin_used and self.party:
                favored = self.rng.choice(self.living_party)
                favored_index = next(
                    index for index, entry in enumerate(self.order) if entry.actor is favored
                )
                self.order.insert(favored_index + 1, replace(self.order[favored_index]))
                self.fortune_coin_used = True
        for hero in self.pending_extra_actions:
            hero_index = next(
                (index for index, entry in enumerate(self.order) if entry.actor is hero),
                None,
            )
            if hero_index is not None:
                self.order.insert(hero_index + 1, replace(self.order[hero_index]))
        for entry in self.order:
            slots = old_slots.get(entry.actor.unit_id)
            if slots:
                entry.previous_index, entry.previous_speed = slots.pop(0)
        self.pending_extra_actions.clear()
        self.pending_speed_bonus_ids.clear()
        self.next_speed_adjustments.clear()
        self.order_index = 0

    def _check_battle_end(self) -> bool:
        if not self.living_party:
            self.phase = "defeat"
            self._note("파티 전원이 전투 불능입니다.")
        elif self.final_boss and not self.final_boss.boss.alive and self.final_boss.stage == 1:
            self.active = None
            self.selected_card = None
            self.phase = "boss_collapse"
            self.final_boss.started_at = time.monotonic()
            return True
        elif self.final_boss and self.final_boss.stage == 2 and not self.final_boss.boss.alive:
            self.active = None
            self.selected_card = None
            self.phase = "boss_final_death"
            self.final_boss.started_at = time.monotonic()
            self.sfx_events.append("boss_roar")
            self.final_boss.revive_at.clear()
            for support in self.final_boss.enemies[1:]:
                support.hp = 0
                support.alive = False
            return True
        elif not self.living_enemies:
            self.phase = "victory"
            self._note("전투 승리")
        else:
            return False
        self.active = None
        self.round_speed_adjustments.clear()
        self.stopped_this_round.clear()
        self.next_speed_adjustments.clear()
        self.pending_speed_bonus_ids.clear()
        for hero in self.party:
            hero.clear_battle_effects()
        return True

    def _prepare_actor(self) -> None:
        while True:
            if self._check_battle_end():
                return
            if self.order_index >= len(self.order):
                self._end_round()
                if self._check_battle_end():
                    return
                self.round += 1
                self._begin_round()
                return
            entry = self.order[self.order_index]
            actor = entry.actor
            if not actor.alive:
                self.order_index += 1
                continue
            if self.pending_confidence_round.get(actor.unit_id, self.round) < self.round:
                self.pending_confidence_round.pop(actor.unit_id, None)
                actor.statuses.apply("vulnerable", 1, self.VULNERABLE_AMOUNT, hits=1)
                self.next_attack_bonus_pct[actor.unit_id] = (
                    self.next_attack_bonus_pct.get(actor.unit_id, 0.0) + self.CONFIDENCE_DAMAGE_BONUS
                )
                self._note(f"{actor.name} · 자신감: 다음 공격 +30%, 취약 +25%")
            detonating = self.final_boss and self.final_boss.detonation_due(actor, self.round)
            if actor.statuses.has("stun") and not detonating:
                actor.statuses.consume("stun")
                actor.statuses.consume("swan_watch")
                self._note(f"{actor.name} · 기절로 행동을 건너뜁니다.")
                self.order_index += 1
                continue
            if isinstance(actor, PlayerCharacter):
                self.active = actor
                self.phase = "player"
                self.selected_card = None
                if "lumiel_hand_heal" in actor.bonus_traits:
                    recovery = len(actor.hand)
                    for ally in self.living_party:
                        ally.hp = min(ally.max_hp, ally.hp + recovery)
                    self._note(f"손패의 축복 · 모든 아군 체력 {recovery} 회복")
                self._note(f"{actor.name}의 차례입니다. 카드를 고르거나 휴식하세요.")
                return
            if (
                not self.encounter_id.startswith("floor3_") and self.encounter_id != "tutorial"
                and entry.actions_this_round == 1 and self.rng.random() < 0.12
            ):
                self._enemy_rest(actor)
                self.order_index += 1
                continue
            if self._enemy_action(actor):
                return
            self.order_index += 1

    def _end_round(self) -> None:
        for unit in (*self.party, *self.enemies):
            if not unit.alive:
                continue
            if unit.unit_id in self.fresh_taunt_ids:
                blind = unit.statuses.get("blind")
                if blind:
                    blind.turns += 1
            bleed_damage, removed = unit.statuses.end_round()
            if bleed_damage:
                if isinstance(unit, PlayerCharacter) or self.final_boss or self.encounter_id == "floor3_twins":
                    self._receive_hit(unit, bleed_damage, guardable=False)
                else:
                    unit.hp = max(0, unit.hp - bleed_damage)
                    unit.alive = unit.hp > 0
                    if not unit.alive:
                        self._enemy_defeated(unit)
                self._note(f"{unit.name} · 출혈 피해 {bleed_damage}.")
            for key in removed:
                label = StatusEffect(key).label
                self._note(f"{unit.name} · {label} 효과가 해제되었습니다.")
        for hero in self.party:
            hero.rested = False
        neira = next((hero for hero in self.party if hero.unit_id == "B"), None)
        if neira and neira.alive and "neira_unhit" in neira.bonus_traits and "B" not in self.damaged_this_round:
            self.neira_attack_bonus_round = self.round + 1
            self._note("무흠의 반격 · 네이라의 다음 턴 공격력 +10%")
        else:
            self.neira_attack_bonus_round = 0
        self.damaged_this_round.clear()
        self.fresh_taunt_ids.clear()

    def promotion_turns_left(self, pawn: Enemy) -> int:
        # The current action already counts once its card has been revealed.
        acting = self.incoming_source is pawn
        pending = self.order[self.order_index + int(acting):]
        actions_this_round = sum(entry.actor is pawn for entry in pending)
        if pawn.statuses.has("stun"):
            actions_this_round -= 1
        scheduled_round = self.promotion_rounds.get(pawn.unit_id)
        if scheduled_round is not None:
            using_promotion = acting and self.incoming_skill and self.incoming_skill.effect_key == "promotion"
            delay = 0 if actions_this_round > 0 or using_promotion else 1
            return max(delay, scheduled_round - self.round)

        if pawn.hand_count <= 0 or len(pawn.unavailable_skills) == len(pawn.skills):
            actions_this_round -= 1
        actions_left = max(0, self.PAWN_PROMOTION_ACTIONS - pawn.attacks_made - max(0, actions_this_round))
        per_turn = pawn.actions_per_round
        return 1 + (actions_left + per_turn - 1) // per_turn

    def _enemy_rest(self, enemy: Enemy) -> None:
        enemy.refill_hand()
        self._note(f"{enemy.name} · 휴식했습니다.")

    def _enemy_action(self, enemy: Enemy) -> bool:
        is_final_boss = bool(self.final_boss and enemy is self.final_boss.boss)
        scripted_finisher = (
            bool(self.final_boss and self.final_boss.detonation_due(enemy, self.round))
            or self.promotion_rounds.get(enemy.unit_id, self.round + 1) <= self.round
        )
        # Scripted self-destruction keeps its established turn even after the hidden hand is empty.
        if enemy.hand_count <= 0 and not scripted_finisher and not is_final_boss:
            self._enemy_rest(enemy)
            return False
        # Resting heroes are less likely to be selected as an enemy's target.
        targets = self.attack_targets(enemy)
        rested = [hero for hero in targets if hero.rested]
        active_targets = [hero for hero in targets if not hero.rested]
        if rested and active_targets and self.rng.random() < 0.72:
            target = self._weighted_enemy_target(active_targets)
        else:
            target = self._weighted_enemy_target(targets)
        if self.final_boss:
            skill = self.final_boss.choose(self, enemy, self.order[self.order_index].forced_card)
            if skill is None:
                self._enemy_rest(enemy)
                return False
        elif self.promotion_rounds.get(enemy.unit_id, self.round + 1) <= self.round:
            skill = SkillCard(
                "프로모션", "남은 체력 비율에 비례해 피해를 주고 자폭",
                3 * enemy.hp / enemy.max_hp, 0.75, effect_key="promotion",
                source_enemy_id=enemy.sprite_id, rewardable=False,
            )
        else:
            skill = enemy.choose_skill(self.rng)
            if skill is None:
                self._enemy_rest(enemy)
                return False
            if enemy.sprite_id == "pawn" and enemy.attacks_made == self.PAWN_PROMOTION_ACTIONS:
                self.promotion_rounds[enemy.unit_id] = self.round + 1
        if skill.effect_key == "borrow_card":
            cards = target.hand + target.deck + target.discard
            if not cards:
                self._enemy_rest(enemy)
                return False
            copied = self.rng.choice(cards)
            skill = replace(copied, name=f"밑장 빼기 · {copied.name}", source_enemy_id=enemy.sprite_id)
        if not is_final_boss:
            enemy.hand_count = max(0, enemy.hand_count - 1)
        self.incoming_source = enemy
        is_support = skill.effect_key in SUPPORT_EFFECTS or (skill.power == 0 and skill.effect_key == "guard_self")
        self.incoming_target = None if is_support else target
        self.incoming_skill = skill
        self.attack_hit_index = 0
        self.attack_hit_qualities = []
        self.card_damage_scale = self._card_multiplier(enemy, skill)
        self.attack_weak_scale = enemy.weak_attack_scale()
        self.enemy_skill_reveal_started_at = time.monotonic()
        self.attack_internal_bonus = 0.0
        self.timing_speed = skill.timing_speed * self.next_attack_timing_speed_scale.pop(enemy.unit_id, 1.0)
        if self.final_boss and enemy is self.final_boss.boss and self.final_boss.active("swan_ghagiel", self.round):
            self.timing_speed *= GAGIEL_SPEED
        self.timing_center = 0.5
        bonus = 0.04 if target.unit_id == "A" else 0
        self.timing_bonus = bonus
        self.perfect_window = 0.055 + bonus
        self.good_window = 0.17 + bonus
        self._apply_fear(target)
        self.phase = "enemy_skill_reveal"
        self.active = None
        self._note(f"{enemy.name} · {skill.name} 공개 · {target.name} 대상")
        return True

    def _weighted_enemy_target(self, targets: list[PlayerCharacter]) -> PlayerCharacter:
        weights = [
            NEIRA_TARGET_WEIGHT if "neira_aggro" in hero.bonus_traits
            else LUMIEL_TARGET_WEIGHT if "lumiel_hidden" in hero.bonus_traits
            else 1.0
            for hero in targets
        ]
        return self.rng.choices(targets, weights=weights, k=1)[0]

    def begin_attack(self, hero: PlayerCharacter, card: SkillCard, target: Enemy) -> None:
        if self.phase != "player" or hero is not self.active:
            return
        if card not in hero.hand or target not in self.attack_targets(hero):
            return
        hero.hand.remove(card)
        if hero.statuses.consume("swan_watch"):
            self._lose_cards(hero, 1)
            self._note(f"감시 · {hero.name}의 손패 1장 손실")
        self.selected_card = card
        self.attack_target = target
        if hero.unit_id in self.pending_onslaught_ids:
            self.pending_onslaught_ids.remove(hero.unit_id)
            hero.perfect_stacks += 5
            self._check_karmina_third_stack(hero)
            self._note(f"{hero.name} · 몰아칠 준비: PERFECT 중첩 5회 획득")
        now = time.monotonic()
        self.timing_start = now
        self.attack_hit_index = 0
        self.attack_hit_qualities = []
        self.card_damage_scale = self._card_multiplier(hero, card)
        self.attack_internal_bonus = 0.0
        self.attack_weak_scale = 1.0
        self.attack_base_bonus_pct = self.next_attack_bonus_pct.pop(hero.unit_id, 0.0)
        self.attack_timing_speed_scale = self.next_attack_timing_speed_scale.pop(hero.unit_id, 1.0)
        self.timing_speed = card.timing_speed * self.attack_timing_speed_scale
        self.timing_center = 0.5
        bonus = 0.045 if hero.unit_id == "A" else 0
        self.perfect_window = card.perfect_window + bonus
        self.good_window = card.good_window + bonus
        self._apply_fear(hero)
        self.timing_bonus = bonus
        self.phase = "hold_wait" if card.hold_to_judge else "attack_timing"
        self._use_cycle_compass(hero)
        if card.hold_to_judge:
            self._note(f"{hero.name} · {card.name} · SPACE를 누르고 있다가 놓아 판정")
        elif card.hit_count > 1:
            self._note(f"{hero.name} · {card.name} · {card.hit_count}회 연속 판정")
        else:
            self._note(f"{hero.name} · {card.name} · SPACE로 타이밍 입력")

    def _apply_fear(self, hero: Combatant) -> None:
        fear = hero.statuses.get("swan_fear")
        if fear:
            self.perfect_window *= fear.amount
            self.good_window *= fear.amount

    def start_hold_timing(self, now: float | None = None) -> bool:
        if self.phase != "hold_wait" or not self.selected_card or not self.selected_card.hold_to_judge:
            return False
        self.timing_start = time.monotonic() if now is None else now
        self.phase = "hold_timing"
        self._note(f"{self.selected_card.name} · SPACE를 놓으면 판정")
        return True

    def release_hold_timing(self, now: float | None = None) -> str:
        if self.phase != "hold_timing":
            return ""
        self.phase = "attack_timing"
        return self.submit_timing(now)

    def select_card(self, hero: PlayerCharacter, card: SkillCard) -> None:
        if self.phase != "player" or hero is not self.active or card not in hero.hand:
            return
        if card.ultimate_owner_id:
            self.play_ultimate(hero, card)
            return
        if card.power == 0 and card.effect_key == "guard_self":
            hero.statuses.consume("swan_watch")
            hero.hand.remove(card)
            self._use_cycle_compass(hero)
            hero.make_discard(card)
            self._apply_support_card(hero, card)
            return
        self.selected_card = card
        self._note(f"선택 · {card.name} · 화살표로 적을 골라 SPACE를 누르세요.")

    def play_ultimate(self, hero: PlayerCharacter, card: SkillCard) -> bool:
        if (
            self.phase != "player" or self.active is not hero or card not in hero.hand
            or card.ultimate_owner_id != hero.unit_id or hero.unit_id in self.used_ultimate_ids
        ):
            return False
        fallen = [ally for ally in self.party if not ally.alive]
        if card.effect_key == "ultimate_revival" and not fallen:
            self._note("성녀의 기도 · 부활할 아군이 없습니다.")
            return False
        hero.hand.remove(card)
        self.used_ultimate_ids.add(hero.unit_id)
        if card.effect_key == "ultimate_perfect":
            self.ultimate_perfect_until[hero.unit_id] = self.round + 1
        elif card.effect_key == "ultimate_evasion":
            self.ultimate_evasion_until[hero.unit_id] = self.round + 1
        elif card.effect_key == "ultimate_revival":
            ally = fallen[0]
            revival_ratio = 1.0 if "lumiel_healing" in hero.bonus_traits else 0.5
            ally.hp = max(1, round(ally.max_hp * revival_ratio))
            ally.alive = True
            ally.clear_battle_effects()
            self._note(f"{ally.name} · 체력 {ally.hp}/{ally.max_hp}로 부활")
        elif card.effect_key == "ultimate_onslaught":
            self.pending_onslaught_ids.add(hero.unit_id)
        self._note(f"{hero.name} · {card.name} 즉시 발동 · 행동 유지")
        self._use_cycle_compass(hero)
        return True

    def _use_cycle_compass(self, hero: PlayerCharacter) -> None:
        if not hero.hand and self._has_relic("cycle_compass") and not self.empty_hand_relic_used:
            self.empty_hand_relic_used = True
            if hero.draw(1):
                self._note(f"순환의 나침반 · {hero.name}이 카드 1장을 뽑았습니다.")

    def cancel_card_selection(self, hero: PlayerCharacter) -> bool:
        if self.phase != "player" or hero is not self.active or not self.selected_card:
            return False
        card = self.selected_card
        self.selected_card = None
        self.attack_target = None
        self._note(f"{hero.name} · {card.name} 대상 선택을 취소했습니다.")
        return True

    def rest(self, hero: PlayerCharacter) -> None:
        if self.phase != "player" or hero is not self.active:
            return
        if hero.hand and self._is_rest_locked(hero):
            self._note(f"{hero.name} · 강박 상태라 휴식할 수 없습니다.")
            return
        hero.statuses.consume("swan_watch")
        # An empty hand forces a rest and clears the lock.
        if self._is_rest_locked(hero) and not hero.hand:
            hero.statuses.consume("rest_lock")
        amount = 2 if hero.unit_id == "C" else 1
        drawn = hero.draw(amount)
        if (
            self._has_relic("old_pen")
            and len(hero.hand) < 5
            and self.rng.random() < 0.1
        ):
            extra_drawn = hero.draw(1)
            drawn += extra_drawn
            if extra_drawn:
                self._note(f"낡은 만년필 · {hero.name}이 카드 1장을 추가로 뽑았습니다.")
        hero.rested = True
        hero.statuses.rest_tick()
        self._note(f"{hero.name} · 휴식 · 카드 {drawn}장 보충, 적의 표적이 될 확률 감소")
        self.active = None
        self.order_index += 1
        self._prepare_actor()

    @staticmethod
    def _is_rest_locked(hero: PlayerCharacter) -> bool:
        return hero.statuses.has("rest_lock")

    def timing_progress(self, now: float | None = None) -> float:
        if self.phase in ("hold_wait", "multi_hit_pause"):
            return 0.0
        current = time.monotonic() if now is None else now
        travel = ((current - self.timing_start) * self.timing_speed) % 2
        return travel if travel <= 1 else 2 - travel

    def submit_timing(self, now: float | None = None) -> str:
        if self.phase not in ("attack_timing", "defense_timing"):
            return ""
        progress = self.timing_progress(now)
        distance = abs(progress - self.timing_center)
        if distance <= self.perfect_window:
            quality = "PERFECT"
        elif distance <= self.good_window:
            quality = "GOOD"
        else:
            quality = "MISS"
        return self._resolve_timing(quality)

    def _resolve_timing(self, quality: str) -> str:
        judged_hero = self.active if self.phase in ("attack_timing", "hold_timing") else self.incoming_target
        if judged_hero and self.round <= self.ultimate_perfect_until.get(judged_hero.unit_id, 0):
            quality = "PERFECT"
        if self.phase in ("attack_timing", "hold_timing"):
            self._resolve_player_attack(quality)
        elif self.phase == "defense_timing":
            self._resolve_enemy_attack(quality)
        return quality

    def _card_multiplier(self, source: Combatant, card: SkillCard) -> float:
        key = card.effect_key
        if key == "turn_power":
            return 1 + min(self.round, 50) / 100
        if key in ("repeated_power", "inevitable"):
            counter = (source.unit_id, key)
            uses = self.card_uses.get(counter, 0) + 1
            self.card_uses[counter] = uses
            if key == "repeated_power":
                return 1 + uses * 0.10
            return 5.5 if uses % 5 == 0 else 1.0
        allies = self.living_party if source.side == "player" else self.living_enemies
        if key == "clover_strike" and self.rng.random() < 0.10 * len(allies):
            return 2.0
        if key == "revenge" and len(allies) == 1:
            return 1.5
        return 1.0

    def _guard(self, unit: Combatant, reduction: float) -> None:
        previous_round, previous = self.guard_reduction_by_id.get(unit.unit_id, (0, 0.0))
        if previous_round == self.round:
            reduction = max(previous, reduction)
        self.guard_reduction_by_id[unit.unit_id] = (self.round, reduction)

    def _apply_support_card(self, source: Combatant, card: SkillCard) -> None:
        if self.final_boss and card.effect_key in SUPPORT_EFFECTS:
            self.final_boss.support(card, self.round)
        else:
            self._guard(source, 0.30)
        self._show_result("GOOD", source, 0)
        self.result_quality = card.name
        self.result_target_id = None
        self.phase = "result"
        self.result_until = time.monotonic() + 0.9

    def _give_card_action(self, target: Combatant, forced_card: SkillCard | None = None) -> None:
        current = self.order[self.order_index]
        # A bonus action cannot generate another bonus action.
        if current.extra_action:
            return
        self.order.insert(
            self.order_index + 1,
            TurnEntry(
                target, self.roll_by_id[target.unit_id], self.effective_speed(target),
                extra_action=True, forced_card=forced_card,
            ),
        )
        self._note(f"{target.name} · 카드 효과로 추가 행동을 얻었습니다.")

    def _lose_cards(self, target: Combatant, count: int) -> None:
        if isinstance(target, PlayerCharacter):
            for index in sorted(self.rng.sample(range(len(target.hand)), min(count, len(target.hand))), reverse=True):
                target.make_discard(target.hand.pop(index))
        elif isinstance(target, Enemy) and not (self.final_boss and target is self.final_boss.boss):
            target.hand_count = max(0, target.hand_count - count)
            available = [i for i in range(len(target.skills)) if i not in target.unavailable_skills]
            target.unavailable_skills.update(self.rng.sample(available, min(count, len(available))))

    def _apply_card_effect(
        self, source: Combatant, target: Combatant, card: SkillCard, quality: str, hp_damage: int,
    ) -> bool:
        key = card.effect_key
        if target.alive:
            if key == "duel" and hp_damage:
                target.statuses.apply("blind", 3, target_id=source.unit_id)
            elif key == "taunt" and source.alive and quality in ("GOOD", "PERFECT") and hp_damage:
                target.statuses.apply("blind", 2 if quality == "PERFECT" else 1, target_id=source.unit_id)
                self.fresh_taunt_ids.add(target.unit_id)
                self._note(f"{target.name} · {source.name}에게 맹목 적용")
            elif key == "shove" and quality != "MISS":
                return not target.statuses.apply("stun", 1)
            elif key == "shell_game":
                self._lose_cards(target, self.rng.randint(1, 3))
            elif key == "time_pressure" and hp_damage:
                target.statuses.apply("rest_lock", 3)
            elif key == "time_stop" and hp_damage:
                # Age once at the current turn end, then apply for exactly one turn.
                target.statuses.apply("time_stop", 2)
        if key == "guard_self":
            self._guard(source, 0.30)
        elif key == "immunity":
            source.statuses.apply("immunity", hits=1)
        elif key == "life_harvest" and source.alive and hp_damage:
            recovery = round(hp_damage / 2)
            if isinstance(source, PlayerCharacter) and "lumiel_healing" in source.bonus_traits:
                recovery *= 2
            source.hp = min(source.max_hp, source.hp + recovery)
        elif key == "lose_cards":
            for opponent in (self.living_enemies if source.side == "player" else self.living_party):
                self._lose_cards(opponent, 1)
        elif key == "storm" and quality != "MISS":
            allies = self.living_party if source.side == "player" else self.living_enemies
            others = [unit for unit in allies if unit is not source]
            if others:
                self._give_card_action(self.rng.choice(others))
        elif key == "offbeat" and quality == "MISS" and source.alive:
            self._give_card_action(source)
        return False

    def _resolve_player_attack(self, quality: str) -> None:
        hero, card, target = self.active, self.selected_card, self.attack_target
        if not hero or not card or not target:
            return
        attack = self.effective_attack(hero)
        if self.attack_hit_index == 0:
            self.attack_weak_scale = hero.weak_attack_scale()
            hero.statuses.consume("weak")
            if (
                hero.unit_id == self.first_allied_actor_id
                and not self.first_ally_attack_used
                and self._has_relic("first_strike_charm")
            ):
                self.attack_base_bonus_pct += 0.15
                self.first_ally_attack_used = True
        multiplier = {
            "MISS": self.MISS_MULTIPLIER,
            "GOOD": self.GOOD_MULTIPLIER,
            "PERFECT": self.PERFECT_MULTIPLIER,
        }[quality]
        relic_bonus_pct = self.attack_base_bonus_pct
        if quality == "PERFECT" and self._has_relic("precision_clock"):
            relic_bonus_pct += 0.10
        if target.hp >= target.max_hp * 0.5 and self._has_relic("warrior_insignia"):
            relic_bonus_pct += 0.10
        if target.hp <= target.max_hp * 0.5 and self._has_relic("hunter_insignia"):
            relic_bonus_pct += 0.10
        damage = (
            attack
            * card.power
            * self.card_damage_scale
            * multiplier
            * (1 + relic_bonus_pct + self.attack_internal_bonus)
        )
        if quality == "PERFECT" and "adeline_perfect" in hero.bonus_traits:
            damage += 10
        target_was_alive = target.alive
        previous_hp = target.hp
        dealt = self._receive_hit(target, damage, attacker=hero)
        self._record_attack_effect(hero, target, quality)
        self.attack_hit_qualities.append(quality)

        stun_blocked = False
        if quality in ("GOOD", "PERFECT") and card.status_key and target.alive:
            stun_blocked = not target.statuses.apply(card.status_key, card.status_turns, card.status_amount)
        if card.effect_key == "karmina_twin_slash" and quality in ("GOOD", "PERFECT") and target.alive:
            bleed = self.BLEED_AMOUNT * (2 if quality == "PERFECT" else 1)
            target.statuses.apply("bleed", self.BLEED_TURNS, bleed)
        if card.effect_key == "karmina_assault" and quality == "PERFECT" and target.alive:
            stun_blocked = not target.statuses.apply("stun", 1)
        stun_blocked |= self._apply_card_effect(hero, target, card, quality, min(dealt, previous_hp))
        if card.effect_key == "lumiel_heal" and quality in ("GOOD", "PERFECT"):
            self._heal_lowest_party_member(round(dealt * 0.40), source=hero)
        if card.effect_key == "first_aid":
            self._heal_lowest_party_member(round(min(dealt, previous_hp) * 0.50), "응급 처치", hero)
        if card.effect_key == "lumiel_guard":
            for ally in self.living_party:
                if ally is not hero:
                    self._guard(ally, self.LUMIEL_GUARD_REDUCTION)
        if card.effect_key == "lumiel_draw" and quality in ("GOOD", "PERFECT"):
            drawn = hero.draw(1)
            if drawn:
                self._note(f"순환의 노래 · {hero.name}이 카드 1장을 뽑았습니다.")
        if card.effect_key == "neira_triple_assault" and quality in ("GOOD", "PERFECT"):
            self.attack_internal_bonus += 0.03

        if hero.unit_id == "D":
            if quality == "PERFECT":
                hero.perfect_stacks += 1
                self._check_karmina_third_stack(hero)
            elif quality != "GOOD" or "karmina_keep_stack" not in hero.bonus_traits:
                hero.perfect_stacks = 0
        extras = self._apply_splash(hero, target, dealt, card)
        self._show_result(quality, target, dealt, extras, stun_blocked=stun_blocked)
        self._note(
            f"{hero.name} · {card.name} {self.attack_hit_index + 1}/{card.hit_count} · "
            f"{quality} · {dealt} 피해 → {target.name}"
        )

        if card.effect_key == "neira_spin":
            if quality == "MISS":
                self.next_speed_adjustments[hero.unit_id] = -self.PLAYER_SPEED_SHIFT
                self._note(f"회전 베기 실패 · 다음 순서 속도 -{self.PLAYER_SPEED_SHIFT}")
            elif quality == "PERFECT":
                self.next_speed_adjustments[hero.unit_id] = self.PLAYER_SPEED_SHIFT
                self._note(f"회전 베기 PERFECT · 다음 순서 속도 +{self.PLAYER_SPEED_SHIFT}")

        self.attack_hit_index += 1
        stop_chain = not target.alive or not hero.alive or (card.stop_on_miss and quality == "MISS")
        has_more_hits = self.attack_hit_index < card.hit_count and not stop_chain
        if has_more_hits:
            self.multi_hit_next_at = time.monotonic() + self.MULTI_HIT_GAP
            self.phase = "multi_hit_pause"
            return

        if (
            card.effect_key == "adeline_double_slash"
            and target.alive
            and len(self.attack_hit_qualities) == card.hit_count
            and all(hit_quality == "PERFECT" for hit_quality in self.attack_hit_qualities)
        ):
            target.statuses.apply("vulnerable", 1, self.VULNERABLE_AMOUNT, hits=1)
            self._note(f"{target.name} · 취약 상태가 적용되었습니다.")
        if card.effect_key == "neira_focus":
            self.next_attack_timing_speed_scale[hero.unit_id] = self.FOCUS_TIMING_SPEED_SCALE
            self._note("집중 · 다음 공격의 게이지 속도가 감소합니다.")
        if card.effect_key == "confidence":
            self.pending_confidence_round[hero.unit_id] = self.round
            self._note(f"{hero.name} · 다음 차례에 자신감 발동 예약")

        hero.make_discard(card)
        if not target.alive:
            self._note(f"{target.name} 처치")
            if (
                hero.alive and target_was_alive
                and self._has_relic("clockwork")
                and not self.first_enemy_kill_extra_used
            ):
                self.first_enemy_kill_extra_used = True
                self._queue_extra_action(hero)
        if "PERFECT" in self.attack_hit_qualities and self._has_relic("gale_compass"):
            self.pending_speed_bonus_ids.add(hero.unit_id)
        self.phase = "result"
        self.result_after = "actor"
        self.result_until = time.monotonic() + 0.9

    def _heal_lowest_party_member(
        self, amount: int, source_name: str = "치유의 파동", source: PlayerCharacter | None = None,
    ) -> None:
        if amount <= 0 or not self.living_party:
            return
        if source and "lumiel_healing" in source.bonus_traits:
            amount *= 2
        target = min(self.living_party, key=lambda member: member.hp)
        healed = min(amount, target.max_hp - target.hp)
        if healed > 0:
            target.hp += healed
            self._note(f"{source_name} · {target.name} 체력 {healed} 회복")

    def _defend_against(self, target: Combatant, raw_damage: float, skill: SkillCard, quality: str) -> int:
        if quality == "PERFECT" and skill.effect_key == "swan_veils":
            return self._receive_hit(target, 1, fixed=True)
        if target.unit_id == "B" and (
            quality == "PERFECT"
            or quality == "GOOD" and self.round <= self.ultimate_evasion_until.get("B", 0)
        ):
            return 0
        if quality == "PERFECT" and skill.effect_key == "swan_execute":
            raw_damage *= 0.34
        elif quality != "MISS":
            raw_damage *= 0.5
        return self._receive_hit(target, raw_damage)

    def _resolve_enemy_attack(self, quality: str) -> None:
        source, target, skill = self.incoming_source, self.incoming_target, self.incoming_skill
        if not source or not target or not skill:
            return
        boss = self.final_boss
        key = skill.effect_key
        if key in ("promotion", "swan_versailles") and self.self_destruct_effect is None:
            self.self_destruct_effect = SelfDestructEffectState(
                source.unit_id, target.unit_id, key, time.monotonic(), quality,
            )
            self.self_destruct_sound_played = False
            self.phase = "self_destruct"
            return
        self.defense_effect = None
        neira_evasion = (
            target.unit_id == "B"
            and (quality == "PERFECT" or quality == "GOOD" and self.round <= self.ultimate_evasion_until.get("B", 0))
            and key != "swan_veils"
        )
        if neira_evasion and quality == "PERFECT" and "neira_draw" in target.bonus_traits and self.neira_draw_round != self.round:
            self.neira_draw_round = self.round
            drawn = target.draw(1)
            self._note(f"틈새 포착 · {target.name} 카드 {drawn}장 드로우")
        defense_sound = (
            "avoid" if neira_evasion else
            {"PERFECT": "perfect_guard", "GOOD": "guard", "MISS": "defense_fail"}[quality]
        )
        self.sfx_events.append(defense_sound)
        if quality in ("GOOD", "PERFECT"):
            effect_key = "avoid" if neira_evasion else "guard"
            self.defense_effect = DefenseEffectState(target.unit_id, effect_key, time.monotonic())
        attack = source.attack * self.attack_weak_scale
        if self.attack_hit_index == 0:
            source.statuses.consume("weak")
        raw_damage = attack * skill.power * self.card_damage_scale * (1 + self.attack_internal_bonus)
        if boss:
            raw_damage *= boss.attack_scale(source, self.round)
            if key == "swan_veils" and boss.stage == 2:
                raw_damage *= 1.66
            elif key == "swan_versailles":
                raw_damage = 999
        previous_hp = target.hp
        damage = self._defend_against(target, raw_damage, skill, quality)
        self._note(f"{target.name} · 방어 {quality} · {damage} 피해")
        if quality == "PERFECT" and self._has_relic("focus_crystal"):
            self.next_attack_bonus_pct[target.unit_id] = self.next_attack_bonus_pct.get(target.unit_id, 0.0) + 0.10
            self._note(f"집중의 수정 · {target.name}의 다음 공격 피해량이 증가합니다.")
        if quality == "PERFECT" and damage and self._has_relic("counter_bell") and source.alive:
            reflected = self._receive_hit(source, damage * 0.3, attacker=target)
            self._note(f"반격의 종 · {source.name}에게 {reflected} 피해를 반사했습니다.")
        if damage or (boss and source is boss.boss and skill.power > 0):
            self._record_attack_effect(source, target, quality)
        if damage and quality == "MISS" and skill.status_key and target.alive:
            target.statuses.apply(skill.status_key, skill.status_turns, skill.status_amount)
            self._note(f"{target.name} · {skill.short_effect()} 상태가 적용되었습니다.")
        # A perfect enemy defense is a miss for effects on existing enemy cards.
        attack_quality = "MISS" if neira_evasion else {"MISS": "PERFECT", "GOOD": "GOOD", "PERFECT": "MISS"}[quality]
        self.attack_hit_qualities.append(attack_quality)
        self._apply_card_effect(source, target, skill, attack_quality, min(damage, previous_hp))
        if skill.name.startswith("밑장 빼기 · "):
            self._apply_copied_effect(source, target, skill, attack_quality, min(damage, previous_hp))
        extras = self._apply_splash(source, target, damage, skill)
        if boss:
            boss.hit_effect(self, source, target, skill, quality, min(damage, previous_hp))
            others = [hero for hero in self.living_party if hero is not target]
            if key in ALL_PARTY_ATTACKS and not source.statuses.has("blind"):
                extras.extend((hero, self._defend_against(hero, raw_damage, skill, quality)) for hero in others)
            elif key in SPLASH and damage and not source.statuses.has("blind"):
                count, ratio = SPLASH[key]
                for other in self.rng.sample(others, min(count, len(others))):
                    dealt = self._receive_hit(other, damage * ratio)
                    extras.append((other, dealt))
                    if key in ("swan_atziluth", "swan_thaumiel"):
                        boss.hit_effect(self, source, other, skill, quality, dealt)
        self._show_result(quality, target, damage, extras)
        detonates = key in ("promotion", "swan_versailles")
        if detonates:
            if source.alive:
                source.hp = 0
                source.alive = False
                self._enemy_defeated(source)
            self.self_destructed_ids.add(source.unit_id)
        self.attack_hit_index += 1
        can_continue = target.alive or (key in ALL_PARTY_ATTACKS and bool(self.living_party))
        if (
            self.attack_hit_index < skill.hit_count and source.alive and can_continue
            and not (skill.stop_on_miss and attack_quality == "MISS")
        ):
            if not target.alive:
                self.incoming_target = self.living_party[0]
            self.multi_hit_next_at = time.monotonic() + self.MULTI_HIT_GAP
            self.phase = "multi_hit_pause"
            return
        if key == "neira_focus":
            self.next_attack_timing_speed_scale[source.unit_id] = self.FOCUS_TIMING_SPEED_SCALE
        self.phase = "result"
        self.result_after = "actor"
        self.result_until = time.monotonic() + 0.9
    def _apply_copied_effect(
        self, source: Enemy, target: PlayerCharacter, card: SkillCard, quality: str, hp_damage: int,
    ) -> None:
        key = card.effect_key
        if key == "neira_spin":
            self.next_speed_adjustments[source.unit_id] = {
                "MISS": -self.PLAYER_SPEED_SHIFT, "GOOD": 0, "PERFECT": self.PLAYER_SPEED_SHIFT,
            }[quality]
        if key == "lumiel_guard":
            for ally in self.living_enemies:
                if ally is not source:
                    self._guard(ally, self.LUMIEL_GUARD_REDUCTION)
        if quality == "MISS":
            return
        if key == "karmina_twin_slash" and target.alive:
            target.statuses.apply("bleed", self.BLEED_TURNS, self.BLEED_AMOUNT * (2 if quality == "PERFECT" else 1))
        elif key == "karmina_assault" and quality == "PERFECT" and target.alive:
            target.statuses.apply("stun")
        elif key == "adeline_double_slash" and target.alive:
            if len(self.attack_hit_qualities) == card.hit_count and all(q == "PERFECT" for q in self.attack_hit_qualities):
                target.statuses.apply("vulnerable", amount=self.VULNERABLE_AMOUNT, hits=1)
        elif key == "lumiel_heal" and self.living_enemies:
            ally = min(self.living_enemies, key=lambda unit: unit.hp)
            ally.hp = min(ally.max_hp, ally.hp + round(hp_damage * 0.40))
        elif key == "lumiel_draw":
            source.unavailable_skills.clear()
            source.hand_count = min(source.hand_capacity, source.hand_count + 1)
        elif key == "neira_triple_assault":
            self.attack_internal_bonus += 0.03

    def _apply_splash(
        self,
        source: Combatant,
        primary_target: Combatant,
        primary_damage: int,
        card: SkillCard,
    ) -> list[tuple[Combatant, int]]:
        if source.side == "enemy" and source.statuses.has("blind"):
            return []
        if primary_damage <= 0 or (not card.splash_ratio and card.effect_key != "surprise"):
            return []
        candidates = self.living_party if source.side == "enemy" else self.living_enemies
        candidates = [target for target in candidates if target is not primary_target]
        if card.effect_key == "surprise":
            return [
                (target, self._receive_hit(target, primary_damage * self.rng.choice((0.25, 0.5, 1.0, 1.5)), attacker=source))
                for target in self.rng.sample(candidates, min(2, len(candidates)))
            ]
        if candidates:
            target = self.rng.choice(candidates)
            damage = self._receive_hit(target, primary_damage * card.splash_ratio, attacker=source)
            self._note(f"{source.name} · 피해 분산 {damage} → {target.name}")
            return [(target, damage)]
        return []

    def _record_attack_effect(
        self, source: Combatant, target: Combatant, quality: str
    ) -> None:
        if source.side == "player":
            self.sfx_events.append(f"attack_{source.unit_id}")
        self.attack_effect = AttackEffectState(
            source_id=source.unit_id,
            target_id=target.unit_id,
            source_side=source.side,
            quality=quality,
            started_at=time.monotonic(),
        )

    def _show_result(
        self,
        quality: str,
        target: Combatant,
        damage: int,
        extra_hits: list[tuple[Combatant, int]] | None = None,
        *,
        stun_blocked: bool = False,
    ) -> None:
        self.result_quality = quality
        self.result_target_id = target.unit_id
        self.result_damage = damage
        self.result_stun_blocked = stun_blocked
        self.result_extra_hits = extra_hits or []
        self.result_started_at = time.monotonic()
        self.result_color = {
            "PERFECT": (238, 204, 117),
            "GOOD": (133, 218, 181),
            "MISS": (230, 132, 123),
        }[quality]

    def confirm_boss_victory(self, now: float | None = None) -> None:
        if self.phase == "boss_false_victory":
            self.phase = "boss_revival"
            self.final_boss.started_at = time.monotonic() if now is None else now

    def resume_after_pause(self, duration: float) -> None:
        """Keep combat deadlines in place after an exit confirmation is dismissed."""
        if duration <= 0:
            return
        for name in (
            "timing_start", "enemy_skill_reveal_started_at", "multi_hit_next_at",
            "result_started_at", "result_until", "round_intro_until",
        ):
            started_at = getattr(self, name, 0.0)
            if started_at:
                setattr(self, name, started_at + duration)
        if self.final_boss and self.final_boss.started_at:
            self.final_boss.started_at += duration
        if self.attack_effect:
            self.attack_effect = replace(
                self.attack_effect, started_at=self.attack_effect.started_at + duration,
            )
        if self.defense_effect:
            self.defense_effect = replace(
                self.defense_effect, started_at=self.defense_effect.started_at + duration,
            )
        if self.self_destruct_effect:
            self.self_destruct_effect = replace(
                self.self_destruct_effect,
                started_at=self.self_destruct_effect.started_at + duration,
            )

    def update(self, now: float | None = None) -> None:
        current = time.monotonic() if now is None else now
        effect = self.self_destruct_effect
        if effect and not self.self_destruct_sound_played and current >= effect.blast_at:
            self.sfx_events.append("self_destruct")
            self.self_destruct_sound_played = True
            if effect.quality is not None:
                self._resolve_enemy_attack(effect.quality)
                self.result_started_at = current
                self.phase = "self_destruct"
        if self.phase == "boss_collapse":
            if current - self.final_boss.started_at >= COLLAPSE_DURATION:
                self.phase = "boss_false_victory"
        elif self.phase == "boss_final_death":
            if current >= self.final_boss.started_at + FINAL_DEATH_DURATION:
                self.phase = "boss_final_clear"
                for hero in self.party:
                    hero.clear_battle_effects()
        elif self.phase == "boss_revival":
            if current - self.final_boss.started_at >= REVIVAL_DURATION:
                self.round += 1
                self.enemies = self.final_boss.start_second_stage(self.round)
                self._initialize_enemy_hands()
                self.final_boss.started_at = current
                self.phase = "boss_roar"
        elif self.phase == "boss_roar":
            roar_impact_at = self.final_boss.started_at + ROAR_IMPACT_FRAME / ROAR_FPS
            if not self.boss_roar_sound_played and current >= roar_impact_at - 1e-7:
                self.sfx_events.append("boss_roar")
                self.boss_roar_sound_played = True
            if current - self.final_boss.started_at >= len(ROAR_FRAMES) / ROAR_FPS:
                self._begin_round()
        elif self.phase == "round_intro" and current >= self.round_intro_until:
            self._prepare_actor()
        elif (
            self.phase == "enemy_skill_reveal"
            and current - self.enemy_skill_reveal_started_at >= self.ENEMY_SKILL_REVEAL_DURATION
        ):
            if self.incoming_target is None and self.incoming_source and self.incoming_skill:
                self._apply_support_card(self.incoming_source, self.incoming_skill)
            else:
                self.timing_start = current
                self.phase = "defense_timing"
                target_name = self.incoming_target.name if self.incoming_target else "아군"
                self._note(f"{target_name} 방어 판정 시작")
        elif self.phase == "multi_hit_pause" and current >= self.multi_hit_next_at:
            self.timing_start = current
            if self.incoming_skill:
                self.phase = "defense_timing"
            else:
                self.phase = "hold_wait" if self.selected_card and self.selected_card.hold_to_judge else "attack_timing"
        elif self.phase in ("attack_timing", "defense_timing", "hold_timing") and current - self.timing_start > 4.0 / max(0.5, self.timing_speed):
            self._resolve_timing("MISS")
        elif self.phase == "result" and current >= self.result_until:
            if self.self_destruct_effect:
                self.phase = "self_destruct"
                return
            self._finish_result()
        elif self.phase == "self_destruct" and self.self_destruct_effect and current >= self.self_destruct_effect.ends_at:
            self.self_destruct_effect = None
            self._finish_result()

    def _finish_result(self) -> None:
        self.active = None
        self.selected_card = None
        self.attack_target = None
        self.incoming_source = None
        self.incoming_target = None
        self.incoming_skill = None
        self.order_index += 1
        self._prepare_actor()

    def reset(self) -> None:
        self.__init__(
            self.character_ids,
            self.encounter_id,
            self.deck_templates,
            self.relic_ids,
            deepcopy(self.retry_roster),
        )

    def retry(self) -> Battle:
        """Start the same encounter with a fresh copy of its starting party."""
        return Battle(
            encounter_id=self.encounter_id,
            decks=self.deck_templates,
            relic_ids=self.relic_ids,
            roster=deepcopy(self.retry_roster),
        )

