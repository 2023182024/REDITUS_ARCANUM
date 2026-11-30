"""Permanent level-up traits and their tuning values."""

from dataclasses import dataclass


TRAIT_LEVELS = (3, 5, 7)
NEIRA_TARGET_WEIGHT = 1.5
LUMIEL_TARGET_WEIGHT = 0.7
NEIRA_NEXT_ROUND_ATTACK_BONUS = 0.10


@dataclass(frozen=True)
class Trait:
    key: str
    name: str
    description: str


TRAITS_BY_CHARACTER = {
    "A": (
        Trait("adeline_armor", "불굴의 갑주", "받는 피해량 10% 감소"),
        Trait("adeline_perfect", "영웅의 여정", "PERFECT 적중 시 피해량 +10"),
        Trait("adeline_aura", "기사의 고무", "생존 중 다른 아군의 공격력 5% 증가"),
    ),
    "B": (
        Trait("neira_aggro", "도발하는 잔영", "적에게 공격받을 확률 증가"),
        Trait("neira_unhit", "무흠의 반격", "한 턴 동안 피격되지 않으면 다음 턴 공격력 10% 증가"),
        Trait("neira_draw", "틈새 포착", "PERFECT 회피 시 카드 1장 드로우 (턴당 1회)"),
    ),
    "C": (
        Trait("lumiel_hidden", "고요한 성역", "적에게 공격받을 확률 감소"),
        Trait("lumiel_healing", "치유의 증폭", "자신의 카드로 주는 아군 회복량 2배"),
        Trait("lumiel_hand_heal", "아르카나의 축복", "차례 시작 시 손패 수만큼 모든 아군 회복"),
    ),
    "D": (
        Trait("karmina_start_stack", "예열된 칼날", "전투 시작 시 PERFECT 중첩 +1"),
        Trait("karmina_keep_stack", "끊기지 않는 흐름", "GOOD 판정에도 PERFECT 중첩 유지"),
        Trait("karmina_third_stack", "돌고 도는 검무", "처음 3중첩 도달 시 카드 1장과 추가 행동"),
    ),
}


def available_traits(character_id: str, chosen: set[str]) -> tuple[Trait, ...]:
    return tuple(trait for trait in TRAITS_BY_CHARACTER[character_id] if trait.key not in chosen)
