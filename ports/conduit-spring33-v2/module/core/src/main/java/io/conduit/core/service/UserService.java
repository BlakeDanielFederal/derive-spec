package io.conduit.core.service;

import io.conduit.core.error.ValidationException;
import io.conduit.core.model.User;
import io.conduit.core.repository.UserRepository;
import jakarta.transaction.Transactional;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * User rules: username, email and password are required on every save; a supplied password
 * confirmation must match; username and email are unique on create (RULE-016: case-sensitive and
 * not re-checked on update, where only the database unique indexes apply); only a one-way digest of
 * the password is stored; login accepts an existing email with its password.
 */
public class UserService {

  static final String BLANK = "can't be blank";
  static final String TAKEN = "has already been taken";
  static final String CONFIRMATION_MISMATCH = "doesn't match Password";
  static final String TOO_LONG = "is too long (maximum is 72 bytes)";

  /** BCrypt reads at most 72 bytes of a password; longer ones are refused, not truncated. */
  static final int MAX_PASSWORD_BYTES = 72;

  private final UserRepository users;
  private final PasswordEncoder passwordEncoder;

  public UserService(UserRepository users, PasswordEncoder passwordEncoder) {
    this.users = users;
    this.passwordEncoder = passwordEncoder;
  }

  /** Validates and stores a new user; throws {@link ValidationException} when a rule fails. */
  @Transactional
  public User register(UserRegistration registration) {
    Map<String, List<String>> errors = new LinkedHashMap<>();
    requirePresent(errors, "username", registration.username());
    requirePresent(errors, "email", registration.email());
    checkPassword(errors, registration.password());
    if (registration.passwordConfirmation() != null
        && !registration.passwordConfirmation().equals(registration.password())) {
      add(errors, "password_confirmation", CONFIRMATION_MISMATCH);
    }
    if (!isBlank(registration.email()) && users.existsByEmail(registration.email())) {
      add(errors, "email", TAKEN);
    }
    if (!isBlank(registration.username()) && users.existsByUsername(registration.username())) {
      add(errors, "username", TAKEN);
    }
    if (!errors.isEmpty()) {
      throw new ValidationException(errors);
    }

    User user =
        new User(
            registration.username(),
            registration.email(),
            passwordEncoder.encode(registration.password()));
    user.setImage(registration.image());
    user.setBio(registration.bio());
    return users.save(user);
  }

  /**
   * The user with this email when the password matches; empty for an unknown email or a wrong
   * password alike (RULE-005).
   */
  public Optional<User> authenticate(String email, String password) {
    if (email == null || password == null) {
      return Optional.empty();
    }
    return users
        .findByEmail(email)
        .filter(user -> passwordEncoder.matches(password, user.getPasswordDigest()));
  }

  public Optional<User> findById(Long id) {
    return users.findById(id);
  }

  /**
   * Applies an update to the given user's own account (RULE-026). Supplied fields replace the
   * stored ones; the password is required on every update and re-digested. Throws {@link
   * ValidationException} when a rule fails, leaving the account unchanged.
   */
  @Transactional
  public User update(Long userId, UserUpdate update) {
    User user =
        users
            .findById(userId)
            .orElseThrow(() -> new IllegalStateException("current user " + userId + " not found"));
    String username = update.username() != null ? update.username() : user.getUsername();
    String email = update.email() != null ? update.email() : user.getEmail();

    Map<String, List<String>> errors = new LinkedHashMap<>();
    requirePresent(errors, "username", username);
    requirePresent(errors, "email", email);
    checkPassword(errors, update.password());
    if (!errors.isEmpty()) {
      throw new ValidationException(errors);
    }

    user.setUsername(username);
    user.setEmail(email);
    user.setPasswordDigest(passwordEncoder.encode(update.password()));
    if (update.image() != null) {
      user.setImage(update.image());
    }
    if (update.bio() != null) {
      user.setBio(update.bio());
    }
    return users.save(user);
  }

  private static void checkPassword(Map<String, List<String>> errors, String password) {
    if (isBlank(password)) {
      add(errors, "password", BLANK);
    } else if (password.getBytes(StandardCharsets.UTF_8).length > MAX_PASSWORD_BYTES) {
      add(errors, "password", TOO_LONG);
    }
  }

  private static void requirePresent(Map<String, List<String>> errors, String field, String value) {
    if (isBlank(value)) {
      add(errors, field, BLANK);
    }
  }

  private static void add(Map<String, List<String>> errors, String field, String message) {
    errors.computeIfAbsent(field, k -> new ArrayList<>()).add(message);
  }

  private static boolean isBlank(String value) {
    return value == null || value.isBlank();
  }
}
