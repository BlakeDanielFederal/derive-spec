package io.conduit.core.error;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Collects field errors during one validation pass. */
public final class ValidationErrors {

  public static final String BLANK = "can't be blank";
  public static final String TAKEN = "has already been taken";

  private final Map<String, List<String>> errors = new LinkedHashMap<>();

  public ValidationErrors add(String field, String message) {
    errors.computeIfAbsent(field, f -> new ArrayList<>()).add(message);
    return this;
  }

  /** Records {@link #BLANK} for the field when the value is null, empty or whitespace only. */
  public ValidationErrors requirePresent(String field, String value) {
    if (isBlank(value)) {
      add(field, BLANK);
    }
    return this;
  }

  public boolean hasErrors() {
    return !errors.isEmpty();
  }

  public void throwIfAny() {
    if (hasErrors()) {
      throw new ValidationException(errors);
    }
  }

  public static boolean isBlank(String value) {
    return value == null || value.isBlank();
  }
}
