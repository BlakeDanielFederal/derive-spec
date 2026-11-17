package io.conduit.api.controller;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.conduit.api.ApiWebMvcTest;
import io.conduit.core.service.NewUser;
import io.conduit.core.service.UserService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

/**
 * RULE-005: POST /api/auth/login with top-level email and password; 200 with the public user fields
 * and a token, else one 401 {"error":"Unauthorized"} for every failure.
 */
@ApiWebMvcTest(controllers = {AuthenticationController.class, CurrentUserController.class})
class AuthenticationControllerTest {

  private static final String FAILED = "{\"error\":\"Unauthorized\"}";

  @Autowired MockMvc mvc;
  @Autowired io.conduit.core.testing.InMemoryUserRepository userRows;
  @Autowired UserService users;
  @Autowired ObjectMapper json;

  @BeforeEach
  void registerJo() {
    userRows.clear();
    users.register(new NewUser("jo", "jo@example.com", "pw-jo", "http://img/jo", null));
  }

  private org.springframework.test.web.servlet.ResultActions login(String body) throws Exception {
    return mvc.perform(
        post("/api/auth/login").contentType(MediaType.APPLICATION_JSON).content(body));
  }

  @Test
  void successfulLogin_is200WithUserFieldsAndAToken_unwrapped() throws Exception {
    String body =
        login("{\"email\":\"jo@example.com\",\"password\":\"pw-jo\"}")
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.email").value("jo@example.com"))
            .andExpect(jsonPath("$.username").value("jo"))
            .andExpect(jsonPath("$.image").value("http://img/jo"))
            .andExpect(jsonPath("$.bio").isEmpty())
            .andExpect(jsonPath("$.token").isString())
            .andReturn()
            .getResponse()
            .getContentAsString();

    JsonNode node = json.readTree(body);
    assertThat(node.has("bio")).isTrue();
    assertThat(node.properties())
        .extracting(java.util.Map.Entry::getKey)
        .containsExactlyInAnyOrder("email", "username", "bio", "image", "token");
  }

  @ParameterizedTest(name = "{0}")
  @CsvSource(
      delimiter = '|',
      value = {
        "wrong password          | {\"email\":\"jo@example.com\",\"password\":\"wrong\"}",
        "unknown email           | {\"email\":\"nobody@example.com\",\"password\":\"pw-jo\"}",
        "email differing in case | {\"email\":\"JO@example.com\",\"password\":\"pw-jo\"}",
        "empty body object       | {}",
        "wrapped in user         | {\"user\":{\"email\":\"jo@example.com\",\"password\":\"pw-jo\"}}",
      })
  void anyFailure_isTheSame401(String why, String body) throws Exception {
    login(body).andExpect(status().isUnauthorized()).andExpect(content().json(FAILED, true));
  }

  @Test
  void noBodyAtAll_is401() throws Exception {
    mvc.perform(post("/api/auth/login"))
        .andExpect(status().isUnauthorized())
        .andExpect(content().json(FAILED, true));
  }

  @Test
  void loginNeedsNoToken_andTheIssuedTokenAuthenticates() throws Exception {
    String body =
        login("{\"email\":\"jo@example.com\",\"password\":\"pw-jo\"}")
            .andReturn()
            .getResponse()
            .getContentAsString();
    String token = json.readTree(body).get("token").asText();

    mvc.perform(get("/api/user").header("Authorization", "Token " + token))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.user.email").value("jo@example.com"));
  }
}
