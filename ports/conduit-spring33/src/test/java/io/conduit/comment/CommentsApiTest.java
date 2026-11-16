package io.conduit.comment;

import com.fasterxml.jackson.databind.JsonNode;
import io.conduit.support.ApiTest;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/**
 * Legacy CommentsController (app/controllers/comments_controller.rb) and Comment#as_json
 * (app/models/comment.rb:7-12): RULE-027, RULE-024, RULE-052, RULE-003.
 */
class CommentsApiTest extends ApiTest {

    static final String TS = "\\d{4}-\\d\\d-\\d\\dT\\d\\d:\\d\\d:\\d\\d\\.\\d{3}Z";

    private MvcResult as(String token, MockHttpServletRequestBuilder request) throws Exception {
        return perform(request.header("Authorization", "Token " + token));
    }

    private void article(String token, String title) throws Exception {
        as(token, jsonBody(post("/api/articles"), "{\"article\":{\"title\":\"" + title
                + "\",\"description\":\"d\",\"body\":\"b\",\"tagList\":[]}}"));
    }

    private MvcResult comment(String token, String slug, String json) throws Exception {
        return as(token, jsonBody(post("/api/articles/" + slug + "/comments"), json));
    }

    private static String masked(MvcResult result) throws Exception {
        return result.getResponse().getContentAsString().replaceAll("\"" + TS + "\"", "\"<ts>\"");
    }

    private Long commentId(String body) {
        return jdbc.queryForObject("SELECT id FROM comments WHERE body = ?", Long.class, body);
    }

    // ---- RULE-027 -------------------------------------------------------------------------

    @Test
    void successfulCreation() throws Exception {
        String jake = signedUp("jake");
        String jane = signedUp("jane");
        article(jake, "Post");
        MvcResult created = comment(jane, "post", "{\"body\":\"Nice\"}");
        assertThat(created.getResponse().getStatus()).isEqualTo(201);
        assertThat(created.getResponse().getHeader("Location")).isEqualTo("http://localhost/comments/" + commentId("Nice"));
        assertThat(masked(created)).isEqualTo("{\"body\":\"Nice\",\"article_id\":1,\"created_at\":\"<ts>\","
                + "\"updated_at\":\"<ts>\",\"author\":{\"username\":\"jane\",\"email\":\"jane@example.com\","
                + "\"image\":null,\"bio\":null},\"following\":false}");
        assertThat(jdbc.queryForObject("SELECT u.username FROM comments c JOIN users u ON u.id = c.user_id",
                String.class)).isEqualTo("jane");
        // only a top-level body is permitted: a body nested under "comment" is ignored -> 422
        MvcResult nested = comment(jane, "post", "{\"comment\":{\"body\":\"Nested\"}}");
        assertThat(nested.getResponse().getStatus()).isEqualTo(422);
        assertThat(nested.getResponse().getContentAsString()).isEqualTo("{\"body\":[\"can't be blank\"]}");
        assertThat(comment(jane, "post", "{\"body\":\"  \"}").getResponse().getStatus()).isEqualTo(422);
        assertThat(comment(jane, "post", "{\"body\":[\"x\"]}").getResponse().getStatus()).isEqualTo(422);
        assertThat(comment(jane, "post", "{\"body\":{\"x\":1}}").getResponse().getStatus()).isEqualTo(422);
        assertThat(as(jane, post("/api/articles/post/comments")).getResponse().getStatus()).isEqualTo(422);
        // scalars are cast to the string column
        assertThat(body(comment(jane, "post", "{\"body\":5}")).get("body").asText()).isEqualTo("5");
        assertThat(body(comment(jane, "post", "{\"body\":true}")).get("body").asText()).isEqualTo("t");
        // unknown article: find_by_slug! raises RecordNotFound (404); no token: 401
        assertThat(comment(jane, "nope", "{\"body\":\"x\"}").getResponse().getStatus()).isEqualTo(404);
        assertThat(perform(jsonBody(post("/api/articles/post/comments"), "{\"body\":\"x\"}")).getResponse().getStatus())
                .isEqualTo(401);
        // a body query parameter wins over the JSON body (Rails merges query params over body params)
        assertThat(body(as(jane, jsonBody(post("/api/articles/post/comments").param("body", "q"), "{\"body\":\"j\"}")))
                .get("body").asText()).isEqualTo("q");
        assertThat(count("comments")).isEqualTo(4);
    }

    @Test
    void clientSuppliedAuthorIgnored() throws Exception {
        String jake = signedUp("jake");
        String jane = signedUp("jane");
        article(jake, "Post");
        MvcResult created = comment(jane, "post", "{\"body\":\"Mine\",\"user_id\":1,\"article_id\":99,\"id\":77}");
        assertThat(created.getResponse().getStatus()).isEqualTo(201);
        JsonNode json = body(created);
        assertThat(json.get("author").get("username").asText()).isEqualTo("jane");
        assertThat(json.get("article_id").asInt()).isEqualTo(1);
        assertThat(jdbc.queryForObject("SELECT user_id FROM comments", Long.class)).isEqualTo(2L);
        assertThat(commentId("Mine")).isNotEqualTo(77L);
    }

    // ---- RULE-024 -------------------------------------------------------------------------

    @Test
    void deletingOwnComment() throws Exception {
        String jake = signedUp("jake");
        article(jake, "Post");
        article(jake, "Other");
        comment(jake, "post", "{\"body\":\"one\"}");
        comment(jake, "post", "{\"body\":\"two\"}");
        MvcResult deleted = as(jake, delete("/api/articles/post/comments/" + commentId("one")));
        assertThat(deleted.getResponse().getStatus()).isEqualTo(204);
        assertThat(deleted.getResponse().getContentAsString()).isEmpty();
        // the article in the URL is not checked against the comment; the id is cast like to_i
        assertThat(as(jake, delete("/api/articles/other/comments/" + commentId("two") + "abc")).getResponse().getStatus())
                .isEqualTo(204);
        assertThat(count("comments")).isZero();
    }

    @Test
    void deletingAnotherUsersComment() throws Exception {
        String jake = signedUp("jake");
        String jane = signedUp("jane");
        article(jake, "Post");
        comment(jane, "post", "{\"body\":\"hers\"}");
        // looked up in the current user's comments only: RecordNotFound (404)
        assertThat(as(jake, delete("/api/articles/post/comments/" + commentId("hers"))).getResponse().getStatus())
                .isEqualTo(404);
        assertThat(as(jake, delete("/api/articles/post/comments/abc")).getResponse().getStatus()).isEqualTo(404);
        assertThat(as(jake, delete("/api/articles/nope/comments/1")).getResponse().getStatus()).isEqualTo(404);
        assertThat(perform(delete("/api/articles/post/comments/1")).getResponse().getStatus()).isEqualTo(401);
        assertThat(count("comments")).isOne();
    }

    // ---- RULE-052 -------------------------------------------------------------------------

    @Test
    void listRequestedForAnArticle() throws Exception {
        String jake = signedUp("jake");
        String jane = signedUp("jane");
        article(jake, "Post");
        article(jake, "Other");
        comment(jane, "post", "{\"body\":\"on post\"}");
        comment(jake, "other", "{\"body\":\"on other\"}");
        MvcResult listed = as(jane, get("/api/articles/post/comments"));
        assertThat(listed.getResponse().getStatus()).isEqualTo(200);
        assertThat(masked(listed)).isEqualTo("{\"comments\":["
                + "{\"body\":\"on post\",\"article_id\":1,\"created_at\":\"<ts>\",\"updated_at\":\"<ts>\","
                + "\"author\":{\"username\":\"jane\",\"email\":\"jane@example.com\",\"image\":null,\"bio\":null},"
                + "\"following\":false},"
                + "{\"body\":\"on other\",\"article_id\":2,\"created_at\":\"<ts>\",\"updated_at\":\"<ts>\","
                + "\"author\":{\"username\":\"jake\",\"email\":\"jake@example.com\",\"image\":null,\"bio\":null},"
                + "\"following\":false}]}");
        // the slug is still looked up (404 when unknown); a token is required
        assertThat(as(jane, get("/api/articles/nope/comments")).getResponse().getStatus()).isEqualTo(404);
        assertThat(perform(get("/api/articles/post/comments")).getResponse().getStatus()).isEqualTo(401);
    }

    // ---- RULE-003 -------------------------------------------------------------------------

    @Test
    void representationFields() throws Exception {
        String jake = signedUp("jake");
        article(jake, "Post");
        JsonNode json = body(comment(jake, "post", "{\"body\":\"x\"}"));
        assertThat(json.has("id")).isFalse();
        assertThat(json.has("user_id")).isFalse();
        assertThat(json.has("author")).isTrue();
        assertThat(json.has("following")).isTrue();
    }

    @Test
    void followingWhenTheAuthorsFollowingListIncludesTheViewer() throws Exception {
        String jake = signedUp("jake");
        article(jake, "Post");
        // on create the viewer is the author, so following = the author follows themself
        assertThat(body(comment(jake, "post", "{\"body\":\"before\"}")).get("following").asBoolean()).isFalse();
        as(jake, post("/api/profiles/jake/follow"));
        assertThat(body(comment(jake, "post", "{\"body\":\"after\"}")).get("following").asBoolean()).isTrue();
    }

    @Test
    void noViewer() throws Exception {
        String jake = signedUp("jake");
        article(jake, "Post");
        as(jake, post("/api/profiles/jake/follow"));
        comment(jake, "post", "{\"body\":\"x\"}");
        // the listing serializes Comment.all with no current user
        JsonNode listed = body(as(jake, get("/api/articles/post/comments"))).get("comments").get(0);
        assertThat(listed.get("following").asBoolean()).isFalse();
    }
}
