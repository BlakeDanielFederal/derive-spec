package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.persistence.jpa.ArticleJpaRepository;
import io.conduit.persistence.jpa.UserJpaRepository;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;

/** RULE-038: favoriting stores an articles_users row; both columns required, no timestamps. */
@PersistenceTest
class ArticlesUsersTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired UserJpaRepository users;
  @Autowired ArticleJpaRepository articles;

  @Test
  void linkingAUserToAnArticleStoresTheRow() {
    User author = users.saveAndFlush(new User("au_a", "au_a@example.com", "digest"));
    User fan = users.saveAndFlush(new User("au_f", "au_f@example.com", "digest"));
    Article article = articles.saveAndFlush(new Article(author, "T", "t", "d", "b"));

    article.getFavoritedBy().add(fan);
    articles.saveAndFlush(article);

    assertThat(
            jdbc.queryForList(
                "SELECT article_id, user_id FROM articles_users WHERE article_id = ?",
                article.getId()))
        .containsExactly(Map.of("article_id", article.getId(), "user_id", fan.getId()));
  }

  @Test
  void nullArticleIsRejected() {
    assertThatThrownBy(
            () -> jdbc.update("INSERT INTO articles_users (article_id, user_id) VALUES (NULL, 1)"))
        .isInstanceOf(DataIntegrityViolationException.class);
  }

  @Test
  void nullUserIsRejected() {
    assertThatThrownBy(
            () -> jdbc.update("INSERT INTO articles_users (article_id, user_id) VALUES (1, NULL)"))
        .isInstanceOf(DataIntegrityViolationException.class);
  }

  @Test
  void tableHasOnlyTheTwoColumnsAndACompositeIndex() {
    assertThat(Rows.columns(jdbc, "articles_users")).containsExactly("article_id", "user_id");
    assertThat(
            jdbc.queryForList(
                "SELECT indexname FROM pg_indexes WHERE tablename = 'articles_users'",
                String.class))
        .contains("index_articles_users_on_article_id_and_user_id");
  }
}
