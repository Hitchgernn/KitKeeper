# KitKeeper Logo Guidelines (compact)

## 1. The logo
- **Idea**: a K whose lower leg is detached and picked out in amber. The kit is out on loan, and it comes back.
- **Versions**: horizontal (primary), stacked, symbol only, wordmark only.
- **Files**: `svg/` for masters and one-colour versions, PNG exports sit next to them. `web/` holds the favicon and app icon set.

| Need | File |
|---|---|
| Documents, slides, README header | `svg/kitkeeper-horizontal.svg` (white page) or `kitkeeper-horizontal-reversed.svg` (dark page) |
| Square spaces, covers | `svg/kitkeeper-stacked.svg` |
| Avatar, small badge | `svg/kitkeeper-symbol.svg`, or `kitkeeper-symbol-small.svg` below 48 px |
| One colour (fax, stamp, engraving) | `*-black.svg` or `*-white.svg` |
| Browser tab, app icon | `web/favicon.svg`, `web/favicon.ico`, `web/icon-192.png`, `web/icon-512.png` |

## 2. Clear space
Keep a clear zone of 1 x the width of the K stem (40 units on the 256 symbol grid, about 16% of the canvas) on all sides.
The zone scales with the logo. It is never a fixed distance.

## 3. Minimum size
| Version | Screen | Print |
|---|---|---|
| Horizontal | 96 px wide | 25 mm wide |
| Stacked | 64 px wide | 18 mm wide |
| Symbol | 24 px (use `symbol-small` below 48 px) | 6 mm |
| Favicon and app icon | 16 px (tile version in `web/`) | n/a |

## 4. Colour
| Name | HEX | RGB | CMYK (naive conversion) | Use |
|---|---|---|---|---|
| Ink | #1F2622 | 31, 38, 34 | 18 / 0 / 11 / 85 | K body, wordmark, dark backgrounds |
| Amber | #E0731A | 224, 115, 26 | 0 / 49 / 88 / 12 | The detached leg only |
| White | #FFFFFF | 255, 255, 255 | 0 / 0 / 0 / 0 | Reversed mark on Ink |

- No blue anywhere in the palette. Text in documents is Ink or black, never amber.
- Contrast: Ink on white 15.5:1, white on Ink 15.5:1, Amber on Ink 4.9:1, Amber on white 3.2:1. Amber is a graphic accent for large shapes, not text.
- CMYK values are a plain mathematical conversion and Pantone is not matched. Ask the printer for a proof before any print run.
- **Approved pairs**: full colour on white, reversed on Ink, black on white, white on Ink. One-colour versions drop the amber and still read.

## 5. Typography
- Wordmark: Montserrat SemiBold, converted to outlines (SIL Open Font License, free for logo use). Do not retype it, use the SVG.
- Documents: Times New Roman for the design brief and reports (course requirement). The logo itself does not change.

## 6. Don'ts
Do not stretch or squash. Do not recolour outside the palette. Do not make the detached leg the same colour as the K body in the colour version. Do not rotate. Do not add shadows, outlines, gradients or effects. Do not close the gap between the K and its leg. Do not place on a busy photo without a dark or light container.

## 7. Build notes
- Sources: `work/build_kit.py` regenerates all lockups from the symbol geometry. Edit the path constants at the top, then run `python3 work/build_kit.py`.
- Symbol geometry: 256 unit canvas, stem 40 wide, arm and leg on exact 45 degree edges. The small cut has a 48 unit stem and a larger leg gap so it survives 16 px.
- Tests run: 16, 32 and 64 px pixel test for the main and small cuts (the small cut is clearer at 16 px), `svg_audit.py` on the symbols (100/100). The near-miss angle warnings on the lockups come from the K in the Montserrat wordmark and are expected for type.
- Not done: trademark or reverse image search, Pantone matching, PDF/EPS masters.
- Presentation board: `board/kitkeeper-board.html` (open in a browser). Screenshots in `board/slides/`.
