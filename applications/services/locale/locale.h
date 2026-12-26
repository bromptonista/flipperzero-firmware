#pragma once

#include <stdbool.h>
#include <furi.h>
#include <furi_hal.h>

#ifdef __cplusplus
extern "C" {
#endif

/** Interface languages. The value is saved in settings, do not reorder. */
typedef enum {
    LocaleLanguageEnglish = 0, /**< English, no translation */
    LocaleLanguageGreek = 1, /**< Greek */
    LocaleLanguageCount, /**< Amount of languages, not a language */
} LocaleLanguage;

typedef enum {
    LocaleMeasurementUnitsMetric = 0, /**< Metric measurement units */
    LocaleMeasurementUnitsImperial = 1, /**< Imperial measurement units */
} LocaleMeasurementUnits;

typedef enum {
    LocaleTimeFormat24h = 0, /**< 24-hour format */
    LocaleTimeFormat12h = 1, /**< 12-hour format */
} LocaleTimeFormat;

typedef enum {
    LocaleDateFormatDMY = 0, /**< Day/Month/Year */
    LocaleDateFormatMDY = 1, /**< Month/Day/Year */
    LocaleDateFormatYMD = 2, /**< Year/Month/Day */
} LocaleDateFormat;

/** Get interface language
 *
 * @return     The interface language.
 */
LocaleLanguage locale_get_language(void);

/** Set interface language
 *
 * @param[in]  language  The interface language
 */
void locale_set_language(LocaleLanguage language);

/** Get language name, written in the language itself
 *
 * @param[in]  language  The language
 *
 * @return     The language name.
 */
const char* locale_get_language_name(LocaleLanguage language);

/** Translate text to the interface language
 *
 * Use it for fixed labels only. File names, data and identifiers must be shown as they are.
 *
 * @param[in]  text  English text, may contain printf placeholders
 *
 * @return     Translated text with static lifetime, or the same pointer if there is no translation.
 */
const char* locale_tr(const char* text) __attribute__((format_arg(1)));

/** Translate text that needs different translations in different places
 *
 * Same as msgctxt of gettext.
 *
 * @param      context  string literal, short description of the place
 * @param      text     string literal, English text
 *
 * @return     Translated text, or English text if there is no translation.
 */
#define locale_tr_ctx(context, text) locale_tr_context(context "\004" text)

/** Implementation of locale_tr_ctx(), do not use directly */
const char* locale_tr_context(const char* context_and_text);

/** Get Locale measurement units
 *
 * @return     The locale measurement units.
 */
LocaleMeasurementUnits locale_get_measurement_unit(void);

/** Set locale measurement units
 *
 * @param[in]  format  The locale measurements units
 */
void locale_set_measurement_unit(LocaleMeasurementUnits format);

/** Convert Fahrenheit to Celsius
 *
 * @param[in]  temp_f  The Temperature in Fahrenheit
 *
 * @return     The Temperature in Celsius 
 */
float locale_fahrenheit_to_celsius(float temp_f);

/** Convert Celsius to Fahrenheit
 *
 * @param[in]  temp_c  The Temperature in Celsius 
 *
 * @return     The Temperature in Fahrenheit
 */
float locale_celsius_to_fahrenheit(float temp_c);

/** Get Locale time format
 *
 * @return     The locale time format.
 */
LocaleTimeFormat locale_get_time_format(void);

/** Set Locale Time Format
 *
 * @param[in]  format  The Locale Time Format
 */
void locale_set_time_format(LocaleTimeFormat format);

/** Format time to furi string
 *
 * @param[out] out_str       The FuriString to store formatted time
 * @param[in]  datetime      Pointer to the datetime
 * @param[in]  format        The Locale Time Format
 * @param[in]  show_seconds  The show seconds flag
 */
void locale_format_time(
    FuriString* out_str,
    const DateTime* datetime,
    const LocaleTimeFormat format,
    const bool show_seconds);

/** Get Locale DateFormat
 *
 * @return     The Locale DateFormat.
 */
LocaleDateFormat locale_get_date_format(void);

/** Set Locale DateFormat
 *
 * @param[in]  format  The Locale DateFormat
 */
void locale_set_date_format(LocaleDateFormat format);

/** Format date to furi string
 *
 * @param[out] out_str    The FuriString to store formatted date
 * @param[in]  datetime   Pointer to the datetime
 * @param[in]  format     The format
 * @param[in]  separator  The separator
 */
void locale_format_date(
    FuriString* out_str,
    const DateTime* datetime,
    const LocaleDateFormat format,
    const char* separator);

#ifdef __cplusplus
}
#endif
