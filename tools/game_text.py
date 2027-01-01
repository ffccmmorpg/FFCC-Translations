#!/usr/bin/env python3
"""The game's messages (dvd/<language>/cft/*.cfd) as text that people can edit, and back.

A message is written with | for a new line and {XX ..} for a control code: the code in hex, then its values.
"""
import re, struct, unicodedata

# Bytes that follow a control code: two for a value, four for a large one (CMes::addString in the game).
ARGS = {0xA3: 2, 0xA7: 4, 0xA8: 4, 0xA9: 4, 0xB9: 4, 0xBD: 4, 0xD7: 4, 0xD9: 4, 0xDB: 4, 0xDD: 6, 0xDF: 6, 0xBE: 4, 0xBF: 4,
        0xCA: 4, 0xD8: 4, 0xDA: 4, 0xDC: 4, 0xDE: 6, 0xE0: 6, 0xCB: 4, 0xCC: 4, 0xCD: 4, 0xCE: 2, 0xD0: 2, 0xAA: 6, 0xAB: 2,
        0xC6: 2, 0xC7: 2, 0xC5: 2, 0xD1: 8, 0xC2: 8, 0xD3: 2, 0xD4: 2, 0xD5: 4, 0xBA: 4, 0xD6: 2, 0xE1: 2, 0xE2: 2, 0xE5: 2,
        0xC0: 2, 0xC1: 2, 0xBB: 2, 0xBC: 2}
LINE = 0xA0
PAGES = (0xA1, 0xA2, 0xC4, 0xC8, 0xC9)      # codes after which the window waits or is cleared


def chunks(data):
    """(tag, header's second number, where the contents begin, length) for each part of the file."""
    at = 16
    while at + 16 <= len(data):
        tag, size, count = data[at:at + 4], *struct.unpack(">II", data[at + 4:at + 12])
        if not tag.strip(b"\0"): break
        yield tag, count, at + 16, size
        at += 16 + (size + 15 & ~15)


def texts(data):
    """[(part, number, raw)]: the names and help lines (TABL, parts 0, 1, ..) and the messages (MES, part "m")."""
    out, table = [], 0
    for tag, count, at, size in chunks(data):
        if tag not in (b"TABL", b"MES ") or not size: continue
        part = "m" if tag == b"MES " else str(table); table += tag == b"TABL"
        out += [(part, n, raw) for n, raw in enumerate(data[at:at + size].split(b"\0")[:count])]
    return out


def to_text(raw):
    out, at = [], 0
    while at < len(raw):
        c = raw[at]; at += 1
        if c != 0xFF:
            letter = bytes([c]).decode("cp1252", "ignore")
            out.append(letter if letter and letter not in "|{}" else f"{{x{c:02X}}}"); continue        # {x..}: a stray byte as it is
        code = raw[at]; at += 1
        if code == LINE: out.append("|"); continue
        n = ARGS.get(code, 0); arg = raw[at:at + n]; at += n
        out.append("{" + f"{code:02X}" + (" " + "".join(f"{b & 15:X}" for b in arg) if n else "") + "}")
    return "".join(out)


def to_raw(text):
    if text == "{}": return b""                  # meant to be empty
    out = bytearray()
    for part in re.split(r"(\{[^}]*\}|\|)", text):
        if part == "|": out += bytes([0xFF, LINE])
        elif part.startswith("{x"): out.append(int(part[2:-1], 16))
        elif part.startswith("{"):
            code, _, values = part[1:-1].partition(" ")
            if len(values) != ARGS.get(int(code, 16), 0): raise ValueError(f"wrong number of values: {part}")
            out += bytes([0xFF, int(code, 16)]) + bytes(0x20 | int(v, 16) for v in values)
        else: out += part.encode("cp1252", "replace")          # letters beyond these get a place of their own in the game
    return bytes(out)


def rebuilt(data, new):
    """The file with the texts of `new` ({(part, number): raw bytes}) in place of its own."""
    out = bytearray(data[:16]); table = 0; end = 16
    for tag, count, at, size in chunks(data):
        end = at + (size + 15 & ~15); body = data[at:at + size]
        if tag in (b"TABL", b"MES ") and size:
            part = "m" if tag == b"MES " else str(table); table += tag == b"TABL"
            parts = body.split(b"\0")
            for n in range(count): parts[n] = new.get((part, n), parts[n])
            body = b"\0".join(parts)
        out += tag + struct.pack(">I", len(body)) + data[at - 8:at] + body + bytes(-len(body) % 16)
    struct.pack_into(">I", out, 4, struct.unpack(">I", data[4:8])[0] + len(out) - end)
    return bytes(out) + data[end:]


class Font:
    """Widths of the letters, to check that a line fits."""
    def __init__(self, data):
        at = data.find(b"DATA"); body = data[at + 16:]; p = 0; self.width = {}
        for code in range(256):
            n = struct.unpack(">H", body[p:p + 2])[0]; p += 2
            for _ in range(n):
                if body[p + 2] == 0: self.width[code] = body[p + 4]
                p += 8

    def line(self, text):
        plain = lambda c: unicodedata.normalize("NFD", c)[0]         # a letter the disc lacks is about as wide as without its mark
        return sum(self.width.get(ord(c), self.width.get(ord(plain(c)), 11)) for c in re.sub(r"\{[^}]*\}", "", text))
