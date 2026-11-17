package io.conduit.api.controller;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.security.TokenService;
import io.conduit.api.support.ApiSliceTest;
import io.conduit.api.support.SliceMocks;
import io.conduit.api.support.TestUsers;
import io.conduit.core.error.NotFoundException;
import io.conduit.core.model.User;
import io.conduit.core.service.Profile;
import io.conduit.core.service.ProfileService;
import io.conduit.core.service.UserService;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.web.servlet.MockMvc;

/** RULE-025 responses and RULE-035 routes of the profiles resource. */
@ApiSliceTest
class ProfilesControllerTest extends SliceMocks {

  @Autowired MockMvc mvc;
  @Autowired TokenService tokens;
  @Autowired UserService userService;
  @Autowired ProfileService profileService;

  User alice;
  User bob;
  String token;

  @BeforeEach
  void setUp() {
    alice = TestUsers.user(7, "alice", "alice@example.com");
    bob = TestUsers.user(8, "bob", "bob@example.com");
    bob.setBio("bob bio");
    given(userService.findById(7L)).willReturn(Optional.of(alice));
    token = tokens.issue(7L);
  }

  // RULE-025 View a profile / RULE-035 GET profile route
  @Test
  void getProfileRouteShowsTheProfileWithFollowingFalseAndNeedsNoToken() throws Exception {
    given(profileService.view("bob")).willReturn(new Profile(bob, false));

    mvc.perform(get("/api/profiles/bob"))
        .andExpect(status().isOk())
        .andExpect(
            content()
                .json(
                    "{\"profile\":{\"username\":\"bob\",\"bio\":\"bob bio\",\"image\":null,"
                        + "\"following\":false}}",
                    true));
  }

  @Test
  void showIgnoresAnInvalidToken() throws Exception {
    given(profileService.view("bob")).willReturn(new Profile(bob, false));
    mvc.perform(get("/api/profiles/bob").header("Authorization", "Token not-a-jwt"))
        .andExpect(status().isOk());
  }

  // RULE-025 Follow a profile / RULE-035 POST follow route
  @Test
  void postFollowRouteFollowsAndReportsTheCurrentStatus() throws Exception {
    given(profileService.follow(any(), eq("bob"))).willReturn(new Profile(bob, true));

    mvc.perform(post("/api/profiles/bob/follow").header("Authorization", "Token " + token))
        .andExpect(status().isOk())
        .andExpect(
            content()
                .json(
                    "{\"profile\":{\"username\":\"bob\",\"bio\":\"bob bio\",\"image\":null,"
                        + "\"following\":true}}",
                    true));
    verify(profileService).follow(alice, "bob");
  }

  // RULE-025 Unfollow a profile / RULE-035 DELETE follow route
  @Test
  void deleteFollowRouteUnfollowsAndReportsTheCurrentStatus() throws Exception {
    given(profileService.unfollow(any(), eq("bob"))).willReturn(new Profile(bob, false));

    mvc.perform(delete("/api/profiles/bob/follow").header("Authorization", "Bearer " + token))
        .andExpect(status().isOk())
        .andExpect(
            content()
                .json(
                    "{\"profile\":{\"username\":\"bob\",\"bio\":\"bob bio\",\"image\":null,"
                        + "\"following\":false}}",
                    true));
    verify(profileService).unfollow(alice, "bob");
  }

  @Test
  void followNeedsAToken() throws Exception {
    mvc.perform(post("/api/profiles/bob/follow"))
        .andExpect(status().isUnauthorized())
        .andExpect(content().json("{\"errors\":\"Unauthorized\"}", true));
    mvc.perform(delete("/api/profiles/bob/follow")).andExpect(status().isUnauthorized());
    verify(profileService, never()).follow(any(), any());
  }

  /** Legacy answers an unknown username with a server error (open question in design.md). */
  @Test
  void unknownUsernameAnswers500() throws Exception {
    given(profileService.view("nobody")).willThrow(new NotFoundException("user"));
    given(profileService.follow(any(), eq("nobody"))).willThrow(new NotFoundException("user"));
    mvc.perform(get("/api/profiles/nobody")).andExpect(status().isInternalServerError());
    mvc.perform(post("/api/profiles/nobody/follow").header("Authorization", "Token " + token))
        .andExpect(status().isInternalServerError());
  }

  @Test
  void otherMethodsAreNotRouted() throws Exception {
    mvc.perform(put("/api/profiles/bob").header("Authorization", "Token " + token))
        .andExpect(status().isNotFound());
    mvc.perform(get("/api/profiles/bob/follow").header("Authorization", "Token " + token))
        .andExpect(status().isNotFound());
  }
}
