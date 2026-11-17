package io.conduit.api.error;

import io.conduit.core.error.NotFoundException;
import io.conduit.core.error.NotOwnerException;
import io.conduit.core.error.UnsupportedArticleInputException;
import io.conduit.core.error.ValidationException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.AuthenticationException;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

/**
 * Maps exceptions to the legacy status codes and JSON shapes. Spring MVC's own exceptions (unknown
 * route, unreadable body, missing request envelope) keep their standard handling via the base
 * class, except an unsupported method, which legacy answers like an unknown route (404).
 */
@RestControllerAdvice
public class ApiExceptionHandler extends ResponseEntityExceptionHandler {

  private static final Logger log = LoggerFactory.getLogger(ApiExceptionHandler.class);

  /** Validation failures: 422 with {@code {"errors": {field: [messages]}}}. */
  @ExceptionHandler(ValidationException.class)
  ResponseEntity<ErrorResponse> validation(ValidationException e) {
    return ResponseEntity.unprocessableEntity().body(new ErrorResponse(e.getErrors()));
  }

  /** Failed login: 401 {@code {"error":"Unauthorized"}}. */
  @ExceptionHandler(LoginFailedException.class)
  ResponseEntity<LoginErrorResponse> loginFailed(LoginFailedException e) {
    return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body(LoginErrorResponse.UNAUTHORIZED);
  }

  /**
   * Spring Security exceptions raised inside a handler: the legacy 401 {@code
   * {"errors":"Unauthorized"}}. Legacy has no 403; a refused caller always gets this 401.
   */
  @ExceptionHandler({AuthenticationException.class, AccessDeniedException.class})
  ResponseEntity<ErrorResponse> unauthorized(RuntimeException e) {
    return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body(ErrorResponse.UNAUTHORIZED);
  }

  /**
   * A record changed by someone who does not own it (RULE-004, RULE-019): legacy answers the same
   * 401 {@code {"errors":"Unauthorized"}} as a missing token, not 403.
   */
  @ExceptionHandler(NotOwnerException.class)
  ResponseEntity<ErrorResponse> notOwner(NotOwnerException e) {
    return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body(ErrorResponse.UNAUTHORIZED);
  }

  /**
   * An unknown username (profiles) or slug (article show, update, delete). Legacy has no not-found
   * handling on these routes and answers a server error; the status is kept as the contract (an
   * open question in the changes' design.md), the body is the generic 500 one.
   */
  @ExceptionHandler(NotFoundException.class)
  ResponseEntity<ErrorResponse> notFound(NotFoundException e) {
    log.debug("lookup failed: {}", e.getMessage());
    return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
        .body(new ErrorResponse("Internal Server Error"));
  }

  /**
   * A create without {@code tagList} or an update carrying one: legacy answers a server error and
   * the port keeps that status until the open question is answered (article-authoring design).
   */
  @ExceptionHandler(UnsupportedArticleInputException.class)
  ResponseEntity<ErrorResponse> unsupportedArticleInput(UnsupportedArticleInputException e) {
    log.debug("unsupported article input: {}", e.getMessage());
    return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
        .body(new ErrorResponse("Internal Server Error"));
  }

  /** A known path with an unrouted method (e.g. PATCH /api/user): legacy answers 404. */
  @Override
  protected ResponseEntity<Object> handleHttpRequestMethodNotSupported(
      HttpRequestMethodNotSupportedException ex,
      HttpHeaders headers,
      HttpStatusCode status,
      WebRequest request) {
    return handleExceptionInternal(ex, null, new HttpHeaders(), HttpStatus.NOT_FOUND, request);
  }

  /** Anything unexpected: 500 with a generic body. */
  @ExceptionHandler(Exception.class)
  ResponseEntity<ErrorResponse> unexpected(Exception e) {
    log.error("unhandled exception", e);
    return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
        .body(new ErrorResponse("Internal Server Error"));
  }
}
