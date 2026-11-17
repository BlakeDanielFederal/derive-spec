package io.conduit.core.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.error.ValidationException;
import io.conduit.core.model.User;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

/** RULE-007: username, email and password are required; a supplied confirmation must match. */
class UserValidationTest {

  /** Reversible fake hash: enough to prove the service stores the encoder's output only. */
  static final PasswordEncoder FAKE_ENCODER =
      new PasswordEncoder() {
        @Override
        public String encode(String raw) {
          return "hashed:" + new StringBuilder(raw).reverse();
        }

        @Override
        public boolean matches(String raw, String digest) {
          return encode(raw).equals(digest);
        }
      };

  InMemoryUserRepository users;
  UserService service;

  @BeforeEach
  void setUp() {
    users = new InMemoryUserRepository();
    service = new UserService(users, FAKE_ENCODER);
  }

  @ParameterizedTest(name = "blank {0} is rejected")
  @CsvSource({
    "username, '', a@example.com, secret",
    "username, '   ', a@example.com, secret",
    "email, alice, '', secret",
    "password, alice, a@example.com, ''",
  })
  void blankRequiredFieldIsRejected(String field, String username, String email, String password) {
    assertThatThrownBy(() -> service.register(new UserRegistration(username, email, password)))
        .isInstanceOfSatisfying(
            ValidationException.class, e -> assertThat(e.getErrors()).containsKey(field));
    assertThat(users.saved).isEmpty();
  }

  @Test
  void nullRequiredFieldsAreAllReported() {
    assertThatThrownBy(() -> service.register(new UserRegistration(null, null, null)))
        .isInstanceOfSatisfying(
            ValidationException.class,
            e -> assertThat(e.getErrors()).containsKeys("username", "email", "password"));
    assertThat(users.saved).isEmpty();
  }

  @Test
  void mismatchedPasswordConfirmationIsRejected() {
    UserRegistration registration =
        new UserRegistration("alice", "a@example.com", "secret", "other", null, null);

    assertThatThrownBy(() -> service.register(registration))
        .isInstanceOfSatisfying(
            ValidationException.class,
            e -> assertThat(e.getErrors()).containsKey("password_confirmation"));
    assertThat(users.saved).isEmpty();
  }

  @Test
  void matchingConfirmationIsAccepted() {
    User user =
        service.register(
            new UserRegistration("alice", "a@example.com", "secret", "secret", null, null));

    assertThat(user.getUsername()).isEqualTo("alice");
  }

  @Test
  void validUserIsSavedWithHashedPasswordOnly() {
    User user = service.register(new UserRegistration("alice", "a@example.com", "secret"));

    assertThat(users.saved).containsExactly(user);
    assertThat(user.getUsername()).isEqualTo("alice");
    assertThat(user.getEmail()).isEqualTo("a@example.com");
    assertThat(user.getPasswordDigest()).isNotEqualTo("secret").isEqualTo("hashed:terces");
    assertThat(FAKE_ENCODER.matches("secret", user.getPasswordDigest())).isTrue();
  }

  @Test
  void duplicateUsernameOrEmailIsRejectedOnCreate() {
    service.register(new UserRegistration("alice", "a@example.com", "secret"));

    assertThatThrownBy(
            () -> service.register(new UserRegistration("alice", "b@example.com", "secret")))
        .isInstanceOfSatisfying(
            ValidationException.class, e -> assertThat(e.getErrors()).containsKey("username"));
    assertThatThrownBy(
            () -> service.register(new UserRegistration("bob", "a@example.com", "secret")))
        .isInstanceOfSatisfying(
            ValidationException.class, e -> assertThat(e.getErrors()).containsKey("email"));
  }
}
