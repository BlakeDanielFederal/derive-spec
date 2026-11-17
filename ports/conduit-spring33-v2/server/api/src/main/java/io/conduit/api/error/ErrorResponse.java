package io.conduit.api.error;

/** The legacy error envelope: {@code {"errors": ...}} (a field map or a message). */
public record ErrorResponse(Object errors) {

  public static final ErrorResponse UNAUTHORIZED = new ErrorResponse("Unauthorized");
}
