package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.Article;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleFilter;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.CommentRepository;
import io.conduit.core.repository.FollowRepository;
import io.conduit.core.repository.TagRepository;
import io.conduit.core.service.ArticleDetails;
import io.conduit.core.service.ArticleService;
import io.conduit.core.service.CommentDetails;
import io.conduit.core.service.CommentService;
import io.conduit.persistence.jpa.ArticleJpaRepository;
import io.conduit.persistence.jpa.UserJpaRepository;
import jakarta.persistence.EntityManager;
import java.util.ArrayList;
import java.util.List;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestPropertySource;

/**
 * The architecture's no-N+1 rule for the article representation: authors, tags, favorite counts and
 * the viewer's favorites of any number of articles load in a fixed number of queries.
 */
@PersistenceTest
@TestPropertySource(properties = "spring.jpa.properties.hibernate.generate_statistics=true")
class ArticleDetailsQueryCountTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired ArticleRepository articles;
  @Autowired TagRepository tags;
  @Autowired ArticleJpaRepository jpa;
  @Autowired UserJpaRepository users;
  @Autowired EntityManager em;
  @Autowired FollowRepository follows;
  @Autowired CommentRepository comments;

  @Test
  void detailsOfManyArticlesUseABoundedNumberOfQueries() {
    List<Long> ids = new ArrayList<>();
    User viewer = users.findById(Rows.user(jdbc, "adq_v", "adq_v@example.com")).orElseThrow();
    for (int i = 0; i < 6; i++) {
      User author =
          users.findById(Rows.user(jdbc, "adq_" + i, "adq_" + i + "@example.com")).orElseThrow();
      Article article = articles.save(new Article(author, "Q " + i, "q-" + i, "d", "b"));
      article.getTags().add(tags.save(new Tag("adq-tag-" + i)));
      articles.save(article);
      jdbc.update(
          "INSERT INTO articles_users (article_id, user_id) VALUES (?, ?)",
          article.getId(),
          viewer.getId());
      ids.add(article.getId());
    }
    em.clear();
    Statistics stats = em.getEntityManagerFactory().unwrap(SessionFactory.class).getStatistics();
    stats.clear();

    List<Article> page = jpa.findAllById(ids);
    List<ArticleDetails> details = new ArticleService(articles, tags).details(page, viewer);
    details.forEach(d -> d.author().getUsername());

    assertThat(details)
        .hasSize(6)
        .allSatisfy(
            d -> {
              assertThat(d.favoritesCount()).isEqualTo(1);
              assertThat(d.favorited()).isTrue();
              assertThat(d.tagList()).hasSize(1);
            });
    // page + batched authors + batched tags + favorite counts + viewer's favorites
    assertThat(stats.getPrepareStatementCount()).isLessThanOrEqualTo(5);
  }

  /** Six articles by six authors, each tagged and favorited by the viewer, who all follow it. */
  User seed() {
    User viewer = users.findById(Rows.user(jdbc, "adl_v", "adl_v@example.com")).orElseThrow();
    Tag tag = tags.save(new Tag("adl-tag"));
    for (int i = 0; i < 6; i++) {
      User author =
          users.findById(Rows.user(jdbc, "adl_" + i, "adl_" + i + "@example.com")).orElseThrow();
      Article article = articles.save(new Article(author, "L " + i, "l-" + i, "d", "b"));
      article.getTags().add(tag);
      articles.save(article);
      jdbc.update(
          "INSERT INTO articles_users (article_id, user_id) VALUES (?, ?)",
          article.getId(),
          viewer.getId());
      follows.add(author.getId(), viewer.getId());
    }
    em.clear();
    return viewer;
  }

  Statistics statistics() {
    Statistics stats = em.getEntityManagerFactory().unwrap(SessionFactory.class).getStatistics();
    stats.clear();
    return stats;
  }

  @Test
  void theFilteredPagedListUsesABoundedNumberOfQueries() {
    seed();
    Statistics stats = statistics();

    List<ArticleDetails> list =
        new ArticleService(articles, tags).list(new ArticleFilter("adl-tag", null, "adl_v"), 0, 5);

    assertThat(list).hasSize(5);
    list.forEach(d -> assertThat(d.author().getUsername()).startsWith("adl_"));
    assertThat(list).allSatisfy(d -> assertThat(d.tagList()).containsExactly("adl-tag"));
    assertThat(list).allSatisfy(d -> assertThat(d.favoritesCount()).isEqualTo(1));
    // page with authors + total count (Pageable) + batched tags + favorite counts
    assertThat(stats.getPrepareStatementCount()).isLessThanOrEqualTo(4);
  }

  @Test
  void theUnpagedListAndTheFeedUseABoundedNumberOfQueries() {
    User viewer = seed();
    ArticleService service = new ArticleService(articles, tags);

    Statistics stats = statistics();
    List<ArticleDetails> all = service.list(ArticleFilter.NONE, null, null);
    all.forEach(d -> d.author().getUsername());
    assertThat(all.size()).isGreaterThanOrEqualTo(6);
    // articles with authors + batched tags + favorite counts
    assertThat(stats.getPrepareStatementCount()).isLessThanOrEqualTo(3);

    em.clear();
    stats = statistics();
    List<ArticleDetails> feed = service.feed(viewer);
    feed.forEach(d -> d.author().getUsername());
    assertThat(feed).hasSize(6);
    assertThat(stats.getPrepareStatementCount()).isLessThanOrEqualTo(3);
  }

  @Test
  void theCommentListUsesOneQuery() {
    User viewer = seed();
    Article article = articles.findFirstBySlug("l-0").orElseThrow();
    Rows.comment(jdbc, article.getId(), viewer.getId(), "by the viewer");
    for (Long author :
        jdbc.queryForList("SELECT id FROM users WHERE username LIKE 'adl\\_%'", Long.class)) {
      Rows.comment(jdbc, article.getId(), author, "by " + author);
    }
    em.clear();
    Statistics stats = statistics();

    List<CommentDetails> list = new CommentService(articles, comments, follows).list("l-0");
    list.forEach(d -> d.author().getUsername());

    assertThat(list.size()).isGreaterThanOrEqualTo(5);
    // article lookup + comments with authors
    assertThat(stats.getPrepareStatementCount()).isLessThanOrEqualTo(2);
  }
}
