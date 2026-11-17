package io.conduit.core.error;

/**
 * A lookup by a public key (username, slug) found nothing. The status it answers is the legacy one
 * for the route, chosen by the server module's exception advice.
 */
public class NotFoundException extends RuntimeException {

  private static final long serialVersionUID = 1L;

  public NotFoundException(String what) {
    super(what + " not found");
  }
}
