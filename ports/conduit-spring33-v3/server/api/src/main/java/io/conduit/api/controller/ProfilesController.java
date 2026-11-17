package io.conduit.api.controller;

import io.conduit.api.response.ProfileResponse;
import io.conduit.core.model.User;
import io.conduit.core.service.ProfileService;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Profiles (RULE-037): open show, and follow / unfollow for the token's user (RULE-021, RULE-022).
 *
 * <p>API notes (legacy contract, pending SME): show always reports {@code following: false}, even
 * with a valid token, because it does not identify the caller; an unknown username answers 500.
 */
@RestController
public class ProfilesController {

  private final ProfileService profiles;

  public ProfilesController(ProfileService profiles) {
    this.profiles = profiles;
  }

  @GetMapping("/api/profiles/{username}")
  public ProfileResponse show(@PathVariable String username) {
    return ProfileResponse.of(profiles.show(username));
  }

  @PostMapping("/api/profiles/{username}/follow")
  public ProfileResponse follow(
      @AuthenticationPrincipal User current, @PathVariable String username) {
    return ProfileResponse.of(profiles.follow(current, username));
  }

  @DeleteMapping("/api/profiles/{username}/follow")
  public ProfileResponse unfollow(
      @AuthenticationPrincipal User current, @PathVariable String username) {
    return ProfileResponse.of(profiles.unfollow(current, username));
  }
}
