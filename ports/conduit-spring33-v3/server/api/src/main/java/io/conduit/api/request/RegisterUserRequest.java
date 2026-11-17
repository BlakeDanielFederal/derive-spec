package io.conduit.api.request;

import io.conduit.core.service.NewUser;
import jakarta.validation.Valid;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotNull;
import java.util.stream.Stream;

/**
 * {@code POST /api/users}: {@code {"user": {username, email, password, image?, bio?}}}. A missing
 * or empty user payload fails validation (400); field rules are the domain's (422).
 */
public record RegisterUserRequest(@NotNull @Valid Params user) {

  public record Params(String username, String email, String password, String image, String bio) {

    @AssertTrue(message = "the user payload is empty")
    public boolean isGiven() {
      return Stream.of(username, email, password, image, bio).anyMatch(v -> v != null);
    }

    public NewUser toNewUser() {
      return new NewUser(username, email, password, image, bio);
    }

    @Override
    public String toString() {
      return "Params[username=" + username + ", email=" + email + ", password=<redacted>]";
    }
  }
}
