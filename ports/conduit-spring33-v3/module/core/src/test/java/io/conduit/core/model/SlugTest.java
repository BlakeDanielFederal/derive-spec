package io.conduit.core.model;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

/** RULE-002: the slug is the title in lowercase, hyphen-separated form. */
class SlugTest {

  @Test
  void slugGeneratedOnSave_titleBecomesLowercaseHyphenated() {
    assertThat(Slug.of("How To Train Your Dragon")).isEqualTo("how-to-train-your-dragon");
  }

  @Test
  void punctuationAndCaseAreStripped() {
    assertThat(Slug.of("Hello, World R002!")).isEqualTo("hello-world-r002");
    assertThat(Slug.of("  --Already--slugged__ok-- ")).isEqualTo("already-slugged__ok");
    assertThat(Slug.of("Crème brûlée à la carte")).isEqualTo("creme-brulee-a-la-carte");
  }

  @Test
  void titlesDifferingOnlyInCaseOrPunctuationGiveTheSameSlug() {
    assertThat(Slug.of("Hello World")).isEqualTo(Slug.of("hello, world!"));
  }

  @Test
  void slugIsRegeneratedWhenTheTitleChanges() {
    User author = new User("a", "a@example.com", "digest");
    Article article = new Article(author, "First Title", "d", "b");
    assertThat(article.getSlug()).isEqualTo("first-title");

    article.applyChanges("Second Title!", null, null);

    assertThat(article.getSlug()).isEqualTo("second-title");
  }
}
