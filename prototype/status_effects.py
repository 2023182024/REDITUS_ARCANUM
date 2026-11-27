"""Status effects used by the REDITUS ARCANUM battle prototype."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class StatusEffect:
    key: str
    turns: int = 1
    amount: float = 0
    hits: int = 0
    target_id: str | None = None

    @property
    def label(self) -> str:
        return {
            "bleed": "출혈",
            "weak": "쇠약",
            "slow": "둔화",
            "stun": "기절",
            "vulnerable": "취약",
            "immunity": "피해 면역",
            "rest_lock": "강박",
            "blind": "맹목",
            "time_stop": "시간 정지",
            "swan_watch": "감시",
            "swan_control": "통제",
            "swan_hide": "은닉",
            "swan_fear": "공포",
        }[self.key]

    @property
    def badge_text(self) -> str:
        if self.key == "time_stop":
            return f"{self.label} 1턴"
        if self.key in ("bleed", "slow", "rest_lock", "blind", "swan_hide", "swan_fear"):
            return f"{self.label} {self.turns}턴"
        if self.key == "vulnerable":
            return f"{self.label} {self.hits}회"
        if self.key == "immunity":
            return f"{self.label} {self.hits}회"
        return f"{self.label} 1회"

    def display(self) -> str:
        details = {
            "bleed": f"{int(self.amount)} · {self.turns}T",
            "weak": f"-{int(self.amount * 100)}%",
            "slow": f"-{int(self.amount)} SPD",
            "stun": "다음 행동 불가",
            "vulnerable": f"+{int(self.amount * 100)}% · {self.hits}회",
            "immunity": f"다음 피해 {self.hits}회 무효",
            "rest_lock": f"휴식 불가 · {self.turns}T",
            "blind": f"지정된 상대만 공격 · {self.turns}T",
            "time_stop": "다음 턴 속도 1",
            "swan_watch": "다음 행동이 공격이면 손패 1장 손실",
            "swan_control": "다음 턴 시작 시 기절",
            "swan_hide": "본체 지정 불가",
            "swan_fear": "타이밍 판정 범위 감소",
        }
        return f"{self.label} {details[self.key]}"


class StatusCollection:
    """Small, explicit status container so the battle rules stay easy to tune."""

    def __init__(self, *, stun_immune: bool = False) -> None:
        self.stun_immune = stun_immune
        self.effects: dict[str, StatusEffect] = {}

    def get(self, key: str) -> StatusEffect | None:
        return self.effects.get(key)

    def has(self, key: str) -> bool:
        return key in self.effects

    def apply(self, key: str, turns: int = 1, amount: float = 0, hits: int = 0, *, target_id: str | None = None) -> bool:
        if key == "stun" and self.stun_immune:
            return False
        old = self.effects.get(key)
        if key == "bleed" and old:
            old.amount += amount
            old.turns = max(old.turns, turns)
        elif key in ("blind", "swan_hide"):
            self.effects[key] = StatusEffect(key, turns=turns, target_id=target_id)
        elif key == "vulnerable":
            self.effects[key] = StatusEffect(key, turns=1, amount=amount, hits=max(1, hits))
        elif key == "immunity":
            self.effects[key] = StatusEffect(key, hits=max(1, hits))
        elif old:
            old.turns = max(old.turns, turns)
            old.amount = max(old.amount, amount)
        else:
            self.effects[key] = StatusEffect(key, turns=turns, amount=amount, hits=hits)
        return True

    def consume(self, key: str) -> StatusEffect | None:
        return self.effects.pop(key, None)

    def rest_tick(self) -> list[str]:
        """Rest shortens timed effects without triggering their effect."""
        removed: list[str] = []
        for key in ("bleed", "slow", "rest_lock"):
            effect = self.effects.get(key)
            if effect:
                effect.turns -= 1
                if effect.turns <= 0:
                    self.effects.pop(key, None)
                    removed.append(key)
        return removed

    def end_round(self) -> tuple[int, list[str]]:
        """Apply end-of-round effects and age the effects with durations."""
        bleed_damage = 0
        removed: list[str] = []
        for key in ("bleed", "slow", "rest_lock", "blind", "time_stop", "swan_hide", "swan_fear"):
            effect = self.effects.get(key)
            if not effect:
                continue
            if key == "bleed":
                bleed_damage += int(effect.amount)
            effect.turns -= 1
            if effect.turns <= 0:
                self.effects.pop(key, None)
                removed.append(key)
        return bleed_damage, removed

    def snapshot(self) -> list[StatusEffect]:
        return list(self.effects.values())
