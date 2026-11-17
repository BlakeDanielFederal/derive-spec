package io.conduit.api.controller;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.ApiWebMvcTest;
import io.conduit.api.WebTestDomain;
import io.conduit.api.security.TokenService;
import io.conduit.core.model.User;
import io.conduit.core.service.NewUser;
import io.conduit.core.service.UserService;
import io.conduit.core.testing.InMemoryFollowRepository;
import io.conduit.core.testing.InMemoryUserRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

/** RULE-037 (profile show, follow and unfollow endpoints), RULE-021 and RULE-022 over HTTP. */
@ApiWebMvcTest(controllers = ProfilesController.class)
@Import(WebTestDomain.class)
class ProfilesControllerTest {

  private static final String ANN_FOLLOWING =
      "{\"profile\":{\"username\":\"ann\",\"bio\":\"bio ann\",\"image\":\"http://img/ann\","
          + "\"following\":%s}}";

  @Autowired MockMvc mvc;
  @Autowired InMemoryUserRepository userRows;
  @Autowired InMemoryFollowRepository follows;
  @Autowired UserService users;
  @Autowired TokenService tokens;

  private User jo;
  private User ann;
  private String joAuth;

  @BeforeEach
  void users() {
    userRows.clear();
    follows.clear();
    jo = users.register(new NewUser("jo", "jo@example.com", "pw"));
    ann = users.register(new NewUser("ann", "ann@example.com", "pw", "http://img/ann", "bio ann"));
    joAuth = "Bearer " + tokens.issue(jo);
  }

  @Test
  void viewAProfile_isOpenAndReportsFollowingFalse() throws Exception {
    mvc.perform(get("/api/profiles/ann"))
        .andExpect(status().isOk())
        .andExpect(content().json(ANN_FOLLOWING.formatted(false), true));
  }

  @Test
  void viewAProfileAsAnAuthenticatedFollower_stillReportsFollowingFalse() throws Exception {
    mvc.perform(post("/api/profiles/ann/follow").header("Authorization", joAuth))
        .andExpect(status().isOk());

    mvc.perform(get("/api/profiles/ann").header("Authorization", joAuth))
        .andExpect(status().isOk())
        .andExpect(content().json(ANN_FOLLOWING.formatted(false), true));
    // The open route does not read the header at all, so a bad token is no error either.
    mvc.perform(get("/api/profiles/ann").header("Authorization", "Bearer garbage"))
        .andExpect(status().isOk());
  }

  @Test
  void followThroughTheProfileEndpoint_reportsFollowingTrue_idempotently() throws Exception {
    for (int i = 0; i < 2; i++) {
      mvc.perform(post("/api/profiles/ann/follow").header("Authorization", joAuth))
          .andExpect(status().isOk())
          .andExpect(content().json(ANN_FOLLOWING.formatted(true), true));
    }
    assertThat(follows.all()).hasSize(1);
    assertThat(follows.exists(jo.getId(), ann.getId())).isTrue();
  }

  @Test
  void unfollowThroughTheProfileEndpoint_reportsFollowingFalse_idempotently() throws Exception {
    mvc.perform(post("/api/profiles/ann/follow").header("Authorization", joAuth));
    for (int i = 0; i < 2; i++) {
      mvc.perform(delete("/api/profiles/ann/follow").header("Authorization", joAuth))
          .andExpect(status().isOk())
          .andExpect(content().json(ANN_FOLLOWING.formatted(false), true));
    }
    assertThat(follows.all()).isEmpty();
  }

  @Test
  void followAndUnfollowWithoutAToken_are401() throws Exception {
    mvc.perform(post("/api/profiles/ann/follow"))
        .andExpect(status().isUnauthorized())
        .andExpect(content().json("{\"errors\":\"Unauthorized\"}", true));
    mvc.perform(delete("/api/profiles/ann/follow").header("Authorization", "Bearer garbage"))
        .andExpect(status().isUnauthorized());
  }

  /** Legacy answers an unknown username with a server error (open question; not a decision). */
  @Test
  void characterisation_unknownUsername_isAServerErrorAsInLegacy() throws Exception {
    mvc.perform(get("/api/profiles/nobody")).andExpect(status().isInternalServerError());
    mvc.perform(post("/api/profiles/nobody/follow").header("Authorization", joAuth))
        .andExpect(status().isInternalServerError());
    mvc.perform(post("/api/profiles/nobody/follow")).andExpect(status().isUnauthorized());
  }
}
