package io.conduit.core.service;

import static io.conduit.core.service.UserValidationTest.FAKE_ENCODER;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.error.ValidationException;
import io.conduit.core.model.User;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

/** RULE-005 credential check and RULE-026 self-update rules, against in-memory fakes. */
class LoginAndUpdateTest {

  InMemoryUserRepository users;
  UserService service;
  User alice;

  @BeforeEach
  void setUp() {
    users = new InMemoryUserRepository();
    service = new UserService(users, FAKE_ENCODER);
    alice = service.register(new UserRegistration("alice", "alice@example.com", "secret"));
  }

  @Test
  void validCredentialsAuthenticate() {
    assertThat(service.authenticate("alice@example.com", "secret")).contains(alice);
  }

  @Test
  void wrongPasswordAndUnknownEmailAreBothEmpty() {
    assertThat(service.authenticate("alice@example.com", "wrong")).isEmpty();
    assertThat(service.authenticate("nobody@example.com", "secret")).isEmpty();
    assertThat(service.authenticate(null, null)).isEmpty();
  }

  @Test
  void updateWithPasswordChangesOnlySuppliedFields() {
    User other = service.register(new UserRegistration("bob", "bob@example.com", "pw"));

    User updated =
        service.update(alice.getId(), new UserUpdate("alice2", null, "secret2", null, "new bio"));

    assertThat(updated).isSameAs(alice);
    assertThat(alice.getUsername()).isEqualTo("alice2");
    assertThat(alice.getEmail()).isEqualTo("alice@example.com");
    assertThat(alice.getBio()).isEqualTo("new bio");
    assertThat(service.authenticate("alice@example.com", "secret2")).contains(alice);
    assertThat(other.getUsername()).isEqualTo("bob");
    assertThat(other.getBio()).isNull();
  }

  @Test
  void updateWithoutPasswordIsRejected() {
    assertThatThrownBy(
            () -> service.update(alice.getId(), new UserUpdate(null, null, null, null, "b")))
        .isInstanceOfSatisfying(
            ValidationException.class, e -> assertThat(e.getErrors()).containsOnlyKeys("password"));
    assertThat(alice.getBio()).isNull();
  }

  @Test
  void updateToBlankUsernameIsRejected() {
    assertThatThrownBy(
            () -> service.update(alice.getId(), new UserUpdate("", null, "secret", null, null)))
        .isInstanceOfSatisfying(
            ValidationException.class, e -> assertThat(e.getErrors()).containsOnlyKeys("username"));
    assertThat(alice.getUsername()).isEqualTo("alice");
  }

  @Test
  void updateDoesNotRecheckUniqueness() {
    service.register(new UserRegistration("bob", "bob@example.com", "pw"));
    // RULE-016: uniqueness is a create-time rule; on update only the database index applies.
    service.update(alice.getId(), new UserUpdate("bob", null, "secret", null, null));
    assertThat(alice.getUsername()).isEqualTo("bob");
  }

  @Test
  void passwordLongerThan72BytesIsRejected() {
    String longPassword = "x".repeat(73);
    assertThatThrownBy(
            () -> service.register(new UserRegistration("carol", "c@example.com", longPassword)))
        .isInstanceOfSatisfying(
            ValidationException.class, e -> assertThat(e.getErrors()).containsOnlyKeys("password"));
  }
}
