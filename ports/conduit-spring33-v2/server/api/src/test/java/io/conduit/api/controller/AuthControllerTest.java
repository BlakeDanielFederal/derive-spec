package io.conduit.api.controller;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.support.ApiSliceTest;
import io.conduit.api.support.SliceMocks;
import io.conduit.api.support.TestUsers;
import io.conduit.core.model.User;
import io.conduit.core.service.TagService;
import io.conduit.core.service.UserService;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

/** RULE-005 / RULE-053: POST /api/auth/login with top-level email and password. */
@ApiSliceTest
class AuthControllerTest extends SliceMocks {

  @Autowired MockMvc mvc;
  @Autowired JwtDecoder decoder;
  @Autowired UserService userService;
  @Autowired TagService tagService;

  static final String UNAUTHORIZED = "{\"error\":\"Unauthorized\"}";

  @Test
  void validCredentialsGiveTheUserFieldsAndATokenForTheUserId() throws Exception {
    User alice = TestUsers.user(7, "alice", "alice@example.com");
    alice.setBio("hi");
    given(userService.authenticate("alice@example.com", "secret")).willReturn(Optional.of(alice));

    MvcResult result =
        mvc.perform(login("{\"email\":\"alice@example.com\",\"password\":\"secret\"}"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("alice"))
            .andExpect(jsonPath("$.email").value("alice@example.com"))
            .andExpect(jsonPath("$.bio").value("hi"))
            .andExpect(jsonPath("$.image").isEmpty())
            .andExpect(jsonPath("$.token").isString())
            .andExpect(jsonPath("$.password_digest").doesNotExist())
            .andExpect(jsonPath("$.id").doesNotExist())
            .andReturn();

    String token =
        com.jayway.jsonpath.JsonPath.read(result.getResponse().getContentAsString(), "$.token");
    org.assertj.core.api.Assertions.assertThat(decoder.decode(token).<Object>getClaim("user_id"))
        .isEqualTo(7L);
  }

  @Test
  void wrongPasswordAndUnknownEmailGiveTheSame401() throws Exception {
    given(userService.authenticate(anyString(), anyString())).willReturn(Optional.empty());

    mvc.perform(login("{\"email\":\"alice@example.com\",\"password\":\"wrong\"}"))
        .andExpect(status().isUnauthorized())
        .andExpect(content().json(UNAUTHORIZED, true));
    mvc.perform(login("{\"email\":\"nobody@example.com\",\"password\":\"secret\"}"))
        .andExpect(status().isUnauthorized())
        .andExpect(content().json(UNAUTHORIZED, true));
  }

  @Test
  void missingBodyOrWrappedCredentialsAre401() throws Exception {
    given(userService.authenticate(any(), any())).willReturn(Optional.empty());
    mvc.perform(post("/api/auth/login"))
        .andExpect(status().isUnauthorized())
        .andExpect(content().json(UNAUTHORIZED, true));
    mvc.perform(login("{\"user\":{\"email\":\"alice@example.com\",\"password\":\"secret\"}}"))
        .andExpect(status().isUnauthorized());
  }

  @Test
  void loginIgnoresAnInvalidToken() throws Exception {
    given(userService.authenticate(anyString(), anyString())).willReturn(Optional.empty());
    mvc.perform(
            login("{\"email\":\"a@example.com\",\"password\":\"x\"}")
                .header("Authorization", "Bearer not.a.jwt"))
        .andExpect(content().json(UNAUTHORIZED, true));
  }

  static org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder login(
      String json) {
    return post("/api/auth/login").contentType(MediaType.APPLICATION_JSON).content(json);
  }
}
