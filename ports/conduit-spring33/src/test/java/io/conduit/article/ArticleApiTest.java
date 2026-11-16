package io.conduit.article;

import io.conduit.support.ApiTest;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import java.util.List;
import java.util.stream.Collectors;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;

/** HTTP helpers for the article authoring tests (legacy ArticlesController). */
abstract class ArticleApiTest extends ApiTest {

    /** A Rails as_json timestamp: ISO-8601, milliseconds, Z. */
    static final String TS = "\\d{4}-\\d\\d-\\d\\dT\\d\\d:\\d\\d:\\d\\d\\.\\d{3}Z";

    MvcResult as(String token, MockHttpServletRequestBuilder request) throws Exception {
        return perform(request.header("Authorization", "Token " + token));
    }

    MvcResult create(String token, String title, String... tags) throws Exception {
        String tagList = java.util.Arrays.stream(tags).map(t -> "\"" + t + "\"").collect(Collectors.joining(","));
        return as(token, jsonBody(post("/api/articles"), "{\"article\":{\"title\":\"" + title
                + "\",\"description\":\"desc\",\"body\":\"body\",\"tagList\":[" + tagList + "]}}"));
    }

    MvcResult update(String token, String slug, String body) throws Exception {
        return as(token, jsonBody(put("/api/articles/" + slug), body));
    }

    /** The response with every timestamp value replaced by {@code <ts>}. */
    String masked(MvcResult result) throws Exception {
        return result.getResponse().getContentAsString().replaceAll("\"" + TS + "\"", "\"<ts>\"");
    }

    List<String> tagNamesOf(String slug) {
        return jdbc.queryForList("SELECT t.name FROM articles_tags x JOIN tags t ON t.id = x.tag_id "
                + "JOIN articles a ON a.id = x.article_id WHERE a.slug = ? ORDER BY x.ctid", String.class, slug);
    }
}
