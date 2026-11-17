package io.conduit.api.controller;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.ApiWebMvcTest;
import io.conduit.api.security.TokenService;
import io.conduit.core.model.User;
import io.conduit.core.service.NewUser;
import io.conduit.core.service.UserService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

/**
 * RULE-043 (GET /api/user returns the caller's public fields) and RULE-016 (PUT /api/user updates
 * the caller only; the password is required on every update; 422 errors are unwrapped).
 */
@ApiWebMvcTest(controllers = CurrentUserController.class)
class CurrentUserControllerTest {

  @Autowired MockMvc mvc;
  @Autowired io.conduit.core.testing.InMemoryUserRepository userRows;
  @Autowired UserService users;
  @Autowired TokenService tokens;

  private User jo;
  private User ann;

  @BeforeEach
  void registerTwo() {
    userRows.clear();
    jo = users.register(new NewUser("jo", "jo@example.com", "pw", "http://img/jo", "bio jo"));
    ann = users.register(new NewUser("ann", "ann@example.com", "pw"));
  }

  private ResultActions update(String body) throws Exception {
    return mvc.perform(
        put("/api/user")
            .header("Authorization", "Token " + tokens.issue(jo))
            .contentType(MediaType.APPLICATION_JSON)
            .content(body));
  }

  @Test
  void currentUser_withValidToken_returnsOnlyTheCallersPublicFields() throws Exception {
    mvc.perform(get("/api/user").header("Authorization", "Bearer " + tokens.issue(jo)))
        .andExpect(status().isOk())
        .andExpect(
            content()
                .json(
                    "{\"user\":{\"email\":\"jo@example.com\",\"username\":\"jo\","
                        + "\"bio\":\"bio jo\",\"image\":\"http://img/jo\"}}",
                    true));
  }

  @Test
  void successfulUpdate_is200WithTheUpdatedUser() throws Exception {
    update("{\"user\":{\"username\":\"jo2\",\"bio\":\"new bio\",\"password\":\"pw\"}}")
        .andExpect(status().isOk())
        .andExpect(
            content()
                .json(
                    "{\"user\":{\"email\":\"jo@example.com\",\"username\":\"jo2\","
                        + "\"bio\":\"new bio\",\"image\":\"http://img/jo\"}}",
                    true));
  }

  @Test
  void nullImageAndBio_clearThem() throws Exception {
    update("{\"user\":{\"image\":null,\"bio\":null,\"password\":\"pw\"}}")
        .andExpect(status().isOk())
        .andExpect(
            content()
                .json(
                    "{\"user\":{\"email\":\"jo@example.com\",\"username\":\"jo\","
                        + "\"bio\":null,\"image\":null}}",
                    true));
  }

  @Test
  void updateWithoutPassword_is422WithUnwrappedErrors() throws Exception {
    update("{\"user\":{\"bio\":\"new bio\"}}")
        .andExpect(status().isUnprocessableEntity())
        .andExpect(content().json("{\"password\":[\"can't be blank\"]}", true));
    assertThat(jo.getBio()).isEqualTo("bio jo");
  }

  @Test
  void validationFailureOnUpdate_is422WithTheFieldErrors() throws Exception {
    update("{\"user\":{\"username\":\"\",\"email\":null,\"password\":\"\"}}")
        .andExpect(status().isUnprocessableEntity())
        .andExpect(
            content()
                .json(
                    "{\"username\":[\"can't be blank\"],\"email\":[\"can't be blank\"],"
                        + "\"password\":[\"can't be blank\"]}",
                    true));
  }

  @Test
  void onlyTheCurrentUserIsUpdated_anIdInTheBodyIsIgnored() throws Exception {
    update(
            "{\"user\":{\"id\":"
                + ann.getId()
                + ",\"username\":\"jo2\",\"bio\":\"changed\",\"password\":\"pw\"}}")
        .andExpect(status().isOk());

    assertThat(jo.getUsername()).isEqualTo("jo2");
    assertThat(ann.getUsername()).isEqualTo("ann");
    assertThat(ann.getBio()).isNull();
  }

  @Test
  void missingUserPayload_is400() throws Exception {
    update("{}").andExpect(status().isBadRequest());
    update("{\"user\":{}}").andExpect(status().isBadRequest());
  }

  @Test
  void updateWithoutAToken_is401BeforeTheBodyIsRead() throws Exception {
    mvc.perform(put("/api/user").contentType(MediaType.APPLICATION_JSON).content("{}"))
        .andExpect(status().isUnauthorized())
        .andExpect(content().json("{\"errors\":\"Unauthorized\"}", true));
  }
}
