"""Render review mockups for each character's level 3/5/7 trait choice window."""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "prototype"))
from traits import TRAITS_BY_CHARACTER  # noqa: E402


OUT = ROOT / "images" / "ui" / "trait_choice_drafts"
GAME_ART = ROOT / "images" / "ui" / "trait_choice"
SIZE = (1440, 960)
SCALE = 2
GOLD = (222, 183, 106)
TEXT = (241, 236, 224)
MUTED = (170, 178, 192)
CONFIG = {
    "A": ("아델린", "수호 · 안정", (225, 190, 126)),
    "B": ("네이라", "회피 · 공격", (178, 142, 217)),
    "C": ("루미엘", "치유 · 순환", (150, 210, 223)),
    "D": ("카르미나", "연격 · 중첩", (226, 139, 136)),
}


def font(size: int, *, heading: bool = False) -> ImageFont.FreeTypeFont:
    name = "Hahmlet-Bold.ttf" if heading else "SUIT-Medium.ttf"
    return ImageFont.truetype(str(ROOT / "fonts" / name), size * SCALE)


def xy(box: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    return tuple(round(value * SCALE) for value in box)


def text(draw: ImageDraw.ImageDraw, x: int, y: int, value: str, size: int,
         color: tuple[int, int, int], *, heading: bool = False,
         anchor: str = "lt") -> None:
    draw.text((x * SCALE, y * SCALE), value, font=font(size, heading=heading),
              fill=color, anchor=anchor, stroke_width=0)


def rounded(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], radius: int,
            fill, outline=None, width: int = 1) -> None:
    draw.rounded_rectangle(xy(box), radius * SCALE, fill=fill, outline=outline,
                           width=width * SCALE)


def centered_lines(draw: ImageDraw.ImageDraw, value: str, center_x: int, top: int,
                   max_width: int, size: int, color, line_gap: int = 8) -> None:
    words = value.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        width = draw.textlength(candidate, font=font(size)) / SCALE
        if width > max_width and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    for index, line in enumerate(lines):
        text(draw, center_x, top + index * (size + line_gap), line, size, color,
             anchor="mt")


def sigil(draw: ImageDraw.ImageDraw, cx: int, cy: int, accent, index: int) -> None:
    r = 46
    draw.ellipse(xy((cx-r, cy-r, cx+r, cy+r)), outline=accent, width=2*SCALE)
    draw.ellipse(xy((cx-r+9, cy-r+9, cx+r-9, cy+r-9)), outline=(*GOLD, 130), width=SCALE)
    if index == 0:
        points = [(cx,cy-30),(cx+24,cy-18),(cx+20,cy+15),(cx,cy+31),
                  (cx-20,cy+15),(cx-24,cy-18)]
        draw.polygon([(x*SCALE,y*SCALE) for x,y in points], fill=(*accent, 60))
        draw.line([(x*SCALE,y*SCALE) for x,y in points+[points[0]]],
                  fill=accent, width=3*SCALE, joint="curve")
    elif index == 1:
        draw.line(xy((cx-24,cy+23,cx+25,cy-25)), fill=accent, width=4*SCALE)
        draw.line(xy((cx-20,cy-9,cx+12,cy+23)), fill=GOLD, width=3*SCALE)
        draw.ellipse(xy((cx-8,cy-8,cx+8,cy+8)), fill=(27,35,54), outline=GOLD,
                     width=2*SCALE)
    else:
        points = []
        for dx,dy in ((0,-33),(9,-9),(32,0),(9,9),(0,33),(-9,9),(-32,0),(-9,-9)):
            points.append(((cx+dx)*SCALE,(cy+dy)*SCALE))
        draw.polygon(points, fill=(*accent, 70))
        draw.line(points+[points[0]], fill=accent, width=3*SCALE, joint="curve")
        draw.ellipse(xy((cx-7,cy-7,cx+7,cy+7)), fill=GOLD)


def portrait(canvas: Image.Image, character_id: str, accent) -> None:
    glow = Image.new("RGBA", canvas.size)
    gd = ImageDraw.Draw(glow)
    gd.ellipse(xy((149, 282, 410, 682)), fill=(*accent, 65))
    glow = glow.filter(ImageFilter.GaussianBlur(44*SCALE))
    canvas.alpha_composite(glow)
    source = Image.open(ROOT / "images" / f"{character_id}.png").convert("RGBA")
    source.thumbnail((284*SCALE, 520*SCALE), Image.Resampling.LANCZOS)
    px = round(274*SCALE - source.width/2)
    py = round(698*SCALE - source.height)
    shadow = Image.new("RGBA", canvas.size)
    shadow.paste((0,0,0,150), (px+9*SCALE,py+10*SCALE,px+9*SCALE+source.width,
                              py+10*SCALE+source.height), source.getchannel("A"))
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(9*SCALE)))
    canvas.alpha_composite(source, (px,py))


def render(character_id: str, level: int) -> Image.Image:
    name, role, accent = CONFIG[character_id]
    background = Image.open(ROOT / "images" / "backgrounds" /
                            "floor1_battle_background.png").convert("RGB")
    background = ImageOps.fit(background, (SIZE[0]*SCALE,SIZE[1]*SCALE),
                              method=Image.Resampling.LANCZOS)
    background = background.filter(ImageFilter.GaussianBlur(5*SCALE)).convert("RGBA")
    canvas = Image.alpha_composite(background,
        Image.new("RGBA", background.size, (6,10,20,208)))
    draw = ImageDraw.Draw(canvas)
    rounded(draw, (76,70,1364,890), 25, (17,23,38,248), GOLD, 3)
    rounded(draw, (88,82,1352,878), 21, None, (86,78,65,255), 1)
    draw.line(xy((120,215,1320,215)), fill=GOLD, width=2*SCALE)
    draw.line(xy((120,764,1320,764)), fill=(103,91,75), width=SCALE)

    text(draw, 126, 101, "CHARACTER GROWTH", 13, GOLD)
    text(draw, 126, 125, f"{name}  ·  Lv.{level} 특성 선택", 34, TEXT, heading=True)
    text(draw, 126, 181, "이번 강화에서 얻을 특성을 하나 선택하세요", 17, MUTED)
    draw.line(xy((940,141,1265,141)), fill=(102,93,78), width=2*SCALE)
    for step, step_level in enumerate((3,5,7)):
        cx = 970 + step*146
        active = step_level == level
        passed = step_level < level
        shade = accent if active else ((118,158,151) if passed else (97,105,123))
        draw.ellipse(xy((cx-27,114,cx+27,168)), fill=(32,39,55), outline=shade,
                     width=(3 if active else 2)*SCALE)
        text(draw, cx, 141, str(step_level), 22, TEXT if active else shade,
             heading=True, anchor="mm")
        text(draw, cx, 182, "선택 중" if active else ("완료" if passed else "예정"),
             12, shade, anchor="mm")

    rounded(draw, (112,244,416,730), 18, (25,34,53,255), (*accent,255), 2)
    draw.line(xy((133,265,395,265)), fill=accent, width=2*SCALE)
    portrait(canvas, character_id, accent)
    draw = ImageDraw.Draw(canvas)
    rounded(draw, (132,667,396,716), 8, (15,21,35,241), (*accent,255), 1)
    text(draw, 264, 684, f"{name}  |  {role}", 17, TEXT, heading=True, anchor="mt")
    text(draw, 264, 735, f"보유 특성  {0 if level == 3 else 1 if level == 5 else 2} / 3",
         14, MUTED, anchor="mt")

    acquired = 0 if level == 3 else 1 if level == 5 else 2
    focused = acquired
    traits = TRAITS_BY_CHARACTER[character_id]
    for index, trait in enumerate(traits):
        left = 441 + index*299
        right = left + 272
        taken = index < acquired
        selected = index == focused
        border = accent if selected else ((84,95,112) if taken else GOLD)
        fill = (36,45,65,255) if selected else (26,35,53,255)
        rounded(draw, (left,255,right,730), 15, fill, (*border,255), 3 if selected else 1)
        if selected:
            rounded(draw, (left+8,263,right-8,722), 11, None, (*accent,130), 1)
        elif taken:
            rounded(draw, (left+1,256,right-1,729), 14, (12,17,28,85))
        draw.line(xy((left+25,286,right-25,286)), fill=border, width=2*SCALE)
        text(draw, left+25, 272, f"0{index+1}", 14, border, heading=True)
        sigil(draw, left+136, 374, accent if not taken else (96,105,119), index)
        text(draw, left+136, 451, trait.name, 22, MUTED if taken else TEXT,
             heading=True, anchor="mt")
        draw.line(xy((left+48,498,right-48,498)), fill=(105,100,89), width=SCALE)
        centered_lines(draw, trait.description, left+136, 524, 220, 17,
                       MUTED if taken else (219,225,230), line_gap=8)
        label = "획득 완료" if taken else ("선택 중" if selected else "선택 가능")
        chip = (45,58,68,255) if taken else ((63,52,39,255) if selected else (38,47,62,255))
        rounded(draw, (left+46,667,right-46,706), 8, chip, (*border,255), 1)
        text(draw, left+136, 686, label, 15, MUTED if taken else border,
             anchor="mm")

    text(draw, 126, 794, "획득 완료된 특성은 다시 선택할 수 없습니다", 14, MUTED)
    text(draw, 126, 828, "마우스 선택  ·  ← → 이동  ·  Enter / Space 확정", 15, TEXT)
    rounded(draw, (1086,789,1309,850), 11, (63,52,39,255), GOLD, 2)
    text(draw, 1198, 819, "이 특성 선택", 19, GOLD, heading=True, anchor="mm")
    return canvas.convert("RGB").resize(SIZE, Image.Resampling.LANCZOS)


def game_asset(size: tuple[int, int], paint) -> Image.Image:
    canvas = Image.new("RGBA", (size[0] * SCALE, size[1] * SCALE))
    paint(ImageDraw.Draw(canvas))
    return canvas.resize(size, Image.Resampling.LANCZOS)


def render_game_art() -> None:
    GAME_ART.mkdir(parents=True, exist_ok=True)

    def modal(draw):
        rounded(draw, (76, 70, 1364, 890), 25, (17, 23, 38, 250), GOLD, 3)
        rounded(draw, (88, 82, 1352, 878), 21, None, (86, 78, 65, 255), 1)
        draw.line(xy((120, 215, 1320, 215)), fill=GOLD, width=2*SCALE)
        draw.line(xy((120, 764, 1320, 764)), fill=(103, 91, 75), width=SCALE)
    game_asset(SIZE, modal).save(GAME_ART / "modal.png", optimize=True)

    for character_id, (_, _, accent) in CONFIG.items():
        def portrait_frame(draw):
            rounded(draw, (0, 0, 303, 485), 18, (25, 34, 53, 255), (*accent, 255), 2)
            draw.line(xy((21, 21, 283, 21)), fill=accent, width=2*SCALE)
        game_asset((304, 486), portrait_frame).save(
            GAME_ART / f"portrait_{character_id}.png", optimize=True)

        for state in ("selected", "available", "acquired"):
            def card_frame(draw):
                chosen = state == "acquired"
                focused = state == "selected"
                border = (84, 95, 112) if chosen else (accent if focused else GOLD)
                fill = (14, 20, 33, 255) if chosen else (
                    (36, 45, 65, 255) if focused else (27, 35, 53, 255))
                rounded(draw, (0, 0, 271, 474), 15, fill, (*border, 255),
                        3 if focused else 1)
                if focused:
                    rounded(draw, (8, 8, 263, 466), 11, None, (*accent, 150), 1)
                draw.line(xy((25, 31, 247, 31)), fill=border, width=2*SCALE)
                draw.line(xy((48, 243, 224, 243)), fill=(105, 100, 89), width=SCALE)
                chip = (43, 56, 64, 255) if chosen else (
                    (63, 52, 39, 255) if focused else (38, 47, 62, 255))
                rounded(draw, (46, 408, 226, 447), 8, chip, (*border, 255), 1)
            game_asset((272, 475), card_frame).save(
                GAME_ART / f"card_{character_id}_{state}.png", optimize=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    render_game_art()
    background = Image.open(ROOT / "images" / "backgrounds" /
                            "floor1_battle_background.png").convert("RGB")
    background = ImageOps.fit(background, SIZE, method=Image.Resampling.LANCZOS)
    background = background.filter(ImageFilter.GaussianBlur(5)).convert("RGBA")
    background = Image.alpha_composite(background,
        Image.new("RGBA", SIZE, (6, 10, 20, 208)))
    background.convert("RGB").save(ROOT / "images" / "ui" /
                                   "trait_choice_background.png", optimize=True)
    for character_id in CONFIG:
        for level in (3,5,7):
            render(character_id, level).save(OUT / f"{character_id}_lv{level}.png", optimize=True)
    overview = Image.new("RGB", SIZE, (10,15,25))
    for index, character_id in enumerate(CONFIG):
        tile = Image.open(OUT / f"{character_id}_lv3.png")
        overview.paste(tile.resize((720,480), Image.Resampling.LANCZOS),
                       ((index%2)*720,(index//2)*480))
    overview.save(OUT / "overview_lv3.png", optimize=True)
    print(f"Created 12 level mockups and overview in {OUT}")


if __name__ == "__main__":
    main()
