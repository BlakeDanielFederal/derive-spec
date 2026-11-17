package io.conduit.api.support;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

/** A tiny JSON-over-HTTP client for the end-to-end tests. */
public final class Http {

  public record Reply(int status, JsonNode body) {}

  private final HttpClient http = HttpClient.newHttpClient();
  private final ObjectMapper json = new ObjectMapper();
  private final int port;

  public Http(int port) {
    this.port = port;
  }

  public Reply call(String method, String path, String authorization, String body)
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

  /** Registers a user (password "pw") and returns a login token. */
  public String registerAndLogin(String username) throws Exception {
    call(
        "POST",
        "/api/users",
        null,
        "{\"user\":{\"username\":\""
            + username
            + "\",\"email\":\""
            + username
            + "@example.com\",\"password\":\"pw\"}}");
    return call(
            "POST",
            "/api/auth/login",
            null,
            "{\"email\":\"" + username + "@example.com\",\"password\":\"pw\"}")
        .body()
        .get("token")
        .asText();
  }
}
