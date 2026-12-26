#pragma once

#include "locale.h"

/** Compiled translation, see scripts/translate.py */
typedef struct {
    size_t count;
    const uint32_t* hashes; /**< Hashes of English text, sorted */
    const uint16_t* offsets; /**< Offsets of translated text */
    const char* text;
} LocaleTranslation;

extern const LocaleTranslation locale_translation_el;
