package io.conduit.api.error;

import io.conduit.core.error.ValidationException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

/**
 * Maps domain exceptions to the legacy status codes and JSON shapes. Spring MVC's own exceptions
 * (unknown route, bad method, unreadable body) keep their standard handling via the base class.
 * Feature changes add their mappings here (not-found per route, authorization, ...).
 */
@RestControllerAdvice
public class ApiExceptionHandler extends ResponseEntityExceptionHandler {

  private static final Logger log = LoggerFactory.getLogger(ApiExceptionHandler.class);

  /** Validation failures: 422 with a field -> messages map. */
  @ExceptionHandler(ValidationException.class)
  ResponseEntity<ErrorResponse> validation(ValidationException e) {
    return ResponseEntity.unprocessableEntity().body(new ErrorResponse(e.getErrors()));
  }

  /** Anything unexpected: 500 with a generic body. */
  @ExceptionHandler(Exception.class)
  ResponseEntity<ErrorResponse> unexpected(Exception e) {
    log.error("unhandled exception", e);
    return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
        .body(new ErrorResponse("Internal Server Error"));
  }
}
