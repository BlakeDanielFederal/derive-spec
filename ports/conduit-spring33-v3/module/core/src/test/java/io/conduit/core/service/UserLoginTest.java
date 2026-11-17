package io.conduit.core.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.error.InvalidCredentialsException;
import io.conduit.core.model.User;
import io.conduit.core.testing.InMemoryUserRepository;
import io.conduit.core.testing.PlainTextPasswordEncoder;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

/** RULE-005: login by exact, case-sensitive email and password; one failure for every miss. */
class UserLoginTest {

  private final InMemoryUserRepository users = new InMemoryUserRepository();
  private final UserService service = new UserService(users, new PlainTextPasswordEncoder());
  private User registered;

  @BeforeEach
  void registerOne() {
    registered = service.register(new NewUser("jo", "jo@example.com", "pw-jo"));
  }

  @Test
  void matchingEmailAndPassword_returnsTheUser() {
    assertThat(service.login("jo@example.com", "pw-jo")).isSameAs(registered);
  }

  @ParameterizedTest(name = "{0}")
  @CsvSource(
      delimiter = '|',
      nullValues = "NULL",
      value = {
        "wrong password          | jo@example.com     | wrong",
        "unknown email           | nobody@example.com | pw-jo",
        "email differing in case | JO@example.com     | pw-jo",
        "missing email           | NULL               | pw-jo",
        "missing password        | jo@example.com     | NULL",
        "blank password          | jo@example.com     | ''",
      })
  void anyMismatch_isTheSameInvalidCredentialsFailure(String why, String email, String pw) {
    assertThatThrownBy(() -> service.login(email, pw))
        .isExactlyInstanceOf(InvalidCredentialsException.class);
  }

  @Test
  void findById_findsAnExistingUserOnly() {
    assertThat(service.findById(registered.getId())).containsSame(registered);
    assertThat(service.findById(registered.getId() + 1)).isEmpty();
    assertThat(service.findById(null)).isEmpty();
  }
}
