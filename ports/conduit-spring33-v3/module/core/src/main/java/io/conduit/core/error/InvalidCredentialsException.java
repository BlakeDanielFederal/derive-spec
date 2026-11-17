package io.conduit.core.error;

/**
 * Login failed: no user has the email, or the password does not match. One exception for both, so a
 * caller cannot tell whether an account exists (RULE-005).
 */
public class InvalidCredentialsException extends RuntimeException {

  private static final long serialVersionUID = 1L;

  public InvalidCredentialsException() {
    super("Invalid email or password");
  }
}
