package io.conduit.core.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatCode;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.testing.InMemoryArticleRepository;
import io.conduit.core.testing.InMemoryTagRepository;
import io.conduit.core.testing.InMemoryUserRepository;
import io.conduit.core.testing.PlainTextPasswordEncoder;
import java.util.List;
import org.junit.jupiter.api.Test;

/**
 * derive-article-favorites at the domain service: favorite (RULE-018), unfavorite (RULE-019) and
 * the favorite figures added to a rendered article (RULE-003).
 */
class ArticleFavoritesTest {

  private final InMemoryArticleRepository articles = new InMemoryArticleRepository();
  private final ArticleService service = new ArticleService(articles, new InMemoryTagRepository());
  private final UserService users =
      new UserService(new InMemoryUserRepository(), new PlainTextPasswordEncoder());
  private final User author = user("author");
  private final User reader = user("reader");

  private User user(String name) {
    return users.register(new NewUser(name, name + "@example.com", "pw"));
  }

  private Article article(String... tags) {
    return service.create(author, new ArticleDraft("Fav", "d", "b", List.of(tags)));
  }

  // RULE-018

  @Test
  void firstTimeFavorite_addsTheUserToTheFavoritingUsers() {
    article();

    Article favorited = service.favorite(reader, "fav");

    assertThat(favorited.getFavoritedBy()).containsExactly(reader);
  }

  @Test
  void repeatedFavorite_leavesTheUserThereExactlyOnce() {
    article();

    service.favorite(reader, "fav");
    service.favorite(reader, "fav");

    assertThat(service.findBySlug("fav").getFavoritedBy()).containsExactly(reader);
    assertThat(service.describe(service.findBySlug("fav"), reader).favoritesCount()).isEqualTo(1);
  }

  @Test
  void authorFavoritesOwnArticle_isAccepted() {
    article();

    service.favorite(author, "fav");

    assertThat(service.findBySlug("fav").getFavoritedBy()).containsExactly(author);
  }

  // RULE-019

  @Test
  void unfavoriteOfAFavoritedArticle_removesTheUser() {
    article();
    service.favorite(reader, "fav");
    service.favorite(author, "fav");

    service.unfavorite(reader, "fav");

    assertThat(service.findBySlug("fav").getFavoritedBy()).containsExactly(author);
  }

  @Test
  void unfavoriteOfANeverFavoritedArticle_isHarmlessAndChangesNothing() {
    article();
    service.favorite(author, "fav");

    assertThatCode(() -> service.unfavorite(reader, "fav")).doesNotThrowAnyException();

    assertThat(service.findBySlug("fav").getFavoritedBy()).containsExactly(author);
  }

  // RULE-003

  @Test
  void viewerWhoFavorited_seesCountThreeAndFavoritedTrue() {
    article();
    service.favorite(author, "fav");
    service.favorite(user("third"), "fav");
    service.favorite(reader, "fav");

    ArticleDetails details = service.describe(service.findBySlug("fav"), reader);

    assertThat(details.favoritesCount()).isEqualTo(3);
    assertThat(details.favorited()).isTrue();
  }

  @Test
  void viewerWhoDidNotFavorite_seesCountTwoAndFavoritedFalse() {
    article();
    service.favorite(author, "fav");
    service.favorite(user("third"), "fav");

    ArticleDetails details = service.describe(service.findBySlug("fav"), reader);

    assertThat(details.favoritesCount()).isEqualTo(2);
    assertThat(details.favorited()).isFalse();
  }

  @Test
  void noCurrentUser_favoritedIsFalseAndTheCountStillHolds() {
    article();
    service.favorite(reader, "fav");

    ArticleDetails details = service.describe(service.findBySlug("fav"), null);

    assertThat(details.favorited()).isFalse();
    assertThat(details.favoritesCount()).isEqualTo(1);
  }

  @Test
  void renderedDetails_carryTheTagNames() {
    article("t1", "t2");

    assertThat(service.describe(service.findBySlug("fav"), null).tagList())
        .containsExactly("t1", "t2");
  }

  @Test
  void favoriteThenUnfavorite_movesCountAndFlagInTheRenderedOutput() {
    article();

    service.favorite(reader, "fav");
    ArticleDetails after = service.describe(service.findBySlug("fav"), reader);
    assertThat(after.favoritesCount()).isEqualTo(1);
    assertThat(after.favorited()).isTrue();

    service.unfavorite(reader, "fav");
    ArticleDetails undone = service.describe(service.findBySlug("fav"), reader);
    assertThat(undone.favoritesCount()).isZero();
    assertThat(undone.favorited()).isFalse();
  }
}
