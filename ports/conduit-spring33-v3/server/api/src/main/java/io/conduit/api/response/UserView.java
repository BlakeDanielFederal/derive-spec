package io.conduit.api.response;

import io.conduit.core.model.User;

/**
 * The public representation of a user, the only one any endpoint renders (RULE-039): email,
 * username, bio and image, nulls included. Never the id, password or digest.
 */
public record UserView(String email, String username, String bio, String image) {

  public static UserView of(User user) {
    return new UserView(user.getEmail(), user.getUsername(), user.getBio(), user.getImage());
  }
}
