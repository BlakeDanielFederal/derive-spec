package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;

/**
 * RULE-011: foreign keys articles->users, comments->articles and comments->users, with no cascade;
 * the join and follow tables declare none.
 */
@PersistenceTest
class ReferentialIntegrityTest {

  @Autowired JdbcTemplate jdbc;

  @Test
  void commentReferencingMissingArticleIsRejected() {
    long user = Rows.user(jdbc, "ri_u1", "ri_u1@example.com");
    assertThatThrownBy(() -> Rows.comment(jdbc, 987654321L, user, "x"))
        .isInstanceOf(DataIntegrityViolationException.class)
        .hasMessageContaining("foreign key");
  }

  @Test
  void commentReferencingMissingUserIsRejected() {
    long user = Rows.user(jdbc, "ri_u2", "ri_u2@example.com");
    long article = Rows.article(jdbc, user, "ri-a2");
    assertThatThrownBy(() -> Rows.comment(jdbc, article, 987654321L, "x"))
        .isInstanceOf(DataIntegrityViolationException.class)
        .hasMessageContaining("foreign key");
  }

  @Test
  void deletingAUserWhoStillHasArticlesIsRejected() {
    long user = Rows.user(jdbc, "ri_u3", "ri_u3@example.com");
    Rows.article(jdbc, user, "ri-a3");
    assertThatThrownBy(() -> jdbc.update("DELETE FROM users WHERE id = ?", user))
        .isInstanceOf(DataIntegrityViolationException.class)
        .hasMessageContaining("foreign key");
  }

  @Test
  void deletingAnArticleThatStillHasCommentsIsRejected() {
    long user = Rows.user(jdbc, "ri_u4", "ri_u4@example.com");
    long article = Rows.article(jdbc, user, "ri-a4");
    Rows.comment(jdbc, article, user, "c");
    assertThatThrownBy(() -> jdbc.update("DELETE FROM articles WHERE id = ?", article))
        .isInstanceOf(DataIntegrityViolationException.class)
        .hasMessageContaining("foreign key");
  }

  @Test
  void deletingAUserWhoStillHasCommentsIsRejected() {
    long author = Rows.user(jdbc, "ri_u5", "ri_u5@example.com");
    long commenter = Rows.user(jdbc, "ri_u6", "ri_u6@example.com");
    long article = Rows.article(jdbc, author, "ri-a5");
    Rows.comment(jdbc, article, commenter, "c");
    assertThatThrownBy(() -> jdbc.update("DELETE FROM users WHERE id = ?", commenter))
        .isInstanceOf(DataIntegrityViolationException.class)
        .hasMessageContaining("foreign key");
  }

  @Test
  void foreignKeysHaveNoDeleteActionAndJoinTablesHaveNone() {
    assertThat(
            jdbc.queryForList(
                "SELECT conrelid::regclass::text || '->' || confrelid::regclass::text || ':' || confdeltype::text"
                    + " FROM pg_constraint WHERE contype = 'f' ORDER BY 1",
                String.class))
        .containsExactlyInAnyOrder(
            "articles->users:a", "comments->articles:a", "comments->users:a");
    assertThat(Rows.foreignKeys(jdbc, "articles_tags")).isEmpty();
    assertThat(Rows.foreignKeys(jdbc, "articles_users")).isEmpty();
    assertThat(Rows.foreignKeys(jdbc, "followers")).isEmpty();
  }
}
