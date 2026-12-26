#include "locale_i.h"

#define TAG "LocaleSrv"

static const struct {
    const char* name;
    const LocaleTranslation* translation;
} locale_languages[LocaleLanguageCount] = {
    [LocaleLanguageEnglish] = {"English", NULL},
    [LocaleLanguageGreek] = {"Ελληνικά", &locale_translation_el},
};

_Static_assert(
    LocaleLanguageCount <= FURI_HAL_RTC_LOCALE_LANGUAGE_MAX + 1,
    "Too many languages for RTC register");

LocaleLanguage locale_get_language(void) {
    // Setting could have been saved by a firmware that has more languages
    const uint8_t language = furi_hal_rtc_get_locale_language();
    return (language < LocaleLanguageCount) ? (LocaleLanguage)language : LocaleLanguageEnglish;
}

void locale_set_language(LocaleLanguage language) {
    furi_check(language < LocaleLanguageCount);
    furi_hal_rtc_set_locale_language(language);
}

const char* locale_get_language_name(LocaleLanguage language) {
    furi_check(language < LocaleLanguageCount);
    return locale_languages[language].name;
}

const char* locale_tr(const char* text) {
    const LocaleTranslation* translation = locale_languages[locale_get_language()].translation;
    if(!translation || !text) return text;

    // 32 bit FNV-1a, must match scripts/translate.py
    uint32_t hash = 0x811C9DC5;
    for(const char* c = text; *c; c++) {
        hash = (hash ^ (uint8_t)*c) * 0x01000193;
    }

    size_t left = 0;
    size_t right = translation->count;
    while(left < right) {
        const size_t middle = (left + right) / 2;
        if(translation->hashes[middle] < hash) {
            left = middle + 1;
        } else {
            right = middle;
        }
    }

    if(left == translation->count || translation->hashes[left] != hash) return text;
    return &translation->text[translation->offsets[left]];
}

const char* locale_tr_context(const char* context_and_text) {
    const char* translated = locale_tr(context_and_text);
    if(translated != context_and_text) return translated;
    return strchr(context_and_text, '\004') + 1;
}

LocaleMeasurementUnits locale_get_measurement_unit(void) {
    return (LocaleMeasurementUnits)furi_hal_rtc_get_locale_units();
}

void locale_set_measurement_unit(LocaleMeasurementUnits format) {
    furi_hal_rtc_set_locale_units((FuriHalRtcLocaleUnits)format);
}

LocaleTimeFormat locale_get_time_format(void) {
    return (LocaleTimeFormat)furi_hal_rtc_get_locale_timeformat();
}

void locale_set_time_format(LocaleTimeFormat format) {
    furi_hal_rtc_set_locale_timeformat((FuriHalRtcLocaleTimeFormat)format);
}

LocaleDateFormat locale_get_date_format(void) {
    return (LocaleDateFormat)furi_hal_rtc_get_locale_dateformat();
}

void locale_set_date_format(LocaleDateFormat format) {
    furi_hal_rtc_set_locale_dateformat((FuriHalRtcLocaleDateFormat)format);
}

float locale_fahrenheit_to_celsius(float temp_f) {
    return (temp_f - 32.f) / 1.8f;
}

float locale_celsius_to_fahrenheit(float temp_c) {
    return temp_c * 1.8f + 32.f;
}

void locale_format_time(
    FuriString* out_str,
    const DateTime* datetime,
    const LocaleTimeFormat format,
    const bool show_seconds) {
    furi_check(out_str);
    furi_check(datetime);

    uint8_t hours = datetime->hour;
    uint8_t am_pm = 0;
    if(format == LocaleTimeFormat12h) {
        if(hours > 12) {
            hours -= 12;
            am_pm = 2;
        } else {
            am_pm = 1;
        }
        if(hours == 0) {
            hours = 12;
        }
    }

    if(show_seconds) {
        furi_string_printf(out_str, "%02u:%02u:%02u", hours, datetime->minute, datetime->second);
    } else {
        furi_string_printf(out_str, "%02u:%02u", hours, datetime->minute);
    }

    if(am_pm > 0) {
        furi_string_cat_printf(out_str, " %s", (am_pm == 1) ? ("AM") : ("PM"));
    }
}

void locale_format_date(
    FuriString* out_str,
    const DateTime* datetime,
    const LocaleDateFormat format,
    const char* separator) {
    furi_check(out_str);
    furi_check(datetime);
    furi_check(separator);

    if(format == LocaleDateFormatDMY) {
        furi_string_printf(
            out_str,
            "%02u%s%02u%s%04u",
            datetime->day,
            separator,
            datetime->month,
            separator,
            datetime->year);
    } else if(format == LocaleDateFormatMDY) {
        furi_string_printf(
            out_str,
            "%02u%s%02u%s%04u",
            datetime->month,
            separator,
            datetime->day,
            separator,
            datetime->year);
    } else {
        furi_string_printf(
            out_str,
            "%04u%s%02u%s%02u",
            datetime->year,
            separator,
            datetime->month,
            separator,
            datetime->day);
    }
}

int32_t locale_on_system_start(void* p) {
    UNUSED(p);
    return 0;
}
