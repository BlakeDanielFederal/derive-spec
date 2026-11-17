package io.conduit.api.response;

import io.conduit.core.model.User;

/** {@code {"user": {...}}}: sign-up, current user and update (RULE-038, RULE-043, RULE-016). */
public record UserResponse(UserView user) {

  public static UserResponse of(User user) {
    return new UserResponse(UserView.of(user));
  }
}
