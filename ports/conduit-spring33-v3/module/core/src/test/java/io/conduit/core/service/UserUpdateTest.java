package io.conduit.core.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.error.ValidationErrors;
import io.conduit.core.error.ValidationException;
import io.conduit.core.model.User;
import io.conduit.core.testing.InMemoryUserRepository;
import io.conduit.core.testing.PlainTextPasswordEncoder;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

/** RULE-016 (update own profile, password required on every update) and RULE-038 extras. */
class UserUpdateTest {

  private final InMemoryUserRepository users = new InMemoryUserRepository();
  private final UserService service = new UserService(users, new PlainTextPasswordEncoder());
  private User jo;
  private User other;

  @BeforeEach
  void registerTwo() {
    jo = service.register(new NewUser("jo", "jo@example.com", "pw", "http://img/jo", "bio jo"));
    other = service.register(new NewUser("ann", "ann@example.com", "pw"));
  }

  @Test
  void registration_storesImageAndBio() {
    assertThat(jo.getImage()).isEqualTo("http://img/jo");
    assertThat(jo.getBio()).isEqualTo("bio jo");
  }

  @Test
  void givenFieldsChange_absentFieldsStay() {
    User updated =
        service.update(
            jo.getId(), UserChanges.withPassword("pw").username("jo2").bio(Optional.of("new bio")));

    assertThat(updated).isSameAs(jo);
    assertThat(updated.getUsername()).isEqualTo("jo2");
    assertThat(updated.getBio()).isEqualTo("new bio");
    assertThat(updated.getEmail()).isEqualTo("jo@example.com");
    assertThat(updated.getImage()).isEqualTo("http://img/jo");
  }

  @Test
  void imageAndBioGivenAsNull_areCleared() {
    User updated =
        service.update(
            jo.getId(),
            UserChanges.withPassword("pw").image(Optional.empty()).bio(Optional.empty()));

    assertThat(updated.getImage()).isNull();
    assertThat(updated.getBio()).isNull();
  }

  @Test
  void updateWithoutPassword_failsValidation_andChangesNothing() {
    assertThatThrownBy(
            () -> service.update(jo.getId(), UserChanges.withPassword(null).username("jo2")))
        .isInstanceOfSatisfying(
            ValidationException.class,
            e ->
                assertThat(e.errors())
                    .containsExactlyEntriesOf(
                        java.util.Map.of("password", List.of(ValidationErrors.BLANK))));
    assertThat(jo.getUsername()).isEqualTo("jo");
  }

  @Test
  void blankUsernameEmailAndPassword_allReported() {
    UserChanges changes =
        UserChanges.withPassword("").username("").email(" ").image(Optional.of("i"));

    assertThatThrownBy(() -> service.update(jo.getId(), changes))
        .isInstanceOfSatisfying(
            ValidationException.class,
            e -> assertThat(e.errors()).containsOnlyKeys("username", "email", "password"));
    assertThat(jo.getImage()).isEqualTo("http://img/jo");
  }

  @Test
  void usernameGivenAsNull_isBlank() {
    UserChanges changes = new UserChanges(Optional.empty(), null, null, null, "pw");

    assertThatThrownBy(() -> service.update(jo.getId(), changes))
        .isInstanceOfSatisfying(
            ValidationException.class, e -> assertThat(e.errors()).containsOnlyKeys("username"));
  }

  @Test
  void passwordIsReDigested() {
    service.update(jo.getId(), UserChanges.withPassword("new-pw"));

    assertThat(jo.getPasswordDigest()).isEqualTo("digest:new-pw");
    assertThat(service.login("jo@example.com", "new-pw")).isSameAs(jo);
  }

  @Test
  void onlyTheGivenUserChanges() {
    service.update(jo.getId(), UserChanges.withPassword("pw").bio(Optional.of("changed")));

    assertThat(other.getBio()).isNull();
    assertThat(other.getUsername()).isEqualTo("ann");
  }

  @Test
  void updateDoesNotCheckUniqueness_theStoreDoes() {
    // Legacy validates uniqueness on create only; on update the unique index decides.
    User updated = service.update(jo.getId(), UserChanges.withPassword("pw").username("ann"));

    assertThat(updated.getUsername()).isEqualTo("ann");
  }
}
