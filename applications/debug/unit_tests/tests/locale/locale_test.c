#include <furi.h>
#include <locale/locale.h>

#include "../test.h" // IWYU pragma: keep

static LocaleLanguage saved_language;

static void test_locale_setup(void) {
    saved_language = locale_get_language();
}

static void test_locale_teardown(void) {
    locale_set_language(saved_language);
}

MU_TEST(test_locale_english_is_not_changed) {
    const char* text = "Settings";
    locale_set_language(LocaleLanguageEnglish);
    mu_check(locale_tr(text) == text);
    mu_assert_string_eq("Save", locale_tr_ctx("button", "Save"));
}

MU_TEST(test_locale_translation) {
    locale_set_language(LocaleLanguageGreek);
    mu_assert_string_eq("Ρυθμίσεις", locale_tr("Settings"));
}

MU_TEST(test_locale_context) {
    locale_set_language(LocaleLanguageGreek);
    mu_check(strcmp(locale_tr("Save"), locale_tr_ctx("button", "Save")) != 0);
    // Context must not be visible if there is no translation
    mu_assert_string_eq("No such text", locale_tr_ctx("button", "No such text"));
}

MU_TEST(test_locale_missing_translation) {
    const char* text = "No such text";
    locale_set_language(LocaleLanguageGreek);
    mu_check(locale_tr(text) == text);
    mu_check(locale_tr(NULL) == NULL);
}

MU_TEST_SUITE(test_locale) {
    MU_SUITE_CONFIGURE(&test_locale_setup, &test_locale_teardown);
    MU_RUN_TEST(test_locale_english_is_not_changed);
    MU_RUN_TEST(test_locale_translation);
    MU_RUN_TEST(test_locale_context);
    MU_RUN_TEST(test_locale_missing_translation);
}

int run_minunit_test_locale(void) {
    MU_RUN_SUITE(test_locale);
    return MU_EXIT_CODE;
}

TEST_API_DEFINE(run_minunit_test_locale)
