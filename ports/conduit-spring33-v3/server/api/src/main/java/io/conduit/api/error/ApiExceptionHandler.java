package io.conduit.api.error;

import io.conduit.core.error.InvalidCredentialsException;
import io.conduit.core.error.ValidationException;
import java.util.List;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.ErrorResponse;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

/**
 * The single mapping from exceptions to the legacy status codes and JSON shapes.
 *
 * <ul>
 *   <li>domain validation failure: 422 with a field to messages map (registration wraps it in
 *       {@code errors}, see {@code UsersController});
 *   <li>failed login: 401 {@code {"error":"Unauthorized"}};
 *   <li>a request body without the required envelope ({@code @Valid} failure): 400;
 *   <li>unknown route or unknown method on a known route: 404 (legacy's router answers both);
 *   <li>unreadable request body: 400;
 *   <li>any other framework error keeps its own status;
 *   <li>anything unexpected: 500 with a generic body.
 * </ul>
 *
 * Message text is ours; the contract compares statuses and field shapes only.
 */
@RestControllerAdvice
public class ApiExceptionHandler {

  private static final Logger LOG = LoggerFactory.getLogger(ApiExceptionHandler.class);

  @ExceptionHandler(ValidationException.class)
  ResponseEntity<Map<String, List<String>>> validation(ValidationException e) {
    return ResponseEntity.unprocessableEntity().body(e.errors());
  }

  @ExceptionHandler(InvalidCredentialsException.class)
  ResponseEntity<Map<String, Object>> loginFailed(InvalidCredentialsException e) {
    return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body(ErrorBodies.loginFailed());
  }

  @ExceptionHandler(HttpRequestMethodNotSupportedException.class)
  ResponseEntity<Map<String, Object>> methodNotRouted(HttpRequestMethodNotSupportedException e) {
    return status(HttpStatus.NOT_FOUND);
  }

  @ExceptionHandler(HttpMessageNotReadableException.class)
  ResponseEntity<Map<String, Object>> unreadable(HttpMessageNotReadableException e) {
    return status(HttpStatus.BAD_REQUEST);
  }

  @ExceptionHandler(Exception.class)
  ResponseEntity<Map<String, Object>> unexpected(Exception e) {
    if (e instanceof ErrorResponse framework) {
      // Spring MVC's own errors (no route, unsupported media type, ...) keep their status.
      HttpStatus status = HttpStatus.resolve(framework.getStatusCode().value());
      if (status != null && status.is4xxClientError()) {
        return status(status);
      }
    }
    LOG.error("Unhandled exception", e);
    return status(HttpStatus.INTERNAL_SERVER_ERROR);
  }

  private static ResponseEntity<Map<String, Object>> status(HttpStatus status) {
    return ResponseEntity.status(status).body(ErrorBodies.generic(status));
  }
}
