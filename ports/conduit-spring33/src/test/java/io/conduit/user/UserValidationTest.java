package io.conduit.user;

import io.conduit.common.RecordInvalidException;
import io.conduit.support.PostgresIntegrationTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.catchThrowableOfType;

/** RULE-009: User requires username, email and password (app/models/user.rb:6-7). */
class UserValidationTest extends PostgresIntegrationTest {

    @Autowired
    UserService userService;

    private RecordInvalidException rejected(User user) {
        RecordInvalidException ex = catchThrowableOfType(() -> userService.create(user), RecordInvalidException.class);
        assertThat(ex).as("save must be rejected").isNotNull();
        assertThat(count("users")).isZero();
        return ex;
    }

    @Test
    void missingUsernameIsRejected() {
        RecordInvalidException ex = rejected(new User("", "jake@example.com", "secret"));
        assertThat(ex.getErrors().on("username")).containsExactly("can't be blank");
    }

    @Test
    void missingEmailIsRejected() {
        RecordInvalidException ex = rejected(new User("jake", null, "secret"));
        assertThat(ex.getErrors().on("email")).containsExactly("can't be blank");
    }

    @Test
    void missingPasswordIsRejected() {
        RecordInvalidException ex = rejected(new User("jake", "jake@example.com", "   "));
        assertThat(ex.getErrors().on("password")).containsExactly("can't be blank");
    }

    @Test
    void mismatchedConfirmationIsRejected() {
        User user = new User("jake", "jake@example.com", "secret");
        user.setPasswordConfirmation("different");
        RecordInvalidException ex = rejected(user);
        assertThat(ex.getErrors().on("password_confirmation")).containsExactly("doesn't match Password");
    }

    @Test
    void matchingConfirmationIsAccepted() {
        User user = new User("jake", "jake@example.com", "secret");
        user.setPasswordConfirmation("secret");
        userService.create(user);
        assertThat(count("users")).isOne();
    }

    @Test
    void allBlankReportsErrorsInLegacyOrder() {
        RecordInvalidException ex = rejected(new User("", "", ""));
        // Legacy response observed: {"password":[...],"username":[...],"email":[...]}
        assertThat(ex.getErrors().asMap().keySet()).containsExactly("password", "username", "email");
    }

    @Test
    void passwordLongerThan72CharactersIsRejected() {
        // has_secure_password caps the password at 72 characters (observed on the legacy app).
        RecordInvalidException ex = rejected(new User("jake", "jake@example.com", "a".repeat(73)));
        assertThat(ex.getErrors().on("password")).containsExactly("is too long (maximum is 72 characters)");
        userService.create(new User("jake", "jake@example.com", "a".repeat(72)));
        assertThat(count("users")).isOne();
    }

    @Test
    void updatingALoadedUserWithoutResupplyingThePasswordIsRejected() {
        // Legacy: `validates :password, presence: true` runs on every save, so a profile edit
        // without a password fails (observed: PUT /api/user {"bio":"hi"} -> {"password":["can't be blank"]}).
        Long id = userService.create(new User("jake", "jake@example.com", "secret")).getId();
        User loaded = userService.find(id).orElseThrow();
        loaded.setBio("hi");
        assertThatThrownBy(() -> userService.update(loaded)).isInstanceOf(RecordInvalidException.class);
        assertThat(jdbc.queryForObject("SELECT bio FROM users WHERE id = ?", String.class, id)).isNull();
    }
}
