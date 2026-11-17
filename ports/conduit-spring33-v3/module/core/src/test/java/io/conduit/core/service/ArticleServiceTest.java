package io.conduit.core.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.error.UnsupportedArticleInputException;
import io.conduit.core.error.ValidationException;
import io.conduit.core.model.Article;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import io.conduit.core.testing.InMemoryArticleRepository;
import io.conduit.core.testing.InMemoryTagRepository;
import io.conduit.core.testing.InMemoryUserRepository;
import io.conduit.core.testing.PlainTextPasswordEncoder;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

/** RULE-009, RULE-010, RULE-015, RULE-002 and RULE-017 at the domain service. */
class ArticleServiceTest {

  private final InMemoryArticleRepository articles = new InMemoryArticleRepository();
  private final InMemoryTagRepository tags = new InMemoryTagRepository();
  private final ArticleService service = new ArticleService(articles, tags);
  private final User author =
      new UserService(new InMemoryUserRepository(), new PlainTextPasswordEncoder())
          .register(new NewUser("author", "author@example.com", "pw"));

  private static ArticleDraft draft(String title, String... tagNames) {
    return new ArticleDraft(title, "desc", "body", List.of(tagNames));
  }

  // RULE-009

  @ParameterizedTest(name = "blank {0} on create")
  @CsvSource(
      delimiter = '|',
      value = {"title | '' | d | b", "description | t | ' ' | b", "body | t | d | ''"})
  void blankFieldOnCreate_isRejected(String field, String title, String desc, String body) {
    assertThatThrownBy(() -> service.create(author, new ArticleDraft(title, desc, body, List.of())))
        .isInstanceOfSatisfying(
            ValidationException.class, e -> assertThat(e.errors()).containsOnlyKeys(field));
    assertThat(articles.all()).isEmpty();
  }

  @ParameterizedTest(name = "blank {0} on update")
  @CsvSource(
      delimiter = '|',
      value = {
        "title | '' | NULL | NULL",
        "description | NULL | '' | NULL",
        "body | NULL | NULL | ' '"
      },
      nullValues = "NULL")
  void blankFieldOnUpdate_isRejected(String field, String title, String desc, String body) {
    Article article = service.create(author, draft("Original"));

    assertThatThrownBy(
            () -> service.update(author, article.getSlug(), new ArticleChanges(title, desc, body)))
        .isInstanceOfSatisfying(
            ValidationException.class, e -> assertThat(e.errors()).containsOnlyKeys(field));
  }

  @Test
  void updateWithOmittedFieldsKeepsThem() {
    Article article = service.create(author, draft("Original"));

    service.update(author, article.getSlug(), new ArticleChanges(null, null, "new body"));

    assertThat(article.getBody()).isEqualTo("new body");
    assertThat(article.getTitle()).isEqualTo("Original");
  }

  // RULE-010

  @Test
  void duplicateTitleOnCreate_isRejected() {
    service.create(author, draft("Same Title"));

    assertThatThrownBy(() -> service.create(author, draft("Same Title")))
        .isInstanceOfSatisfying(
            ValidationException.class, e -> assertThat(e.errors()).containsOnlyKeys("title"));
    assertThat(articles.all()).hasSize(1);
  }

  @Test
  void characterisation_updateToADuplicateTitleIsNotRejected() {
    service.create(author, draft("Taken"));
    Article other = service.create(author, draft("Other"));

    Article updated =
        service.update(author, other.getSlug(), new ArticleChanges("Taken", null, null));

    assertThat(updated.getTitle()).isEqualTo("Taken");
    assertThat(updated.getSlug()).isEqualTo("taken");
  }

  // RULE-015

  @Test
  void validArticleSubmitted_isSavedWithTheAuthorAndTagsAndReturned() {
    Article saved = service.create(author, draft("Mine", "java", "spring"));

    assertThat(saved.getId()).isNotNull();
    assertThat(saved.getAuthor()).isSameAs(author);
    assertThat(saved.getTags()).extracting(Tag::getName).containsExactly("java", "spring");
    assertThat(articles.all()).containsExactly(saved);
  }

  @Test
  void ownerReferenceCannotBeEmpty() {
    assertThatThrownBy(() -> service.create(null, draft("Orphan")))
        .isInstanceOf(IllegalArgumentException.class);
    assertThat(articles.all()).isEmpty();
  }

  @Test
  void missingTagList_isAnErrorAfterValidation_andTheArticleIsStillStored() {
    assertThatThrownBy(() -> service.create(author, new ArticleDraft("T", "d", "b", null)))
        .isInstanceOf(UnsupportedArticleInputException.class);
    assertThat(articles.all()).extracting(Article::getTitle).containsExactly("T");
    assertThatThrownBy(() -> service.create(author, new ArticleDraft("", "d", "b", null)))
        .isInstanceOf(ValidationException.class);
  }

  // RULE-002

  @Test
  void slugIsDerivedFromTheTitleOnCreateAndUpdate() {
    Article article = service.create(author, draft("How To Train Your Dragon"));
    assertThat(article.getSlug()).isEqualTo("how-to-train-your-dragon");

    service.update(
        author, article.getSlug(), new ArticleChanges("How To Train Your Dragon 2", null, null));
    assertThat(article.getSlug()).isEqualTo("how-to-train-your-dragon-2");
  }

  // RULE-017

  @Test
  void existingTagIsReused_noNewTagCreated() {
    Article first = service.create(author, draft("First", "shared"));
    Article second = service.create(author, draft("Second", "shared"));

    assertThat(tags.all()).hasSize(1);
    assertThat(second.getTags()).containsExactly(first.getTags().get(0));
  }

  @Test
  void unknownTagName_isCreatedAndAttached() {
    service.create(author, draft("First", "shared"));
    Article second = service.create(author, draft("Second", "shared", "new"));

    assertThat(tags.all()).extracting(Tag::getName).containsExactly("shared", "new");
    assertThat(second.getTags()).extracting(Tag::getName).containsExactly("shared", "new");
  }

  @Test
  void duplicateNamesInOneListAttachTheSameTagTwice() {
    Article article = service.create(author, draft("Dup", "x", "x"));

    assertThat(tags.all()).hasSize(1);
    assertThat(article.getTags()).extracting(Tag::getName).containsExactly("x", "x");
  }

  @Test
  void tagsAreNeverRemovedOnUpdate() {
    Article article = service.create(author, draft("Tagged", "keep"));

    service.update(author, article.getSlug(), new ArticleChanges("Renamed", "d2", "b2"));

    assertThat(article.getTags()).extracting(Tag::getName).containsExactly("keep");
    assertThat(tags.all()).hasSize(1);
  }
}
