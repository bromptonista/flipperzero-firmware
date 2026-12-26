#include "utf8_i.h"

#include <furi.h>

#define UTF8_REPLACEMENT_SYMBOL (0xFFFD)

size_t utf8_decode(const char* str, uint16_t* symbol) {
    FuriStringUTF8State state = FuriStringUTF8StateStarting;
    FuriStringUnicodeValue value = 0;
    size_t size = 0;

    do {
        furi_string_utf8_decode(str[size], &state, &value);
        if(state == FuriStringUTF8StateError) {
            *symbol = UTF8_REPLACEMENT_SYMBOL;
            // Do not swallow the byte that broke the sequence: it can be the end of the text
            return MAX(size, 1u);
        }
        size++;
    } while(state != FuriStringUTF8StateStarting);

    *symbol = (value <= UINT16_MAX) ? value : UTF8_REPLACEMENT_SYMBOL;
    return size;
}

size_t utf8_align(const char* str, size_t offset) {
    while(offset > 0 && ((uint8_t)str[offset] & 0xC0) == 0x80) {
        offset--;
    }
    return offset;
}

size_t utf8_previous(const char* str, size_t offset) {
    return (offset > 0) ? utf8_align(str, offset - 1) : 0;
}

size_t utf8_length(const char* str) {
    size_t length = 0;
    uint16_t symbol;
    while(*str) {
        str += utf8_decode(str, &symbol);
        length++;
    }
    return length;
}
