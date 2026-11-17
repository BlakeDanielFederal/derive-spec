package io.conduit.api.controller;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.security.TokenService;
import io.conduit.api.support.ApiSliceTest;
import io.conduit.api.support.SliceMocks;
import io.conduit.api.support.TestUsers;
import io.conduit.core.error.ValidationException;
import io.conduit.core.model.User;
import io.conduit.core.service.TagService;
import io.conduit.core.service.UserRegistration;
import io.conduit.core.service.UserService;
import io.conduit.core.service.UserUpdate;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

/**
 * RULE-027/016 registration, RULE-026 current user, RULE-050 representation, RULE-054/055 routes,
 * RULE-042 bearer enforcement.
 */
@ApiSliceTest
class UsersControllerTest extends SliceMocks {

  static final String UNAUTHORIZED = "{\"errors\":\"Unauthorized\"}";

  @Autowired MockMvc mvc;
  @Autowired TokenService tokens;
  @Autowired UserService userService;
  @Autowired TagService tagService;

  User alice;
  String token;

  @BeforeEach
  void setUp() {
    alice = TestUsers.user(7, "alice", "alice@example.com");
    given(userService.findById(7L)).willReturn(Optional.of(alice));
    token = tokens.issue(7L);
  }

  // --- registration (RULE-027, RULE-016, RULE-050, RULE-054) ---

  @Test
  void registrationReturns201WithThePublicFieldsOnlyAndNoToken() throws Exception {
    User created = TestUsers.user(8, "bob", "bob@example.com");
    created.setBio("b");
    given(userService.register(any())).willReturn(created);

    mvc.perform(
            json(post("/api/users"))
                .content(
                    "{\"user\":{\"username\":\"bob\",\"email\":\"bob@example.com\","
                        + "\"password\":\"pw\",\"bio\":\"b\",\"password_confirmation\":\"x\"}}"))
        .andExpect(status().isCreated())
        .andExpect(
            content()
                .json(
                    "{\"user\":{\"username\":\"bob\",\"email\":\"bob@example.com\","
                        + "\"bio\":\"b\",\"image\":null}}",
                    true));

    ArgumentCaptor<UserRegistration> sent = ArgumentCaptor.forClass(UserRegistration.class);
    verify(userService).register(sent.capture());
    assertThat(sent.getValue())
        .isEqualTo(new UserRegistration("bob", "bob@example.com", "pw", null, null, "b"));
  }

  @Test
  void invalidRegistrationReturns422WithTheErrorsMap() throws Exception {
    given(userService.register(any()))
        .willThrow(
            new ValidationException(
                Map.of(
                    "email", List.of("has already been taken"),
                    "username", List.of("has already been taken"))));

    mvc.perform(
            json(post("/api/users"))
                .content("{\"user\":{\"username\":\"a\",\"email\":\"a@x\",\"password\":\"p\"}}"))
        .andExpect(status().isUnprocessableEntity())
        .andExpect(jsonPath("$.errors.email[0]").value("has already been taken"))
        .andExpect(jsonPath("$.errors.username[0]").value("has already been taken"));
  }

  @Test
  void registrationWithoutTheUserEnvelopeIsABadRequest() throws Exception {
    mvc.perform(json(post("/api/users")).content("{}")).andExpect(status().isBadRequest());
    verify(userService, never()).register(any());
  }

  @Test
  void registrationIgnoresAnInvalidToken() throws Exception {
    given(userService.register(any())).willReturn(TestUsers.user(9, "c", "c@example.com"));
    mvc.perform(
            json(post("/api/users"))
                .header("Authorization", "Bearer not.a.jwt")
                .content(
                    "{\"user\":{\"username\":\"c\",\"email\":\"c@example.com\",\"password\":\"p\"}}"))
        .andExpect(status().isCreated());
  }

  @Test
  void otherUsersActionsAreNotRouted() throws Exception {
    mvc.perform(get("/api/users")).andExpect(status().isNotFound());
    mvc.perform(get("/api/users/1")).andExpect(status().isNotFound());
    mvc.perform(delete("/api/users/1")).andExpect(status().isNotFound());
    mvc.perform(delete("/api/users/1").header("Authorization", "Token " + token))
        .andExpect(status().isNotFound());
    mvc.perform(get("/api/nothing-here")).andExpect(status().isNotFound());
    mvc.perform(get("/api/nothing-here").header("Authorization", "Bearer not.a.jwt"))
        .andExpect(status().isNotFound());
  }

  // --- current user (RULE-026, RULE-055, RULE-042) ---

  @Test
  void currentUserIsReturnedForAValidTokenInEitherHeaderForm() throws Exception {
    for (String header : List.of("Bearer " + token, "Token " + token, token)) {
      mvc.perform(get("/api/user").header("Authorization", header))
          .andExpect(status().isOk())
          .andExpect(
              content()
                  .json(
                      "{\"user\":{\"username\":\"alice\",\"email\":\"alice@example.com\","
                          + "\"bio\":null,\"image\":null}}",
                      true))
          .andExpect(header().doesNotExist("Set-Cookie"));
    }
  }

  @Test
  void missingMalformedOrTamperedTokenGivesLegacy401() throws Exception {
    mvc.perform(get("/api/user"))
        .andExpect(status().isUnauthorized())
        .andExpect(content().json(UNAUTHORIZED, true));
    for (String header : List.of("Bearer not.a.jwt", "Bearer " + token + "x", "Bearer", "x")) {
      mvc.perform(get("/api/user").header("Authorization", header))
          .andExpect(status().isUnauthorized())
          .andExpect(content().json(UNAUTHORIZED, true));
    }
  }

  @Test
  void tokenOfADeletedUserGivesLegacy401() throws Exception {
    String orphan = tokens.issue(99L);
    given(userService.findById(99L)).willReturn(Optional.empty());
    mvc.perform(get("/api/user").header("Authorization", "Bearer " + orphan))
        .andExpect(status().isUnauthorized())
        .andExpect(content().json(UNAUTHORIZED, true));
  }

  @Test
  void updateAppliesToTheCallerAndReturnsTheUser() throws Exception {
    User renamed = TestUsers.user(7, "alice2", "alice@example.com");
    renamed.setBio("new");
    given(userService.update(eq(7L), any())).willReturn(renamed);

    mvc.perform(
            json(put("/api/user"))
                .header("Authorization", "Bearer " + token)
                .content(
                    "{\"user\":{\"username\":\"alice2\",\"bio\":\"new\",\"password\":\"pw\"}}"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.user.username").value("alice2"))
        .andExpect(jsonPath("$.user.bio").value("new"));

    verify(userService).update(7L, new UserUpdate("alice2", null, "pw", null, "new"));
  }

  @Test
  void failedUpdateReturns422WithTheBareErrorsMap() throws Exception {
    given(userService.update(eq(7L), any()))
        .willThrow(new ValidationException(Map.of("password", List.of("can't be blank"))));

    mvc.perform(
            json(put("/api/user"))
                .header("Authorization", "Bearer " + token)
                .content("{\"user\":{\"bio\":\"b\"}}"))
        .andExpect(status().isUnprocessableEntity())
        .andExpect(content().json("{\"password\":[\"can't be blank\"]}", true));
  }

  @Test
  void updateRequiresAToken() throws Exception {
    mvc.perform(json(put("/api/user")).content("{\"user\":{\"bio\":\"b\",\"password\":\"p\"}}"))
        .andExpect(status().isUnauthorized())
        .andExpect(content().json(UNAUTHORIZED, true));
  }

  @Test
  void patchIsNotRouted() throws Exception {
    mvc.perform(
            json(patch("/api/user"))
                .header("Authorization", "Bearer " + token)
                .content("{\"user\":{\"bio\":\"b\",\"password\":\"p\"}}"))
        .andExpect(status().isNotFound());
    mvc.perform(json(patch("/api/user")).content("{}")).andExpect(status().isNotFound());
  }

  static org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder json(
      org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder builder) {
    return builder.contentType(MediaType.APPLICATION_JSON);
  }
}
