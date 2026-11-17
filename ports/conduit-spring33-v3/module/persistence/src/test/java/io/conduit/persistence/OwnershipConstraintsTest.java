package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.dao.DataIntegrityViolationException;

/** RULE-013: articles and comments reference existing rows; join tables have no foreign keys. */
class OwnershipConstraintsTest extends JpaTestBase {

  @Test
  void articleWithUnknownUser_isRejected() {
    assertThatThrownBy(() -> insertArticle(-1, "orphan"))
        .isInstanceOf(DataIntegrityViolationException.class);
  }

  @Test
  void commentWithUnknownArticle_isRejected() {
    long user = insertUser("r013", "r013@example.com");

    assertThatThrownBy(
            () ->
                jdbc.update(
                    "insert into comments (body, article_id, user_id, created_at, updated_at)"
                        + " values ('c', -1, ?, now(), now())",
                    user))
        .isInstanceOf(DataIntegrityViolationException.class);
  }

  @Test
  void commentWithEmptyUserReference_isRejected() {
    long user = insertUser("r013", "r013@example.com");
    long article = insertArticle(user, "r013 article");

    assertThatThrownBy(
            () ->
                jdbc.update(
                    "insert into comments (body, article_id, user_id, created_at, updated_at)"
                        + " values ('c', ?, null, now(), now())",
                    article))
        .isInstanceOf(DataIntegrityViolationException.class);
  }

  @Test
  void foreignKeysExistOnlyWhereLegacyHasThem() {
    assertThat(foreignKeys("articles"))
        .containsExactly("FOREIGN KEY (user_id) REFERENCES users(id)");
    assertThat(foreignKeys("comments"))
        .containsExactlyInAnyOrder(
            "FOREIGN KEY (article_id) REFERENCES articles(id)",
            "FOREIGN KEY (user_id) REFERENCES users(id)");
    assertThat(foreignKeys("articles_tags")).isEmpty();
    assertThat(foreignKeys("articles_users")).isEmpty();
    assertThat(foreignKeys("followers")).isEmpty();
    assertThat(nullable("articles", "user_id")).isFalse();
  }
}
