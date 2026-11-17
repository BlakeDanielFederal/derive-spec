package io.conduit.core.error;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** A domain validation failure: each invalid field with its messages. Maps to HTTP 422. */
public class ValidationException extends RuntimeException {

  private static final long serialVersionUID = 1L;

  private final transient Map<String, List<String>> errors;

  public ValidationException(Map<String, List<String>> errors) {
    super("Validation failed: " + errors.keySet());
    Map<String, List<String>> copy = new LinkedHashMap<>();
    errors.forEach((field, messages) -> copy.put(field, List.copyOf(messages)));
    this.errors = Collections.unmodifiableMap(copy);
  }

  public static ValidationException of(String field, String message) {
    return new ValidationException(Map.of(field, List.of(message)));
  }

  /** Field name to messages, in the order the checks ran. */
  public Map<String, List<String>> errors() {
    return errors;
  }
}
