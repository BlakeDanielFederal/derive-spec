package io.conduit.config;

import io.conduit.common.LegacyServerError;
import io.conduit.support.ApiTest;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;

/**
 * Legacy config/routes.rb (RULE-065, RULE-066). {@code scope :api} (not a namespace) routes both
 * surfaces to the same controllers; Rails API-only apps generate no {@code new}/{@code edit}
 * routes, so {@code resources} declares index, show, create, update (PUT/PATCH) and destroy.
 * A declared route whose action the controller lacks is AbstractController::ActionNotFound (404,
 * raised before any before_action); an undeclared one is a RoutingError (404).
 */
class ApiRoutingSurfaceTest extends ApiTest {

    private static final String ARTICLE = "{\"article\":{\"title\":\"Hello World\",\"description\":\"d\",\"body\":\"b\",\"tagList\":[\"x\"]}}";

    private MvcResult as(String token, MockHttpServletRequestBuilder request) throws Exception {
        return perform(request.header("Authorization", "Token " + token));
    }

    private int status(MvcResult result) {
        return result.getResponse().getStatus();
    }

    private int anonymous(MockHttpServletRequestBuilder request) throws Exception {
        return status(perform(request));
    }

    // ---- RULE-065 -------------------------------------------------------------------------

    @Test
    void unprefixedCommentsRouteMatches() throws Exception {
        String jake = signedUp("jake");
        as(jake, jsonBody(post("/api/articles"), ARTICLE));
        as(jake, jsonBody(post("/api/articles/hello-world/comments"), "{\"body\":\"c\"}"));
        // index, create and destroy exist on CommentsController: authorization runs first (401) ...
        assertThat(anonymous(get("/comments"))).isEqualTo(401);
        assertThat(anonymous(get("/comments.json"))).isEqualTo(401);
        assertThat(anonymous(jsonBody(post("/comments"), "{\"body\":\"x\"}"))).isEqualTo(401);
        assertThat(anonymous(delete("/comments/1"))).isEqualTo(401);
        // ... then set_article! does find_by_slug!(nil): RecordNotFound, 404
        assertThat(status(as(jake, get("/comments")))).isEqualTo(404);
        assertThat(status(as(jake, jsonBody(post("/comments"), "{\"body\":\"x\"}")))).isEqualTo(404);
        assertThat(status(as(jake, delete("/comments/1")))).isEqualTo(404);
        // show and update are routed but the controller has no such action: 404 before authorization
        assertThat(anonymous(get("/comments/1"))).isEqualTo(404);
        assertThat(anonymous(put("/comments/1"))).isEqualTo(404);
        assertThat(anonymous(patch("/comments/1"))).isEqualTo(404);
        assertThat(anonymous(get("/comments/new"))).isEqualTo(404);
        // no edit route in an API-only app
        assertThat(status(as(jake, get("/comments/1/edit")))).isEqualTo(404);
        assertThat(count("comments")).isEqualTo(1);
    }

    @Test
    void unprefixedTagsWriteRouteMatches() throws Exception {
        String jake = signedUp("jake");
        as(jake, jsonBody(post("/api/articles"), ARTICLE));
        // index is public on both surfaces
        MvcResult index = perform(get("/tags"));
        assertThat(status(index)).isEqualTo(200);
        assertThat(index.getResponse().getContentAsString()).isEqualTo("{\"tags\":[\"x\"]}");
        assertThat(perform(get("/tags.json")).getResponse().getContentAsString()).isEqualTo("{\"tags\":[\"x\"]}");
        // create, update and destroy (and show) are routed but TagsController has only index: 404
        assertThat(status(as(jake, jsonBody(post("/tags"), "{\"tag\":{\"name\":\"y\"}}")))).isEqualTo(404);
        assertThat(status(as(jake, jsonBody(put("/tags/1"), "{\"tag\":{\"name\":\"y\"}}")))).isEqualTo(404);
        assertThat(status(as(jake, jsonBody(patch("/tags/1"), "{\"tag\":{\"name\":\"y\"}}")))).isEqualTo(404);
        assertThat(status(as(jake, delete("/tags/1")))).isEqualTo(404);
        assertThat(anonymous(get("/tags/1"))).isEqualTo(404);
        assertThat(jdbc.queryForObject("SELECT name FROM tags", String.class)).isEqualTo("x");
    }

    @Test
    void unprefixedArticlesRouteMatches() throws Exception {
        String jake = signedUp("jake");
        // every ArticlesController action requires a token on this surface too
        assertThat(anonymous(get("/articles"))).isEqualTo(401);
        assertThat(anonymous(jsonBody(post("/articles"), ARTICLE))).isEqualTo(401);
        assertThat(anonymous(get("/articles/1"))).isEqualTo(401);
        assertThat(anonymous(put("/articles/1"))).isEqualTo(401);
        assertThat(anonymous(delete("/articles/1"))).isEqualTo(401);
        // create and index behave as under /api
        MvcResult created = as(jake, jsonBody(post("/articles"), ARTICLE));
        assertThat(status(created)).isEqualTo(200);
        assertThat(body(created).at("/article/slug").asText()).isEqualTo("hello-world");
        MvcResult index = as(jake, get("/articles"));
        assertThat(status(index)).isEqualTo(200);
        assertThat(body(index).at("/articlesCount").asInt()).isEqualTo(1);
        assertThat(body(as(jake, get("/articles.json"))).at("/articles/0/slug").asText()).isEqualTo("hello-world");
        assertThat(index.getResponse().getContentAsString())
                .isEqualTo(as(jake, get("/api/articles")).getResponse().getContentAsString());
        // there is no feed collection route outside /api: /articles/feed is show (nil article, 500)
        assertThatThrownBy(() -> as(jake, get("/articles/feed"))).hasRootCauseInstanceOf(LegacyServerError.class);
        // and no favorite route outside /api
        assertThat(status(as(jake, post("/articles/hello-world/favorite")))).isEqualTo(404);
        assertThat(status(as(jake, get("/articles/1/edit")))).isEqualTo(404);
        assertThat(count("articles")).isEqualTo(1);
    }

    @Test
    void articlesIdentifiedDifferentlyOnTheTwoSurfaces() throws Exception {
        String jake = signedUp("jake");
        as(jake, jsonBody(post("/api/articles"), ARTICLE));
        // /api/articles/:slug finds the article by its slug
        assertThat(body(as(jake, get("/api/articles/hello-world"))).at("/article/title").asText()).isEqualTo("Hello World");
        // /articles/:id: the controller reads params[:slug], which this route never sets, so neither
        // the id nor the slug finds the article and every member action raises (500)
        for (String id : new String[] {"1", "hello-world", "new", "1.json"}) {
            assertThatThrownBy(() -> as(jake, get("/articles/" + id))).hasRootCauseInstanceOf(LegacyServerError.class);
        }
        assertThatThrownBy(() -> as(jake, jsonBody(put("/articles/1"), "{\"article\":{\"title\":\"X\"}}")))
                .hasRootCauseInstanceOf(LegacyServerError.class);
        assertThatThrownBy(() -> as(jake, jsonBody(patch("/articles/hello-world"), "{\"article\":{\"title\":\"X\"}}")))
                .hasRootCauseInstanceOf(LegacyServerError.class);
        assertThatThrownBy(() -> as(jake, delete("/articles/1"))).hasRootCauseInstanceOf(LegacyServerError.class);
        assertThat(jdbc.queryForObject("SELECT title FROM articles", String.class)).isEqualTo("Hello World");
    }

    // ---- RULE-066 -------------------------------------------------------------------------

    @Test
    void matchingRouteIsDispatched() throws Exception {
        assertThat(status(register("jake"))).isEqualTo(201);                 // users#create
        String jake = body(login("jake@example.com", PASSWORD)).get("token").asText(); // authentication#login
        signedUp("jane");
        assertThat(status(as(jake, get("/api/user")))).isEqualTo(200);        // users#current
        assertThat(status(as(jake, jsonBody(put("/api/user"),
                "{\"user\":{\"bio\":\"b\",\"password\":\"" + PASSWORD + "\"}}")))).isEqualTo(200); // custom_update
        assertThat(status(as(jake, jsonBody(post("/api/articles"), ARTICLE)))).isEqualTo(200);
        assertThat(status(as(jake, post("/api/articles/hello-world/favorite")))).isEqualTo(200);
        assertThat(status(as(jake, delete("/api/articles/hello-world/favorite")))).isEqualTo(200);
        assertThat(status(as(jake, get("/api/articles/feed")))).isEqualTo(200);
        assertThat(status(as(jake, jsonBody(post("/api/articles/hello-world/comments"), "{\"body\":\"c\"}")))).isEqualTo(201);
        assertThat(status(as(jake, get("/api/articles/hello-world/comments")))).isEqualTo(200);
        assertThat(status(as(jake, delete("/api/articles/hello-world/comments/1")))).isEqualTo(204);
        assertThat(status(as(jake, get("/api/profiles/jane")))).isEqualTo(200);
        assertThat(status(as(jake, post("/api/profiles/jane/follow")))).isEqualTo(200);
        assertThat(status(as(jake, delete("/api/profiles/jane/follow")))).isEqualTo(200);
        assertThat(status(perform(get("/api/tags")))).isEqualTo(200);
        assertThat(status(perform(get("/api/user")))).isEqualTo(401);       // route matched, controller refuses
    }

    @Test
    void articlesIdentifiedBySlug() throws Exception {
        String jake = signedUp("jake");
        as(jake, jsonBody(post("/api/articles"), ARTICLE));
        assertThat(body(as(jake, get("/api/articles/hello-world"))).at("/article/slug").asText()).isEqualTo("hello-world");
        assertThat(status(as(jake, jsonBody(patch("/api/articles/hello-world"), "{\"article\":{\"body\":\"n\"}}"))))
                .isEqualTo(200);
        // the numeric id is not an identifier under /api
        assertThatThrownBy(() -> as(jake, get("/api/articles/1"))).hasRootCauseInstanceOf(LegacyServerError.class);
    }

    @Test
    void profilesIdentifiedByUsername() throws Exception {
        String jake = signedUp("jake");
        MvcResult shown = as(jake, get("/api/profiles/jake"));
        assertThat(status(shown)).isEqualTo(200);
        assertThat(body(shown).at("/profile/username").asText()).isEqualTo("jake");
    }

    @Test
    void usersLimitedToShowAndCreate() throws Exception {
        String jake = signedUp("jake");
        // index, update and destroy are not routed on the users resource
        assertThat(status(as(jake, get("/api/users")))).isEqualTo(404);
        assertThat(status(as(jake, jsonBody(put("/api/users/1"), "{\"user\":{\"bio\":\"b\"}}")))).isEqualTo(404);
        assertThat(status(as(jake, jsonBody(patch("/api/users/1"), "{\"user\":{\"bio\":\"b\"}}")))).isEqualTo(404);
        assertThat(status(as(jake, delete("/api/users/1")))).isEqualTo(404);
        // show is routed but UsersController has no show action: ActionNotFound, 404
        assertThat(status(as(jake, get("/api/users/1")))).isEqualTo(404);
        assertThat(count("users")).isEqualTo(1);
    }

    @Test
    void unmatchedRoute() throws Exception {
        String jake = signedUp("jake");
        as(jake, jsonBody(post("/api/articles"), ARTICLE));
        for (MockHttpServletRequestBuilder request : new MockHttpServletRequestBuilder[] {
                get("/nothing"), get("/api/nothing"), get("/api/tags/1"), post("/api/tags"),
                get("/api/articles/hello-world/edit"), get("/api/articles/hello-world/comments/1"),
                put("/api/articles/hello-world/comments/1"), get("/api/articles/hello-world/favorite"),
                get("/api/auth/login"), delete("/api/user")}) {
            assertThat(status(as(jake, request))).as(request.toString()).isEqualTo(404);
        }
    }
}
