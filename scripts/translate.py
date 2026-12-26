#!/usr/bin/env python3
"""Compiles and checks interface translations.

Translations are gettext .po files in assets/locale, English text in the code is the key.
See documentation/Translations.md
"""

import ast
import os
import re
import sys

from flipper.app import App

PO_DIR = "assets/locale"
SOURCE_DIR = "applications"
# Interface of these applications is not translated
SKIPPED_DIRS = {"debug", "examples", "external"}
# Text used by these sources is also available in the updater, which runs from RAM
UPDATER_SOURCES = "applications/system/updater/"
FONTS_SOURCES = ("lib/u8g2/greek",)

# fmt: off
C_TOKENS = re.compile(
    r"""
    (?P<comment>/\*.*?\*/|//[^\n]*)
    |(?P<include>^[ \t]*\#[ \t]*include[^\n]*)
    |(?P<string>"(?:[^"\\\n]|\\.)*")
    |(?P<char>'(?:[^'\\\n]|\\.)+')
    |(?P<name>[A-Za-z_]\w*)
    |(?P<space>[\s\\]+)
    |(?P<other>.)
    """,
    re.VERBOSE | re.DOTALL | re.MULTILINE,
)
# fmt: on
PRINTF_MACROS = {"PRIu32": "lu", "PRId32": "ld", "PRIi32": "li", "PRIX32": "lX"}
PRINTF_MACROS.update({"PRIx32": "lx", "PRIu8": "u", "PRIu16": "u", "PRIu64": "llu"})
PRINTF_SPEC = re.compile(
    r"%[-+ #0]*(?:\*|\d+)?(?:\.(?:\*|\d+))?(?:hh|h|ll|l|z|j|t)?[a-zA-Z%]"
)
CONTEXT_SEPARATOR = "\x04"
SIMPLE_ESCAPES = {
    "n": 10,
    "r": 13,
    "t": 9,
    "e": 27,
    "a": 7,
    "b": 8,
    "f": 12,
    "v": 11,
    "0": 0,
}


def unescape(literal: str) -> str:
    data = bytearray()
    pattern = r"\\x([0-9a-fA-F]+)|\\([0-7]{2,3})|\\(.)|([^\\]+)"
    for hexadecimal, octal, simple, plain in re.findall(pattern, literal, re.DOTALL):
        if hexadecimal:
            data.append(int(hexadecimal, 16) & 0xFF)
        elif octal:
            data.append(int(octal, 8) & 0xFF)
        elif simple:
            data += (
                bytes([SIMPLE_ESCAPES[simple]])
                if simple in SIMPLE_ESCAPES
                else simple.encode()
            )
        else:
            data += plain.encode()
    return data.decode("utf-8", "replace")


def escape(text: str) -> str:
    text = text.replace("\\", "\\\\").replace('"', '\\"')
    return text.replace("\n", "\\n").replace("\t", "\\t").replace("\x1b", "\\033")


def c_strings(path: str):
    """Translatable text of a C file: all string literals and if they are marked for translation

    Adjacent literals are joined like the compiler does. locale_tr_ctx() gives one string.
    """
    with open(path, encoding="utf-8") as file:
        source = file.read()
    text, context, before = None, None, ["", ""]
    for token in C_TOKENS.finditer(source):
        kind, value = token.lastgroup, token.group()
        if kind == "string":
            text = (text or "") + unescape(value[1:-1])
        elif kind == "name" and value in PRINTF_MACROS:
            text = (text or "") + PRINTF_MACROS[value]
        elif kind not in ("space", "comment"):
            if text is not None:
                if before == ["locale_tr_ctx", "("]:
                    context = text
                elif context is not None:
                    yield context + CONTEXT_SEPARATOR + text, True
                    context = None
                else:
                    yield text, before == ["locale_tr", "("]
                text = None
            before = [before[1], value]


def translation_hash(text: str) -> int:
    """32 bit FNV-1a, must match locale_tr()"""
    value = 0x811C9DC5
    for byte in text.encode():
        value = ((value ^ byte) * 0x01000193) & 0xFFFFFFFF
    return value


class Entry:
    def __init__(self):
        self.comments = []
        self.references = []
        self.fuzzy = False
        self.msgctxt = None
        self.msgid = ""
        self.msgstr = ""

    @property
    def key(self):
        """Text that identifies translation in the firmware"""
        if self.msgctxt is None:
            return self.msgid
        return self.msgctxt + CONTEXT_SEPARATOR + self.msgid

    @property
    def same_placeholders(self):
        """Wrong placeholder in a translation is a wrong argument type for printf"""
        return PRINTF_SPEC.findall(self.msgid) == PRINTF_SPEC.findall(self.msgstr)

    @classmethod
    def from_key(cls, key: str):
        entry = cls()
        if CONTEXT_SEPARATOR in key:
            entry.msgctxt, entry.msgid = key.split(CONTEXT_SEPARATOR)
        else:
            entry.msgid = key
        return entry


class Translation:
    def __init__(self, path: str):
        self.path = path
        self.language = os.path.splitext(os.path.basename(path))[0]
        self.header = None
        self.entries = []
        entry, field = Entry(), None
        with open(path, encoding="utf-8") as file:
            lines = file.read().splitlines()
        for number, line in enumerate(lines + [""], 1):
            if line.startswith("#~"):
                continue
            if line.startswith("#:"):
                entry.references += line[2:].split()
            elif line.startswith("#,"):
                entry.fuzzy = "fuzzy" in line
            elif line.startswith("#"):
                entry.comments.append(line)
            elif match := re.fullmatch(r'(msgctxt|msgid|msgstr)?\s*"(.*)"\s*', line):
                field = match[1] or field
                setattr(
                    entry, field, (getattr(entry, field) or "") + unescape(match[2])
                )
            elif not line.strip():
                if field:
                    self._add(entry)
                entry, field = Entry(), None
            else:
                raise ValueError(f"{path}:{number}: unsupported syntax: {line}")

    def _add(self, entry: Entry):
        if self.header is None and not entry.msgid:
            self.header = entry
        else:
            self.entries.append(entry)

    def translated(self):
        return [entry for entry in self.entries if entry.msgstr and not entry.fuzzy]

    def save(self):
        with open(self.path, "w", encoding="utf-8", newline="\n") as file:
            blocks = []
            for entry in [self.header] + self.entries:
                block = list(entry.comments)
                block += [f"#: {reference}" for reference in entry.references]
                if entry.fuzzy:
                    block.append("#, fuzzy")
                if entry.msgctxt is not None:
                    block.append(f'msgctxt "{escape(entry.msgctxt)}"')
                for field in ("msgid", "msgstr"):
                    lines = getattr(entry, field).splitlines(keepends=True) or [""]
                    if len(lines) > 1:
                        lines.insert(0, "")
                    block.append(f'{field} "{escape(lines[0])}"')
                    block += [f'"{escape(line)}"' for line in lines[1:]]
                blocks.append("\n".join(block) + "\n")
            file.write("\n".join(blocks))


class Main(App):
    def init(self):
        subparsers = self.parser.add_subparsers(help="sub-command help")

        parser_compile = subparsers.add_parser("compile", help="Compile .po files to C")
        parser_compile.add_argument("input_directory")
        parser_compile.add_argument("output_file")
        parser_compile.set_defaults(func=self.compile)

        parser_check = subparsers.add_parser("check", help="Check translations")
        parser_check.set_defaults(func=self.check)

        parser_update = subparsers.add_parser(
            "update", help="Update source references in .po files"
        )
        parser_update.set_defaults(func=self.update)

    @staticmethod
    def _load(directory: str):
        names = sorted(name for name in os.listdir(directory) if name.endswith(".po"))
        return [Translation(os.path.join(directory, name)) for name in names]

    @staticmethod
    def _write_table(out, language: str, entries: list):
        by_hash = {translation_hash(entry.key): entry for entry in entries}
        if len(by_hash) != len(entries):
            raise ValueError(f"{language}: duplicate text or hash collision")
        hashes, offsets, strings, size = [], [], [], 0
        known = {}
        for value, entry in sorted(by_hash.items()):
            if entry.msgstr not in known:
                known[entry.msgstr] = size
                strings.append(entry.msgstr)
                size += len(entry.msgstr.encode()) + 1
            hashes.append(value)
            offsets.append(known[entry.msgstr])
        if size > 0x10000:
            raise ValueError(f"{language}: text does not fit 16 bit offsets")

        out.write(f"static const uint32_t locale_{language}_hashes[] = {{\n")
        out.writelines(f"    0x{value:08X},\n" for value in hashes)
        out.write(f"}};\nstatic const uint16_t locale_{language}_offsets[] = {{\n")
        out.writelines(f"    {offset},\n" for offset in offsets)
        out.write(f"}};\nstatic const char locale_{language}_text[] =\n")
        out.writelines(f'    "{escape(text)}\\0"\n' for text in strings)
        out.write("    ;\n")

    def compile(self):
        with open(self.args.output_file, "w", encoding="utf-8", newline="\n") as out:
            out.write("#include <locale/locale_i.h>\n")
            for translation in self._load(self.args.input_directory):
                entries = translation.translated()
                for entry in entries:
                    if not entry.same_placeholders:
                        raise ValueError(
                            f"{translation.path}: {entry.key!r} has different placeholders"
                        )
                updater = [
                    entry
                    for entry in entries
                    if any(ref.startswith(UPDATER_SOURCES) for ref in entry.references)
                ]
                name = translation.language
                out.write("\n#ifdef FURI_RAM_EXEC\n")
                self._write_table(out, name, updater)
                out.write("#else\n")
                self._write_table(out, name, entries)
                out.write("#endif\n\n")
                out.write(f"const LocaleTranslation locale_translation_{name} = {{\n")
                out.write(f"    .count = COUNT_OF(locale_{name}_hashes),\n")
                for field in ("hashes", "offsets", "text"):
                    out.write(f"    .{field} = locale_{name}_{field},\n")
                out.write("};\n")
        return 0

    @staticmethod
    def _source_strings():
        """Text -> files that contain it, text marked for translation"""
        strings, marked = {}, set()
        for root, directories, names in os.walk(SOURCE_DIR):
            directories[:] = sorted(set(directories) - SKIPPED_DIRS)
            for name in sorted(names):
                path = os.path.join(root, name).replace(os.sep, "/")
                if name.endswith((".c", ".h", ".cpp")):
                    for text, is_marked in c_strings(path):
                        strings.setdefault(text, set()).add(path)
                        if is_marked:
                            marked.add(text)
                elif name == "application.fam":
                    with open(path, encoding="utf-8") as file:
                        tree = ast.parse(file.read())
                    for node in ast.walk(tree):
                        if isinstance(node, ast.keyword) and node.arg == "name":
                            strings.setdefault(node.value.value, set()).add(path)
        return strings, marked

    @staticmethod
    def _font_symbols():
        symbols = {chr(code) for code in range(0x20, 0x7F)} | {"\n", "\x1b"}
        for directory in FONTS_SOURCES:
            sheets = []
            for name in os.listdir(directory):
                with open(os.path.join(directory, name), encoding="utf-8") as file:
                    codes = re.findall(r"^U\+([0-9A-F]{4})", file.read(), re.MULTILINE)
                sheets.append({chr(int(code, 16)) for code in codes})
            symbols |= set.intersection(*sheets)
        return symbols

    def check(self):
        errors = 0
        sources, marked = self._source_strings()
        symbols = self._font_symbols()
        for translation in self._load(PO_DIR):
            hashes = {}
            for entry in translation.entries:
                problems = []
                if entry.key not in sources:
                    problems.append("is not used in the code")
                elif sorted(sources[entry.key]) != entry.references:
                    problems.append("has outdated references, run translate.py update")
                if entry.msgstr:
                    if not entry.same_placeholders:
                        problems.append("has different placeholders in translation")
                    if unknown := set(entry.msgstr) - symbols:
                        problems.append(f"needs symbols that fonts lack: {unknown}")
                value = translation_hash(entry.key)
                if value in hashes:
                    problems.append(f"has the same hash as {hashes[value]!r}")
                hashes[value] = entry.key
                for problem in problems:
                    self.logger.error(f"{translation.path}: {entry.key!r} {problem}")
                errors += len(problems)
            for text in sorted(marked - {entry.key for entry in translation.entries}):
                self.logger.error(
                    f"{translation.path}: {text!r} is missing, run translate.py update"
                )
                errors += 1
            total, done = len(translation.entries), len(translation.translated())
            self.logger.info(f"{translation.path}: {done} of {total} translated")
        return 1 if errors else 0

    def update(self):
        """Adds new text and updates references, keeps existing translations"""
        sources, marked = self._source_strings()
        translations = self._load(PO_DIR)
        # Text from tables is not marked in the code, take it from other languages
        known = marked | {e.key for t in translations for e in t.entries}
        for translation in translations:
            for key in known - {entry.key for entry in translation.entries}:
                translation.entries.append(Entry.from_key(key))
            for entry in translation.entries:
                entry.references = sorted(sources.get(entry.key, ()))
            translation.entries.sort(
                key=lambda entry: (entry.references[:1], entry.key)
            )
            translation.save()
        return 0


if __name__ == "__main__":
    sys.exit(Main()())
