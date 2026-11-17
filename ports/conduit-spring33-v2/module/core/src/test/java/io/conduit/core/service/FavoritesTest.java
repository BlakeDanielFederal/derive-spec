package io.conduit.core.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.error.NotFoundException;
import io.conduit.core.model.User;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

/** Favorites: RULE-022 rendered for the acting user, RULE-029 idempotent, RULE-030 removal. */
class FavoritesTest {

  InMemoryArticleRepository articles;
  ArticleService service;
  User alice;
  User bob;

  @BeforeEach
  void setUp() {
    InMemoryUserRepository users = new InMemoryUserRepository();
    articles = new InMemoryArticleRepository();
    service = new ArticleService(articles, new InMemoryTagRepository());
    alice = users.save(new User("alice", "alice@example.com", "d"));
    bob = users.save(new User("bob", "bob@example.com", "d"));
    service.create(alice, new ArticleDraft("Dragons", "d", "b", List.of()));
  }

  // RULE-022 Favorite returns article for acting user
  @Test
  void favoriteReturnsTheArticleForTheActingUser() {
    ArticleDetails d = service.favorite("dragons", bob);
    assertThat(d.favorited()).isTrue();
    assertThat(d.favoritesCount()).isEqualTo(1);
    assertThat(service.get("dragons", alice).favorited()).isFalse();
  }

  // RULE-022 Unfavorite returns article for acting user
  @Test
  void unfavoriteReturnsTheArticleForTheActingUser() {
    service.favorite("dragons", bob);
    ArticleDetails d = service.unfavorite("dragons", bob);
    assertThat(d.favorited()).isFalse();
    assertThat(d.favoritesCount()).isZero();
  }

  // RULE-029 First favorite / Repeat favorite
  @Test
  void favoritingTwiceKeepsOneFavorite() {
    assertThat(service.favorite("dragons", bob).favoritesCount()).isEqualTo(1);
    ArticleDetails again = service.favorite("dragons", bob);
    assertThat(again.favorited()).isTrue();
    assertThat(again.favoritesCount()).isEqualTo(1);
    assertThat(articles.favorites).hasSize(1);
    assertThat(service.favorite("dragons", alice).favoritesCount()).isEqualTo(2);
  }

  // RULE-030 Unfavorite a favorited article / a non-favorited article
  @Test
  void unfavoriteRemovesOnlyTheUsersFavoriteAndIsANoOpOtherwise() {
    service.favorite("dragons", bob);
    service.favorite("dragons", alice);
    assertThat(service.unfavorite("dragons", bob).favoritesCount()).isEqualTo(1);
    ArticleDetails again = service.unfavorite("dragons", bob);
    assertThat(again.favorited()).isFalse();
    assertThat(again.favoritesCount()).isEqualTo(1);
  }

  // RULE-022 unknown slug: the legacy unknown-article outcome
  @Test
  void unknownSlugIsNotFound() {
    assertThatThrownBy(() -> service.favorite("nope", bob)).isInstanceOf(NotFoundException.class);
    assertThatThrownBy(() -> service.unfavorite("nope", bob)).isInstanceOf(NotFoundException.class);
  }
}
