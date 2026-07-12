#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Final
from xml.sax.saxutils import escape

# CairoSVG is optional: only needed when --png is requested.
try:
    import cairosvg  # type: ignore
except ImportError:  # pragma: no cover
    cairosvg = None


LOCALES: Final = {
    "en": {
        "title": "Piano Notes and Frequencies",
        "subtitle": "Equal temperament, A4 = 440 Hz",
        "footer": (
            "Frequencies are in hertz (Hz).",
            "Equal temperament divides each octave into 12 equal semitones.",
            "Each semitone multiplies frequency by 2^(1/12) ≈ 1.05946.",
        ),
        "naturals": {
            "C": "C", "D": "D", "E": "E", "F": "F",
            "G": "G", "A": "A", "B": "B",
        },
        "decimal_separator": ".",
        "black_note_size": 12,
    },
    "es": {
        "title": "Notas y frecuencias del piano",
        "subtitle": "Temperamento igual, La4 = 440 Hz",
        "footer": (
            "Las frecuencias están expresadas en hercios (Hz).",
            "El temperamento igual divide cada octava en 12 semitonos iguales.",
            "Cada semitono multiplica la frecuencia por 2^(1/12) ≈ 1,05946.",
        ),
        "naturals": {
            "C": "Do", "D": "Re", "E": "Mi", "F": "Fa",
            "G": "Sol", "A": "La", "B": "Si",
        },
        "decimal_separator": ",",
        "black_note_size": 9,
    },
}

WHITE_ORDER: Final = ("C", "D", "E", "F", "G", "A", "B")
BLACK_SHARP_FROM_LEFT: Final = {
    "C": "C#", "D": "D#", "F": "F#", "G": "G#", "A": "A#"
}
BLACK_FLAT_EQUIVALENT: Final = {
    "C#": "Db", "D#": "Eb", "F#": "Gb", "G#": "Ab", "A#": "Bb"
}
SEMITONE_FROM_C: Final = {
    "C": 0, "C#": 1, "Db": 1,
    "D": 2, "D#": 3, "Eb": 3,
    "E": 4,
    "F": 5, "F#": 6, "Gb": 6,
    "G": 7, "G#": 8, "Ab": 8,
    "A": 9, "A#": 10, "Bb": 10,
    "B": 11,
}

# Rows always break between B and C, so no black key is split across rows.
# Each tuple gives the final B octave of every non-final row.
ROW_BREAKS: Final = {
    2: (3,),          # A0..B3 | C4..C8
    3: (2, 5),       # A0..B2 | C3..B5 | C6..C8
    4: (1, 3, 5),    # A0..B1 | C2..B3 | C4..B5 | C6..C8
}

# Geometry
WHITE_W = 52
WHITE_H = 220
BLACK_W = 32
BLACK_H = 132
OUTER_PAD_X = 28
OUTER_PAD_Y = 24
ROW_GAP = 42
FRAME_PAD = 10
FRAME_RADIUS = 12
TITLE_AREA_H = 102
FOOTER_AREA_H = 116

# Typography
FONT_FAMILY = "DejaVu Serif, Noto Serif, serif"
TITLE_SIZE = 38
SUBTITLE_SIZE = 18
WHITE_NOTE_SIZE = 18
WHITE_FREQ_SIZE = 13
BLACK_FREQ_SIZE = 10
FOOTER_SIZE = 15

_NOTE_RE = re.compile(r"^([A-G])([#b]?)(-?\d+)$")


def midi_number(note: str, octave: int) -> int:
    return 12 * (octave + 1) + SEMITONE_FROM_C[note]


def frequency(note: str, octave: int) -> float:
    midi = midi_number(note, octave)
    return 440.0 * 2 ** ((midi - 69) / 12)


def parse_note(value: str) -> tuple[str, int]:
    match = _NOTE_RE.fullmatch(value)
    if match is None:
        raise argparse.ArgumentTypeError(
            f"Invalid note {value!r}; use scientific notation such as C6 or F#5."
        )
    natural, accidental, octave_text = match.groups()
    note = natural + accidental
    if note not in SEMITONE_FROM_C:
        raise argparse.ArgumentTypeError(f"Unsupported note {value!r}.")
    return note, int(octave_text)


def format_frequency(
    value: float,
    note: str,
    octave: int,
    language: str,
    integer_from_midi: int | None,
) -> str:
    current_midi = midi_number(note, octave)
    if integer_from_midi is not None and current_midi >= integer_from_midi:
        return f"{value:.0f}"

    text = f"{value:.1f}"
    separator = LOCALES[language]["decimal_separator"]
    if separator != ".":
        text = text.replace(".", separator)
    return text


def localized_natural(note: str, language: str) -> str:
    return LOCALES[language]["naturals"][note]


def localized_note(note: str, octave: int, language: str) -> str:
    if len(note) == 1:
        return f"{localized_natural(note, language)}{octave}"

    natural = note[0]
    accidental = note[1]
    symbol = "#" if accidental == "#" else "b"
    return f"{localized_natural(natural, language)}{symbol}{octave}"


def svg_text(
    x: float,
    y: float,
    text: str,
    size: int,
    *,
    fill: str = "black",
    weight: str = "normal",
    anchor: str = "middle",
    style: str = "",
) -> str:
    return (
        f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" '
        f'font-family="{escape(FONT_FAMILY)}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" {style}>{escape(text)}</text>'
    )


def svg_multiline_text(
    x: float,
    y: float,
    lines: tuple[str, ...] | list[str],
    size: int,
    line_gap: int,
    *,
    fill: str = "black",
    weight: str = "normal",
) -> str:
    parts = [
        f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="middle" '
        f'font-family="{escape(FONT_FAMILY)}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}">'
    ]
    for i, line in enumerate(lines):
        dy = "0" if i == 0 else str(line_gap)
        parts.append(f'<tspan x="{x:.2f}" dy="{dy}">{escape(line)}</tspan>')
    parts.append("</text>")
    return "".join(parts)


def all_white_keys() -> list[tuple[str, int]]:
    return [("A", 0), ("B", 0)] + [
        (note, octave)
        for octave in range(1, 8)
        for note in WHITE_ORDER
    ] + [("C", 8)]


def split_rows(number_of_rows: int) -> list[list[tuple[str, int]]]:
    keys = all_white_keys()
    break_octaves = ROW_BREAKS[number_of_rows]

    rows: list[list[tuple[str, int]]] = []
    start = 0
    for octave in break_octaves:
        end = keys.index(("B", octave)) + 1
        rows.append(keys[start:end])
        start = end
    rows.append(keys[start:])

    assert len(rows) == number_of_rows
    assert sum(len(row) for row in rows) == 52
    assert all(row for row in rows)
    return rows


def black_positions(white_keys: list[tuple[str, int]]) -> list[int]:
    # Because rows break only after B, every black key belongs to the same row
    # as the white key immediately to its left.
    return [
        i
        for i, (note, _octave) in enumerate(white_keys[:-1])
        if note in BLACK_SHARP_FROM_LEFT
    ]


def black_note_for_white_pair(left_note: str, left_octave: int) -> tuple[str, str, int]:
    sharp = BLACK_SHARP_FROM_LEFT[left_note]
    flat = BLACK_FLAT_EQUIVALENT[sharp]
    return sharp, flat, left_octave


def draw_row(
    frame_outer_x: float,
    frame_y: float,
    inner_x: float,
    row_inner_w: float,
    white_keys: list[tuple[str, int]],
    language: str,
    integer_from_midi: int | None,
) -> str:
    frame_h = FRAME_PAD * 2 + WHITE_H
    parts: list[str] = []

    parts.append(
        f'<rect x="{frame_outer_x:.2f}" y="{frame_y:.2f}" '
        f'width="{row_inner_w + 2 * FRAME_PAD:.2f}" height="{frame_h:.2f}" '
        f'rx="{FRAME_RADIUS}" ry="{FRAME_RADIUS}" '
        f'fill="white" stroke="black" stroke-width="1.8"/>'
    )

    key_top = frame_y + FRAME_PAD

    for i, (note, octave) in enumerate(white_keys):
        x = inner_x + i * WHITE_W
        cx = x + WHITE_W / 2

        parts.append(
            f'<rect x="{x:.2f}" y="{key_top:.2f}" '
            f'width="{WHITE_W}" height="{WHITE_H}" '
            f'fill="white" stroke="black" stroke-width="1"/>'
        )
        parts.append(
            svg_text(
                cx,
                key_top + 170,
                localized_note(note, octave, language),
                WHITE_NOTE_SIZE,
            )
        )
        parts.append(
            svg_text(
                cx,
                key_top + 198,
                format_frequency(
                    frequency(note, octave),
                    note,
                    octave,
                    language,
                    integer_from_midi,
                ),
                WHITE_FREQ_SIZE,
            )
        )

    black_x_offset = WHITE_W - BLACK_W / 2
    for after_index in black_positions(white_keys):
        left_note, left_octave = white_keys[after_index]
        sharp, flat, octave = black_note_for_white_pair(left_note, left_octave)
        x = inner_x + after_index * WHITE_W + black_x_offset
        cx = x + BLACK_W / 2

        parts.append(
            f'<rect x="{x:.2f}" y="{key_top:.2f}" '
            f'width="{BLACK_W}" height="{BLACK_H}" '
            f'rx="2" ry="2" fill="#111" stroke="#000" stroke-width="1"/>'
        )
        parts.append(
            svg_multiline_text(
                cx,
                key_top + 34,
                (
                    localized_note(sharp, octave, language),
                    localized_note(flat, octave, language),
                ),
                LOCALES[language]["black_note_size"],
                14,
                fill="white",
                weight="bold",
            )
        )
        parts.append(
            svg_text(
                cx,
                key_top + 92,
                format_frequency(
                    frequency(sharp, octave),
                    sharp,
                    octave,
                    language,
                    integer_from_midi,
                ),
                BLACK_FREQ_SIZE,
                fill="white",
            )
        )

    return "\n".join(parts)


def build_svg(
    language: str,
    number_of_rows: int,
    integer_from: tuple[str, int] | None,
) -> str:
    rows = split_rows(number_of_rows)
    row_widths = [len(row) * WHITE_W for row in rows]
    max_inner_w = max(row_widths)

    frame_h = FRAME_PAD * 2 + WHITE_H
    svg_w = OUTER_PAD_X * 2 + FRAME_PAD * 2 + max_inner_w
    first_row_y = OUTER_PAD_Y + TITLE_AREA_H
    row_ys = [first_row_y + i * (frame_h + ROW_GAP) for i in range(number_of_rows)]
    footer_y = row_ys[-1] + frame_h + 24
    svg_h = footer_y + FOOTER_AREA_H + OUTER_PAD_Y

    integer_from_midi = (
        None if integer_from is None else midi_number(integer_from[0], integer_from[1])
    )

    title = LOCALES[language]["title"]
    subtitle = LOCALES[language]["subtitle"]
    footer_lines = LOCALES[language]["footer"]

    footer_box_w = min(900, svg_w - 2 * OUTER_PAD_X - 80)
    footer_box_x = (svg_w - footer_box_w) / 2
    footer_box_h = 88

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{svg_w}" height="{svg_h}" viewBox="0 0 {svg_w} {svg_h}">',
        '<rect width="100%" height="100%" fill="white"/>',
        svg_text(svg_w / 2, 48, title, TITLE_SIZE, weight="bold"),
        svg_text(svg_w / 2, 78, subtitle, SUBTITLE_SIZE, style='font-style="italic"'),
    ]

    for row, row_inner_w, row_y in zip(rows, row_widths, row_ys):
        frame_outer_x = OUTER_PAD_X + (max_inner_w - row_inner_w) / 2
        inner_x = frame_outer_x + FRAME_PAD
        parts.append(
            draw_row(
                frame_outer_x,
                row_y,
                inner_x,
                row_inner_w,
                row,
                language,
                integer_from_midi,
            )
        )

    parts.extend([
        f'<rect x="{footer_box_x:.2f}" y="{footer_y:.2f}" '
        f'width="{footer_box_w:.2f}" height="{footer_box_h}" '
        f'rx="10" ry="10" fill="white" stroke="black" stroke-width="1.5"/>',
        svg_multiline_text(
            svg_w / 2,
            footer_y + 25,
            footer_lines,
            FOOTER_SIZE,
            22,
        ),
        '</svg>',
    ])

    # Structural sanity checks for the 88-key piano.
    assert sum(len(row) for row in rows) == 52
    assert sum(len(black_positions(row)) for row in rows) == 36

    return "\n".join(parts)


def parse_integer_from(value: str) -> tuple[str, int] | None:
    if value.lower() in {"none", "off", "never"}:
        return None
    return parse_note(value)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Generate an SVG chart of the 88-key piano with localized note names "
            "and frequencies. Two, three, or four rows are supported."
        )
    )
    parser.add_argument(
        "--lang",
        choices=sorted(LOCALES),
        default="en",
        help="Output language.",
    )
    parser.add_argument(
        "--rows",
        type=int,
        choices=sorted(ROW_BREAKS),
        default=2,
        help="Number of keyboard rows. Use 4 for the most phone-friendly layout.",
    )
    parser.add_argument(
        "--integer-from",
        type=parse_integer_from,
        default=parse_note("C6"),
        metavar="NOTE",
        help=(
            "Show whole-number frequencies from this note upward "
            "(default: C6). Use 'none' to keep one decimal everywhere."
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        help=(
            "SVG output path. Defaults to "
            "piano_notes_frequencies_<lang>_<rows>rows.svg"
        ),
    )
    parser.add_argument(
        "--png",
        type=Path,
        help="Optional PNG preview path. Requires CairoSVG.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    svg_output = args.output
    if svg_output is None:
        out_dir = Path("./out/")
        out_dir.mkdir(parents=True, exist_ok=True)
        svg_output = out_dir / f"piano_notes_frequencies_{args.lang}_{args.rows}rows.svg"
    svg = build_svg(args.lang, args.rows, args.integer_from)
    svg_output.write_text(svg, encoding="utf-8")
    print(svg_output)

    if args.png is not None:
        if cairosvg is None:
            raise SystemExit(
                "CairoSVG is not installed. SVG generation works without it; "
                "install CairoSVG only to request a PNG preview."
            )
        cairosvg.svg2png(
            bytestring=svg.encode("utf-8"),
            write_to=str(args.png),
            scale=2,
        )
        print(args.png)


if __name__ == "__main__":
    main()
