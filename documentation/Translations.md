# Translations {#translations}

The interface of Flipper Zero is written in English. Other languages are optional: the user selects one in **Settings → System → Language**, and any text without a translation is shown in English.

## How it works

- Text that the user sees is wrapped in `locale_tr()` in the place where it is shown:

  ```c
  submenu_add_item(submenu, locale_tr("Read"), SubmenuIndexRead, callback, context);
  ```

- Translations are kept in `assets/locale/<language>.po`. This is the [gettext PO format](https://www.gnu.org/software/gettext/manual/html_node/PO-Files.html), so any PO editor can be used.
- During the build, `scripts/translate.py` turns them into constant tables in the firmware. `locale_tr()` calculates a hash of the English text, finds it in the table and returns a pointer to the translation, or the same pointer if there is none. Nothing is allocated in RAM.
- External applications use the same function and the same table through the firmware API, so translations of applications from this repository take no RAM in the application. Third-party applications can call `locale_tr()` too, they get translations of the text that is already in the table.

## Marking text

- Wrap text only where it is shown. Do not translate names of applications passed to the loader, keys in files, log messages, CLI output, or text sent to a computer or a phone.
- Text in constant tables stays in English. Wrap the place where it is shown: `locale_tr(speaker_text[index])`.
- `printf`-like formats can be translated: `furi_string_printf(str, locale_tr("Sector: %d"), sector)`. A translation must have the same format specifiers in the same order, this is checked during the build.
- Letters outside of ASCII take more than one byte. Use `FuriString`, or leave enough space in fixed-size buffers.
- If the same English text needs different translations in different places, use `locale_tr_ctx("button", "Save")`. The first argument is `msgctxt` in the PO file.

## Updating translations

Run these commands with the Python from the toolchain (`./fbt env` shows how to enable it):

- `scripts/translate.py update` adds new text to all PO files and updates references to the source code.
- `scripts/translate.py check` finds text that is missing or not used anymore, wrong format specifiers, and characters that fonts do not have.

The screen is 128x64 pixels, so always check how a translation looks on the device.

## Adding a language

1. Make sure that `FontPrimary`, `FontSecondary` and `FontKeyboard` have all letters of the language. `scripts/u8g2_extend_font.py` adds glyphs to the existing fonts.
2. Create `assets/locale/<language>.po` with a header copied from another language and run `scripts/translate.py update`.
3. Add the language to the end of `LocaleLanguage` in `applications/services/locale/locale.h` and to the table in `applications/services/locale/locale.c`.
