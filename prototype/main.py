"""Launch REDITUS ARCANUM."""

from __future__ import annotations

import time
import random
import sys
from copy import deepcopy
from ctypes import byref, c_int
from pathlib import Path

import pico2d as p2d

from battle import Battle
from bgm import BgmDirector
from campaign import FloorOne, FloorThree, FloorTwo
from campaign_economy import SKIP_CARD_REWARD_COINS, STARTING_COINS, ShopOffer, choose_map_reward_kind, victory_coins
from cards import (
    COMMON_CARD_IDS, MAX_DECK_SIZE, SkillCard,
    available_ultimate_cards, common_card, enemy_skills, normal_card_count,
    player_reward_card, starter_deck,
)
from display import load_margin_image
from campaign_ui import (
    MAP_SCROLL_ENTER_SECONDS, MAP_SCROLL_EXIT_SECONDS, MAP_UNROLL_SECONDS,
    CampaignScreen, MapPan,
)
from loading_screen import LoadingScreen
from mobile import is_android, is_mobile, touch_timing_action
from relics import MAX_RELICS, RELICS
from noticeboard import DEPARTURE_SECONDS
from progress import clear_turn_records, delete_clear_turn_records, final_clear_unlocked, record_final_clear
from shop import ShopSession
from sfx import SfxDirector
from tutorial import TutorialBattle, TutorialGuide
from traits import TRAIT_LEVELS, available_traits
from units import CHARACTER_DATA, PlayerCharacter, create_party, fully_restore_party
from ui import HEIGHT, SCALE_X, SCALE_Y, WIDTH
from window_pause import WindowPause


WASD_DIRECTIONS = {
    p2d.SDLK_a: p2d.SDLK_LEFT,
    p2d.SDLK_d: p2d.SDLK_RIGHT,
    p2d.SDLK_w: p2d.SDLK_UP,
    p2d.SDLK_s: p2d.SDLK_DOWN,
}


def main() -> None:
    project_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    mobile_mode = is_mobile()
    if mobile_mode:
        # SDL translates the primary finger into mouse events used by the
        # existing card, button and map hit testing.
        p2d.SDL_SetHint(p2d.SDL_HINT_TOUCH_MOUSE_EVENTS, b"1")
        if is_android():
            # Deliver Android Back to SDL instead of closing the Activity.
            p2d.SDL_SetHint(b"SDL_ANDROID_TRAP_BACK_BUTTON", b"1")
    # Use SDL's best available texture scaling filter for downscaled images.
    p2d.SDL_SetHint(p2d.SDL_HINT_RENDER_SCALE_QUALITY, b"2")
    p2d.open_canvas(WIDTH, HEIGHT)
    # Keep the existing UI and unit coordinates in one logical canvas. SDL
    # scales that canvas uniformly and centers it when the window ratio changes;
    # it also maps mouse events back to these coordinates for hit testing.
    core = p2d.pico2d
    if core.SDL_RenderSetLogicalSize(core.renderer, WIDTH, HEIGHT) != 0:
        raise RuntimeError(f"Could not configure responsive canvas: {core.SDL_GetError().decode()}")
    core.SDL_SetWindowResizable(core.window, core.SDL_TRUE)
    load_margin_image(project_root)
    bgm = BgmDirector(project_root)
    try:
        if getattr(core, "window", None) and getattr(core, "SDL_SetWindowTitle", None):
            core.SDL_SetWindowTitle(core.window, "REDITUS ARCANUM · BATTLE".encode("utf-8"))
        loading_screen = LoadingScreen(project_root)
        loading_screen.draw(0.05, "게임을 준비하고 있습니다")
        screen = CampaignScreen(
            project_root,
            start_screen_image=loading_screen.background,
            loading_progress=loading_screen.draw,
        )
        screen.mobile_mode = mobile_mode
        loading_screen.draw(0.96, "효과음 준비 중")
        sfx = SfxDirector(project_root)
        screen.title_cleared = final_clear_unlocked(project_root)
        screen.draw_title()
        mode = "title"
        clear_history = clear_turn_records(project_root)
        record_page = 0
        offers: list[str] = []
        departure_started_at: float | None = None
        selected_character_id: str | None = None
        floor_map: FloorOne | FloorTwo | None = None
        floor_transition_target: FloorTwo | FloorThree | None = None
        floor_transition_started_at: float | None = None
        map_scroll_y = 0
        map_scroll_dragging = False
        map_scroll_drag_offset = 0
        map_pan: MapPan | None = None
        map_preview_node_id: str | None = None
        map_preview_battle: Battle | None = None
        map_preview_shop: ShopSession | None = None
        map_preview_started_at = 0.0
        battle: Battle | None = None
        tutorial: TutorialGuide | None = None
        tutorial_reward_card: SkillCard | None = None
        tutorial_reward_source = ""
        tutorial_reward_cursor = -1
        tutorial_character_cursor = -1
        counted_battle: Battle | None = None
        completed_turns = 0
        final_clear_turns = 0
        active_node_id: str | None = None
        return_to_map_at: float | None = None
        map_notice = ""
        map_notice_until = 0.0
        campaign_decks: dict[str, list[SkillCard]] = {}
        reward_options: list[tuple[str, SkillCard]] = []
        reward_character_id: str | None = None
        reward_cursor = -1
        reward_stage = "card"
        reward_character_cursor = -1
        pending_reward_card: SkillCard | None = None
        pending_reward_source: str | None = None
        pending_reward_target_id: str | None = None
        pending_reward_relic_id: str | None = None
        card_replace_cursor = -1
        coins = STARTING_COINS
        relic_ids: list[str] = []
        campaign_roster: list[PlayerCharacter] = []
        shop = ShopSession()
        shop_card_offer_index: int | None = None
        shop_card_hover_index: int | None = None
        shop_card_target_id: str | None = None
        pending_shop_card: SkillCard | None = None
        revive_offer_index: int | None = None
        pending_relic_offer: ShopOffer | None = None
        level_up_character_id: str | None = None
        level_up_stat: str | None = None
        level_up_spinning = False
        displayed_roll = 0
        next_roll_at = 0.0
        level_up_roll_range = (1, 9)
        level_up_result: tuple[str, str, int, dict[str, int], dict[str, int]] | None = None
        pending_trait_character_id: str | None = None
        pending_trait_notice = ""
        trait_choice_cursor = 0
        level_up_from_reward = False
        last_coin_reward = 0
        reward_coins_paid = False
        running = True
        exit_confirmation: str | None = None
        exit_confirmation_started_at = 0.0
        exit_confirmation_cursor = 0
        window_pause = WindowPause()

        def resume_window_pause(duration: float) -> None:
            nonlocal departure_started_at, floor_transition_started_at
            nonlocal return_to_map_at, map_notice_until
            nonlocal next_roll_at, exit_confirmation_started_at
            if battle:
                battle.resume_after_pause(duration)
            screen.resume_after_pause(duration)
            if departure_started_at is not None:
                departure_started_at += duration
            if floor_transition_started_at is not None:
                floor_transition_started_at += duration
            if return_to_map_at is not None:
                return_to_map_at += duration
            if map_notice_until:
                map_notice_until += duration
            if next_roll_at:
                next_roll_at += duration
            if exit_confirmation_started_at:
                exit_confirmation_started_at += duration
            bgm.resume_after_pause(duration)
            sfx.resume()

        def reset_campaign() -> None:
            nonlocal departure_started_at, selected_character_id, floor_map, battle, active_node_id
            nonlocal map_scroll_y, map_notice, map_notice_until, coins, reward_coins_paid
            nonlocal level_up_from_reward, pending_trait_character_id, pending_trait_notice
            nonlocal counted_battle, completed_turns, final_clear_turns
            nonlocal map_preview_node_id, map_preview_battle, map_preview_shop, map_preview_started_at
            screen.close_deck_preview()
            departure_started_at = None
            selected_character_id = None
            floor_map = None
            battle = None
            active_node_id = None
            map_preview_node_id = None
            map_preview_battle = None
            map_preview_shop = None
            map_preview_started_at = 0.0
            map_scroll_y = 0
            map_notice = ""
            map_notice_until = 0.0
            campaign_decks.clear()
            campaign_roster.clear()
            relic_ids.clear()
            coins = STARTING_COINS
            shop.reset()
            reward_coins_paid = False
            level_up_from_reward = False
            pending_trait_character_id = None
            pending_trait_notice = ""
            counted_battle = None
            completed_turns = 0
            final_clear_turns = 0

        def back_from_reward_selection() -> None:
            nonlocal mode, reward_stage, reward_cursor, reward_character_cursor, card_replace_cursor
            nonlocal pending_reward_card, pending_reward_source, pending_reward_target_id
            reward_character_cursor = -1
            pending_reward_target_id = None
            card_replace_cursor = -1
            if mode == "card_replace":
                mode = "reward"
            else:
                reward_stage = "card"
                reward_cursor = -1
                pending_reward_card = None
                pending_reward_source = None

        def skip_battle_card_reward() -> None:
            nonlocal coins, battle, active_node_id, mode, map_notice, map_notice_until
            nonlocal return_to_map_at, reward_options, reward_character_id, reward_cursor
            nonlocal reward_stage, reward_character_cursor, pending_reward_card
            nonlocal pending_reward_source, pending_reward_target_id, pending_reward_relic_id
            nonlocal card_replace_cursor
            if (
                battle is None or battle.phase != "victory"
                or floor_map is None or active_node_id is None
                or not floor_map.complete_node(active_node_id)
            ):
                return
            coins += SKIP_CARD_REWARD_COINS
            if floor_map.nodes[active_node_id].kind == "boss":
                mode = "complete"
            else:
                mode = "map"
                map_notice = f"카드 보상 포기 · 추가 코인 {SKIP_CARD_REWARD_COINS}개 획득"
                map_notice_until = time.monotonic() + 4.0
            battle = None
            active_node_id = None
            return_to_map_at = None
            reward_options = []
            reward_character_id = None
            reward_cursor = -1
            reward_stage = "card"
            reward_character_cursor = -1
            pending_reward_card = None
            pending_reward_source = None
            pending_reward_target_id = None
            pending_reward_relic_id = None
            card_replace_cursor = -1

        def finish_map_reward(notice: str) -> None:
            nonlocal active_node_id, mode, map_notice, map_notice_until
            nonlocal reward_options, reward_character_id, reward_cursor, reward_stage
            nonlocal reward_character_cursor, pending_reward_card, pending_reward_source
            nonlocal pending_reward_relic_id
            if floor_map is None or active_node_id is None:
                return
            floor_map.complete_node(active_node_id)
            active_node_id = None
            mode = "map"
            map_notice = notice
            map_notice_until = time.monotonic() + 4.0
            reward_options = []
            reward_character_id = None
            reward_cursor = -1
            reward_stage = "card"
            reward_character_cursor = -1
            pending_reward_card = None
            pending_reward_source = None
            pending_reward_relic_id = None

        def claim_reward(character_id: str, replace_index: int | None = None) -> None:
            nonlocal battle, active_node_id, mode, map_notice, map_notice_until
            nonlocal return_to_map_at, reward_options, reward_character_id, reward_cursor
            nonlocal reward_stage, reward_character_cursor, pending_reward_card, pending_reward_source
            nonlocal pending_reward_target_id, card_replace_cursor
            nonlocal campaign_roster
            if (
                not any(member.unit_id == character_id for member in campaign_roster)
                or pending_reward_card is None
                or pending_reward_source is None
                or active_node_id is None
                or floor_map is None
            ):
                return
            reward_card = pending_reward_card
            if reward_card.ultimate_owner_id:
                if character_id != reward_card.ultimate_owner_id:
                    return
                if any(card.ultimate_owner_id for card in campaign_decks.get(character_id, [])):
                    return
            if character_id not in campaign_decks:
                campaign_decks[character_id] = starter_deck(character_id)
            deck = campaign_decks[character_id]
            hero = next(
                (member for member in campaign_roster if member.unit_id == character_id),
                None,
            )
            if not reward_card.ultimate_owner_id and normal_card_count(deck) >= MAX_DECK_SIZE and replace_index is None:
                pending_reward_target_id = character_id
                card_replace_cursor = -1
                mode = "card_replace"
                return
            if replace_index is not None:
                if not 0 <= replace_index < len(deck) or deck[replace_index].ultimate_owner_id:
                    return
                removed_card = deck.pop(replace_index)
                if hero:
                    for card_zone in (hero.hand, hero.discard, hero.deck):
                        if removed_card in card_zone:
                            card_zone.remove(removed_card)
                            break
            deck.append(reward_card)
            if hero:
                hero.deck.append(reward_card)
            completed_node = active_node_id
            floor_map.complete_node(completed_node)
            completed_kind = floor_map.nodes[completed_node].kind
            if completed_kind == "boss":
                mode = "complete"
            else:
                mode = "map"
                source_label = (
                    "궁극 카드" if reward_card.ultimate_owner_id else
                    f"{pending_reward_source}의 스킬" if reward_card.source_enemy_id else "공용 스킬"
                )
                map_notice = f"{hero.name if hero else character_id}의 덱에 {reward_card.name} 추가 · {source_label}"
                if completed_kind != "reward":
                    map_notice += f" · 코인 {last_coin_reward}개"
                map_notice_until = time.monotonic() + 4.0
            battle = None
            active_node_id = None
            return_to_map_at = None
            reward_options = []
            reward_character_id = None
            reward_cursor = -1
            reward_stage = "card"
            reward_character_cursor = -1
            pending_reward_card = None
            pending_reward_source = None
            pending_reward_target_id = None
            card_replace_cursor = -1

        def leave_shop() -> None:
            nonlocal mode, map_notice, map_notice_until, pending_relic_offer, active_node_id
            if floor_map and active_node_id:
                floor_map.complete_node(active_node_id)
            mode = "map"
            active_node_id = None
            pending_relic_offer = None
            map_notice = "상점 방문을 마쳤습니다."
            map_notice_until = time.monotonic() + 3.0

        def begin_map_reward(node_id: str) -> None:
            nonlocal mode, active_node_id, reward_options, reward_character_id
            nonlocal reward_cursor, reward_stage, reward_character_cursor
            nonlocal pending_reward_card, pending_reward_source
            nonlocal last_coin_reward, pending_reward_relic_id
            nonlocal level_up_from_reward
            if floor_map is None:
                return
            active_node_id = node_id
            starred = floor_map.nodes[node_id].starred
            ultimate_candidates = available_ultimate_cards(
                [hero.unit_id for hero in campaign_roster], campaign_decks,
            )
            available_relics = [relic.relic_id for relic in RELICS if relic.relic_id not in relic_ids]
            party_ids = {hero.unit_id for hero in campaign_roster}
            available_characters = [
                character_id for character_id in CHARACTER_DATA if character_id not in party_ids
            ]
            reward_kind = choose_map_reward_kind(
                starred=starred, floor_number=floor_map.floor_number,
                ultimate_available=bool(ultimate_candidates),
                recruit_available=len(campaign_roster) < 4 and bool(available_characters),
                relic_available=bool(available_relics),
            )
            last_coin_reward = 0
            if reward_kind == "upgrade":
                level_up_from_reward = True
                reward_character_cursor = -1
                mode = "reward_upgrade_target"
                return
            if reward_kind == "relic":
                pending_reward_relic_id = random.choice(available_relics)
                if len(relic_ids) >= MAX_RELICS:
                    mode = "reward_relic_replace"
                    return
                relic_ids.append(pending_reward_relic_id)
                relic_name = next(relic.name for relic in RELICS if relic.relic_id == pending_reward_relic_id)
                finish_map_reward(f"유물 획득 · {relic_name}")
                return
            if reward_kind == "character":
                recruit_id = random.choice(available_characters)
                campaign_decks[recruit_id] = starter_deck(recruit_id)
                recruit = create_party([recruit_id], campaign_decks)[0]
                campaign_roster.append(recruit)
                finish_map_reward(f"동료 영입 · {recruit.name}")
                return
            if reward_kind == "ultimate":
                reward_options = [
                    (CHARACTER_DATA[card.ultimate_owner_id]["name"].split(" · ", 1)[0], card)
                    for card in random.sample(ultimate_candidates, min(3, len(ultimate_candidates)))
                ]
            else:
                enemy_reward_options = [
                    (source_name, skill)
                    for source_name, enemy_id in floor_map.reward_sources
                    if not starred or enemy_id in ("twin_guard", "barrel_jester", "oracle_clock")
                    for skill in enemy_skills(enemy_id)
                    if skill.rewardable
                ]
                random.shuffle(enemy_reward_options)
                reward_options = enemy_reward_options[:3 if starred else 2]
                if not starred:
                    reward_options.append(("공용 스킬", common_card(random.choice(COMMON_CARD_IDS))))
                    random.shuffle(reward_options)
            reward_character_id = selected_character_id
            reward_cursor = -1
            reward_stage = "card"
            reward_character_cursor = -1
            pending_reward_card = None
            pending_reward_source = None
            mode = "reward"

        def open_map_preview(node_id: str) -> None:
            nonlocal map_preview_node_id, map_preview_battle, map_preview_shop, map_preview_started_at
            node = floor_map.nodes[node_id]
            map_preview_node_id = node_id
            map_preview_started_at = time.monotonic()
            map_preview_battle = None
            map_preview_shop = None
            if node.kind in ("battle", "elite", "boss"):
                encounter = node.encounter_id or "corridor"
                if campaign_roster:
                    map_preview_battle = Battle(
                        encounter_id=encounter, decks=campaign_decks,
                        relic_ids=relic_ids, roster=deepcopy(campaign_roster),
                    )
                else:
                    map_preview_battle = Battle(
                        [selected_character_id], encounter, decks=campaign_decks,
                        relic_ids=relic_ids,
                    )
            elif node.kind == "shop":
                preview_party = campaign_roster or create_party([selected_character_id], campaign_decks)
                map_preview_shop = ShopSession()
                map_preview_shop.enter(preview_party, relic_ids)

        def close_map_preview() -> None:
            nonlocal map_preview_node_id, map_preview_battle, map_preview_shop, map_preview_started_at
            map_preview_node_id = None
            map_preview_battle = None
            map_preview_shop = None
            map_preview_started_at = 0.0

        def enter_map_node(node_id: str) -> None:
            nonlocal active_node_id, battle, campaign_roster, mode, pending_relic_offer, shop
            nonlocal return_to_map_at, reward_coins_paid
            nonlocal map_notice, map_notice_until
            prepared_battle = map_preview_battle if map_preview_node_id == node_id else None
            prepared_shop = map_preview_shop if map_preview_node_id == node_id else None
            preview_elapsed = time.monotonic() - map_preview_started_at
            close_map_preview()
            node = floor_map.nodes[node_id]
            if node.kind in ("shop", "reward") and not campaign_roster:
                campaign_roster = create_party([selected_character_id], campaign_decks)
            if node.kind == "shop":
                active_node_id = node_id
                if prepared_shop is not None:
                    shop = prepared_shop
                else:
                    shop.enter(campaign_roster, relic_ids)
                pending_relic_offer = None
                mode = "shop"
            elif node.kind == "reward":
                begin_map_reward(node_id)
            elif node.kind == "heal":
                fully_restore_party(campaign_roster)
                floor_map.complete_node(node_id)
                map_notice = "파티 전원 완전 회복 · 마지막 상점이 열렸습니다."
                map_notice_until = time.monotonic() + 4.0
            elif node.kind in ("battle", "elite", "boss"):
                encounter = node.encounter_id or "corridor"
                if prepared_battle is not None:
                    prepared_battle.resume_after_pause(preview_elapsed)
                    battle = prepared_battle
                    campaign_roster = battle.party
                elif campaign_roster:
                    battle = Battle(
                        encounter_id=encounter, decks=campaign_decks,
                        relic_ids=relic_ids, roster=campaign_roster,
                    )
                else:
                    battle = Battle([selected_character_id], encounter, decks=campaign_decks, relic_ids=relic_ids)
                    campaign_roster = battle.party
                active_node_id = node_id
                return_to_map_at = None
                screen.defeat_choice_cursor = 0
                reward_coins_paid = False
                mode = "battle"

        def finish_level_up(roll: int) -> None:
            nonlocal mode, level_up_character_id, level_up_stat, level_up_spinning
            nonlocal level_up_roll_range, level_up_result, pending_trait_character_id
            hero = next(
                (member for member in campaign_roster if member.unit_id == level_up_character_id),
                None,
            )
            if hero and level_up_stat:
                before = {
                    "level": hero.level,
                    "hp": hero.hp,
                    "max_hp": hero.max_hp,
                    "attack": hero.attack,
                    "speed": hero.speed,
                }
                hero.level_up(level_up_stat, roll)
                pending_trait_character_id = (
                    hero.unit_id if hero.level in TRAIT_LEVELS and available_traits(hero.unit_id, hero.bonus_traits)
                    else None
                )
                stat_names = {"hp": "최대 체력", "attack": "공격력", "speed": "속도"}
                after = {
                    "level": hero.level,
                    "hp": hero.hp,
                    "max_hp": hero.max_hp,
                    "attack": hero.attack,
                    "speed": hero.speed,
                }
                level_up_result = (hero.name, stat_names[level_up_stat], roll, before, after)
                mode = "level_up_result"
            else:
                mode = "reward_upgrade_target" if level_up_from_reward else "shop"
            level_up_character_id = None
            level_up_stat = None
            level_up_spinning = False
            level_up_roll_range = (1, 9)

        def stop_level_up() -> None:
            if level_up_spinning and level_up_stat and displayed_roll:
                finish_level_up(displayed_roll)

        def confirm_level_up_result() -> None:
            nonlocal level_up_result, mode, pending_trait_notice, trait_choice_cursor
            if not level_up_result:
                return
            _, stat_name, roll, _, _ = level_up_result
            level_up_result = None
            pending_trait_notice = f"강화 완료 · {stat_name} +{roll}"
            if pending_trait_character_id:
                trait_choice_cursor = 0
                mode = "trait_choice"
                return
            finish_level_up_flow()

        def finish_level_up_flow() -> None:
            nonlocal mode, level_up_from_reward, pending_trait_notice
            if level_up_from_reward:
                level_up_from_reward = False
                finish_map_reward(pending_trait_notice)
            else:
                mode = "shop"
                shop.notice = pending_trait_notice
            pending_trait_notice = ""

        def choose_trait(index: int) -> None:
            nonlocal pending_trait_character_id, pending_trait_notice
            hero = next((member for member in campaign_roster if member.unit_id == pending_trait_character_id), None)
            if hero is None:
                return
            options = available_traits(hero.unit_id, hero.bonus_traits)
            if not 0 <= index < len(options):
                return
            trait = options[index]
            hero.bonus_traits.add(trait.key)
            pending_trait_character_id = None
            pending_trait_notice += f" · {trait.name} 획득"
            finish_level_up_flow()

        def request_exit(destination: str) -> None:
            nonlocal exit_confirmation, exit_confirmation_started_at, exit_confirmation_cursor
            nonlocal map_pan, map_scroll_dragging
            exit_confirmation = destination
            exit_confirmation_started_at = time.monotonic()
            exit_confirmation_cursor = 0
            map_pan = None
            map_scroll_dragging = False

        def resolve_exit(confirmed: bool) -> None:
            nonlocal exit_confirmation, mode, tutorial, running
            nonlocal return_to_map_at
            nonlocal clear_history, record_page
            destination = exit_confirmation
            if destination is None:
                return
            if confirmed:
                if destination == "quit":
                    running = False
                elif destination == "delete_records":
                    try:
                        delete_clear_turn_records(project_root)
                        clear_history = []
                        record_page = 0
                    except OSError as exc:
                        print(f"클리어 기록을 삭제할 수 없습니다: {exc}")
                else:
                    reset_campaign()
                    tutorial = None
                    mode = "title"
            elif mode == "battle" and battle:
                paused_for = time.monotonic() - exit_confirmation_started_at
                if not (tutorial and tutorial.battle.tutorial_paused_at is not None):
                    battle.resume_after_pause(paused_for)
                if return_to_map_at is not None:
                    return_to_map_at += paused_for
            exit_confirmation = None

        def resolve_battle_defeat(choice: int) -> None:
            nonlocal battle, campaign_roster, mode
            if battle is None or battle.phase != "defeat":
                return
            if choice == 0:
                battle = battle.retry()
                campaign_roster = battle.party
                screen.defeat_choice_cursor = 0
            else:
                reset_campaign()
                mode = "title"

        while running:
            frame_start = time.monotonic()
            events = p2d.get_events()
            window_width, window_height = c_int(), c_int()
            core.SDL_GetWindowSize(core.window, byref(window_width), byref(window_height))
            window_flags = core.SDL_GetWindowFlags(core.window)
            pause_change = window_pause.observe(
                time.monotonic(),
                focused=bool(window_flags & p2d.SDL_WINDOW_INPUT_FOCUS),
                minimized=bool(window_flags & p2d.SDL_WINDOW_MINIMIZED),
                size=(window_width.value, window_height.value),
            )
            if pause_change.started:
                bgm.pause()
                sfx.pause()
            if pause_change.resumed_after:
                resume_window_pause(pause_change.resumed_after)
            if pause_change.paused:
                if any(event.type == p2d.SDL_QUIT for event in events):
                    running = False
                time.sleep(1 / 60)
                continue
            if pause_change.resumed_after:
                events = [event for event in events if event.type == p2d.SDL_QUIT]
            for event in events:
                if event.type in (p2d.SDL_KEYDOWN, p2d.SDL_KEYUP):
                    event.key = WASD_DIRECTIONS.get(event.key, event.key)
                    if mobile_mode and event.key == p2d.SDLK_AC_BACK:
                        event.key = p2d.SDLK_ESCAPE
                if exit_confirmation is not None:
                    if event.type == p2d.SDL_QUIT:
                        running = False
                    elif event.type == p2d.SDL_KEYDOWN:
                        if event.key == p2d.SDLK_ESCAPE:
                            resolve_exit(False)
                        elif event.key in (p2d.SDLK_LEFT, p2d.SDLK_RIGHT):
                            exit_confirmation_cursor = 0 if event.key == p2d.SDLK_LEFT else 1
                        elif event.key == p2d.SDLK_SPACE:
                            resolve_exit(exit_confirmation_cursor == 1)
                    elif event.type == p2d.SDL_MOUSEMOTION:
                        x = round(event.x / SCALE_X)
                        y = round((HEIGHT - event.y) / SCALE_Y)
                        hovered = screen.exit_confirmation_choice_at(x, y)
                        if hovered is not None:
                            exit_confirmation_cursor = hovered
                    elif event.type == p2d.SDL_MOUSEBUTTONDOWN and event.button == p2d.SDL_BUTTON_LEFT:
                        x = round(event.x / SCALE_X)
                        y = round((HEIGHT - event.y) / SCALE_Y)
                        choice = screen.exit_confirmation_choice_at(x, y)
                        if choice is not None:
                            resolve_exit(choice == 1)
                    continue
                if event.type == p2d.SDL_QUIT:
                    running = False
                elif mode == "floor_transition":
                    continue
                elif mode == "select" and departure_started_at is not None:
                    continue
                elif event.type == p2d.SDL_KEYDOWN:
                    if event.key == p2d.SDLK_ESCAPE:
                        if tutorial and mode in (
                            "battle", "tutorial_reward", "tutorial_reward_target", "tutorial_complete"
                        ):
                            request_exit("title")
                        elif mode == "reward":
                            if reward_stage == "character":
                                back_from_reward_selection()
                        elif mode == "battle" and battle:
                            if battle.phase == "defeat" and not tutorial:
                                resolve_battle_defeat(1)
                            else:
                                request_exit("title")
                        elif mode == "shop":
                            leave_shop()
                        elif mode == "shop_card_target":
                            shop_card_offer_index = None
                            pending_shop_card = None
                            mode = "shop"
                        elif mode == "shop_card_replace":
                            shop_card_target_id = None
                            mode = "shop_card_target"
                        elif mode == "revive_target":
                            revive_offer_index = None
                            mode = "shop"
                        elif mode == "card_replace":
                            back_from_reward_selection()
                        elif mode == "relic_replace":
                            pending_relic_offer = None
                            mode = "shop"
                            shop.notice = "유물 교체를 취소했습니다."
                        elif mode == "reward_relic_replace":
                            finish_map_reward("유물 교환을 포기했습니다.")
                        elif mode == "level_up":
                            pass
                        elif mode == "level_up_result":
                            pass
                        elif mode == "trait_choice":
                            pass
                        elif mode == "final_credits":
                            reset_campaign()
                            mode = "title"
                        elif mode == "records":
                            mode = "title"
                        elif mode == "reward_upgrade_target":
                            pass
                        elif mode == "map" and map_preview_node_id:
                            close_map_preview()
                        elif mode in ("select", "map", "complete"):
                            map_pan = None
                            map_scroll_dragging = False
                            if mode in ("map", "select") and screen.deck_preview_character_id:
                                screen.close_deck_preview()
                            else:
                                request_exit("title")
                        elif mode == "title":
                            request_exit("quit")
                        else:
                            running = False
                    elif mode == "select" and event.key == p2d.SDLK_SPACE and selected_character_id:
                        if not screen.deck_preview_character_id:
                            departure_started_at = time.monotonic()
                            screen.sfx_events.append("paper_tear")
                    elif mode == "map" and map_preview_node_id and event.key == p2d.SDLK_SPACE:
                        enter_map_node(map_preview_node_id)
                    elif mode == "battle" and battle:
                        if tutorial and tutorial.open:
                            if event.key == p2d.SDLK_LEFT:
                                tutorial.previous()
                            elif event.key in (p2d.SDLK_RIGHT, p2d.SDLK_SPACE):
                                tutorial.next()
                        elif battle.phase == "defeat" and not tutorial:
                            if event.key in (p2d.SDLK_LEFT, p2d.SDLK_RIGHT):
                                screen.defeat_choice_cursor = 0 if event.key == p2d.SDLK_LEFT else 1
                            elif event.key == p2d.SDLK_SPACE:
                                resolve_battle_defeat(screen.defeat_choice_cursor)
                        elif not (tutorial and tutorial.battle.order_highlight_pending):
                            screen.handle_key(battle, event.key)
                    elif mode == "level_up" and event.key == p2d.SDLK_SPACE:
                        stop_level_up()
                    elif mode == "level_up_result" and event.key == p2d.SDLK_SPACE:
                        confirm_level_up_result()
                    elif mode == "trait_choice" and pending_trait_character_id:
                        hero = next((member for member in campaign_roster if member.unit_id == pending_trait_character_id), None)
                        if hero:
                            count = len(available_traits(hero.unit_id, hero.bonus_traits))
                            if event.key in (p2d.SDLK_LEFT, p2d.SDLK_RIGHT) and count:
                                trait_choice_cursor = (trait_choice_cursor + (1 if event.key == p2d.SDLK_RIGHT else -1)) % count
                            elif event.key == p2d.SDLK_SPACE:
                                choose_trait(trait_choice_cursor)
                elif event.type == p2d.SDL_KEYUP and mode == "battle" and battle and not (tutorial and tutorial.open):
                    screen.handle_key_up(battle, event.key)
                elif event.type == getattr(p2d, "SDL_MOUSEWHEEL", -1) and mode == "map" and floor_map:
                    if (map_preview_node_id or not screen.map_is_open(floor_map) or map_pan
                            or map_scroll_dragging or screen.deck_preview_character_id):
                        continue
                    wheel_y = getattr(event, "y", 0)
                    map_scroll_y = max(
                        0,
                        min(screen.max_map_scroll(floor_map), map_scroll_y + wheel_y * 120),
                    )
                elif event.type == p2d.SDL_MOUSEMOTION:
                    x = round(event.x / SCALE_X)
                    y = round((HEIGHT - event.y) / SCALE_Y)
                    screen.mouse_position = (x, y)
                    if mode == "map" and map_preview_node_id:
                        pass
                    elif mode == "map" and floor_map and map_scroll_dragging:
                        map_scroll_y = screen.map_scroll_from_thumb_bottom(
                            y - map_scroll_drag_offset, floor_map
                        )
                    elif mode == "map" and floor_map and map_pan:
                        map_scroll_y = map_pan.move(x, y, map_scroll_y, screen.max_map_scroll(floor_map))
                    elif mode == "battle" and battle and not (tutorial and (tutorial.open or tutorial.battle.order_highlight_pending)):
                        if battle.phase == "defeat":
                            hovered = screen.defeat_choice_at(x, y)
                            if hovered is not None:
                                screen.defeat_choice_cursor = hovered
                        else:
                            screen.handle_mouse_move(battle, x, y)
                    elif mode == "tutorial_reward":
                        hover_index = screen.reward_choice_at(x, y)
                        if hover_index is not None and hover_index != tutorial_reward_cursor:
                            screen.sfx_events.append("card_hover")
                        tutorial_reward_cursor = hover_index if hover_index is not None else -1
                    elif mode == "tutorial_reward_target":
                        hover_index = screen.reward_character_at(x, y)
                        tutorial_character_cursor = hover_index if hover_index is not None else -1
                    elif mode in ("card_replace", "shop_card_replace"):
                        replace_index = screen.card_replace_at(x, y)
                        if replace_index is not None and replace_index != card_replace_cursor:
                            screen.sfx_events.append("card_hover")
                        card_replace_cursor = replace_index if replace_index is not None else -1
                    elif mode == "shop":
                        hover_index = screen.shop_card_offer_at(x, y, shop.offers)
                        if hover_index is not None and hover_index != shop_card_hover_index:
                            screen.sfx_events.append("card_hover")
                        shop_card_hover_index = hover_index
                    elif mode == "shop_card_target":
                        hover_index = screen.reward_character_at(x, y)
                        reward_character_cursor = hover_index if hover_index is not None else -1
                    elif mode == "reward_upgrade_target":
                        hover_index = screen.reward_character_at(x, y)
                        reward_character_cursor = hover_index if hover_index is not None else -1
                    elif mode == "reward":
                        if reward_stage == "card":
                            hover_index = screen.reward_choice_at(x, y)
                            if hover_index is not None and hover_index != reward_cursor:
                                screen.sfx_events.append("card_hover")
                            reward_cursor = hover_index if hover_index is not None else -1
                        else:
                            hover_index = screen.reward_character_at(x, y)
                            reward_character_cursor = hover_index if hover_index is not None else -1
                elif event.type == p2d.SDL_MOUSEBUTTONUP and event.button == p2d.SDL_BUTTON_LEFT:
                    if mode == "battle" and battle:
                        if mobile_mode and touch_timing_action(battle.phase, pressed=False) == "release":
                            screen.handle_key_up(battle, p2d.SDLK_SPACE)
                        screen.handle_mouse_release(battle, round(event.x / SCALE_X))
                    map_scroll_dragging = False
                    if mode == "map" and floor_map and map_pan:
                        x = round(event.x / SCALE_X)
                        y = round((HEIGHT - event.y) / SCALE_Y)
                        map_scroll_y = map_pan.move(x, y, map_scroll_y, screen.max_map_scroll(floor_map))
                        if (
                            map_pan.last_drag_y is None
                            and map_pan.pressed_node
                            and screen.map_node_at(x, y, floor_map) == map_pan.pressed_node
                        ):
                            open_map_preview(map_pan.pressed_node)
                    map_pan = None
                elif event.type == p2d.SDL_MOUSEBUTTONDOWN and event.button == p2d.SDL_BUTTON_LEFT:
                    map_pan = None
                    map_scroll_dragging = False
                    x = round(event.x / SCALE_X)
                    y = round((HEIGHT - event.y) / SCALE_Y)
                    if mobile_mode and mode == "battle" and battle and not (tutorial and tutorial.open):
                        action = touch_timing_action(battle.phase, pressed=True)
                        if action == "press":
                            screen.handle_key(battle, p2d.SDLK_SPACE)
                            continue
                        if not (tutorial and tutorial.battle.order_highlight_pending):
                            screen.handle_mouse_move(battle, x, y)
                    if mode == "title":
                        if screen.title_start_clicked(x, y):
                            offers = random.sample(list(CHARACTER_DATA), 2)
                            reset_campaign()
                            tutorial = None
                            mode = "select"
                        elif screen.title_tutorial_clicked(x, y):
                            reset_campaign()
                            battle = TutorialBattle()
                            tutorial = TutorialGuide(battle)
                            tutorial_reward_card = None
                            tutorial_reward_cursor = -1
                            tutorial_character_cursor = -1
                            mode = "battle"
                        elif screen.title_records_clicked(x, y):
                            clear_history = clear_turn_records(project_root)
                            record_page = 0
                            mode = "records"
                    elif mode == "records":
                        if screen.records_back_clicked(x, y):
                            mode = "title"
                        elif clear_history and screen.records_delete_clicked(x, y):
                            request_exit("delete_records")
                        elif record_page > 0 and screen.records_prev_clicked(x, y):
                            record_page -= 1
                        elif (record_page + 1 < screen.record_page_count(clear_history)
                              and screen.records_next_clicked(x, y)):
                            record_page += 1
                    elif mode == "select":
                        if screen.deck_preview_character_id:
                            if screen.map_deck_preview_close_clicked(x, y):
                                screen.close_deck_preview()
                        elif hit := screen.noticeboard.candidate_at(offers, x, y):
                            character_id, deck_link = hit
                            if deck_link:
                                screen.toggle_deck_preview(character_id)
                            elif selected_character_id != character_id:
                                selected_character_id = character_id
                                screen.sfx_events.append("paper_select")
                        elif screen.confirm_selection_clicked(x, y) and selected_character_id:
                            departure_started_at = time.monotonic()
                            screen.sfx_events.append("paper_tear")
                    elif mode == "map" and floor_map and selected_character_id:
                        if map_preview_node_id:
                            if screen.map_preview_close_clicked(x, y):
                                close_map_preview()
                            elif screen.map_preview_enter_clicked(x, y):
                                enter_map_node(map_preview_node_id)
                        elif screen.deck_preview_character_id:
                            if screen.map_deck_preview_close_clicked(x, y):
                                screen.close_deck_preview()
                            else:
                                clicked_character = screen.map_character_at(x, y)
                                if clicked_character:
                                    screen.toggle_deck_preview(clicked_character)
                                else:
                                    screen.close_deck_preview()
                        elif screen.map_restart_clicked(x, y):
                            request_exit("title")
                        elif clicked_character := screen.map_character_at(x, y):
                            screen.toggle_deck_preview(clicked_character)
                        elif screen.map_is_open(floor_map):
                            if screen.map_scrollbar_thumb_at(x, y):
                                map_scroll_dragging = True
                                map_scroll_drag_offset = screen.map_scrollbar_drag_offset(y)
                            elif screen.map_scrollbar_track_at(x, y):
                                thumb = screen.map_scrollbar_thumb_rect
                                if thumb:
                                    thumb_height = thumb[3] - thumb[1]
                                    map_scroll_y = screen.map_scroll_from_thumb_bottom(
                                        y - thumb_height // 2, floor_map
                                    )
                            else:
                                node_id = screen.map_node_at(x, y, floor_map)
                                if screen.can_pan_map_at(x, y, floor_map):
                                    map_pan = MapPan(x, y, node_id)
                                elif node_id:
                                    open_map_preview(node_id)
                    elif mode == "complete" and screen.floor_complete_clicked(
                        x, y, floor_map.floor_number if floor_map else 3
                    ):
                        if floor_map and floor_map.floor_number < 3:
                            floor_transition_target = (
                                FloorTwo() if floor_map.floor_number == 1 else FloorThree()
                            )
                            floor_transition_started_at = time.monotonic()
                            mode = "floor_transition"
                        else:
                            request_exit("title")
                    elif mode == "final_credits" and screen.final_return_clicked(x, y):
                        reset_campaign()
                        mode = "title"
                    elif mode == "battle" and battle:
                        if tutorial and tutorial.open:
                            if tutorial.page > 0 and screen.tutorial_previous_clicked(x, y):
                                tutorial.previous()
                            elif screen.tutorial_next_clicked(x, y):
                                tutorial.next()
                        elif tutorial and tutorial.battle.order_highlight_pending:
                            pass
                        elif battle.phase == "defeat":
                            choice = screen.defeat_choice_at(x, y)
                            if choice is not None:
                                resolve_battle_defeat(choice)
                        elif battle.phase == "boss_final_clear" and screen.final_clear_confirm_clicked(x, y):
                            if counted_battle is not battle:
                                completed_turns += battle.round
                                counted_battle = battle
                            final_clear_turns = completed_turns
                            if floor_map and active_node_id:
                                floor_map.complete_node(active_node_id)
                            screen.title_cleared = True
                            try:
                                record_final_clear(project_root, final_clear_turns)
                                clear_history = clear_turn_records(project_root)
                            except OSError as exc:
                                print(f"클리어 기록을 저장할 수 없습니다: {exc}")
                            battle = None
                            active_node_id = None
                            mode = "final_credits"
                        else:
                            screen.handle_mouse_click(battle, x, y)
                    elif mode == "tutorial_reward" and tutorial:
                        choice_index = screen.reward_choice_at(x, y)
                        skills = tutorial.battle.enemies[0].skills
                        if choice_index is not None and choice_index < len(skills):
                            tutorial_reward_cursor = choice_index
                            tutorial_reward_card = player_reward_card(skills[choice_index])
                            tutorial_reward_source = tutorial.battle.enemies[0].name
                            tutorial_character_cursor = -1
                            mode = "tutorial_reward_target"
                    elif mode == "tutorial_reward_target" and tutorial and tutorial_reward_card:
                        if screen.reward_character_back_clicked(x, y):
                            mode = "tutorial_reward"
                        else:
                            character_index = screen.reward_character_at(x, y)
                            if character_index is not None and character_index < len(tutorial.battle.party):
                                hero = tutorial.battle.party[character_index]
                                hero.deck.append(tutorial_reward_card)
                                tutorial.show((
                                    f"{hero.name.split(' · ')[0]}의 덱에 {tutorial_reward_card.name} 카드를 추가했어요!",
                                    "전투와 보상 선택을 모두 마쳤어요!",
                                    "이제 시작 화면으로 돌아가 자유롭게 모험을 시작해 보세요.",
                                ))
                                mode = "tutorial_complete"
                    elif mode == "tutorial_complete" and tutorial:
                        if tutorial.page > 0 and screen.tutorial_previous_clicked(x, y):
                            tutorial.previous()
                        elif screen.tutorial_next_clicked(x, y) and tutorial.next():
                            battle = None
                            tutorial = None
                            mode = "title"
                    elif mode == "reward":
                        if reward_stage == "card":
                            if battle is not None and screen.reward_skip_clicked(x, y):
                                skip_battle_card_reward()
                                continue
                            choice_index = screen.reward_choice_at(x, y)
                            if choice_index is not None and choice_index < len(reward_options):
                                reward_cursor = choice_index
                                source_name, enemy_skill = reward_options[choice_index]
                                pending_reward_card = player_reward_card(enemy_skill)
                                pending_reward_source = source_name
                                if pending_reward_card.ultimate_owner_id:
                                    claim_reward(pending_reward_card.ultimate_owner_id)
                                else:
                                    reward_stage = "character"
                                    reward_character_cursor = -1
                        elif screen.reward_character_back_clicked(x, y):
                            back_from_reward_selection()
                        else:
                            character_index = screen.reward_character_at(x, y)
                            if character_index is not None and character_index < len(campaign_roster):
                                reward_character_cursor = character_index
                                claim_reward(campaign_roster[character_index].unit_id)
                    elif mode == "reward_upgrade_target":
                        character_index = screen.reward_character_at(x, y)
                        if character_index is not None and character_index < len(campaign_roster):
                            level_up_character_id = campaign_roster[character_index].unit_id
                            level_up_stat = None
                            level_up_spinning = False
                            displayed_roll = 0
                            level_up_roll_range = (1, 9)
                            mode = "level_up"
                    elif mode == "card_replace" and pending_reward_target_id:
                        if screen.card_replace_cancel_clicked(x, y):
                            back_from_reward_selection()
                        else:
                            replace_index = screen.card_replace_at(x, y)
                            if replace_index is not None:
                                claim_reward(pending_reward_target_id, replace_index)
                    elif mode == "shop_card_target" and shop_card_offer_index is not None:
                        if screen.reward_character_back_clicked(x, y):
                            shop_card_offer_index = None
                            pending_shop_card = None
                            mode = "shop"
                        else:
                            character_index = screen.reward_character_at(x, y)
                            if character_index is not None and character_index < len(campaign_roster):
                                shop_card_target_id = campaign_roster[character_index].unit_id
                                purchase = shop.purchase_card(
                                    shop_card_offer_index, shop_card_target_id, coins,
                                    campaign_roster, campaign_decks,
                                )
                                if purchase.kind == "replace_card":
                                    card_replace_cursor = -1
                                    mode = "shop_card_replace"
                                elif purchase.kind == "card":
                                    coins = purchase.coins
                                    mode = "shop"
                                    shop_card_offer_index = None
                                    shop_card_target_id = None
                                    pending_shop_card = None
                    elif mode == "shop_card_replace" and shop_card_target_id and shop_card_offer_index is not None:
                        if screen.card_replace_cancel_clicked(x, y):
                            shop_card_target_id = None
                            mode = "shop_card_target"
                        else:
                            replace_index = screen.card_replace_at(x, y)
                            if replace_index is not None:
                                purchase = shop.purchase_card(
                                    shop_card_offer_index, shop_card_target_id, coins,
                                    campaign_roster, campaign_decks, replace_index,
                                )
                                if purchase.kind == "card":
                                    coins = purchase.coins
                                    mode = "shop"
                                    shop_card_offer_index = None
                                    shop_card_target_id = None
                                    pending_shop_card = None
                    elif mode == "level_up_result" and level_up_result:
                        if (
                            screen.level_up_result_confirm_clicked(x, y)
                        ):
                            confirm_level_up_result()
                    elif mode == "trait_choice" and pending_trait_character_id:
                        if screen.trait_choice_confirm_clicked(x, y):
                            choose_trait(trait_choice_cursor)
                        else:
                            choice = screen.trait_choice_at(x, y)
                            if choice is not None:
                                trait_choice_cursor = choice
                    elif mode == "shop":
                        if screen.shop_leave_clicked(x, y):
                            leave_shop()
                        elif screen.shop_reroll_clicked(x, y):
                            coins = shop.reroll(coins, campaign_roster, relic_ids)
                        else:
                            offer_index = screen.shop_offer_at(x, y)
                            if offer_index is not None:
                                purchase = shop.purchase(
                                    offer_index,
                                    coins,
                                    campaign_roster,
                                    relic_ids,
                                    campaign_decks,
                                )
                                coins = purchase.coins
                                if purchase.kind == "upgrade" and purchase.item_id:
                                    level_up_character_id = purchase.item_id
                                    level_up_stat = None
                                    level_up_spinning = False
                                    level_up_roll_range = (1, 9)
                                    level_up_from_reward = False
                                    mode = "level_up"
                                elif purchase.kind == "replace_relic" and purchase.offer:
                                    pending_relic_offer = purchase.offer
                                    mode = "relic_replace"
                                elif purchase.kind == "select_revive_target":
                                    revive_offer_index = offer_index
                                    mode = "revive_target"
                                elif purchase.kind == "select_card_target" and purchase.item_id:
                                    shop_card_offer_index = offer_index
                                    pending_shop_card = common_card(purchase.item_id)
                                    reward_character_cursor = -1
                                    mode = "shop_card_target"
                    elif mode == "revive_target" and revive_offer_index is not None:
                        if screen.revive_cancel_clicked(x, y):
                            revive_offer_index = None
                            mode = "shop"
                        else:
                            target_id = screen.revive_target_at(campaign_roster, x, y)
                            if target_id is not None:
                                purchase = shop.purchase(
                                    revive_offer_index, coins, campaign_roster, relic_ids, campaign_decks,
                                    revive_target_id=target_id,
                                )
                                coins = purchase.coins
                                revive_offer_index = None
                                mode = "shop"
                    elif mode == "level_up":
                        selected_stat = screen.level_up_stat_at(x, y)
                        if selected_stat:
                            level_up_stat = selected_stat
                            hero = next(
                                (member for member in campaign_roster if member.unit_id == level_up_character_id),
                                None,
                            )
                            if hero:
                                level_up_roll_range = hero.level_up_roll_range(selected_stat)
                                minimum, maximum = level_up_roll_range
                                if not minimum <= displayed_roll <= maximum:
                                    displayed_roll = 0
                        elif screen.level_up_spin_clicked(x, y) and level_up_stat:
                            if level_up_spinning:
                                stop_level_up()
                            else:
                                level_up_spinning = True
                                displayed_roll = 0
                    elif mode == "relic_replace":
                        if screen.relic_replace_cancel_clicked(x, y):
                            pending_relic_offer = None
                            mode = "shop"
                            shop.notice = "유물 교체를 취소했습니다."
                        else:
                            relic_index = screen.relic_replace_at(x, y)
                            if relic_index is not None and pending_relic_offer and pending_relic_offer.item_id:
                                coins = shop.replace_relic(relic_index, relic_ids, coins, pending_relic_offer)
                                if pending_relic_offer.sold:
                                    pending_relic_offer = None
                                    mode = "shop"
                    elif mode == "reward_relic_replace" and pending_reward_relic_id:
                        if screen.relic_replace_cancel_clicked(x, y):
                            finish_map_reward("유물 교환을 포기했습니다.")
                        else:
                            relic_index = screen.relic_replace_at(x, y)
                            if relic_index is not None and relic_index < len(relic_ids):
                                relic_ids[relic_index] = pending_reward_relic_id
                                relic_name = next(
                                    relic.name for relic in RELICS
                                    if relic.relic_id == pending_reward_relic_id
                                )
                                finish_map_reward(f"유물 획득 · {relic_name}")
            now = time.monotonic()
            if mode == "title":
                screen.draw_title(present=exit_confirmation is None)
            elif mode == "records":
                screen.draw_records(clear_history, record_page, present=exit_confirmation is None)
            elif mode == "tutorial_reward" and tutorial:
                enemy = tutorial.battle.enemies[0]
                screen.draw_reward_choice(
                    "A", [(enemy.name, skill) for skill in enemy.skills],
                    tutorial_reward_cursor, 0, 1, title="튜토리얼 · 적 스킬 보상",
                    present=exit_confirmation is None,
                )
            elif mode == "tutorial_reward_target" and tutorial and tutorial_reward_card:
                decks = {
                    hero.unit_id: [*hero.deck, *hero.hand, *hero.discard]
                    for hero in tutorial.battle.party
                }
                screen.draw_reward_character_choice(
                    tutorial_reward_card, tutorial_reward_source, tutorial.battle.party,
                    decks, tutorial_character_cursor, 0, 1,
                    present=exit_confirmation is None,
                )
            elif mode == "tutorial_complete" and tutorial and battle:
                screen.draw(battle, now, 1, present=False, show_round_intro=False)
                screen.draw_tutorial_dialog(
                    tutorial.text, tutorial.page, len(tutorial.pages),
                    present=exit_confirmation is None,
                )
            elif mode == "final_credits":
                screen.draw_final_credits(final_clear_turns, present=exit_confirmation is None)
            elif mode == "select":
                elapsed = now - departure_started_at if departure_started_at is not None else None
                if elapsed is not None and elapsed >= DEPARTURE_SECONDS and selected_character_id:
                    campaign_decks[selected_character_id] = starter_deck(selected_character_id)
                    floor_map = FloorOne()
                    map_scroll_y = 0
                    mode = "map"
                    departure_started_at = None
                else:
                    screen.draw_character_select(
                        offers, selected_character_id, elapsed,
                        present=exit_confirmation is None,
                    )
            elif (
                mode == "floor_transition" and floor_map and floor_transition_target
                and floor_transition_started_at is not None and selected_character_id
            ):
                elapsed = now - floor_transition_started_at
                slide_distance = screen.map_viewport[2] + 80
                folded_inset = screen.map_fold_inset(1)
                if elapsed < MAP_UNROLL_SECONDS:
                    screen.draw_map(
                        floor_map, selected_character_id, decks=campaign_decks,
                        coins=coins, party=campaign_roster, relic_ids=relic_ids,
                        scroll_y=screen.max_map_scroll(floor_map),
                        unroll_inset=screen.map_fold_inset(elapsed / MAP_UNROLL_SECONDS),
                        interactive=False,
                    )
                elif elapsed < MAP_UNROLL_SECONDS + MAP_SCROLL_EXIT_SECONDS:
                    progress = (elapsed - MAP_UNROLL_SECONDS) / MAP_SCROLL_EXIT_SECONDS
                    eased = progress * progress * (3 - 2 * progress)
                    screen.draw_map(
                        floor_map, selected_character_id, decks=campaign_decks,
                        coins=coins, party=campaign_roster, relic_ids=relic_ids,
                        scroll_y=screen.max_map_scroll(floor_map),
                        unroll_inset=folded_inset,
                        map_offset_x=-round(slide_distance * eased), interactive=False,
                    )
                else:
                    if floor_map is not floor_transition_target:
                        floor_map = floor_transition_target
                        map_scroll_y = 0
                        fully_restore_party(campaign_roster)
                    arrival_elapsed = elapsed - MAP_UNROLL_SECONDS - MAP_SCROLL_EXIT_SECONDS
                    if arrival_elapsed < MAP_SCROLL_ENTER_SECONDS:
                        progress = arrival_elapsed / MAP_SCROLL_ENTER_SECONDS
                        eased = progress * progress * (3 - 2 * progress)
                        screen.draw_map(
                            floor_map, selected_character_id, decks=campaign_decks,
                            coins=coins, party=campaign_roster, relic_ids=relic_ids,
                            scroll_y=0, unroll_inset=folded_inset,
                            map_offset_x=round(slide_distance * (1 - eased)), interactive=False,
                        )
                    else:
                        screen.draw_map(
                            floor_map, selected_character_id, decks=campaign_decks,
                            coins=coins, party=campaign_roster, relic_ids=relic_ids,
                            scroll_y=0, interactive=False,
                        )
                        if screen.map_is_open(floor_map):
                            mode = "map"
                            map_notice = f"{floor_map.floor_title}에 진입했습니다."
                            map_notice_until = now + 4.0
                            floor_transition_target = None
                            floor_transition_started_at = None
            elif mode == "map" and floor_map and selected_character_id:
                screen.draw_map(
                    floor_map,
                    selected_character_id,
                    map_notice if now < map_notice_until else "",
                    campaign_decks,
                    coins=coins,
                    party=campaign_roster,
                    relic_ids=relic_ids,
                    scroll_y=map_scroll_y,
                    preview_node=floor_map.nodes[map_preview_node_id] if map_preview_node_id else None,
                    preview_enemies=map_preview_battle.enemies if map_preview_battle else None,
                    preview_offers=map_preview_shop.offers if map_preview_shop else None,
                    present=exit_confirmation is None,
                )
            elif mode == "shop":
                screen.draw_shop(
                    coins,
                    shop.offers,
                    campaign_roster,
                    relic_ids,
                    shop.next_reroll_cost,
                    shop.notice,
                    floor_number=floor_map.floor_number,
                )
            elif mode == "shop_card_target" and pending_shop_card:
                screen.draw_reward_character_choice(
                    pending_shop_card, "상점", campaign_roster, campaign_decks,
                    reward_character_cursor, coins, floor_map.floor_number if floor_map else 1,
                    shop_purchase=True,
                )
            elif mode == "shop_card_replace" and pending_shop_card and shop_card_target_id:
                target_hero = next(
                    (hero for hero in campaign_roster if hero.unit_id == shop_card_target_id), None
                )
                if target_hero:
                    screen.draw_card_replacement(
                        target_hero, pending_shop_card, "상점",
                        campaign_decks[shop_card_target_id], card_replace_cursor,
                        floor_map.floor_number if floor_map else 1,
                    )
            elif mode == "revive_target" and revive_offer_index is not None:
                screen.draw_revive_targets(campaign_roster, shop.offers[revive_offer_index].price)
            elif mode == "level_up_result" and level_up_result:
                hero_name, stat_name, roll, before, after = level_up_result
                screen.draw_level_up_result(hero_name, stat_name, roll, before, after)
            elif mode == "trait_choice" and pending_trait_character_id:
                hero = next((member for member in campaign_roster if member.unit_id == pending_trait_character_id), None)
                if hero:
                    screen.draw_trait_choice(
                        hero, available_traits(hero.unit_id, hero.bonus_traits), trait_choice_cursor,
                    )
            elif mode == "reward_upgrade_target":
                screen.draw_reward_upgrade_target(
                    campaign_roster, reward_character_cursor,
                    floor_map.floor_number if floor_map else 1,
                )
            elif mode == "level_up" and level_up_character_id:
                hero = next(
                    (member for member in campaign_roster if member.unit_id == level_up_character_id),
                    None,
                )
                if hero:
                    if level_up_spinning and (displayed_roll == 0 or now >= next_roll_at):
                        minimum, maximum = level_up_roll_range
                        choices = [n for n in range(minimum, maximum + 1) if n != displayed_roll]
                        displayed_roll = random.choice(choices) if choices else minimum
                        next_roll_at = now + 1 / 13
                    screen.draw_level_up(
                        hero,
                        level_up_stat,
                        level_up_spinning,
                        displayed_roll if level_up_spinning else 0,
                        level_up_roll_range,
                        coins,
                        reward=level_up_from_reward,
                    )
            elif mode == "relic_replace" and pending_relic_offer and pending_relic_offer.item_id:
                screen.draw_relic_replacement(
                    relic_ids,
                    pending_relic_offer.item_id,
                    coins,
                    pending_relic_offer.price,
                )
            elif mode == "reward_relic_replace" and pending_reward_relic_id:
                screen.draw_relic_replacement(
                    relic_ids,
                    pending_reward_relic_id,
                    coins,
                    0,
                    is_reward=True,
                )
            elif mode == "battle" and battle:
                if exit_confirmation is None:
                    battle.update(now)
                if tutorial and exit_confirmation is None:
                    tutorial.sync()
                tutorial_popup = bool(tutorial and tutorial.open)
                tutorial_order_highlight = bool(tutorial and tutorial.battle.order_highlight_pending and not tutorial_popup)
                screen.draw(
                    battle, exit_confirmation_started_at if exit_confirmation else now,
                    floor_map.floor_number if floor_map else 1,
                    present=not (tutorial_popup or tutorial_order_highlight or exit_confirmation),
                    show_round_intro=not (tutorial_popup or tutorial_order_highlight),
                )
                if tutorial and tutorial.open:
                    screen.draw_tutorial_dialog(
                        tutorial.text, tutorial.page, len(tutorial.pages),
                        present=exit_confirmation is None,
                    )
                elif tutorial_order_highlight:
                    screen.draw_tutorial_order_highlight(present=exit_confirmation is None)
                if exit_confirmation is not None:
                    pass
                elif tutorial and battle.phase == "victory" and tutorial.victory_explained and not tutorial.open:
                    mode = "tutorial_reward"
                elif tutorial and battle.phase == "defeat":
                    battle = None
                    tutorial = None
                    mode = "title"
                elif tutorial:
                    pass
                elif battle.phase == "victory":
                    if return_to_map_at is None:
                        if counted_battle is not battle:
                            completed_turns += battle.round
                            counted_battle = battle
                        return_to_map_at = now + 1.1
                        if not reward_coins_paid and active_node_id:
                            encounter_kind = (
                                floor_map.nodes[active_node_id].kind
                                if floor_map and active_node_id in floor_map.nodes
                                else "battle"
                            )
                            last_coin_reward = victory_coins(encounter_kind, relic_ids)
                            coins += last_coin_reward
                            reward_coins_paid = True
                    elif now >= return_to_map_at and battle.final_boss:
                        floor_map.complete_node(active_node_id)
                        mode = "complete"
                        return_to_map_at = None
                    elif now >= return_to_map_at:
                        reward_character_id = selected_character_id
                        reward_options = []
                        seen_skills = set()
                        for enemy in battle.enemies:
                            for skill in enemy.skills:
                                key = (skill.source_enemy_id, skill.name)
                                if not enemy.alive and skill.rewardable and key not in seen_skills:
                                    seen_skills.add(key)
                                    reward_options.append((enemy.name, skill))
                        reward_cursor = -1
                        reward_stage = "card"
                        reward_character_cursor = -1
                        pending_reward_card = None
                        pending_reward_source = None
                        mode = "reward"
                        return_to_map_at = None
            elif mode == "reward" and reward_character_id:
                if reward_stage == "card":
                    title = "전투 승리 · 스킬 보상" if battle else "스테이지 보상"
                    if reward_options and reward_options[0][1].ultimate_owner_id:
                        title = "각성 · 궁극 카드" if floor_map.nodes[active_node_id].starred else "희귀 보상 · 궁극 카드"
                    elif not battle and floor_map and floor_map.nodes[active_node_id].starred:
                        title = "각성 · 정예 스킬"
                    screen.draw_reward_choice(
                        reward_character_id,
                        reward_options,
                        reward_cursor,
                        coins,
                        floor_map.floor_number if floor_map else 1,
                        title=title,
                        allow_skip=battle is not None,
                    )
                elif pending_reward_card and pending_reward_source:
                    screen.draw_reward_character_choice(
                        pending_reward_card,
                        pending_reward_source,
                        campaign_roster,
                        campaign_decks,
                        reward_character_cursor,
                        coins,
                        floor_map.floor_number if floor_map else 1,
                    )
            elif mode == "card_replace" and pending_reward_target_id and pending_reward_card:
                target_hero = next(
                    (hero for hero in campaign_roster if hero.unit_id == pending_reward_target_id),
                    None,
                )
                if target_hero:
                    screen.draw_card_replacement(
                        target_hero,
                        pending_reward_card,
                        pending_reward_source or "적",
                        campaign_decks.get(pending_reward_target_id, []),
                        card_replace_cursor,
                        floor_map.floor_number if floor_map else 1,
                    )
            elif mode == "complete":
                screen.draw_floor_complete(
                    coins, floor_map.floor_number if floor_map else 1,
                    floor_map=floor_map, character_id=selected_character_id,
                    party=campaign_roster, decks=campaign_decks, relic_ids=relic_ids,
                    present=exit_confirmation is None,
                )
            if exit_confirmation is not None:
                screen.draw_exit_confirmation(exit_confirmation, exit_confirmation_cursor)
            node_kind = (
                floor_map.nodes[active_node_id].kind
                if floor_map and active_node_id and active_node_id in floor_map.nodes else None
            )
            bgm.update(
                mode,
                floor_map.floor_number if floor_map else 1,
                node_kind,
                battle.encounter_id if battle else None,
                battle.final_boss.stage if battle and battle.final_boss else 1,
                now,
                battle_phase=battle.phase if battle else None,
                title_cleared=screen.title_cleared,
            )
            if battle:
                sfx.drain(battle.sfx_events, screen.sfx_events)
            else:
                sfx.drain(screen.sfx_events)
            elapsed = time.monotonic() - frame_start
            if elapsed < 1 / 60:
                time.sleep(1 / 60 - elapsed)
    finally:
        bgm.stop()
        p2d.close_canvas()


if __name__ == "__main__":
    main()
