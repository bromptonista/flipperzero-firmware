/**
 * @file utf8_i.h
 * GUI: internal helpers to walk through UTF-8 text symbol by symbol
 */

#pragma once

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/** Decode one symbol
 *
 * @param      str     zero-terminated UTF-8 text
 * @param[out] symbol  decoded symbol, U+FFFD if it is malformed or does not fit 16 bits
 *
 * @return     symbol size in bytes, at least 1
 */
size_t utf8_decode(const char* str, uint16_t* symbol);

/** Find where the previous symbol starts
 *
 * @param      str     UTF-8 text
 * @param      offset  offset in bytes
 *
 * @return     offset of the symbol that ends right before the given offset, 0 for the first one
 */
size_t utf8_previous(const char* str, size_t offset);

/** Move offset back to the start of the symbol it points into
 *
 * @param      str     UTF-8 text
 * @param      offset  offset in bytes
 *
 * @return     offset of the symbol start
 */
size_t utf8_align(const char* str, size_t offset);

/** Count symbols
 *
 * @param      str   zero-terminated UTF-8 text, may be malformed
 *
 * @return     amount of symbols
 */
size_t utf8_length(const char* str);

#ifdef __cplusplus
}
#endif
