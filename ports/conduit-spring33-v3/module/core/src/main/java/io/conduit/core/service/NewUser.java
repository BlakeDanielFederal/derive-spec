package io.conduit.core.service;

/**
 * A registration request. The plain password lives only here, long enough to be validated and
 * digested; it is never part of the entity (RULE-029).
 */
public record NewUser(String username, String email, String password) {

  @Override
  public String toString() {
    return "NewUser[username=" + username + ", email=" + email + ", password=<redacted>]";
  }
}
