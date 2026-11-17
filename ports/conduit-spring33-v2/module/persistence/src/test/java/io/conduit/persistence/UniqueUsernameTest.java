package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;

/** RULE-008: the unique index on users.username rejects a duplicate; matching is exact. */
@PersistenceTest
class UniqueUsernameTest {

  @Autowired JdbcTemplate jdbc;

  @Test
  void duplicateUsernameIsRejectedByTheUniqueIndex() {
    Rows.user(jdbc, "dup_name", "dup1@example.com");

    assertThatThrownBy(() -> Rows.user(jdbc, "dup_name", "dup2@example.com"))
        .isInstanceOf(DuplicateKeyException.class)
        .hasMessageContaining("index_users_on_username");
  }

  @Test
  void matchingIsExact() {
    Rows.user(jdbc, "CaseName", "case1@example.com");
    Rows.user(jdbc, "casename", "case2@example.com");

    assertThat(
            jdbc.queryForObject(
                "SELECT count(*) FROM users WHERE lower(username) = 'casename'", Long.class))
        .isEqualTo(2);
  }
}
