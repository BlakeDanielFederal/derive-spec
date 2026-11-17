package io.conduit.core.service;

import io.conduit.core.error.ValidationErrors;
import io.conduit.core.model.User;
import io.conduit.core.repository.UserRepository;
import jakarta.transaction.Transactional;

/** User rules: required fields, create-time uniqueness (RULE-006) and digest-only storage. */
public class UserService {

  private final UserRepository users;
  private final PasswordEncoder passwordEncoder;

  public UserService(UserRepository users, PasswordEncoder passwordEncoder) {
    this.users = users;
    this.passwordEncoder = passwordEncoder;
  }

  /**
   * Creates a user. Username, email and password must not be blank; email and username must not
   * belong to another user yet (exact, case-sensitive match; no format rules, as in legacy).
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
        new User(request.username(), request.email(), passwordEncoder.encode(request.password())));
  }
}
