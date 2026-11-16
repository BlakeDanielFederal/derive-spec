package io.conduit.profile;

import io.conduit.support.ApiTest;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/**
 * Legacy ProfilesController (app/controllers/profiles_controller.rb) and its routes
 * (config/routes.rb:19-23): RULE-028, RULE-037, RULE-068.
 */
class ProfilesTest extends ApiTest {

    private static final String ANNE_NOT_FOLLOWED =
            "{\"profile\":{\"username\":\"anne\",\"bio\":null,\"image\":null,\"following\":false}}";
    private static final String ANNE_FOLLOWED =
            "{\"profile\":{\"username\":\"anne\",\"bio\":null,\"image\":null,\"following\":true}}";

    private MvcResult as(String token, MockHttpServletRequestBuilder request) throws Exception {
        return perform(request.header("Authorization", "Token " + token));
    }

    private long follows(String follower, String following) {
        Long n = jdbc.queryForObject("SELECT count(*) FROM followers f JOIN users a ON a.id = f.follower_id "
                + "JOIN users b ON b.id = f.following_id WHERE a.username = ? AND b.username = ?",
                Long.class, follower, following);
        return n == null ? 0 : n;
    }

    // RULE-028

    @Test
    void followViaProfileUsername() throws Exception {
        String jake = signedUp("jake");
        signedUp("anne");
        MvcResult result = as(jake, post("/api/profiles/anne/follow"));
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        assertThat(result.getResponse().getContentAsString()).isEqualTo(ANNE_FOLLOWED);
        assertThat(follows("jake", "anne")).isOne();
        // a repeated follow still reports the stored relationship, and adds no row
        MvcResult again = as(jake, post("/api/profiles/anne/follow"));
        assertThat(again.getResponse().getContentAsString()).isEqualTo(ANNE_FOLLOWED);
        assertThat(follows("jake", "anne")).isOne();
    }

    @Test
    void unfollowViaProfileUsername() throws Exception {
        String jake = signedUp("jake");
        signedUp("anne");
        as(jake, post("/api/profiles/anne/follow"));
        MvcResult result = as(jake, delete("/api/profiles/anne/follow"));
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        assertThat(result.getResponse().getContentAsString()).isEqualTo(ANNE_NOT_FOLLOWED);
        assertThat(follows("jake", "anne")).isZero();
        // the profile fields come from the target user
        perform(jsonBody(org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put("/api/user"),
                "{\"user\":{\"bio\":\"I like to skateboard\",\"image\":\"a.png\",\"password\":\"" + PASSWORD + "\"}}")
                .header("Authorization", "Token " + signedUpToken("anne")));
        MvcResult again = as(jake, delete("/api/profiles/anne/follow"));
        assertThat(again.getResponse().getContentAsString()).isEqualTo(
                "{\"profile\":{\"username\":\"anne\",\"bio\":\"I like to skateboard\",\"image\":\"a.png\",\"following\":false}}");
    }

    private String signedUpToken(String name) throws Exception {
        return body(login(name + "@example.com", PASSWORD)).get("token").asText();
    }

    // RULE-037

    @Test
    void postCreatesTheRelationship() throws Exception {
        String jake = signedUp("jake");
        signedUp("anne");
        assertThat(as(jake, post("/api/profiles/anne/follow")).getResponse().getStatus()).isEqualTo(200);
        assertThat(follows("jake", "anne")).isOne();
        // the scope adds no /profiles segment: /api/profiles/profiles/:username/follow is not routed
        assertThat(as(jake, post("/api/profiles/profiles/anne/follow")).getResponse().getStatus()).isEqualTo(404);
        // follow requires a token (only show skips authorization)
        MvcResult anonymous = perform(post("/api/profiles/anne/follow"));
        assertThat(anonymous.getResponse().getStatus()).isEqualTo(401);
        assertThat(anonymous.getResponse().getContentAsString()).isEqualTo("{\"errors\":\"Unauthorized\"}");
    }

    @Test
    void deleteRemovesTheRelationship() throws Exception {
        String jake = signedUp("jake");
        signedUp("anne");
        as(jake, post("/api/profiles/anne/follow"));
        assertThat(as(jake, delete("/api/profiles/anne/follow")).getResponse().getStatus()).isEqualTo(200);
        assertThat(follows("jake", "anne")).isZero();
        assertThat(perform(delete("/api/profiles/anne/follow")).getResponse().getStatus()).isEqualTo(401);
    }

    // RULE-068

    @Test
    void anonymousViewer() throws Exception {
        signedUp("anne");
        MvcResult result = perform(get("/api/profiles/anne"));
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        assertThat(result.getResponse().getContentAsString()).isEqualTo(ANNE_NOT_FOLLOWED);
        // a bad token is ignored: show skips authorization
        assertThat(perform(get("/api/profiles/anne").header("Authorization", "Token garbage"))
                .getResponse().getStatus()).isEqualTo(200);
        // Rails' optional (.:format) suffix
        assertThat(perform(get("/api/profiles/anne.json")).getResponse().getContentAsString()).isEqualTo(ANNE_NOT_FOLLOWED);
        assertThat(perform(get("/api/profiles/anne.a.b")).getResponse().getStatus()).isEqualTo(404);
    }

    @Test
    void authenticatedFollowerViewsProfile() throws Exception {
        String jake = signedUp("jake");
        signedUp("anne");
        as(jake, post("/api/profiles/anne/follow"));
        assertThat(follows("jake", "anne")).isOne();
        MvcResult result = as(jake, get("/api/profiles/anne"));
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        assertThat(result.getResponse().getContentAsString()).isEqualTo(ANNE_NOT_FOLLOWED);
    }
}
