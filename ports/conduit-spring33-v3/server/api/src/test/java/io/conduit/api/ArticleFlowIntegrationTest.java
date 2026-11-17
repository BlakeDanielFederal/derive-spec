package io.conduit.api;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import io.conduit.persistence.testing.PostgresTest;
import java.util.List;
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
 * End to end over HTTP and PostgreSQL: follow (RULE-021/022/037), publish, read, update, favorite
 * and delete an article (RULE-027/032/034), the feed (RULE-031), and the stored rows, including the
 * legacy edge cases kept as the contract.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
class ArticleFlowIntegrationTest extends PostgresTest {

  @Autowired TestRestTemplate http;
  @Autowired JdbcTemplate jdbc;

  @BeforeEach
  @AfterEach
  void clean() {
    String mine = "(select id from articles where title like 'AFlow%')";
    jdbc.update("delete from comments where article_id in " + mine);
    jdbc.update("delete from articles_tags where article_id in " + mine);
    jdbc.update("delete from articles_users where article_id in " + mine);
    jdbc.update("delete from articles where title like 'AFlow%'");
    jdbc.update("delete from tags where name like 'aflow%'");
    String users = "(select id from users where username like 'aflow%')";
    jdbc.update(
        "delete from followers where follower_id in " + users + " or following_id in " + users);
    jdbc.update("delete from users where username like 'aflow%'");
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

  private static Map<String, Object> article(Map<String, Object> fields) {
    return Map.of("article", fields);
  }

  @Test
  void followPublishReadFavoriteAndDelete() {
    String a = user("aflowa");
    String b = user("aflowb");

    ResponseEntity<JsonNode> followed =
        call(HttpMethod.POST, "/api/profiles/aflowb/follow", null, a);
    assertThat(followed.getBody().at("/profile/following").asBoolean()).isTrue();
    assertThat(
            call(HttpMethod.GET, "/api/profiles/aflowb", null, a)
                .getBody()
                .at("/profile/following")
                .asBoolean())
        .isFalse();

    ResponseEntity<JsonNode> created =
        call(
            HttpMethod.POST,
            "/api/articles",
            article(
                Map.of(
                    "title", "AFlow Hello",
                    "description", "d",
                    "body", "b",
                    "tagList", List.of("aflow-z", "aflow-a"))),
            a);
    assertThat(created.getStatusCode()).isEqualTo(HttpStatus.OK);
    JsonNode art = created.getBody().get("article");
    assertThat(art.get("slug").asText()).isEqualTo("aflow-hello");
    assertThat(art.get("tagList")).hasSize(2);
    assertThat(art.get("tagList").get(0).asText()).isEqualTo("aflow-z");
    assertThat(art.get("created_at").isTextual()).isTrue();
    assertThat(art.at("/author/username").asText()).isEqualTo("aflowa");

    // b's feed: a follows b, so a is one of b's followers.
    ResponseEntity<JsonNode> feed = call(HttpMethod.GET, "/api/articles/feed", null, b);
    assertThat(feed.getBody().at("/articles/0/title").asText()).isEqualTo("AFlow Hello");
    assertThat(
            call(HttpMethod.GET, "/api/articles/feed", null, a)
                .getBody()
                .get("articlesCount")
                .asInt())
        .isZero();

    ResponseEntity<JsonNode> fav =
        call(HttpMethod.POST, "/api/articles/aflow-hello/favorite", null, b);
    assertThat(fav.getBody().at("/article/favorited").asBoolean()).isTrue();
    assertThat(fav.getBody().at("/article/favoritesCount").asInt()).isEqualTo(1);

    // Non-owner PUT and DELETE (401) are covered by the web slice: the JDK client used here
    // cannot read a 401 answer to them.
    ResponseEntity<JsonNode> updated =
        call(HttpMethod.PUT, "/api/articles/aflow-hello", article(Map.of("body", "x")), a);
    assertThat(updated.getBody().at("/article/body").asText()).isEqualTo("x");
    assertThat(updated.getBody().at("/article/favorited").asBoolean()).isFalse();

    assertThat(call(HttpMethod.DELETE, "/api/articles/aflow-hello", null, a).getStatusCode())
        .isEqualTo(HttpStatus.NO_CONTENT);
    assertThat(
            jdbc.queryForObject(
                "select count(*) from articles where slug = 'aflow-hello'", Integer.class))
        .isZero();
    assertThat(
            jdbc.queryForObject(
                "select count(*) from articles_users au left join articles a on a.id = au.article_id"
                    + " where a.id is null",
                Integer.class))
        .isZero();
  }

  @Test
  void legacyEdgeCases_statusAndStoredRows() {
    String a = user("aflowc");

    ResponseEntity<JsonNode> noTags =
        call(
            HttpMethod.POST,
            "/api/articles",
            article(Map.of("title", "AFlow No Tags", "description", "d", "body", "b")),
            a);
    assertThat(noTags.getStatusCode()).isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);
    assertThat(
            jdbc.queryForObject(
                "select count(*) from articles where slug = 'aflow-no-tags'", Integer.class))
        .isEqualTo(1);

    ResponseEntity<JsonNode> withTags =
        call(
            HttpMethod.PUT,
            "/api/articles/aflow-no-tags",
            article(Map.of("body", "changed", "tagList", List.of("aflow-t"))),
            a);
    assertThat(withTags.getStatusCode()).isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);
    assertThat(
            jdbc.queryForObject(
                "select body from articles where slug = 'aflow-no-tags'", String.class))
        .isEqualTo("b");

    assertThat(call(HttpMethod.GET, "/api/articles/aflow-nope", null, a).getStatusCode())
        .isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);
    assertThat(call(HttpMethod.GET, "/api/profiles/aflow-nobody", null, null).getStatusCode())
        .isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);
  }
}
