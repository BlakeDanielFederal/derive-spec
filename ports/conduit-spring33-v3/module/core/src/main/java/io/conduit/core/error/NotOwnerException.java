package io.conduit.core.error;

/** The current user does not own the resource they tried to change (RULE-030). Maps to 401. */
public class NotOwnerException extends RuntimeException {

  private static final long serialVersionUID = 1L;

  public NotOwnerException() {
    super("Only the owner may change this resource");
  }
}
