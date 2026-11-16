package io.conduit.article;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/**
 * RULE-002: Article#as_json(options, current_user) (app/models/article.rb:32-39). Single-article
 * responses pass the current user; listings and the feed render {@code {articles: @articles}},
 * whose elements are serialized with no current user, so favorited is always false there.
 */
class ArticleRepresentationTest extends ArticleApiTest {

    @Test
    void viewerHasFavoritedTheArticle() throws Exception {
        String jake = signedUp("jake");
        String jane = signedUp("jane");
        String john = signedUp("john");
        create(jake, "Liked", "t");
        as(john, post("/api/articles/liked/favorite"));
        JsonNode article = body(as(jane, post("/api/articles/liked/favorite"))).get("article");
        assertThat(article.get("favorited").asBoolean()).isTrue();
        assertThat(article.get("favoritesCount").asInt()).isEqualTo(2);
        assertThat(body(as(jane, get("/api/articles/liked"))).get("article").get("favorited").asBoolean()).isTrue();
    }

    @Test
    void viewerHasNotFavoritedTheArticle() throws Exception {
        String jake = signedUp("jake");
        String jane = signedUp("jane");
        create(jake, "Liked", "t");
        as(jane, post("/api/articles/liked/favorite"));
        JsonNode article = body(as(jake, get("/api/articles/liked"))).get("article");
        assertThat(article.get("favorited").asBoolean()).isFalse();
        assertThat(article.get("favoritesCount").asInt()).isOne();
    }

    @Test
    void noViewingUser() throws Exception {
        String jake = signedUp("jake");
        create(jake, "Liked", "t");
        as(jake, post("/api/articles/liked/favorite"));
        // the listing serializes each article with current_user = nil
        JsonNode listed = body(as(jake, get("/api/articles"))).get("articles").get(0);
        assertThat(listed.get("favorited").asBoolean()).isFalse();
        assertThat(listed.get("favoritesCount").asInt()).isOne();
    }

    @Test
    void internalIdentifiersOmitted() throws Exception {
        String jake = signedUp("jake");
        create(jake, "Tagged", "dragons", "angular");
        assertThat(masked(as(jake, get("/api/articles")))).isEqualTo("{\"articles\":[{\"title\":\"Tagged\","
                + "\"slug\":\"tagged\",\"description\":\"desc\",\"body\":\"body\","
                + "\"created_at\":\"<ts>\",\"updated_at\":\"<ts>\","
                + "\"author\":{\"username\":\"jake\",\"email\":\"jake@example.com\",\"image\":null,\"bio\":null},"
                + "\"favorited\":false,\"favoritesCount\":0,\"tagList\":[\"dragons\",\"angular\"]}],\"articlesCount\":1}");
    }
}
