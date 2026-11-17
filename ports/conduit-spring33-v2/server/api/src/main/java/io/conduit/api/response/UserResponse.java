package io.conduit.api.response;

import io.conduit.core.model.User;

/** {@code {"user": {...}}}: registration and the current-user endpoints. */
public record UserResponse(UserView user) {

  public static UserResponse of(User user) {
    return new UserResponse(UserView.of(user));
  }
}
