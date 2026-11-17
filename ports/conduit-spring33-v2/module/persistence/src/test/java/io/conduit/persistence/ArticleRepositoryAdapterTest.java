package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.Article;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.TagRepository;
import io.conduit.persistence.jpa.UserJpaRepository;
import jakarta.persistence.EntityManager;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

/** The article and tag ports against PostgreSQL (RULE-056, RULE-057, RULE-028, RULE-019). */
@PersistenceTest
class ArticleRepositoryAdapterTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired ArticleRepository articles;
  @Autowired TagRepository tags;
  @Autowired UserJpaRepository users;
  @Autowired EntityManager em;

  User author(String name) {
    return users.findById(Rows.user(jdbc, name, name + "@example.com")).orElseThrow();
  }

  // RULE-056 Two articles with the same slug
  @Test
  void storageAcceptsTwoArticlesWithTheSameSlug() {
    User u = author("ara_a");
    Article first = articles.save(new Article(u, "Same Slug", "same-slug", "d", "b"));
    Article second = articles.save(new Article(u, "Same, Slug", "same-slug", "d", "b"));

    assertThat(
            jdbc.queryForObject(
                "SELECT count(*) FROM articles WHERE slug = 'same-slug'", Long.class))
        .isEqualTo(2L);
    // RULE-057: a shared slug finds the oldest article, with its author loaded
    em.clear();
    Article found = articles.findFirstBySlug("same-slug").orElseThrow();
    assertThat(found.getId()).isEqualTo(first.getId()).isLessThan(second.getId());
    assertThat(found.getAuthor().getUsername()).isEqualTo("ara_a");
    assertThat(articles.findFirstBySlug("no-such-slug")).isEmpty();
  }

  @Test
  void titleExistenceIsCaseSensitive() {
    User u = author("ara_t");
    articles.save(new Article(u, "Exact Title", "exact-title", "d", "b"));
    assertThat(articles.existsByTitle("Exact Title")).isTrue();
    assertThat(articles.existsByTitle("exact title")).isFalse();
  }

  // RULE-028: tags are found by name or stored; links keep repeats
  @Test
  void tagLinksAreStoredInOrderWithRepeats() {
    User u = author("ara_g");
    Tag x = tags.save(new Tag("ara-x"));
    Tag y = tags.save(new Tag("ara-y"));
    assertThat(tags.findByName("ara-x")).containsSame(x);
    assertThat(tags.findByName("ara-none")).isEmpty();

    Article article = articles.save(new Article(u, "Tagged", "tagged", "d", "b"));
    article.getTags().addAll(List.of(x, y, x));
    articles.save(article);

    assertThat(
            jdbc.queryForList(
                "SELECT tag_id FROM articles_tags WHERE article_id = ?",
                Long.class,
                article.getId()))
        .containsExactlyInAnyOrder(x.getId(), y.getId(), x.getId());
    assertThat(article.getCreatedAt()).isNotNull();
  }

  @Test
  void favoriteCountsAndTheViewersFavoritesComeInOneQueryEach() {
    User a = author("ara_fa");
    User b = author("ara_fb");
    Article one = articles.save(new Article(a, "One", "one", "d", "b"));
    Article two = articles.save(new Article(a, "Two", "two", "d", "b"));
    jdbc.update(
        "INSERT INTO articles_users (article_id, user_id) VALUES (?, ?)", one.getId(), a.getId());
    jdbc.update(
        "INSERT INTO articles_users (article_id, user_id) VALUES (?, ?)", one.getId(), b.getId());

    Map<Long, Long> counts = articles.countFavorites(List.of(one.getId(), two.getId()));
    assertThat(counts).containsEntry(one.getId(), 2L).doesNotContainKey(two.getId());
    assertThat(articles.favoritedBy(b.getId(), List.of(one.getId(), two.getId())))
        .containsExactly(one.getId());
  }

  // RULE-019: delete removes the article and its links
  @Test
  void deleteRemovesTheArticleWithItsLinks() {
    User u = author("ara_d");
    Tag t = tags.save(new Tag("ara-d"));
    Article article = articles.save(new Article(u, "Gone", "gone", "d", "b"));
    article.getTags().add(t);
    articles.save(article);
    jdbc.update(
        "INSERT INTO articles_users (article_id, user_id) VALUES (?, ?)",
        article.getId(),
        u.getId());
    em.clear();

    articles.delete(articles.findFirstBySlug("gone").orElseThrow());

    assertThat(jdbc.queryForObject("SELECT count(*) FROM articles WHERE slug = 'gone'", Long.class))
        .isZero();
    assertThat(
            jdbc.queryForObject(
                "SELECT count(*) FROM articles_tags WHERE article_id = ?",
                Long.class,
                article.getId()))
        .isZero();
    assertThat(
            jdbc.queryForObject(
                "SELECT count(*) FROM articles_users WHERE article_id = ?",
                Long.class,
                article.getId()))
        .isZero();
    assertThat(jdbc.queryForObject("SELECT count(*) FROM tags WHERE name = 'ara-d'", Long.class))
        .isOne();
  }
}
