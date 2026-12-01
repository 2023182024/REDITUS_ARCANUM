"""Pinned companion notices in the 1280×720 selection scene."""

import math
import textwrap
from dataclasses import dataclass

import pico2d as p2d

from cards import starter_deck
from ui import HEIGHT, SCALE_X, SCALE_Y, WIDTH
from units import CHARACTER_DATA, character_info


DEPARTURE_SECONDS = 1.12
PAPER_W, PAPER_H = 432, 463
INK = (53, 39, 33)
SEPIA = (110, 81, 57)


@dataclass
class NoticePose:
    # Screen pixels, measured from the top left. All layers pivot around the pin.
    x: float
    y: float
    angle: float
    scale: float = 1.0

    def point(self, x, y):
        dx, dy = (x - PAPER_W / 2) * self.scale, (y - 10) * self.scale
        c, s = math.cos(self.angle), math.sin(self.angle)
        return self.x + c * dx - s * dy, self.y + s * dx + c * dy

    def local(self, x, y):
        dx, dy = x - self.x, y - self.y
        c, s = math.cos(self.angle), math.sin(self.angle)
        return PAPER_W / 2 + (c * dx + s * dy) / self.scale, 10 + (c * dy - s * dx) / self.scale

    def image(self, image, x, y, w, h):
        cx, cy = self.point(x, y)
        image.rotate_draw(-self.angle, cx, HEIGHT - cy, w * self.scale, h * self.scale)


class Noticeboard:
    def __init__(self, asset_root):
        folder = asset_root / "images" / "ui" / "noticeboard"
        self.deck_sizes = {key: len(starter_deck(key)) for key in CHARACTER_DATA}
        self.board = p2d.load_image(str(folder / "board.jpg"))
        self.paper = p2d.load_image(str(folder / "paper.png"))
        self.seal = p2d.load_image(str(folder / "seal.png"))
        self.pin = p2d.load_image(str(folder / "pin.png"))

    @staticmethod
    def pose(slot, elapsed=0.0):
        x, y, tilt = ((391, 139, -2), (891, 138, 1.5))[slot]
        lift = min(1.0, max(0.0, (elapsed - 0.15) / 0.22))
        exit_progress = min(1.0, max(0.0, (elapsed - 0.45) / 0.47)) ** 2
        return NoticePose(x + 80 * exit_progress, y - 16 * lift + 650 * exit_progress,
                          math.radians(tilt - 3 * lift + 15 * exit_progress), 1 + 0.055 * lift + 0.08 * exit_progress)

    def candidate_at(self, offers, x, y):
        for slot, hero_id in enumerate(offers):
            px, py = self.pose(slot).local(x * SCALE_X, HEIGHT - y * SCALE_Y)
            if 0 <= px <= PAPER_W and 0 <= py <= PAPER_H:
                return hero_id, (23 <= px <= 218 and 390 <= py <= 446)
        return None

    def draw(self, screen, offers, selected_id, elapsed):
        self.board.draw(WIDTH / 2, HEIGHT / 2, WIDTH, HEIGHT)
        for slot, hero_id in enumerate(offers):
            selected = hero_id == selected_id
            t = elapsed if selected and elapsed is not None else 0
            pose = self.pose(slot, t)
            if t < 0.92:
                self._draw_notice(screen, pose, hero_id, selected)
            if t < 0.25:
                base = self.pose(slot)
                progress = t / 0.25
                self.pin.opacify(1 - progress)
                self.pin.draw(base.x + 28 * progress, HEIGHT - base.y + 18 * progress, 35, 35)
                self.pin.opacify(1.0)

    def _draw_notice(self, screen, pose, hero_id, selected):
        data = character_info(hero_id)
        name, role = data["name"].split(" · ", 1)
        accent = tuple(round(channel * 0.45) for channel in data["accent"])

        def label(x, y, value, size, color=INK, *, right=False, bold=False, font_role="ui"):
            image = screen._text_image(str(value), color, round(size / 0.76), bold=bold, font_role=font_role)
            center = x - image.w / 2 if right else x + image.w / 2
            pose.image(image, center, y, image.w, image.h)

        p2d.SDL_SetTextureColorMod(self.paper.texture, 38, 25, 18)
        self.paper.opacify(0.5)
        pose.image(self.paper, PAPER_W / 2 + 4, PAPER_H / 2 + 7, PAPER_W, PAPER_H)
        self.paper.opacify(1.0)
        p2d.SDL_SetTextureColorMod(self.paper.texture, 255, 255, 255)
        pose.image(self.paper, PAPER_W / 2, PAPER_H / 2, PAPER_W, PAPER_H)
        portrait = screen.portraits[hero_id]
        ratio = min(191 / portrait.w, 263 / portrait.h)
        pose.image(portrait, 118, 252, portrait.w * ratio, portrait.h * ratio)
        label(32, 43, role, 15, accent, bold=True)
        label(32, 83, name, 36, font_role="heading")
        label(222, 148, "고유 특성", 15, accent, bold=True)
        for index, line in enumerate(textwrap.wrap(data["trait"], width=14)):
            label(222, 178 + index * 22, line, 15)
        for index, (key, title) in enumerate((("hp", "체력"), ("attack", "공격"), ("speed", "속도"))):
            y = 258 + index * 40
            label(222, y, title, 15, SEPIA)
            label(389, y, data[key], 22, right=True)
        label(33, 415, f"시작 덱 {self.deck_sizes[hero_id]}장 보기  ›", 16, accent, bold=True)
        if selected:
            pose.image(self.seal, 352, 53, 96, 58)
