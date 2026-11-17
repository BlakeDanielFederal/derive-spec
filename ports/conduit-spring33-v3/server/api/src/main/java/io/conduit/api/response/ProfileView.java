package io.conduit.api.response;

import io.conduit.core.service.Profile;

/** A profile (RULE-037): username, bio, image (nulls included) and following. */
public record ProfileView(String username, String bio, String image, boolean following) {

  public static ProfileView of(Profile profile) {
    return new ProfileView(
        profile.user().getUsername(),
        profile.user().getBio(),
        profile.user().getImage(),
        profile.following());
  }
}
