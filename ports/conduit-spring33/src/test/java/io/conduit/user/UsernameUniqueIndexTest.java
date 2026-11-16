package io.conduit.user;

import io.conduit.support.PostgresIntegrationTest;
import io.conduit.support.SqlStates;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowable;

/** RULE-019: unique index on users.username (db/schema.rb:71). */
class UsernameUniqueIndexTest extends PostgresIntegrationTest {

    @Autowired
    UserRepository users;

    @Test
    void duplicateUsernameWrittenDirectlyIsRejectedByUniqueIndex() {
        users.saveAndFlush(new User("same", "first@example.com", null));
        Throwable thrown = catchThrowable(() -> users.saveAndFlush(new User("same", "second@example.com", null)));
        assertThat(thrown).isInstanceOf(DataIntegrityViolationException.class);
        assertThat(SqlStates.of(thrown)).isEqualTo(SqlStates.UNIQUE_VIOLATION);
        assertThat(SqlStates.message(thrown)).contains("index_users_on_username");
    }

    @Test
    void nullUsernamesAreAllowedAtStorageLevel() {
        users.saveAndFlush(new User(null, "first@example.com", null));
        users.saveAndFlush(new User(null, "second@example.com", null));
        assertThat(count("users")).isEqualTo(2);
    }
}
