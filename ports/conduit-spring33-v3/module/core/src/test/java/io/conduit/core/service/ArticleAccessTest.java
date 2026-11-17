package io.conduit.core.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.error.ArticleNotFoundException;
import io.conduit.core.error.NotOwnerException;
import io.conduit.core.error.UnsupportedArticleInputException;
import io.conduit.core.model.Article;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import io.conduit.core.testing.InMemoryArticleRepository;
import io.conduit.core.testing.InMemoryFollowRepository;
import io.conduit.core.testing.InMemoryTagRepository;
import io.conduit.core.testing.InMemoryUserRepository;
import io.conduit.core.testing.PlainTextPasswordEncoder;
import java.util.List;
import org.junit.jupiter.api.Test;

/**
 * RULE-030 (ownership), RULE-032 (owner-only update), RULE-027 (owner-only delete), RULE-034 (slug
 * lookup), RULE-033 (list), RULE-031 (feed) and the article details at the domain service.
 */
class ArticleAccessTest {

  private final InMemoryUserRepository userRows = new InMemoryUserRepository();
  private final InMemoryFollowRepository follows = new InMemoryFollowRepository();
  private final InMemoryArticleRepository articles =
      new InMemoryArticleRepository().withFollows(follows);
  private final InMemoryTagRepository tags = new InMemoryTagRepository();
  private final ArticleService service = new ArticleService(articles, tags);
  private final ProfileService profiles = new ProfileService(userRows, follows);
  private final UserService users = new UserService(userRows, new PlainTextPasswordEncoder());
  private final User owner = users.register(new NewUser("owner", "owner@example.com", "pw"));
  private final User other = users.register(new NewUser("other", "other@example.com", "pw"));

  private Article create(User author, String title, String... tagNames) {
    return service.create(author, new ArticleDraft(title, "d", "b", List.of(tagNames)));
  }

  // RULE-030

  @Test
  void ownershipCheck_matchingUser_isTrue() {
    assertThat(create(owner, "Mine").isOwnedBy(owner)).isTrue();
  }

  @Test
  void ownershipCheck_differentUser_isFalse() {
    Article article = create(owner, "Mine");

    assertThat(article.isOwnedBy(other)).isFalse();
    assertThat(article.isOwnedBy(null)).isFalse();
  }

  // RULE-032

  @Test
  void nonOwnerUpdate_isRefusedAndTheArticleIsUnchanged() {
    create(owner, "Mine");

    assertThatThrownBy(
            () -> service.update(other, "mine", new ArticleChanges(null, null, "hijacked")))
        .isInstanceOf(NotOwnerException.class);
    assertThat(service.findBySlug("mine").getBody()).isEqualTo("b");
  }

  @Test
  void ownerUpdate_isApplied() {
    create(owner, "Mine");

    Article updated = service.update(owner, "mine", new ArticleChanges(null, null, "edited"));

    assertThat(updated.getBody()).isEqualTo("edited");
  }

  @Test
  void updateWithATagList_isRefusedAfterTheOwnerCheckAndChangesNothing() {
    create(owner, "Mine", "keep");
    ArticleChanges withTags = new ArticleChanges(null, null, "edited", List.of("new"));

    assertThatThrownBy(() -> service.update(other, "mine", withTags))
        .isInstanceOf(NotOwnerException.class);
    assertThatThrownBy(() -> service.update(owner, "mine", withTags))
        .isInstanceOf(UnsupportedArticleInputException.class);
    Article article = service.findBySlug("mine");
    assertThat(article.getBody()).isEqualTo("b");
    assertThat(article.getTags()).extracting(Tag::getName).containsExactly("keep");
  }

  // RULE-027

  @Test
  void nonOwnerDelete_isRefusedAndTheArticleRemains() {
    create(owner, "Mine");

    assertThatThrownBy(() -> service.delete(other, "mine")).isInstanceOf(NotOwnerException.class);
    assertThat(articles.all()).hasSize(1);
  }

  @Test
  void ownerDelete_removesTheArticle() {
    create(owner, "Mine");

    service.delete(owner, "mine");

    assertThat(articles.all()).isEmpty();
  }

  // RULE-034

  @Test
  void slugMatchingAnArticle_findsIt() {
    Article article = create(owner, "Find Me");

    assertThat(service.findBySlug("find-me")).isSameAs(article);
  }

  @Test
  void slugSharedBySeveralArticles_findsTheFirst() {
    Article first = create(owner, "Shared");
    Article second = create(owner, "Other");
    service.update(owner, "other", new ArticleChanges("Shared", null, null));

    assertThat(second.getSlug()).isEqualTo("shared");
    assertThat(service.findBySlug("shared")).isSameAs(first);
  }

  @Test
  void unknownSlug_isArticleNotFound() {
    assertThatThrownBy(() -> service.findBySlug("nope"))
        .isInstanceOf(ArticleNotFoundException.class);
    assertThatThrownBy(() -> service.update(owner, "nope", new ArticleChanges(null, null, "x")))
        .isInstanceOf(ArticleNotFoundException.class);
    assertThatThrownBy(() -> service.delete(owner, "nope"))
        .isInstanceOf(ArticleNotFoundException.class);
  }

  // RULE-033 (ordering, filters and paging in storage are covered against PostgreSQL)

  @Test
  void listIsNewestFirstAndPagedOnlyWithOffsetAndLimit() {
    create(owner, "First");
    create(owner, "Second");

    assertThat(service.list(ArticleQuery.all()))
        .extracting(Article::getTitle)
        .containsExactly("Second", "First");
    assertThat(service.list(new ArticleQuery(null, null, null, 1, 1)))
        .extracting(Article::getTitle)
        .containsExactly("First");
    assertThat(service.list(new ArticleQuery(null, null, null, 1, null))).hasSize(2);
    assertThat(service.list(new ArticleQuery(null, null, null, null, 1))).hasSize(2);
  }

  // RULE-031

  @Test
  void feed_holdsArticlesByUsersWhoFollowTheReader_newestFirst() {
    create(other, "By other 1");
    create(owner, "By owner");
    create(other, "By other 2");
    profiles.follow(other, "owner");

    assertThat(service.feed(owner))
        .extracting(Article::getTitle)
        .containsExactly("By other 2", "By other 1");
    assertThat(service.feed(other)).isEmpty();
  }

  // Favorites and details

  @Test
  void favoriteIsIdempotent_andDetailsCarryCountsTagsAndTheViewersFlag() {
    create(owner, "Liked", "a", "b");

    service.favorite(other, "liked");
    service.favorite(other, "liked");

    ArticleDetails forOther = service.describe(service.findBySlug("liked"), other);
    assertThat(forOther.favoritesCount()).isEqualTo(1);
    assertThat(forOther.favorited()).isTrue();
    assertThat(forOther.tagList()).containsExactly("a", "b");
    assertThat(service.describe(service.findBySlug("liked"), owner).favorited()).isFalse();
    assertThat(service.describe(List.of(service.findBySlug("liked")), null).get(0).favorited())
        .isFalse();

    service.unfavorite(other, "liked");
    service.unfavorite(other, "liked");
    assertThat(service.describe(service.findBySlug("liked"), other).favoritesCount()).isZero();
  }
}
