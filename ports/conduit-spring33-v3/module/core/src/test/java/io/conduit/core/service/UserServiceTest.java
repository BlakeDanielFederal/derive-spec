package io.conduit.core.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.error.ValidationException;
import io.conduit.core.model.User;
import io.conduit.core.testing.InMemoryUserRepository;
import io.conduit.core.testing.PlainTextPasswordEncoder;
import java.lang.reflect.Field;
import java.util.Arrays;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

/** RULE-006 (required fields, create-only uniqueness) and RULE-029 (digest only). */
class UserServiceTest {

  private final InMemoryUserRepository users = new InMemoryUserRepository();
  private final UserService service = new UserService(users, new PlainTextPasswordEncoder());

  @ParameterizedTest(name = "blank {0}")
  @CsvSource(
      delimiter = '|',
      value = {
        "username | ''       | jo@example.com | pw",
        "email    | jo       | '   '          | pw",
        "password | jo       | jo@example.com | ''",
        "username | NULL     | jo@example.com | pw",
      },
      nullValues = "NULL")
  void blankRequiredField_isRejected(String field, String username, String email, String pw) {
    assertThatThrownBy(() -> service.register(new NewUser(username, email, pw)))
        .isInstanceOfSatisfying(
            ValidationException.class, e -> assertThat(e.errors()).containsKey(field));
    assertThat(users.all()).isEmpty();
  }

  @Test
  void duplicateEmailOnCreate_isRejected() {
    service.register(new NewUser("jo", "jo@example.com", "pw"));

    assertThatThrownBy(() -> service.register(new NewUser("other", "jo@example.com", "pw")))
        .isInstanceOfSatisfying(
            ValidationException.class, e -> assertThat(e.errors()).containsOnlyKeys("email"));
    assertThat(users.all()).hasSize(1);
  }

  @Test
  void duplicateUsernameOnCreate_isRejected() {
    service.register(new NewUser("jo", "jo@example.com", "pw"));

    assertThatThrownBy(() -> service.register(new NewUser("jo", "other@example.com", "pw")))
        .isInstanceOfSatisfying(
            ValidationException.class, e -> assertThat(e.errors()).containsOnlyKeys("username"));
  }

  @Test
  void uniquenessIsCaseSensitiveAndHasNoFormatRules() {
    service.register(new NewUser("jo", "jo@example.com", "pw"));

    User other = service.register(new NewUser("Jo", "JO@example.com", "pw"));
    User odd = service.register(new NewUser("x y", "not-an-email", "p"));

    assertThat(other.getId()).isNotNull();
    assertThat(odd.getEmail()).isEqualTo("not-an-email");
  }

  @Test
  void registrationStoresADigest_notThePassword() {
    User user = service.register(new NewUser("jo", "jo@example.com", "s3cret"));

    assertThat(user.getPasswordDigest()).isEqualTo("digest:s3cret").isNotEqualTo("s3cret");
    assertThat(Arrays.stream(User.class.getDeclaredFields()).map(Field::getName))
        .doesNotContain("password");
  }

  @Test
  void imageAndBioAreOptional() {
    User user = service.register(new NewUser("jo", "jo@example.com", "pw"));

    assertThat(user.getImage()).isNull();
    assertThat(user.getBio()).isNull();
  }
}
