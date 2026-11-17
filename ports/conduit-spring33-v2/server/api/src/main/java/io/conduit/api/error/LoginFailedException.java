package io.conduit.api.error;

/** Login with an unknown email or a wrong password (RULE-005); both answer the same 401. */
public class LoginFailedException extends RuntimeException {

  private static final long serialVersionUID = 1L;

  public LoginFailedException() {
    super("login failed");
  }
}
