package io.conduit.core.error;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** A domain validation failure: field name to the messages for that field. */
public class ValidationException extends RuntimeException {

  private static final long serialVersionUID = 1L;

  private final transient Map<String, List<String>> errors;

  public ValidationException(Map<String, List<String>> errors) {
    super("validation failed: " + errors.keySet());
    this.errors = Collections.unmodifiableMap(new LinkedHashMap<>(errors));
  }

  public Map<String, List<String>> getErrors() {
    return errors;
  }
}
