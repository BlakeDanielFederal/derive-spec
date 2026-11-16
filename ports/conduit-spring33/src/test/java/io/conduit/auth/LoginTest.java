package io.conduit.auth;

import com.fasterxml.jackson.databind.JsonNode;
import io.conduit.support.ApiTest;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-006: login with email and password (AuthenticationController#login). */
class LoginTest extends ApiTest {

    @Test
    void unknownEmailIsUnauthorized() throws Exception {
        MvcResult result = login("nobody@example.com", PASSWORD);
        assertThat(result.getResponse().getStatus()).isEqualTo(401);
        assertThat(result.getResponse().getContentAsString()).isEqualTo("{\"error\":\"Unauthorized\"}");
    }

    @Test
    void wrongPasswordIsUnauthorizedIdenticallyToUnknownEmail() throws Exception {
        register("jake");
        MvcResult wrong = login("jake@example.com", "not-the-password");
        MvcResult unknown = login("nobody@example.com", PASSWORD);
        assertThat(wrong.getResponse().getStatus()).isEqualTo(401);
        assertThat(wrong.getResponse().getContentAsString()).isEqualTo("{\"error\":\"Unauthorized\"}")
                .isEqualTo(unknown.getResponse().getContentAsString());
    }

    @Test
    void correctCredentialsReturnUserFieldsAndTokenNotNested() throws Exception {
        register("jake");
        MvcResult result = login("jake@example.com", PASSWORD);
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        JsonNode body = body(result);
        assertThat(body.fieldNames()).toIterable().containsExactly("username", "email", "image", "bio", "token");
        assertThat(body.get("username").asText()).isEqualTo("jake");
        assertThat(body.get("token").asText()).matches("^eyJhbGciOiJIUzI1NiJ9\\.[\\w-]+\\.[\\w-]+$");
    }

    @Test
    void missingCredentialsAreUnauthorizedNotAnError() throws Exception {
        MvcResult result = perform(jsonBody(org.springframework.test.web.servlet.request.MockMvcRequestBuilders
                .post("/api/auth/login"), "{}"));
        assertThat(result.getResponse().getStatus()).isEqualTo(401);
        assertThat(result.getResponse().getContentAsString()).isEqualTo("{\"error\":\"Unauthorized\"}");
    }
}
