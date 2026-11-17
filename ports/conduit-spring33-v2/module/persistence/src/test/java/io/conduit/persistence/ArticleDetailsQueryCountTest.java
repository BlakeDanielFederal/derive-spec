package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.Article;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.TagRepository;
import io.conduit.core.service.ArticleDetails;
import io.conduit.core.service.ArticleService;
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
}
