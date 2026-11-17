package io.conduit.api.error;

/** The legacy login failure body: {@code {"error":"Unauthorized"}} (singular key, RULE-005). */
public record LoginErrorResponse(String error) {

  public static final LoginErrorResponse UNAUTHORIZED = new LoginErrorResponse("Unauthorized");
}
