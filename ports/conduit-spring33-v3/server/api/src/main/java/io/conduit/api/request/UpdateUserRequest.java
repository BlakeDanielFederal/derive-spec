package io.conduit.api.request;

import io.conduit.core.service.UserChanges;
import jakarta.validation.Valid;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotNull;
import java.util.Optional;
import java.util.stream.Stream;
import org.openapitools.jackson.nullable.JsonNullable;

/**
 * {@code PUT /api/user}: {@code {"user": {username?, email?, image?, bio?, password}}}. Only the
 * fields sent change; a field sent as {@code null} is set to null. The password rule lives in the
 * domain (422). A missing or empty user payload fails validation (400).
 */
public record UpdateUserRequest(@NotNull @Valid Params user) {

  public record Params(
      JsonNullable<String> username,
      JsonNullable<String> email,
      JsonNullable<String> image,
      JsonNullable<String> bio,
      String password) {

    @AssertTrue(message = "the user payload is empty")
    public boolean isGiven() {
      return password != null
          || Stream.of(username, email, image, bio).anyMatch(f -> f != null && f.isPresent());
    }

    public UserChanges toChanges() {
      return new UserChanges(given(username), given(email), given(image), given(bio), password);
    }

    /** Null when the field was not sent; else the sent value, empty for an explicit null. */
    private static Optional<String> given(JsonNullable<String> field) {
      return field == null || !field.isPresent() ? null : Optional.ofNullable(field.get());
    }

    @Override
    public String toString() {
      return "Params[username=" + username + ", email=" + email + ", password=<redacted>]";
    }
  }
}
