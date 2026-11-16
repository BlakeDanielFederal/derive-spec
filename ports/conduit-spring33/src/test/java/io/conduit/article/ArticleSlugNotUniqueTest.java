package io.conduit.article;

import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-067: the slug index is not unique and the article text columns are nullable. */
class ArticleSlugNotUniqueTest extends ArticleApiTest {

    @Test
    void twoArticlesShareASlug() throws Exception {
        String jake = signedUp("jake");
        create(jake, "Same Title");
        create(jake, "Other");
        // title uniqueness is checked on create only, so a rename can duplicate a slug
        MvcResult renamed = update(jake, "other", "{\"article\":{\"title\":\"Same Title\"}}");
        assertThat(renamed.getResponse().getStatus()).isEqualTo(200);
        assertThat(jdbc.queryForList("SELECT slug FROM articles ORDER BY id", String.class))
                .containsExactly("same-title", "same-title");
        // a symbols-only title stores an empty slug
        create(jake, "!!!");
        assertThat(jdbc.queryForObject("SELECT slug FROM articles WHERE title = '!!!'", String.class)).isEmpty();

        // storage level: all four text columns accept NULL, and the slug index is not unique
        Long userId = jdbc.queryForObject("SELECT id FROM users", Long.class);
        jdbc.update("INSERT INTO articles (title, slug, description, body, user_id, created_at, updated_at) "
                + "VALUES (NULL, NULL, NULL, NULL, ?, now(), now())", userId);
        assertThat(count("articles")).isEqualTo(4);
        List<String> defs = jdbc.queryForList(
                "SELECT indexdef FROM pg_indexes WHERE tablename = 'articles' AND indexname = 'index_articles_on_slug'",
                String.class);
        assertThat(defs).singleElement().asString().doesNotContain("UNIQUE");
    }
}
