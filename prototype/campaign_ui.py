"""Campaign screens and the scrollable expedition map."""

from __future__ import annotations

import textwrap
from dataclasses import dataclass
from random import Random
from time import monotonic
from collections.abc import Callable

from campaign import FloorOne, FloorTwo, MapNode
from campaign_economy import SKIP_CARD_REWARD_COINS, ShopOffer, revive_hp, shop_heal_amount
from cards import MAX_DECK_SIZE, PLAYER_CARD_DAMAGE_SCALE, SkillCard, normal_card_count, starter_deck
from noticeboard import Noticeboard
from mobile import mobile_instruction
from relics import MAX_RELICS, RELIC_BY_ID
from traits import TRAITS_BY_CHARACTER, Trait
from units import Enemy, PlayerCharacter, character_info
from ui import (
    ALLY_FACE_CROPS, BattleScreen, BLUE, CARD_W, CORAL, DESIGN_HEIGHT, DESIGN_WIDTH, GOLD, HEIGHT,
    INK, LINE, MINT, MUTED, ORDER_BOX, PANEL, PANEL_LIGHT, SCALE_X, SCALE_Y, TEXT, WIDTH,
)

import pico2d as p2d
from display import present_canvas


# Cell order in the three-column atlas, read from the top left.
MAP_SEALS = {
    "start": (0, "시작"), "battle": (1, "전투"), "elite": (2, "정예"),
    "shop": (3, "상점"), "reward": (4, "보상"), "heal": (4, "완전 회복"),
    "boss": (5, "층 보스"),
}
SEPIA = (66, 42, 27)
BRASS = (166, 121, 57)
LEATHER = (62, 35, 32)
MAP_NODE_HALF_HEIGHT = 58
BOSS_TEAR_OFFSET = 112
BOSS_TEAR_OVERLAP = 28
MAP_UNROLL_SECONDS = 0.85
MAP_SCROLL_EXIT_SECONDS = 0.80
MAP_SCROLL_ENTER_SECONDS = 0.55
# Horizontal bounds used by the floor definitions when placing route nodes.
MAP_LAYOUT_LEFT, MAP_LAYOUT_RIGHT = 330, 1410
RELIC_COLUMN_WIDTH = 180


@dataclass
class MapPan:
    start_x: int
    start_y: int
    pressed_node: str | None
    last_drag_y: int | None = None

    def move(self, x: int, y: int, scroll_y: int, maximum: int) -> int:
        previous_y = self.last_drag_y
        if previous_y is None:
            # Allow small movements while clicking a node.
            if max(abs(x - self.start_x), abs(y - self.start_y)) < 8:
                return scroll_y
            previous_y = self.start_y
        self.last_drag_y = y
        return max(0, min(maximum, scroll_y + previous_y - y))


class CampaignScreen(BattleScreen):
    def resume_after_pause(self, duration: float) -> None:
        super().resume_after_pause(duration)
        if self._unroll_started_at is not None:
            self._unroll_started_at += duration

    def __init__(
        self,
        asset_root,
        *,
        start_screen_image: p2d.Image | None = None,
        loading_progress: Callable[[float, str], None] | None = None,
    ):
        super().__init__(asset_root, loading_progress=loading_progress)
        self.start_screen_image = start_screen_image or p2d.load_image(
            str(asset_root / "images" / "start_screen.png")
        )
        self.cleared_start_image = p2d.load_image(str(asset_root / "images" / "start_screen_a.png"))
        self.title_cleared = False
        self.final_return_rect = (503, 94, 937, 170)
        self.record_back_rect = (535, 78, 905, 146)
        self.record_delete_rect = (315, 78, 515, 146)
        self.record_prev_rect = (347, 177, 507, 229)
        self.record_next_rect = (933, 177, 1093, 229)
        map_art = asset_root / "images" / "ui" / "stage_map"
        self.map_scroll = p2d.load_image(str(map_art / "scroll.png"))
        self.map_scroll_floor3 = p2d.load_image(str(map_art / "scroll_floor3.png"))
        self.map_seals = p2d.load_image(str(map_art / "seals.png"))
        self.map_binding = p2d.load_image(str(map_art / "binding.png"))
        self.map_nameplate = p2d.load_image(str(map_art / "nameplate.png"))
        self.start_rect = (535, 144, 905, 229)
        self.tutorial_rect = (535, 42, 710, 112)
        self.records_rect = (730, 42, 905, 112)
        self.tutorial_prev_rect = (370, 319, 570, 385)
        self.tutorial_next_rect = (870, 319, 1070, 385)
        self.noticeboard = Noticeboard(asset_root)
        self.confirm_rect = (566, 35, 874, 105)
        self.map_character_rects: dict[str, tuple[int, int, int, int]] = {}
        self.map_node_rects: dict[str, tuple[int, int, int, int]] = {}
        self.map_preview_enter_rect = (600, 177, 840, 241)
        self.map_preview_close_rect = (1054, 739, 1118, 787)
        self.map_viewport = (MAP_LAYOUT_LEFT + RELIC_COLUMN_WIDTH, 80, MAP_LAYOUT_RIGHT, 844)
        self._displayed_floor: FloorOne | FloorTwo | None = None
        self._unroll_started_at: float | None = None
        self.map_scrollbar_track_rect = (1380, 80, 1398, 830)
        self.map_scrollbar_thumb_rect: tuple[int, int, int, int] | None = None
        self.deck_preview_character_id: str | None = None
        self.deck_preview_close_rect = (1315, 738, 1380, 784)
        self.reward_choice_rects: list[tuple[int, int, int, int]] = []
        self.reward_skip_rect = (1024, 167, 1290, 225)
        self.reward_character_back_rect = (150, 152, 360, 201)
        self.reward_character_rects: list[tuple[int, int, int, int]] = []
        self.card_replace_rects: list[tuple[int, int, int, int]] = []
        self.card_replace_indices: list[int] = []
        self.card_replace_cancel_rect = (74, 115, 310, 170)
        shop_art = asset_root / "images" / "ui" / "shop"
        self.coin_icon = p2d.load_image(str(shop_art / "coin1.png"))
        self.shop_counter = p2d.load_image(str(shop_art / "counter.png"))
        self.shop_potion = p2d.load_image(str(shop_art / "potion.png"))
        self.shop_revive = p2d.load_image(str(shop_art / "revive.png"))
        if loading_progress:
            loading_progress(0.97, "스테이지 화면 준비 중")
        self.revive_cancel_rect = (610, 195, 830, 250)
        self.shop_offer_rects: list[tuple[int, int, int, int] | None] = []
        self.shop_reroll_rect = (902, 91, 1130, 170)
        self.shop_leave_rect = (1150, 91, 1385, 170)
        self.level_up_stat_rects: dict[str, tuple[int, int, int, int]] = {}
        self.level_up_spin_rect = (1050, 260, 1285, 350)
        self.level_up_result_confirm_rect = (1086, 110, 1309, 171)
        self.trait_choice_rects: list[tuple[int, int, int, int]] = []
        self.trait_choice_confirm_rect = (1086, 110, 1309, 171)
        self.trait_choice_background: p2d.Image | None = None
        self.trait_choice_portraits: dict[str, p2d.Image] = {}
        self.trait_choice_art: dict[str, p2d.Image] = {}
        self.growth_art: dict[str, p2d.Image] = {}
        self.relic_replace_rects: list[tuple[int, int, int, int]] = []
        self.relic_replace_cancel_rect = (580, 155, 860, 220)
        self.map_restart_rect = (50, 868, 202, 910)
        self.complete_rect = (540, 245, 900, 330)
        self.next_floor_complete_rect = (790, 385, 1130, 455)
        self.exit_cancel_rect = (468, 378, 686, 451)
        self.exit_confirm_rect = (754, 378, 972, 451)

    def _clear_page(self) -> None:
        p2d.clear_canvas()
        self.rect(0, 0, DESIGN_WIDTH, DESIGN_HEIGHT, INK)

    def draw_title(self, *, present: bool = True) -> None:
        self._clear_page()
        image = self.cleared_start_image if self.title_cleared else self.start_screen_image
        image.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
        title = "REDITUS ARCANUM"
        title_x, title_y, title_size = 720, 892, 58
        outline = self._text_image(title, (10, 13, 22), title_size, outline=5, font_role="title")
        outline.draw(round(title_x * SCALE_X), round((title_y - 2) * SCALE_Y), outline.w, outline.h)
        self.text(title_x, title_y, title, title_size, (255, 240, 203), centered=True, font_role="title")
        for rect, label, enabled, font_size in (
            (self.start_rect, "게임 시작", True, 26),
            (self.tutorial_rect, "튜토리얼", True, 20),
            (self.records_rect, "기록", True, 20),
        ):
            left, bottom, right, top = rect
            self.panel(left, bottom, right - left, top - bottom,
                       (52, 48, 42) if enabled else (40, 40, 42), GOLD if enabled else LINE)
            self.text((left + right) / 2, (bottom + top) / 2, label,
                      font_size, GOLD if enabled else MUTED, centered=True)
        if present:
            present_canvas()

    def draw_exit_confirmation(self, destination: str, cursor: int) -> None:
        self.panel(340, 330, 760, 300, (18, 24, 37), GOLD)
        leaving_game = destination == "quit"
        deleting_records = destination == "delete_records"
        leaving_shop = destination == "shop"
        title = ("상점을 나가시겠습니까?" if leaving_shop else
                 "기록을 모두 삭제하시겠습니까?" if deleting_records else
                 "게임을 종료하시겠습니까?" if leaving_game else
                 "시작 화면으로 돌아가시겠습니까?")
        self.text(720, 559, title, 26, GOLD, centered=True)
        if leaving_shop:
            self.text(720, 503, "나가면 이 상점으로 돌아올 수 없습니다.", 17, TEXT, centered=True)
        elif deleting_records:
            self.text(720, 503, "삭제한 클리어 기록은 복구할 수 없습니다.", 17, TEXT, centered=True)
        elif not leaving_game and not leaving_shop:
            self.text(720, 503, "현재 진행 상황은 저장되지 않습니다.", 17, TEXT, centered=True)
        cancel_label = "상점에 머물기" if leaving_shop else "취소" if deleting_records else "계속하기"
        confirm_label = (
            "나가기" if leaving_shop else "삭제" if deleting_records else
            "종료" if leaving_game else "처음으로"
        )
        for index, (rect, label) in enumerate((
            (self.exit_cancel_rect, cancel_label),
            (self.exit_confirm_rect, confirm_label),
        )):
            left, bottom, right, top = rect
            selected = index == cursor
            self.panel(
                left, bottom, right - left, top - bottom,
                (56, 53, 44) if selected else (35, 42, 55),
                GOLD if selected else LINE,
            )
            self.text((left + right) / 2, (bottom + top) / 2, label,
                      19, GOLD if selected else TEXT, centered=True)
        present_canvas()

    def exit_confirmation_choice_at(self, x: int, y: int) -> int | None:
        if self._inside(x, y, self.exit_cancel_rect):
            return 0
        if self._inside(x, y, self.exit_confirm_rect):
            return 1
        return None

    @staticmethod
    def record_page_count(records: list[int]) -> int:
        return max(1, (len(records) + 7) // 8)

    def draw_records(self, records: list[int], page: int, *, present: bool = True) -> None:
        self._clear_page()
        image = self.cleared_start_image if self.title_cleared else self.start_screen_image
        image.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
        self.panel(315, 175, 810, 600, (25, 31, 47), GOLD)
        self.text(720, 724, "클리어 기록", 31, GOLD, centered=True)
        if records:
            best = min(records)
            self.text(720, 665, f"최저 기록  {best}턴", 25, GOLD, centered=True)
            self.text(720, 622, f"총 {len(records)}회 클리어", 15, TEXT, centered=True)
            self.line(375, 594, 1065, 594, LINE)
            page = max(0, min(page, self.record_page_count(records) - 1))
            for row, index in enumerate(range(len(records) - page * 8 - 1,
                                              max(-1, len(records) - (page + 1) * 8 - 1), -1)):
                turns = records[index]
                label = f"{index + 1}번째 클리어  ·  {turns}턴"
                if turns == best:
                    label += "  ★"
                self.text(720, 551 - row * 43, label, 17, GOLD if turns == best else TEXT, centered=True)
        else:
            self.text(720, 460, "아직 클리어 기록이 없습니다.", 18, TEXT, centered=True)
        pages = self.record_page_count(records)
        self.text(720, 202, f"{page + 1} / {pages}", 15, TEXT, centered=True)
        if page > 0:
            left, bottom, right, top = self.record_prev_rect
            self.panel(left, bottom, right - left, top - bottom, (52, 48, 42), GOLD)
            self.text((left + right) / 2, (bottom + top) / 2, "이전", 16, GOLD, centered=True)
        if page + 1 < pages:
            left, bottom, right, top = self.record_next_rect
            self.panel(left, bottom, right - left, top - bottom, (52, 48, 42), GOLD)
            self.text((left + right) / 2, (bottom + top) / 2, "다음", 16, GOLD, centered=True)
        left, bottom, right, top = self.record_back_rect
        self.panel(left, bottom, right - left, top - bottom, (52, 48, 42), GOLD)
        self.text((left + right) / 2, (bottom + top) / 2, "시작 화면으로", 20, GOLD, centered=True)
        if records:
            left, bottom, right, top = self.record_delete_rect
            self.panel(left, bottom, right - left, top - bottom, (48, 37, 43), (205, 119, 116))
            self.text((left + right) / 2, (bottom + top) / 2, "기록 삭제", 19,
                      (244, 188, 178), centered=True)
        if present:
            present_canvas()

    def draw_final_credits(self, turns: int, *, present: bool = True) -> None:
        self._clear_page()
        self.cleared_start_image.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
        self.panel(350, 793, 740, 91, (25, 31, 47), GOLD)
        self.text(720, 838, "플레이해주셔서 감사합니다", 32, GOLD, centered=True)
        self.panel(445, 405, 550, 179, (25, 31, 47), GOLD)
        self.text(720, 523, "클리어에 소요된 턴 수", 25, TEXT, centered=True)
        self.text(720, 449, f"{turns}턴", 38, GOLD, centered=True)
        left, bottom, right, top = self.final_return_rect
        self.panel(left, bottom, right - left, top - bottom, (52, 48, 42), GOLD)
        self.text(720, (bottom + top) / 2, "시작 화면으로 돌아가기", 22, GOLD, centered=True)
        if present:
            present_canvas()

    def final_return_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.final_return_rect)

    def draw_character_select(
        self, offers: list[str], selected_id: str | None, elapsed: float | None = None,
        *, present: bool = True,
    ) -> None:
        p2d.clear_canvas()
        self.noticeboard.draw(self, offers, selected_id, elapsed)
        if elapsed is None:
            left, bottom, right, top = self.confirm_rect
            edge = GOLD if selected_id else LINE
            self.panel(left, bottom, right - left, top - bottom, (32, 51, 51) if selected_id else PANEL, edge)
            label = "동행자를 선택하세요"
            if selected_id:
                name = character_info(selected_id)["name"].split(" · ", 1)[0]
                particle = "과" if (ord(name[-1]) - ord("가")) % 28 else "와"
                label = f"{name}{particle} 출발"
            self.text((left + right) / 2, (top + bottom) / 2, label, 26, edge if selected_id else MUTED, centered=True)
            if self.deck_preview_character_id:
                self._draw_deck_preview(self.deck_preview_character_id, None)
        if present:
            present_canvas()

    def draw_map(
        self,
        floor_map: FloorOne | FloorTwo,
        character_id: str,
        notice: str = "",
        decks: dict[str, list[SkillCard]] | None = None,
        coins: int = 0,
        party: list[PlayerCharacter] | None = None,
        relic_ids: list[str] | None = None,
        scroll_y: int = 0,
        preview_node: MapNode | None = None,
        preview_enemies: list[Enemy] | None = None,
        *,
        unroll_inset: int | None = None,
        map_offset_x: int = 0,
        interactive: bool = True,
        present: bool = True,
    ) -> None:
        p2d.clear_canvas()
        self.rect(0, 0, DESIGN_WIDTH, DESIGN_HEIGHT, (35, 26, 24))
        self.map_node_rects.clear()
        self.map_character_rects.clear()
        self.keyword_tooltips.clear()
        left, bottom, right, top = self.map_viewport
        map_center_x = (left + right) // 2
        self.text(map_center_x, 919, floor_map.floor_title, 30, GOLD, centered=True, font_role="heading")
        self._draw_coin_label(388, 925, str(coins), 17, GOLD)
        if relic_ids:
            relic_x = MAP_LAYOUT_LEFT + 12
            self.text(relic_x, 816, f"보유 유물  {len(relic_ids)} / {MAX_RELICS}", 16, GOLD)
            for index, relic_id in enumerate(relic_ids[:MAX_RELICS]):
                self._draw_relic_slot(relic_id, relic_x, 738 - index * 70, show_name=True)
        if interactive:
            self.panel(self.map_restart_rect[0], self.map_restart_rect[1], self.map_restart_rect[2] - self.map_restart_rect[0], self.map_restart_rect[3] - self.map_restart_rect[1], LEATHER, BRASS)
            self.text((self.map_restart_rect[0] + self.map_restart_rect[2]) / 2, 889, "처음으로", 13, MUTED, centered=True)

        maximum = self.max_map_scroll(floor_map)
        scroll_y = max(0, min(scroll_y, maximum))
        inset = (
            self._map_unroll_inset(floor_map, monotonic())
            if unroll_inset is None else unroll_inset
        )
        renderer = p2d.pico2d.renderer
        self._draw_scroll_paper(scroll_y, maximum, inset, floor_map, map_offset_x)
        bottom += inset
        top -= inset
        clip = p2d.SDL_Rect(round(left * SCALE_X), HEIGHT - round(top * SCALE_Y),
                            round((right - left) * SCALE_X), round((top - bottom) * SCALE_Y))
        p2d.SDL_RenderSetClipRect(renderer, clip)
        try:
            if floor_map.floor_number == 3:
                self._draw_boss_region(floor_map.nodes["boss3"].y - scroll_y, map_offset_x)
            for source_id, target_id in floor_map.edges:
                source, target = floor_map.nodes[source_id], floor_map.nodes[target_id]
                color = SEPIA if source.cleared or target.unlocked else (134, 105, 76)
                if target_id == "boss3":
                    color = BRASS
                self.line(self._map_node_x(source) + map_offset_x, source.y - scroll_y,
                          self._map_node_x(target) + map_offset_x, target.y - scroll_y, color)
            for node in floor_map.nodes.values():
                self._draw_map_node(node, scroll_y, map_offset_x)
        finally:
            p2d.SDL_RenderSetClipRect(renderer, None)
        if floor_map.floor_number == 3:
            self._draw_scroll_top_rod(self.map_scroll_floor3, self.map_viewport[3] - inset, map_offset_x)
        self._draw_route_panel(character_id, party, floor_map.floor_number)
        if interactive and self.map_is_open(floor_map):
            self._draw_map_scrollbar(floor_map, scroll_y)
        else:
            self.map_node_rects.clear()
            self.map_scrollbar_thumb_rect = None

        hint = "휠 또는 왼쪽 버튼 드래그로 지도 이동 · 진행 가능한 노드를 선택하세요" if maximum else "진행 가능한 노드를 선택하세요"
        if interactive and (notice or self.map_is_open(floor_map)):
            self.text(map_center_x, 20, notice[:62] or hint, 14, GOLD if notice else (211, 191, 163), centered=True)
        if interactive and self.deck_preview_character_id:
            self._draw_deck_preview(
                self.deck_preview_character_id,
                decks.get(self.deck_preview_character_id) if decks else None,
                next((hero for hero in party or [] if hero.unit_id == self.deck_preview_character_id), None),
            )
        elif interactive:
            self._draw_keyword_tooltip()
        if interactive and preview_node is not None and preview_enemies is not None:
            self.draw_map_node_preview(preview_node, preview_enemies)
        if present:
            present_canvas()

    def _draw_boss_region(self, boss_y: int, map_offset_x: int = 0) -> None:
        left, bottom, right, top = self.map_viewport
        # Overlap the paper's top crop even at the highest jagged points.
        left += 68 + map_offset_x
        right += map_offset_x - 68
        lower_edge = boss_y - BOSS_TEAR_OFFSET - BOSS_TEAR_OVERLAP
        if lower_edge - 24 >= top:
            return
        # Keep the torn edge and stars in the same place while the map scrolls.
        rng = Random(37)
        step = 18
        jagged = [rng.randint(-24, 24) for _ in range((right - left) // step + 2)]
        for offset in range(0, right - left, 2):
            index, rest = divmod(offset, step)
            edge = lower_edge + round((jagged[index] * (step - rest) + jagged[index + 1] * rest) / step)
            if edge < top:
                x = left + offset
                self.rect(x, max(bottom, edge), 2, top - max(bottom, edge), (12, 11, 22))
                if edge >= bottom:
                    self.rect(x, edge - 3, 2, 3, (77, 58, 72))
        for _ in range(80):
            x = rng.randint(left + 12, right - 18)
            y = lower_edge + rng.randint(29, 365)
            size = rng.choice((1, 1, 2, 4))
            if bottom <= y <= top:
                self.line(x - size, y, x + size, y, (186, 170, 206))
                if size > 1:
                    self.line(x, y - size, x, y + size, (186, 170, 206))

    def _draw_route_panel(
        self,
        character_id: str,
        party: list[PlayerCharacter] | None = None,
        floor_number: int = 1,
    ) -> None:
        self.image_stretched(self.map_binding, 20, 44, 308, 807)
        party = party or []
        party_ids = [hero.unit_id for hero in party] if party else [character_id]
        self.text(177, 808, f"동행자  {len(party_ids)} / 4", 22, GOLD, centered=True)
        slot_rects = ((48, 618, 306, 780), (48, 448, 306, 610), (48, 278, 306, 440), (48, 108, 306, 270))
        for index, rect in enumerate(slot_rects):
            member_id = party_ids[index] if index < len(party_ids) else None
            if member_id:
                hero = party[index] if party else None
                data = character_info(member_id)
                self.map_character_rects[member_id] = rect
                self.panel(rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1], LEATHER, BRASS)
                self.image(self.portraits[member_id], rect[0] + 64, rect[1] + 81, 108, 162)
                info_x = rect[0] + 155
                name = (hero.name if hero else data["name"]).split(" · ", 1)[0]
                hp_text = f"HP {hero.hp}/{hero.max_hp}" if hero else f"HP {data['hp']}"
                attack = hero.attack if hero else data["attack"]
                speed = hero.speed if hero else data["speed"]
                level = hero.level if hero else 1
                self.text(info_x, rect[1] + 137, f"{name} · Lv.{level}", 14, data["accent"])
                self.text(info_x, rect[1] + 111, hp_text, 12, TEXT)
                self._bar(info_x, rect[1] + 93, 82, 5, hero.hp / hero.max_hp if hero else 1.0, (180, 91, 72))
                self.text(info_x, rect[1] + 76, f"ATK {attack} · SPD {speed}", 12, (216, 193, 166))
                if hero and hero.bonus_traits:
                    self.text(info_x, rect[1] + 51, f"추가 특성 {len(hero.bonus_traits)}/3", 10, MINT)
                self.text(info_x, rect[1] + 20, "터치하여 덱 보기" if self.mobile_mode else "클릭하여 덱 보기", 9, GOLD)
            else:
                self.rect(rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1], BRASS, filled=False)
                self.text(rect[0] + 64, rect[1] + 81, "◇", 24, BRASS, centered=True)
                self.text(rect[0] + 158, rect[1] + 95, "영입 대기 슬롯", 11, MUTED)
        self.text(58, 87, f"층 진행  {floor_number} / 3", 13, GOLD)

    def map_is_open(self, floor_map: FloorOne | FloorTwo) -> bool:
        return self._displayed_floor is floor_map and self._unroll_started_at is None

    def _map_unroll_inset(self, floor_map: FloorOne | FloorTwo, now: float) -> int:
        # A fresh run creates a new floor object even when the floor number repeats.
        if self._displayed_floor is not floor_map:
            self._displayed_floor = floor_map
            self._unroll_started_at = now
        if self._unroll_started_at is None:
            return 0
        progress = (now - self._unroll_started_at) / MAP_UNROLL_SECONDS
        if progress >= 1.0:
            self._unroll_started_at = None
            return 0
        eased = progress * progress * (3 - 2 * progress)
        height = self.map_viewport[3] - self.map_viewport[1]
        return round((height - 4) / 2 * (1 - eased))

    def map_fold_inset(self, progress: float) -> int:
        progress = max(0.0, min(1.0, progress))
        eased = progress * progress * (3 - 2 * progress)
        height = self.map_viewport[3] - self.map_viewport[1]
        return round((height - 4) / 2 * eased)

    def _draw_scroll_paper(
        self, scroll_y: int, maximum: int, inset: int,
        floor_map: FloorOne | FloorTwo, map_offset_x: int = 0,
    ) -> None:
        left, bottom, right, top = self.map_viewport
        scroll_image = self.map_scroll_floor3 if floor_map.floor_number == 3 else self.map_scroll
        x = round(((left + right) / 2 + map_offset_x) * SCALE_X)
        width = round((right - left - 24) * SCALE_X)
        height = top - bottom
        # Bottom-origin source rows for the exposed paper between the two rolls.
        body_start, body_end = 128, 1396
        # The third-floor artwork ends at the tear in map coordinates, so the
        # artwork and torn edge move by the same amount when the map scrolls.
        hidden_top = 0
        if floor_map.floor_number == 3:
            tear_world_y = floor_map.nodes["boss3"].y - BOSS_TEAR_OFFSET
            ratio = (body_end - body_start) / (tear_world_y - bottom)
            tear_y = tear_world_y - scroll_y
            hidden_top = max(0, min(height - 2 * inset - 1, top - inset - tear_y))
        else:
            texture_height = min(body_end - body_start, height + maximum)
            ratio = texture_height / (height + maximum)
        low = body_start + round((scroll_y + inset) * ratio)
        high = body_start + round((scroll_y + height - inset - hidden_top) * ratio)
        for src_y, src_h, dst_y, dst_h in (
            (low, high - low, bottom + inset, height - 2 * inset - hidden_top),
            (58, body_start - 58, bottom + inset - 42, 42),
        ):
            scroll_image.clip_draw(
                0, src_y, scroll_image.w, src_h, x,
                round((dst_y + dst_h / 2) * SCALE_Y), width, round(dst_h * SCALE_Y),
            )
        if floor_map.floor_number != 3:
            self._draw_scroll_top_rod(scroll_image, top - inset, map_offset_x)

    def _draw_scroll_top_rod(
        self, scroll_image: p2d.Image, bottom_y: int, map_offset_x: int = 0,
    ) -> None:
        left, _, right, _ = self.map_viewport
        scroll_image.clip_draw(
            0, 1396, scroll_image.w, 1474 - 1396,
            round(((left + right) / 2 + map_offset_x) * SCALE_X), round((bottom_y + 21) * SCALE_Y),
            round((right - left - 24) * SCALE_X), round(42 * SCALE_Y),
        )

    def max_map_scroll(self, floor_map: FloorOne | FloorTwo) -> int:
        if floor_map.floor_number < 2:
            return 0
        highest_node = max(node.y for node in floor_map.nodes.values()) + MAP_NODE_HALF_HEIGHT
        return max(0, highest_node - self.map_viewport[3])

    def _draw_map_scrollbar(self, floor_map: FloorOne | FloorTwo, scroll_y: int) -> None:
        self.map_scrollbar_thumb_rect = None
        maximum = self.max_map_scroll(floor_map)
        if maximum <= 0:
            return
        x0, y0, x1, y1 = self.map_scrollbar_track_rect
        track_height = y1 - y0
        content_height = self.map_viewport[3] - self.map_viewport[1] + maximum
        thumb_height = max(64, round(track_height * track_height / content_height))
        thumb_height = min(track_height, thumb_height)
        thumb_range = track_height - thumb_height
        thumb_bottom = y0 + round(thumb_range * scroll_y / maximum)
        self.panel(x0, y0, x1 - x0, track_height, LEATHER, BRASS)
        self.map_scrollbar_thumb_rect = (x0, thumb_bottom, x1, thumb_bottom + thumb_height)
        self.panel(x0 + 2, thumb_bottom, x1 - x0 - 4, thumb_height, BRASS, GOLD)

    def can_pan_map_at(self, x: int, y: int, floor_map: FloorOne | FloorTwo) -> bool:
        return self._inside(x, y, self.map_viewport) and self.max_map_scroll(floor_map) > 0

    def map_scrollbar_thumb_at(self, x: int, y: int) -> bool:
        return self.map_scrollbar_thumb_rect is not None and self._inside(x, y, self.map_scrollbar_thumb_rect)

    def map_scrollbar_track_at(self, x: int, y: int) -> bool:
        return self.map_scrollbar_thumb_rect is not None and self._inside(x, y, self.map_scrollbar_track_rect)

    def map_scrollbar_drag_offset(self, y: int) -> int:
        if self.map_scrollbar_thumb_rect is None:
            return 0
        return y - self.map_scrollbar_thumb_rect[1]

    def map_scroll_from_thumb_bottom(self, thumb_bottom: int, floor_map: FloorOne | FloorTwo) -> int:
        maximum = self.max_map_scroll(floor_map)
        if maximum <= 0 or self.map_scrollbar_thumb_rect is None:
            return 0
        track_bottom, track_top = self.map_scrollbar_track_rect[1], self.map_scrollbar_track_rect[3]
        thumb_height = self.map_scrollbar_thumb_rect[3] - self.map_scrollbar_thumb_rect[1]
        usable_range = track_top - track_bottom - thumb_height
        if usable_range <= 0:
            return 0
        position = max(0, min(usable_range, thumb_bottom - track_bottom))
        return round(maximum * position / usable_range)

    def _map_node_x(self, node: MapNode) -> int:
        left, _, right, _ = self.map_viewport
        fraction = (node.x - MAP_LAYOUT_LEFT) / (MAP_LAYOUT_RIGHT - MAP_LAYOUT_LEFT)
        return round(left + fraction * (right - left))

    def _draw_map_dialog_frame(self, left: int, bottom: int, right: int, top: int) -> None:
        """Resize the existing ornamental frame while preserving its corners."""
        frame = self.timing_ui_sprites["panel"]
        source_x = (0, 54, frame.w - 54, frame.w)
        source_y = (0, 46, frame.h - 46, frame.h)
        target_x = (left, left + 48, right - 48, right)
        target_y = (bottom, bottom + 42, top - 42, top)
        for column in range(3):
            for row in range(3):
                x0, x1 = target_x[column:column + 2]
                y0, y1 = target_y[row:row + 2]
                frame.clip_draw(
                    source_x[column], source_y[row],
                    source_x[column + 1] - source_x[column],
                    source_y[row + 1] - source_y[row],
                    round((x0 + x1) / 2 * SCALE_X),
                    round((y0 + y1) / 2 * SCALE_Y),
                    round((x1 - x0) * SCALE_X),
                    round((y1 - y0) * SCALE_Y),
                )

    def draw_map_node_preview(self, node: MapNode, enemies: list[Enemy]) -> None:
        """Show the selected combat stage without entering its prepared battle."""
        self._draw_map_dialog_frame(300, 145, 1140, 800)
        kind = "최종 보스" if node.node_id == "boss3" else MAP_SEALS[node.kind][1]
        self.image_stretched(self.map_nameplate, 343, 713, 690, 82)
        self.text(688, 752, f"{kind} · {node.title}", 27, SEPIA, centered=True, font_role="heading")
        close = self.map_preview_close_rect
        close_x, close_y = (close[0] + close[2]) / 2, (close[1] + close[3]) / 2
        self.circle(close_x, close_y, 27, LEATHER, filled=True)
        self.circle(close_x, close_y, 27, GOLD if self._inside(*self.mouse_position, close) else BRASS)
        self.text((close[0] + close[2]) / 2, (close[1] + close[3]) / 2, "X", 24, GOLD, centered=True)
        self.line(352, 704, 1088, 704, BRASS)

        self.text(365, 675, f"등장 적 · {len(enemies)}명", 18, GOLD)
        columns = min(3, len(enemies)) if len(enemies) != 4 else 2
        rows = (len(enemies) + columns - 1) // columns
        cell_width = 740 // columns
        cell_height = 360 // rows
        for index, enemy in enumerate(enemies):
            row, column = divmod(index, columns)
            x = 350 + column * cell_width
            y = 276 + (rows - row - 1) * cell_height
            self.panel(x, y, cell_width - 12, cell_height - 10, (21, 32, 42), BRASS)
            sprite = self.enemy_sprites.get(enemy.sprite_id)
            if sprite:
                max_width, max_height = cell_width - 38, cell_height - 120
                image = sprite.image
                scale = min(max_width / image.w, max_height / image.h)
                self.image(image, x + (cell_width - 12) / 2,
                           y + 104 + max_height / 2, round(image.w * scale), round(image.h * scale))
            name_limit = 12 if columns == 3 else 18
            name = enemy.name if len(enemy.name) <= name_limit else enemy.name[:name_limit - 1] + "…"
            center_x = x + (cell_width - 12) / 2
            plate_width = min(cell_width - 26, 330)
            self.image_stretched(self.map_nameplate, center_x - plate_width / 2, y + 2, plate_width, 90)
            self.text(center_x, y + 70, name, 16, SEPIA, centered=True)
            self.text(center_x, y + 49, f"HP {enemy.max_hp}", 14, SEPIA, centered=True)
            self.text(center_x, y + 29, f"ATK {enemy.attack} · SPD {enemy.speed}", 14, SEPIA, centered=True)

        enter = self.map_preview_enter_rect
        hovered = self._inside(*self.mouse_position, enter)
        self.image_stretched(self.map_nameplate, enter[0], enter[1], enter[2] - enter[0], enter[3] - enter[1])
        self.text((enter[0] + enter[2]) / 2, (enter[1] + enter[3]) / 2,
                  "진입", 23 if hovered else 21, SEPIA, centered=True, font_role="heading")
        self.text(720, 161, "Space: 진입  ·  Esc: 닫기", 12, MUTED, centered=True)

    def map_preview_enter_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.map_preview_enter_rect)

    def map_preview_close_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.map_preview_close_rect)

    def _draw_map_node(self, node: MapNode, scroll_y: int, map_offset_x: int = 0) -> None:
        x, y = self._map_node_x(node) + map_offset_x, node.y - scroll_y
        bottom = max(self.map_viewport[1], y - MAP_NODE_HALF_HEIGHT)
        top = min(self.map_viewport[3], y + MAP_NODE_HALF_HEIGHT)
        if bottom >= top:
            return
        self.map_node_rects[node.node_id] = (x - 90, bottom, x + 90, top)
        state = node.state
        index, label = MAP_SEALS[node.kind]
        if node.node_id == "boss3":
            label = "최종 보스"
        if node.starred:
            label = "각성"
        cell = self.map_seals.w // 3
        seal_y = y + 12
        if state == "available":
            self.circle(x, seal_y, 46, SEPIA, filled=True)
            self.circle(x, seal_y, 44, GOLD, filled=True)
            self.circle(x, seal_y, 40, SEPIA)
        self.map_seals.opacify(0.70 if state == "locked" else 1.0)
        self.map_seals.clip_draw(
            (index % 3) * cell, (1 - index // 3) * cell, cell, cell,
            round(x * SCALE_X), round(seal_y * SCALE_Y),
            round(92 * min(SCALE_X, SCALE_Y)), round(92 * min(SCALE_X, SCALE_Y)),
        )
        self.map_seals.opacify(1.0)
        if node.kind == "heal":
            heal_color = MINT if state != "locked" else (105, 138, 129)
            self.circle(x, seal_y, 48, heal_color)
            self.circle(x + 33, seal_y + 26, 13, SEPIA, filled=True)
            self.rect(x + 24, seal_y + 23, 18, 6, heal_color)
            self.rect(x + 30, seal_y + 17, 6, 18, heal_color)
        if state == "cleared":
            self.circle(x + 28, seal_y - 8, 12, (35, 90, 77), filled=True)
            self.line(x + 22, seal_y - 7, x + 26, seal_y - 12, TEXT)
            self.line(x + 26, seal_y - 12, x + 34, seal_y - 2, TEXT)
        self.image_stretched(self.map_nameplate, x - 90, y - 58, 180, 55)
        self.text(x, y - 22, label, 21, SEPIA, centered=True, font_role="heading")
        status = {"available": "진행 가능", "cleared": "완료", "locked": "잠김"}[state]
        self.text(x, y - 40, f"{node.title} · {status}", 14, SEPIA, centered=True)

    def _draw_deck_preview(
        self, character_id: str, deck_cards: list[SkillCard] | None,
        hero: PlayerCharacter | None = None,
    ) -> None:
        data = character_info(character_id)
        cards = deck_cards if deck_cards is not None else starter_deck(character_id)
        self.panel(330, 160, 1080, 640, (18, 24, 37), GOLD)
        self.text(870, 756, f"{data['name']} · 스킬 덱", 25, data["accent"], centered=True)
        self.text(870, 720, f"일반 카드 {normal_card_count(cards)}/{MAX_DECK_SIZE} · 궁극 {len(cards) - normal_card_count(cards)}", 13, MUTED, centered=True)
        if hero and hero.bonus_traits:
            names = [trait.name for trait in TRAITS_BY_CHARACTER[character_id] if trait.key in hero.bonus_traits]
            self.text(870, 692, "추가 특성 · " + " · ".join(names), 13, MINT, centered=True)
        close = self.deck_preview_close_rect
        self.panel(close[0], close[1], close[2] - close[0], close[3] - close[1], PANEL_LIGHT, GOLD)
        self.text((close[0] + close[2]) / 2, (close[1] + close[3]) / 2, "닫기", 13, GOLD, centered=True)
        card_width = 164
        card_height = round(card_width * 188 / 140)
        card_gap = 18
        row_count = max(1, (len(cards) + 4) // 5)
        for index, card in enumerate(cards):
            row = index // 5
            row_start = row * 5
            row_items = min(5, len(cards) - row_start)
            total_width = card_width * row_items + card_gap * (row_items - 1)
            first_x = 870 - total_width / 2
            card_x = first_x + (index - row_start) * (card_width + card_gap)
            card_y = 360 if row_count == 1 else (455 if row == 0 else 207)
            center_x = card_x + card_width / 2
            center_y = card_y + card_height / 2
            content_scale = card_height / 188
            self._draw_ultimate_card_glow(card, center_x, center_y, card_width, card_height)
            self._draw_card_rect(center_x, center_y, card_width, card_height, (31, 37, 50), inset=8)
            self._draw_card_illustration(
                character_id, card, center_x, center_y, card_width, card_height
            )
            self._draw_card_title(center_x, card_y + card_height - 22 * content_scale, card, round(13 * content_scale), GOLD)
            self._draw_card_description(card, center_x, center_y, card_width, card_height)
            effect_color = MINT if card.status_key else MUTED
            card_label = "궁극 · 즉시 발동" if card.ultimate_owner_id else f"×{card.power:.2f} · {card.short_effect()}"
            self.text(center_x, card_y + 20 * content_scale, card_label, round(10 * content_scale), effect_color, centered=True)
            self.image(self.card_frames[character_id], center_x, center_y, card_width, card_height)

    def toggle_deck_preview(self, character_id: str) -> None:
        self.deck_preview_character_id = None if self.deck_preview_character_id == character_id else character_id

    def close_deck_preview(self) -> None:
        self.deck_preview_character_id = None

    def draw_reward_choice(
        self,
        character_id: str,
        reward_options: list[tuple[str, SkillCard]],
        cursor: int,
        coins: int = 0,
        floor_number: int = 1,
        *,
        title: str = "전투 승리 · 스킬 보상",
        allow_skip: bool = False,
        present: bool = True,
    ) -> None:
        self._clear_page()
        background = self.battle_background_for_floor(floor_number)
        background.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
        self.panel(110, 140, 1220, 680, (18, 24, 37), GOLD)
        data = character_info(character_id)
        self.text(720, 777, title, 29, GOLD, centered=True)
        self.text(1180, 777, f"코인 {coins}", 16, GOLD, centered=True)
        self.text(720, 738, "추가할 스킬을 선택하세요", 16, TEXT, centered=True)
        self.reward_choice_rects.clear()
        if allow_skip:
            left, bottom, right, top = self.reward_skip_rect
            self.panel(left, bottom, right - left, top - bottom, PANEL_LIGHT, GOLD)
            self.text((left + right) / 2, (bottom + top) / 2,
                      f"보상 포기 · +{SKIP_CARD_REWARD_COINS} 코인", 16, GOLD, centered=True)
        if not reward_options:
            self.text(720, 475, "선택할 스킬이 없습니다.", 18, MUTED, centered=True)
            if present:
                present_canvas()
            return

        card_width = min(220, (1120 - 24 * (len(reward_options) - 1)) // len(reward_options))
        card_height = round(card_width * 188 / 140)
        card_gap = 24
        total_width = card_width * len(reward_options) + card_gap * (len(reward_options) - 1)
        first_x = 720 - total_width / 2
        card_y = 320
        content_scale = card_height / 188
        for index, (source_name, card) in enumerate(reward_options):
            card_x = first_x + index * (card_width + card_gap)
            center_x = card_x + card_width / 2
            center_y = card_y + card_height / 2
            rect = (round(card_x), card_y, round(card_x + card_width), card_y + card_height)
            self.reward_choice_rects.append(rect)
            self._draw_ultimate_card_glow(card, center_x, center_y, card_width, card_height)
            if index == cursor:
                self._draw_card_rect(center_x, center_y, card_width, card_height, GOLD, inset=-5, filled=False)
            self._draw_card_rect(center_x, center_y, card_width, card_height, (31, 37, 50), inset=8)
            frame_id = card.ultimate_owner_id or character_id
            self._draw_card_illustration(frame_id, card, center_x, center_y, card_width, card_height)
            self.text(center_x, card_y + card_height + 18, source_name, 13, MUTED, centered=True)
            self.text(center_x, card_y + card_height - 22 * content_scale, card.name, round(13 * content_scale), GOLD, centered=True, font_role="heading")
            self._draw_card_description(
                card, center_x, center_y, card_width, card_height,
                lines=(card.player_description or card.description).splitlines(),
            )
            effect_color = MINT if card.status_key else MUTED
            display_power = card.power * PLAYER_CARD_DAMAGE_SCALE if card.source_enemy_id else card.power
            card_label = "궁극 · 즉시 발동" if card.ultimate_owner_id else f"×{display_power:.2f} · {card.short_effect()}"
            self.text(center_x, card_y + 20 * content_scale, card_label, round(10 * content_scale), effect_color, centered=True)
            self.image(self.card_frames[frame_id], center_x, center_y, card_width, card_height)
        self.text(720, 205, "카드를 터치하여 선택" if self.mobile_mode else "카드에 커서를 올려 강조 표시 · 클릭하여 선택", 14, MUTED, centered=True)
        if present:
            present_canvas()

    def reward_skip_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.reward_skip_rect)

    def reward_choice_at(self, x: int, y: int) -> int | None:
        for index, rect in enumerate(self.reward_choice_rects):
            if self._inside(x, y, rect):
                return index
        return None

    def draw_reward_character_choice(
        self,
        card: SkillCard,
        source_name: str,
        party: list[PlayerCharacter],
        decks: dict[str, list[SkillCard]],
        cursor: int,
        coins: int = 0,
        floor_number: int = 1,
        *,
        shop_purchase: bool = False,
        present: bool = True,
    ) -> None:
        self._clear_page()
        background = self.battle_background_for_floor(floor_number)
        background.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
        self.panel(110, 140, 1220, 680, (18, 24, 37), GOLD)
        self.text(720, 777, "상점 · 카드 추가 대상" if shop_purchase else "카드 보상 · 추가 대상", 29, GOLD, centered=True)
        self.text(1180, 777, f"코인 {coins}", 16, GOLD, centered=True)
        self.text(720, 738, "선택한 스킬을 추가할 캐릭터를 고르세요", 16, TEXT, centered=True)

        preview_rect = (150, 245, 500, 700)
        self.panel(
            preview_rect[0],
            preview_rect[1],
            preview_rect[2] - preview_rect[0],
            preview_rect[3] - preview_rect[1],
            PANEL,
            LINE,
        )
        source_label = "상점에서 구매" if shop_purchase else "공용 스킬 보상" if source_name == "공용 스킬" else f"{source_name}에게서 획득"
        self.text(325, 665, source_label, 15, CORAL, centered=True)
        card_width = 178
        card_height = round(card_width * 188 / 140)
        card_x, card_y = 236, 359
        center_x = card_x + card_width / 2
        center_y = card_y + card_height / 2
        content_scale = card_height / 188
        self._draw_card_rect(center_x, center_y, card_width, card_height, (31, 37, 50), inset=8)
        self._draw_card_illustration("enemy", card, center_x, center_y, card_width, card_height)
        self.text(
            center_x,
            card_y + card_height - 22 * content_scale,
            card.name,
            round(13 * content_scale),
            CORAL,
            centered=True,
        )
        self._draw_card_description(card, center_x, center_y, card_width, card_height)
        effect_color = MINT if card.status_key else MUTED
        self.text(
            center_x,
            card_y + 20 * content_scale,
            f"×{card.power:.2f} · {card.short_effect()}",
            round(10 * content_scale),
            effect_color,
            centered=True,
        )
        self.image(self.card_frames["enemy"], center_x, center_y, card_width, card_height)

        self.panel(505, 225, 330, 475, PANEL, LINE)
        self.panel(850, 190, 440, 510, PANEL, LINE)
        self.text(670, 716, "카드 추가 대상", 17, GOLD, centered=True)
        self.text(1070, 716, "보유 스킬 덱", 17, GOLD, centered=True)
        slots = [(518, 576 - index * 110) for index in range(len(party))]
        self.reward_character_rects.clear()
        for index, hero in enumerate(party):
            slot_x, slot_y = slots[index]
            rect = (slot_x, slot_y, slot_x + 304, slot_y + 100)
            self.reward_character_rects.append(rect)
            hovered = index == cursor
            edge = GOLD if hovered else hero.accent
            fill = (48, 45, 40) if hovered else PANEL
            self.panel(rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1], fill, edge)
            self.image(self.portraits[hero.unit_id], rect[0] + 52, rect[1] + 51, 55, 82)
            short_name = hero.name.split(" · ", 1)[0]
            self.text(rect[0] + 101, rect[1] + 77, short_name, 15, hero.accent)
            self.text(rect[0] + 240, rect[1] + 77, f"Lv.{hero.level}", 11, MUTED)
            self.text(rect[0] + 101, rect[1] + 53, f"HP {hero.hp}/{hero.max_hp}", 11, TEXT)
            self.text(rect[0] + 101, rect[1] + 33, f"ATK {hero.attack}", 11, TEXT)
            self.text(rect[0] + 207, rect[1] + 33, f"SPD {hero.effective_speed()}", 11, TEXT)
            self.text(rect[0] + 101, rect[1] + 13,
                      f"덱 {normal_card_count(decks.get(hero.unit_id, []))}/{MAX_DECK_SIZE}", 11, GOLD)

        if 0 <= cursor < len(party):
            hero = party[cursor]
            deck_cards = decks.get(hero.unit_id, [])
            self.text(1070, 678, f"{hero.name.split(' · ', 1)[0]} · {normal_card_count(deck_cards)}/{MAX_DECK_SIZE}",
                      13, hero.accent, centered=True)
            card_width = 116
            card_height = round(card_width * 188 / 140)
            for index, deck_card in enumerate(card for card in deck_cards if not card.ultimate_owner_id):
                row, column = divmod(index, 3)
                card_x = 880 + column * 132
                card_y = 508 - row * 158
                self._draw_skill_card_face(
                    hero, deck_card,
                    card_x + card_width / 2, card_y + card_height / 2,
                    card_width / CARD_W,
                )
        else:
            self.text(1070, 450, "캐릭터를 터치해 선택하세요" if self.mobile_mode else "캐릭터에 커서를 올려 덱을 확인하세요", 15, MUTED, centered=True)

        left, bottom, right, top = self.reward_character_back_rect
        self.panel(left, bottom, right - left, top - bottom, PANEL_LIGHT, LINE)
        self.text((left + right) / 2, (bottom + top) / 2, "상점으로" if shop_purchase else "보상 다시 고르기", 15, TEXT, centered=True)
        self.text(800, 158, "캐릭터를 터치하여 카드 추가" if self.mobile_mode else "캐릭터에 커서를 올려 덱 확인 · 클릭하여 카드 추가", 14, MUTED, centered=True)
        if present:
            present_canvas()

    def reward_character_back_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.reward_character_back_rect)

    def reward_character_at(self, x: int, y: int) -> int | None:
        for index, rect in enumerate(self.reward_character_rects):
            if self._inside(x, y, rect):
                return index
        return None

    def draw_card_replacement(
        self,
        hero: PlayerCharacter,
        new_card: SkillCard,
        source_name: str,
        deck_cards: list[SkillCard],
        cursor: int,
        floor_number: int = 1,
    ) -> None:
        self._clear_page()
        background = self.battle_background_for_floor(floor_number)
        background.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
        self.panel(38, 85, 1364, 790, (18, 24, 37), GOLD)
        self.text(720, 835, "덱 한도 도달 · 교체할 카드 선택", 26, GOLD, centered=True)
        self.text(720, 800, f"{hero.name}의 덱에서 카드 1장을 빼고 {new_card.name}을 추가합니다.  ({MAX_DECK_SIZE}장 제한)", 14, TEXT, centered=True)

        preview_rect = (72, 280, 312, 710)
        self.panel(preview_rect[0], preview_rect[1], preview_rect[2] - preview_rect[0], preview_rect[3] - preview_rect[1], PANEL_LIGHT, LINE)
        source_label = "상점에서 구매" if source_name == "상점" else "공용 스킬 보상" if source_name == "공용 스킬" else f"{source_name}에게서 획득"
        self.text(192, 675, source_label, 13, CORAL, centered=True)
        card_width = 170
        card_height = round(card_width * 188 / 140)
        card_x, card_y = 107, 345
        center_x = card_x + card_width / 2
        center_y = card_y + card_height / 2
        scale = card_height / 188
        self._draw_card_rect(center_x, center_y, card_width, card_height, (31, 37, 50), inset=8)
        self._draw_card_illustration("enemy", new_card, center_x, center_y, card_width, card_height)
        self.text(center_x, card_y + card_height - 22 * scale, new_card.name, round(13 * scale), GOLD, centered=True, font_role="heading")
        self._draw_card_description(
            new_card, center_x, center_y, card_width, card_height,
            lines=new_card.description.splitlines(),
        )
        self.text(center_x, card_y + 20 * scale, f"×{new_card.power:.2f} · {new_card.short_effect()}", round(10 * scale), MINT, centered=True)
        self.image(self.card_frames["enemy"], center_x, center_y, card_width, card_height)

        self.card_replace_rects.clear()
        self.card_replace_indices.clear()
        card_width = 164
        card_height = round(card_width * 188 / 140)
        card_gap_x = 18
        card_gap_y = 14
        grid_width = card_width * 3 + card_gap_x * 2
        first_x = 350 + (1050 - grid_width) // 2
        first_y = 125
        for display_index, (deck_index, card) in enumerate(
            (index, card) for index, card in enumerate(deck_cards) if not card.ultimate_owner_id
        ):
            row, column = divmod(display_index, 3)
            x = first_x + column * (card_width + card_gap_x)
            y = first_y + (2 - row) * (card_height + card_gap_y)
            rect = (x, y, x + card_width, y + card_height)
            self.card_replace_rects.append(rect)
            self.card_replace_indices.append(deck_index)
            if deck_index == cursor:
                self._draw_card_rect(x + card_width / 2, y + card_height / 2, card_width + 8, card_height + 8, GOLD, filled=False)
            self._draw_skill_card_face(hero, card, x + card_width / 2, y + card_height / 2, card_width / CARD_W)

        self.panel(*self.card_replace_cancel_rect[:2], self.card_replace_cancel_rect[2] - self.card_replace_cancel_rect[0], self.card_replace_cancel_rect[3] - self.card_replace_cancel_rect[1], PANEL_LIGHT, LINE)
        self.text((self.card_replace_cancel_rect[0] + self.card_replace_cancel_rect[2]) / 2, 135, "뒤로가기", 15, TEXT, centered=True)
        self.text(875, 112, "교체할 기존 카드를 터치하세요" if self.mobile_mode else "교체할 기존 카드를 클릭하세요", 13, MUTED, centered=True)
        present_canvas()

    def card_replace_at(self, x: int, y: int) -> int | None:
        for index, rect in enumerate(self.card_replace_rects):
            if self._inside(x, y, rect):
                return self.card_replace_indices[index]
        return None

    def card_replace_cancel_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.card_replace_cancel_rect)

    def shop_card_offer_at(self, x: int, y: int, offers: list[ShopOffer]) -> int | None:
        for index, offer in enumerate(offers):
            if offer.category == "card":
                center_x = (275, 722, 1169)[index]
                if self._inside(x, y, (center_x - 207, 247, center_x + 207, 830)):
                    return index
        return None

    def draw_shop(
        self,
        coins: int,
        offers: list[ShopOffer],
        party: list[PlayerCharacter],
        relic_ids: list[str],
        reroll_cost: int,
        notice: str = "",
        floor_number: int = 1,
        *, present: bool = True,
    ) -> None:
        p2d.clear_canvas()
        self.shop_counter.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
        self.keyword_tooltips.clear()
        self.text(54, 914, "떠돌이 상점", 34, TEXT)
        self.text(233, 911, f"{floor_number}층", 18, GOLD)
        self.panel(1204, 881, 188, 59, INK, BRASS)
        self._draw_coin_label(1298, 910, str(coins), 20, GOLD)

        self.shop_offer_rects.clear()
        preview_heal = False
        for index, offer in enumerate(offers):
            x = (275, 722, 1169)[index]
            hovered = self._inside(*self.mouse_position, (x - 207, 247, x + 207, 830))
            if offer.category == "heal" and hovered and offer.available and not offer.sold:
                preview_heal = True
            self._draw_shop_offer(x, offer, party, coins, hovered)

        self.rect(0, 0, DESIGN_WIDTH, 225, (20, 27, 32))
        self.line(0, 224, DESIGN_WIDTH, 224, BRASS)
        self._draw_shop_party_hp(party, preview_heal)
        self.line(578, 18, 578, 202, LINE)
        self.text(612, 191, f"보유 유물   {len(relic_ids)} / {MAX_RELICS}", 19, GOLD)
        if not relic_ids:
            self.text(614, 147, "없음", 16, MUTED)
        for index, relic_id in enumerate(relic_ids):
            relic = RELIC_BY_ID[relic_id]
            y = 146 - index * 44
            self.image(self.relic_icons[relic_id], 634, y, 40, 40)
            self.text(663, y, relic.name, 17, TEXT)
            self.keyword_tooltips.append(((611, y - 21, 865, y + 21), relic.name, relic.description))

        reroll_label = f"{reroll_cost} · 상품 재배치" if reroll_cost else "상품 재배치 · 무료"
        if reroll_cost > coins:
            reroll_label = f"{reroll_cost} · 재배치 ({reroll_cost - coins} 부족)"
        self._shop_button(self.shop_reroll_rect, reroll_label, coins >= reroll_cost, show_coin=reroll_cost > 0)
        self._shop_button(self.shop_leave_rect, "상점 나가기", True)
        if notice:
            for index, line in enumerate(textwrap.wrap(notice, width=38)):
                self.text(1147, 62 - index * 20, line, 15, GOLD, centered=True)
        self._draw_keyword_tooltip()
        if present:
            present_canvas()

    def _draw_coin_label(self, x, y, label, size, color) -> None:
        # Center the icon and text together using the rendered pixel widths.
        icon_size = round((size + 9) * min(SCALE_X, SCALE_Y))
        gap = round(6 * SCALE_X)
        text_image = self._text_image(label, color, size)
        left = round(x * SCALE_X - (icon_size + gap + text_image.w) / 2)
        center_y = round(y * SCALE_Y)
        self.coin_icon.draw(left + icon_size / 2, center_y, icon_size, icon_size)
        text_image.draw(left + icon_size + gap + text_image.w / 2, center_y)

    def _shop_button(self, bounds, label: str, enabled: bool, *, highlighted: bool = False, show_coin: bool = False) -> None:
        x, y, right, top = bounds
        focused = enabled and (highlighted or self._inside(*self.mouse_position, bounds))
        fill = (43, 66, 61) if focused else (24, 32, 38)
        self.panel(x, y, right - x, top - y, fill, GOLD if focused else BRASS if enabled else LINE)
        center_x, center_y = (x + right) / 2, (y + top) / 2
        color = GOLD if enabled else MUTED
        if show_coin:
            self._draw_coin_label(center_x, center_y, label, 22, color)
        else:
            self.text(center_x, center_y, label, 22, color, centered=True)

    def _draw_shop_offer(self, x: int, offer: ShopOffer, party: list[PlayerCharacter], coins: int, hovered: bool) -> None:
        category = {"recruit": "영입", "upgrade": "강화", "relic": "유물", "heal": "회복", "revive": "부활", "card": "스킬"}[offer.category]
        title, description = offer.title, offer.description
        sprite = None
        max_height = 264
        if offer.category in ("upgrade", "recruit") and offer.item_id:
            data = character_info(offer.item_id)
            title = f"{data['name'].split(' · ', 1)[0]} {category}"
            sprite = self.portraits[offer.item_id]
            max_height = 318
            if offer.category == "upgrade":
                hero = next(member for member in party if member.unit_id == offer.item_id)
                description = f"Lv. {hero.level}" if offer.sold else f"Lv. {hero.level} → {hero.level + 1} · 추가 강화 룰렛"
            else:
                description = data["trait"]
        elif offer.category == "relic":
            sprite = self.relic_icons.get(offer.item_id)
        elif offer.category == "heal":
            sprite = self.shop_potion
        elif offer.category == "revive":
            sprite = self.shop_revive
        elif offer.category == "card":
            sprite = self.common_card_illustrations.get(offer.title)
        if sprite:
            scale = min(300 / sprite.w, max_height / sprite.h)
            w, h = round(sprite.w * scale), round(sprite.h * scale)
            sprite.opacify(0.45 if offer.sold or not offer.available else 1.0)
            self.image(sprite, x, 457 + h // 2, w, h)
            sprite.opacify(1.0)

        self.image_stretched(self.map_nameplate, x - 206, 300, 412, 123)
        self.panel(x - 35, 405, 70, 30, INK, BRASS)
        self.text(x, 420, category, 16, GOLD, centered=True)
        self.text(x, 379, title, 28, SEPIA, centered=True)
        lines = textwrap.wrap(description, width=26)
        for index, line in enumerate(lines):
            self.text(x, 340 + (len(lines) - 1) * 9 - index * 18, line, 17, SEPIA, centered=True)
        button = (x - 130, 248, x + 130, 302)
        enabled = offer.available and not offer.sold and coins >= offer.price
        if offer.sold:
            action = "판매 완료"
        elif not offer.available:
            action = "구매 불가"
        elif coins < offer.price:
            action = f"{offer.price} · {offer.price - coins} 부족"
        else:
            verb = "구매" if offer.category == "relic" else category
            action = f"{offer.price} · {verb}"
        self._shop_button(button, action, enabled, highlighted=hovered, show_coin=offer.available and not offer.sold)
        self.shop_offer_rects.append(button if enabled else None)

    @staticmethod
    def _revive_choices(party: list[PlayerCharacter]):
        for index, hero in enumerate(member for member in party if not member.alive):
            top = 653 - index * 83
            yield hero, (470, top - 66, 970, top)

    def draw_revive_targets(self, party: list[PlayerCharacter], price: int) -> None:
        p2d.clear_canvas()
        self.shop_counter.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
        self.panel(415, 164, 610, 646, INK, BRASS)
        self.text(720, 750, "부활할 아군 선택", 30, TEXT, centered=True)
        self._draw_coin_label(720, 699, f"{price} · 선택 시 부활", 19, GOLD)
        for hero, bounds in self._revive_choices(party):
            x, y, _, top = bounds
            center_y = (y + top) // 2
            self._shop_button(bounds, hero.name.split(" · ")[0], True)
            self._draw_face_crop(self.portraits[hero.unit_id], ALLY_FACE_CROPS[hero.unit_id], x + 46, center_y, 60, 45)
            self.text(866, center_y, f"HP {revive_hp(hero)}/{hero.max_hp}", 17, MINT, centered=True)
        self._shop_button(self.revive_cancel_rect, "취소", True)
        present_canvas()

    def revive_target_at(self, party: list[PlayerCharacter], x: int, y: int) -> str | None:
        return next((hero.unit_id for hero, bounds in self._revive_choices(party) if self._inside(x, y, bounds)), None)

    def revive_cancel_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.revive_cancel_rect)

    def _draw_shop_party_hp(self, party: list[PlayerCharacter], preview_heal: bool) -> None:
        self.text(56, 191, "파티 체력", 21, GOLD)
        if preview_heal:
            self.text(175, 191, "회복 미리보기", 17, MINT)
        for index, hero in enumerate(party):
            y = 149 - index * 37
            self._draw_face_crop(self.portraits[hero.unit_id], ALLY_FACE_CROPS[hero.unit_id],
                                 76, y, 37, 25)
            color = TEXT if hero.alive else MUTED
            self.text(116, y, hero.name.split(" · ", 1)[0], 17, color)
            left, width = 200, 169
            self._bar(left, y - 4, width, 8, hero.hp / hero.max_hp, hero.accent)
            self.text(386, y, f"{hero.hp} / {hero.max_hp}", 16, color)
            gain = shop_heal_amount(hero) if preview_heal else 0
            if gain:
                start = left + int(width * hero.hp / hero.max_hp)
                end = left + int(width * (hero.hp + gain) / hero.max_hp)
                self.rect(start, y - 4, end - start, 8, (64, 131, 111))
                for pos in range(start, end - 3, 6):
                    self.line(pos, y - 3, pos + 3, y + 3, MINT)
                self.text(514, y, f"+{gain}", 17, MINT)
            elif not hero.alive:
                self.text(505, y, "전투 불능", 14, MUTED)

    def draw_reward_upgrade_target(
        self, party: list[PlayerCharacter], cursor: int, floor_number: int,
    ) -> None:
        self._clear_page()
        background = self.battle_background_for_floor(floor_number)
        background.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
        self.panel(215, 185, 1010, 630, (20, 27, 41), GOLD)
        self.text(720, 746, "스테이지 보상 · 캐릭터 강화", 29, GOLD, centered=True)
        self.text(720, 705, "강화할 캐릭터를 선택하세요 · 코인은 소모되지 않습니다", 16, TEXT, centered=True)
        self.reward_character_rects.clear()
        for index, hero in enumerate(party):
            column, row = index % 2, index // 2
            left = 275 + column * 455
            bottom = 470 - row * 215
            rect = (left, bottom, left + 430, bottom + 175)
            self.reward_character_rects.append(rect)
            hovered = index == cursor
            self.panel(left, bottom, 430, 175, (48, 45, 40) if hovered else PANEL, GOLD if hovered else hero.accent)
            self.image(self.portraits[hero.unit_id], left + 72, bottom + 90, 100, 145)
            self.text(left + 145, bottom + 137, hero.name.split(" · ", 1)[0], 20, hero.accent)
            self.text(left + 345, bottom + 137, f"Lv.{hero.level}", 14, GOLD)
            self.text(left + 145, bottom + 99, f"HP {hero.hp}/{hero.max_hp}", 15, TEXT)
            self.text(left + 145, bottom + 69, f"ATK {hero.attack}", 15, TEXT)
            self.text(left + 275, bottom + 69, f"SPD {hero.speed}", 15, TEXT)
            self.text(left + 145, bottom + 36, "선택하여 강화", 13, GOLD if hovered else MUTED)
        present_canvas()

    def _growth_image(self, name: str) -> p2d.Image:
        image = self.growth_art.get(name)
        if image is None:
            image = p2d.load_image(str(self.asset_root / "images" / "ui" / "growth" / f"{name}.png"))
            self.growth_art[name] = image
        return image

    def _draw_growth_scene(
        self, character_id: str, title: str, subtitle: str, badge: str,
    ) -> tuple[int, int, int]:
        self._clear_page()
        if self.trait_choice_background is None:
            self.trait_choice_background = p2d.load_image(
                str(self.asset_root / "images" / "ui" / "trait_choice_background.png")
            )
        self.trait_choice_background.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
        self._trait_choice_image("modal").draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
        accent = character_info(character_id)["accent"]
        portrait = self.trait_choice_portraits.get(character_id)
        if portrait is None:
            portrait = p2d.load_image(str(self.asset_root / "images" / f"{character_id}.png"))
            self.trait_choice_portraits[character_id] = portrait
        self.image_stretched(self._trait_choice_image(f"portrait_{character_id}"),
                             112, 230, 304, 486)
        portrait_width = min(284, round(430 * portrait.w / portrait.h))
        portrait_height = round(portrait_width * portrait.h / portrait.w)
        self.image(portrait, 264, 465, portrait_width, portrait_height)
        name = character_info(character_id)["name"].split(" · ")[0]
        self.panel(132, 244, 264, 49, INK, accent)
        self.text(264, 266, name, 18, TEXT, centered=True, font_role="heading")
        self.text(126, 852, "CHARACTER GROWTH", 13, GOLD)
        self.text(126, 812, title, 39, TEXT, font_role="heading")
        self.text(126, 774, subtitle, 18, MUTED)
        self.panel(1090, 796, 219, 57, (37, 47, 65), accent)
        self.text(1200, 820, badge, 17, accent, centered=True, font_role="heading")
        return accent

    @staticmethod
    def _growth_preview(hero: PlayerCharacter, stat: str) -> tuple[int, int, int]:
        base, bonus, current = {
            "hp": (hero.base_max_hp, hero.bonus_max_hp, hero.max_hp),
            "attack": (hero.base_attack, hero.bonus_attack, hero.attack),
            "speed": (hero.base_speed, hero.bonus_speed, hero.speed),
        }[stat]
        next_base = round(base * (1 + (hero.level_bonus_pct + 10) / 100) + bonus)
        low, high = hero.level_up_roll_range(stat)
        return current, next_base + low, next_base + high

    def _draw_growth_stat_icon(self, stat: str, x: int, y: int, color: tuple[int, int, int]) -> None:
        self.circle(x, y, 39, color)
        if stat == "hp":
            self.circle(x - 12, y + 9, 13, color)
            self.circle(x + 12, y + 9, 13, color)
            self.line(x - 24, y + 5, x, y - 25, color)
            self.line(x + 24, y + 5, x, y - 25, color)
        elif stat == "attack":
            self.line(x - 22, y - 24, x + 22, y + 24, color)
            self.line(x - 22, y + 24, x + 22, y - 24, color)
            self.circle(x, y, 7, GOLD, filled=True)
        else:
            for offset in (-13, 0, 13):
                self.line(x - 24, y + offset, x + 24, y + offset + 12, color)

    def draw_level_up(
        self,
        hero: PlayerCharacter,
        selected_stat: str | None,
        spinning: bool,
        number: int,
        roll_range: tuple[int, int],
        coins: int,
        *,
        reward: bool = False,
        present: bool = True,
    ) -> None:
        name = hero.name.split(" · ")[0]
        accent = self._draw_growth_scene(
            hero.unit_id,
            f"{name}  ·  Lv.{hero.level} → Lv.{hero.level + 1} 강화",
            "모든 기본 능력치 +10%p  ·  추가 수치를 받을 능력치를 선택하세요",
            "보상 강화" if reward else "상점 강화",
        )
        self.text(264, 218, f"Lv.{hero.level}  →  Lv.{hero.level + 1}",
                  15, MUTED, centered=True)
        stat_labels = {"hp": "최대 체력", "attack": "공격력", "speed": "속도"}
        self.level_up_stat_rects.clear()
        for index, stat in enumerate(("hp", "attack", "speed")):
            left = 441 + index * 299
            center_x = left + 136
            rect = (left, 420, left + 272, 705)
            self.level_up_stat_rects[stat] = rect
            selected = stat == selected_stat
            frame = self._growth_image(f"stat_{hero.unit_id}_{'selected' if selected else 'available'}")
            self.image_stretched(frame, left, 420, 272, 285)
            self.text(left + 24, 679, f"0{index + 1}", 15,
                      accent if selected else GOLD, font_role="heading")
            self._draw_growth_stat_icon(stat, center_x, 608, accent if selected else GOLD)
            self.text(center_x, 551, stat_labels[stat], 24, TEXT,
                      centered=True, font_role="heading")
            current, low, high = self._growth_preview(hero, stat)
            self.text(center_x, 500, f"현재 {current}", 17, MUTED, centered=True)
            self.text(center_x, 461, f"선택 시 {low}~{high}", 16,
                      accent if selected else GOLD, centered=True)

        self.image_stretched(self._growth_image("roulette"), 441, 230, 870, 158)
        self.text(476, 345, "추가 수치 룰렛", 21, GOLD, font_role="heading")
        if selected_stat:
            self.text(476, 308, f"{stat_labels[selected_stat]}에 +{roll_range[0]}~+{roll_range[1]}",
                      16, TEXT)
        else:
            self.text(476, 308, "능력치를 먼저 선택하세요", 16, MUTED)
        self.text(929, 302, str(number) if spinning else "—", 46,
                  GOLD if spinning else MUTED, centered=True, font_role="heading")
        button = self.level_up_spin_rect
        self.panel(
            button[0], button[1], button[2] - button[0], button[3] - button[1],
            (83, 66, 41) if selected_stat else (34, 42, 55),
            GOLD if selected_stat else LINE,
        )
        self.text((button[0] + button[2]) // 2, 303,
                  "멈추기" if spinning else "룰렛 시작", 22,
                  GOLD if selected_stat else MUTED, centered=True, font_role="heading")
        self.text(126, 154, "카드를 터치해 능력치 선택 · 룰렛 버튼으로 시작 · 터치로 멈춤" if self.mobile_mode else "카드를 클릭해 능력치 선택 · 룰렛 버튼으로 시작 · 클릭/Space로 멈춤", 15, TEXT)
        self.text(126, 121, "같은 능력치를 연속 강화하면 룰렛 범위가 좁아집니다", 14, MUTED)
        self.text(264, 186, "무료 보상" if reward else f"보유 코인 {coins}",
                  14, GOLD, centered=True)
        if present:
            present_canvas()

    def draw_level_up_result(
        self,
        hero_name: str,
        stat_name: str,
        roll: int,
        before: dict[str, int],
        after: dict[str, int],
        *,
        present: bool = True,
    ) -> None:
        character_id = next(
            (identifier for identifier in "ABCD" if character_info(identifier)["name"] == hero_name),
            "A",
        )
        short_name = hero_name.split(" · ")[0]
        unlocks_trait = after["level"] in (3, 5, 7)
        accent = self._draw_growth_scene(
            character_id,
            f"{short_name}  ·  Lv.{after['level']} 강화 완료",
            f"모든 기본 능력치가 올랐고 {stat_name}에 룰렛 보너스 +{roll}이 추가되었습니다",
            "추가 특성 해금" if unlocks_trait else "강화 완료",
        )
        self.text(264, 218, f"Lv.{before['level']}  →  Lv.{after['level']}",
                  15, MUTED, centered=True)
        self.image_stretched(self._growth_image("result"), 441, 252, 870, 452)
        self.text(490, 659, "능력치", 17, GOLD, font_role="heading")
        self.text(863, 659, "강화 전", 16, MUTED, centered=True)
        self.text(1089, 659, "강화 후", 16, MINT, centered=True)
        self.text(1221, 659, "증가", 16, GOLD, centered=True)
        rows = (
            ("최대 체력", "max_hp", 585),
            ("공격력", "attack", 503),
            ("속도", "speed", 421),
            ("현재 체력", "hp", 339),
        )
        for label, key, y in rows:
            chosen = label == stat_name
            if chosen:
                self.rect(458, y - 29, 4, 58, accent)
            self.text(490, y, label, 19, accent if chosen else TEXT,
                      font_role="heading" if chosen else "ui")
            self.text(863, y, str(before[key]), 19, MUTED, centered=True)
            self.text(976, y, "→", 20, GOLD, centered=True)
            self.text(1089, y, str(after[key]), 21, accent if chosen else MINT,
                      centered=True)
            increase = after[key] - before[key]
            self.text(1221, y, f"+{increase}" if increase > 0 else "—", 18,
                      accent if chosen else MUTED, centered=True)
        self.text(476, 285, "공통 성장: 기본 능력치 +10%p", 15, TEXT)
        self.text(570, 171, f"룰렛 보너스 · {stat_name}", 18, GOLD, centered=True)
        self.text(570, 113, f"+{roll}", 46, accent, centered=True, font_role="heading")
        self.text(126, 141, "확인 버튼을 터치하세요" if self.mobile_mode else "확인 버튼을 누르거나 Space를 누르세요", 15, TEXT)
        if unlocks_trait:
            self.text(126, 109, "이어서 새로운 특성을 선택합니다", 14, accent)
        rect = self.level_up_result_confirm_rect
        self.panel(rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1],
                   (63, 52, 39), GOLD)
        self.text((rect[0] + rect[2]) // 2, 140,
                  "특성 선택으로" if unlocks_trait else "확인", 19, GOLD,
                  centered=True, font_role="heading")
        if present:
            present_canvas()

    def draw_trait_choice(self, hero: PlayerCharacter, traits: tuple[Trait, ...], cursor: int) -> None:
        self._clear_page()
        if self.trait_choice_background is None:
            self.trait_choice_background = p2d.load_image(
                str(self.asset_root / "images" / "ui" / "trait_choice_background.png")
            )
        self.trait_choice_background.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
        portrait = self.trait_choice_portraits.get(hero.unit_id)
        if portrait is None:
            portrait = p2d.load_image(str(self.asset_root / "images" / f"{hero.unit_id}.png"))
            self.trait_choice_portraits[hero.unit_id] = portrait

        accent = hero.accent
        name = hero.name.split(" · ")[0]
        self._trait_choice_image("modal").draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
        self.text(126, 852, "CHARACTER GROWTH", 13, GOLD)
        self.text(126, 812, f"{name}  ·  Lv.{hero.level} 특성 선택", 39, TEXT, font_role="heading")
        self.text(126, 774, "이번 강화에서 얻을 특성을 하나 선택하세요", 18, MUTED)
        self.line(940, 819, 1260, 819, LINE)
        for step, level in enumerate((3, 5, 7)):
            x = 970 + step * 146
            color = accent if level == hero.level else (MINT if level < hero.level else LINE)
            self.circle(x, 819, 27, PANEL_LIGHT, filled=True)
            self.circle(x, 819, 27, color)
            self.text(x, 815, str(level), 23, TEXT if level == hero.level else color,
                      centered=True, font_role="heading")
            self.text(x, 780, "선택 중" if level == hero.level else ("완료" if level < hero.level else "예정"),
                      12, color, centered=True)

        self.image_stretched(self._trait_choice_image(f"portrait_{hero.unit_id}"),
                             112, 230, 304, 486)
        portrait_width = min(284, round(430 * portrait.w / portrait.h))
        portrait_height = round(portrait_width * portrait.h / portrait.w)
        self.image(portrait, 264, 465, portrait_width, portrait_height)
        self.panel(132, 244, 264, 49, INK, accent)
        role = {"A": "수호 · 격려", "B": "회피 · 반격", "C": "치유 · 보호", "D": "연격 · 중첩"}[hero.unit_id]
        self.text(264, 266, f"{name}  |  {role}", 17, TEXT, centered=True, font_role="heading")
        self.text(264, 219, f"보유 특성  {len(hero.bonus_traits)} / 3", 14, MUTED, centered=True)

        available = {trait.key: index for index, trait in enumerate(traits)}
        all_traits = TRAITS_BY_CHARACTER[hero.unit_id]
        self.trait_choice_rects = [
            (441 + all_traits.index(trait) * 299, 230,
             713 + all_traits.index(trait) * 299, 705)
            for trait in traits
        ]
        for slot, trait in enumerate(all_traits):
            left = 441 + slot * 299
            center = left + 136
            chosen = trait.key in hero.bonus_traits
            focused = available.get(trait.key) == cursor and not chosen
            border = LINE if chosen else (accent if focused else GOLD)
            state = "acquired" if chosen else ("selected" if focused else "available")
            self.image_stretched(self._trait_choice_image(f"card_{hero.unit_id}_{state}"),
                                 left, 230, 272, 475)
            self.text(left + 24, 679, f"0{slot + 1}", 15, border, font_role="heading")
            self._draw_trait_sigil(center, 586, slot, LINE if chosen else accent)
            self.text(center, 502, trait.name, 25, MUTED if chosen else TEXT,
                      centered=True, font_role="heading")
            for line_number, line in enumerate(textwrap.wrap(trait.description, width=14)):
                self.text(center, 421 - line_number * 29, line, 18,
                          MUTED if chosen else TEXT, centered=True)
            self.text(center, 271, "획득 완료" if chosen else ("선택 중" if focused else "선택 가능"),
                      15, MUTED if chosen else border, centered=True)

        self.text(126, 155, "획득 완료된 특성은 다시 선택할 수 없습니다", 14, MUTED)
        self.text(126, 122, "카드를 터치해 선택하고 확인 버튼을 누르세요" if self.mobile_mode else "마우스 선택  ·  ← → / A D 이동  ·  Space 확정", 15, TEXT)
        confirm = self.trait_choice_confirm_rect
        hovered = self._inside(*self.mouse_position, confirm)
        self.panel(confirm[0], confirm[1], confirm[2] - confirm[0], confirm[3] - confirm[1],
                   (83, 66, 41) if hovered else (63, 52, 39), GOLD)
        self.text((confirm[0] + confirm[2]) // 2, 140, "이 특성 선택", 20, GOLD,
                  centered=True, font_role="heading")
        present_canvas()

    def _trait_choice_image(self, name: str) -> p2d.Image:
        image = self.trait_choice_art.get(name)
        if image is None:
            image = p2d.load_image(str(self.asset_root / "images" / "ui" / "trait_choice" / f"{name}.png"))
            self.trait_choice_art[name] = image
        return image

    def _draw_trait_sigil(self, x: int, y: int, slot: int, accent: tuple[int, int, int]) -> None:
        self.circle(x, y, 46, accent)
        self.circle(x, y, 37, GOLD)
        if slot == 0:
            self.line(x - 22, y + 18, x, y + 30, accent)
            self.line(x, y + 30, x + 22, y + 18, accent)
            self.line(x - 22, y + 18, x - 18, y - 14, accent)
            self.line(x + 22, y + 18, x + 18, y - 14, accent)
            self.line(x - 18, y - 14, x, y - 30, accent)
            self.line(x + 18, y - 14, x, y - 30, accent)
        elif slot == 1:
            self.line(x - 24, y - 24, x + 24, y + 24, accent)
            self.line(x - 24, y + 24, x + 24, y - 24, accent)
            self.circle(x, y, 8, GOLD, filled=True)
        else:
            for dx, dy in ((0, 32), (30, 0), (0, -32), (-30, 0)):
                self.line(x, y, x + dx, y + dy, accent)
            self.circle(x, y, 8, GOLD, filled=True)

    def draw_relic_replacement(
        self, relic_ids: list[str], new_relic_id: str, coins: int, price: int,
        is_reward: bool = False,
    ) -> None:
        self._clear_page()
        relic = RELIC_BY_ID[new_relic_id]
        self.panel(170, 185, 1100, 625, (20, 27, 41), GOLD)
        title = f"유물 보상 · {relic.name}" if is_reward else f"유물 보관 한도 · {relic.name} 획득"
        self.text(720, 745, title, 27, GOLD, centered=True)
        instruction = "교체할 유물을 선택하세요. 교체는 무료입니다." if is_reward else f"보유 한도에 도달했습니다. 교체할 유물을 선택하세요.  ·  {price} 코인"
        self.text(720, 701, instruction, 15, TEXT, centered=True)
        self.keyword_tooltips.clear()
        self.image(self.relic_icons[new_relic_id], 720, 609, 96, 96)
        self.text(720, 547, f"새 유물 · {relic.name}", 18, GOLD, centered=True)
        self.text(720, 518, textwrap.shorten(relic.description, width=52), 13, TEXT, centered=True)
        self.keyword_tooltips.append(((665, 555, 775, 660), relic.name, relic.description))
        self.text(720, 469, "교체할 유물 선택", 16, GOLD, centered=True)
        self.relic_replace_rects.clear()
        centers = (360, 720, 1080)
        for index, relic_id in enumerate(relic_ids):
            center_x = centers[index % len(centers)]
            row = index // len(centers)
            bottom = 305 if row == 0 else 240
            rect = (center_x - 150, bottom, center_x + 150, bottom + 140)
            self.relic_replace_rects.append(rect)
            old_relic = RELIC_BY_ID[relic_id]
            hovered = self._inside(*self.mouse_position, rect)
            self.panel(rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1], PANEL_LIGHT, GOLD if hovered else LINE)
            self.image(self.relic_icons[relic_id], rect[0] + 68, bottom + 70, 88, 88)
            self.text(rect[0] + 130, bottom + 102, old_relic.name, 16, TEXT)
            for line_index, line in enumerate(textwrap.wrap(old_relic.description, width=20)[:2]):
                self.text(rect[0] + 130, bottom + 69 - line_index * 20, line, 12, MUTED)
            self.keyword_tooltips.append((rect, old_relic.name, old_relic.description))
        self.panel(*self.relic_replace_cancel_rect[:2], self.relic_replace_cancel_rect[2] - self.relic_replace_cancel_rect[0], self.relic_replace_cancel_rect[3] - self.relic_replace_cancel_rect[1], PANEL_LIGHT, LINE)
        self.text(720, 176, "보상 포기" if is_reward else "취소", 15, MUTED, centered=True)
        self.text(720, 110, f"보유 코인 {coins}", 14, GOLD, centered=True)
        self._draw_keyword_tooltip()
        present_canvas()

    def shop_offer_at(self, x: int, y: int) -> int | None:
        for index, rect in enumerate(self.shop_offer_rects):
            if rect is not None and self._inside(x, y, rect):
                return index
        return None

    def shop_reroll_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.shop_reroll_rect)

    def shop_leave_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.shop_leave_rect)

    def level_up_stat_at(self, x: int, y: int) -> str | None:
        for stat, rect in self.level_up_stat_rects.items():
            if self._inside(x, y, rect):
                return stat
        return None

    def level_up_spin_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.level_up_spin_rect)

    def level_up_result_confirm_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.level_up_result_confirm_rect)

    def trait_choice_at(self, x: int, y: int) -> int | None:
        return next((index for index, rect in enumerate(self.trait_choice_rects) if self._inside(x, y, rect)), None)

    def trait_choice_confirm_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.trait_choice_confirm_rect)

    def relic_replace_at(self, x: int, y: int) -> int | None:
        for index, rect in enumerate(self.relic_replace_rects):
            if self._inside(x, y, rect):
                return index
        return None

    def relic_replace_cancel_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.relic_replace_cancel_rect)

    def draw_floor_complete(
        self,
        coins: int = 0,
        floor_number: int = 1,
        *,
        floor_map: FloorOne | FloorTwo | None = None,
        character_id: str | None = None,
        party: list[PlayerCharacter] | None = None,
        decks: dict[str, list[SkillCard]] | None = None,
        relic_ids: list[str] | None = None,
        present: bool = True,
    ) -> None:
        if floor_number < 3 and floor_map and character_id:
            self.draw_map(
                floor_map, character_id, decks=decks, coins=coins,
                party=party, relic_ids=relic_ids,
                scroll_y=self.max_map_scroll(floor_map),
                unroll_inset=0, interactive=False, present=False,
            )
            self._draw_map_dialog_frame(670, 345, 1250, 635)
            self.image_stretched(self.map_nameplate, 742, 551, 436, 69)
            self.text(960, 585, f"{floor_number}층 클리어", 31, SEPIA, centered=True, font_role="heading")
            self.text(960, 523, f"{floor_number + 1}층으로 진입할 준비가 되었습니다.", 17, TEXT, centered=True)
            self._draw_coin_label(960, 481, f"보유 코인 {coins}", 15, GOLD)
            self.line(732, 463, 1188, 463, BRASS)
            left, bottom, right, top = self.next_floor_complete_rect
            self.image_stretched(self.map_nameplate, left, bottom, right - left, top - bottom)
            hovered = self._inside(*self.mouse_position, self.next_floor_complete_rect)
            self.text((left + right) / 2, (bottom + top) / 2,
                      f"{floor_number + 1}층으로 진입", 22 if hovered else 20,
                      SEPIA, centered=True, font_role="heading")
            if present:
                present_canvas()
            return
        self._clear_page()
        self.circle(720, 565, 190, (47, 43, 38), filled=True)
        is_final = floor_number == 3
        self.text(720, 620, f"{floor_number}층 클리어", 38, GOLD, centered=True)
        self.text(720, 558, "기계 백조를 쓰러뜨렸습니다." if is_final else f"{floor_number + 1}층으로 진입할 준비가 되었습니다.", 17, TEXT, centered=True)
        self.text(720, 518, f"보유 코인 {coins}", 15, GOLD, centered=True)
        self.panel(self.complete_rect[0], self.complete_rect[1], self.complete_rect[2] - self.complete_rect[0], self.complete_rect[3] - self.complete_rect[1], (52, 48, 42), GOLD)
        self.text(720, 278, "타이틀로" if is_final else f"{floor_number + 1}층으로 진입", 20, GOLD, centered=True)
        if present:
            present_canvas()

    def title_start_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.start_rect)

    def title_records_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.records_rect)

    def title_tutorial_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.tutorial_rect)

    def tutorial_previous_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.tutorial_prev_rect)

    def tutorial_next_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.tutorial_next_rect)

    def draw_tutorial_dialog(
        self, sentence: str, page: int, total: int, *, present: bool = True,
    ) -> None:
        if self.mobile_mode:
            sentence = mobile_instruction(sentence)
        self.panel(255, 280, 930, 410, (24, 30, 45), GOLD)
        self.text(720, 635, "전투 튜토리얼", 26, GOLD, centered=True)
        for index, line in enumerate(textwrap.wrap(sentence, width=30)):
            self.text(720, 555 - index * 42, line, 24, TEXT, centered=True)
        self.text(720, 404, f"{page + 1} / {total}", 14, MUTED, centered=True)
        for rect, label, enabled in (
            (self.tutorial_prev_rect, "이전", page > 0),
            (self.tutorial_next_rect, "다음" if page + 1 < total else "확인", True),
        ):
            left, bottom, right, top = rect
            self.panel(left, bottom, right - left, top - bottom,
                       (52, 48, 42) if enabled else (38, 39, 43), GOLD if enabled else LINE)
            self.text((left + right) / 2, (bottom + top) / 2,
                      label, 18, GOLD if enabled else MUTED, centered=True)
        if present:
            present_canvas()

    def draw_tutorial_order_highlight(self, *, present: bool = True) -> None:
        left, bottom, right, top = ORDER_BOX
        for padding in (4, 5, 6):
            self.rect(left - padding, bottom - padding,
                      right - left + padding * 2, top - bottom + padding * 2,
                      GOLD, filled=False)
        if present:
            present_canvas()

    def records_back_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.record_back_rect)

    def records_delete_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.record_delete_rect)

    def records_prev_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.record_prev_rect)

    def records_next_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.record_next_rect)

    def confirm_selection_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.confirm_rect)

    def map_character_at(self, x: int, y: int) -> str | None:
        for character_id, rect in self.map_character_rects.items():
            if self._inside(x, y, rect):
                return character_id
        return None

    def map_deck_preview_close_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.deck_preview_close_rect)

    def map_node_at(self, x: int, y: int, floor_map: FloorOne | FloorTwo) -> str | None:
        for node_id, rect in self.map_node_rects.items():
            if floor_map.nodes[node_id].unlocked and not floor_map.nodes[node_id].cleared and self._inside(x, y, rect):
                return node_id
        return None

    def map_restart_clicked(self, x: int, y: int) -> bool:
        return self._inside(x, y, self.map_restart_rect)

    def floor_complete_clicked(self, x: int, y: int, floor_number: int = 1) -> bool:
        rect = self.next_floor_complete_rect if floor_number < 3 else self.complete_rect
        return self._inside(x, y, rect)
