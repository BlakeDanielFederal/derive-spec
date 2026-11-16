package io.conduit.user;

import io.conduit.support.PostgresIntegrationTest;
import io.conduit.support.SqlStates;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowable;

/** RULE-011: unique index on users.email (db/schema.rb:70). */
class UserEmailUniqueIndexTest extends PostgresIntegrationTest {

    @Autowired
    UserRepository users;

    @Test
    void duplicateEmailWrittenDirectlyIsRejectedByUniqueIndex() {
        users.saveAndFlush(new User("first", "same@example.com", null));
        Throwable thrown = catchThrowable(() -> users.saveAndFlush(new User("second", "same@example.com", null)));
        assertThat(thrown).isInstanceOf(DataIntegrityViolationException.class);
        assertThat(SqlStates.of(thrown)).isEqualTo(SqlStates.UNIQUE_VIOLATION);
        assertThat(SqlStates.message(thrown)).contains("index_users_on_email");
    }

    @Test
    void duplicateEmailOnUpdateIsRejectedByUniqueIndex() {
        users.saveAndFlush(new User("first", "first@example.com", null));
        User second = users.saveAndFlush(new User("second", "second@example.com", null));
        second.setEmail("first@example.com");
        Throwable thrown = catchThrowable(() -> users.saveAndFlush(second));
        assertThat(SqlStates.of(thrown)).isEqualTo(SqlStates.UNIQUE_VIOLATION);
    }

    @Test
    void nullEmailsAreAllowedAtStorageLevel() {
        users.saveAndFlush(new User("first", null, null));
        users.saveAndFlush(new User("second", null, null));
        assertThat(count("users")).isEqualTo(2);
    }
}
