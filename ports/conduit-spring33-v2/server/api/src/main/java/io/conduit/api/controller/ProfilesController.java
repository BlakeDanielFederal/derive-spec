package io.conduit.api.controller;

import io.conduit.api.response.ProfileResponse;
import io.conduit.core.model.User;
import io.conduit.core.service.ProfileService;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Profiles by username (RULE-025, RULE-035): show is public (see PublicEndpoints), follow and
 * unfollow need a token and answer the follow status after the change.
 */
@RestController
@RequestMapping("/api/profiles/{username}")
public class ProfilesController {

  private final ProfileService profiles;

  public ProfilesController(ProfileService profiles) {
    this.profiles = profiles;
  }

  @GetMapping
  public ProfileResponse show(@PathVariable String username) {
    return ProfileResponse.of(profiles.view(username));
  }

  @PostMapping("/follow")
  public ProfileResponse follow(@AuthenticationPrincipal User user, @PathVariable String username) {
    return ProfileResponse.of(profiles.follow(user, username));
  }

  @DeleteMapping("/follow")
  public ProfileResponse unfollow(
      @AuthenticationPrincipal User user, @PathVariable String username) {
    return ProfileResponse.of(profiles.unfollow(user, username));
  }
}
