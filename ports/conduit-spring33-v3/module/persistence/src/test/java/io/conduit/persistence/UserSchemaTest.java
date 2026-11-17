package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.model.User;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataIntegrityViolationException;

/** RULE-014: users and followers schema constraints. */
class UserSchemaTest extends JpaTestBase {

  @Test
  void duplicateUsernameAtTheDataStore_isRejected() {
    insertUser("r014", "r014@example.com");

    assertThatThrownBy(() -> insertUser("r014", "other@example.com"))
        .isInstanceOf(DataIntegrityViolationException.class);
  }

  @Test
  void duplicateEmailAtTheDataStore_isRejected() {
    insertUser("r014", "r014@example.com");

    assertThatThrownBy(() -> insertUser("r014b", "r014@example.com"))
        .isInstanceOf(DataIntegrityViolationException.class);
  }

  @Test
  void uniqueIndexesCarryTheLegacyNames() {
    assertThat(indexes("users"))
        .containsKeys("index_users_on_username", "index_users_on_email")
        .allSatisfy(
            (name, def) -> {
              if (name.startsWith("index_")) {
                assertThat(def).startsWith("CREATE UNIQUE INDEX");
              }
            });
  }

  @Test
  void optionalProfileFields_areStoredEmpty() {
    User user = em.persistFlushFind(new User("r014opt", "r014opt@example.com", "digest"));

    assertThat(user.getImage()).isNull();
    assertThat(user.getBio()).isNull();
    assertThat(nullable("users", "image")).isTrue();
    assertThat(nullable("users", "bio")).isTrue();
    assertThat(columns("users"))
        .containsExactly(
            "id",
            "username",
            "email",
            "password_digest",
            "image",
            "bio",
            "created_at",
            "updated_at");
  }

  @Test
  void followersTable_nullableIdsIndexedIndividuallyWithNoPairConstraint() {
    assertThat(columns("followers")).containsExactly("id", "follower_id", "following_id");
    assertThat(nullable("followers", "follower_id")).isTrue();
    assertThat(nullable("followers", "following_id")).isTrue();
    assertThat(indexes("followers"))
        .containsEntry(
            "index_followers_on_follower_id",
            "CREATE INDEX index_followers_on_follower_id ON public.followers USING btree"
                + " (follower_id)")
        .containsEntry(
            "index_followers_on_following_id",
            "CREATE INDEX index_followers_on_following_id ON public.followers USING btree"
                + " (following_id)")
        .hasSize(3); // the two above and the primary key
    assertThat(foreignKeys("followers")).isEmpty();
  }
}
