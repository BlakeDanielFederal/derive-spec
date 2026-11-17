package io.conduit.api.controller;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.ApiWebMvcTest;
import io.conduit.core.testing.InMemoryUserRepository;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

/**
 * RULE-038 (unauthenticated sign-up: 201 with the user and a location, no token; 422 {"errors":
 * {...}}; 400 without a user payload) and RULE-039 (only email, username, bio and image).
 */
@ApiWebMvcTest(controllers = UsersController.class)
class UsersControllerTest {

  @Autowired MockMvc mvc;
  @Autowired InMemoryUserRepository users;

  @org.junit.jupiter.api.BeforeEach
  void noUsers() {
    users.clear();
  }

  private ResultActions register(String body) throws Exception {
    return mvc.perform(post("/api/users").contentType(MediaType.APPLICATION_JSON).content(body));
  }

  @Test
  void successfulSignUp_is201WithPublicFieldsAndALocation_andNoToken() throws Exception {
    register(
            "{\"user\":{\"username\":\"jo\",\"email\":\"jo@example.com\",\"password\":\"pw\","
                + "\"bio\":\"hi\",\"image\":\"http://img/jo\"}}")
        .andExpect(status().isCreated())
        .andExpect(header().string("Location", org.hamcrest.Matchers.endsWith("/api/users/1")))
        .andExpect(
            content()
                .json(
                    "{\"user\":{\"email\":\"jo@example.com\",\"username\":\"jo\",\"bio\":\"hi\","
                        + "\"image\":\"http://img/jo\"}}",
                    true));
    assertThat(users.all()).singleElement().satisfies(u -> assertThat(u.getBio()).isEqualTo("hi"));
  }

  @Test
  void userSerializedToJson_hasOnlyThePublicFields_includingNulls() throws Exception {
    register("{\"user\":{\"username\":\"jo\",\"email\":\"jo@example.com\",\"password\":\"pw\"}}")
        .andExpect(
            content()
                .json(
                    "{\"user\":{\"email\":\"jo@example.com\",\"username\":\"jo\",\"bio\":null,"
                        + "\"image\":null}}",
                    true))
        .andExpect(jsonPath("$.user.password").doesNotExist())
        .andExpect(jsonPath("$.user.password_digest").doesNotExist())
        .andExpect(jsonPath("$.user.id").doesNotExist())
        .andExpect(jsonPath("$.user.token").doesNotExist());
  }

  @Test
  void unknownFieldsAreIgnored() throws Exception {
    register(
            "{\"user\":{\"username\":\"jo\",\"email\":\"jo@example.com\",\"password\":\"pw\","
                + "\"id\":99,\"token\":\"x\"}}")
        .andExpect(status().isCreated());
    assertThat(users.all()).singleElement().satisfies(u -> assertThat(u.getId()).isEqualTo(1L));
  }

  @Test
  void validationFailure_is422WithTheErrorsEnvelope() throws Exception {
    register("{\"user\":{\"username\":\"jo\",\"email\":\"jo@example.com\",\"password\":\"pw\"}}");

    register("{\"user\":{\"username\":\"\",\"email\":\"jo@example.com\"}}")
        .andExpect(status().isUnprocessableEntity())
        .andExpect(
            content()
                .json(
                    "{\"errors\":{\"username\":[\"can't be blank\"],"
                        + "\"email\":[\"has already been taken\"],"
                        + "\"password\":[\"can't be blank\"]}}",
                    true));
  }

  @ParameterizedTest(name = "{0}")
  @ValueSource(strings = {"{}", "{\"user\":null}", "{\"user\":{}}", "{\"other\":{}}"})
  void missingUserPayload_is400(String body) throws Exception {
    register(body).andExpect(status().isBadRequest());
    assertThat(users.all()).isEmpty();
  }

  @Test
  void noBody_is400() throws Exception {
    mvc.perform(post("/api/users").contentType(MediaType.APPLICATION_JSON))
        .andExpect(status().isBadRequest());
  }
}
