package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleFilter;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.FollowRepository;
import io.conduit.core.repository.OffsetLimit;
import io.conduit.persistence.jpa.UserJpaRepository;
import jakarta.persistence.EntityManager;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

/**
 * The article list and feed queries against PostgreSQL (Specifications + offset paging): RULE-045
 * order and paging, RULE-058 exact-match filters, RULE-044 feed direction, RULE-029/030 favorites.
 */
@PersistenceTest
class ArticleListTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired ArticleRepository articles;
  @Autowired FollowRepository follows;
  @Autowired UserJpaRepository users;
  @Autowired EntityManager em;

  User alice;
  User bob;
  long first;
  long second;
  long third;

  long article(long userId, String slug, String createdAt) {
    return jdbc.queryForObject(
        "INSERT INTO articles (title, slug, description, body, user_id, created_at, updated_at)"
            + " VALUES (?, ?, 'd', 'b', ?, ?::timestamp, ?::timestamp) RETURNING id",
        Long.class,
        slug,
        slug,
        userId,
        createdAt,
        createdAt);
  }

  void tag(long articleId, long tagId) {
    jdbc.update("INSERT INTO articles_tags (article_id, tag_id) VALUES (?, ?)", articleId, tagId);
  }

  void favorite(long articleId, long userId) {
    jdbc.update(
        "INSERT INTO articles_users (article_id, user_id) VALUES (?, ?)", articleId, userId);
  }

  @BeforeEach
  void setUp() {
    alice = users.findById(Rows.user(jdbc, "al_alice", "al_alice@example.com")).orElseThrow();
    bob = users.findById(Rows.user(jdbc, "al_bob", "al_bob@example.com")).orElseThrow();
    first = article(alice.getId(), "al-first", "2030-01-01 00:00:01");
    second = article(bob.getId(), "al-second", "2030-01-01 00:00:02");
    third = article(alice.getId(), "al-third", "2030-01-01 00:00:03");
    long dragons = Rows.tag(jdbc, "al-dragons");
    long training = Rows.tag(jdbc, "al-training");
    tag(first, dragons);
    tag(third, dragons);
    tag(third, dragons); // the same tag twice on one article (RULE-028 allows it)
    tag(third, training);
    favorite(first, bob.getId());
    favorite(second, bob.getId());
    favorite(second, alice.getId());
    em.clear();
  }

  List<String> slugs(ArticleFilter filter, OffsetLimit page) {
    return articles.findAll(filter, page).stream()
        .filter(a -> a.getSlug().startsWith("al-"))
        .map(Article::getSlug)
        .toList();
  }

  // RULE-045 List without parameters: newest first, no default limit
  @Test
  void allArticlesNewestFirst() {
    assertThat(slugs(ArticleFilter.NONE, null))
        .containsExactly("al-third", "al-second", "al-first");
  }

  // RULE-045 Both offset and limit supplied: that page only
  @Test
  void offsetAndLimitPageTheList() {
    ArticleFilter mine = new ArticleFilter(null, "al_alice", null);
    assertThat(slugs(mine, new OffsetLimit(1, 1))).containsExactly("al-first");
    assertThat(slugs(mine, new OffsetLimit(0, 5))).containsExactly("al-third", "al-first");
    assertThat(slugs(mine, new OffsetLimit(2, 1))).isEmpty();
  }

  // RULE-058 Filter by tag name: exact, each article once even with a repeated tag link
  @Test
  void tagFilterIsExactAndListsEachArticleOnce() {
    assertThat(slugs(new ArticleFilter("al-dragons", null, null), null))
        .containsExactly("al-third", "al-first");
    assertThat(slugs(new ArticleFilter("al-dragons", null, null), new OffsetLimit(0, 1)))
        .containsExactly("al-third");
  }

  // RULE-058 Filter by author username
  @Test
  void authorFilterIsExact() {
    assertThat(slugs(new ArticleFilter(null, "al_bob", null), null)).containsExactly("al-second");
  }

  // RULE-058 favorited filter, alone and combined
  @Test
  void favoritedFilterAndCombinations() {
    assertThat(slugs(new ArticleFilter(null, null, "al_bob"), null))
        .containsExactly("al-second", "al-first");
    assertThat(slugs(new ArticleFilter(null, null, "al_alice"), null)).containsExactly("al-second");
    assertThat(slugs(new ArticleFilter("al-dragons", null, "al_bob"), null))
        .containsExactly("al-first");
    assertThat(slugs(new ArticleFilter(null, "al_alice", "al_bob"), null))
        .containsExactly("al-first");
  }

  // RULE-058 Partial value does not match
  @Test
  void partialValuesMatchNothing() {
    assertThat(slugs(new ArticleFilter("al-drag", null, null), null)).isEmpty();
    assertThat(slugs(new ArticleFilter(null, "al_ali", null), null)).isEmpty();
    assertThat(slugs(new ArticleFilter(null, null, "AL_BOB"), null)).isEmpty();
  }

  // RULE-044 feed: articles whose author follows the user, newest first
  @Test
  void feedListsArticlesOfAuthorsWhoFollowTheUser() {
    follows.add(alice.getId(), bob.getId()); // alice follows bob
    assertThat(articles.findByAuthorFollowing(bob.getId()))
        .extracting(Article::getSlug)
        .containsExactly("al-third", "al-first");
    assertThat(articles.findByAuthorFollowing(alice.getId())).isEmpty();
  }

  // RULE-029 / RULE-030 at the storage level: one articles_users row per favorite
  @Test
  void addAndRemoveFavoriteWriteArticlesUsersRows() {
    Article article = articles.findFirstBySlug("al-third").orElseThrow();
    articles.addFavorite(article, bob);
    assertThat(rows(third, bob.getId())).isEqualTo(1);
    articles.removeFavorite(article, bob);
    articles.removeFavorite(article, bob);
    assertThat(rows(third, bob.getId())).isZero();
  }

  int rows(long articleId, long userId) {
    return jdbc.queryForObject(
        "SELECT count(*) FROM articles_users WHERE article_id = ? AND user_id = ?",
        Integer.class,
        articleId,
        userId);
  }
}
