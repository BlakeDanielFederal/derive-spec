package io.conduit.article;

import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/** RULE-025: ArticlesController#create (app/controllers/articles_controller.rb:25-35). */
class ArticleCreationTest extends ArticleApiTest {

    @Test
    void successfulCreation() throws Exception {
        String jake = signedUp("jake");
        MvcResult result = create(jake, "How to train your dragon", "dragons", "training");
        // legacy renders 200 (not 201): as_json minus id/user_id, then author, favorited, favoritesCount, tagList
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        assertThat(masked(result)).isEqualTo("{\"article\":{\"title\":\"How to train your dragon\","
                + "\"slug\":\"how-to-train-your-dragon\",\"description\":\"desc\",\"body\":\"body\","
                + "\"created_at\":\"<ts>\",\"updated_at\":\"<ts>\","
                + "\"author\":{\"username\":\"jake\",\"email\":\"jake@example.com\",\"image\":null,\"bio\":null},"
                + "\"favorited\":false,\"favoritesCount\":0,\"tagList\":[\"dragons\",\"training\"]}}");
        assertThat(count("articles")).isOne();
        assertThat(tagNamesOf("how-to-train-your-dragon")).containsExactly("dragons", "training");
        // validation failures render the bare errors hash with 422
        MvcResult invalid = as(jake, jsonBody(post("/api/articles"),
                "{\"article\":{\"title\":\"\",\"description\":\"\",\"body\":\"\",\"tagList\":[]}}"));
        assertThat(invalid.getResponse().getStatus()).isEqualTo(422);
        assertThat(invalid.getResponse().getContentAsString()).isEqualTo(
                "{\"title\":[\"can't be blank\"],\"description\":[\"can't be blank\"],\"body\":[\"can't be blank\"]}");
        MvcResult taken = create(jake, "How to train your dragon");
        assertThat(taken.getResponse().getStatus()).isEqualTo(422);
        assertThat(taken.getResponse().getContentAsString()).isEqualTo("{\"title\":[\"has already been taken\"]}");
        assertThat(count("articles")).isOne();
    }

    @Test
    void missingArticlePayload() throws Exception {
        String jake = signedUp("jake");
        assertThat(as(jake, jsonBody(post("/api/articles"), "{}")).getResponse().getStatus()).isEqualTo(400);
        assertThat(as(jake, jsonBody(post("/api/articles"), "{\"article\":{}}")).getResponse().getStatus()).isEqualTo(400);
        assertThat(as(jake, jsonBody(post("/api/articles"), "{\"article\":null}")).getResponse().getStatus()).isEqualTo(400);
        assertThat(count("articles")).isZero();
        // without a token the request is refused before the payload is looked at
        assertThat(perform(jsonBody(post("/api/articles"), "{}")).getResponse().getStatus()).isEqualTo(401);
    }

    @Test
    void missingTagListSavesTheArticleThenFails() throws Exception {
        String jake = signedUp("jake");
        // legacy: the article is saved, then sync_tags(nil) raises NoMethodError (500)
        assertThatThrownBy(() -> as(jake, jsonBody(post("/api/articles"),
                "{\"article\":{\"title\":\"No Tags\",\"description\":\"d\",\"body\":\"b\"}}")))
                .hasRootCauseInstanceOf(io.conduit.common.LegacyServerError.class);
        assertThat(jdbc.queryForObject("SELECT slug FROM articles", String.class)).isEqualTo("no-tags");
        // the JSON params wrapper wraps top-level article columns (tagList is not one)
        assertThatThrownBy(() -> as(jake, jsonBody(post("/api/articles"),
                "{\"title\":\"Wrapped\",\"description\":\"d\",\"body\":\"b\",\"tagList\":[\"x\"]}")))
                .hasRootCauseInstanceOf(io.conduit.common.LegacyServerError.class);
        assertThat(count("articles")).isEqualTo(2);
        assertThat(count("tags")).isZero();
    }
}
