package io.conduit.api;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.api.support.Http;
import io.conduit.api.support.Http.Reply;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

/** Article authoring over HTTP against PostgreSQL (RULE-001, 004, 013, 014, 019, 021, 028, 057). */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
class ArticlesEndToEndTest {

  @LocalServerPort int port;
  @Autowired JdbcTemplate jdbc;
  Http http;
  String s;

  @BeforeEach
  void setUp() {
    http = new Http(port);
    s = UUID.randomUUID().toString().substring(0, 8);
  }

  String article(String title, String tagList) {
    return "{\"article\":{\"title\":\""
        + title
        + "\",\"description\":\"d\",\"body\":\"b\""
        + (tagList == null ? "" : ",\"tagList\":" + tagList)
        + "}}";
  }

  @Test
  void createShowUpdateAndDelete() throws Exception {
    String owner = "Token " + http.registerAndLogin("ao_" + s);
    String other = "Token " + http.registerAndLogin("ax_" + s);
    String title = "E2E Ça va, " + s + "!";
    String slug = "e2e-ca-va-" + s;

    Reply created =
        http.call(
            "POST",
            "/api/articles",
            owner,
            article(title, "[\"e2e-" + s + "\",\"e2e-" + s + "\"]"));
    assertThat(created.status()).isEqualTo(200);
    assertThat(created.body().at("/article/slug").asText()).isEqualTo(slug);
    assertThat(created.body().at("/article/author/username").asText()).isEqualTo("ao_" + s);
    assertThat(created.body().at("/article/favorited").asBoolean()).isFalse();
    assertThat(created.body().at("/article/favoritesCount").asLong()).isZero();
    assertThat(created.body().at("/article/tagList").size()).isEqualTo(2);
    assertThat(created.body().at("/article/created_at").asText())
        .matches("\\d{4}-\\d\\d-\\d\\dT\\d\\d:\\d\\d:\\d\\d\\.\\d{3}Z");
    assertThat(
            jdbc.queryForObject("SELECT count(*) FROM tags WHERE name = ?", Long.class, "e2e-" + s))
        .isOne();

    assertThat(http.call("POST", "/api/articles", owner, article(title, "[]")).status())
        .isEqualTo(422);
    assertThat(http.call("GET", "/api/articles/" + slug, null, null).status()).isEqualTo(401);
    Reply shown = http.call("GET", "/api/articles/" + slug, other, null);
    assertThat(shown.status()).isEqualTo(200);
    assertThat(shown.body().at("/article/title").asText()).isEqualTo(title);

    assertThat(
            http.call("PUT", "/api/articles/" + slug, other, "{\"article\":{\"body\":\"x\"}}")
                .status())
        .isEqualTo(401);
    Reply invalid =
        http.call("PUT", "/api/articles/" + slug, owner, "{\"article\":{\"body\":\"\"}}");
    assertThat(invalid.status()).isEqualTo(422);
    assertThat(invalid.body().has("body")).isTrue();
    assertThat(
            http.call("PUT", "/api/articles/" + slug, owner, "{\"article\":{\"tagList\":[\"t\"]}}")
                .status())
        .isEqualTo(500);

    Reply renamed =
        http.call(
            "PUT",
            "/api/articles/" + slug,
            owner,
            "{\"article\":{\"title\":\"Renamed " + s + "\"}}");
    assertThat(renamed.status()).isEqualTo(200);
    String newSlug = "renamed-" + s;
    assertThat(renamed.body().at("/article/slug").asText()).isEqualTo(newSlug);
    assertThat(renamed.body().at("/article/body").asText()).isEqualTo("b");
    assertThat(renamed.body().at("/article/updated_at").asText())
        .isNotEqualTo(created.body().at("/article/updated_at").asText());
    assertThat(http.call("GET", "/api/articles/" + slug, owner, null).status()).isEqualTo(500);

    assertThat(http.call("DELETE", "/api/articles/" + newSlug, other, null).status())
        .isEqualTo(401);
    assertThat(http.call("DELETE", "/api/articles/" + newSlug, owner, null).status())
        .isEqualTo(204);
    assertThat(
            jdbc.queryForObject(
                "SELECT count(*) FROM articles WHERE slug = ?", Long.class, newSlug))
        .isZero();
  }

  @Test
  void createWithoutATagListAnswers500AndKeepsTheArticleAsLegacyDoes() throws Exception {
    String owner = "Token " + http.registerAndLogin("an_" + s);
    assertThat(http.call("POST", "/api/articles", owner, article("No tags " + s, null)).status())
        .isEqualTo(500);
    assertThat(
            jdbc.queryForObject(
                "SELECT count(*) FROM articles WHERE slug = ?", Long.class, "no-tags-" + s))
        .isOne();
    assertThat(
            http.call("GET", "/api/articles/no-tags-" + s, owner, null)
                .body()
                .at("/article/tagList")
                .size())
        .isZero();
  }
}
