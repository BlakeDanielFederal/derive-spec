package io.conduit.api;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import io.conduit.api.support.Http;
import io.conduit.api.support.Http.Reply;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

/**
 * Discovery, favorites and comments over HTTP against PostgreSQL: RULE-045/058 list, RULE-044 feed,
 * RULE-022/029/030 favorites, RULE-024/046/023/003 comments.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
class DiscoveryFavoritesCommentsEndToEndTest {

  @LocalServerPort int port;
  @Autowired JdbcTemplate jdbc;
  Http http;
  String s;
  String a;
  String b;

  @BeforeEach
  void setUp() throws Exception {
    http = new Http(port);
    s = UUID.randomUUID().toString().substring(0, 8);
    a = "Token " + http.registerAndLogin("da_" + s);
    b = "Token " + http.registerAndLogin("db_" + s);
  }

  String create(String token, String title, String tags) throws Exception {
    Reply r =
        http.call(
            "POST",
            "/api/articles",
            token,
            "{\"article\":{\"title\":\""
                + title
                + "\",\"description\":\"d\",\"body\":\"b\","
                + "\"tagList\":"
                + tags
                + "}}");
    assertThat(r.status()).isEqualTo(200);
    return r.body().at("/article/slug").asText();
  }

  static List<String> titles(Reply r) {
    List<String> titles = new ArrayList<>();
    r.body().get("articles").forEach(x -> titles.add(x.get("title").asText()));
    return titles;
  }

  @Test
  void listFiltersPagingAndFeed() throws Exception {
    String first = create(a, "D1 " + s, "[\"dt-" + s + "\",\"dt-" + s + "\"]");
    create(b, "D2 " + s, "[]");
    create(a, "D3 " + s, "[\"dt-" + s + "\"]");
    http.call("POST", "/api/articles/" + first + "/favorite", b, null);

    Reply mine = http.call("GET", "/api/articles?author=da_" + s, a, null);
    assertThat(mine.status()).isEqualTo(200);
    assertThat(titles(mine)).containsExactly("D3 " + s, "D1 " + s);
    assertThat(mine.body().get("articlesCount").asInt()).isEqualTo(2);

    Reply page = http.call("GET", "/api/articles?author=da_" + s + "&offset=1&limit=1", a, null);
    assertThat(titles(page)).containsExactly("D1 " + s);
    assertThat(page.body().get("articlesCount").asInt()).isEqualTo(1);
    Reply oneParam = http.call("GET", "/api/articles?author=da_" + s + "&limit=1", a, null);
    assertThat(oneParam.body().get("articlesCount").asInt()).isEqualTo(2);

    Reply tagged = http.call("GET", "/api/articles?tag=dt-" + s, a, null);
    assertThat(titles(tagged)).containsExactly("D3 " + s, "D1 " + s);
    Reply favorited = http.call("GET", "/api/articles?favorited=db_" + s, b, null);
    assertThat(titles(favorited)).containsExactly("D1 " + s);
    // lists render without a viewer, as legacy: favorited stays false
    assertThat(favorited.body().at("/articles/0/favorited").asBoolean()).isFalse();
    assertThat(favorited.body().at("/articles/0/favoritesCount").asInt()).isEqualTo(1);
    assertThat(
            http.call("GET", "/api/articles?tag=dt", a, null).body().get("articlesCount").asInt())
        .isZero();
    assertThat(http.call("GET", "/api/articles?offset=x&limit=1", a, null).status()).isEqualTo(400);

    // RULE-044: b's feed lists a's articles once a follows b
    http.call("POST", "/api/profiles/db_" + s + "/follow", a, null);
    Reply feedB = http.call("GET", "/api/articles/feed?offset=0&limit=1", b, null);
    assertThat(feedB.status()).isEqualTo(200);
    assertThat(titles(feedB)).containsExactly("D3 " + s, "D1 " + s);
    assertThat(titles(http.call("GET", "/api/articles/feed", a, null))).isEmpty();
  }

  @Test
  void favoriteAndUnfavorite() throws Exception {
    String slug = create(a, "F " + s, "[]");
    String path = "/api/articles/" + slug + "/favorite";
    Reply fav = http.call("POST", path, b, null);
    assertThat(fav.status()).isEqualTo(200);
    assertThat(fav.body().at("/article/favorited").asBoolean()).isTrue();
    assertThat(fav.body().at("/article/favoritesCount").asInt()).isEqualTo(1);
    assertThat(http.call("POST", path, b, null).body().at("/article/favoritesCount").asInt())
        .isEqualTo(1);
    assertThat(
            http.call("GET", "/api/articles/" + slug, a, null)
                .body()
                .at("/article/favorited")
                .asBoolean())
        .isFalse();
    assertThat(
            jdbc.queryForObject(
                "SELECT count(*) FROM articles_users au JOIN articles ar ON ar.id = au.article_id"
                    + " WHERE ar.slug = ?",
                Integer.class,
                slug))
        .isEqualTo(1);
    Reply unfav = http.call("DELETE", path, b, null);
    assertThat(unfav.body().at("/article/favorited").asBoolean()).isFalse();
    assertThat(unfav.body().at("/article/favoritesCount").asInt()).isZero();
    assertThat(http.call("DELETE", path, b, null).status()).isEqualTo(200);
    assertThat(http.call("POST", "/api/articles/nope-" + s + "/favorite", b, null).status())
        .isEqualTo(500);
    assertThat(http.call("POST", path, null, null).status()).isEqualTo(401);
  }

  @Test
  void commentsCreateListAndDelete() throws Exception {
    String slug = create(a, "C " + s, "[]");
    HttpResponse<String> created =
        HttpClient.newHttpClient()
            .send(
                HttpRequest.newBuilder(
                        URI.create(
                            "http://localhost:" + port + "/api/articles/" + slug + "/comments"))
                    .header("Content-Type", "application/json")
                    .header("Authorization", b)
                    .POST(HttpRequest.BodyPublishers.ofString("{\"body\":\"hello " + s + "\"}"))
                    .build(),
                HttpResponse.BodyHandlers.ofString());
    assertThat(created.statusCode()).isEqualTo(201);
    String location = created.headers().firstValue("Location").orElseThrow();
    assertThat(location).matches("http://localhost:" + port + "/comments/\\d+");
    long id = Long.parseLong(location.substring(location.lastIndexOf('/') + 1));
    assertThat(jdbc.queryForObject("SELECT body FROM comments WHERE id = ?", String.class, id))
        .isEqualTo("hello " + s);

    Reply blank = http.call("POST", "/api/articles/" + slug + "/comments", b, "{\"body\":\"\"}");
    assertThat(blank.status()).isEqualTo(422);
    assertThat(blank.body().at("/body/0").asText()).isEqualTo("can't be blank");
    assertThat(
            http.call("POST", "/api/articles/nope-" + s + "/comments", b, "{\"body\":\"x\"}")
                .status())
        .isEqualTo(404);

    Reply list = http.call("GET", "/api/articles/" + slug + "/comments", a, null);
    assertThat(list.status()).isEqualTo(200);
    JsonNode mine = null;
    for (JsonNode c : list.body().get("comments")) {
      if (c.get("body").asText().equals("hello " + s)) {
        mine = c;
      }
    }
    assertThat(mine).isNotNull();
    assertThat(mine.get("author").get("username").asText()).isEqualTo("db_" + s);
    assertThat(mine.has("id")).isFalse();

    // RULE-023: another user's comment is not found and stays; the author deletes it
    assertThat(http.call("DELETE", "/api/articles/" + slug + "/comments/" + id, a, null).status())
        .isEqualTo(404);
    assertThat(http.call("DELETE", "/api/articles/" + slug + "/comments/" + id, b, null).status())
        .isEqualTo(204);
    assertThat(jdbc.queryForObject("SELECT count(*) FROM comments WHERE id = ?", Integer.class, id))
        .isZero();
  }
}
