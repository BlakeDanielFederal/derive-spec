package io.conduit.article;

import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;

/** RULE-043 (no state fields, hard delete) and RULE-044 (article timestamps). */
class ArticleLifecycleTest extends ArticleApiTest {

    @Test
    void deletionIsPermanent() throws Exception {
        String jake = signedUp("jake");
        create(jake, "Gone", "t");
        assertThat(as(jake, delete("/api/articles/gone")).getResponse().getStatus()).isEqualTo(204);
        assertThat(count("articles")).isZero();
        assertThat(jdbc.queryForList("SELECT column_name FROM information_schema.columns "
                + "WHERE table_name = 'articles' ORDER BY ordinal_position", String.class))
                .containsExactly("id", "title", "slug", "description", "body", "user_id", "created_at", "updated_at");
    }

    @Test
    void timestampsOnCreate() throws Exception {
        String jake = signedUp("jake");
        MvcResult result = create(jake, "Stamped");
        assertThat(body(result).at("/article/created_at").asText()).matches(TS);
        assertThat(body(result).at("/article/updated_at").asText()).isEqualTo(body(result).at("/article/created_at").asText());
        Map<String, Object> row = jdbc.queryForMap("SELECT created_at, updated_at FROM articles");
        assertThat(row.get("created_at")).isNotNull().isEqualTo(row.get("updated_at"));
        assertThat(jdbc.queryForList("SELECT is_nullable FROM information_schema.columns WHERE table_name = 'articles' "
                + "AND column_name IN ('created_at', 'updated_at')", String.class)).containsExactly("NO", "NO");
    }

    @Test
    void updatedTimeOnUpdate() throws Exception {
        String jake = signedUp("jake");
        MvcResult created = create(jake, "Stamped");
        Thread.sleep(5);
        MvcResult updated = update(jake, "stamped", "{\"article\":{\"body\":\"later\"}}");
        String createdAt = body(created).at("/article/created_at").asText();
        assertThat(body(updated).at("/article/created_at").asText()).isEqualTo(createdAt);
        assertThat(body(updated).at("/article/updated_at").asText()).matches(TS).isGreaterThan(createdAt);
        List<Map<String, Object>> rows = jdbc.queryForList("SELECT created_at, updated_at FROM articles");
        assertThat(rows).singleElement().satisfies(r -> assertThat(r.get("updated_at")).isNotNull());
    }
}
