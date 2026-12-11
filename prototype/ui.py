"""Pico2D rendering and mouse/keyboard controls for the combat stage."""

from __future__ import annotations

import math
import random
import time
import textwrap
from ctypes import byref, c_int
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

import pico2d as p2d

from battle import Battle, TurnEntry
from display import present_canvas
from card_text import card_scroll_offset, wrap_card_lines
from cards import SkillCard
from final_boss import (
    ALL_PARTY_ATTACKS, BASILEUS_ID, BLADE_ID, FINAL_DEATH_ABSORB_DURATION,
    FINAL_DEATH_DURATION, REVIVAL_DURATION, ROAR_FPS,
    ROAR_FRAMES, ROAR_IMPACT_FRAME, SERPENT_ID, SUPPORT_EFFECTS,
)
from relics import MAX_RELICS, RELIC_BY_ID
from unit_sprites import UnitSpritePose, load_unit_sprites
from units import Combatant, Enemy, PlayerCharacter


DESIGN_WIDTH, DESIGN_HEIGHT = 1440, 960
WIDTH, HEIGHT = 1280, 720
SCALE_X = WIDTH / DESIGN_WIDTH
SCALE_Y = HEIGHT / DESIGN_HEIGHT
CARD_LAYOUT_SCALE = 1.266
CARD_W = round(140 * CARD_LAYOUT_SCALE)
CARD_H = round(188 * CARD_LAYOUT_SCALE)
HAND_OFFSET_X = 115
CARD_POSITIONS = tuple(
    (x + HAND_OFFSET_X, y)
    for x, y in ((410, 516), (625, 516), (410, 263), (625, 263), (410, 10))
)
REST_RECT = (625 + HAND_OFFSET_X, 10, 625 + HAND_OFFSET_X + CARD_W, 10 + CARD_H)
FINAL_BOSS_CARD_SHIFT_X = -80
FINAL_BOSS_CARD_POSITIONS = tuple((x + FINAL_BOSS_CARD_SHIFT_X, y) for x, y in CARD_POSITIONS)
FINAL_BOSS_REST_RECT = (
    REST_RECT[0] + FINAL_BOSS_CARD_SHIFT_X, REST_RECT[1],
    REST_RECT[2] + FINAL_BOSS_CARD_SHIFT_X, REST_RECT[3],
)
ENEMY_POSITIONS = ((1270, 585), (1270, 335))
FLOOR_THREE_PAIR_POSITIONS = ((1290, 628), (1134, 335))
TWIN_GUARD_POSITIONS = ((1290, 655), (1126, 365))
FORMATION_FRONT = (1145, 440)
FORMATION_REAR_X = 1298
FORMATION_REAR_TOP, FORMATION_REAR_BOTTOM = 686, 205
ENEMY_FOOT_OFFSET = 72
ELITE_BOSS_Y_OFFSET = 48
FINAL_BOSS_SUPPORT_POSITIONS = {
    SERPENT_ID: (930, 727),
    BASILEUS_ID: (840, 513),
    BLADE_ID: (930, 299),
}
# Visible sprite bounds in source pixels (alpha >= 32), excluding transparent padding.
FINAL_BOSS_ART_BOUNDS = {"sephirot": (203, 14, 1421, 956), "qliphoth": (58, 15, 1475, 980)}
FINAL_BOSS_SIZE = 2 / 3
# Center of the blue core in the first-phase sprite, in source pixels.
SEPHIROT_CHEST_CORE = (585, 714)
FINAL_BOSS_RIGHT_OVERHANG = 146
FINAL_BOSS_SUPPORT_SIZE = 2
BASILEUS_ART_SCALE = 0.95
# Top and bottom visible rows for positioning the support HUDs.
FINAL_BOSS_SUPPORT_ART_ROWS = {
    "left_serpent": (38, 914),
    "right_blade": (23, 970),
    "left_serpent_dark": (192, 694),
    "right_blade_dark": (155, 810),
    "basileus": (88, 1143),
}
FINAL_BOSS_TARGET = (1236, 322)
FINAL_BOSS_HUD = (1220, 188)
FINAL_BOSS_HUD_WIDTH = 310
FINAL_BOSS_PHASE1_HUD = (1200, 188)
FINAL_BOSS_PHASE1_HUD_WIDTH = 440
FINAL_BOSS_PARTY_COLUMN_X = 210
FINAL_BOSS_PARTY_FOCUS = (343, 503)
FINAL_BOSS_PARTY_FOCUS_SCALE = 1.43
FINAL_DEATH_BURST_ANCHORS = (
    ((820, 540), (850, 620), (800, 700)),
    ((920, 660), (1000, 720), (1120, 800), (950, 850), (1050, 900)),
)
BOSS_VICTORY_CONFIRM = (636, 480, 804, 528)
FINAL_CLEAR_CONFIRM = (625, 414, 815, 475)
DEFEAT_RETRY_RECT = (425, 376, 690, 456)
DEFEAT_TITLE_RECT = (750, 376, 1015, 456)
BOSS_CINEMATIC_PHASES = {
    "boss_collapse", "boss_false_victory", "boss_revival", "boss_roar",
    "boss_final_death", "boss_final_clear",
}
ROAR_BACKGROUND_START_FRAME = ROAR_IMPACT_FRAME
PARTY_POSITIONS = ((230, 690), (230, 510), (230, 330), (230, 150))
TURN_FOCUS_CENTER = (410, DESIGN_HEIGHT // 2)
TURN_FOCUS_SCALE = 2.0
TURN_FOCUS_ANIMATION_DURATION = 0.38
CARD_ANIMATION_DURATION = 0.38
CARD_ANIMATION_STAGGER = 0.06
CARD_HAND_COLLAPSE_DURATION = 0.30
CARD_HOVER_DURATION = 0.16
CARD_HOVER_SCALE = 0.10
CARD_HOVER_LIFT = 17
CARD_BACKGROUND_INSET = 10
CARD_FOCUS_PADDING = 4
ULTIMATE_HALO_INNER_SIZE = (240, 340)
CARD_TARGET_CENTER = (720, 480)
FINAL_BOSS_CARD_TARGET_CENTER = (CARD_TARGET_CENTER[0] + FINAL_BOSS_CARD_SHIFT_X, CARD_TARGET_CENTER[1])
CARD_TARGET_SCALE = 1.08
ATTACK_SPRITE_DURATION = 0.72
ATTACK_SPRITE_VISIBLE_HEIGHT_RATIO = 0.89
TIMING_CENTER_X = 800
TIMING_PANEL_RECT = (534, 455, 532, 190)
TIMING_GAUGE_X = TIMING_CENTER_X - 200
ORDER_BOX = (28, 864, 1412, 940)  # left, bottom, right, top
BATTLEFIELD = (ORDER_BOX[0], 0, ORDER_BOX[2], ORDER_BOX[1] - 11)
ORDER_LIST_LEFT, ORDER_LIST_RIGHT = 248, ORDER_BOX[2] - 42
ORDER_ITEM_WIDTH, ORDER_ITEM_HEIGHT, ORDER_ITEM_GAP = 181, 50, 7
ORDER_ITEM_STEP = ORDER_ITEM_WIDTH + ORDER_ITEM_GAP
ORDER_SLIDE_DURATION = 0.65

INK = (13, 17, 28)
PANEL = (25, 31, 47)
PANEL_LIGHT = (34, 42, 60)
LINE = (64, 73, 92)
TEXT = (235, 236, 231)
MUTED = (152, 163, 178)
GOLD = (231, 190, 105)
MINT = (112, 211, 178)
CORAL = (231, 129, 119)
BLUE = (116, 172, 226)
FONT_FILES = {
    "ui": ("SUIT-Medium.ttf", "SUIT-SemiBold.ttf"),
    "heading": ("Hahmlet-SemiBold.ttf", "Hahmlet-Bold.ttf"),
    "title": ("Cinzel-Bold.ttf", "Cinzel-Bold.ttf"),
}
BUFF_FILL = (39, 70, 104)
BUFF_TEXT = (198, 226, 249)
DEBUFF_FILL = (99, 58, 70)
STUN_IMMUNITY_LABEL = "기절 면역"

# Portrait details in the loaded sprite, measured from its top-left (x, y, width, height).
ALLY_FACE_CROPS = {
    "A": (72, 2, 70, 52),
    "B": (82, 8, 72, 54),
    "C": (71, 5, 76, 56),
    "D": (68, 9, 75, 55),
}
ENEMY_FACE_CROPS = {
    "glass_wraith": (260, 52, 158, 110),
    "ash_hound": (12, 125, 178, 124),
    "glass_warden": (145, 77, 172, 120),
    "floor1_guardian": (145, 34, 214, 150),
    "frost_sentinel": (185, 58, 176, 123),
    "ember_stalker": (4, 125, 165, 115),
    "rune_duelist": (258, 1, 137, 96),
    "mist_archer": (216, 62, 151, 106),
    "iron_watcher": (232, 21, 203, 142),
    "storm_hound": (47, 76, 168, 118),
    "thorn_custodian": (157, 74, 174, 122),
    "rune_reaper": (201, 92, 152, 107),
    "frost_champion": (248, 40, 168, 118),
    "veil_archivist": (221, 51, 158, 111),
    "spade": (186, 8, 144, 135),
    "diamond": (105, 2, 102, 125),
    "heart": (55, 8, 113, 120),
    "clover": (108, 4, 153, 160),
    "pawn": (186, 5, 163, 171),
    "twin_guard": (88, 4, 95, 104),
    "barrel_jester": (113, 3, 194, 131),
    "oracle_clock": (170, 205, 575, 455),
    "sephirot": (446, 12, 265, 215),
    "qliphoth": (697, 176, 219, 208),
    "left_serpent": (748, 215, 334, 334),
    "right_blade": (365, 176, 344, 344),
    "left_serpent_dark": (614, 310, 345, 345),
    "right_blade_dark": (475, 267, 391, 367),
    "basileus": (268, 371, 720, 652),
}

CARD_ILLUSTRATION_FILES = {
    "A": {
        "정밀 타격": "A/precision_strike.png",
        "연속 베기": "A/double_slash.png",
        "제압": "A/suppression.png",
        "빈틈 찌르기": "A/opening_stab.png",
        "용사의 검": "A/ultimate_hero_sword_v2.png",
    },
    "B": {
        "급소 찌르기": "B/weak_point.png",
        "회전 베기": "B/spinning_slash.png",
        "집중": "B/focus.png",
        "삼연 암습": "B/triple_ambush.png",
        "암살자의 발걸음": "B/ultimate_assassin_step.png",
    },
    "C": {
        "광휘": "C/radiance.png",
        "치유의 파동": "C/healing_wave.png",
        "수호의 타종": "C/guardian_bell.png",
        "순환의 노래": "C/cycle_song.png",
        "성녀의 기도": "C/ultimate_saint_prayer.png",
    },
    "D": {
        "흐름 베기": "D/flowing_slash.png",
        "쌍섬": "D/twin_flash.png",
        "강습": "D/assault.png",
        "카르마": "D/karma.png",
        "몰아칠 준비": "D/ultimate_onslaught_ready_v2.png",
    },
}
COMMON_CARD_ILLUSTRATION_FILES = {
    "도발": "dobal.png", "호신술": "guard.png", "함성": "yell.png",
    "응급 처치": "heal.png", "자신감": "halsuida.png", "공격": "attack.png",
}


@dataclass(frozen=True)
class EffectBadge:
    title: str
    description: str
    beneficial: bool


@dataclass(frozen=True)
class EffectBadgeLayout:
    left: int
    top: int
    width: int
    direction: int = -1
    row_step: int = 26
    badge_height: int = 22


@dataclass(frozen=True)
class EnemySprite:
    image: p2d.Image
    width: int
    height: int
    size_multiplier: float
    trembles_on_defeat: bool

    @property
    def half_width(self) -> int:
        # Images scale uniformly, while mouse and layout positions use SCALE_X.
        return round(self.width * min(SCALE_X, SCALE_Y) / (2 * SCALE_X))

    @property
    def foot_offset(self) -> int:
        return max(ENEMY_FOOT_OFFSET, self.height // 2)


@dataclass
class CardMotion:
    hero_id: str
    card: SkillCard
    slot_index: int
    start_x: float
    start_y: float
    end_x: float
    end_y: float
    start_scale: float
    end_scale: float
    started_at: float


class BattleScreen:
    mobile_mode = False

    def resume_after_pause(self, duration: float) -> None:
        """Keep UI animations and scrolling at the frame shown before a window pause."""
        if duration <= 0:
            return
        for name in (
            "card_animation_started_at", "card_hand_collapse_last_at",
            "card_hover_last_at", "turn_focus_last_at", "_sfx_reveal_started_at",
        ):
            started_at = getattr(self, name, 0.0)
            if started_at:
                setattr(self, name, started_at + duration)
        for motion in (self.selected_card_motion, *self.returning_card_motions.values()):
            if motion is not None:
                motion.started_at += duration
        self.card_description_scroll_since = {
            key: started_at + duration
            for key, started_at in self.card_description_scroll_since.items()
        }

    def __init__(
        self,
        asset_root: Path,
        *,
        loading_progress: Callable[[float, str], None] | None = None,
    ) -> None:
        self.asset_root = asset_root
        self.mobile_mode = False
        self.defeat_choice_cursor = 0
        self.battle_background = p2d.load_image(
            str(asset_root / "images" / "backgrounds" / "floor1_battle_background.png")
        )
        self.floor2_battle_background = p2d.load_image(
            str(asset_root / "images" / "backgrounds" / "floor2_battle_background.png")
        )
        self.floor3_battle_background = p2d.load_image(
            str(asset_root / "images" / "backgrounds" / "floor3_battle_background.png")
        )
        # RGB background textures default to SDL_BLENDMODE_NONE; enable alpha
        # blending so the enlarged first-phase scene reveals phase two beneath.
        p2d.SDL_SetTextureBlendMode(self.floor3_battle_background.texture, p2d.SDL_BLENDMODE_BLEND)
        self.final_boss_background = p2d.load_image(
            str(asset_root / "images" / "backgrounds" / "finalboss_battle_background.png")
        )
        self.target_arrow = p2d.load_image(str(asset_root / "images" / "ui" / "target_arrow.png"))
        order_art = asset_root / "images" / "ui" / "turn_order"
        self.order_rail = p2d.load_image(str(order_art / "rail.png"))
        self.order_plate = p2d.load_image(str(order_art / "plate.png"))
        self.relic_icons = {
            relic_id: p2d.load_image(str(asset_root / "images" / "relics" / f"{relic_id}.png"))
            for relic_id in RELIC_BY_ID
        }
        timing_ui_root = asset_root / "images" / "ui" / "timing_judgement"
        self.timing_ui_sprites = {
            "panel": p2d.load_image(str(timing_ui_root / "panel_frame.png")),
            "track": p2d.load_image(str(timing_ui_root / "gauge_track.png")),
            "good": p2d.load_image(str(timing_ui_root / "good_zone.png")),
            "perfect": p2d.load_image(str(timing_ui_root / "perfect_zone.png")),
        }
        self.fonts: dict[tuple[str, int, bool, int], p2d.Font] = {}
        if loading_progress:
            loading_progress(0.15, "전투 배경과 화면 요소 준비 중")
        self.textures: dict[tuple[str, tuple[int, int, int], tuple[str, int, bool, int]], p2d.Image] = {}
        self.card_description_layouts: dict[tuple[tuple[str, ...], int, int], list[str]] = {}
        self.card_description_scroll_since: dict[tuple[int, tuple[str, ...]], float] = {}
        self.portraits: dict[str, p2d.Image] = {}
        self.defeat_sprites: dict[str, p2d.Image] = {}
        self.unit_poses: dict[str, UnitSpritePose] = {}
        self.pose_encounter: list[Enemy] | None = None
        self.enemy_sprites: dict[str, EnemySprite] = {}
        for rank, max_width, max_height, multiplier in (
            ("normal", 204, 146, 1), ("elite", 224, 190, 2), ("boss", 246, 218, 2),
        ):
            for path in (asset_root / "images" / "enemies" / rank).glob("*.png"):
                sprite, self.defeat_sprites[path.stem] = load_unit_sprites(path)
                scale = min(max_width / sprite.w, max_height / sprite.h)
                size = 1.5 if path.stem == "twin_guard" else multiplier
                self.enemy_sprites[path.stem] = EnemySprite(
                    sprite, round(sprite.w * scale * size), round(sprite.h * scale * size), size,
                    trembles_on_defeat=rank in ("elite", "boss"),
                )
            if loading_progress:
                loading_progress({"normal": 0.26, "elite": 0.37, "boss": 0.48}[rank], "적 이미지 준비 중")
        final_swan_art = asset_root / "images" / "enemies" / "boss" / "final_swan"
        for key in ("sephirot", "qliphoth", "left_serpent", "right_blade", "left_serpent_dark", "right_blade_dark", "basileus"):
            sprite, self.defeat_sprites[key] = load_unit_sprites(final_swan_art / f"{key}.png")
            main = key in FINAL_BOSS_ART_BOUNDS
            if main:
                _, top, _, bottom = FINAL_BOSS_ART_BOUNDS[key]
                scale = FINAL_BOSS_SIZE * (BATTLEFIELD[3] - BATTLEFIELD[1]) / (bottom - top)
            else:
                scale = min(166 / sprite.w, 126 / sprite.h)
            multiplier = 1 if main else FINAL_BOSS_SUPPORT_SIZE
            size_factor = BASILEUS_ART_SCALE if key == "basileus" else 1
            self.enemy_sprites[key] = EnemySprite(
                sprite,
                round(round(sprite.w * scale) * multiplier * size_factor),
                round(round(sprite.h * scale) * multiplier * size_factor),
                1.45 if main else 1,
                trembles_on_defeat=main,
            )
        self.qliphoth_roar = p2d.load_image(str(final_swan_art / "qliphoth_roar.png"))
        self.qliphoth_body = p2d.load_image(str(final_swan_art / "qliphoth_body.png"))
        self.qliphoth_left_wing = p2d.load_image(str(final_swan_art / "qliphoth_left_wing.png"))
        self.qliphoth_right_wing = p2d.load_image(str(final_swan_art / "qliphoth_right_wing.png"))
        self.qliphoth_core = p2d.load_image(str(final_swan_art / "qliphoth_core.png"))
        self.final_core_glow = p2d.load_image(str(asset_root / "images" / "effects" / "final_core_glow.png"))
        self.final_dark_boom = p2d.load_image(str(asset_root / "images" / "effects" / "boom_dark.png"))
        self.self_destruct_boom = p2d.load_image(str(asset_root / "images" / "effects" / "boom.png"))
        self.final_support_pillar = p2d.load_image(str(asset_root / "images" / "effects" / "final_support_transform_pillar.png"))
        if loading_progress:
            loading_progress(0.59, "최종 보스 이미지 준비 중")
        for character_id in "ABCD":
            path = asset_root / "images" / "characters_5x" / f"{character_id}.png"
            self.portraits[character_id], self.defeat_sprites[character_id] = load_unit_sprites(path)
        if loading_progress:
            loading_progress(0.68, "캐릭터 이미지 준비 중")
        effect_files = {
            "A": "A_precision.png",
            "B": "B_twin_slash.png",
            "C": "C_arcane_burst.png",
            "D": "D_chain_flurry.png",
            "enemy": "enemy_impact.png",
            "final_boss_light": "final_boss_light_beam.png",
            "final_boss_dark": "final_boss_dark_pillar.png",
            "perfect": "perfect_flash.png",
        }
        self.attack_effects = {
            key: p2d.load_image(str(asset_root / "images" / "effects" / filename))
            for key, filename in effect_files.items()
        }
        self.attack_sprites = {
            character_id: [
                p2d.load_image(
                    str(
                        asset_root
                        / "images"
                        / "attack_sprites"
                        / "frames"
                        / character_id
                        / f"frame_{frame_index:02}.png"
                    )
                )
                for frame_index in range(4)
            ]
            for character_id in "ABCD"
        }
        if loading_progress:
            loading_progress(0.79, "전투 효과 준비 중")
        self.defense_effects = {
            key: p2d.load_image(str(asset_root / "images" / "effects" / f"{key}.png"))
            for key in ("guard", "avoid")
        }
        self.card_frames = {
            character_id: p2d.load_image(
                str(asset_root / "images" / "card_frames" / f"reditus_card_frame_{character_id.lower()}.png")
            )
            for character_id in "ABCD"
        }
        self.card_frames["enemy"] = p2d.load_image(
            str(asset_root / "images" / "card_frames" / "reditus_card_frame_enemy.png")
        )
        self.ultimate_card_halo = p2d.load_image(
            str(asset_root / "images" / "card_frames" / "ultimate_halo.png")
        )
        self.card_illustrations = {
            (character_id, card_name): p2d.load_image(
                str(asset_root / "images" / "card_art" / relative_path)
            )
            for character_id, cards in CARD_ILLUSTRATION_FILES.items()
            for card_name, relative_path in cards.items()
        }
        self.common_card_illustrations = {
            card_name: p2d.load_image(str(asset_root / "images" / "card_art" / filename))
            for card_name, filename in COMMON_CARD_ILLUSTRATION_FILES.items()
        }
        if loading_progress:
            loading_progress(0.91, "스킬 카드 준비 중")
        self.action_cursor = 0
        self.order_focus_entry: TurnEntry | None = None
        self.order_scroll_x = 0
        self.order_drag_x: int | None = None
        self.target_enemy_id: str | None = None
        self.focus_actor_id: str | None = None
        self.focus_round: int | None = None
        self.card_animation_started_at = 0.0
        self.card_hand_collapse_progress = 0.0
        self.card_hand_collapse_last_at = time.monotonic()
        self.hovered_card_index: int | None = None
        self.mouse_position = (0, 0)
        self.keyword_tooltips: list[tuple[tuple[int, int, int, int], str, str]] = []
        self.card_hover_progress: dict[int, float] = {}
        self.card_hover_last_at = time.monotonic()
        self.turn_focus_progress: dict[str, float] = {}
        self.turn_focus_last_at = time.monotonic()
        self.selected_card_key: tuple[str, int] | None = None
        self.selected_card_motion: CardMotion | None = None
        self.returning_card_motions: dict[tuple[str, int], CardMotion] = {}
        self.sfx_events: list[str] = []
        self._sfx_battle: Battle | None = None
        self._sfx_phase: str | None = None
        self._sfx_reveal_started_at = 0.0
        self.party_display_positions: dict[str, tuple[int, int]] = {}
        self.last_player_party_positions: dict[str, tuple[int, int]] = {}

    @staticmethod
    def _font_path(asset_root: Path, role: str, bold: bool = False) -> str:
        return str(asset_root / "fonts" / FONT_FILES[role][int(bold)])

    def _font(self, role: str, size: int, bold: bool = False, outline: int = 0) -> p2d.Font:
        key = (role, size, bold, outline)
        if key not in self.fonts:
            font = p2d.load_font(self._font_path(self.asset_root, role, bold), size)
            if outline:
                p2d.TTF_SetFontOutline(font.font, outline)
            self.fonts[key] = font
        return self.fonts[key]

    def _text_image(
        self, text: str, color: tuple[int, int, int], size: int, *, bold: bool = False,
        outline: int = 0, font_role: str = "ui",
    ) -> p2d.Image:
        size = max(9, round(size * 0.76))
        font_key = (font_role, size, bold, outline)
        key = (text, color, font_key)
        image = self.textures.get(key)
        if image:
            return image
        font = self._font(font_role, size, bold, outline)
        surface = p2d.TTF_RenderUTF8_Blended(font.font, text.encode("utf-8"), p2d.SDL_Color(*color))
        if not surface:
            raise RuntimeError(f"Could not render text: {text}")
        texture = p2d.SDL_CreateTextureFromSurface(p2d.pico2d.renderer, surface)
        p2d.SDL_FreeSurface(surface)
        if not texture:
            raise RuntimeError(f"Could not create text texture: {text}")
        image = p2d.Image(texture)
        self.textures[key] = image
        return image

    def text(
        self, x: float, y: float, value: str, size: int = 16,
        color: tuple[int, int, int] = TEXT, centered: bool = False, *, font_role: str = "ui",
    ) -> None:
        if value == "":
            return
        image = self._text_image(str(value), color, size, font_role=font_role)
        center_x = x if centered else x + image.w / 2
        image.draw(center_x * SCALE_X, y * SCALE_Y, image.w, image.h)

    @staticmethod
    def rect(x: int, y: int, w: int, h: int, color: tuple[int, int, int], filled: bool = True) -> None:
        p2d.draw_rectangle(round(x * SCALE_X), round(y * SCALE_Y), round((x + w) * SCALE_X), round((y + h) * SCALE_Y), *color, filled=filled)

    @staticmethod
    def line(x1: int, y1: int, x2: int, y2: int, color: tuple[int, int, int]) -> None:
        p2d.draw_line(round(x1 * SCALE_X), round(y1 * SCALE_Y), round(x2 * SCALE_X), round(y2 * SCALE_Y), *color)

    @staticmethod
    def circle(x: int, y: int, radius: int, color: tuple[int, int, int], filled: bool = False) -> None:
        p2d.draw_circle(round(x * SCALE_X), round(y * SCALE_Y), round(radius * min(SCALE_X, SCALE_Y)), *color, filled=filled)

    @staticmethod
    def image(image: p2d.Image, x: int, y: int, w: int, h: int) -> None:
        scale = min(SCALE_X, SCALE_Y)
        image.draw(round(x * SCALE_X), round(y * SCALE_Y), round(w * scale), round(h * scale))

    @staticmethod
    def image_stretched(image: p2d.Image, x: int, y: int, w: int, h: int) -> None:
        image.draw(
            round((x + w / 2) * SCALE_X),
            round((y + h / 2) * SCALE_Y),
            round(w * SCALE_X),
            round(h * SCALE_Y),
        )

    @staticmethod
    def image_flipped_horizontally(image: p2d.Image, x: int, y: int, w: int, h: int) -> None:
        scale = min(SCALE_X, SCALE_Y)
        image.composite_draw(
            0,
            "h",
            round(x * SCALE_X),
            round(y * SCALE_Y),
            round(w * scale),
            round(h * scale),
        )

    def panel(self, x: int, y: int, w: int, h: int, fill: tuple[int, int, int] = PANEL, border: tuple[int, int, int] = LINE) -> None:
        self.rect(x, y, w, h, fill)
        self.rect(x, y, w, h, border, filled=False)

    def draw(
        self, battle: Battle, now: float, floor_number: int = 1, *,
        present: bool = True, show_round_intro: bool = True,
    ) -> None:
        self._sync_card_sfx(battle)
        if self.pose_encounter is not battle.enemies:
            self.pose_encounter = battle.enemies
            self.unit_poses.clear()
        self._sync_focus(battle)
        self._advance_turn_focus(battle, now)
        self._sync_selected_card_motion(battle, now)
        self.keyword_tooltips.clear()
        p2d.clear_canvas()
        self._draw_battle_background(battle, now, floor_number)
        if battle.phase not in BOSS_CINEMATIC_PHASES:
            self._draw_order(battle, now)
        self._draw_battlefield(battle, now, floor_number)
        for index, relic_id in enumerate(battle.relic_ids[:MAX_RELICS]):
            self._draw_relic_slot(relic_id, 330 + index * 57, 12)
        self._draw_action_cards(battle, now)
        if battle.phase == "player" and battle.selected_card:
            self._draw_selected_target_card(battle, now)
        self._draw_returning_card_motions(battle, now)
        self._draw_keyword_tooltip()
        if battle.phase == "defeat":
            self._draw_defeat_dialog()
        if show_round_intro and battle.phase == "round_intro":
            self._draw_round_intro(battle, now)
        if present:
            present_canvas()

    def _sync_card_sfx(self, battle: Battle) -> None:
        if self._sfx_battle is not battle:
            self._sfx_battle = battle
            self._sfx_phase = None
            self._sfx_reveal_started_at = 0.0
        phase = battle.phase
        if self._sfx_phase == "player" and phase != "player":
            self.sfx_events.append("card_swap")
        if self._sfx_phase == "enemy_skill_reveal" and phase != "enemy_skill_reveal":
            self.sfx_events.append("card_swap")
        if phase == "enemy_skill_reveal" and (
            self._sfx_phase != phase or self._sfx_reveal_started_at != battle.enemy_skill_reveal_started_at
        ):
            self.sfx_events.append("card_swap")
            self._sfx_reveal_started_at = battle.enemy_skill_reveal_started_at
        self._sfx_phase = phase

    def _draw_battle_background(self, battle: Battle, now: float, floor_number: int) -> None:
        background = self.battle_background_for_floor(floor_number)
        boss = battle.final_boss
        if not boss or boss.stage == 1:
            background.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
            return
        self.final_boss_background.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
        if battle.phase == "boss_roar":
            roar_start = ROAR_BACKGROUND_START_FRAME / ROAR_FPS
            roar_end = len(ROAR_FRAMES) / ROAR_FPS
            progress = min(1.0, max(0.0, (now - boss.started_at - roar_start) / (roar_end - roar_start)))
            t = progress * progress * (3 - 2 * progress)
            background.opacify(1 - t)
            try:
                background.draw(WIDTH // 2, HEIGHT // 2, round(WIDTH * (1 + t * 0.30)), round(HEIGHT * (1 + t * 0.30)))
            finally:
                background.opacify(1)

    def battle_background_for_floor(self, floor_number: int) -> p2d.Image:
        if floor_number == 3:
            return self.floor3_battle_background
        return self.floor2_battle_background if floor_number == 2 else self.battle_background

    def _draw_round_intro(self, battle: Battle, now: float) -> None:
        elapsed = now - (battle.round_intro_until - battle.ROUND_INTRO_DURATION)
        progress = min(1.0, max(0.0, (elapsed - 0.08) / 0.32))
        scale = 1.0 - 0.13 * (1.0 - progress) ** 2
        label = battle.round_label
        for color, outline in ((INK, 3), (GOLD, 0)):
            image = self._text_image(label, color, 56, bold=True, outline=outline)
            image.draw(WIDTH // 2, HEIGHT // 2, round(image.w * scale), round(image.h * scale))

    @staticmethod
    def _effect_badges(battle: Battle, unit: Combatant) -> list[EffectBadge]:
        descriptions = {
            "bleed": lambda effect: f"턴 종료 시 {int(effect.amount)} 피해를 받고, 턴 수가 1 감소합니다.",
            "weak": lambda effect: f"다음 공격의 공격력이 {int(effect.amount * 100)}% 감소합니다.",
            "slow": lambda effect: f"남은 턴 동안 속도가 {int(effect.amount)} 감소합니다.",
            "stun": lambda effect: "다음 행동을 건너뜁니다.",
            "vulnerable": lambda effect: f"다음 피격 피해가 {int(effect.amount * 100)}% 증가하고, 피격 후 해제됩니다.",
            "immunity": lambda effect: "다음 피해를 1회 무효화합니다.",
            "rest_lock": lambda effect: "휴식할 수 없습니다. 턴 종료 시 턴 수가 1 감소합니다.",
            "blind": lambda effect: "맹목을 건 상대만 공격할 수 있습니다. 그 상대가 쓰러지면 해제됩니다.",
            "time_stop": lambda effect: "다음 턴 동안 속도가 1이 됩니다." if effect.turns == 2 else "이번 턴 속도가 1입니다.",
            "swan_watch": lambda effect: "다음 행동에 공격하면 손패를 1장 잃습니다.",
            "swan_control": lambda effect: "다음 턴이 시작되면 기절합니다.",
            "swan_hide": lambda effect: "다른 적이 살아 있는 동안 보스 본체를 공격 대상으로 고를 수 없습니다.",
            "swan_fear": lambda effect: f"판정 구간 너비가 평소의 {effect.amount:.0%}로 좁아집니다.",
        }
        badges = [
            EffectBadge(effect.badge_text, descriptions[effect.key](effect), effect.key == "immunity")
            for effect in unit.statuses.snapshot()
        ]
        guard = battle.guard_reduction_by_id.get(unit.unit_id)
        if guard and guard[0] == battle.round:
            badges.append(EffectBadge(
                f"방호 {guard[1]:.0%}", f"이번 턴에 받는 피해가 {guard[1]:.0%} 감소합니다.", True,
            ))
        twin_reduction = battle.twin_survivor_reduction(unit)
        if twin_reduction:
            badges.append(EffectBadge(
                f"쌍둥이의 결의 {twin_reduction:.0%}",
                f"다른 문지기가 쓰러져 받는 피해가 {twin_reduction:.0%} 감소합니다.", True,
            ))
        if isinstance(unit, PlayerCharacter) and unit.unit_id == "D" and unit.perfect_stacks:
            badges.append(EffectBadge(
                f"P+{unit.perfect_stacks}",
                f"PERFECT 중첩 {unit.perfect_stacks}회로 공격력이 증가합니다.", True,
            ))
        if isinstance(unit, Enemy) and unit.statuses.stun_immune:
            main_boss = bool(battle.final_boss and unit is battle.final_boss.boss)
            badges.insert(0, EffectBadge(
                "기절 · 손실 면역" if main_boss else STUN_IMMUNITY_LABEL,
                "본체는 기절과 손패 손실의 영향을 받지 않습니다." if main_boss else
                "기절 효과를 막습니다. 기절을 부여하는 공격의 피해는 그대로 받습니다.",
                True,
            ))
        if battle.final_boss and unit is battle.final_boss.boss:
            boss = battle.final_boss
            if boss.stage == 2 and any(
                ally.alive and ally.unit_id == BASILEUS_ID for ally in boss.enemies[1:]
            ):
                badges.append(EffectBadge("바실리우스 결계", "본체가 받는 피해가 99.99% 감소합니다.", True))
            badges.extend(
                EffectBadge(f"{name} {turns}턴", description, True)
                for name, description, turns in boss.active_support_effects(battle.round)
            )
        return badges

    @staticmethod
    def _layout_effect_badges(
        badges: list[EffectBadge], left: int, top: int, max_width: int, *,
        row_step: int = 26, direction: int = -1, badge_height: int = 22,
    ) -> list[tuple[EffectBadge, tuple[int, int, int, int]]]:
        placements = []
        x, row = left, 0
        for badge in badges:
            width = min(max_width, max(64, 14 + len(badge.title) * 8))
            if x > left and x + width > left + max_width:
                x, row = left, row + 1
            y = top + direction * row * row_step
            placements.append((badge, (x, y - badge_height // 2, x + width, y + badge_height // 2)))
            x += width + 5
        return placements

    @staticmethod
    def _enemy_effect_layout(
        battle: Battle, enemy: Enemy, x: int, foot_y: int, scale: float,
        badges: list[EffectBadge],
    ) -> EffectBadgeLayout:
        if battle.final_boss and enemy is battle.final_boss.boss:
            _, _, hud_width = BattleScreen._final_boss_hud_geometry(battle)
            return EffectBadgeLayout(
                round(x - hud_width / 2) + 12, foot_y - 110, hud_width - 24,
                direction=-1, row_step=19, badge_height=18,
            )
        width = 300
        left = min(DESIGN_WIDTH - width - 12, max(12, round(x - width / 2)))
        top = round(foot_y - 91 * scale)
        rows = len({rect[1] for _, rect in BattleScreen._layout_effect_badges(
            badges, 0, 0, width,
        )})
        top = max(top, 23 + max(0, rows - 1) * 26)
        return EffectBadgeLayout(left, top, width)

    def _draw_effect_badges(
        self, badges: list[EffectBadge], left: int, top: int, max_width: int, *,
        direction: int = -1, row_step: int = 26, badge_height: int = 22,
    ) -> None:
        for badge, rect in self._layout_effect_badges(
            badges, left, top, max_width, direction=direction,
            row_step=row_step, badge_height=badge_height,
        ):
            x1, y1, x2, y2 = rect
            fill = BUFF_FILL if badge.beneficial else DEBUFF_FILL
            border = BLUE if badge.beneficial else fill
            self.panel(x1, y1, x2 - x1, y2 - y1, fill, border)
            self.text((x1 + x2) / 2, (y1 + y2) / 2, badge.title, 11,
                      BUFF_TEXT if badge.beneficial else TEXT, centered=True)
            self.keyword_tooltips.append((rect, badge.title, badge.description))

    def _draw_keyword_tooltip(self) -> None:
        mouse_x, mouse_y = self.mouse_position
        hovered = next(
            (item for item in reversed(self.keyword_tooltips) if self._inside(mouse_x, mouse_y, item[0])),
            None,
        )
        if not hovered:
            return
        _, title, description = hovered
        lines = [
            line
            for paragraph in description.splitlines()
            for line in (textwrap.wrap(paragraph, width=22) or [paragraph])
        ] or [description]
        width = 310
        height = 48 + len(lines) * 19
        x = min(max(12, mouse_x + 16), DESIGN_WIDTH - width - 12)
        y = min(max(12, mouse_y + 18), DESIGN_HEIGHT - height - 12)
        self.panel(x, y, width, height, (18, 24, 37), GOLD)
        self.text(x + 20, y + height - 19, title, 16, GOLD)
        for index, line in enumerate(lines):
            self.text(x + 20, y + height - 39 - index * 18, line, 15, TEXT)

    def _draw_relic_slot(self, relic_id: str, x: int, y: int, *, show_name: bool = False) -> None:
        relic = RELIC_BY_ID.get(relic_id)
        if relic is None:
            return
        width, height = (156 if show_name else 50), 58
        bounds = (x, y, x + width, y + height)
        hovered = self._inside(*self.mouse_position, bounds)
        self.panel(x, y, width, height, (18, 24, 37), GOLD if hovered else (115, 94, 66))
        self.image(self.relic_icons[relic_id], x + 25, y + height // 2, 50, 50)
        if show_name:
            self.text(x + 52, y + height // 2, relic.name, 15, TEXT)
        self.keyword_tooltips.append((bounds, relic.name, relic.description))

    def _advance_turn_focus(self, battle: Battle, now: float) -> None:
        elapsed = max(0.0, min(0.05, now - self.turn_focus_last_at))
        self.turn_focus_last_at = now
        progress_delta = elapsed / TURN_FOCUS_ANIMATION_DURATION
        for hero in battle.party:
            progress = self.turn_focus_progress.get(hero.unit_id, 0.0)
            if hero is battle.active:
                progress = min(1.0, progress + progress_delta)
            else:
                progress = max(0.0, progress - progress_delta)
            self.turn_focus_progress[hero.unit_id] = progress

    @staticmethod
    def _card_motion_value(motion: CardMotion, now: float) -> tuple[float, float, float, float]:
        progress = max(0.0, min(1.0, (now - motion.started_at) / CARD_ANIMATION_DURATION))
        eased = 1.0 - (1.0 - progress) ** 3
        center_x = motion.start_x + (motion.end_x - motion.start_x) * eased
        center_y = motion.start_y + (motion.end_y - motion.start_y) * eased
        scale = motion.start_scale + (motion.end_scale - motion.start_scale) * eased
        return center_x, center_y, scale, progress

    @staticmethod
    def _hand_positions(battle: Battle) -> tuple[tuple[int, int], ...]:
        return FINAL_BOSS_CARD_POSITIONS if battle.final_boss else CARD_POSITIONS

    @staticmethod
    def _rest_rect(battle: Battle) -> tuple[int, int, int, int]:
        return FINAL_BOSS_REST_RECT if battle.final_boss else REST_RECT

    @staticmethod
    def _rest_available(battle: Battle) -> bool:
        return battle.encounter_id != "tutorial" or battle.round >= 4

    @staticmethod
    def _selected_card_center(battle: Battle) -> tuple[int, int]:
        return FINAL_BOSS_CARD_TARGET_CENTER if battle.final_boss else CARD_TARGET_CENTER

    def _make_returning_motion(
        self, battle: Battle, motion: CardMotion, now: float
    ) -> CardMotion:
        center_x, center_y, scale, _ = self._card_motion_value(motion, now)
        slot_x, slot_y = self._hand_positions(battle)[motion.slot_index]
        return CardMotion(
            hero_id=motion.hero_id,
            card=motion.card,
            slot_index=motion.slot_index,
            start_x=center_x,
            start_y=center_y,
            end_x=slot_x + CARD_W / 2,
            end_y=slot_y + CARD_H / 2,
            start_scale=scale,
            end_scale=1.0,
            started_at=now,
        )

    def _sync_selected_card_motion(self, battle: Battle, now: float) -> None:
        self.returning_card_motions = {
            key: motion
            for key, motion in self.returning_card_motions.items()
            if now - motion.started_at < CARD_ANIMATION_DURATION
        }
        if battle.phase != "player":
            self.selected_card_key = None
            self.selected_card_motion = None
            self.returning_card_motions.clear()
            return

        hero = battle.active
        card = battle.selected_card
        selected_key = (hero.unit_id, id(card)) if hero and card else None
        if selected_key == self.selected_card_key:
            return
        if selected_key is not None or self.selected_card_key is not None:
            self.sfx_events.append("card_swap")

        if self.selected_card_key and self.selected_card_motion:
            old_key = self.selected_card_key
            self.returning_card_motions[old_key] = self._make_returning_motion(
                battle, self.selected_card_motion, now
            )

        self.selected_card_key = selected_key
        self.selected_card_motion = None
        if not hero or not card or card not in hero.hand:
            return

        slot_index = hero.hand.index(card)
        slot_x, slot_y = self._hand_positions(battle)[slot_index]
        returning_motion = self.returning_card_motions.pop(selected_key, None)
        if returning_motion:
            start_x, start_y, start_scale, _ = self._card_motion_value(returning_motion, now)
        else:
            hover_progress = self.card_hover_progress.get(slot_index, 0.0)
            hover_eased = hover_progress * hover_progress * (3.0 - 2.0 * hover_progress)
            start_x = slot_x + CARD_W / 2
            start_y = slot_y + CARD_H / 2 + CARD_HOVER_LIFT * hover_eased
            start_scale = 1.0 + CARD_HOVER_SCALE * hover_eased
        target_x, target_y = self._selected_card_center(battle)
        self.selected_card_motion = CardMotion(
            hero_id=hero.unit_id,
            card=card,
            slot_index=slot_index,
            start_x=start_x,
            start_y=start_y,
            end_x=target_x,
            end_y=target_y,
            start_scale=start_scale,
            end_scale=CARD_TARGET_SCALE,
            started_at=now,
        )

    @staticmethod
    def _card_power_label(card: SkillCard) -> str:
        if card.ultimate_owner_id:
            return "궁극 · 즉시 발동"
        count = f"{card.hit_count}회" if card.hit_count > 1 else "홀드" if card.hold_to_judge else "1회"
        return f"×{card.power:.2f} · {count} · {card.short_effect()}"

    @staticmethod
    def _card_description_lines(card: SkillCard) -> list[str]:
        return card.description.splitlines() or [card.description]

    def _draw_card_description(
        self, card: SkillCard, center_x: float, center_y: float, width: int, height: int,
        *, now: float | None = None, lines: list[str] | None = None,
    ) -> None:
        paragraphs = tuple(lines if lines is not None else self._card_description_lines(card))
        content_scale = height / 188
        size = max(9, round(11 * content_scale))
        font_size = max(9, round(size * 0.76))
        font = self._font("ui", font_size).font

        render_scale = min(SCALE_X, SCALE_Y)
        screen_width = width * render_scale
        screen_height = height * render_scale
        max_width = max(1, round(screen_width * 0.70))
        measured_width, measured_height = c_int(), c_int()

        def measure(value: str) -> int:
            if p2d.TTF_SizeUTF8(font, value.encode("utf-8"), byref(measured_width), byref(measured_height)) < 0:
                return len(value) * font_size
            return measured_width.value

        layout_key = (paragraphs, size, max_width)
        wrapped = self.card_description_layouts.get(layout_key)
        if wrapped is None:
            wrapped = wrap_card_lines(paragraphs, max_width, measure)
            self.card_description_layouts[layout_key] = wrapped
        measure("가")
        glyph_height = max(1, measured_height.value)
        line_step = max(glyph_height + 2, round(14 * content_scale * render_scale))

        screen_bottom = center_y * SCALE_Y - screen_height / 2
        lower = screen_bottom + screen_height * 0.18
        upper = screen_bottom + screen_height * 0.385
        viewport_height = upper - lower
        content_height = glyph_height + (len(wrapped) - 1) * line_step
        current = time.monotonic() if now is None else now
        scroll_key = (id(card), paragraphs)
        started = self.card_description_scroll_since.setdefault(scroll_key, current)
        offset = card_scroll_offset(content_height, viewport_height, current - started)
        first_y = upper - max(0.0, (viewport_height - content_height) / 2) - glyph_height / 2 + offset

        renderer = p2d.pico2d.renderer
        clip = p2d.SDL_Rect(
            round(center_x * SCALE_X - max_width / 2), HEIGHT - round(upper),
            max_width, max(1, round(viewport_height)),
        )
        p2d.SDL_RenderSetClipRect(renderer, clip)
        try:
            for index, line in enumerate(wrapped):
                line_y = first_y - index * line_step
                if line and lower - glyph_height < line_y < upper + glyph_height:
                    self.text(center_x, line_y / SCALE_Y, line, size, TEXT, centered=True)
        finally:
            p2d.SDL_RenderSetClipRect(renderer, None)

    @staticmethod
    def _draw_face_crop(
        sprite: p2d.Image, crop: tuple[int, int, int, int],
        x: float, y: float, max_pixel_width: float, max_pixel_height: float,
    ) -> None:
        left, top, width, height = crop
        scale = min(max_pixel_width / width, max_pixel_height / height)
        sprite.clip_draw(
            left, sprite.h - top - height, width, height,
            round(x * SCALE_X), round(y * SCALE_Y),
            max(1, round(width * scale)), max(1, round(height * scale)),
        )

    def _draw_card_illustration(
        self,
        character_id: str,
        card: SkillCard,
        center_x: float,
        center_y: float,
        draw_w: int,
        draw_h: int,
    ) -> None:
        visual_bottom = center_y - draw_h / 2
        if card.source_enemy_id in ENEMY_FACE_CROPS:
            sprite = self.enemy_sprites[card.source_enemy_id].image
            scale = min(SCALE_X, SCALE_Y)
            self._draw_face_crop(
                sprite, ENEMY_FACE_CROPS[card.source_enemy_id], center_x, visual_bottom + draw_h * 0.615,
                draw_w * 0.82 * scale, draw_h * 0.38 * scale,
            )
            return
        illustration = self.card_illustrations.get((character_id, card.name))
        if not illustration:
            illustration = self.common_card_illustrations.get(card.name)
        if not illustration:
            return
        art_width = round(draw_w * 0.88)
        art_height = round(draw_h * 0.46)
        art_center_y = visual_bottom + draw_h * 0.61
        self.image(illustration, center_x, art_center_y, art_width, art_height)

    def _draw_card_title(
        self, x: float, y: float, card: SkillCard, size: int, color: tuple[int, int, int],
    ) -> None:
        if not card.source_enemy_id:
            stroke = self._text_image(card.name, INK, size, outline=1, font_role="heading")
            stroke.draw(x * SCALE_X, y * SCALE_Y)
        self.text(x, y, card.name, size, color, centered=True, font_role="heading")

    def _draw_ultimate_card_glow(
        self, card: SkillCard, center_x: float, center_y: float, width: int, height: int,
    ) -> None:
        if not card.ultimate_owner_id:
            return
        halo = self.ultimate_card_halo
        self.image(
            halo, center_x, center_y,
            round(width * halo.w / ULTIMATE_HALO_INNER_SIZE[0]),
            round(height * halo.h / ULTIMATE_HALO_INNER_SIZE[1]),
        )

    def _draw_skill_card_face(
        self,
        hero: PlayerCharacter,
        card: SkillCard,
        center_x: float,
        center_y: float,
        visual_scale: float,
    ) -> None:
        draw_w = max(2, round(CARD_W * visual_scale))
        draw_h = max(2, round(CARD_H * visual_scale))
        self._draw_ultimate_card_glow(card, center_x, center_y, draw_w, draw_h)
        self._draw_card_rect(
            center_x,
            center_y,
            draw_w,
            draw_h,
            (31, 37, 50),
            inset=round(CARD_BACKGROUND_INSET * visual_scale),
        )
        self._draw_card_illustration(hero.unit_id, card, center_x, center_y, draw_w, draw_h)
        content_scale = visual_scale * CARD_LAYOUT_SCALE
        visual_bottom = center_y - draw_h / 2
        self._draw_card_title(
            center_x,
            visual_bottom + draw_h - 22 * content_scale,
            card,
            max(10, round(14 * content_scale)),
            hero.accent,
        )
        self._draw_card_description(card, center_x, center_y, draw_w, draw_h)
        self.text(
            center_x,
            visual_bottom + 20 * content_scale,
            self._card_power_label(card),
            max(9, round(10 * content_scale)),
            MINT if card.status_key or card.effect_key else MUTED,
            centered=True,
        )
        self.image(self.card_frames[hero.unit_id], center_x, center_y, draw_w, draw_h)

    def _draw_returning_card_motions(self, battle: Battle, now: float) -> None:
        heroes = {hero.unit_id: hero for hero in battle.party}
        for motion in self.returning_card_motions.values():
            hero = heroes.get(motion.hero_id)
            if not hero:
                continue
            center_x, center_y, visual_scale, _ = self._card_motion_value(motion, now)
            self._draw_skill_card_face(hero, motion.card, center_x, center_y, visual_scale)

    def _sync_order_scroll(self, battle: Battle) -> int:
        visible_width = ORDER_LIST_RIGHT - ORDER_LIST_LEFT
        content_width = len(battle.order) * ORDER_ITEM_STEP - ORDER_ITEM_GAP
        maximum = max(0, content_width - visible_width)
        current = None
        if battle.phase != "round_intro" and 0 <= battle.order_index < len(battle.order):
            current = battle.order[battle.order_index]
        # Each action has its own entry, including consecutive actions by the same unit.
        if current is not self.order_focus_entry:
            self.order_focus_entry = current
            self.order_scroll_x = battle.order_index * ORDER_ITEM_STEP if current else 0
            self.order_drag_x = None
        self.order_scroll_x = min(maximum, self.order_scroll_x)
        return maximum

    def _draw_order(self, battle: Battle, now: float) -> None:
        left, bottom, right, top = ORDER_BOX
        maximum = self._sync_order_scroll(battle)
        middle = (bottom + top) // 2
        self.image_stretched(self.order_rail, left, bottom, right - left, top - bottom)
        self.text(left + 66, middle, battle.round_label, 24, GOLD, centered=True)
        self.line(left + 109, bottom + 18, left + 109, top - 18, (115, 93, 63))
        boss_actions = battle.final_boss.boss.actions_per_round if battle.final_boss else 0
        if battle.encounter_id == "floor2_boss" and battle.round == 1:
            boss_actions = 2
        self.text(192, middle + (10 if boss_actions else 0), "행동 순서", 18, TEXT, centered=True)
        if boss_actions:
            self.text(192, middle - 14, f"보스 {boss_actions}회 행동", 13, CORAL, centered=True)

        lane_width = ORDER_LIST_RIGHT - ORDER_LIST_LEFT
        clip = p2d.SDL_Rect(
            round(ORDER_LIST_LEFT * SCALE_X), HEIGHT - round(top * SCALE_Y),
            round(ORDER_LIST_RIGHT * SCALE_X) - round(ORDER_LIST_LEFT * SCALE_X),
            round(top * SCALE_Y) - round(bottom * SCALE_Y),
        )
        renderer = p2d.pico2d.renderer
        intro = battle.phase == "round_intro"
        slide = 1.0
        if intro:
            elapsed = now - (battle.round_intro_until - battle.ROUND_INTRO_DURATION)
            progress = min(1.0, max(0.0, (elapsed - 0.10) / ORDER_SLIDE_DURATION))
            slide = progress * progress * (3 - 2 * progress)
        p2d.SDL_RenderSetClipRect(renderer, clip)
        try:
            for index, entry in enumerate(battle.order):
                slot = index
                y = middle - ORDER_ITEM_HEIGHT // 2
                if slide < 1 and entry.previous_index is not None:
                    distance = entry.previous_index - index
                    slot += distance * (1 - slide)
                    if distance:
                        y += round((8 if distance > 0 else -8) * 4 * slide * (1 - slide))
                x = ORDER_LIST_LEFT + round(slot * ORDER_ITEM_STEP) - self.order_scroll_x
                if x < ORDER_LIST_RIGHT and x + ORDER_ITEM_WIDTH > ORDER_LIST_LEFT:
                    active = entry is self.order_focus_entry and battle.phase not in ("victory", "defeat")
                    acted = index < battle.order_index and not intro
                    self._draw_order_entry(entry, x, y, active, intro, acted)
        finally:
            p2d.SDL_RenderSetClipRect(renderer, None)

        if maximum:
            thumb_w = round(lane_width * lane_width / (lane_width + maximum))
            thumb_x = ORDER_LIST_LEFT + round(self.order_scroll_x / maximum * (lane_width - thumb_w))
            self.rect(ORDER_LIST_LEFT, bottom + 7, lane_width, 2, LINE)
            self.rect(thumb_x, bottom + 7, thumb_w, 2, (168, 143, 98))

    def _draw_order_portrait(self, actor: Combatant, x: int, y: int, acted: bool) -> None:
        if actor.side == "player":
            sprite = self.portraits[actor.unit_id]
            crop = ALLY_FACE_CROPS[actor.unit_id]
        else:
            sprite = self.enemy_sprites[actor.sprite_id].image
            crop = ENEMY_FACE_CROPS[actor.sprite_id]
        if not actor.alive:
            sprite = self.defeat_sprites[actor.sprite_id if isinstance(actor, Enemy) else actor.unit_id]
        if acted:
            sprite.opacify(0.57)
        try:
            self._draw_face_crop(sprite, crop, x, y, 53 * SCALE_X, 40 * SCALE_Y)
        finally:
            if acted:
                sprite.opacify(1.0)

    def _draw_order_entry(self, entry: TurnEntry, x: int, y: int, active: bool, intro: bool, acted: bool) -> None:
        actor = entry.actor
        w, h = ORDER_ITEM_WIDTH, ORDER_ITEM_HEIGHT
        self.image_stretched(self.order_plate, x, y, w, h)
        if active:
            corners = (
                (5, 1), (w - 5, 1), (w - 1, 5), (w - 1, h - 5),
                (w - 5, h - 1), (5, h - 1), (1, h - 5), (1, 5),
            )
            for (ax, ay), (bx, by) in zip(corners, corners[1:] + corners[:1]):
                self.line(x + ax, y + ay, x + bx, y + by, GOLD)
            marker_x, marker_y = x + w // 2, y + h + 4
            for offset in range(-4, 5):
                span = 4 - abs(offset)
                self.line(marker_x - span, marker_y + offset, marker_x + span, marker_y + offset, GOLD)
        self._draw_order_portrait(actor, x + 35, y + h // 2, acted)
        accent = MINT if actor.side == "player" else CORAL
        self.line(x + 63, y + 9, x + 63, y + h - 9, MUTED if acted or not actor.alive else accent)
        label = actor.name.split(" · ", 1)[0]
        if entry.actions_this_round > 1:
            label += f" {entry.action_number}/{entry.actions_this_round}"
        if entry.extra_action:
            label += " +1"
        name_color = MUTED if acted or not actor.alive else GOLD if active else TEXT
        name_size = 16
        while name_size > 12 and self._text_image(label, name_color, name_size).w > (w - 79) * SCALE_X:
            name_size -= 1
        self.text(x + 70, y + 34, label, name_size, name_color)
        if not actor.alive:
            self.text(x + 70, y + 14, "DOWN", 13, MUTED)
            return
        speed_text = f"SPD {entry.speed}"
        speed_color = MUTED
        if intro and entry.previous_speed is not None and entry.previous_speed != entry.speed:
            speed_text = f"SPD {entry.previous_speed}→{entry.speed}"
            speed_color = MINT if entry.speed > entry.previous_speed else CORAL
        self.text(x + 70, y + 14, speed_text, 13, speed_color)
        self.text(x + w - 17, y + 14, f"d{entry.die}", 13, GOLD if active else MUTED, centered=True)

    @staticmethod
    def _speed_label(battle: Battle, unit: Combatant) -> str:
        current = battle.effective_speed(unit)
        upcoming = battle.effective_speed(unit, next_round=True)
        return str(current) if current == upcoming else f"{current}→{upcoming}"

    def _draw_battlefield(self, battle: Battle, now: float, floor_number: int = 1) -> None:
        left, bottom, right, field_top = BATTLEFIELD
        self.rect(left, bottom, right - left, field_top - bottom, (54, 66, 86), filled=False)
        stage_title = battle.final_boss.title if battle.final_boss else f"{floor_number}층 · 전투"
        self.text(48, field_top - 20, stage_title, 16, MUTED, font_role="heading")
        self.line(270, 187, 1170, 187, (44, 57, 77))

        self.party_display_positions = self._party_display_positions(battle)
        for hero in battle.party:
            hero_x, hero_y = self.party_display_positions[hero.unit_id]
            self._draw_hero(hero, hero_x, hero_y, battle, now)
        enemies = battle.enemies
        if not battle.final_boss and len(enemies) >= 3:
            enemies = enemies[1:] + enemies[:1]
        if battle.phase == "boss_final_clear":
            enemies = []
        elif battle.phase == "boss_roar" and battle.final_boss and (
            now - battle.final_boss.started_at < ROAR_BACKGROUND_START_FRAME / ROAR_FPS
        ):
            enemies = [battle.final_boss.boss, *battle.final_boss.phase_one_supports]
        for enemy in enemies:
            self._draw_enemy(enemy, battle, now)
        self._draw_final_support_transform(battle, now)
        if battle.active:
            active_hero = next(
                (hero for hero in battle.party if hero.unit_id == battle.active.unit_id),
                None,
            )
            if active_hero and self.turn_focus_progress.get(active_hero.unit_id, 0.0) >= 0.82:
                self._draw_active_hero_stats(active_hero, battle)
        self._draw_player_attack_sprite(battle, now)
        self._draw_defense_effect(battle, now)
        self._draw_attack_effect(battle, now)

        if battle.phase == "enemy_skill_reveal":
            self._draw_enemy_skill_reveal(battle, now)
            self._draw_incoming_target_arrow(battle)
        elif battle.phase in ("attack_timing", "defense_timing", "hold_wait", "hold_timing", "multi_hit_pause"):
            self._draw_timing(battle, now)
            if battle.phase == "multi_hit_pause":
                self._draw_result(battle, now)
            if battle.incoming_target:
                self._draw_incoming_target_arrow(battle)
        elif battle.phase == "result":
            self._draw_result(battle, now)
        elif battle.phase == "self_destruct" and battle.result_target_id and battle.self_destruct_sound_played:
            self._draw_result(battle, now)
        elif battle.phase == "boss_false_victory":
            self._draw_end_card("전투 승리", "기계 백조를 쓰러뜨렸습니다.", True)
            x1, y1, x2, y2 = BOSS_VICTORY_CONFIRM
            self.panel(x1, y1, x2 - x1, y2 - y1, PANEL_LIGHT, GOLD)
            self.text((x1 + x2) // 2, (y1 + y2) // 2, "확인", 18, GOLD, centered=True)
        elif battle.phase == "boss_final_clear":
            self.panel(370, 376, 700, 245, (26, 32, 47), GOLD)
            self.text(720, 551, "최종 보스를 완전히 클리어하였습니다!", 27, GOLD, centered=True)
            x1, y1, x2, y2 = FINAL_CLEAR_CONFIRM
            self.panel(x1, y1, x2 - x1, y2 - y1, PANEL_LIGHT, GOLD)
            self.text((x1 + x2) // 2, (y1 + y2) // 2, "확인", 19, GOLD, centered=True)
        elif battle.phase == "victory":
            message = "기계 백조를 쓰러뜨렸습니다." if battle.final_boss else f"{floor_number}층 맵으로 돌아갑니다."
            self._draw_end_card("전투 승리", message, True)
        elif battle.phase == "player" and battle.selected_card:
            target = self._focused_enemy(battle)
            if target:
                target_x, target_y = self._enemy_target_position(battle, target)
                sprite = self._formation_sprite(battle, target)
                main = battle.final_boss and target is battle.final_boss.boss
                offset = 105 if main else max(100, sprite.half_width + 10)
                self._draw_target_arrow(target_x - offset, target_y)

    def _draw_selected_target_card(self, battle: Battle, now: float) -> None:
        hero = battle.active
        card = battle.selected_card
        motion = self.selected_card_motion
        if not hero or not card:
            return
        if motion and motion.card is card and motion.hero_id == hero.unit_id:
            center_x, center_y, visual_scale, _ = self._card_motion_value(motion, now)
        else:
            center_x, center_y = self._selected_card_center(battle)
            visual_scale = CARD_TARGET_SCALE
        self._draw_skill_card_face(hero, card, center_x, center_y, visual_scale)

    def _draw_unit_body(
        self, unit: Combatant, sprite: p2d.Image, x: int, y: int, width: int, height: int,
        now: float, *, hidden: bool = False, trembles_on_defeat: bool = False,
        idle_stretch: int = 0,
    ) -> bool:
        if not unit.alive:
            pose = self.unit_poses.get(unit.unit_id)
            sprite_id = unit.sprite_id if isinstance(unit, Enemy) else unit.unit_id
            return pose is not None and pose.draw_defeat(self.defeat_sprites[sprite_id], now, trembles_on_defeat)

        scale = min(SCALE_X, SCALE_Y)
        pose = UnitSpritePose(round(x * SCALE_X), round(y * SCALE_Y), round(width * scale), round(height * scale))
        # Change height by an even number of screen pixels so the lower edge stays fixed.
        stretch_pixels = 2 * round(idle_stretch * scale / 2)
        pose.y += stretch_pixels // 2
        pose.height += stretch_pixels
        self.unit_poses[unit.unit_id] = pose
        if not hidden:
            sprite.draw(pose.x, pose.y, pose.width, pose.height)
        return True

    @staticmethod
    def _idle_stretch(battle: Battle, unit: Combatant, now: float) -> int:
        if battle.final_boss or not unit.alive:
            return 0
        effect = battle.attack_effect
        if effect and effect.source_id == unit.unit_id and 0 <= now - effect.started_at < ATTACK_SPRITE_DURATION:
            return 0
        phase = sum((index + 1) * ord(char) for index, char in enumerate(unit.unit_id)) * 0.19
        return round(3 * math.sin(now * math.tau / 2.7 + phase))

    def _draw_hero(
        self, hero: PlayerCharacter, x: int, y: int, battle: Battle, now: float
    ) -> None:
        active = hero is battle.active
        border = GOLD if active else hero.accent
        glow = (34, 42, 57) if not active else (55, 51, 42)
        display_x, display_y, visual_scale = self._hero_visual_position(hero, x, y, battle)
        radius = round(60 * visual_scale)
        self.circle(display_x, display_y, radius, glow, filled=True)
        if hero.alive:
            self.circle(display_x, display_y, radius, border, filled=False)
        if not self._draw_unit_body(
            hero, self.portraits[hero.unit_id], display_x, display_y,
            round(110 * visual_scale), round(165 * visual_scale), now,
            hidden=self._is_attack_sprite_playing(battle, hero, now),
            idle_stretch=self._idle_stretch(battle, hero, now),
        ):
            self.circle(display_x, display_y, 40, (70, 75, 86), filled=True)
            self.text(display_x, display_y, "DOWN", 14, MUTED, centered=True)
        if not active:
            info_x = 115
            self.text(info_x, display_y + 52, hero.name, 14, border, centered=True)
            self._bar(info_x - 50, display_y + 32, 100, 6, hero.hp / hero.max_hp, hero.accent)
            self.text(
                info_x,
                display_y + 13,
                f"HP {hero.hp}/{hero.max_hp}",
                10,
                MUTED,
                centered=True,
            )
            self.text(
                info_x,
                display_y - 5,
                f"ATK {round(battle.effective_attack(hero))} · SPD {self._speed_label(battle, hero)}",
                9,
                MUTED,
                centered=True,
            )
            self._draw_effect_badges(self._effect_badges(battle, hero), 14, display_y - 34, 158)

    @staticmethod
    def _is_attack_sprite_playing(battle: Battle, hero: PlayerCharacter, now: float) -> bool:
        effect = battle.attack_effect
        return bool(
            effect
            and effect.source_side == "player"
            and effect.source_id == hero.unit_id
            and 0 <= now - effect.started_at < ATTACK_SPRITE_DURATION
        )

    @staticmethod
    def _party_slot(battle: Battle, index: int) -> tuple[int, int]:
        x, y = PARTY_POSITIONS[min(index, len(PARTY_POSITIONS) - 1)]
        return (FINAL_BOSS_PARTY_COLUMN_X if battle.final_boss else x), y

    def _party_display_positions(self, battle: Battle) -> dict[str, tuple[int, int]]:
        if battle.final_boss:
            return {hero.unit_id: self._party_slot(battle, index) for index, hero in enumerate(battle.party)}
        if battle.active and battle.active.side == "player":
            positions = {
                hero.unit_id: PARTY_POSITIONS[min(index, len(PARTY_POSITIONS) - 1)]
                for index, hero in enumerate(battle.party)
            }
            self.last_player_party_positions = positions.copy()
            return positions

        party_ids = {hero.unit_id for hero in battle.party}
        if party_ids and party_ids.issubset(self.last_player_party_positions):
            return {
                hero.unit_id: self.last_player_party_positions[hero.unit_id]
                for hero in battle.party
            }

        return {
            hero.unit_id: PARTY_POSITIONS[min(index, len(PARTY_POSITIONS) - 1)]
            for index, hero in enumerate(battle.party)
        }

    def _hero_visual_position(
        self, hero: PlayerCharacter, x: int, y: int, battle: Battle,
    ) -> tuple[int, int, float]:
        focus_progress = max(0.0, min(1.0, self.turn_focus_progress.get(hero.unit_id, 0.0)))
        focus_x, focus_y = FINAL_BOSS_PARTY_FOCUS if battle.final_boss else TURN_FOCUS_CENTER
        move_progress = min(1.0, focus_progress / 0.48)
        move_eased = 1.0 - (1.0 - move_progress) ** 3
        zoom_progress = max(0.0, min(1.0, (focus_progress - 0.48) / 0.52))
        zoom_eased = zoom_progress * zoom_progress * (3.0 - 2.0 * zoom_progress)
        display_x = round(x + (focus_x - x) * move_eased)
        display_y = round(y + (focus_y - y) * zoom_eased)
        focus_scale = FINAL_BOSS_PARTY_FOCUS_SCALE if battle.final_boss else TURN_FOCUS_SCALE
        visual_scale = 1.0 + (focus_scale - 1.0) * zoom_eased
        return display_x, display_y, visual_scale

    def _draw_active_hero_stats(self, hero: PlayerCharacter, battle: Battle) -> None:
        hero_index = battle.party.index(hero)
        base_x, base_y = self._party_slot(battle, hero_index)
        display_x, display_y, visual_scale = self._hero_visual_position(hero, base_x, base_y, battle)
        portrait_bottom = display_y - 82.5 * visual_scale
        panel_top = round(portrait_bottom - 12)
        compact = battle.final_boss is not None
        base_height, panel_width = (94, 176) if compact else (116, 230)
        badges = self._effect_badges(battle, hero)
        rows = len({rect[1] for _, rect in self._layout_effect_badges(
            badges, 0, 0, panel_width - 18,
        )})
        panel_height = base_height + max(0, rows - 1) * 26
        left = display_x - panel_width // 2 + (10 if compact else 0)
        bottom = panel_top - panel_height
        self.panel(left, bottom, panel_width, panel_height, (18, 24, 37), hero.accent)
        self.text(display_x, panel_top - (12 if compact else 20), hero.name, 14 if compact else 17, hero.accent, centered=True)
        bar_margin = 27 if compact else 40
        self._bar(left + bar_margin, panel_top - (31 if compact else 45), panel_width - bar_margin * 2, 7 if compact else 8, hero.hp / hero.max_hp, hero.accent)
        self.text(display_x, panel_top - (43 if compact else 61), f"HP  {hero.hp} / {hero.max_hp}", 12 if compact else 14, TEXT, centered=True)
        self.text(
            display_x,
            panel_top - (57 if compact else 82),
            f"공격력  {round(battle.effective_attack(hero))}     속도  {self._speed_label(battle, hero)}",
            11 if compact else 14,
            MUTED,
            centered=True,
        )
        self._draw_effect_badges(
            badges, left + 9, panel_top - (80 if compact else 102), panel_width - 18,
        )

    def _draw_incoming_target_arrow(self, battle: Battle) -> None:
        target = battle.incoming_target
        if not target:
            return
        targets = battle.living_party if battle.incoming_skill and battle.incoming_skill.effect_key in ALL_PARTY_ATTACKS else (target,)
        for hero in targets:
            hero_x, hero_y = self.party_display_positions.get(
                hero.unit_id,
                self._party_slot(battle, battle.party.index(hero)),
            )
            display_x, display_y, visual_scale = self._hero_visual_position(hero, hero_x, hero_y, battle)
            arrow_center_x = round(display_x + 55 * visual_scale + 96)
            self.image_flipped_horizontally(self.target_arrow, arrow_center_x, display_y, 120, 108)

    def _draw_enemy(self, enemy: Enemy, battle: Battle, now: float) -> None:
        x, y = self._enemy_position(battle, enemy)
        sprite = self._formation_sprite(battle, enemy)
        scale = sprite.size_multiplier
        foot_y = y - sprite.foot_offset
        selected_target = enemy.unit_id == self.target_enemy_id and battle.phase == "player" and battle.selected_card
        target = selected_target or (
            enemy is battle.attack_target
            and battle.phase in ("attack_timing", "hold_wait", "hold_timing", "multi_hit_pause", "result")
        )
        target = target or (enemy is battle.incoming_source and battle.phase == "enemy_skill_reveal")
        boss = battle.final_boss
        main = boss and enemy is boss.boss
        if main and battle.phase == "boss_final_death":
            self._draw_final_boss_death(battle, now, x, foot_y, sprite)
            return
        marker_x, marker_y = self._enemy_target_position(battle, enemy)
        if enemy.alive and target and not main:
            self.circle(marker_x, marker_y, 65 * scale, GOLD)
        if main and self._draw_boss_transition(battle, now, x, foot_y, sprite):
            return
        layered_qliphoth = bool(main and boss.stage == 2)
        self_destructing = (
            battle.self_destruct_effect is not None
            and battle.self_destruct_effect.source_id == enemy.unit_id
            and now < battle.self_destruct_effect.ends_at
        )
        if self_destructing or (not enemy.alive and enemy.unit_id in battle.self_destructed_ids):
            self._draw_self_destruct(battle, enemy, now, x, foot_y, sprite)
            if not enemy.alive:
                self.text(marker_x, marker_y, "DOWN", 14, MUTED, centered=True)
        elif layered_qliphoth and not enemy.alive:
            # Keep the last standing pose during the hit result. The dedicated
            # final-death animation takes over when that result has finished.
            if enemy.unit_id not in self.unit_poses:
                display_scale = min(SCALE_X, SCALE_Y)
                self.unit_poses[enemy.unit_id] = UnitSpritePose(
                    round(x * SCALE_X), round((foot_y + sprite.height / 2) * SCALE_Y),
                    round(sprite.width * display_scale), round(sprite.height * display_scale),
                )
            self._draw_qliphoth_wings(boss, enemy, now)
        else:
            if not self._draw_unit_body(
                enemy, sprite.image, x, foot_y + sprite.height // 2,
                sprite.width, sprite.height, now,
                hidden=layered_qliphoth,
                trembles_on_defeat=sprite.trembles_on_defeat,
                idle_stretch=self._idle_stretch(battle, enemy, now),
            ):
                self.circle(marker_x, marker_y, 40, (72, 68, 81), filled=True)
                self.text(marker_x, marker_y, "DOWN", 14, MUTED, centered=True)
            elif layered_qliphoth:
                self._draw_qliphoth_wings(boss, enemy, now)
        if main:
            x, foot_y, hud_width = self._final_boss_hud_geometry(battle)
            self.panel(x - hud_width // 2, 9, hud_width, foot_y - 9, INK, GOLD if target else LINE)
        elif boss:
            art_top, art_bottom = FINAL_BOSS_SUPPORT_ART_ROWS[enemy.sprite_id]
            visible_top = foot_y + sprite.height * (1 - art_top / sprite.image.h)
            foot_y += sprite.height * (1 - art_bottom / sprite.image.h)
            x -= 30  # Keep the name and bar beside the hand even when the wings extend behind a card.
        self.text(x, foot_y - 20 * scale, enemy.name, 18 * scale, GOLD if target and enemy.alive else TEXT, centered=True)
        bar_offset = 45 if scale > 1 else 41
        self._bar(x - 66 * scale, foot_y - bar_offset * scale, 132 * scale, 9 * scale, enemy.hp / enemy.max_hp, CORAL)
        stats = f"HP {enemy.hp}/{enemy.max_hp} · ATK {round(battle.effective_attack(enemy))} · SPD {self._speed_label(battle, enemy)}"
        stats_y = foot_y - (58 if main else 64) * scale
        self.text(x, stats_y, stats, 11 * scale, MUTED, centered=True)
        badges = self._effect_badges(battle, enemy)
        layout = self._enemy_effect_layout(battle, enemy, x, foot_y, scale, badges)
        self._draw_effect_badges(
            badges, layout.left, layout.top, layout.width,
            direction=layout.direction, row_step=layout.row_step,
            badge_height=layout.badge_height,
        )
        if boss:
            if main:
                trait_y = foot_y + 17
            else:
                trait_y = visible_top + 14 if enemy.alive else y + 32
            self._draw_final_enemy_trait(battle, enemy, x, trait_y)
        if enemy.alive and enemy.sprite_id == "heart":
            ratio = battle.HEART_DEFEAT_HEAL_RATIO
            label_y = foot_y + sprite.height + 16
            bounds = (x - 108, label_y - 12, x + 108, label_y + 12)
            self.panel(x - 108, label_y - 12, 216, 24, INK, (125, 75, 100))
            self.text(x, label_y, f"처치 시 적 동료 HP {ratio:.0%} 회복", 14, MINT, centered=True)
            self.keyword_tooltips.append((
                bounds, "헌신",
                f"쓰러질 때 살아 있는 적 동료가 각각 최대 체력의 {ratio:.0%}를 회복합니다.",
            ))
        if enemy.alive and enemy.sprite_id == "pawn":
            turns = battle.promotion_turns_left(enemy)
            label_y = foot_y + sprite.height + 16
            label = f"자폭까지 {turns}턴"
            bounds = (x - 63, label_y - 12, x + 63, label_y + 12)
            self.panel(x - 63, label_y - 12, 126, 24, INK, CORAL)
            self.text(x, label_y, label, 15, CORAL, centered=True)
            self.keyword_tooltips.append((
                bounds, label,
                f"{battle.PAWN_PROMOTION_ACTIONS}회 행동한 뒤 다음 턴에 프로모션을 사용해 자폭합니다.",
            ))

    def _draw_self_destruct(
        self, battle: Battle, enemy: Enemy, now: float, x: int, foot_y: int, sprite: EnemySprite,
    ) -> None:
        effect = battle.self_destruct_effect
        if effect is None or effect.source_id != enemy.unit_id:
            return
        if now >= effect.ends_at:
            return
        center_y = foot_y + sprite.height / 2
        if effect.skill_key == "promotion":
            hero = next((hero for hero in battle.party if hero.unit_id == effect.target_id), None)
            if hero:
                base_x, base_y = self.party_display_positions[hero.unit_id]
                destination_x, destination_y, _ = self._hero_visual_position(hero, base_x, base_y, battle)
            else:
                destination_x, destination_y = x, center_y
        else:
            destination_x, destination_y = x - 300, center_y
        if now < effect.blast_at:
            progress = max(0.0, min(1.0, (now - effect.started_at) / effect.move_duration))
            progress = 1 - (1 - progress) ** 3
            self.image(
                sprite.image,
                round(x + (destination_x - x) * progress),
                round(center_y + (destination_y - center_y) * progress),
                sprite.width, sprite.height,
            )
            return

        progress = max(0.0, min(1.0, (now - effect.blast_at) / effect.blast_duration))
        if progress >= 1:
            return
        if effect.skill_key == "promotion":
            image = self.self_destruct_boom
            final_size = max(240, round(sprite.width * 2.2))
        else:
            image = self.final_dark_boom
            final_size = round(DESIGN_HEIGHT * 1.35)
        size = round(final_size * (0.28 + 0.72 * (1 - (1 - progress) ** 2)))
        image.opacify(1 - progress ** 1.5)
        try:
            self.image(image, destination_x, destination_y, size, size)
        finally:
            image.opacify(1.0)

    def _draw_final_enemy_trait(self, battle: Battle, enemy: Enemy, x: int, y: int) -> None:
        boss = battle.final_boss
        if enemy is boss.boss and enemy.alive:
            reduction = sum(ally.alive for ally in boss.enemies[1:]) * 10
            label = f"서브 유닛 방호 {reduction}%"
            active_effects = boss.active_support_effects(battle.round)
            detail_lines = ["서브 유닛이 생존한 수에 비례해 본체의 받는 피해가 감소합니다."]
            if boss.stage == 2 and any(
                ally.alive and ally.unit_id == BASILEUS_ID for ally in boss.enemies[1:]
            ):
                detail_lines.append("바실리우스 생존: 본체가 받는 피해 99.99% 감소")
            detail_lines.extend(
                f"{name} ({turns}턴): {description}"
                for name, description, turns in active_effects
            )
            detail = "\n".join(detail_lines)
        elif enemy.alive and enemy.unit_id == BASILEUS_ID:
            label = f"자폭까지 {boss.fuse(battle.round)}턴"
            detail = "바실리우스가 생존하면 본체 피해가 99.99% 감소합니다. 베르사유는 모든 아군을 공격합니다."
        elif not enemy.alive and enemy.unit_id in boss.revive_at:
            label = f"부활까지 {max(0, boss.revive_at[enemy.unit_id] - battle.round)}턴"
            detail = "부활 턴이 시작되면 최대 체력으로 전장에 돌아옵니다."
        else:
            return
        width = max(138, len(label) * 12 + 16)
        buff = enemy is boss.boss and enemy.alive
        self.panel(x - width // 2, y - 12, width, 24, INK, BLUE if buff else CORAL)
        self.text(x, y, label, 13, BUFF_TEXT if buff else GOLD, centered=True)
        self.keyword_tooltips.append(((x - width // 2, y - 12, x + width // 2, y + 12), label, detail))

    def _draw_qliphoth_wings(self, boss, enemy: Enemy, now: float) -> None:
        pose = self.unit_poses[enemy.unit_id]
        source_width = self.qliphoth_body.w
        elapsed = max(0.0, now - boss.started_at - len(ROAR_FRAMES) / ROAR_FPS)
        swing = math.sin(math.tau * elapsed / 2.8)
        swing_progress = (swing + 1) / 2
        swing = 2 * swing_progress * swing_progress * (3 - 2 * swing_progress) - 1
        blend = min(1.0, elapsed / 0.45)
        blend = blend * blend * (3 - 2 * blend)
        left_scale = 1 + (0.11 + 1.11 * swing - 1) * blend
        right_scale = 1 + (0.11 - 1.11 * swing - 1) * blend
        wing_crest = abs(swing) * blend
        body_width = round(pose.width * (1 + 0.014 * wing_crest))
        body_height = round(pose.height * (1 + 0.014 * wing_crest))
        body_y = pose.y + round(3 * wing_crest)
        wing_angle = math.radians(4) * wing_crest
        inward_tilt = math.radians(10)
        left_fold_ease = min(1.0, max(0.0, -left_scale) / 0.35)
        left_fold_ease = left_fold_ease * left_fold_ease * (3 - 2 * left_fold_ease)
        left_angle = -wing_angle + (2 * wing_angle + inward_tilt) * left_fold_ease
        # Foreshorten the front wing as it folds inward so it passes below the core.
        right_fold = max(0.0, -right_scale)
        fold_ease = min(1.0, right_fold / 0.35)
        fold_ease = fold_ease * fold_ease * (3 - 2 * fold_ease)
        right_angle = wing_angle + inward_tilt * fold_ease
        right_height = 1 - fold_ease * (0.60 - 0.16 * right_fold * right_fold)

        def draw_wing(
            image: p2d.Image, pivot_x: int, pivot_y: int,
            horizontal_scale: float, angle: float, vertical_scale: float = 1.0,
        ) -> None:
            width = max(1, round(body_width * abs(horizontal_scale)))
            height = max(1, round(body_height * vertical_scale))
            signed_width = width if horizontal_scale >= 0 else -width
            offset_x = (pivot_x - source_width / 2) * signed_width / source_width
            pivot_y_ratio = (image.h / 2 - pivot_y) / image.h
            offset_y = pivot_y_ratio * height
            hinge_x = pose.x + (pivot_x - source_width / 2) * body_width / source_width
            hinge_y = body_y + pivot_y_ratio * body_height
            center_x = hinge_x - (offset_x * math.cos(angle) - offset_y * math.sin(angle))
            center_y = hinge_y - (offset_x * math.sin(angle) + offset_y * math.cos(angle))
            image.composite_draw(
                angle, "h" if horizontal_scale < 0 else "",
                round(center_x), round(center_y), width, height,
            )

        # Screen-left wing stays behind the body; screen-right wing passes in front.
        draw_wing(self.qliphoth_left_wing, 770, 555, left_scale, left_angle)
        self.qliphoth_body.draw(pose.x, body_y, body_width, body_height)
        self.qliphoth_core.opacify(0.12 + 0.16 * wing_crest)
        try:
            self.qliphoth_core.draw(
                pose.x, body_y, round(body_width * 1.035), round(body_height * 1.035),
            )
        finally:
            self.qliphoth_core.opacify(1.0)
        self.qliphoth_core.draw(pose.x, body_y, body_width, body_height)
        draw_wing(self.qliphoth_right_wing, 1058, 550, right_scale, right_angle, right_height)

    def _draw_final_support_transform(self, battle: Battle, now: float) -> None:
        if not battle.final_boss or battle.phase != "boss_roar":
            return
        elapsed = now - battle.final_boss.started_at - ROAR_BACKGROUND_START_FRAME / ROAR_FPS
        if elapsed < 0:
            return
        fade = min(1.0, max(0.0, (elapsed - 0.24) / 0.86))
        opacity = 1 - fade * fade * (3 - 2 * fade)
        if opacity <= 0:
            return
        width = 1750
        height = 620

        pillar = self.final_support_pillar
        pillar.opacify(opacity)
        try:
            for unit_id in (SERPENT_ID, BASILEUS_ID, BLADE_ID):
                unit = next((enemy for enemy in battle.enemies if enemy.unit_id == unit_id), None)
                if unit is None:
                    continue
                x, y = self._enemy_position(battle, unit)
                sprite = self._formation_sprite(battle, unit)
                foot = y - sprite.foot_offset
                # Keep the dedicated column's base at the unit's floor position,
                # even if the first-phase sprite has already collapsed.
                self.image(pillar, x, round(foot + height / 2), width, height)
        finally:
            pillar.opacify(1.0)

    def _draw_final_boss_death(
        self, battle: Battle, now: float, x: int, foot_y: int, sprite: EnemySprite,
    ) -> None:
        pose = self.unit_poses.get(battle.final_boss.boss.unit_id)
        if pose is None:
            scale = min(SCALE_X, SCALE_Y)
            pose = UnitSpritePose(
                round(x * SCALE_X), round((foot_y + sprite.height / 2) * SCALE_Y),
                round(sprite.width * scale), round(sprite.height * scale),
            )
        elapsed = max(0.0, now - battle.final_boss.started_at)
        absorb = min(1.0, elapsed / FINAL_DEATH_ABSORB_DURATION)
        absorb = absorb * absorb * (3 - 2 * absorb)
        core_x = pose.x + (818 - 1547 / 2) * pose.width / 1547
        core_y = pose.y + (1016 / 2 - 280) * pose.height / 1016
        core_width = pose.width * 180 / 1547 / SCALE_Y
        core_height = pose.height * 194 / 1016 / SCALE_Y
        size = max(0.015, 1 - 0.985 * absorb)
        angle = math.tau * 0.85 * absorb
        offset_x, offset_y = pose.x - core_x, pose.y - core_y
        center_x = core_x + size * (offset_x * math.cos(angle) - offset_y * math.sin(angle))
        center_y = core_y + size * (offset_x * math.sin(angle) + offset_y * math.cos(angle))
        flutter = math.sin(math.tau * elapsed / 1.4)

        if elapsed < FINAL_DEATH_ABSORB_DURATION:
            body_width = max(1, round(pose.width * size))
            body_height = max(1, round(pose.height * size))

            def layer(image: p2d.Image, width_scale: float = 1.0, hinge_x: int = 0) -> None:
                width = max(1, round(body_width * width_scale))
                center_offset = (hinge_x - 1547 / 2) * (body_width - width) / 1547 if hinge_x else 0
                draw_x = center_x + center_offset * math.cos(angle)
                draw_y = center_y + center_offset * math.sin(angle)
                image.composite_draw(angle, "", round(draw_x), round(draw_y), width, body_height)

            layer(self.qliphoth_left_wing, 1 + 0.34 * flutter, 770)
            layer(self.qliphoth_body)
            layer(self.qliphoth_right_wing, 1 - 0.34 * flutter, 1058)

            # Seed once per death so the bursts vary between battles but stay
            # fixed to their spots on the rotating, shrinking torso each frame.
            burst_rng = random.Random(round(battle.final_boss.started_at * 1000))
            anchors = [
                point for group in FINAL_DEATH_BURST_ANCHORS
                for point in burst_rng.sample(group, len(group))
            ]
            for index, (anchor_x, anchor_y) in enumerate(anchors):
                source_x = anchor_x + burst_rng.uniform(-20, 20)
                source_y = anchor_y + burst_rng.uniform(-15, 15)
                variation = burst_rng.uniform(0.8, 1.15)
                burst_age = elapsed - 0.05 - index * 0.21
                if not 0 <= burst_age < 0.64:
                    continue
                progress = burst_age / 0.64
                growth = 1 - (1 - progress) ** 2
                burst_size = max(1, round(body_width * (0.11 + 0.29 * growth) * variation))
                local_x = (source_x - 1547 / 2) * body_width / 1547
                local_y = (1016 / 2 - source_y) * body_height / 1016
                burst_x = center_x + local_x * math.cos(angle) - local_y * math.sin(angle)
                burst_y = center_y + local_x * math.sin(angle) + local_y * math.cos(angle)
                self.final_dark_boom.opacify(1 - progress ** 1.6)
                try:
                    self.final_dark_boom.composite_draw(
                        angle, "", round(burst_x), round(burst_y), burst_size, burst_size,
                    )
                finally:
                    self.final_dark_boom.opacify(1.0)

        core_dx, core_dy = core_x / SCALE_X, core_y / SCALE_Y
        shatter = min(1.0, max(0.0, (elapsed - 2.52) / (FINAL_DEATH_DURATION - 2.52)))
        if shatter < 1:
            self.qliphoth_core.opacify(1 - shatter)
            try:
                self._draw_qliphoth_core(core_dx, core_dy, round(core_width), round(core_height))
            finally:
                self.qliphoth_core.opacify(1.0)
        if elapsed >= 2.04:
            glow_in = min(1.0, (elapsed - 2.04) / 0.48)
            glow_alpha = glow_in * (1 - shatter)
            self.final_core_glow.opacify(glow_alpha)
            try:
                self.image(
                    self.final_core_glow, core_dx, core_dy,
                    round(core_width * (1.8 + 0.9 * shatter)),
                    round(core_height * (1.8 + 0.9 * shatter)),
                )
            finally:
                self.final_core_glow.opacify(1.0)
        if elapsed >= 2.52 and shatter < 1:
            radius = min(core_width, core_height) * 0.43
            for index in range(5):
                direction = math.tau * index / 5 + 0.25
                bend = direction + (0.22 if index % 2 else -0.18)
                inner = radius * 0.26
                outer = radius * (0.30 + 0.70 * shatter)
                middle_x = core_dx + math.cos(direction) * inner
                middle_y = core_dy + math.sin(direction) * inner
                self.line(core_dx, core_dy, middle_x, middle_y, (31, 27, 45))
                self.line(
                    middle_x, middle_y,
                    core_dx + math.cos(bend) * outer,
                    core_dy + math.sin(bend) * outer,
                    (31, 27, 45),
                )

    @staticmethod
    def final_clear_confirm_clicked(x: int, y: int) -> bool:
        left, bottom, right, top = FINAL_CLEAR_CONFIRM
        return left <= x <= right and bottom <= y <= top

    def _draw_boss_transition(self, battle: Battle, now: float, x: int, foot: int, sprite: EnemySprite) -> bool:
        boss = battle.final_boss
        if boss.stage == 1 and not boss.boss.alive and battle.phase != "boss_revival":
            remnant_core_x, remnant_core_y = self._sephirot_core_position(x, foot, sprite)
            grayscale = self.defeat_sprites["sephirot"]
            grayscale.opacify(0.68)
            try:
                falling = self._draw_unit_body(
                    boss.boss, sprite.image, x, foot + sprite.height // 2, sprite.width, sprite.height, now,
                    trembles_on_defeat=True,
                )
            finally:
                grayscale.opacify(1)
            if not falling:
                self._draw_qliphoth_core(remnant_core_x, remnant_core_y, 72, 78)
            return True
        if battle.phase not in ("boss_revival", "boss_roar"):
            return False
        elapsed = max(0.0, now - boss.started_at)
        rising = battle.phase == "boss_revival"
        if rising:
            progress = min(1.0, max(0.0, (elapsed - 0.25) / (REVIVAL_DURATION - 0.25)))
            height_scale = max(0.01, progress * progress)
            frame = 0
        else:
            height_scale = 1.0
            frame = ROAR_FRAMES[min(len(ROAR_FRAMES) - 1, int(elapsed * ROAR_FPS))]
        art = self.enemy_sprites["qliphoth"]
        standing_x, standing_y = self._final_boss_art_position("qliphoth", art)
        standing_foot = standing_y - art.foot_offset
        # Leave room for the outstretched wings, then return to the exact standing anchor.
        settle = max(0.0, (frame - 17) / 6)
        art_scale = 0.86 + 0.14 * settle
        anim_x = standing_x - 14 * (1 - settle)
        anim_foot = standing_foot + 32 * (1 - settle)
        frame_w, frame_h = 768, 512
        self.qliphoth_roar.clip_draw(
            frame % 4 * frame_w, self.qliphoth_roar.h - (frame // 4 + 1) * frame_h,
            frame_w, frame_h,
            round(anim_x * SCALE_X), round((anim_foot + art.height * art_scale * height_scale / 2) * SCALE_Y),
            round(art.width * art_scale * SCALE_Y * frame_w / (1547 * 0.455)),
            max(1, round(art.height * art_scale * SCALE_Y * height_scale * frame_h / (1016 * 0.455))),
        )
        # The sheet deliberately omits the core so it can rise from the remains as a separate layer.
        dx, dy = self._roar_core_offset(frame)
        core_x = anim_x + art.width * art_scale * (818 + dx - 1547 / 2) / 1547 * SCALE_Y / SCALE_X
        core_y = anim_foot + art.height * art_scale * (1 - (280 + dy) / 1016)
        core_w, core_h = art.width * art_scale * 180 / 1547, art.height * art_scale * 194 / 1016
        if rising:
            remnant_core_x, remnant_core_y = self._sephirot_core_position(x, foot, sprite)
            core_x = remnant_core_x * (1 - progress) + core_x * progress
            core_y = remnant_core_y * (1 - progress) + core_y * progress
            core_w = 72 * (1 - progress) + core_w * progress
            core_h = 78 * (1 - progress) + core_h * progress
        self._draw_qliphoth_core(core_x, core_y, round(core_w), round(core_h))
        if rising:
            for i in range(28):
                fraction = (elapsed * (0.65 + i % 5 * 0.07) + i * 0.104) % 1
                radius = 45 + 125 * (1 - fraction)
                angle = i * 2.4 + elapsed
                px = round(core_x + math.cos(angle) * radius)
                py = round(anim_foot + fraction * (90 + art.height * 0.65) + math.sin(angle) * radius * 0.32)
                edge = 2 + i % 5
                self.rect(px, py, edge, edge, (13 + i % 3 * 7, 12, 21 + i % 4 * 8))
        return True

    @staticmethod
    def _sephirot_core_position(x: int, foot: int, sprite: EnemySprite) -> tuple[float, float]:
        source_x, source_y = SEPHIROT_CHEST_CORE
        return (
            x + (source_x - sprite.image.w / 2) * sprite.width / sprite.image.w
            * min(SCALE_X, SCALE_Y) / SCALE_X,
            foot + sprite.height * (1 - source_y / sprite.image.h),
        )

    def _draw_qliphoth_core(self, x: float, y: float, width: int, height: int) -> None:
        self.qliphoth_core.clip_draw(
            728, 1016 - 378, 180, 194, round(x * SCALE_X), round(y * SCALE_Y),
            round(width * SCALE_Y), round(height * SCALE_Y),
        )

    @staticmethod
    def _roar_core_offset(frame: int) -> tuple[float, float]:
        keys = ((0, -86, 97), (4, -92, 106), (9, 20, -41), (11, 38, -70),
                (14, 38, -70), (16, 22, -39), (21, -8, 17), (23, 0, 0))
        for (start, x1, y1), (end, x2, y2) in zip(keys, keys[1:]):
            if frame <= end:
                t = (frame - start) / (end - start)
                t = t * t * (3 - 2 * t)
                return x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
        return 0, 0

    def _draw_attack_effect(self, battle: Battle, now: float) -> None:
        effect = battle.attack_effect
        if not effect:
            return
        elapsed = now - effect.started_at
        duration = 0.62
        if elapsed < 0 or elapsed > duration:
            return

        units = (*battle.party, *battle.enemies)
        source = next((unit for unit in units if unit.unit_id == effect.source_id), None)
        target = next((unit for unit in units if unit.unit_id == effect.target_id), None)
        if not source or not target:
            return

        if source.side == "player":
            sprite_key = source.unit_id
        elif battle.final_boss and source is battle.final_boss.boss:
            sprite_key = "final_boss_light" if battle.final_boss.stage == 1 else "final_boss_dark"
        else:
            sprite_key = "enemy"
        sprite = self.attack_effects[sprite_key]
        progress = max(0.0, min(1.0, elapsed / duration))
        eased = 1.0 - (1.0 - progress) ** 3
        scale = (0.58 + 0.55 * eased) * (1.16 if effect.quality == "PERFECT" else 1.0)
        opacity = (1.0 - progress) ** 1.35
        dimensions = {
            "A": (260, 174),
            "B": (214, 214),
            "C": (200, 200),
            "D": (218, 218),
            "enemy": (185, 185),
            "final_boss_light": (260, 260),
            "final_boss_dark": (270, 270),
        }
        width, height = dimensions[sprite_key]
        target_x, target_y = self._unit_position(battle, target)
        x, y = target_x, target_y
        if sprite_key == "final_boss_dark":
            # This sprite's impact point is below and left of its canvas center.
            x += round(40 * scale)
            y += round(75 * scale)
        sprite.opacify(opacity)
        self.image(sprite, x, y, round(width * scale), round(height * scale))
        sprite.opacify(1.0)

        if effect.quality == "PERFECT":
            flash = self.attack_effects["perfect"]
            flash_progress = min(1.0, elapsed / 0.34)
            flash_scale = 0.42 + 0.82 * flash_progress
            flash.opacify(max(0.0, 1.0 - flash_progress))
            self.image(flash, target_x, target_y, round(124 * flash_scale), round(124 * flash_scale))
            flash.opacify(1.0)

    def _draw_player_attack_sprite(self, battle: Battle, now: float) -> None:
        effect = battle.attack_effect
        if not effect or effect.source_side != "player":
            return

        elapsed = now - effect.started_at
        if elapsed < 0 or elapsed >= ATTACK_SPRITE_DURATION:
            return

        source = next((hero for hero in battle.party if hero.unit_id == effect.source_id), None)
        target = next((enemy for enemy in battle.enemies if enemy.unit_id == effect.target_id), None)
        if not source or not source.alive or not target:
            return

        progress = elapsed / ATTACK_SPRITE_DURATION
        frame_index = min(3, int(progress * 4))
        lunge_offsets = (0, 24, 54, 12)
        hero_index = battle.party.index(source)
        base_x, base_y = self.party_display_positions.get(
            source.unit_id,
            self._party_slot(battle, hero_index),
        )
        source_x, source_y, visual_scale = self._hero_visual_position(source, base_x, base_y, battle)
        target_x, _ = self._unit_position(battle, target)
        direction = 1 if target_x >= source_x else -1
        x = source_x + direction * lunge_offsets[frame_index]
        y = source_y - 20
        height = round(165 * visual_scale / ATTACK_SPRITE_VISIBLE_HEIGHT_RATIO)
        width = round(height * 1.5)
        sprite = self.attack_sprites[source.unit_id][frame_index]
        opacity = min(1.0, max(0.0, (1.0 - progress) / 0.2))
        sprite.opacify(opacity)
        self.image(sprite, x, y, width, height)
        sprite.opacify(1.0)

    def _draw_defense_effect(self, battle: Battle, now: float) -> None:
        effect = battle.defense_effect
        if not effect:
            return
        elapsed = now - effect.started_at
        duration = 0.62
        if elapsed < 0 or elapsed > duration:
            return

        target = next((hero for hero in battle.party if hero.unit_id == effect.target_id), None)
        if not target:
            return

        progress = max(0.0, min(1.0, elapsed / duration))
        eased = 1.0 - (1.0 - progress) ** 3
        opacity = (1.0 - progress) ** 1.2
        scale = 0.72 + 0.38 * eased
        x, y = self._unit_position(battle, target)
        sprite = self.defense_effects[effect.effect_key]
        sprite.opacify(opacity)
        self.image(sprite, x, y, round(190 * scale), round(190 * scale))
        sprite.opacify(1.0)

    def _unit_position(self, battle: Battle, unit) -> tuple[int, int]:
        if unit.side == "player":
            base_x, base_y = self.party_display_positions.get(
                unit.unit_id,
                self._party_slot(battle, battle.party.index(unit)),
            )
            display_x, display_y, _ = self._hero_visual_position(unit, base_x, base_y, battle)
            return display_x, display_y
        return self._enemy_target_position(battle, unit)

    def _bar(self, x: int, y: int, w: int, h: int, ratio: float, color: tuple[int, int, int]) -> None:
        self.rect(x, y, w, h, (43, 49, 62))
        if ratio > 0:
            self.rect(x, y, int(w * min(1, ratio)), h, color)

    def _draw_enemy_skill_reveal(self, battle: Battle, now: float) -> None:
        source = battle.incoming_source
        skill = battle.incoming_skill
        if not source or not skill:
            return

        target_x, target_y = 720, 470
        target_bottom = target_y - CARD_H / 2
        self.text(target_x, target_bottom + CARD_H + 34, f"{source.name} · 적 스킬", 14, CORAL, centered=True)

        source_x, source_y = self._unit_position(battle, source)
        progress = max(
            0.0,
            min(1.0, (now - battle.enemy_skill_reveal_started_at) / CARD_ANIMATION_DURATION),
        )
        eased = 1.0 - (1.0 - progress) ** 3
        visual_scale = 0.08 + 0.92 * eased
        center_x = source_x + (target_x - source_x) * eased
        center_y = source_y + (target_y - source_y) * eased
        draw_w = max(2, round(CARD_W * visual_scale))
        draw_h = max(2, round(CARD_H * visual_scale))
        content_scale = visual_scale * CARD_LAYOUT_SCALE
        self._draw_card_rect(
            center_x,
            center_y,
            draw_w,
            draw_h,
            (31, 37, 50),
            inset=round(CARD_BACKGROUND_INSET * visual_scale),
        )

        self._draw_card_illustration("enemy", skill, center_x, center_y, draw_w, draw_h)
        if progress >= 0.82:
            visual_bottom = center_y - draw_h / 2
            self.text(
                center_x,
                visual_bottom + draw_h - 22 * content_scale,
                skill.name,
                max(10, round(14 * content_scale)),
                source.accent,
                centered=True,
            )
            self._draw_card_description(skill, center_x, center_y, draw_w, draw_h, now=now)
            summary = f"×{skill.power * battle.card_damage_scale:.2f} · {skill.short_effect()}"
            if skill.effect_key in SUPPORT_EFFECTS:
                summary = "지원"
            elif skill.effect_key == "swan_versailles":
                summary = "999 피해 · 자폭"
            self.text(
                center_x,
                visual_bottom + 20 * content_scale,
                summary,
                max(9, round(10 * content_scale)),
                MINT if skill.status_key else MUTED,
                centered=True,
            )

        self.image(self.card_frames["enemy"], center_x, center_y, draw_w, draw_h)

    def _draw_timing(self, battle: Battle, now: float) -> None:
        defending = battle.incoming_skill is not None
        panel_x, panel_y, panel_w, panel_h = TIMING_PANEL_RECT
        self.image_stretched(
            self.timing_ui_sprites["panel"], panel_x, panel_y, panel_w, panel_h
        )
        if defending:
            source = battle.incoming_source.name if battle.incoming_source else "적"
            skill = battle.incoming_skill.name if battle.incoming_skill else "공격"
            target = battle.incoming_target.name if battle.incoming_target else "아군"
            self.text(TIMING_CENTER_X, 612, f"{source} · {skill}", 22, CORAL, centered=True)
            effect = battle.incoming_skill.effect_key
            if effect in ALL_PARTY_ATTACKS:
                target = "아군 전체"
            defense_tip = {
                "swan_execute": "PERFECT 시 66% 감소",
                "swan_veils": "PERFECT 시 피해 1",
            }.get(effect, "입력 성공 시 피해 50% 감소")
            self.text(TIMING_CENTER_X, 580, f"{target} 방어 · {defense_tip}", 15, TEXT, centered=True)
            if battle.incoming_skill.hit_count > 1:
                hit = battle.attack_hit_index + 1
                self.text(TIMING_CENTER_X, 551, f"방어 {hit}/{battle.incoming_skill.hit_count}", 13, CORAL, centered=True)
            elif battle.incoming_skill.splash_ratio:
                self.text(
                    TIMING_CENTER_X,
                    551,
                    f"추가 피해 {int(battle.incoming_skill.splash_ratio * 100)}% · 다른 아군 1명",
                    13,
                    CORAL,
                    centered=True,
                )
        else:
            card = battle.selected_card
            target = battle.attack_target.name if battle.attack_target else "적"
            self.text(TIMING_CENTER_X, 612, f"{card.name if card else '공격'}  →  {target}", 22, GOLD, centered=True)
            if battle.phase == "hold_wait":
                prompt = "화면을 누른 뒤, 타이밍에 맞춰 놓으세요" if self.mobile_mode else "SPACE를 누른 뒤, 타이밍에 맞춰 놓으세요"
            elif battle.phase == "hold_timing":
                prompt = "손을 떼면 판정됩니다" if self.mobile_mode else "SPACE를 놓으면 판정됩니다"
            elif battle.phase == "multi_hit_pause":
                prompt = f"다음 타격 준비 · {battle.attack_hit_index + 1}/{card.hit_count}"
            elif card and card.hit_count > 1:
                prompt = f"타격 {battle.attack_hit_index + 1}/{card.hit_count} · {'화면 터치' if self.mobile_mode else 'SPACE'}로 판정"
            else:
                prompt = "정확한 순간에 화면 터치" if self.mobile_mode else "정확한 순간에 SPACE"
            self.text(TIMING_CENTER_X, 580, prompt, 15, TEXT, centered=True)
        self._timing_gauge(battle, now)
        self.text(TIMING_CENTER_X, 478, "GOOD", 12, MINT, centered=True)

    def _timing_gauge(self, battle: Battle, now: float) -> None:
        x, y, w, h = TIMING_GAUGE_X, 510, 400, 22
        self.image_stretched(self.timing_ui_sprites["track"], x, y, w, h)
        center_x = x + int(battle.timing_center * w)
        good_px = int(battle.good_window * w)
        perfect_px = int(battle.perfect_window * w)
        good_left = max(x, center_x - good_px)
        good_right = min(x + w, center_x + good_px)
        self.image_stretched(
            self.timing_ui_sprites["good"],
            good_left,
            y,
            max(1, good_right - good_left),
            h,
        )
        perfect_left = max(x, center_x - perfect_px)
        perfect_right = min(x + w, center_x + perfect_px)
        self.image_stretched(
            self.timing_ui_sprites["perfect"],
            perfect_left,
            y,
            max(1, perfect_right - perfect_left),
            h,
        )
        marker_x = x + int(battle.timing_progress(now) * w)
        self.line(marker_x, y - 6, marker_x, y + h + 6, (248, 246, 229))
        self.text(
            TIMING_CENTER_X,
            534,
            "PERFECT" if abs(marker_x - center_x) <= perfect_px else "",
            12,
            GOLD,
            centered=True,
        )

    def _draw_result(self, battle: Battle, now: float) -> None:
        elapsed = max(0.0, now - battle.result_started_at)
        pop = min(1.0, elapsed / 0.16)
        scale = 0.78 + 0.22 * (1.0 - (1.0 - pop) ** 3)
        opacity = max(0.0, 1.0 - max(0.0, (elapsed - 0.58) / 0.32))

        result_image = self._text_image(battle.result_quality, battle.result_color, 64)
        result_image.opacify(opacity)
        result_image.draw(
            round(720 * SCALE_X),
            round(480 * SCALE_Y),
            round(result_image.w * scale),
            round(result_image.h * scale),
        )
        result_image.opacify(1.0)

        units = (*battle.party, *battle.enemies)
        primary = next((unit for unit in units if unit.unit_id == battle.result_target_id), None)
        result_targets = [(primary, battle.result_damage)] if primary else []
        for target, damage in result_targets + battle.result_extra_hits:
            x, y = self._unit_position(battle, target)
            number_image = self._text_image(
                "0" if damage == 0 else f"-{damage}",
                battle.result_color,
                30,
            )
            number_image.opacify(opacity)
            number_y = y + 76 + min(38, elapsed * 45)
            number_image.draw(
                round(x * SCALE_X),
                round(number_y * SCALE_Y),
                number_image.w,
                number_image.h,
            )
            number_image.opacify(1.0)
            if battle.result_stun_blocked and target is primary:
                for color, outline in ((INK, 2), (GOLD, 0)):
                    label = self._text_image(STUN_IMMUNITY_LABEL, color, 24, bold=True, outline=outline)
                    label.opacify(opacity)
                    label.draw(round(x * SCALE_X), round((number_y + 36) * SCALE_Y), label.w, label.h)
                    label.opacify(1.0)

    def _draw_end_card(self, title: str, message: str, victory: bool) -> None:
        border = GOLD if victory else CORAL
        self.panel(472, 462, 496, 174, (26, 32, 47), border)
        self.text(720, 585, title, 30, border, centered=True)
        self.text(720, 548, message, 16, TEXT, centered=True)

    def _draw_defeat_dialog(self) -> None:
        self.panel(340, 325, 760, 370, (26, 32, 47), CORAL)
        self.text(720, 626, "전투 패배", 38, CORAL, centered=True)
        self.text(720, 559, "파티가 전멸했습니다.", 20, TEXT, centered=True)
        self.text(720, 516, "재도전하면 전투 시작 전 파티 상태로 돌아갑니다.", 17, TEXT, centered=True)
        for index, (rect, label) in enumerate((
            (DEFEAT_RETRY_RECT, "재도전"),
            (DEFEAT_TITLE_RECT, "처음으로"),
        )):
            left, bottom, right, top = rect
            selected = self.defeat_choice_cursor == index
            self.panel(left, bottom, right - left, top - bottom,
                       (60, 48, 44) if selected else PANEL_LIGHT,
                       GOLD if selected else LINE)
            self.text((left + right) / 2, (bottom + top) / 2, label,
                      23, GOLD if selected else TEXT, centered=True)

    def defeat_choice_at(self, x: int, y: int) -> int | None:
        if self._inside(x, y, DEFEAT_RETRY_RECT):
            return 0
        if self._inside(x, y, DEFEAT_TITLE_RECT):
            return 1
        return None

    def _draw_target_arrow(self, tip_x: int, y: int) -> None:
        """Show the outlined arrow image that marks the selected enemy."""
        self.image(self.target_arrow, tip_x - 51, y, 120, 108)

    def _draw_action_cards(self, battle: Battle, now: float) -> None:
        """Draw portrait skill cards and smoothly enlarge the focused card."""
        if battle.phase != "player" or not battle.active:
            return
        hero = battle.active
        selecting_target = battle.selected_card is not None
        hand_positions = self._hand_positions(battle)
        rest = self._rest_rect(battle)
        action_indices = list(range(min(len(hero.hand), 5)))
        if self._rest_available(battle):
            action_indices.append(5)
        if self.action_cursor not in action_indices:
            self.action_cursor = action_indices[0]
        hand_center_x = (hand_positions[0][0] + rest[2]) / 2
        prompt = "공격할 적을 선택하세요" if selecting_target else "사용할 스킬을 선택하세요"
        if battle.encounter_id == "tutorial" and battle.round == 4 and not getattr(battle, "rest_lesson_passed", False):
            prompt = "이번에는 휴식 버튼을 눌러 보세요"
        if selecting_target and hero.statuses.has("blind"):
            target = self._focused_enemy(battle)
            if target and hero.statuses.has("blind"):
                prompt = f"맹목 · {target.name}만 공격 가능"
        self.text(hand_center_x, 773, f"{hero.name} · {prompt}", 14, hero.accent, centered=True)
        hero_index = battle.party.index(hero)
        hero_x, hero_y = self._party_slot(battle, hero_index)
        focus_progress = self.turn_focus_progress.get(hero.unit_id, 0.0)
        focus_eased = focus_progress * focus_progress * (3.0 - 2.0 * focus_progress)
        focus_x, focus_y = FINAL_BOSS_PARTY_FOCUS if battle.final_boss else TURN_FOCUS_CENTER
        origin_x = round(hero_x + (focus_x - hero_x) * focus_eased)
        origin_y = round(hero_y + (focus_y - hero_y) * focus_eased)
        returning_keys = {
            key for key, motion in self.returning_card_motions.items() if motion.hero_id == hero.unit_id
        }
        collapse_delta = max(0.0, min(0.05, now - self.card_hand_collapse_last_at))
        self.card_hand_collapse_last_at = now
        if selecting_target:
            self.card_hand_collapse_progress = min(
                1.0, self.card_hand_collapse_progress + collapse_delta / CARD_HAND_COLLAPSE_DURATION
            )
        else:
            self.card_hand_collapse_progress = max(
                0.0, self.card_hand_collapse_progress - collapse_delta / CARD_HAND_COLLAPSE_DURATION
            )
        collapse_progress = self.card_hand_collapse_progress
        collapse_eased = collapse_progress * collapse_progress * (3.0 - 2.0 * collapse_progress)
        card_entries = [
            (index, (card, hand_positions[index]))
            for index, card in enumerate(hero.hand[:5])
            if card is not battle.selected_card and (hero.unit_id, id(card)) not in returning_keys
        ]
        if self.hovered_card_index is not None:
            card_entries.sort(key=lambda entry: entry[0] == self.hovered_card_index)

        hover_delta = max(0.0, min(0.05, now - self.card_hover_last_at))
        self.card_hover_last_at = now
        for card_index, (card, (card_x, card_y)) in card_entries:
            elapsed = now - self.card_animation_started_at - card_index * CARD_ANIMATION_STAGGER
            progress = max(0.0, min(1.0, elapsed / CARD_ANIMATION_DURATION))
            eased = 1.0 - (1.0 - progress) ** 3
            spawn_scale = 0.08 + 0.92 * eased
            target_center_x = card_x + CARD_W / 2
            target_center_y = card_y + CARD_H / 2
            center_x = origin_x + (target_center_x - origin_x) * eased
            center_y = origin_y + (target_center_y - origin_y) * eased

            hover_progress = self.card_hover_progress.get(card_index, 0.0)
            if card_index == self.hovered_card_index:
                hover_progress = min(1.0, hover_progress + hover_delta / CARD_HOVER_DURATION)
            else:
                hover_progress = max(0.0, hover_progress - hover_delta / CARD_HOVER_DURATION)
            self.card_hover_progress[card_index] = hover_progress
            hover_eased = hover_progress * hover_progress * (3.0 - 2.0 * hover_progress)
            visual_scale = spawn_scale * (1.0 + CARD_HOVER_SCALE * hover_eased)
            center_y += CARD_HOVER_LIFT * hover_eased
            center_x += (origin_x - center_x) * collapse_eased
            center_y += (origin_y - center_y) * collapse_eased
            visual_scale *= 1.0 - collapse_eased
            if visual_scale <= 0.025:
                continue

            draw_w = max(2, round(CARD_W * visual_scale))
            draw_h = max(2, round(CARD_H * visual_scale))
            content_scale = visual_scale * CARD_LAYOUT_SCALE
            focused = card_index == self.action_cursor
            self._draw_ultimate_card_glow(card, center_x, center_y, draw_w, draw_h)
            if focused:
                self._draw_card_rect(
                    center_x, center_y, draw_w, draw_h, GOLD, inset=-CARD_FOCUS_PADDING, filled=False
                )
            self._draw_card_rect(
                center_x, center_y, draw_w, draw_h, (31, 37, 50), inset=CARD_BACKGROUND_INSET
            )
            self._draw_card_illustration(hero.unit_id, card, center_x, center_y, draw_w, draw_h)

            if progress >= 0.82 and visual_scale >= 0.65:
                title_color = GOLD if focused else hero.accent
                visual_bottom = center_y - draw_h / 2
                self._draw_card_title(
                    center_x,
                    visual_bottom + draw_h - 22 * content_scale,
                    card,
                    max(10, round(14 * content_scale)),
                    title_color,
                )
                self._draw_card_description(card, center_x, center_y, draw_w, draw_h, now=now)
                self.text(
                    center_x,
                    visual_bottom + 20 * content_scale,
                    self._card_power_label(card),
                    max(9, round(10 * content_scale)),
                    MINT if card.status_key or card.effect_key else MUTED,
                    centered=True,
                )

            frame = self.card_frames[hero.unit_id]
            self.image(frame, center_x, center_y, draw_w, draw_h)

        center_x = (rest[0] + rest[2]) / 2
        center_y = (rest[1] + rest[3]) / 2
        if selecting_target:
            self._draw_card_rect(center_x, center_y, CARD_W, CARD_H, (57, 50, 41))
            self._draw_card_rect(center_x, center_y, CARD_W, CARD_H, GOLD, filled=False)
            self.text(center_x, rest[1] + 113 * CARD_LAYOUT_SCALE, "취소", round(18 * CARD_LAYOUT_SCALE), GOLD, centered=True)
            self.text(center_x, rest[1] + 77 * CARD_LAYOUT_SCALE, "카드 선택으로", round(12 * CARD_LAYOUT_SCALE), MUTED, centered=True)
        elif self._rest_available(battle):
            rest_focused = self.action_cursor == 5
            rest_fill = (57, 50, 41) if rest_focused else PANEL_LIGHT
            rest_border = GOLD if rest_focused else LINE
            self._draw_card_rect(center_x, center_y, CARD_W, CARD_H, rest_fill)
            self._draw_card_rect(center_x, center_y, CARD_W, CARD_H, rest_border, filled=False)
            self.text(center_x, rest[1] + 113 * CARD_LAYOUT_SCALE, "휴식", round(18 * CARD_LAYOUT_SCALE), GOLD if rest_focused else TEXT, centered=True)
            self.text(center_x, rest[1] + 77 * CARD_LAYOUT_SCALE, "카드 보충", round(12 * CARD_LAYOUT_SCALE), MUTED, centered=True)

    def _drag_order_to(self, battle: Battle, x: int) -> None:
        maximum = self._sync_order_scroll(battle)
        if self.order_drag_x is not None:
            self.order_scroll_x = max(0, min(maximum, self.order_scroll_x + self.order_drag_x - x))
            self.order_drag_x = x

    def handle_mouse_release(self, battle: Battle, x: int) -> None:
        if self.order_drag_x is not None:
            self._drag_order_to(battle, x)
            self.order_drag_x = None

    def handle_mouse_move(self, battle: Battle, x: int, y: int) -> None:
        """Use pointer hover to focus cards or the nearest living enemy."""
        self.mouse_position = (x, y)
        if self.order_drag_x is not None:
            self._drag_order_to(battle, x)
            return
        if self._inside(x, y, ORDER_BOX):
            self.hovered_card_index = None
            return
        if battle.phase != "player" or not battle.active:
            self.hovered_card_index = None
            return
        self._sync_focus(battle)
        if battle.selected_card:
            self.hovered_card_index = None
            target = self._nearest_enemy(battle, x, y)
            if target:
                self.target_enemy_id = target.unit_id
            return
        hand_positions = self._hand_positions(battle)
        for index, (card, (card_x, card_y)) in enumerate(zip(battle.active.hand[:5], hand_positions)):
            if (battle.active.unit_id, id(card)) in self.returning_card_motions:
                continue
            if self._inside(x, y, self._card_pointer_rect(index, card_x, card_y, include_hover=False)):
                self.action_cursor = index
                if self.hovered_card_index != index:
                    self.sfx_events.append("card_hover")
                self.hovered_card_index = index
                return

        previous_hover = self.hovered_card_index
        if previous_hover is not None and previous_hover < len(hand_positions):
            card_x, card_y = hand_positions[previous_hover]
            if self._inside(x, y, self._card_pointer_rect(previous_hover, card_x, card_y, include_hover=True)):
                self.action_cursor = previous_hover
                return

        self.hovered_card_index = None
        if self._rest_available(battle) and self._inside(x, y, self._rest_rect(battle)):
            self.action_cursor = 5

    def handle_mouse_click(self, battle: Battle, x: int, y: int) -> None:
        """Handle mouse selection and targeting."""
        self.order_drag_x = None
        if battle.phase == "boss_false_victory":
            if self._inside(x, y, BOSS_VICTORY_CONFIRM):
                battle.confirm_boss_victory()
            return
        if self._inside(x, y, ORDER_BOX):
            if ORDER_LIST_LEFT <= x <= ORDER_LIST_RIGHT and self._sync_order_scroll(battle) > 0:
                self.order_drag_x = x
            self.hovered_card_index = None
            return
        self._sync_focus(battle)
        if battle.phase in ("attack_timing", "defense_timing", "hold_wait", "hold_timing", "multi_hit_pause"):
            return
        if battle.phase == "defeat":
            return
        if battle.phase != "player" or not battle.active:
            return

        hero = battle.active
        if battle.selected_card:
            self.hovered_card_index = None
            if self._inside(x, y, self._rest_rect(battle)):
                battle.cancel_card_selection(hero)
                return
            target = self._nearest_enemy(battle, x, y)
            if target and self._inside_enemy_area(battle, target, x, y):
                self.target_enemy_id = target.unit_id
                battle.begin_attack(hero, battle.selected_card, target)
            return
        if not self._card_animation_complete(battle):
            return

        for index, (card, (card_x, card_y)) in enumerate(zip(hero.hand[:5], self._hand_positions(battle))):
            if (hero.unit_id, id(card)) in self.returning_card_motions:
                continue
            card_rect = self._card_pointer_rect(
                index, card_x, card_y, include_hover=index == self.hovered_card_index
            )
            if self._inside(x, y, card_rect):
                self.action_cursor = index
                self.hovered_card_index = None
                battle.select_card(hero, card)
                target = self._nearest_enemy(battle, x, y)
                if target:
                    self.target_enemy_id = target.unit_id
                return
        if self._rest_available(battle) and self._inside(x, y, self._rest_rect(battle)):
            self.action_cursor = 5
            battle.rest(hero)
            self.action_cursor = 0

    def _card_animation_complete(self, battle: Battle, now: float | None = None) -> bool:
        card_count = min(len(battle.active.hand), len(CARD_POSITIONS)) if battle.active else 0
        if card_count <= 0:
            return True
        current = time.monotonic() if now is None else now
        last_card_start = self.card_animation_started_at + (card_count - 1) * CARD_ANIMATION_STAGGER
        return current >= last_card_start + CARD_ANIMATION_DURATION

    def _formation_sprite(self, battle: Battle, enemy: Enemy) -> EnemySprite:
        sprite = self.enemy_sprites[enemy.sprite_id]
        count = len(battle.enemies)
        if battle.final_boss:
            return sprite
        if battle.encounter_id == "floor3_pieces":
            return replace(sprite, width=round(sprite.width * 1.5), height=round(sprite.height * 1.5))
        if count < 3:
            return sprite

        max_height = 190
        if enemy is not battle.enemies[0]:
            rear_spacing = (FORMATION_REAR_TOP - FORMATION_REAR_BOTTOM) // (count - 2)
            # Leave space below the rear sprites for their health bars and status labels.
            max_height = max(40, min(max_height, rear_spacing - 94))
        scale = min(1.30, 220 / sprite.width, max_height / sprite.height)
        return replace(sprite, width=round(sprite.width * scale), height=round(sprite.height * scale))

    def _enemy_half_width(self, enemy: Enemy, sprite: EnemySprite) -> int:
        if sprite.size_multiplier == 1:
            return max(110, sprite.half_width)
        name = self._text_image(enemy.name, TEXT, 18 * sprite.size_multiplier)
        return max(sprite.half_width, round(name.w / (2 * SCALE_X)), 66 * sprite.size_multiplier)

    @staticmethod
    def _final_boss_hud_geometry(battle: Battle) -> tuple[int, int, int]:
        if battle.final_boss and battle.final_boss.stage == 1:
            return *FINAL_BOSS_PHASE1_HUD, FINAL_BOSS_PHASE1_HUD_WIDTH
        return *FINAL_BOSS_HUD, FINAL_BOSS_HUD_WIDTH

    def _enemy_position(self, battle: Battle, enemy: Enemy) -> tuple[int, int]:
        if battle.final_boss:
            if enemy is battle.final_boss.boss:
                return self._final_boss_art_position(enemy.sprite_id, self.enemy_sprites[enemy.sprite_id])
            return FINAL_BOSS_SUPPORT_POSITIONS[enemy.unit_id]
        index = battle.enemies.index(enemy)
        count = len(battle.enemies)
        if count >= 3:
            if index == 0:
                return FORMATION_FRONT
            progress = (index - 1) / (count - 2)
            return FORMATION_REAR_X, round(FORMATION_REAR_TOP + progress * (FORMATION_REAR_BOTTOM - FORMATION_REAR_TOP))

        positions = ENEMY_POSITIONS
        if battle.encounter_id == "floor3_pieces":
            positions = FLOOR_THREE_PAIR_POSITIONS
        elif battle.encounter_id == "floor3_twins":
            positions = TWIN_GUARD_POSITIONS
        x, y = positions[index]
        sprite = self.enemy_sprites[enemy.sprite_id]
        if sprite.size_multiplier > 1:
            _, bottom, right, top = BATTLEFIELD
            x = min(x, right - 16 - self._enemy_half_width(enemy, sprite))
            if count == 1:
                y = (bottom + top) // 2 + ELITE_BOSS_Y_OFFSET
        return x, y

    @staticmethod
    def _final_boss_art_position(sprite_id: str, sprite: EnemySprite) -> tuple[int, int]:
        _, top, right, bottom = FINAL_BOSS_ART_BOUNDS[sprite_id]
        horizontal_scale = sprite.width / sprite.image.w * min(SCALE_X, SCALE_Y) / SCALE_X
        vertical_scale = sprite.height / sprite.image.h
        field_mid = (BATTLEFIELD[1] + BATTLEFIELD[3]) / 2
        return (
            DESIGN_WIDTH + FINAL_BOSS_RIGHT_OVERHANG - round((right - sprite.image.w / 2) * horizontal_scale),
            round(field_mid + ((top + bottom) / 2 - sprite.image.h / 2) * vertical_scale),
        )

    def _enemy_target_position(self, battle: Battle, enemy: Enemy) -> tuple[int, int]:
        if battle.final_boss and enemy is battle.final_boss.boss:
            return FINAL_BOSS_TARGET
        return self._enemy_position(battle, enemy)

    def _nearest_enemy(self, battle: Battle, x: int, y: int) -> Enemy | None:
        living = battle.attack_targets(battle.active) if battle.active else battle.living_enemies
        def distance(enemy: Enemy) -> float:
            target_x, target_y = self._enemy_target_position(battle, enemy)
            return (target_x - x) ** 2 + (target_y - y) ** 2

        if battle.final_boss:
            # Prefer a target under the pointer before falling back to its center distance.
            visible_targets = [enemy for enemy in living if self._inside_enemy_area(battle, enemy, x, y)]
            if visible_targets:
                living = visible_targets
        return min(living, key=distance, default=None)

    def _inside_enemy_area(self, battle: Battle, enemy: Enemy, x: int, y: int) -> bool:
        enemy_x, enemy_y = self._enemy_position(battle, enemy)
        sprite = self._formation_sprite(battle, enemy)
        if battle.final_boss and enemy is battle.final_boss.boss:
            left, top, _, bottom = FINAL_BOSS_ART_BOUNDS[enemy.sprite_id]
            horizontal_scale = sprite.width / sprite.image.w * min(SCALE_X, SCALE_Y) / SCALE_X
            vertical_scale = sprite.height / sprite.image.h
            sprite_left = enemy_x + (left - sprite.image.w / 2) * horizontal_scale
            sprite_bottom = enemy_y + (sprite.image.h / 2 - bottom) * vertical_scale
            sprite_top = enemy_y + (sprite.image.h / 2 - top) * vertical_scale
            hud_x, hud_top, hud_width = self._final_boss_hud_geometry(battle)
            return (
                sprite_left <= x <= DESIGN_WIDTH and sprite_bottom <= y <= sprite_top
                or self._inside(x, y, (
                    hud_x - hud_width // 2, 9,
                    hud_x + hud_width // 2, hud_top,
                ))
            )
        foot_y = enemy_y - sprite.foot_offset
        top = max(enemy_y + 85, foot_y + sprite.height)
        half_width = self._enemy_half_width(enemy, sprite)
        return abs(x - enemy_x) <= half_width and foot_y - 108 * sprite.size_multiplier <= y <= top

    def _sync_focus(self, battle: Battle) -> None:
        if battle.phase == "round_intro":
            self.focus_actor_id = None
        if battle.active and (battle.active.unit_id != self.focus_actor_id or battle.round != self.focus_round):
            self.returning_card_motions.clear()
            self.focus_actor_id = battle.active.unit_id
            self.focus_round = battle.round
            self.action_cursor = 0
            self.target_enemy_id = None
            self.card_animation_started_at = time.monotonic()
            self.card_hand_collapse_progress = 0.0
            self.card_hand_collapse_last_at = self.card_animation_started_at
            self.hovered_card_index = None
            self.card_hover_progress.clear()
            self.card_hover_last_at = self.card_animation_started_at
            if battle.active.hand:
                self.sfx_events.append("card_swap")
        if battle.living_enemies and not any(enemy.unit_id == self.target_enemy_id for enemy in battle.living_enemies):
            self.target_enemy_id = battle.living_enemies[0].unit_id

    def _focused_enemy(self, battle: Battle) -> Enemy | None:
        living = battle.attack_targets(battle.active) if battle.active else battle.living_enemies
        if not living:
            return None
        for enemy in living:
            if enemy.unit_id == self.target_enemy_id:
                return enemy
        self.target_enemy_id = living[0].unit_id
        return living[0]

    def handle_key(self, battle: Battle, key: int) -> None:
        """Handle battle decisions with Space, arrows, and Q for card cancel."""
        self._sync_focus(battle)
        if key == p2d.SDLK_q and battle.phase == "player" and battle.active and battle.selected_card:
            battle.cancel_card_selection(battle.active)
            return
        if battle.phase == "player" and battle.active and not battle.selected_card and not self._card_animation_complete(battle):
            return
        if key == p2d.SDLK_SPACE:
            if battle.phase == "hold_wait":
                battle.start_hold_timing()
            elif battle.phase in ("attack_timing", "defense_timing"):
                battle.submit_timing()
            elif battle.phase == "player" and battle.active:
                hero = battle.active
                if battle.selected_card:
                    target = self._focused_enemy(battle)
                    if target:
                        battle.begin_attack(hero, battle.selected_card, target)
                elif self.action_cursor == 5 and self._rest_available(battle):
                    battle.rest(hero)
                    self.action_cursor = 0
                elif 0 <= self.action_cursor < len(hero.hand):
                    battle.select_card(hero, hero.hand[self.action_cursor])
                    self._focused_enemy(battle)
            return

        if battle.phase != "player" or not battle.active:
            return
        self._sync_focus(battle)
        if key not in (p2d.SDLK_LEFT, p2d.SDLK_RIGHT, p2d.SDLK_UP, p2d.SDLK_DOWN):
            return

        if battle.selected_card:
            living = battle.attack_targets(battle.active)
            if not living:
                return
            if battle.final_boss:
                living = sorted(living, key=lambda enemy: (
                    enemy is battle.final_boss.boss, -self._enemy_target_position(battle, enemy)[1],
                ))
            focused = self._focused_enemy(battle)
            current = living.index(focused) if focused else 0
            step = -1 if key in (p2d.SDLK_LEFT, p2d.SDLK_UP) else 1
            self.target_enemy_id = living[(current + step) % len(living)].unit_id
            return

        hero = battle.active
        action_indices = list(range(min(len(hero.hand), 5)))
        if self._rest_available(battle):
            action_indices.append(5)
        coordinates = {0: (0, 0), 1: (1, 0), 2: (0, 1), 3: (1, 1), 4: (0, 2), 5: (1, 2)}
        previous_cursor = self.action_cursor
        if self.action_cursor not in action_indices:
            self.action_cursor = action_indices[0]
        col, row = coordinates[self.action_cursor]
        if key == p2d.SDLK_LEFT:
            candidates = [i for i in action_indices if coordinates[i][1] == row and coordinates[i][0] < col]
            if candidates:
                self.action_cursor = max(candidates, key=lambda i: coordinates[i][0])
        elif key == p2d.SDLK_RIGHT:
            candidates = [i for i in action_indices if coordinates[i][1] == row and coordinates[i][0] > col]
            if candidates:
                self.action_cursor = min(candidates, key=lambda i: coordinates[i][0])
        else:
            direction = -1 if key == p2d.SDLK_UP else 1
            candidates = [i for i in action_indices if (coordinates[i][1] - row) * direction > 0]
            if candidates:
                self.action_cursor = min(candidates, key=lambda i: (abs(coordinates[i][1] - row), abs(coordinates[i][0] - col)))
        if self.action_cursor != previous_cursor or self.hovered_card_index is None:
            if self.action_cursor < min(len(hero.hand), 5):
                self.hovered_card_index = self.action_cursor
                self.sfx_events.append("card_hover")
            else:
                self.hovered_card_index = None

    def handle_key_up(self, battle: Battle, key: int) -> None:
        if key == p2d.SDLK_SPACE:
            battle.release_hold_timing()

    def _card_pointer_rect(
        self, index: int, x: int, y: int, *, include_hover: bool
    ) -> tuple[float, float, float, float]:
        progress = max(0.0, min(1.0, self.card_hover_progress.get(index, 0.0)))
        eased = progress * progress * (3.0 - 2.0 * progress)
        scale = 1.0 + CARD_HOVER_SCALE * eased if include_hover else 1.0
        render_scale = min(SCALE_X, SCALE_Y)
        center_x = x + CARD_W / 2
        center_y = y + CARD_H / 2 + (CARD_HOVER_LIFT * eased if include_hover else 0.0)
        width = CARD_W * scale * render_scale / SCALE_X
        height = CARD_H * scale * render_scale / SCALE_Y
        return (
            center_x - width / 2,
            center_y - height / 2,
            center_x + width / 2,
            center_y + height / 2,
        )

    def _draw_card_rect(
        self,
        center_x: float,
        center_y: float,
        width: int,
        height: int,
        color: tuple[int, int, int],
        *,
        inset: int = 0,
        filled: bool = True,
    ) -> None:
        render_width = width - inset * 2
        render_height = height - inset * 2
        if render_width <= 0 or render_height <= 0:
            return
        render_scale = min(SCALE_X, SCALE_Y)
        logical_width = render_width * render_scale / SCALE_X
        logical_height = render_height * render_scale / SCALE_Y
        self.rect(
            round(center_x - logical_width / 2),
            round(center_y - logical_height / 2),
            round(logical_width),
            round(logical_height),
            color,
            filled=filled,
        )

    @staticmethod
    def _inside(x: int, y: int, rect: tuple[int, int, int, int]) -> bool:
        return rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]
