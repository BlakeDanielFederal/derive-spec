package io.conduit.auth;

import io.conduit.support.ApiTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.web.servlet.MvcResult;

import java.time.Instant;
import java.util.HashMap;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;

/** RULE-046: bearer token required for API access (ApplicationController#authorize_request). */
class BearerTokenTest extends ApiTest {

    private static final String UNAUTHORIZED = "{\"errors\":\"Unauthorized\"}";

    @Autowired
    private JsonWebToken jwt;

    private void assertUnauthorized(MvcResult result) throws Exception {
        assertThat(result.getResponse().getStatus()).isEqualTo(401);
        assertThat(result.getResponse().getContentAsString()).isEqualTo(UNAUTHORIZED);
    }

    @Test
    void missingHeaderIsUnauthorized() throws Exception {
        assertUnauthorized(perform(get("/api/user")));
        // the token is checked before the body is read
        assertUnauthorized(perform(jsonBody(put("/api/user"), "not json")));
    }

    @Test
    void invalidTokenIsUnauthorized() throws Exception {
        String token = signedUp("jake");
        for (String header : new String[]{"Token garbage", "Token " + token + "x", "", "   ", "Token",
                "Token " + jwt.encode(new HashMap<>(Map.of("user_id", 1)), Instant.now().minusSeconds(60))}) {
            assertUnauthorized(perform(get("/api/user").header("Authorization", header)));
        }
    }

    @Test
    void deletedUserIsUnauthorized() throws Exception {
        String token = signedUp("jake");
        assertThat(perform(get("/api/user").header("Authorization", "Token " + token)).getResponse().getStatus())
                .isEqualTo(200);
        jdbc.update("DELETE FROM users WHERE username = 'jake'");
        assertUnauthorized(perform(get("/api/user").header("Authorization", "Token " + token)));
        // a token without user_id is RecordNotFound too
        String noUser = jwt.encode(new HashMap<>(Map.of("sub", 1)));
        assertUnauthorized(perform(get("/api/user").header("Authorization", "Token " + noUser)));
    }

    @Test
    void anySchemePrefixIsAccepted() throws Exception {
        String token = signedUp("jake");
        for (String header : new String[]{"Token " + token, "Bearer " + token, token, "Foo Bar " + token,
                "  Token   " + token + "  "}) {
            MvcResult result = perform(get("/api/user").header("Authorization", header));
            assertThat(result.getResponse().getStatus()).as(header).isEqualTo(200);
            assertThat(body(result).at("/user/username").asText()).isEqualTo("jake");
        }
    }
}
