package io.conduit.api.request;

/** {@code POST /api/auth/login}: email and password at the top level, no envelope (RULE-005). */
public record LoginRequest(String email, String password) {

  @Override
  public String toString() {
    return "LoginRequest[email=" + email + ", password=<redacted>]";
  }
}
