package io.conduit.api.response;

import io.conduit.core.model.User;

/** Login success: the public user fields and the token, not wrapped (legacy contract). */
public record LoginResponse(String email, String username, String bio, String image, String token) {

  public static LoginResponse of(User user, String token) {
    return new LoginResponse(
        user.getEmail(), user.getUsername(), user.getBio(), user.getImage(), token);
  }
}
