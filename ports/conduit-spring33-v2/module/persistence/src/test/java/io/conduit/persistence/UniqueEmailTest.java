package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;

/** RULE-009: the unique index on users.email rejects a duplicate. */
@PersistenceTest
class UniqueEmailTest {

  @Autowired JdbcTemplate jdbc;

  @Test
  void duplicateEmailIsRejectedByTheUniqueIndex() {
    Rows.user(jdbc, "mail_a", "same@example.com");

    assertThatThrownBy(() -> Rows.user(jdbc, "mail_b", "same@example.com"))
        .isInstanceOf(DuplicateKeyException.class)
        .hasMessageContaining("index_users_on_email");
  }
}
