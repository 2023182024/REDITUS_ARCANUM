"""Shop session state and purchase rules."""

from __future__ import annotations

from dataclasses import dataclass

from campaign_economy import (
    SHOP_REROLL_STEP, ShopOffer, adjusted_price, make_shop_offers, party_heal_offer, revive_hp, shop_heal_amount,
)
from cards import MAX_DECK_SIZE, SkillCard, common_card, normal_card_count, starter_deck
from relics import MAX_RELICS, RELIC_BY_ID
from units import PlayerCharacter, create_party


@dataclass
class ShopAction:
    kind: str
    coins: int
    item_id: str | None = None
    offer: ShopOffer | None = None


class ShopSession:
    def __init__(self) -> None:
        self.offers: list[ShopOffer] = []
        self.reroll_count = 0
        self.notice = ""

    def reset(self) -> None:
        self.offers.clear()
        self.reroll_count = 0
        self.notice = ""

    @property
    def next_reroll_cost(self) -> int:
        return self.reroll_count * SHOP_REROLL_STEP

    def enter(self, party: list[PlayerCharacter], relic_ids: list[str]) -> None:
        self.offers = make_shop_offers(party, relic_ids)
        self.reroll_count = 0
        self.notice = ""

    def reroll(self, coins: int, party: list[PlayerCharacter], relic_ids: list[str]) -> int:
        cost = self.next_reroll_cost
        if coins < cost:
            self.notice = "코인이 부족합니다."
            return coins

        coins -= cost
        self.reroll_count += 1
        self.offers = make_shop_offers(party, relic_ids)
        self.notice = f"상품을 재배치했습니다. 다음 재배치 비용 {self.reroll_count * SHOP_REROLL_STEP}코인"
        return coins

    def purchase(
        self,
        offer_index: int,
        coins: int,
        party: list[PlayerCharacter],
        relic_ids: list[str],
        decks: dict[str, list[SkillCard]],
        *,
        revive_target_id: str | None = None,
    ) -> ShopAction:
        if not 0 <= offer_index < len(self.offers):
            return ShopAction("none", coins)

        offer = self.offers[offer_index]
        if not offer.available or offer.sold or not offer.item_id:
            return ShopAction("none", coins)
        if coins < offer.price:
            self.notice = "코인이 부족합니다."
            return ShopAction("none", coins)

        if offer.category == "card":
            return ShopAction("select_card_target", coins, offer.item_id, offer)

        if offer.category == "recruit":
            coins -= offer.price
            decks[offer.item_id] = starter_deck(offer.item_id)
            recruit = create_party([offer.item_id], decks)[0]
            party.append(recruit)
            offer.sold = True
            self.notice = f"{recruit.name}을(를) 동료로 영입했습니다."
            return ShopAction("recruit", coins, offer.item_id)

        if offer.category == "upgrade":
            coins -= offer.price
            offer.sold = True
            return ShopAction("upgrade", coins, offer.item_id)

        if offer.category == "relic":
            if len(relic_ids) >= MAX_RELICS:
                return ShopAction("replace_relic", coins, offer.item_id, offer)
            coins -= offer.price
            relic_ids.append(offer.item_id)
            offer.sold = True
            self.notice = f"{RELIC_BY_ID[offer.item_id].name}을(를) 획득했습니다."
            self.refresh_prices(relic_ids)
            return ShopAction("relic", coins, offer.item_id)

        if offer.category == "revive":
            fallen = [hero for hero in party if not hero.alive]
            if fallen and revive_target_id is None:
                return ShopAction("select_revive_target", coins)
            target = next((hero for hero in fallen if hero.unit_id == revive_target_id), None)
            if target is None:
                return ShopAction("none", coins)
            target.hp = revive_hp(target)
            target.alive = True
            offer.sold = True
            for index, other in enumerate(self.offers):
                if other.category == "heal" and not other.available and not other.sold:
                    self.offers[index] = party_heal_offer(party, "merchant_scale" in relic_ids)
            self.notice = f"{target.name.split(' · ')[0]} 부활 · HP {target.hp}/{target.max_hp}"
            return ShopAction("revived", coins - offer.price, target.unit_id)

        if offer.category == "heal":
            coins -= offer.price
            for hero in party:
                hero.hp += shop_heal_amount(hero)
            offer.sold = True
            self.notice = "생존 중인 아군의 체력을 35% 회복했습니다."
            return ShopAction("heal", coins, offer.item_id)

        return ShopAction("none", coins)

    def purchase_card(
        self, offer_index: int, character_id: str, coins: int,
        party: list[PlayerCharacter], decks: dict[str, list[SkillCard]],
        replace_index: int | None = None,
    ) -> ShopAction:
        if not 0 <= offer_index < len(self.offers):
            return ShopAction("none", coins)
        offer = self.offers[offer_index]
        hero = next((member for member in party if member.unit_id == character_id), None)
        if offer.category != "card" or not offer.available or offer.sold or not offer.item_id or hero is None:
            return ShopAction("none", coins)
        if coins < offer.price:
            self.notice = "코인이 부족합니다."
            return ShopAction("none", coins)
        deck = decks[character_id]
        if normal_card_count(deck) >= MAX_DECK_SIZE and replace_index is None:
            return ShopAction("replace_card", coins, character_id, offer)
        if replace_index is not None and (
            not 0 <= replace_index < len(deck) or deck[replace_index].ultimate_owner_id
        ):
            return ShopAction("none", coins)
        if replace_index is not None:
            removed = deck.pop(replace_index)
            for zone in (hero.hand, hero.discard, hero.deck):
                if removed in zone:
                    zone.remove(removed)
                    break
        card = common_card(offer.item_id)
        deck.append(card)
        hero.deck.append(card)
        offer.sold = True
        self.notice = f"{hero.name.split(' · ', 1)[0]}의 덱에 {card.name} 추가"
        return ShopAction("card", coins - offer.price, character_id, offer)

    def replace_relic(
        self,
        relic_index: int,
        relic_ids: list[str],
        coins: int,
        offer: ShopOffer,
    ) -> int:
        if (
            not 0 <= relic_index < len(relic_ids)
            or not offer.item_id
            or coins < offer.price
        ):
            self.notice = "코인이 부족하거나 교체 대상이 유효하지 않습니다."
            return coins

        old_relic = relic_ids[relic_index]
        new_relic = offer.item_id
        coins -= offer.price
        relic_ids[relic_index] = new_relic
        offer.sold = True
        self.refresh_prices(relic_ids)
        self.notice = (
            f"{RELIC_BY_ID[old_relic].name}을 버리고 "
            f"{RELIC_BY_ID[new_relic].name}을 획득했습니다."
        )
        return coins

    def refresh_prices(self, relic_ids: list[str]) -> None:
        discount = "merchant_scale" in relic_ids
        for offer in self.offers:
            if offer.available and not offer.sold and offer.base_price is not None:
                offer.price = adjusted_price(offer.base_price, discount)
