package io.conduit.api.response;

import io.conduit.core.service.Profile;

/** {@code {"profile": {...}}}: profile show, follow and unfollow. */
public record ProfileResponse(ProfileView profile) {

  public static ProfileResponse of(Profile profile) {
    return new ProfileResponse(ProfileView.of(profile));
  }
}
