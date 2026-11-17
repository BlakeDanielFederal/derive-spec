package io.conduit.core.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.error.NotFoundException;
import io.conduit.core.error.NotOwnerException;
import io.conduit.core.error.UnsupportedArticleInputException;
import io.conduit.core.error.ValidationException;
import io.conduit.core.model.Article;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

/**
 * Article authoring rules: RULE-001 slug, RULE-057 lookup, RULE-013 required fields, RULE-014 title
 * uniqueness on create, RULE-021 create with tags, RULE-028 tag find-or-create, RULE-012 ownership,
 * RULE-004 update, RULE-019 delete.
 */
class ArticleServiceTest {

  InMemoryUserRepository users;
  InMemoryArticleRepository articles;
  InMemoryTagRepository tags;
  ArticleService service;
  User alice;
  User bob;

  @BeforeEach
  void setUp() {
    users = new InMemoryUserRepository();
    articles = new InMemoryArticleRepository();
    tags = new InMemoryTagRepository();
    service = new ArticleService(articles, tags);
    alice = users.save(new User("alice", "alice@example.com", "d"));
    bob = users.save(new User("bob", "bob@example.com", "d"));
  }

  ArticleDetails create(User author, String title, String... tagNames) {
    return service.create(author, new ArticleDraft(title, "desc", "body", List.of(tagNames)));
  }

  // --- RULE-001 ---

  @Test
  void slugOnCreate() {
    assertThat(create(alice, "How to Train Your Dragon").article().getSlug())
        .isEqualTo("how-to-train-your-dragon");
  }

  @Test
  void slugOnUpdate() {
    create(alice, "How to Train Your Dragon");
    ArticleDetails updated =
        service.update(
            "how-to-train-your-dragon", alice, new ArticleChanges("A New Name", null, null));
    assertThat(updated.article().getSlug()).isEqualTo("a-new-name");
    assertThat(service.get("a-new-name", alice).article().getTitle()).isEqualTo("A New Name");
  }

  // --- RULE-057 ---

  @Test
  void existingSlugFindsThatArticle() {
    Article created = create(alice, "Found It").article();
    assertThat(service.get("found-it", bob).article()).isSameAs(created);
  }

  @Test
  void unmatchedSlugFindsNoArticle() {
    assertThatThrownBy(() -> service.get("missing", alice)).isInstanceOf(NotFoundException.class);
    assertThatThrownBy(() -> service.update("missing", alice, new ArticleChanges("t", null, null)))
        .isInstanceOf(NotFoundException.class);
    assertThatThrownBy(() -> service.delete("missing", alice))
        .isInstanceOf(NotFoundException.class);
  }

  @Test
  void aSharedSlugFindsTheOldestArticle() {
    Article first = create(alice, "Same Slug").article();
    create(alice, "Same, Slug");
    assertThat(service.get("same-slug", alice).article()).isSameAs(first);
  }

  // --- RULE-013 ---

  @Test
  void blankTitleIsRejectedAndNotSaved() {
    assertThatThrownBy(() -> service.create(alice, new ArticleDraft("  ", "d", "b", List.of("t"))))
        .isInstanceOfSatisfying(
            ValidationException.class, e -> assertThat(e.getErrors()).containsOnlyKeys("title"));
    assertThat(articles.saved).isEmpty();
  }

  @Test
  void blankDescriptionOrBodyIsRejectedAndNotSaved() {
    assertThatThrownBy(() -> service.create(alice, new ArticleDraft("t", "", null, List.of())))
        .isInstanceOfSatisfying(
            ValidationException.class,
            e ->
                assertThat(e.getErrors())
                    .containsOnlyKeys("description", "body")
                    .containsEntry("body", List.of("can't be blank")));
    assertThat(articles.saved).isEmpty();
  }

  // --- RULE-014 ---

  @Test
  void duplicateTitleOnCreateIsRejected() {
    create(alice, "Original");
    assertThatThrownBy(() -> create(bob, "Original"))
        .isInstanceOfSatisfying(
            ValidationException.class,
            e ->
                assertThat(e.getErrors())
                    .containsEntry("title", List.of("has already been taken")));
    assertThat(articles.saved).hasSize(1);
  }

  @Test
  void distinctTitleOnCreatePasses() {
    create(alice, "Original");
    assertThat(create(alice, "original").article().getId()).isNotNull();
  }

  @Test
  void titleUniquenessIsNotRecheckedOnUpdate() {
    create(alice, "Original");
    create(alice, "Other");
    ArticleDetails updated =
        service.update("other", alice, new ArticleChanges("Original", null, null));
    assertThat(updated.article().getSlug()).isEqualTo("original");
  }

  // --- RULE-021 ---

  @Test
  void successfulCreationIsOwnedByTheCurrentUserWithTagsSynced() {
    ArticleDetails created = create(alice, "Tagged", "one", "two");
    assertThat(created.article().getAuthor()).isSameAs(alice);
    assertThat(created.author()).isSameAs(alice);
    assertThat(created.tagList()).containsExactly("one", "two");
    assertThat(created.favoritesCount()).isZero();
    assertThat(created.favorited()).isFalse();
  }

  @Test
  void failedValidationOnCreationSyncsNoTags() {
    assertThatThrownBy(() -> service.create(alice, new ArticleDraft("", "d", "b", List.of("t"))))
        .isInstanceOf(ValidationException.class);
    assertThat(tags.saved).isEmpty();
  }

  @Test
  void createWithoutATagListIsUnsupportedAfterTheArticleIsSaved() {
    assertThatThrownBy(() -> service.create(alice, new ArticleDraft("No Tags", "d", "b", null)))
        .isInstanceOf(UnsupportedArticleInputException.class);
    assertThat(articles.saved).extracting(Article::getSlug).containsExactly("no-tags");
  }

  // --- RULE-028 ---

  @Test
  void anExistingTagIsAttachedNotRecreated() {
    Tag existing = tags.save(new Tag("shared"));
    ArticleDetails created = create(alice, "Uses Shared", "shared");
    assertThat(tags.saved).containsExactly(existing);
    assertThat(created.article().getTags()).containsExactly(existing);
  }

  @Test
  void aNewTagIsCreatedAndAttached() {
    ArticleDetails created = create(alice, "Brand New", "fresh");
    assertThat(tags.saved).extracting(Tag::getName).containsExactly("fresh");
    assertThat(created.article().getTags()).extracting(Tag::getName).containsExactly("fresh");
  }

  @Test
  void aRepeatedNameIsCreatedOnceAndAttachedTwice() {
    ArticleDetails created = create(alice, "Twice", "x", "y", "x");
    assertThat(tags.saved).extracting(Tag::getName).containsExactly("x", "y");
    assertThat(created.tagList()).containsExactly("x", "y", "x");
  }

  // --- RULE-012 ---

  @Test
  void matchingUserIsTheOwner() {
    assertThat(create(alice, "Mine").article().isOwnedBy(alice)).isTrue();
  }

  @Test
  void differentUserIsNotTheOwner() {
    Article article = create(alice, "Mine").article();
    assertThat(article.isOwnedBy(bob)).isFalse();
    assertThat(article.isOwnedBy(null)).isFalse();
  }

  // --- RULE-004 ---

  @Test
  void nonOwnerUpdateIsRefusedAndLeavesTheArticleUnchanged() {
    create(alice, "Guarded");
    assertThatThrownBy(
            () -> service.update("guarded", bob, new ArticleChanges(null, null, "hacked")))
        .isInstanceOf(NotOwnerException.class);
    assertThat(service.get("guarded", alice).article().getBody()).isEqualTo("body");
  }

  @Test
  void ownerValidUpdateIsSavedAndReturned() {
    create(alice, "Editable");
    ArticleDetails updated =
        service.update("editable", alice, new ArticleChanges(null, "new desc", "edited"));
    assertThat(updated.article().getBody()).isEqualTo("edited");
    assertThat(updated.article().getDescription()).isEqualTo("new desc");
    assertThat(updated.article().getTitle()).isEqualTo("Editable");
  }

  @Test
  void ownerInvalidUpdateIsRejectedWithTheErrors() {
    create(alice, "Editable");
    assertThatThrownBy(() -> service.update("editable", alice, new ArticleChanges(null, null, "")))
        .isInstanceOfSatisfying(
            ValidationException.class, e -> assertThat(e.getErrors()).containsOnlyKeys("body"));
    assertThat(service.get("editable", alice).article().getBody()).isEqualTo("body");
  }

  @Test
  void anUpdateCarryingATagListIsUnsupported() {
    create(alice, "Tagged", "t1");
    assertThatThrownBy(
            () -> service.update("tagged", alice, new ArticleChanges("Renamed", null, null, true)))
        .isInstanceOf(UnsupportedArticleInputException.class);
    assertThat(service.get("tagged", alice).article().getTitle()).isEqualTo("Tagged");
  }

  // --- RULE-019 ---

  @Test
  void nonOwnerDeleteIsRefusedAndTheArticleRemains() {
    create(alice, "Keep Me");
    assertThatThrownBy(() -> service.delete("keep-me", bob)).isInstanceOf(NotOwnerException.class);
    assertThat(articles.saved).hasSize(1);
  }

  @Test
  void ownerDeleteDestroysTheArticle() {
    create(alice, "Delete Me");
    service.delete("delete-me", alice);
    assertThat(articles.saved).isEmpty();
  }

  // --- representation data ---

  @Test
  void detailsCarryFavoriteCountAndTheViewersFavorite() {
    Article article = create(alice, "Liked").article();
    articles.favorite(article, bob);
    assertThat(service.get("liked", bob).favorited()).isTrue();
    assertThat(service.get("liked", alice).favorited()).isFalse();
    assertThat(service.get("liked", alice).favoritesCount()).isEqualTo(1);
  }
}
