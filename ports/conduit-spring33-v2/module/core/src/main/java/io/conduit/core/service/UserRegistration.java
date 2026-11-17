package io.conduit.core.service;

/**
 * The data needed to create a user. {@code passwordConfirmation} is optional: when it is null no
 * confirmation check is made.
 */
public record UserRegistration(
    String username,
    String email,
    String password,
    String passwordConfirmation,
    String image,
    String bio) {

  public UserRegistration(String username, String email, String password) {
    this(username, email, password, null, null, null);
  }
}
