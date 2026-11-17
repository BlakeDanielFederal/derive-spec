package io.conduit.api.response;

import io.conduit.core.model.User;

/** The public user representation (RULE-050): email, username, bio and image only. */
public record UserView(String email, String username, String bio, String image) {

  public static UserView of(User user) {
    return new UserView(user.getEmail(), user.getUsername(), user.getBio(), user.getImage());
  }
}
