package io.conduit.api;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import io.conduit.persistence.testing.PostgresTest;
import java.net.URI;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

/**
 * derive-article-comments end to end over HTTP and PostgreSQL: create (201, an absolute Location
 * naming the comment id), the unscoped list, delete by the author through any article's URL, and
 * the stored rows.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
class CommentFlowIntegrationTest extends PostgresTest {

  @Autowired TestRestTemplate http;
  @Autowired JdbcTemplate jdbc;
  @LocalServerPort int port;

  @BeforeEach
  @AfterEach
  void clean() {
    String mine = "(select id from articles where title like 'CFlow%')";
    String users = "(select id from users where username like 'cflow%')";
    jdbc.update("delete from comments where article_id in " + mine + " or user_id in " + users);
    jdbc.update("delete from articles_tags where article_id in " + mine);
    jdbc.update("delete from articles where title like 'CFlow%'");
    jdbc.update("delete from users where username like 'cflow%'");
  }

  private ResponseEntity<JsonNode> call(HttpMethod method, String path, Object body, String token) {
    HttpHeaders headers = new HttpHeaders();
    if (token != null) {
      headers.set("Authorization", "Bearer " + token);
    }
    return http.exchange(path, method, new HttpEntity<>(body, headers), JsonNode.class);
  }

  private String user(String name) {
    call(
        HttpMethod.POST,
        "/api/users",
        Map.of("user", Map.of("username", name, "email", name + "@example.com", "password", "pw")),
        null);
    return call(
            HttpMethod.POST,
            "/api/auth/login",
            Map.of("email", name + "@example.com", "password", "pw"),
            null)
        .getBody()
        .get("token")
        .asText();
  }

  private void article(String token, String title) {
    call(
        HttpMethod.POST,
        "/api/articles",
        Map.of(
            "article",
            Map.of("title", title, "description", "d", "body", "b", "tagList", List.of())),
        token);
  }

  @Test
  void createListAndDelete() {
    String a = user("cflowa");
    String b = user("cflowb");
    article(a, "CFlow One");
    article(a, "CFlow Two");

    ResponseEntity<JsonNode> created =
        call(
            HttpMethod.POST,
            "/api/articles/cflow-one/comments",
            Map.of("body", "hi", "user_id", 1),
            b);
    assertThat(created.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    URI location = created.getHeaders().getLocation();
    assertThat(location).isNotNull();
    assertThat(location.isAbsolute()).isTrue();
    long id = Long.parseLong(location.getPath().replace("/comments/", ""));
    assertThat(location.toString()).isEqualTo("http://localhost:" + port + "/comments/" + id);
    JsonNode body = created.getBody();
    assertThat(body.get("body").asText()).isEqualTo("hi");
    assertThat(body.has("id")).isFalse();
    assertThat(body.has("user_id")).isFalse();
    assertThat(body.at("/author/username").asText()).isEqualTo("cflowb");
    assertThat(body.get("following").isBoolean()).isTrue();
    // Timestamps come from JPA auditing, so they are checked here rather than in the web slice.
    assertThat(body.get("created_at").isTextual()).isTrue();
    assertThat(body.get("updated_at").isTextual()).isTrue();
    Map<String, Object> row =
        jdbc.queryForMap(
            "select c.body, c.article_id, u.username from comments c join users u on"
                + " u.id = c.user_id where c.id = ?",
            id);
    assertThat(row).containsEntry("body", "hi").containsEntry("username", "cflowb");
    assertThat(body.get("article_id").asLong()).isEqualTo(row.get("article_id"));

    JsonNode listed = call(HttpMethod.GET, "/api/articles/cflow-two/comments", null, a).getBody();
    assertThat(listed.get("comments").findValuesAsText("body")).contains("hi");

    assertThat(
            call(HttpMethod.DELETE, "/api/articles/cflow-two/comments/" + id, null, a)
                .getStatusCode())
        .isEqualTo(HttpStatus.NOT_FOUND);
    assertThat(
            call(HttpMethod.DELETE, "/api/articles/cflow-two/comments/" + id, null, b)
                .getStatusCode())
        .isEqualTo(HttpStatus.NO_CONTENT);
    assertThat(jdbc.queryForObject("select count(*) from comments where id = ?", Integer.class, id))
        .isZero();
  }

  @Test
  void unknownArticle_is404_andABlankBody422() {
    String a = user("cflowc");
    article(a, "CFlow Three");

    assertThat(call(HttpMethod.GET, "/api/articles/cflow-nope/comments", null, a).getStatusCode())
        .isEqualTo(HttpStatus.NOT_FOUND);
    ResponseEntity<JsonNode> blank =
        call(HttpMethod.POST, "/api/articles/cflow-three/comments", Map.of("body", ""), a);
    assertThat(blank.getStatusCode()).isEqualTo(HttpStatus.UNPROCESSABLE_ENTITY);
    assertThat(blank.getBody().get("body").get(0).asText()).isEqualTo("can't be blank");
  }
}
