"""Skill cards and the four characters' five-card starter decks."""

from __future__ import annotations

from dataclasses import dataclass, replace
from collections.abc import Callable


PLAYER_CARD_DAMAGE_SCALE = 0.5
MAX_DECK_SIZE = 9
ULTIMATE_REWARD_CHANCE = 0.01


@dataclass
class SkillCard:
    name: str
    description: str
    power: float = 1.0
    timing_speed: float = 1.0
    perfect_window: float = 0.055
    good_window: float = 0.17
    status_key: str | None = None
    status_amount: float = 0
    status_turns: int = 1
    hit_count: int = 1
    stop_on_miss: bool = False
    hold_to_judge: bool = False
    effect_key: str | None = None
    splash_ratio: float = 0.0
    source_enemy_id: str | None = None
    rewardable: bool = True
    ultimate_owner_id: str | None = None
    player_description: str | None = None

    def short_effect(self) -> str:
        if self.ultimate_owner_id:
            return "궁극 · 즉시 발동"
        if self.splash_ratio:
            return f"분산 {int(self.splash_ratio * 100)}%"
        if self.status_key:
            return {
                "bleed": "출혈",
                "weak": "쇠약",
                "slow": "둔화",
                "stun": "기절",
                "vulnerable": "취약",
                "rest_lock": "강박",
            }[self.status_key]
        if self.effect_key:
            return {
                "adeline_double_slash": "연격",
                "neira_spin": "속도",
                "neira_focus": "홀드",
                "neira_triple_assault": "연격",
                "lumiel_heal": "회복",
                "lumiel_guard": "보호",
                "lumiel_draw": "드로우",
                "karmina_twin_slash": "출혈",
                "karmina_assault": "기절",
                "karmina_karma": "중첩 강화",
                "duel": "맹목",
                "guard_self": "보호",
                "storm": "추가 행동",
                "offbeat": "추가 행동",
                "surprise": "광역",
                "shell_game": "손실",
                "lose_cards": "광역 손실",
                "borrow_card": "복제",
                "time_pressure": "강박",
                "time_stop": "시간 정지",
                "taunt": "맹목",
                "immunity": "피해 면역",
                "first_aid": "회복",
                "confidence": "자신감",
            }.get(self.effect_key, "공격")
        return "공격"


def starter_deck(character_id: str) -> list[SkillCard]:
    """Each 5-card deck shares one basic strike and four thematic skills."""
    # card_balance.md damage coefficients are doubled so the global scale
    # below restores the intended in-combat multipliers exactly once.
    basic = SkillCard("공격", "기본 공격", power=1.0)
    decks = {
        "A": [
            SkillCard("정밀 타격", "느린 속도\n약간 좁은 판정", 1.4, 0.8, 0.045, 0.15),
            SkillCard(
                "연속 베기", "2회 판정\n모두 PERFECT면 취약 부여", 0.76, 1.1, 0.045, 0.15,
                hit_count=2, effect_key="adeline_double_slash",
            ),
            SkillCard(
                "제압", "GOOD 이상이면 적 둔화", 0.9, 1.1, 0.055, 0.17,
                status_key="slow", status_amount=18, status_turns=2,
            ),
            SkillCard("빈틈 찌르기", "홀드형 공격", 1.7, 1.2, 0.035, 0.12, hold_to_judge=True),
        ],
        "B": [
            SkillCard("급소 찌르기", "높은 피해\n좁은 판정", 1.5, 1.1, 0.035, 0.12),
            SkillCard("회전 베기", "PERFECT면 속도 증가", 1.6, 1.2, 0.055, 0.17, effect_key="neira_spin"),
            SkillCard("집중", "다음 공격 게이지 감속", 1.2, 1.0, 0.045, 0.15, hold_to_judge=True, effect_key="neira_focus"),
            SkillCard(
                "삼연 암습", "연속 피해 증가", 0.6, 1.2, 0.035, 0.12,
                hit_count=3, stop_on_miss=True, effect_key="neira_triple_assault",
            ),
        ],
        "C": [
            SkillCard("광휘", "약간 빠른 일반 공격", 1.3, 1.1, 0.055, 0.17),
            SkillCard("치유의 파동", "가한 피해의 40%만큼 최저 체력 아군 회복", 0.5, 0.9, 0.045, 0.15, effect_key="lumiel_heal"),
            SkillCard("수호의 타종", "이번 턴 동안 자신 외 아군 피해 감소", 0.6, 1.0, 0.075, 0.21, effect_key="lumiel_guard"),
            SkillCard("순환의 노래", "GOOD 이상이면 카드 1장 드로우", 0.84, 0.8, 0.055, 0.17, effect_key="lumiel_draw"),
        ],
        "D": [
            SkillCard("흐름 베기", "빠르고 넓은 판정", 0.8, 1.1, 0.075, 0.21),
            SkillCard(
                "쌍섬", "GOOD 이상 적중마다 출혈", 0.7, 1.2, 0.055, 0.17,
                hit_count=2, effect_key="karmina_twin_slash",
            ),
            SkillCard("강습", "PERFECT면 기절", 1.32, 1.2, 0.035, 0.12, hold_to_judge=True, effect_key="karmina_assault"),
            SkillCard("카르마", "이번 공격의 PERFECT 중첩 효과 1.5배", 1.0, 1.1, 0.055, 0.17, effect_key="karmina_karma"),
        ],
    }
    player_cards = [basic, *decks[character_id]]
    for card in player_cards:
        card.power *= PLAYER_CARD_DAMAGE_SCALE
    return player_cards


def player_reward_card(enemy_skill: SkillCard) -> SkillCard:
    """Scale stolen enemy skills once; shared cards already use player ratios."""
    scale = PLAYER_CARD_DAMAGE_SCALE if enemy_skill.source_enemy_id else 1.0
    return replace(
        enemy_skill,
        description=enemy_skill.player_description or enemy_skill.description,
        power=enemy_skill.power * scale,
    )


COMMON_CARD_IDS = ("dobal", "guard", "yell", "heal", "halsuida", "attack")


def common_card(card_id: str) -> SkillCard:
    """Return a fresh, ready-to-use shared card at its displayed damage ratio."""
    if card_id == "attack":
        return replace(starter_deck("A")[0])
    templates = {
        "dobal": SkillCard("도발", "GOOD 적중 시 자신에게 맹목 1턴 · PERFECT 시 2턴", 0.3, effect_key="taunt"),
        "guard": SkillCard("호신술", "다음 피해 1회 면역", 0.4, effect_key="immunity"),
        "yell": SkillCard("함성", "무작위 다른 적 1명에게 피해량의 30% 추가 피해", 0.3, splash_ratio=0.3),
        "heal": SkillCard("응급 처치", "피해량의 50%만큼 체력이 가장 낮은 아군 회복", 0.1, effect_key="first_aid"),
        "halsuida": SkillCard("자신감", "다음 차례에 자신에게 취약 25% · 가하는 피해 30% 증가", 0.6, effect_key="confidence"),
    }
    return templates[card_id]


ULTIMATE_CARD_DATA = {
    "A": ("용사의 검", "다음 턴까지 모든 판정이 PERFECT", "ultimate_perfect"),
    "B": ("암살자의 발걸음", "다음 턴까지 방어 GOOD도 회피", "ultimate_evasion"),
    "C": ("성녀의 기도", "쓰러진 아군 1명을 체력 50%로 부활", "ultimate_revival"),
    "D": ("몰아칠 준비", "다음 공격 시작 시 PERFECT 중첩 5회 획득", "ultimate_onslaught"),
}


def ultimate_card(character_id: str) -> SkillCard:
    name, description, effect_key = ULTIMATE_CARD_DATA[character_id]
    return SkillCard(name, description, power=0, effect_key=effect_key, ultimate_owner_id=character_id)


def normal_card_count(deck: list[SkillCard]) -> int:
    return sum(card.ultimate_owner_id is None for card in deck)


def available_ultimate_cards(
    party_ids: list[str], decks: dict[str, list[SkillCard]],
) -> list[SkillCard]:
    """Only current party members without their one ultimate remain eligible."""
    return [
        ultimate_card(character_id)
        for character_id in party_ids
        if character_id in ULTIMATE_CARD_DATA
        and not any(card.ultimate_owner_id for card in decks.get(character_id, []))
    ]


def should_offer_ultimate(
    *, starred: bool, floor_number: int, available_count: int,
    random_value: Callable[[], float],
) -> bool:
    if available_count == 0:
        return False
    if starred:
        return floor_number == 3
    return random_value() < ULTIMATE_REWARD_CHANCE


FLOOR_THREE_SKILLS = {
    "spade": (
        SkillCard("결투 신청", "체력 피해 시 3턴간 자신에게 맹목", 0.70, 1.20, effect_key="duel"),
        SkillCard("퍼플리히트", "3회 판정", 0.68, 1.05, hit_count=3),
    ),
    "diamond": (
        SkillCard("마부위침", "턴 수당 피해 +1%, 최대 50%", 0.95, 1.10, effect_key="turn_power"),
        SkillCard("무물불성", "사용할 때마다 피해 +10%", 0.90, 1.05, effect_key="repeated_power"),
    ),
    "heart": (
        SkillCard("가호", "이번 턴 자신의 받는 피해 30% 감소", 0.0, 1.50, effect_key="guard_self"),
    ),
    "clover": (
        SkillCard("내려치기", "생존 아군 1명당 10% 확률로 2배 피해", 0.90, 0.90, effect_key="clover_strike"),
        SkillCard("생명 수확", "입힌 체력 피해의 절반만큼 회복", 0.80, 1.15, effect_key="life_harvest"),
    ),
    "pawn": (
        SkillCard("앙파상", "2회 판정", 0.50, 1.10, hit_count=2),
        SkillCard("스톰", "방어 PERFECT 실패 시 동료 추가 행동", 0.55, 1.15, effect_key="storm"),
    ),
    "twin_guard": (
        SkillCard("방어태세", "이번 턴 자신의 받는 피해 30% 감소", 0.60, 1.34, effect_key="guard_self"),
        SkillCard("밀치기", "GOOD 이상 시 기절", 1.1, 1.05, effect_key="shove"),
        SkillCard("동료의 복수", "혼자 남으면 피해 +50%, 2회 판정", 0.9, 1.05, hit_count=2, effect_key="revenge"),
    ),
    "barrel_jester": (
        SkillCard("엇박", "공격 MISS 시 추가 행동", 0.65, 1.20, effect_key="offbeat"),
        SkillCard("서프라이즈!", "매 타격, 다른 적 최대 2명에 25~150% 피해", 0.32, 0.95, hit_count=3, effect_key="surprise"),
        SkillCard("야바위", "대상의 카드 1~3장 손실", 0.35, 1.05, effect_key="shell_game"),
        SkillCard("밑장 빼기", "대상의 무작위 카드를 복제해 사용", 0.0, effect_key="borrow_card", rewardable=False),
    ),
    "oracle_clock": (
        SkillCard("시간 강박", "체력 피해 시 강박 3턴", 0.65, 1.10, effect_key="time_pressure"),
        SkillCard("흘러버린 것", "모든 적의 카드 1장 손실", 0.35, 1.00, effect_key="lose_cards"),
        SkillCard("다가오는 필연", "5번째 사용마다 기본 피해 5.5배", 0.60, 1.15, effect_key="inevitable"),
        SkillCard("시간 정지", "체력 피해 시 다음 턴 속도 1", 0.50, 1.05, effect_key="time_stop"),
    ),
}


def _enemy_card_text(card: SkillCard, enemy_id: str) -> SkillCard:
    """Keep defense wording on enemy cards and attack wording on stolen cards."""
    enemy_text = card.description
    player_text = enemy_text
    if card.status_key:
        prefix = enemy_text.split(" · ", 1)[0] if " · " in enemy_text else ""
        effect = card.short_effect()
        if card.status_turns > 1:
            effect += f" {card.status_turns}턴"
        enemy_text = f"방어 MISS로 체력 피해 시 {effect}"
        player_text = f"GOOD 이상 적중 시 {effect}"
        if prefix:
            enemy_text = f"{prefix} · {enemy_text}"
            player_text = f"{prefix} · {player_text}"
    elif card.effect_key == "duel":
        enemy_text = player_text = "체력 피해 시 대상에게 맹목 3턴"
    elif card.effect_key == "storm":
        enemy_text = "방어 PERFECT 이외 판정 시 동료 추가 행동"
        player_text = "GOOD 이상 적중 시 동료 추가 행동"
    elif card.effect_key == "offbeat":
        enemy_text = "방어 PERFECT 시 자신 추가 행동"
        player_text = "공격 MISS 시 자신 추가 행동"
    elif card.effect_key == "shove":
        enemy_text = "방어 MISS 또는 GOOD 시 기절"
        player_text = "GOOD 이상 적중 시 기절"
    elif card.effect_key == "surprise":
        enemy_text = player_text.replace("다른 적", "다른 아군")
    elif card.effect_key == "lose_cards":
        enemy_text = "모든 아군의 카드 1장 손실"
        player_text = "모든 적의 카드 1장 손실"
    elif card.splash_ratio:
        player_text = enemy_text.replace("다른 아군에게", "다른 적 1명에게")
    return replace(
        card, description=enemy_text, player_description=player_text,
        source_enemy_id=enemy_id,
    )


def enemy_skills(enemy_id: str) -> list[SkillCard]:
    if enemy_id in FLOOR_THREE_SKILLS:
        return [_enemy_card_text(card, enemy_id) for card in FLOOR_THREE_SKILLS[enemy_id]]
    floor_two_skills = {
        "frost_sentinel": [
            SkillCard("서리 인장", "방어 실패 시 둔화", 0.88, 1.38, status_key="slow", status_amount=18, status_turns=2),
            SkillCard("빙결 돌진", "느리고 강한 공격", 1.2, 0.88),
        ],
        "ember_stalker": [
            SkillCard("잔불 물기", "방어 실패 시 출혈", 0.86, 1.48, status_key="bleed", status_amount=8, status_turns=2),
            SkillCard("화염 급습", "빠른 공격", 1.14, 1.16),
        ],
        "rune_duelist": [
            SkillCard("룬 파쇄", "방어 실패 시 쇠약", 0.9, 1.32, status_key="weak", status_amount=0.18),
            SkillCard("세 겹 칼날", "무거운 공격", 1.2, 0.98),
        ],
        "mist_archer": [
            SkillCard("흐린 표식", "방어 실패 시 취약", 0.84, 1.42, status_key="vulnerable", status_amount=0.18),
            SkillCard("안개 화살", "빠르고 강한 공격", 1.18, 1.08),
        ],
        "iron_watcher": [
            SkillCard("구속의 망치", "방어 실패 시 강박", 0.9, 1.22, status_key="rest_lock", status_turns=2),
            SkillCard("강철 낙하", "느리고 강한 공격", 1.24, 0.9),
        ],
        "storm_hound": [
            SkillCard("폭풍 돌진", "빠르고 강한 공격", 1.2, 1.28),
            SkillCard("질풍 발톱", "방어 실패 시 둔화", 0.88, 1.62, status_key="slow", status_amount=16, status_turns=2),
        ],
        "thorn_custodian": [
            SkillCard("가시 감옥", "방어 실패 시 강박", 0.92, 1.28, status_key="rest_lock", status_turns=2),
            SkillCard("찔레 파열", "방어 실패 시 출혈", 1.18, 0.94, status_key="bleed", status_amount=10, status_turns=2),
            SkillCard("뿌리 내리치기", "느리고 강한 공격", 1.34, 0.8),
        ],
        "rune_reaper": [
            SkillCard("기록 절단", "방어 실패 시 쇠약", 0.96, 1.48, status_key="weak", status_amount=0.2),
            SkillCard("룬 붕괴", "느리고 강한 공격 · 절반 피해를 다른 아군에게", 1.34, 0.84, splash_ratio=0.5),
            SkillCard("문장 흡수", "방어 실패 시 취약", 0.9, 1.3, status_key="vulnerable", status_amount=0.2),
        ],
        "frost_champion": [
            SkillCard("빙결 검무", "방어 실패 시 둔화", 1.0, 1.26, status_key="slow", status_amount=20, status_turns=2),
            SkillCard("서리 파열", "방어 실패 시 기절", 1.24, 0.9, status_key="stun"),
            SkillCard("빙하 단죄", "느리고 강한 공격 · 절반 피해를 다른 아군에게", 1.42, 0.78, splash_ratio=0.5),
        ],
        "veil_archivist": [
            SkillCard("기억 봉인", "방어 실패 시 강박", 0.94, 1.5, status_key="rest_lock", status_turns=2),
            SkillCard("균열 기록", "방어 실패 시 취약", 1.08, 1.22, status_key="vulnerable", status_amount=0.22),
            SkillCard("회랑 종언", "느리고 강한 공격 · 절반 피해를 다른 아군에게", 1.48, 0.82, splash_ratio=0.5),
        ],
    }
    if enemy_id in floor_two_skills:
        skills = floor_two_skills[enemy_id]
    elif enemy_id == "glass_warden":
        skills = [
            SkillCard(
                "유리 가시 폭우",
                "방어 실패 시 출혈",
                0.9,
                1.2,
                status_key="bleed",
                status_amount=6,
                status_turns=2,
            ),
            SkillCard(
                "거울 분쇄",
                "느리고 강한 공격 · 방어 실패 시 취약",
                1.12,
                0.95,
                status_key="vulnerable",
                status_amount=0.18,
            ),
            SkillCard(
                "결정 속박",
                "빠른 공격 · 방어 실패 시 강박",
                0.82,
                1.35,
                status_key="rest_lock",
                status_turns=2,
            ),
        ]
    elif enemy_id == "floor1_guardian":
        skills = [
            SkillCard("회랑 강타", "무거운 보스 공격", 1.28, 0.82),
            SkillCard("봉인 파동", "적중 시 쇠약", 1.0, 1.35, status_key="weak", status_amount=0.2),
        ]
    elif enemy_id == "glass_wraith":
        skills = [
            SkillCard("유리 파편", "적중 시 쇠약", 1.0, 1.35, status_key="weak", status_amount=0.18),
            SkillCard("균열탄", "느리고 무거운 공격", 1.15, 0.88),
        ]
    else:
        skills = [
            SkillCard("압박 포효", "PERFECT 적중 시 강박", 1.0, 1.6, status_key="rest_lock", status_amount=0, status_turns=2),
            SkillCard("그림자 습격", "빠른 공격", 0.9, 2.0),
        ]
    return [_enemy_card_text(card, enemy_id) for card in skills]
