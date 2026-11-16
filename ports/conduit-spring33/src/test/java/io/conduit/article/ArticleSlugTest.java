package io.conduit.article;

import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-001: the slug is {@code title.parameterize}, set on every save (app/models/article.rb:43-45). */
class ArticleSlugTest extends ArticleApiTest {

    @Test
    void slugSetOnCreate() throws Exception {
        String jake = signedUp("jake");
        MvcResult result = create(jake, "Hello World Again");
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        assertThat(body(result).at("/article/slug").asText()).isEqualTo("hello-world-again");
        assertThat(jdbc.queryForObject("SELECT slug FROM articles", String.class)).isEqualTo("hello-world-again");
    }

    @Test
    void slugRecomputedOnUpdate() throws Exception {
        String jake = signedUp("jake");
        create(jake, "Hello World Again");
        MvcResult result = update(jake, "hello-world-again", "{\"article\":{\"title\":\"New Title\"}}");
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        assertThat(body(result).at("/article/slug").asText()).isEqualTo("new-title");
        assertThat(jdbc.queryForObject("SELECT slug FROM articles", String.class)).isEqualTo("new-title");
        // the old slug no longer resolves (rename breaks old links, design open question kept)
        assertThat(jdbc.queryForObject("SELECT count(*) FROM articles WHERE slug = 'hello-world-again'", Long.class)).isZero();
    }

    @Test
    void parameterizeMatchesRails() {
        assertThat(Parameterize.of("Hello World Again!")).isEqualTo("hello-world-again");
        assertThat(Parameterize.of("Ünïcödé — Straße & ½ !!_x_")).isEqualTo("unicode-strasse-_x_");
        assertThat(Parameterize.of("  --Foo__Bar--  ")).isEqualTo("foo__bar");
        assertThat(Parameterize.of("a\nb\tc")).isEqualTo("a-b-c");
        assertThat(Parameterize.of("!!!")).isEqualTo("");
        assertThat(Parameterize.of("日本語 title")).isEqualTo("title");
        assertThat(Parameterize.of("ÆØÅ æøå Þór")).isEqualTo("aeoa-aeoa-thor");
    }
}
