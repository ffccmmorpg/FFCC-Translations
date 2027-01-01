#!/usr/bin/env python3
"""Translations for Crystal Chronicles Online. Needs Python 3.9 or newer and nothing else.

  translate.py sheet <language> <game folder>    makes work/<language>.csv: every text with the English beside it, from your own disc
  translate.py take <language>                   puts what you wrote in work/<language>.csv into the language's folder
  translate.py check [<language>] [<game folder>]   looks for mistakes; with the game folder also codes, and lines that are too wide
  translate.py publish <language> [--done 80%]   gives the language a new version number and updates languages.txt

The game folder is the one with "files" and "sys" in it: the folder "game" next to the installed game (European version).
The work folder holds the game's own English. It stays on your PC and must never be uploaded.
"""
import argparse, csv, hashlib, re, struct, sys, zlib
from collections import Counter
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_text

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = {"en": "uk", "de": "gr", "fr": "fr", "es": "sp", "it": "it"}
FILES = ("game.csv", "menus.csv", "font.ttf")
FORMAT = 1
FREE = {"C0", "C1", "BB", "BC", "E1", "E2", "E3", "E4", "E5", "E6", "E7"}          # either/or: a translation may need more or fewer
OPEN = FREE - {"E6", "E7"}


def rows(path):
    with open(path, encoding="utf-8-sig", newline="") as f: return list(csv.reader(f))[1:]


def write(path, head, lines):
    path.parent.mkdir(exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(head); w.writerows(lines)


def crc(raw): return f"{zlib.crc32(raw):08X}"


def listed():
    """{code: [code, name, stands in for, format, version, done, sum]} of languages.txt, in its order."""
    out = {}
    for line in (ROOT / "languages.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            f = [p.strip() for p in line.split("|")]; out[f[0]] = f
    return out


class Disc:
    def __init__(self, folder):
        self.dvd = Path(folder) / "files/dvd"; self.dol = Path(folder, "sys/main.dol").read_bytes()
        if not (self.dvd / "uk/cft").is_dir(): sys.exit("This is not the folder of an unpacked European disc (with files and sys in it).")
        self.segments = list(zip(*(struct.unpack_from(">18I", self.dol, at) for at in (0, 72, 144))))

    def texts(self, language):
        """{key: raw text}, in the order of the files."""
        return {f"{f.stem}:{part}.{n}": raw for f in sorted((self.dvd / FOLDERS[language] / "cft").glob("*.cfd")) for part, n, raw in game_text.texts(f.read_bytes())}

    def at(self, address): return next(o + address - a for o, a, n in self.segments if a <= address < a + n)

    def program(self, key):
        at = self.at(struct.unpack_from(">I", self.dol, self.at(int(key.split(":")[1], 16)))[0])
        return self.dol[at:self.dol.index(b"\0", at)]


def shown(key, raw): return raw.decode("cp1252", "replace") if key.startswith("program:") else game_text.to_text(raw)


def sheet(language, game):
    disc = Disc(game); mine = ROOT / language; stand = listed().get(language, [0, 0, "es"])[2]
    have = {r[0]: r for r in rows(mine / "game.csv")} if (mine / "game.csv").exists() else {}
    other = disc.texts(stand); out = []
    for key, raw in disc.texts("en").items():
        if raw or other.get(key) or key in have: out.append((key, crc(raw), shown(key, raw), shown(key, other.get(key, b"")), have.get(key, ["", "", ""])[2]))
    # texts inside the program: their places are known from the languages that are there already
    places = sorted({r[0] for l, f in listed().items() if f[2] == stand for r in rows(ROOT / l / "game.csv") if r[0].startswith("program:")} | {k for k in have if k.startswith("program:")})
    for key in places:
        raw = disc.program(key); out.append((key, crc(raw), "", shown(key, raw), have.get(key, ["", "", ""])[2]))
    write(ROOT / "work" / f"{language}.csv", ("key", "source", "english", stand, "text"), out)
    if not (mine / "menus.csv").exists():
        english = sorted({r[0] for l in listed() for r in rows(ROOT / l / "menus.csv")})
        write(mine / "menus.csv", ("english", "text"), [(e, "") for e in english])
    print(f"work/{language}.csv: {len(out)} texts, {sum(1 for r in out if r[4])} of them translated. Write in the last column; our own menus are in {language}/menus.csv.")


def take(language):
    own = [(r[0], r[1], r[4]) for r in rows(ROOT / "work" / f"{language}.csv") if len(r) > 4 and r[4]]
    write(ROOT / language / "game.csv", ("key", "source", "text"), own)
    print(f"{language}/game.csv: {len(own)} texts"); check(language, None)


def codes(text): return Counter(c for c in re.findall(r"\{[^}]+\}", text) if c[1:3] not in FREE)


def longest(font, text):
    """Width of the widest line and number of lines, with every either/or taken the longer way."""
    text = re.sub(r"\{(?:E[1-5]|C[01]|B[BC])[^}]*\}(.*?)(?:\{E6\}(.*?))?\{E7\}", lambda m: max(m[1], m[2] or "", key=len), text)
    pages = [p for p in re.split(r"\{(?:C4|A1|A2|C8|C9)\}", text) if p]
    return max([font.line(l) for p in pages for l in p.split("|")] or [0]), max([p.count("|") + 1 for p in pages] or [1])


def check(language, game):
    wrong, wide, seen = [], [], set()
    disc = Disc(game) if game else None
    if disc:
        each = {l: disc.texts(l) for l in FOLDERS}; stand = listed().get(language, [0, 0, "es"])[2]
        font = game_text.Font((disc.dvd / "uk/menu/gc22.fnt").read_bytes())
    for r in rows(ROOT / language / "game.csv"):
        if len(r) != 3: wrong.append(f"{r[0]}: needs three columns"); continue
        key, source, text = r
        if key in seen: wrong.append(f"{key}: twice")
        seen.add(key)
        if not re.fullmatch(r"\w+:(m|\d)\.\d+|program:[0-9a-f]{8}", key): wrong.append(f"{key}: not a key"); continue
        if key.startswith("program:"):
            if disc and crc(disc.program(key)) != source: wrong.append(f"{key}: made from another text")
            continue
        try: game_text.to_raw(text)
        except (ValueError, IndexError) as e: wrong.append(f"{key}: a wrong code ({e})"); continue
        found = re.findall(r"\{([0-9A-F]{2})", text)
        if sum(c in OPEN for c in found) < found.count("E7"): wrong.append(f"{key}: {{E7}} without an either/or before it")
        if not disc: continue
        raw = each["en"].get(key)
        if raw is None: wrong.append(f"{key}: there is no such text"); continue
        if crc(raw) != source: wrong.append(f"{key}: made from another English text"); continue
        original = game_text.to_text(raw)
        if original.count("{E7}") == sum(c in OPEN for c in re.findall(r"\{([0-9A-F]{2})", original)) and sum(c in OPEN for c in found) != found.count("E7"):
            wrong.append(f"{key}: an either/or is not closed with {{E7}}")
        if codes(text) != codes(original) and codes(text) != codes(game_text.to_text(each[stand].get(key, b""))):
            wrong.append(f"{key}: codes differ: missing {list((codes(original) - codes(text)))}, extra {list((codes(text) - codes(original)))}")
        if ":m." in key:
            w, h = longest(font, text); most = [longest(font, game_text.to_text(each[l].get(key, b""))) for l in FOLDERS]
            if w > max(m[0] for m in most) + 4 and w > 64: wide.append(f"{key}: a line is {w} wide, on the disc at most {max(m[0] for m in most)}")
            if h > max(m[1] for m in most): wide.append(f"{key}: {h} lines, on the disc at most {max(m[1] for m in most)}")
    for r in rows(ROOT / language / "menus.csv"):
        if len(r) != 2: wrong.append(f"menus, {r[0]}: needs two columns")
        elif r[1].count("{}") > r[0].count("{}"): wrong.append(f"menus, {r[0]}: more {{}} than in English")
    print(f"{language}: {len(seen)} texts, {len(wrong)} wrong, {len(wide)} perhaps too long")
    for line in wrong[:60] + wide[:60]: print("  " + line)
    return not wrong


def contents(language):
    """What pack.txt must say: the checksum, size and name of each file the game fetches."""
    out = ""
    for name in FILES:
        f = ROOT / language / name
        if f.exists(): data = f.read_bytes(); out += f"{hashlib.sha256(data).hexdigest()} {len(data)} {name}\n"
    return out


def publish(language, done):
    if not check(language, None): sys.exit("Not published: please mend these first.")
    pack = contents(language); (ROOT / language / "pack.txt").write_bytes(pack.encode())
    summed = hashlib.sha256(pack.encode()).hexdigest(); text = (ROOT / "languages.txt").read_text(encoding="utf-8"); lines = text.splitlines()
    for i, line in enumerate(lines):
        f = [p.strip() for p in line.split("|")]
        if f[0] != language: continue
        if f[6] == summed and not done: print("Nothing has changed."); return
        if f[6] != summed: f[4] = str(int(f[4]) + 1)
        f[3], f[5], f[6] = str(FORMAT), done or f[5], summed
        lines[i] = " | ".join(f); print(lines[i]); break
    else: sys.exit(f"Please add a line for {language} to languages.txt first, with version 0 and any checksum.")
    (ROOT / "languages.txt").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))


def fresh():
    """languages.txt and every pack.txt agree with the files."""
    good = True
    for code, f in listed().items():
        if len(f) != 7 or f[2] not in FOLDERS: print(f"{code}: its line in languages.txt is not understood"); good = False; continue
        pack = contents(code).encode(); there = ROOT / code / "pack.txt"
        if not there.exists() or there.read_bytes() != pack or hashlib.sha256(pack).hexdigest() != f[6]:
            print(f"{code}: changed without a new version: run  translate.py publish {code}"); good = False
    return good


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=("sheet", "take", "check", "publish")); p.add_argument("language", nargs="?"); p.add_argument("game", nargs="?"); p.add_argument("--done")
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.what == "check":
        every = [a.language] if a.language else list(listed())
        good = all([check(l, a.game) for l in every]); sys.exit(0 if (fresh() if not a.language else True) and good else 1)
    if not a.language or (a.what == "sheet" and not a.game): p.error("something is missing, see --help")
    if a.what == "sheet": sheet(a.language, a.game)
    elif a.what == "take": take(a.language)
    else: publish(a.language, a.done)
