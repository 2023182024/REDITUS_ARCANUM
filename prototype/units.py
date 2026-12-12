"""Combat units for the battle screen."""

from __future__ import annotations

import random
from dataclasses import dataclass, field, replace

from cards import SkillCard, enemy_skills, starter_deck
from status_effects import StatusCollection


CHARACTER_DATA = {
    "A": {"name": "아델린 · 정밀 기사", "hp": 100, "attack": 100, "speed": 100, "accent": (106, 200, 185), "trait": "입력 판정 구간이 넓음"},
    "B": {"name": "네이라 · 회피 검사", "hp": 80, "attack": 110, "speed": 105, "accent": (116, 175, 226), "trait": "방어 PERFECT 시 피해 회피"},
    "C": {"name": "루미엘 · 비전 기록자", "hp": 130, "attack": 90, "speed": 80, "accent": (185, 147, 224), "trait": "휴식 시 카드 1장 추가"},
    "D": {"name": "카르미나 · 연쇄 검희", "hp": 90, "attack": 115, "speed": 120, "accent": (229, 173, 111), "trait": "PERFECT마다 공격력 중첩"},
}


def character_info(character_id: str) -> dict:
    return CHARACTER_DATA[character_id]


@dataclass
class Combatant:
    unit_id: str
    name: str
    side: str
    hp: int
    max_hp: int
    attack: int
    speed: int
    accent: tuple[int, int, int]
    statuses: StatusCollection = field(default_factory=StatusCollection)
    rested: bool = False
    alive: bool = True

    def effective_speed(self, *, next_round: bool = False) -> int:
        slow = self.statuses.get("slow")
        if slow and (not next_round or slow.turns > 1):
            return max(1, self.speed - int(slow.amount))
        return self.speed

    def weak_attack_scale(self) -> float:
        weak = self.statuses.get("weak")
        return max(0.45, 1 - weak.amount) if weak else 1.0

    def receive_hit(self, damage: float, *, fixed: bool = False) -> int:
        vulnerable = self.statuses.consume("vulnerable")
        if vulnerable and not fixed:
            damage *= 1 + vulnerable.amount
        amount = max(1, round(damage))
        self.hp = max(0, self.hp - amount)
        self.alive = self.hp > 0
        return amount


@dataclass
class PlayerCharacter(Combatant):
    trait_text: str = ""
    deck: list[SkillCard] = field(default_factory=list)
    hand: list[SkillCard] = field(default_factory=list)
    discard: list[SkillCard] = field(default_factory=list)
    perfect_stacks: int = 0
    bonus_traits: set[str] = field(default_factory=set)
    level: int = 1
    level_bonus_pct: int = 0
    base_max_hp: int = 0
    base_attack: int = 0
    base_speed: int = 0
    bonus_max_hp: int = 0
    bonus_attack: int = 0
    bonus_speed: int = 0
    last_level_up_stat: str | None = None
    same_stat_levelups: int = 0

    def __post_init__(self) -> None:
        self.base_max_hp = self.base_max_hp or self.max_hp
        self.base_attack = self.base_attack or self.attack
        self.base_speed = self.base_speed or self.speed

    def clear_battle_effects(self) -> None:
        self.statuses = StatusCollection()
        self.rested = False
        self.perfect_stacks = 0

    def level_up(self, stat: str, roll: int) -> None:
        old_max_hp = self.max_hp
        self.level += 1
        self.level_bonus_pct += 10
        if stat == "hp":
            self.bonus_max_hp += roll
        elif stat == "attack":
            self.bonus_attack += roll
        elif stat == "speed":
            self.bonus_speed += roll

        if stat == self.last_level_up_stat:
            self.same_stat_levelups += 1
        else:
            self.last_level_up_stat = stat
            self.same_stat_levelups = 1

        factor = 1 + self.level_bonus_pct / 100
        self.max_hp = round(self.base_max_hp * factor + self.bonus_max_hp)
        self.attack = round(self.base_attack * factor + self.bonus_attack)
        self.speed = round(self.base_speed * factor + self.bonus_speed)
        self.hp = min(self.max_hp, self.hp + self.max_hp - old_max_hp) if self.alive else 0

    def level_up_roll_range(self, stat: str) -> tuple[int, int]:
        narrowing = self.same_stat_levelups if stat == self.last_level_up_stat else 0
        return min(5, 1 + narrowing), max(5, 9 - narrowing)

    def draw(self, count: int) -> int:
        drawn = 0
        for _ in range(count):
            if len(self.hand) >= 5:
                break
            if not self.deck and self.discard:
                self.deck, self.discard = self.discard, []
                random.shuffle(self.deck)
            if not self.deck:
                break
            self.hand.append(self.deck.pop())
            drawn += 1
        return drawn

    def draw_opening_hand(self) -> None:
        """Ultimates remain in the deck but cannot occupy the first three cards."""
        ultimates = [card for card in self.deck if card.ultimate_owner_id]
        self.deck = [card for card in self.deck if not card.ultimate_owner_id]
        self.draw(3)
        self.deck.extend(ultimates)
        random.shuffle(self.deck)

    def make_discard(self, card: SkillCard) -> None:
        self.discard.append(card)


@dataclass
class Enemy(Combatant):
    skills: list[SkillCard] = field(default_factory=list)
    attacks_made: int = 0
    archetype: str | None = None
    actions_per_round: int = 1
    unavailable_skills: set[int] = field(default_factory=set)
    hand_capacity: int = 0
    hand_count: int = 0

    @property
    def sprite_id(self) -> str:
        return self.archetype or self.unit_id

    def refill_hand(self) -> None:
        self.hand_count = self.hand_capacity
        self.unavailable_skills.clear()

    def choose_skill(self, rng: random.Random) -> SkillCard | None:
        available = [card for i, card in enumerate(self.skills) if i not in self.unavailable_skills]
        self.unavailable_skills.clear()
        if not available:
            return None
        self.attacks_made += 1
        return rng.choice(available)


def create_party(
    character_ids: list[str] | None = None,
    decks: dict[str, list[SkillCard]] | None = None,
) -> list[PlayerCharacter]:
    selected_ids = character_ids if character_ids is not None else list(CHARACTER_DATA)
    party: list[PlayerCharacter] = []
    for character_id in selected_ids:
        data = character_info(character_id)
        character = PlayerCharacter(
            unit_id=character_id,
            name=data["name"],
            side="player",
            hp=data["hp"],
            max_hp=data["hp"],
            attack=data["attack"],
            speed=data["speed"],
            accent=data["accent"],
            trait_text=data["trait"],
            deck=(
                [replace(card) for card in decks[character_id]]
                if decks and character_id in decks
                else starter_deck(character_id)
            ),
        )
        random.shuffle(character.deck)
        character.draw_opening_hand()
        party.append(character)
    return party


def fully_restore_party(party: list[PlayerCharacter]) -> None:
    for hero in party:
        hero.hp = hero.max_hp
        hero.alive = True


FLOOR_THREE_UNITS = {
    "spade": ("흑철 결투기사", 270, 24, 102, (137, 156, 218)),
    "diamond": ("황금 세공사", 245, 26, 116, (230, 170, 98)),
    "heart": ("장밋빛 사제", 205, 0, 88, (219, 104, 136)),
    "clover": ("들녘 수확꾼", 235, 25, 135, (125, 207, 159)),
    "pawn": ("화약 보병", 225, 23, 122, (183, 194, 217)),
    "twin_guard": ("쌍둥이 문지기", 480, 24, 108, (218, 180, 116)),
    "barrel_jester": ("술통 속 광대", 690, 27, 128, (191, 125, 212)),
    "oracle_clock": ("예언의 시계", 740, 26, 104, (113, 206, 210)),
}

FLOOR_THREE_ENCOUNTERS = {
    "floor3_twins": ("twin_guard", "twin_guard"),
    "floor3_hall": ("spade", "heart", "diamond"),
    "floor3_clock": ("oracle_clock",),
    "floor3_pieces": ("clover", "pawn"),
    "floor3_jester": ("barrel_jester",),
    "floor3_board": ("pawn", "clover", "heart"),
}


def _scale_returning_enemies(enemies: list[Enemy], origin_floor: int) -> list[Enemy]:
    multiplier = {1: 2, 2: 1.5}[origin_floor]
    for enemy in enemies:
        enemy.hp *= multiplier
        enemy.max_hp *= multiplier
        enemy.attack *= multiplier
        enemy.speed *= multiplier * 3 / 4
        enemy.hp = int(enemy.hp)
        enemy.max_hp = int(enemy.max_hp)
        enemy.attack = int(enemy.attack)
        enemy.speed = int(enemy.speed)
    return enemies


def create_enemies(encounter_id: str = "corridor") -> list[Enemy]:
    if encounter_id == "tutorial":
        return [Enemy(
            unit_id="iron_watcher", name="강철 감시자", side="enemy",
            hp=380, max_hp=380, attack=10, speed=90, accent=(177, 171, 150),
            skills=[
                SkillCard("강철 타격", "묵직한 기계 팔로 한 명을 공격", 1.0, 0.85,
                          source_enemy_id="iron_watcher"),
                SkillCard("톱니 돌진", "빠르게 돌진해 한 명에게 피해", 1.1, 1.1,
                          source_enemy_id="iron_watcher"),
            ],
        )]
    if encounter_id in FLOOR_THREE_ENCOUNTERS:
        enemies = []
        for index, archetype in enumerate(FLOOR_THREE_ENCOUNTERS[encounter_id]):
            name, hp, attack, speed, accent = FLOOR_THREE_UNITS[archetype]
            elite = archetype in ("twin_guard", "barrel_jester", "oracle_clock")
            unit_id = archetype
            if archetype == "twin_guard":
                unit_id = f"twin_guard_{index + 1}"
                name = f"{name} {'Ⅰ' if index == 0 else 'Ⅱ'}"
                speed += 14 * index
                if index == 0:
                    attack += 6
            enemies.append(Enemy(
                unit_id, name, "enemy", hp, hp, attack, speed, accent,
                statuses=StatusCollection(stun_immune=elite), skills=enemy_skills(archetype),
                archetype=archetype, actions_per_round=2 if elite and archetype != "twin_guard" else 1,
            ))
        return enemies
    if encounter_id == "floor3_archive":
        enemies = create_enemies("floor2_battle_a") + create_enemies("floor2_battle_c")[1:]
        return _scale_returning_enemies(enemies, origin_floor=2)
    if encounter_id == "floor3_ash":
        first, second = create_enemies("corridor")
        third = create_enemies("corridor")[1]
        third.archetype = third.unit_id
        third.unit_id += "_2"
        third.name += " Ⅱ"
        return _scale_returning_enemies([first, second, third], origin_floor=1)
    if encounter_id in ("floor3_rematch_1", "floor3_rematch_2"):
        candidates, origin_floor = (
            (("floor1_elite", "floor1_boss"), 1) if encounter_id == "floor3_rematch_1" else
            (("floor2_elite_a", "floor2_elite_b", "floor2_elite_c", "floor2_boss"), 2)
        )
        enemy = create_enemies(random.choice(candidates))[0]
        enemy.statuses.stun_immune = True
        enemy.actions_per_round = 2
        return _scale_returning_enemies([enemy], origin_floor)

    floor_two_encounters = {
        "floor2_battle_a": [
            ("frost_sentinel", "서리 감시자", 148, 19, 104, (116, 184, 224)),
            ("ember_stalker", "잿불 추적자", 152, 20, 118, (226, 130, 94)),
        ],
        "floor2_battle_b": [
            ("rune_duelist", "룬 결투가", 156, 20, 112, (180, 133, 219)),
            ("mist_archer", "안개 궁수", 146, 19, 124, (129, 178, 198)),
        ],
        "floor2_battle_c": [
            ("iron_watcher", "강철 감시자", 168, 21, 94, (177, 171, 150)),
            ("storm_hound", "폭풍 사냥개", 154, 21, 116, (146, 186, 223)),
        ],
        "floor2_elite_a": [
            ("thorn_custodian", "가시 관리인", 252, 23, 106, (191, 150, 100)),
        ],
        "floor2_elite_b": [
            ("rune_reaper", "룬 수확자", 270, 25, 112, (180, 125, 206)),
        ],
        "floor2_elite_c": [
            ("frost_champion", "서리 집행관", 292, 26, 118, (122, 186, 222)),
        ],
        "floor2_boss": [
            ("veil_archivist", "장막의 기록관", 420, 29, 114, (199, 152, 214)),
        ],
    }
    if encounter_id in floor_two_encounters:
        hp_multiplier = 2 if "elite" in encounter_id or "boss" in encounter_id else 1.5
        return [
            Enemy(
                unit_id=unit_id,
                name=name,
                side="enemy",
                hp=round(hp * hp_multiplier),
                max_hp=round(hp * hp_multiplier),
                attack=attack,
                speed=speed,
                accent=accent,
                statuses=StatusCollection(stun_immune=unit_id == "veil_archivist"),
                skills=enemy_skills(unit_id),
            )
            for unit_id, name, hp, attack, speed, accent in floor_two_encounters[encounter_id]
        ]
    if encounter_id == "floor1_elite":
        return [
            Enemy(
                unit_id="glass_warden",
                name="유리 숲의 정예 파수꾼",
                side="enemy",
                hp=277,
                max_hp=277,
                attack=20,
                speed=106,
                accent=(232, 170, 83),
                skills=enemy_skills("glass_warden"),
            )
        ]
    if encounter_id == "floor1_boss":
        return [
            Enemy(
                unit_id="floor1_guardian",
                name="1층 회랑의 감시자",
                side="enemy",
                hp=352,
                max_hp=352,
                attack=23,
                speed=108,
                accent=(217, 167, 108),
                skills=enemy_skills("floor1_guardian"),
            )
        ]
    return [
        Enemy(
            unit_id="glass_wraith",
            name="유리 망령",
            side="enemy",
            hp=118,
            max_hp=118,
            attack=16,
            speed=112,
            accent=(186, 119, 194),
            skills=enemy_skills("glass_wraith"),
        ),
        Enemy(
            unit_id="ash_hound",
            name="잿빛 늑대",
            side="enemy",
            hp=132,
            max_hp=132,
            attack=14,
            speed=91,
            accent=(218, 130, 95),
            skills=enemy_skills("ash_hound"),
        ),
    ]
