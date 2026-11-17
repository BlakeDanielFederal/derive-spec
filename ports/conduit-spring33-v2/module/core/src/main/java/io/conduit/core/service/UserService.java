package io.conduit.core.service;

import io.conduit.core.error.ValidationException;
import io.conduit.core.model.User;
import io.conduit.core.repository.UserRepository;
import jakarta.transaction.Transactional;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * User rules of the foundation: username, email and password are required, a supplied password
 * confirmation must match, username and email are unique, and only a one-way digest of the password
 * is stored.
 */
public class UserService {

  static final String BLANK = "can't be blank";
  static final String TAKEN = "has already been taken";
  static final String CONFIRMATION_MISMATCH = "doesn't match Password";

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
    requirePresent(errors, "password", registration.password());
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
