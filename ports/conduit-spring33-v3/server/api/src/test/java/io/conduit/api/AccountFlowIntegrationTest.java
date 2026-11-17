package io.conduit.api;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import io.conduit.persistence.testing.PostgresTest;
import java.util.Map;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

/**
 * End to end over HTTP and PostgreSQL: sign up (RULE-038), log in (RULE-005), call a protected
 * endpoint with the token (RULE-004, RULE-043), update (RULE-016), and the stored row.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
class AccountFlowIntegrationTest extends PostgresTest {

  @Autowired TestRestTemplate http;
  @Autowired JdbcTemplate jdbc;

  @BeforeEach
  @AfterEach
  void clean() {
    jdbc.update("delete from users where username like 'flow%'");
  }

  private ResponseEntity<JsonNode> call(HttpMethod method, String path, Object body, String token) {
    HttpHeaders headers = new HttpHeaders();
    if (token != null) {
      headers.set("Authorization", "Token " + token);
    }
    return http.exchange(path, method, new HttpEntity<>(body, headers), JsonNode.class);
  }

  @Test
  void signUpLogInReadAndUpdate() {
    ResponseEntity<JsonNode> created =
        call(
            HttpMethod.POST,
            "/api/users",
            Map.of(
                "user",
                Map.of("username", "flow1", "email", "flow1@example.com", "password", "pw-flow")),
            null);
    assertThat(created.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    assertThat(created.getBody().get("user").has("token")).isFalse();
    assertThat(created.getHeaders().getLocation()).isNotNull();

    ResponseEntity<JsonNode> login =
        call(
            HttpMethod.POST,
            "/api/auth/login",
            Map.of("email", "flow1@example.com", "password", "pw-flow"),
            null);
    assertThat(login.getStatusCode()).isEqualTo(HttpStatus.OK);
    String token = login.getBody().get("token").asText();

    ResponseEntity<JsonNode> current = call(HttpMethod.GET, "/api/user", null, token);
    assertThat(current.getStatusCode()).isEqualTo(HttpStatus.OK);
    assertThat(current.getBody().at("/user/username").asText()).isEqualTo("flow1");

    ResponseEntity<JsonNode> updated =
        call(
            HttpMethod.PUT,
            "/api/user",
            Map.of("user", Map.of("username", "flow1new", "bio", "b", "password", "pw2")),
            token);
    assertThat(updated.getStatusCode()).isEqualTo(HttpStatus.OK);
    assertThat(updated.getBody().at("/user/username").asText()).isEqualTo("flow1new");

    Map<String, Object> row =
        jdbc.queryForMap(
            "select username, email, bio, password_digest from users where email = ?",
            "flow1@example.com");
    assertThat(row)
        .containsEntry("username", "flow1new")
        .containsEntry("bio", "b")
        .hasEntrySatisfying("password_digest", d -> assertThat((String) d).startsWith("$2"));

    ResponseEntity<JsonNode> relogin =
        call(
            HttpMethod.POST,
            "/api/auth/login",
            Map.of("email", "flow1@example.com", "password", "pw2"),
            null);
    assertThat(relogin.getStatusCode()).isEqualTo(HttpStatus.OK);
  }

  @Test
  void duplicateUsernameOnUpdate_isRejectedByTheStore() {
    call(
        HttpMethod.POST,
        "/api/users",
        Map.of("user", Map.of("username", "flow2", "email", "flow2@example.com", "password", "p")),
        null);
    call(
        HttpMethod.POST,
        "/api/users",
        Map.of("user", Map.of("username", "flow3", "email", "flow3@example.com", "password", "p")),
        null);
    String token =
        call(
                HttpMethod.POST,
                "/api/auth/login",
                Map.of("email", "flow3@example.com", "password", "p"),
                null)
            .getBody()
            .get("token")
            .asText();

    ResponseEntity<JsonNode> clash =
        call(
            HttpMethod.PUT,
            "/api/user",
            Map.of("user", Map.of("username", "flow2", "password", "p")),
            token);

    // Legacy: uniqueness is validated on create only; the unique index fails the update (500).
    assertThat(clash.getStatusCode()).isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);
    assertThat(
            jdbc.queryForObject(
                "select username from users where email = 'flow3@example.com'", String.class))
        .isEqualTo("flow3");
  }
}
