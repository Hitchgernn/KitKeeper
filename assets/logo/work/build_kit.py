#!/usr/bin/env python3
"""Generate the KitKeeper logo source SVGs (symbol, small cut, reversed, lockups).

Wordmark glyphs are outlined from Montserrat SemiBold (SIL Open Font License) with fontTools,
so the finished SVGs contain no live <text>.
"""
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
FONT = "/usr/share/fonts/julietaula-montserrat-fonts/Montserrat-SemiBold.otf"
INK = "#1F2622"      # charcoal
ACCENT = "#E0731A"   # amber, used only for the leg that is "out on loan"
WHITE = "#FFFFFF"
WORD = "KitKeeper"

# --- Symbol geometry (256 canvas, bbox centred on 128,128) -----------------
# Main cut. Stem 40 wide, arm and leg on exact 45 degree edges.
MAIN_BODY = "M53 40H93V100L153 40H203L93 150V216H53Z"
MAIN_LEG = "M116 176H166L206 216H156Z"
# Small cut: heavier stem, bigger leg and gap so the detached piece survives 16 px.
SMALL_BODY = "M36 32H84V108L160 32H220L84 168V224H36Z"
SMALL_LEG = "M120 184H180L220 224H160Z"


def symbol_group(body, leg, body_fill, leg_fill, transform=""):
    t = f' transform="{transform}"' if transform else ""
    return f'<g{t}><path fill="{body_fill}" d="{body}"/><path fill="{leg_fill}" d="{leg}"/></g>'


def svg(viewbox, inner, title):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewbox}" role="img">'
        f"<title>{title}</title>{inner}</svg>\n"
    )


def outline_word(cap_height, x0, baseline, fill):
    """Return (path markup, advance width) for WORD outlined at the given cap height."""
    font = TTFont(FONT)
    gs = font.getGlyphSet()
    cmap = font.getBestCmap()
    cap = font["OS/2"].sCapHeight
    scale = cap_height / cap
    x = x0
    parts = []
    for ch in WORD:
        name = cmap[ord(ch)]
        pen = SVGPathPen(gs, ntos=lambda v: f"{v:.1f}")
        tpen = TransformPen(pen, (scale, 0, 0, -scale, x, baseline))
        gs[name].draw(tpen)
        d = pen.getCommands()
        if d:
            parts.append(d)
        x += gs[name].width * scale
    path = f'<path fill="{fill}" d="{" ".join(parts)}"/>'
    return path, x - x0


def main():
    out = HERE
    # Symbols
    (out / "final-symbol.svg").write_text(
        svg("0 0 256 256", symbol_group(MAIN_BODY, MAIN_LEG, INK, ACCENT), "KitKeeper symbol")
    )
    (out / "final-symbol-small.svg").write_text(
        svg("0 0 256 256", symbol_group(SMALL_BODY, SMALL_LEG, INK, ACCENT), "KitKeeper symbol, small-size cut")
    )
    (out / "final-symbol-reversed.svg").write_text(
        svg("0 0 256 256", symbol_group(MAIN_BODY, MAIN_LEG, WHITE, ACCENT), "KitKeeper symbol, reversed")
    )
    (out / "final-symbol-small-reversed.svg").write_text(
        svg("0 0 256 256", symbol_group(SMALL_BODY, SMALL_LEG, WHITE, ACCENT), "KitKeeper symbol, small cut, reversed")
    )

    # Horizontal lockup: symbol, gap, wordmark vertically centred on the symbol.
    cap_h = 96
    gap = 56
    sym_right = 206
    x0 = sym_right + gap
    baseline = 128 + cap_h / 2
    for suffix, body_fill, word_fill in (("", INK, INK), ("-reversed", WHITE, WHITE)):
        word, adv = outline_word(cap_h, x0, baseline, word_fill)
        width = round(x0 + adv + 53)
        inner = symbol_group(MAIN_BODY, MAIN_LEG, body_fill, ACCENT) + word
        (out / f"final-horizontal{suffix}.svg").write_text(
            svg(f"0 0 {width} 256", inner, "KitKeeper logo, horizontal")
        )

    # Stacked lockup: symbol above, wordmark below, both centred.
    cap_s = 72
    for suffix, body_fill, word_fill in (("", INK, INK), ("-reversed", WHITE, WHITE)):
        probe, adv = outline_word(cap_s, 0, 0, word_fill)
        width = round(adv + 2 * 56)
        baseline_s = 216 + 44 + cap_s
        word, _ = outline_word(cap_s, (width - adv) / 2, baseline_s, word_fill)
        height = round(baseline_s + 0.22 * cap_s / 0.7 + 40)
        sym = symbol_group(MAIN_BODY, MAIN_LEG, body_fill, ACCENT, f"translate({width / 2 - 128:.1f} 0)")
        (out / f"final-stacked{suffix}.svg").write_text(
            svg(f"0 0 {width} {height}", sym + word, "KitKeeper logo, stacked")
        )

    # Wordmark only
    word, adv = outline_word(cap_h, 53, 128 + cap_h / 2, INK)
    (out / "final-wordmark.svg").write_text(
        svg(f"0 0 {round(adv + 106)} 256", word, "KitKeeper wordmark")
    )
    print("ok")


if __name__ == "__main__":
    main()
