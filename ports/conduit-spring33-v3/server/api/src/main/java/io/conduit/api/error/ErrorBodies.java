package io.conduit.api.error;

import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;

/**
 * The fixed error bodies of the contract, shared by the exception advice and the security layer.
 */
public final class ErrorBodies {

  private ErrorBodies() {}

  /** Legacy 401 body: {@code {"errors":"Unauthorized"}}. */
  public static Map<String, Object> unauthorized() {
    return Map.of("errors", "Unauthorized");
  }

  /**
   * Legacy failed-login body: {@code {"error":"Unauthorized"}} (singular key, unlike the guard).
   */
  public static Map<String, Object> loginFailed() {
    return Map.of("error", "Unauthorized");
  }

  public static String unauthorizedJson() {
    return "{\"errors\":\"Unauthorized\"}";
  }

  /** Generic body for a status the contract compares by status only (404, 400, 500). */
  public static Map<String, Object> generic(HttpStatus status) {
    return Map.of("status", status.value(), "error", status.getReasonPhrase());
  }

  public static String notFoundJson() {
    return "{\"status\":404,\"error\":\"Not Found\"}";
  }

  public static void write(HttpServletResponse response, HttpStatus status, String json)
      throws IOException {
    response.setStatus(status.value());
    response.setContentType(MediaType.APPLICATION_JSON_VALUE);
    response.getWriter().write(json);
  }
}
