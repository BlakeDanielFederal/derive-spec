package io.conduit.core.service;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleFilter;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

/**
 * Article discovery rules over in-memory fakes: RULE-045 list and paging, RULE-058 exact-match
 * filters, RULE-044 feed (legacy direction: authors who follow the current user).
 */
class ArticleDiscoveryTest {

  InMemoryUserRepository users;
  InMemoryArticleRepository articles;
  InMemoryFollowRepository follows;
  ArticleService service;
  User alice;
  User bob;

  @BeforeEach
  void setUp() {
    users = new InMemoryUserRepository();
    articles = new InMemoryArticleRepository();
    follows = new InMemoryFollowRepository();
    articles.follows = follows;
    service = new ArticleService(articles, new InMemoryTagRepository());
    alice = users.save(new User("alice", "alice@example.com", "d"));
    bob = users.save(new User("bob", "bob@example.com", "d"));
    create(alice, "First", "dragons");
    create(bob, "Second");
    create(alice, "Third", "dragons", "training");
  }

  void create(User author, String title, String... tags) {
    service.create(author, new ArticleDraft(title, "d", "b", List.of(tags)));
  }

  static List<String> titles(List<ArticleDetails> list) {
    return list.stream().map(d -> d.article().getTitle()).toList();
  }

  // RULE-045 List without parameters: all articles, newest first
  @Test
  void listWithoutParametersReturnsAllNewestFirst() {
    assertThat(titles(service.list(ArticleFilter.NONE, null, null)))
        .containsExactly("Third", "Second", "First");
  }

  // RULE-045 Both offset and limit supplied: only that page
  @Test
  void bothOffsetAndLimitPageTheList() {
    assertThat(titles(service.list(ArticleFilter.NONE, 1, 1))).containsExactly("Second");
    assertThat(titles(service.list(ArticleFilter.NONE, 0, 2))).containsExactly("Third", "Second");
    assertThat(service.list(ArticleFilter.NONE, 0, 0)).isEmpty();
    assertThat(service.list(ArticleFilter.NONE, 5, 1)).isEmpty();
  }

  // RULE-045 Only one paging parameter supplied: paging ignored, no default limit
  @Test
  void onePagingParameterAloneIsIgnored() {
    assertThat(service.list(ArticleFilter.NONE, 1, null)).hasSize(3);
    assertThat(service.list(ArticleFilter.NONE, null, 1)).hasSize(3);
  }

  // RULE-045 Filters supplied / RULE-058 filter by tag name and author
  @Test
  void filtersNarrowTheListByExactMatch() {
    assertThat(titles(service.list(new ArticleFilter("dragons", null, null), null, null)))
        .containsExactly("Third", "First");
    assertThat(titles(service.list(new ArticleFilter(null, "bob", null), null, null)))
        .containsExactly("Second");
    assertThat(titles(service.list(new ArticleFilter("dragons", "alice", null), 1, 1)))
        .containsExactly("First");
  }

  // RULE-058 Partial value does not match
  @Test
  void partialValuesMatchNothing() {
    assertThat(service.list(new ArticleFilter("drag", null, null), null, null)).isEmpty();
    assertThat(service.list(new ArticleFilter(null, "ali", null), null, null)).isEmpty();
    assertThat(service.list(new ArticleFilter("Dragons", null, null), null, null)).isEmpty();
  }

  // RULE-058 favorited filter; lists render without a viewer (favorited false), as legacy
  @Test
  void favoritedFilterAndNoViewerInLists() {
    service.favorite("first", bob);
    List<ArticleDetails> list = service.list(new ArticleFilter(null, null, "bob"), null, null);
    assertThat(titles(list)).containsExactly("First");
    assertThat(list.get(0).favorited()).isFalse();
    assertThat(list.get(0).favoritesCount()).isEqualTo(1);
  }

  // RULE-044 Authenticated user requests the feed: authors who follow the user, newest first
  @Test
  void feedListsArticlesOfAuthorsWhoFollowTheUser() {
    follows.add(alice.getId(), bob.getId()); // alice follows bob
    assertThat(titles(service.feed(bob))).containsExactly("Third", "First");
    assertThat(service.feed(alice)).isEmpty();
  }
}
