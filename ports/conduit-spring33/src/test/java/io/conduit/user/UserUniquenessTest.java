package io.conduit.user;

import io.conduit.common.RecordInvalidException;
import io.conduit.support.PostgresIntegrationTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowableOfType;

/** RULE-010: Email and username unique on registration (app/models/user.rb:8). */
class UserUniquenessTest extends PostgresIntegrationTest {

    @Autowired
    UserService userService;

    @Test
    void duplicateEmailOnRegistrationIsRejected() {
        userService.create(new User("jake", "jake@example.com", "secret"));
        RecordInvalidException ex = catchThrowableOfType(
                () -> userService.create(new User("other", "jake@example.com", "secret")),
                RecordInvalidException.class);
        assertThat(ex).isNotNull();
        assertThat(ex.getErrors().on("email")).containsExactly("has already been taken");
        assertThat(ex.getErrors().on("username")).isEmpty();
        assertThat(count("users")).isOne();
    }

    @Test
    void duplicateUsernameOnRegistrationIsRejected() {
        userService.create(new User("jake", "jake@example.com", "secret"));
        RecordInvalidException ex = catchThrowableOfType(
                () -> userService.create(new User("jake", "other@example.com", "secret")),
                RecordInvalidException.class);
        assertThat(ex).isNotNull();
        assertThat(ex.getErrors().on("username")).containsExactly("has already been taken");
        assertThat(count("users")).isOne();
    }

    @Test
    void bothDuplicatesReportEmailBeforeUsername() {
        userService.create(new User("jake", "jake@example.com", "secret"));
        RecordInvalidException ex = catchThrowableOfType(
                () -> userService.create(new User("jake", "jake@example.com", "secret")),
                RecordInvalidException.class);
        assertThat(ex.getErrors().asMap().keySet()).containsExactly("email", "username");
    }

    @Test
    void uniquenessIsCaseSensitiveLikeLegacy() {
        // Observed on legacy: "UPDPROBE9"/"UpdProbe9@x.io" registered next to "updprobe9"/"updprobe9@x.io".
        userService.create(new User("jake", "jake@example.com", "secret"));
        userService.create(new User("JAKE", "Jake@Example.com", "secret"));
        assertThat(count("users")).isEqualTo(2);
    }
}
