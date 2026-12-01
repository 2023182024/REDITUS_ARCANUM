"""The final swan encounter, its cards, and the two-phase battle rules."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from cards import SkillCard
from status_effects import StatusCollection
from units import Combatant, Enemy

if TYPE_CHECKING:
    from battle import Battle

ENCOUNTER_ID = "floor3_final_boss"
BOSS_ID = "final_swan"
SERPENT_ID = "final_serpent"
BLADE_ID = "final_blade"
BASILEUS_ID = "basileus"
HAND_LIMIT = 5
COLLAPSE_DURATION = 0.72
FINAL_DEATH_ABSORB_DURATION = 2.25
FINAL_DEATH_DURATION = 3.65
REVIVAL_DURATION = 1.35
ROAR_FRAMES = (*range(16), *range(10, 16), *range(10, 24))
ROAR_FPS = 12
ROAR_IMPACT_FRAME = 10

# Provisional values where the design document leaves the amount unspecified.
ASIYAH_REDUCTION = 0.25
SUPPORT_ATTACK_BONUS = 0.20
GAGIEL_SPEED = 1.15
FEAR_WINDOW_SCALE = 0.80
WEAKNESS = 0.20
BASILEUS_FUSE = 4


def _card(
    name: str, description: str, key: str, power: float = 1.0, speed: float = 1.15,
    *, hits: int = 1,
) -> SkillCard:
    return SkillCard(
        name, description, power, speed, hit_count=hits,
        effect_key=key, rewardable=False,
    )


PHASE_ONE = (
    _card("path 11 : 감시", "대상이 다음 행동에 공격하면 손패 1장 손실", "swan_watch", 0.65),
    _card("path 13 : 통제", "PERFECT 방어 실패 시 다음 턴에 기절", "swan_control", 0.75),
    _card("path 15 : 보안", "다음 턴 종료까지 본체의 받는 피해 20% 감소", "swan_security", 0),
    _card("path 17 : 결속", "2연격 · 가한 HP 피해만큼 생존한 서브 유닛 회복", "swan_bond", 0.70, hits=2),
    _card("path 19 : 비의", "강한 단일 공격", "swan_mystery", 1.90, 0.98),
)
PHASE_TWO = (
    _card("사타리엘의 은닉", "다른 적이 생존하면 2턴간 본체를 지정할 수 없음", "swan_hide", 0.65),
    _card("타기리온의 비통", "2연격 · HP 피해 시 쇠약", "swan_grief", 0.65, 1.22, hits=2),
    _card("사마엘의 기만", "4연격 · PERFECT 방어 실패 시 출혈", "swan_deceit", 0.38, 1.18, hits=4),
    _card("가말리엘의 유혹", "3연격 · 방어 실패 시 5턴간 강박", "swan_temptation", 0.52, 1.20, hits=3),
    _card("네헤모트의 공포", "3턴간 대상의 타이밍 판정 범위 감소", "swan_fear", 0.65),
    _card("코론존", "강한 단일 공격", "swan_choronzon", 2.20, 1.00),
    _card("처형", "처치 시 턴당 한 번 연속 사용 · PERFECT 방어 시 피해 66% 감소", "swan_execute", 3.30, 0.90),
)
COMMON = (
    _card("아인", "단일 공격", "swan_ain", 1.10),
    _card("아인 소프", "2연격", "swan_ain_soph", 1.00, hits=2),
    _card("아인 소프 오르", "3연격", "swan_ain_soph_aur", 0.77, hits=3),
    _card("음존재의 세 베일", "모든 아군 7연격 · 2페이즈 피해 +66% · PERFECT 시 각 1 피해", "swan_veils", 0.66, 1.10, hits=7),
)
SERPENT = (
    (
        _card("브리아", "HP 피해 시 자신을 대상으로 2턴간 맹목", "swan_briah", 0.85),
        _card("앗시야", "다음 턴 종료까지 본체의 받는 피해 25% 감소", "swan_asiyah", 0),
    ),
    (
        _card("감키코트", "다른 무작위 아군 1명에게 피해 100% · 2턴간 맹목", "swan_gamchicoth", 0.80),
        _card("골라캅", "다음 턴 종료까지 본체가 받은 피해 30% 반사", "swan_golachab", 0),
    ),
)
BLADE = (
    (
        _card("아칠루트", "다른 무작위 아군 1명에게 피해 80% · 쇠약", "swan_atziluth", 0.90),
        _card("예치라", "다음 턴 종료까지 본체의 가하는 피해 20% 증가", "swan_yetzirah", 0),
    ),
    (
        _card("타미엘", "다른 무작위 아군 2명에게 피해 90% · 쇠약", "swan_thaumiel", 0.85),
        _card("가기엘", "다음 턴 종료까지 본체 피해 20%, 판정 게이지 속도 15% 증가", "swan_ghagiel", 0),
    ),
)
REGALIA = _card("레갈리아", "이번 턴 모든 유닛이 받는 피해 50% 감소", "swan_regalia", 0)
VERSAILLES = _card("베르사유", "모든 아군에게 기본 999 피해를 주고 자폭", "swan_versailles", 0, 0.82)
ALL_PARTY_ATTACKS = {"swan_veils", "swan_versailles"}
SUPPORT_EFFECTS = {
    "swan_security": ("보안", 1),
    "swan_asiyah": ("앗시야", 1),
    "swan_golachab": ("골라캅", 1),
    "swan_yetzirah": ("예치라", 1),
    "swan_ghagiel": ("가기엘", 1),
    "swan_regalia": ("레갈리아", 0),
}
SUPPORT_EFFECT_DETAILS = {
    "swan_security": "본체가 받는 피해 20% 감소",
    "swan_asiyah": f"본체가 받는 피해 {ASIYAH_REDUCTION:.0%} 감소",
    "swan_golachab": "본체가 받은 피해의 30%를 공격자에게 반사",
    "swan_yetzirah": f"본체가 가하는 피해 {SUPPORT_ATTACK_BONUS:.0%} 증가",
    "swan_ghagiel": (
        f"본체가 가하는 피해 {SUPPORT_ATTACK_BONUS:.0%} 증가, "
        f"판정 게이지 속도 {(GAGIEL_SPEED - 1):.0%} 증가"
    ),
    "swan_regalia": "모든 유닛이 받는 피해 50% 감소",
}
SPLASH = {"swan_gamchicoth": (1, 1.0), "swan_atziluth": (1, 0.8), "swan_thaumiel": (2, 0.9)}


def _enemy(
    unit_id: str, sprite: str, name: str, hp: int, attack: int, speed: int,
    accent: tuple[int, int, int], cards: tuple[SkillCard, ...], actions: int = 1,
) -> Enemy:
    return Enemy(
        unit_id, name, "enemy", hp, hp, attack, speed, accent,
        statuses=StatusCollection(stun_immune=unit_id == BOSS_ID),
        skills=[replace(card, source_enemy_id=sprite) for card in cards],
        archetype=sprite, actions_per_round=actions,
    )


class FinalBoss:
    def __init__(self) -> None:
        self.stage = 1
        self.first_round = 1
        self.started_at = 0.0
        self.common_index = 0
        self.last_common_round = 0
        self.execution_round = 0
        self.basileus_spawn_round = 0
        self.revive_at: dict[str, int] = {}
        self.timed: dict[str, int] = {}
        self.boss_hand: list[SkillCard] = []
        self.boss_deck: list[SkillCard] = []
        self.enemies = self._make_enemies()
        self.phase_one_supports: list[Enemy] = []

    @property
    def boss(self) -> Enemy:
        return self.enemies[0]

    @property
    def title(self) -> str:
        if self.stage == 1:
            return "천구 관조 및 분석 시스템 : 세피로트"
        return "클리포트 : 반전된 운명의 반전체"

    def _make_enemies(self) -> list[Enemy]:
        dark = self.stage == 2
        enemies = [
            _enemy(
                BOSS_ID, "qliphoth" if dark else "sephirot", "클리포트 : 반전된 운명의 반전체" if dark else "천구 관조 및 분석 시스템 : 세피로트",
                1600 if dark else 1000, 27 if dark else 32, 222 if dark else 118,
                (169, 135, 213), PHASE_TWO if dark else PHASE_ONE, 3 if dark else 2,
            ),
            _enemy(
                SERPENT_ID, "left_serpent_dark" if dark else "left_serpent", "간언의 서펜트",
                180 if dark else 165, 22 if dark else 20, 113 if dark else 108, (157, 102, 214),
                SERPENT[self.stage - 1],
            ),
            _enemy(
                BLADE_ID, "right_blade_dark" if dark else "right_blade", "화광의 검기",
                155 if dark else 140, 25 if dark else 23, 125 if dark else 121, (237, 117, 84),
                BLADE[self.stage - 1],
            ),
        ]
        if dark:
            enemies.append(_enemy(BASILEUS_ID, BASILEUS_ID, "바실리우스", 160, 1, 100, (205, 172, 103), (REGALIA, VERSAILLES)))
        return enemies

    def start_second_stage(self, next_round: int) -> list[Enemy]:
        self.phase_one_supports = self.enemies[1:].copy()
        self.stage = 2
        self.first_round = next_round
        self.basileus_spawn_round = next_round
        self.enemies = self._make_enemies()
        self.revive_at.clear()
        self.timed.clear()
        self.boss_hand.clear()
        self.boss_deck.clear()
        return self.enemies

    def start_round(self, battle: Battle) -> None:
        for hero in battle.living_party:
            if hero.statuses.consume("swan_control"):
                hero.statuses.apply("stun")
        for ally in self.enemies[1:]:
            if not ally.alive and battle.round >= self.revive_at.get(ally.unit_id, float("inf")):
                self.revive_at.pop(ally.unit_id)
                ally.alive = True
                ally.hp = ally.max_hp
                ally.statuses = StatusCollection()
                ally.unavailable_skills.clear()
                if ally.unit_id == BASILEUS_ID:
                    self.basileus_spawn_round = battle.round
                battle._note(f"{ally.name} · 부활")
        while len(self.boss_hand) < HAND_LIMIT:
            if not self.boss_deck:
                self.boss_deck = self.boss.skills.copy()
                battle.rng.shuffle(self.boss_deck)
            self.boss_hand.append(self.boss_deck.pop())

    def enemy_defeated(self, enemy: Combatant, round_number: int) -> None:
        if enemy is not self.boss:
            self.revive_at[enemy.unit_id] = round_number + (6 if self.stage == 2 else 7)

    def fuse(self, round_number: int) -> int:
        return max(0, self.basileus_spawn_round + BASILEUS_FUSE - round_number)

    def detonation_due(self, unit: Combatant, round_number: int) -> bool:
        return unit.unit_id == BASILEUS_ID and self.fuse(round_number) == 0

    def choose(self, battle: Battle, enemy: Enemy, forced: SkillCard | None) -> SkillCard | None:
        if forced is not None:
            return forced
        if self.detonation_due(enemy, battle.round):
            return enemy.skills[1]
        if enemy.unit_id == BASILEUS_ID:
            available = 0 not in enemy.unavailable_skills
            enemy.unavailable_skills.clear()
            return enemy.skills[0] if available else None
        if enemy is not self.boss:
            return enemy.choose_skill(battle.rng)
        entry = battle.order[battle.order_index]
        if (
            not entry.extra_action and entry.action_number == entry.actions_this_round
            and (battle.round - self.first_round) % 5 == 0 and self.last_common_round != battle.round
        ):
            card = COMMON[self.common_index]
            self.common_index = (self.common_index + 1) % len(COMMON)
            self.last_common_round = battle.round
            return replace(card, source_enemy_id=enemy.sprite_id)
        return self.boss_hand.pop(0)

    def active(self, key: str, round_number: int) -> bool:
        return self.timed.get(key, 0) >= round_number

    def active_support_effects(self, round_number: int) -> list[tuple[str, str, int]]:
        return [
            (label, SUPPORT_EFFECT_DETAILS[key], self.timed[key] - round_number + 1)
            for key, (label, _) in SUPPORT_EFFECTS.items()
            if self.active(key, round_number)
        ]

    def support(self, card: SkillCard, round_number: int) -> None:
        self.timed[card.effect_key] = round_number + SUPPORT_EFFECTS[card.effect_key][1]

    def damage_scale(self, target: Combatant, round_number: int) -> float:
        scale = 0.5 if self.active("swan_regalia", round_number) else 1.0
        if target is self.boss:
            allies = [enemy for enemy in self.enemies[1:] if enemy.alive]
            scale *= 1 - 0.1 * len(allies)
            if any(enemy.unit_id == BASILEUS_ID for enemy in allies):
                scale *= 0.0001
            if self.active("swan_security", round_number):
                scale *= 0.8
            if self.active("swan_asiyah", round_number):
                scale *= 1 - ASIYAH_REDUCTION
        return scale

    def attack_scale(self, source: Combatant, round_number: int) -> float:
        if source is not self.boss:
            return 1.0
        return 1 + SUPPORT_ATTACK_BONUS * sum(
            self.active(key, round_number) for key in ("swan_yetzirah", "swan_ghagiel")
        )

    def hit_effect(
        self, battle: Battle, source: Enemy, target: Combatant, card: SkillCard, quality: str, hp_damage: int,
    ) -> None:
        key = card.effect_key
        if key == "swan_bond" and hp_damage:
            for ally in self.enemies[1:]:
                if ally.alive:
                    ally.hp = min(ally.max_hp, ally.hp + hp_damage)
        if not target.alive:
            if key == "swan_execute" and source.alive and self.execution_round != battle.round:
                self.execution_round = battle.round
                battle._give_card_action(source, card)
            return
        if key == "swan_watch":
            target.statuses.apply("swan_watch")
        elif key == "swan_control" and quality != "PERFECT":
            target.statuses.apply("swan_control")
        elif key == "swan_hide" and len(battle.living_enemies) > 1:
            target.statuses.apply("swan_hide", 2, target_id=source.unit_id)
        elif key in ("swan_grief", "swan_atziluth", "swan_thaumiel") and hp_damage:
            target.statuses.apply("weak", amount=WEAKNESS)
        elif key == "swan_deceit" and quality != "PERFECT":
            target.statuses.apply("bleed", battle.BLEED_TURNS, battle.BLEED_AMOUNT)
        elif key == "swan_temptation" and quality == "MISS":
            target.statuses.apply("rest_lock", 5)
        elif key == "swan_fear":
            target.statuses.apply("swan_fear", 3, FEAR_WINDOW_SCALE)
        elif (key == "swan_briah" and hp_damage) or key == "swan_gamchicoth":
            target.statuses.apply("blind", 2, target_id=source.unit_id)

