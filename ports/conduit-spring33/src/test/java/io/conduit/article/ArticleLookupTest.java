package io.conduit.article;

import io.conduit.common.LegacyServerError;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

/** RULE-013: ArticlesController#set_article! finds by slug with no not-found handling. */
class ArticleLookupTest extends ArticleApiTest {

    @Test
    void slugMatchesAnArticle() throws Exception {
        String jake = signedUp("jake");
        create(jake, "First");
        create(jake, "Second", "x");
        MvcResult shown = as(jake, get("/api/articles/second"));
        assertThat(shown.getResponse().getStatus()).isEqualTo(200);
        assertThat(body(shown).at("/article/title").asText()).isEqualTo("Second");
        assertThat(body(shown).at("/article/tagList").toString()).isEqualTo("[\"x\"]");
        MvcResult updated = update(jake, "first", "{\"article\":{\"body\":\"changed\"}}");
        assertThat(body(updated).at("/article/title").asText()).isEqualTo("First");
        assertThat(jdbc.queryForObject("SELECT body FROM articles WHERE slug = 'first'", String.class)).isEqualTo("changed");
        assertThat(jdbc.queryForObject("SELECT body FROM articles WHERE slug = 'second'", String.class)).isEqualTo("body");
        // every ArticlesController action requires a token, show included
        MvcResult anonymous = perform(get("/api/articles/second"));
        assertThat(anonymous.getResponse().getStatus()).isEqualTo(401);
        assertThat(anonymous.getResponse().getContentAsString()).isEqualTo("{\"errors\":\"Unauthorized\"}");
    }

    @Test
    void noArticleMatches() throws Exception {
        String jake = signedUp("jake");
        create(jake, "First");
        // the request fails without returning an article (legacy raises on the nil article)
        assertThatThrownBy(() -> as(jake, get("/api/articles/nope"))).hasRootCauseInstanceOf(LegacyServerError.class);
        assertThatThrownBy(() -> update(jake, "nope", "{\"article\":{\"title\":\"X\"}}"))
                .hasRootCauseInstanceOf(LegacyServerError.class);
        assertThatThrownBy(() -> as(jake, delete("/api/articles/nope"))).hasRootCauseInstanceOf(LegacyServerError.class);
        assertThat(jdbc.queryForObject("SELECT title FROM articles", String.class)).isEqualTo("First");
    }
}
