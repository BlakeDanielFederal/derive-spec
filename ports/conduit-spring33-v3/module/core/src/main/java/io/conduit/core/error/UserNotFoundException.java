package io.conduit.core.error;

/**
 * No user has the requested username (profile show, follow, unfollow). Legacy has no not-found
 * handling for this lookup and fails the request with a server error (RULE-037 open question); the
 * web layer maps this exception to that status in one place.
 */
public class UserNotFoundException extends RuntimeException {

  private static final long serialVersionUID = 1L;

  public UserNotFoundException(String username) {
    super("No user named " + username);
  }
}
