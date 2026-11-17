package io.conduit.user;

import io.conduit.support.ApiTest;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;

/** RULE-056: the user's public representation is limited to email, username, bio and image. */
class UserJsonTest extends ApiTest {

    @Test
    void serializedUserHasOnlyTheSafeFields() throws Exception {
        User user = new User("jake", "jake@x.io", "secret123");
        user.setBio("b");
        assertThat(UserJson.of(user)).containsOnlyKeys("username", "email", "image", "bio");
        assertThat(UserJson.rooted(user)).containsOnlyKeys("user");

        // every response that includes a user: registration, login, current user, update
        MvcResult created = register("jake");
        String token = body(login("jake@example.com", PASSWORD)).get("token").asText();
        MvcResult current = perform(get("/api/user").header("Authorization", "Token " + token));
        MvcResult updated = perform(jsonBody(put("/api/user"), "{\"user\":{\"bio\":\"b\",\"password\":\"secret123\"}}")
                .header("Authorization", "Token " + token));
        for (MvcResult r : new MvcResult[]{created, current, updated}) {
            assertThat(body(r).get("user").fieldNames()).toIterable().containsExactlyInAnyOrder("username", "email", "image", "bio");
        }
        assertThat(body(login("jake@example.com", PASSWORD)).fieldNames()).toIterable()
                .containsExactlyInAnyOrder("username", "email", "image", "bio", "token");
        String all = created.getResponse().getContentAsString() + current.getResponse().getContentAsString()
                + updated.getResponse().getContentAsString();
        assertThat(all).doesNotContain("password").doesNotContain("\"id\"").doesNotContain("created_at")
                .doesNotContain("$2a$");
    }
}
