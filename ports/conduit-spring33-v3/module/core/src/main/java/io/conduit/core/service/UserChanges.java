package io.conduit.core.service;

import java.util.Optional;

/**
 * An update of the current user's own account (RULE-016).
 *
 * <p>Each profile field has three states: {@code null} means the field was not given and stays
 * unchanged; {@link Optional#empty()} means it was given as null; a present value is the new value.
 * The password is required on every update (legacy contract, pending SME confirmation).
 */
public record UserChanges(
    Optional<String> username,
    Optional<String> email,
    Optional<String> image,
    Optional<String> bio,
    String password) {

  /** No profile field changes yet, with the given password. */
  public static UserChanges withPassword(String password) {
    return new UserChanges(null, null, null, null, password);
  }

  public UserChanges username(String value) {
    return new UserChanges(Optional.ofNullable(value), email, image, bio, password);
  }

  public UserChanges email(String value) {
    return new UserChanges(username, Optional.ofNullable(value), image, bio, password);
  }

  public UserChanges image(Optional<String> value) {
    return new UserChanges(username, email, value, bio, password);
  }

  public UserChanges bio(Optional<String> value) {
    return new UserChanges(username, email, image, value, password);
  }

  @Override
  public String toString() {
    return "UserChanges[username="
        + username
        + ", email="
        + email
        + ", image="
        + image
        + ", bio="
        + bio
        + ", password=<redacted>]";
  }
}
