package io.conduit.api;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.conduit.core.repository.UserRepository;
import io.conduit.core.service.AccountDeletionService;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.ActiveProfiles;

/**
 * The whole stack over HTTP against PostgreSQL: register, login, read and update the account, and
 * the token of a deleted user (RULE-005, RULE-026, RULE-027, RULE-042, RULE-055, RULE-020).
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
class UserAccountsEndToEndTest {

  @LocalServerPort int port;
  @Autowired UserRepository users;
  @Autowired AccountDeletionService deletion;

  final HttpClient http = HttpClient.newHttpClient();
  final ObjectMapper json = new ObjectMapper();

  record Reply(int status, JsonNode body) {}

  @Test
  void registerLoginReadAndUpdateTheAccount() throws Exception {
    String name = "e2e_" + UUID.randomUUID().toString().substring(0, 8);
    String email = name + "@example.com";

    Reply registered =
        call(
            "POST",
            "/api/users",
            null,
            "{\"user\":{\"username\":\""
                + name
                + "\",\"email\":\""
                + email
                + "\",\"password\":\"pw-1\"}}");
    assertThat(registered.status()).isEqualTo(201);
    assertThat(registered.body().get("user").get("username").asText()).isEqualTo(name);
    assertThat(registered.body().has("token")).isFalse();
    assertThat(registered.body().get("user").has("token")).isFalse();

    Reply login =
        call(
            "POST", "/api/auth/login", null, "{\"email\":\"" + email + "\",\"password\":\"pw-1\"}");
    assertThat(login.status()).isEqualTo(200);
    assertThat(login.body().get("username").asText()).isEqualTo(name);
    String token = login.body().get("token").asText();

    Reply current = call("GET", "/api/user", "Token " + token, null);
    assertThat(current.status()).isEqualTo(200);
    assertThat(current.body().get("user").get("email").asText()).isEqualTo(email);

    Reply noPassword = call("PUT", "/api/user", "Bearer " + token, "{\"user\":{\"bio\":\"b\"}}");
    assertThat(noPassword.status()).isEqualTo(422);
    assertThat(noPassword.body().has("password")).isTrue();

    Reply updated =
        call(
            "PUT",
            "/api/user",
            "Bearer " + token,
            "{\"user\":{\"bio\":\"b\",\"password\":\"pw-2\"}}");
    assertThat(updated.status()).isEqualTo(200);
    assertThat(updated.body().get("user").get("bio").asText()).isEqualTo("b");

    assertThat(
            call(
                    "POST",
                    "/api/auth/login",
                    null,
                    "{\"email\":\"" + email + "\",\"password\":\"pw-1\"}")
                .status())
        .isEqualTo(401);
    assertThat(
            call(
                    "POST",
                    "/api/auth/login",
                    null,
                    "{\"email\":\"" + email + "\",\"password\":\"pw-2\"}")
                .status())
        .isEqualTo(200);

    assertThat(call("PATCH", "/api/user", "Bearer " + token, "{}").status()).isEqualTo(404);
    assertThat(call("GET", "/api/no-such-route", null, null).status()).isEqualTo(404);
    assertThat(call("DELETE", "/api/users/1", null, null).status()).isEqualTo(404);

    deletion.delete(users.findByEmail(email).orElseThrow().getId());
    Reply afterDeletion = call("GET", "/api/user", "Bearer " + token, null);
    assertThat(afterDeletion.status()).isEqualTo(401);
    assertThat(afterDeletion.body().get("errors").asText()).isEqualTo("Unauthorized");
  }

  private Reply call(String method, String path, String authorization, String body)
      throws Exception {
    HttpRequest.Builder request =
        HttpRequest.newBuilder(URI.create("http://localhost:" + port + path))
            .header("Content-Type", "application/json")
            .method(
                method,
                body == null
                    ? HttpRequest.BodyPublishers.noBody()
                    : HttpRequest.BodyPublishers.ofString(body));
    if (authorization != null) {
      request.header("Authorization", authorization);
    }
    HttpResponse<String> response =
        http.send(request.build(), HttpResponse.BodyHandlers.ofString());
    JsonNode parsed = response.body().isBlank() ? json.nullNode() : json.readTree(response.body());
    return new Reply(response.statusCode(), parsed);
  }
}
