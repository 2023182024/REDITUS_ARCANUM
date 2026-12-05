"""Guided battle that introduces timing, order, resting, and character traits."""

from __future__ import annotations

import time

from battle import Battle
from cards import SkillCard, starter_deck
from status_effects import StatusCollection
from units import Combatant, Enemy, PlayerCharacter, create_party


LESSON_PAGES = {
    1: (
        "어서 오세요! 아델린과 함께 전투의 가장 기본인 카드 공격부터 연습해 볼게요.",
        "손패에서 공격 카드를 고르고 강철 감시자를 선택하면 타이밍 게이지가 나타납니다.",
        "표시가 GOOD 이상 구간(청록색·금빛)에 들어오면 스페이스바를 눌러 주세요.",
        "첫 턴에는 GOOD 이상을 맞히면 넘어가므로, MISS가 나오면 부담 없이 다시 시도해 보세요.",
    ),
    2: (
        "좋아요! 이번에는 더 좁은 금빛 PERFECT 구간을 노려 공격해 보세요.",
        "공격 뒤에는 감시자가 반격하니, 적 카드가 공개된 후 나타나는 방어 게이지도 스페이스바로 판정해 주세요.",
        "방어는 GOOD 이상이면 성공하고, 실패해도 다시 연습할 수 있습니다.",
    ),
    3: (
        "루미엘이 합류했어요! 이제 화면 위의 행동 순서에서 누가 먼저 움직이는지 살펴볼 차례예요.",
        "유닛의 속도와 주사위 값으로 순서가 정해지며, 지금은 아델린 → 감시자 → 루미엘 순서예요.",
        "설명을 닫으면 행동 순서 표가 잠시 금빛으로 강조돼요. 순서를 확인하면 전투가 자동으로 이어집니다.",
    ),
    4: (
        "이번에는 휴식을 해볼게요! 휴식 버튼을 누르면 해당 캐릭터의 행동이 끝나고 카드가 보충됩니다.",
        "휴식한 캐릭터는 그 턴에 적의 공격 대상으로 선택될 확률도 낮아져요.",
        "아델린의 차례에 휴식 버튼을 눌러야 다음 학습 단계로 넘어갈 수 있어요.",
    ),
    5: (
        "네이라와 카르미나까지 합류했어요! 이번 턴은 속도를 잠시 조정해 아델린 → 강철 감시자 → 네이라 → 루미엘 → 카르미나 순서로 움직여요.",
        "아델린은 판정 구간이 넓어 타이밍 공격을 안정적으로 성공시키기 좋아요.",
        "네이라는 방어를 PERFECT로 맞히면 피해를 완전히 회피해요.",
        "루미엘은 휴식할 때 카드를 한 장 더 뽑아 손패를 빠르게 채워요.",
        "카르미나는 PERFECT 판정을 거듭할수록 공격력이 높아져요.",
        "아델린의 행동이 끝나면 감시자가 네이라를 공격해요. 적의 공격 대상을 가리키는 화살표를 살펴보고 방어 타이밍을 맞혀 보세요.",
    ),
    6: (
        "이제 자유 전투예요! 감시자와 아군의 체력을 모두 회복하고 실제 전투처럼 진행할게요.",
        "앞에서 연습한 공격, 방어, 행동 순서와 휴식을 활용해 감시자를 쓰러뜨려 보세요.",
        "전투 중 언제든 Esc를 누르고 확인하면 시작 화면으로 돌아갈 수 있어요.",
    ),
}

FIRST_PERFECT_PRAISE = (
    "대단해요! 첫 공격부터 PERFECT라니, 타이밍 감각이 정말 좋네요! "
    "이번에도 금빛 구간을 노려 볼까요?"
)

VICTORY_PAGES = (
    "잘 해냈어요! 마지막으로 쓰러뜨린 적의 스킬 중 하나를 고르는 보상을 체험해 볼게요.",
    "원하는 스킬 카드를 클릭한 다음, 그 카드를 사용할 아군을 선택해 덱에 넣어 주세요.",
)


class TutorialBattle(Battle):
    def resume_after_pause(self, duration: float) -> None:
        super().resume_after_pause(duration)
        if self.tutorial_paused_at is not None:
            self.tutorial_paused_at += duration
        if self.order_highlight_until is not None:
            self.order_highlight_until += duration

    def __init__(self) -> None:
        self.tutorial_paused_at: float | None = None
        self.order_highlight_pending = False
        self.order_highlight_until: float | None = None
        self.tutorial_feedback: str | None = None
        self.first_attack_quality: str | None = None
        self.attack_lesson_passed = False
        self.defense_lesson_passed = False
        self.rest_lesson_passed = False
        self.original_speeds: dict[str, int] = {}
        super().__init__(["A"], "tutorial")
        self._set_practice_hand()

    def _set_practice_hand(self) -> None:
        hero = self.party[0]
        hero.deck.clear()
        hero.discard.clear()
        hero.hand[:] = [starter_deck("A")[0]]

    def _begin_round(self) -> None:
        if self.round == 2:
            self._set_practice_hand()
        elif self.round == 3:
            adeline = self.party[0]
            adeline.deck = starter_deck("A")
            adeline.hand.clear()
            adeline.discard.clear()
            adeline.draw_opening_hand()
            self.party.extend(create_party(["C"]))
            self.order_highlight_pending = True
            self.order_highlight_until = None
        elif self.round == 5:
            self.party.extend(create_party(["B", "D"]))
            self.party.sort(key=lambda hero: "ABCD".index(hero.unit_id))
            self.original_speeds = {hero.unit_id: hero.speed for hero in self.party}
            for hero, speed in zip(self.party, (140, 130, 120, 110)):
                hero.speed = speed
            self.enemies[0].speed = 135
        elif self.round == 6:
            for hero in self.party:
                hero.speed = self.original_speeds.get(hero.unit_id, hero.speed)
                hero.hp = hero.max_hp
                hero.clear_battle_effects()
            self.enemies[0].speed = 90
            self.next_speed_adjustments.clear()
            self.pending_speed_bonus_ids.clear()
        if self.round <= 6:
            for enemy in self.enemies:
                enemy.hp = enemy.max_hp
                enemy.alive = True
                enemy.statuses = StatusCollection()
        super()._begin_round()

    def _prepare_actor(self) -> None:
        if self.round == 1:
            while self.order_index < len(self.order) and isinstance(self.order[self.order_index].actor, Enemy):
                self.order_index += 1
        super()._prepare_actor()

    def _weighted_enemy_target(self, targets: list[PlayerCharacter]) -> PlayerCharacter:
        if self.round == 5:
            neira = next((hero for hero in targets if hero.unit_id == "B"), None)
            if neira is not None:
                return neira
        return super()._weighted_enemy_target(targets)

    def _end_round(self) -> None:
        super()._end_round()
        if self.round < 6:
            for enemy in self.enemies:
                enemy.hp = max(1, enemy.hp)
                enemy.alive = True

    def _receive_hit(self, target: Combatant, damage: float, **kwargs) -> int:
        if self.round < 6:
            if target.hp <= 1:
                return 0
            damage = min(damage, target.hp - 1)
        return super()._receive_hit(target, damage, **kwargs)

    def select_card(self, hero: PlayerCharacter, card: SkillCard) -> None:
        if self.round == 4 and not self.rest_lesson_passed:
            return
        super().select_card(hero, card)

    def rest(self, hero: PlayerCharacter) -> None:
        if self.round < 4:
            return
        if self.round == 4 and hero is self.active:
            self.rest_lesson_passed = True
        super().rest(hero)

    def _resolve_player_attack(self, quality: str) -> None:
        if self.round in (1, 2):
            self.attack_lesson_passed = quality in ("GOOD", "PERFECT") if self.round == 1 else quality == "PERFECT"
            if self.round == 1 and self.attack_lesson_passed:
                self.first_attack_quality = quality
        super()._resolve_player_attack(quality)

    def _resolve_enemy_attack(self, quality: str) -> None:
        if self.round == 2:
            self.defense_lesson_passed = quality in ("GOOD", "PERFECT")
        super()._resolve_enemy_attack(quality)

    def set_tutorial_paused(self, paused: bool, now: float | None = None) -> None:
        current = time.monotonic() if now is None else now
        if paused and self.tutorial_paused_at is None:
            self.tutorial_paused_at = current
        elif not paused and self.tutorial_paused_at is not None:
            shift = current - self.tutorial_paused_at
            self.round_intro_until += shift
            self.result_until += shift
            self.enemy_skill_reveal_started_at += shift
            self.timing_start += shift
            self.multi_hit_next_at += shift
            self.tutorial_paused_at = None

    def update(self, now: float | None = None) -> None:
        current = time.monotonic() if now is None else now
        if self.tutorial_paused_at is not None:
            return
        if self.order_highlight_pending:
            if self.order_highlight_until is None:
                self.order_highlight_until = current + 1.6
            if current < self.order_highlight_until:
                return
            self.order_highlight_pending = False
            self.order_highlight_until = None
            self.round_intro_until = current + 0.35
            return
        if self.phase == "result" and current >= self.result_until:
            if self.round in (1, 2) and self.incoming_skill is None and not self.attack_lesson_passed:
                card = self.selected_card
                hero = self.active
                if card and hero:
                    if card in hero.discard:
                        hero.discard.remove(card)
                    hero.hand.append(card)
                self.selected_card = None
                self.attack_target = None
                self.phase = "player"
                self.enemies[0].hp = self.enemies[0].max_hp
                goal = "GOOD 이상" if self.round == 1 else "PERFECT"
                self.tutorial_feedback = f"이번에는 {goal} 판정을 맞혀 볼까요? 카드를 다시 골라 천천히 시도해 보세요."
                return
            if self.round == 2 and self.incoming_skill is not None and not self.defense_lesson_passed:
                self.phase = "defense_timing"
                self.timing_start = current
                self.tutorial_feedback = "괜찮아요! 방어 게이지에서 GOOD 이상을 노려 다시 눌러 보세요."
                return
        super().update(current)


class TutorialGuide:
    def __init__(self, battle: TutorialBattle) -> None:
        self.battle = battle
        self.pages: tuple[str, ...] = ()
        self.page = 0
        self.announced_round = 0
        self.victory_explained = False
        self.sync()

    @property
    def open(self) -> bool:
        return bool(self.pages)

    @property
    def text(self) -> str:
        return self.pages[self.page] if self.pages else ""

    def show(self, pages: tuple[str, ...]) -> None:
        self.pages = pages
        self.page = 0
        self.battle.set_tutorial_paused(True)

    def previous(self) -> None:
        self.page = max(0, self.page - 1)

    def next(self) -> bool:
        if self.page + 1 < len(self.pages):
            self.page += 1
            return False
        self.pages = ()
        self.page = 0
        self.battle.set_tutorial_paused(False)
        return True

    def sync(self) -> None:
        if self.open:
            return
        if self.battle.tutorial_feedback:
            self.show((self.battle.tutorial_feedback,))
            self.battle.tutorial_feedback = None
        elif self.battle.phase == "victory" and not self.victory_explained:
            self.victory_explained = True
            self.show(VICTORY_PAGES)
        elif self.battle.round != self.announced_round and self.battle.round in LESSON_PAGES:
            self.announced_round = self.battle.round
            pages = LESSON_PAGES[self.battle.round]
            if self.battle.round == 2 and self.battle.first_attack_quality == "PERFECT":
                pages = (FIRST_PERFECT_PRAISE, *pages[1:])
            self.show(pages)
