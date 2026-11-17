package io.conduit.core.service;

import io.conduit.core.error.InvalidCredentialsException;
import io.conduit.core.error.ValidationErrors;
import io.conduit.core.model.User;
import io.conduit.core.repository.UserRepository;
import jakarta.transaction.Transactional;
import java.util.Optional;

/**
 * User rules: registration with required fields and create-time uniqueness (RULE-006, RULE-038),
 * digest-only storage (RULE-029), login (RULE-005) and the update of one's own account (RULE-016).
 */
public class UserService {

  private final UserRepository users;
  private final PasswordEncoder passwordEncoder;

  public UserService(UserRepository users, PasswordEncoder passwordEncoder) {
    this.users = users;
    this.passwordEncoder = passwordEncoder;
  }

  /**
   * Creates a user. Username, email and password must not be blank; email and username must not
   * belong to another user yet (exact, case-sensitive match; no format rules, as in legacy). Image
   * and bio are optional.
   *
   * @throws io.conduit.core.error.ValidationException with the failing fields
   */
  @Transactional
  public User register(NewUser request) {
    ValidationErrors errors =
        new ValidationErrors()
            .requirePresent("username", request.username())
            .requirePresent("email", request.email())
            .requirePresent("password", request.password());
    if (!ValidationErrors.isBlank(request.email()) && users.existsByEmail(request.email())) {
      errors.add("email", ValidationErrors.TAKEN);
    }
    if (!ValidationErrors.isBlank(request.username())
        && users.existsByUsername(request.username())) {
      errors.add("username", ValidationErrors.TAKEN);
    }
    errors.throwIfAny();
    return users.save(
        new User(
            request.username(),
            request.email(),
            passwordEncoder.encode(request.password()),
            request.image(),
            request.bio()));
  }

  /**
   * The user with this exact (case-sensitive) email whose password matches.
   *
   * @throws InvalidCredentialsException for an unknown email and a wrong password alike
   */
  @Transactional
  public User login(String email, String password) {
    Optional<User> user = email == null ? Optional.empty() : users.findByEmail(email);
    return user.filter(u -> passwordEncoder.matches(password, u.getPasswordDigest()))
        .orElseThrow(InvalidCredentialsException::new);
  }

  @Transactional
  public Optional<User> findById(Long id) {
    return id == null ? Optional.empty() : users.findById(id);
  }

  /**
   * Updates the given user's own account. Given profile fields are applied, absent ones stay.
   * Username and email, when given, must not be blank; the password is required on every update and
   * is digested again. Uniqueness is not re-validated here: as in legacy, it is checked on create
   * only, and the store's unique indexes guard updates.
   *
   * @throws io.conduit.core.error.ValidationException with the failing fields; nothing changes
   */
  @Transactional
  public User update(Long userId, UserChanges changes) {
    User user = users.findById(userId).orElseThrow();
    ValidationErrors errors = new ValidationErrors();
    if (changes.username() != null) {
      errors.requirePresent("username", changes.username().orElse(null));
    }
    if (changes.email() != null) {
      errors.requirePresent("email", changes.email().orElse(null));
    }
    // Legacy contract (pending SME): the password must be sent on every update.
    errors.requirePresent("password", changes.password());
    errors.throwIfAny();

    if (changes.username() != null) {
      user.changeUsername(changes.username().get());
    }
    if (changes.email() != null) {
      user.changeEmail(changes.email().get());
    }
    if (changes.image() != null) {
      user.changeImage(changes.image().orElse(null));
    }
    if (changes.bio() != null) {
      user.changeBio(changes.bio().orElse(null));
    }
    user.changePasswordDigest(passwordEncoder.encode(changes.password()));
    return users.save(user);
  }
}
