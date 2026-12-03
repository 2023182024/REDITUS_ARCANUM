"""Create reusable, text-free frames for the character upgrade screens."""

from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "images" / "ui" / "growth"
SCALE = 2
GOLD = (222, 183, 106)
ACCENTS = {
    "A": (106, 200, 185),
    "B": (116, 175, 226),
    "C": (185, 147, 224),
    "D": (229, 173, 111),
}


def scaled(box):
    return tuple(round(point * SCALE) for point in box)


def render(size, painter):
    canvas = Image.new("RGBA", (size[0] * SCALE, size[1] * SCALE))
    painter(ImageDraw.Draw(canvas))
    return canvas.resize(size, Image.Resampling.LANCZOS)


def rounded(draw, box, radius, *, fill, outline, width=1):
    draw.rounded_rectangle(scaled(box), radius * SCALE, fill=fill,
                           outline=outline, width=width * SCALE)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for character_id, accent in ACCENTS.items():
        for selected in (False, True):
            def stat_frame(draw):
                border = accent if selected else GOLD
                fill = (36, 45, 65, 255) if selected else (27, 35, 53, 255)
                rounded(draw, (0, 0, 271, 284), 15, fill=fill,
                        outline=(*border, 255), width=3 if selected else 1)
                if selected:
                    rounded(draw, (8, 8, 263, 276), 11, fill=None,
                            outline=(*accent, 145))
                draw.line(scaled((24, 31, 248, 31)), fill=border, width=2 * SCALE)
                draw.line(scaled((34, 183, 238, 183)), fill=(103, 96, 85), width=SCALE)
                rounded(draw, (40, 220, 232, 260), 8,
                        fill=(63, 52, 39, 255) if selected else (38, 47, 62, 255),
                        outline=(*border, 255))

            suffix = "selected" if selected else "available"
            render((272, 285), stat_frame).save(
                OUTPUT / f"stat_{character_id}_{suffix}.png", optimize=True)

    def roulette_frame(draw):
        rounded(draw, (0, 0, 869, 157), 15, fill=(25, 34, 52, 250),
                outline=(*GOLD, 255), width=2)
        draw.line(scaled((298, 22, 298, 136)), fill=(96, 90, 80), width=SCALE)
        draw.line(scaled((536, 22, 536, 136)), fill=(96, 90, 80), width=SCALE)

    render((870, 158), roulette_frame).save(OUTPUT / "roulette.png", optimize=True)

    def result_frame(draw):
        rounded(draw, (0, 0, 869, 451), 15, fill=(25, 34, 52, 250),
                outline=(*GOLD, 255), width=2)
        for y in (75, 157, 239, 321, 380):
            draw.line(scaled((26, y, 844, y)), fill=(77, 82, 92), width=SCALE)

    render((870, 452), result_frame).save(OUTPUT / "result.png", optimize=True)
    print(f"Wrote growth UI frames to {OUTPUT}")


if __name__ == "__main__":
    main()
