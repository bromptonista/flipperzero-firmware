#!/usr/bin/env python3
"""Appends glyphs drawn in a text sheet to an existing u8g2 font.

Glyph data of the source font is copied byte by byte and its header metrics are kept,
so text that uses only the original glyphs is rendered exactly as before.
See https://github.com/olikraus/u8g2/wiki/u8g2fontformat for the font format.
"""

import os
import re

from flipper.app import App

HEADER_SIZE = 23
C_ESCAPES = {"n": 10, "t": 9, "r": 13, "a": 7, "b": 8, "f": 12, "v": 11}

FONTS = (
    # sheet, source font, extended font
    ("helvB08", "u8g2_font_helvB08_tr", "u8g2_font_helvB08_t_greek"),
    ("haxrcorp4089", "u8g2_font_haxrcorp4089_tr", "u8g2_font_haxrcorp4089_t_greek"),
    ("profont11", "u8g2_font_profont11_mr", "u8g2_font_profont11_m_greek"),
)


class BitWriter:
    def __init__(self):
        self.value = 0
        self.length = 0

    def unsigned(self, value, bits):
        if not 0 <= value < (1 << bits):
            raise ValueError(f"{value} does not fit in {bits} bits")
        self.value |= value << self.length
        self.length += bits

    def signed(self, value, bits):
        self.unsigned(value + (1 << (bits - 1)), bits)

    def to_bytes(self):
        return self.value.to_bytes((self.length + 7) // 8, "little")


class Font:
    def __init__(self, data):
        self.data = data
        self.monospace = data[1] == 2
        self.bits_per_0, self.bits_per_1 = data[2:4]
        self.bits_w, self.bits_h, self.bits_x, self.bits_y, self.bits_dx = data[4:9]
        self.max_width, self.max_height = data[9:11]
        self.y_offset = data[12] - 256 if data[12] > 127 else data[12]
        self.unicode_pos = HEADER_SIZE + int.from_bytes(data[21:23], "big")

        # Up to 255: [encoding][size][glyph], terminated with zero size
        self.glyphs = {}
        pos = HEADER_SIZE
        while data[pos + 1]:
            self.glyphs[data[pos]] = data[pos + 2 : pos + data[pos + 1]]
            pos += data[pos + 1]
        if pos + 2 != self.unicode_pos:
            raise ValueError("Unexpected data before unicode section")
        if data[self.unicode_pos + 4 :] != b"\0\0":
            raise ValueError("Source font already has unicode glyphs")
        self.ascii_end = pos

    def encode(self, top, rows):
        """Pack glyph bitmap, `top` is the row number of the first row above the baseline"""
        width = len(rows[0])
        if any(len(row) != width for row in rows):
            raise ValueError("Rows have different width")
        advance = self.max_width if self.monospace else width + 1

        y = top - len(rows) + 1
        # Fonts may not have enough bits to start a glyph that high, pad it to the baseline
        while y >= 1 << (self.bits_y - 1):
            rows = rows + ["." * width]
            y -= 1

        if top + 1 > self.max_height + self.y_offset or y < self.y_offset:
            raise ValueError("Glyph is outside of the font bounding box")
        if width > self.max_width:
            raise ValueError("Glyph is wider than the font bounding box")

        out = BitWriter()
        out.unsigned(width, self.bits_w)
        out.unsigned(len(rows), self.bits_h)
        out.signed(0, self.bits_x)
        out.signed(y, self.bits_y)
        out.signed(advance, self.bits_dx)

        # Split into (zeros, ones) runs that fit into the bit fields
        max_0, max_1 = (1 << self.bits_per_0) - 1, (1 << self.bits_per_1) - 1
        runs = []
        for zeros, ones in re.findall(r"(\.*)(#*)", "".join(rows)):
            zeros, ones = len(zeros), len(ones)
            if zeros + ones == 0:
                continue
            while zeros > max_0:
                runs.append((max_0, 0))
                zeros -= max_0
            while ones > max_1:
                runs.append((zeros, max_1))
                zeros, ones = 0, ones - max_1
            runs.append((zeros, ones))

        previous = None
        for run in runs:
            if previous is not None:
                out.unsigned(1 if run == previous else 0, 1)
            if run != previous:
                out.unsigned(run[0], self.bits_per_0)
                out.unsigned(run[1], self.bits_per_1)
            previous = run
        out.unsigned(0, 1)
        return out.to_bytes()

    def extend(self, glyphs):
        latin = b""
        unicode = b""
        for encoding, glyph in sorted(glyphs.items()):
            if encoding in self.glyphs:
                raise ValueError(f"U+{encoding:04X} is already in the font")
            if encoding <= 255:
                latin += bytes((encoding, len(glyph) + 2)) + glyph
            else:
                unicode += (
                    encoding.to_bytes(2, "big") + bytes((len(glyph) + 3,)) + glyph
                )

        header = bytearray(self.data[:HEADER_SIZE])
        header[0] = (len(self.glyphs) + len(glyphs)) & 0xFF
        ascii_glyphs = self.data[HEADER_SIZE : self.ascii_end]
        unicode_start = len(ascii_glyphs) + len(latin) + 2
        header[21:23] = unicode_start.to_bytes(2, "big")
        # Lookup table with a single entry: glyphs start right after it
        lookup = b"\x00\x04\xff\xff"
        return (
            bytes(header) + ascii_glyphs + latin + b"\0\0" + lookup + unicode + b"\0\0"
        )


def parse_c_font(source, name):
    match = re.search(
        rf"const uint8_t {name}\[\d*\][^=]*=((?:\s*\"(?:[^\"\\]|\\.)*\")+)", source
    )
    if not match:
        raise ValueError(f"{name} not found")
    data = bytearray()
    for literal in re.findall(r"\"((?:[^\"\\]|\\.)*)\"", match[1]):
        for octal, escape, char in re.findall(r"\\([0-7]{1,3})|\\(.)|(.)", literal):
            if octal:
                data.append(int(octal, 8))
            elif escape:
                data.append(C_ESCAPES.get(escape, ord(escape)))
            else:
                data.append(ord(char))
    return bytes(data) + b"\0"


def parse_sheet(text, font):
    glyphs = {}
    for block in re.split(r"\n\s*\n", text):
        lines = block.strip().splitlines()
        if not lines or not lines[0].startswith("U+"):
            continue
        code, char, *args = lines[0].split()
        encoding = int(code[2:], 16)
        if ord(char) != encoding:
            raise ValueError(f"{code} is not {char}")
        try:
            if args[0] == "=":
                base = ord(args[1])
                glyphs[encoding] = font.glyphs.get(base) or glyphs[base]
            else:
                glyphs[encoding] = font.encode(int(args[0]), lines[1:])
        except ValueError as e:
            raise ValueError(f"{code} {char}: {e}") from e
    return glyphs


def to_c_string(data, width=24):
    lines = []
    for i in range(0, len(data), width):
        lines.append(
            '    "' + "".join(f"\\x{b:02x}" for b in data[i : i + width]) + '"'
        )
    return "\n".join(lines)


class Main(App):
    def init(self):
        self.parser.add_argument("u8g2_dir", help="Path to lib/u8g2")
        self.parser.set_defaults(func=self.process)

    def process(self):
        u8g2_dir = self.args.u8g2_dir
        with open(os.path.join(u8g2_dir, "u8g2_fonts.c"), encoding="latin1") as f:
            source = f.read()

        with open(
            os.path.join(u8g2_dir, "u8g2_fonts_greek.c"),
            "w",
            encoding="utf-8",
            newline="\n",
        ) as out:
            out.write(
                "/* Generated by scripts/u8g2_extend_font.py from lib/u8g2/greek */\n"
            )
            out.write('#include "u8g2.h"\n')
            for sheet, base_name, name in FONTS:
                font = Font(parse_c_font(source, base_name))
                with open(
                    os.path.join(u8g2_dir, "greek", f"{sheet}.txt"), encoding="utf-8"
                ) as f:
                    text = f.read()
                glyphs = parse_sheet(text, font)
                data = font.extend(glyphs)
                license = text.split("\n\n")[0].splitlines()[-1].lstrip("# ")
                self.logger.info(f"{name}: {len(glyphs)} glyphs, {len(data)} bytes")
                out.write(f"\n/*\n  {base_name} with Greek\n  {license}\n*/\n")
                # The last zero is added by the compiler
                out.write(
                    f'const uint8_t {name}[{len(data)}] U8G2_FONT_SECTION("{name}") =\n'
                )
                out.write(to_c_string(data[:-1]) + ";\n")
        return 0


if __name__ == "__main__":
    Main()()
