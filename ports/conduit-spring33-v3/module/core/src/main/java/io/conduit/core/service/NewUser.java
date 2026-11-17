package io.conduit.core.service;

/**
 * A registration request (RULE-038): username, email and password are required, image and bio are
 * optional. The plain password lives only here, long enough to be validated and digested; it is
 * never part of the entity (RULE-029).
 */
public record NewUser(String username, String email, String password, String image, String bio) {

  /** A registration without image and bio. */
  public NewUser(String username, String email, String password) {
    this(username, email, password, null, null);
  }

  @Override
  public String toString() {
    return "NewUser[username=" + username + ", email=" + email + ", password=<redacted>]";
  }
}
