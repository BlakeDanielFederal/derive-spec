package io.conduit.article;

import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

/** RULE-005 and RULE-023: only the author may edit or delete (articles_controller.rb:37-55). */
class ArticleOwnershipTest extends ArticleApiTest {

    @Test
    void nonOwnerEditRejected() throws Exception {
        String jake = signedUp("jake");
        String anne = signedUp("anne");
        create(jake, "Mine", "t");
        Map<String, Object> before = jdbc.queryForMap("SELECT * FROM articles");
        MvcResult result = update(anne, "mine", "{\"article\":{\"title\":\"Hijack\",\"body\":\"x\"}}");
        assertThat(result.getResponse().getStatus()).isEqualTo(401);
        assertThat(result.getResponse().getContentAsString()).isEqualTo("{\"errors\":\"Unauthorized\"}");
        MvcResult patched = as(anne, jsonBody(org.springframework.test.web.servlet.request.MockMvcRequestBuilders
                .patch("/api/articles/mine"), "{\"article\":{\"body\":\"x\"}}"));
        assertThat(patched.getResponse().getStatus()).isEqualTo(401);
        assertThat(jdbc.queryForMap("SELECT * FROM articles")).isEqualTo(before);
        // the owner may edit; the reply lists the written attributes first (Rails attribute order)
        MvcResult own = update(jake, "mine", "{\"article\":{\"body\":\"new body\",\"title\":\"Mine\"}}");
        assertThat(own.getResponse().getStatus()).isEqualTo(200);
        assertThat(masked(own)).isEqualTo("{\"article\":{\"title\":\"Mine\",\"body\":\"new body\",\"slug\":\"mine\","
                + "\"description\":\"desc\",\"created_at\":\"<ts>\",\"updated_at\":\"<ts>\","
                + "\"author\":{\"username\":\"jake\",\"email\":\"jake@example.com\",\"image\":null,\"bio\":null},"
                + "\"favorited\":false,\"favoritesCount\":0,\"tagList\":[\"t\"]}}");
        MvcResult invalid = update(jake, "mine", "{\"article\":{\"body\":\"\"}}");
        assertThat(invalid.getResponse().getStatus()).isEqualTo(422);
        assertThat(invalid.getResponse().getContentAsString()).isEqualTo("{\"body\":[\"can't be blank\"]}");
    }

    @Test
    void ownerDeletes() throws Exception {
        String jake = signedUp("jake");
        String anne = signedUp("anne");
        create(jake, "Mine", "t");
        MvcResult refused = as(anne, delete("/api/articles/mine"));
        assertThat(refused.getResponse().getStatus()).isEqualTo(401);
        assertThat(count("articles")).isOne();
        MvcResult deleted = as(jake, delete("/api/articles/mine"));
        assertThat(deleted.getResponse().getStatus()).isEqualTo(204);
        assertThat(deleted.getResponse().getContentAsString()).isEmpty();
        assertThat(count("articles")).isZero();
        assertThat(count("articles_tags")).isZero();
        // the tag itself stays
        assertThat(count("tags")).isOne();
        org.assertj.core.api.Assertions.assertThatThrownBy(() -> as(jake, get("/api/articles/mine")))
                .hasRootCauseInstanceOf(io.conduit.common.LegacyServerError.class);
    }
}
