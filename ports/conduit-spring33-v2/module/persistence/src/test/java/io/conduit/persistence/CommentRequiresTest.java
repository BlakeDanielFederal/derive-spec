package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.model.Article;
import io.conduit.core.model.Comment;
import io.conduit.core.model.User;
import io.conduit.persistence.jpa.ArticleJpaRepository;
import io.conduit.persistence.jpa.CommentJpaRepository;
import io.conduit.persistence.jpa.UserJpaRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;

/** RULE-018: a comment requires an existing article and an existing author; body is nullable. */
@PersistenceTest
class CommentRequiresTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired UserJpaRepository users;
  @Autowired ArticleJpaRepository articles;
  @Autowired CommentJpaRepository comments;

  @Test
  void nullArticleIsRejected() {
    long user = Rows.user(jdbc, "cr_u1", "cr_u1@example.com");
    assertThatThrownBy(() -> Rows.comment(jdbc, null, user, "x"))
        .isInstanceOf(DataIntegrityViolationException.class)
        .hasMessageContaining("article_id");
  }

  @Test
  void nullAuthorIsRejected() {
    long user = Rows.user(jdbc, "cr_u2", "cr_u2@example.com");
    long article = Rows.article(jdbc, user, "cr-a2");
    assertThatThrownBy(() -> Rows.comment(jdbc, article, null, "x"))
        .isInstanceOf(DataIntegrityViolationException.class)
        .hasMessageContaining("user_id");
  }

  @Test
  void missingArticleOrAuthorIsRejectedByTheForeignKeys() {
    long user = Rows.user(jdbc, "cr_u3", "cr_u3@example.com");
    assertThatThrownBy(() -> Rows.comment(jdbc, 987654321L, user, "x"))
        .isInstanceOf(DataIntegrityViolationException.class)
        .hasMessageContaining("foreign key");
  }

  @Test
  void nullBodyIsAcceptedAtTheDatabaseLevel() {
    long user = Rows.user(jdbc, "cr_u4", "cr_u4@example.com");
    long article = Rows.article(jdbc, user, "cr-a4");
    long id = Rows.comment(jdbc, article, user, null);
    assertThat(jdbc.queryForObject("SELECT body FROM comments WHERE id = ?", String.class, id))
        .isNull();
  }

  @Test
  void commentIsStoredThroughJpa() {
    User user = users.saveAndFlush(new User("cr_u5", "cr_u5@example.com", "digest"));
    Article article = articles.saveAndFlush(new Article(user, "T", "t", "d", "b"));
    Comment saved = comments.saveAndFlush(new Comment(article, user, "nice"));

    assertThat(
            jdbc.queryForMap(
                "SELECT article_id, user_id, body FROM comments WHERE id = ?", saved.getId()))
        .containsEntry("article_id", article.getId())
        .containsEntry("user_id", user.getId())
        .containsEntry("body", "nice");
  }
}
