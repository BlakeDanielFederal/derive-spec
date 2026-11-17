package io.conduit.core.error;

/** The current user tried to change a record they do not own (RULE-004, RULE-019). */
public class NotOwnerException extends RuntimeException {

  private static final long serialVersionUID = 1L;

  public NotOwnerException() {
    super("not the owner");
  }
}
