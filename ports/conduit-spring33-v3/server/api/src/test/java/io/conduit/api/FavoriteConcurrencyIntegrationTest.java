package io.conduit.api;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.repository.UserRepository;
import io.conduit.core.service.ArticleDraft;
import io.conduit.core.service.ArticleService;
import io.conduit.persistence.testing.PostgresTest;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

/**
 * derive-article-favorites task 1.4: concurrent favorites of one article by one user, each in its
 * own committed transaction, leave exactly one {@code articles_users} row. The join table has no
 * unique pair (legacy schema, RULE-023), so the service serializes favorites of an article with a
 * row lock on the article.
 */
@SpringBootTest
@ActiveProfiles("test")
class FavoriteConcurrencyIntegrationTest extends PostgresTest {

  private static final int CALLERS = 8;
  private static final int ROUNDS = 5;

  @Autowired ArticleService articles;
  @Autowired UserRepository users;
  @Autowired JdbcTemplate jdbc;

  @BeforeEach
  @AfterEach
  void clean() {
    String mine = "(select id from articles where title like 'FConc%')";
    jdbc.update("delete from articles_tags where article_id in " + mine);
    jdbc.update("delete from articles_users where article_id in " + mine);
    jdbc.update("delete from articles where title like 'FConc%'");
    jdbc.update("delete from users where username like 'fconc%'");
  }

  @Test
  void concurrentFavoritesBySameUser_leaveExactlyOneRow() throws Exception {
    User author = users.save(new User("fconca", "fconca@example.com", "digest"));
    User fan = users.save(new User("fconcb", "fconcb@example.com", "digest"));
    ExecutorService pool = Executors.newFixedThreadPool(CALLERS);
    try {
      for (int round = 0; round < ROUNDS; round++) {
        Article article =
            articles.create(author, new ArticleDraft("FConc " + round, "d", "b", List.of()));
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> calls = new ArrayList<>();
        for (int i = 0; i < CALLERS; i++) {
          calls.add(
              pool.submit(
                  () -> {
                    start.await();
                    return articles.favorite(fan, article.getSlug());
                  }));
        }
        start.countDown();
        for (Future<?> call : calls) {
          call.get();
        }

        assertThat(
                jdbc.queryForObject(
                    "select count(*) from articles_users where article_id = ? and user_id = ?",
                    Integer.class,
                    article.getId(),
                    fan.getId()))
            .as("rows after round %d", round)
            .isEqualTo(1);
      }
    } finally {
      pool.shutdownNow();
    }
  }
}
