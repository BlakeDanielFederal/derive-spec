package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.persistence.jpa.ArticleJpaRepository;
import io.conduit.persistence.jpa.UserJpaRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;

/** RULE-010: every article references an existing user (user_id NOT NULL, FK to users). */
@PersistenceTest
class ArticleAuthorTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired UserJpaRepository users;
  @Autowired ArticleJpaRepository articles;

  @Test
  void missingAuthorIsRejected() {
    assertThatThrownBy(() -> Rows.article(jdbc, null, "no-author"))
        .isInstanceOf(DataIntegrityViolationException.class)
        .hasMessageContaining("user_id");
  }

  @Test
  void nonexistentAuthorIsRejectedByTheForeignKey() {
    assertThatThrownBy(() -> Rows.article(jdbc, 987654321L, "ghost-author"))
        .isInstanceOf(DataIntegrityViolationException.class)
        .hasMessageContaining("foreign key");
  }

  @Test
  void articleWithAnExistingAuthorIsStored() {
    User author = users.saveAndFlush(new User("author1", "author1@example.com", "digest"));
    Article saved =
        articles.saveAndFlush(new Article(author, "Title", "title", "desc", "body"));

    assertThat(
            jdbc.queryForObject(
                "SELECT user_id FROM articles WHERE id = ?", Long.class, saved.getId()))
        .isEqualTo(author.getId());
  }
}
