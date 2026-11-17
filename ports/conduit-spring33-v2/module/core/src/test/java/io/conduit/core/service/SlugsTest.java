package io.conduit.core.service;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

/** RULE-001: slugs as legacy derives them (probed against the running legacy app). */
class SlugsTest {

  @ParameterizedTest(name = "{0} -> {1}")
  @CsvSource(
      delimiter = '|',
      emptyValue = "<empty>",
      value = {
        "How to Train Your Dragon | how-to-train-your-dragon",
        "R001 Hello World Title | r001-hello-world-title",
        "'Hello, World! Ça va? naïve café — über' | hello-world-ca-va-naive-cafe-uber",
        "r002 Same, Slug | r002-same-slug",
        "Upd--Me  2!! | upd-me-2",
        "snake_case Title_ | snake_case-title_",
        "Straße Æsir œuvre Øre Łódź Đak Þór ðe | strasse-aesir-oeuvre-ore-lodz-dak-thor-de",
        "日本語 title | title",
        "C++ & C# 100% | c-c-100",
        "ÀÉÎÕÜ àéîõü ñ ç ÿ | aeiou-aeiou-n-c-y",
        "İstanbul ı | istanbul-i",
        "Ĳ ĳ Ŀ ŀ ŉ | ij-ij-l-l-n",
        "x’y “quoted” | x-y-quoted",
        "Ångström ﬁ ½ | angstrom",
        "a.b,c;d | a-b-c-d",
        "___ | ___",
        "--x-- | x",
      })
  void slugMatchesLegacy(String title, String slug) {
    assertThat(Slugs.of(title)).isEqualTo(slug);
  }

  @ParameterizedTest
  @CsvSource({"日本", "'!!!'"})
  void titleWithoutAsciiLettersGivesTheEmptySlug(String title) {
    assertThat(Slugs.of(title)).isEmpty();
  }

  @ParameterizedTest
  @CsvSource({"Café"})
  void decomposedAccentsAreComposedFirst(String title) {
    assertThat(Slugs.of(title)).isEqualTo("cafe");
  }
}
