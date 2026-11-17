package io.conduit.user;

import io.conduit.support.ApiTest;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;

/** RULE-029: update own account (UsersController#custom_update), plus GET /api/user. */
class UpdateOwnAccountTest extends ApiTest {

    private MvcResult update(String token, String body) throws Exception {
        return perform(jsonBody(put("/api/user"), body).header("Authorization", "Token " + token));
    }

    @Test
    void updateFailingValidationIs422WithBareErrorsAndChangesNothing() throws Exception {
        String token = signedUp("jake");
        String before = jdbc.queryForMap("SELECT username, password_digest, bio FROM users").toString();
        // the password is required on every save (legacy validates :password, presence: true)
        MvcResult noPassword = update(token, "{\"user\":{\"bio\":\"new\"}}");
        assertThat(noPassword.getResponse().getStatus()).isEqualTo(422);
        assertThat(noPassword.getResponse().getContentAsString()).isEqualTo("{\"password\":[\"can't be blank\"]}");
        MvcResult blankName = update(token, "{\"user\":{\"username\":\"\",\"password\":\"secret123\"}}");
        assertThat(blankName.getResponse().getStatus()).isEqualTo(422);
        assertThat(blankName.getResponse().getContentAsString()).isEqualTo("{\"username\":[\"can't be blank\"]}");
        assertThat(jdbc.queryForMap("SELECT username, password_digest, bio FROM users").toString()).isEqualTo(before);
    }

    @Test
    void updateChangesOnlyTheAuthenticatedUsersOwnAccount() throws Exception {
        String jake = signedUp("jake");
        signedUp("anne");
        // a client-supplied id is ignored; the password changes with no current-password check
        MvcResult result = update(jake, "{\"user\":{\"id\":2,\"bio\":\"I like to skateboard\",\"image\":\"i.png\","
                + "\"password\":\"newpass1\"}}");
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        assertThat(result.getResponse().getContentAsString()).isEqualTo(
                "{\"user\":{\"username\":\"jake\",\"email\":\"jake@example.com\",\"image\":\"i.png\",\"bio\":\"I like to skateboard\"}}");
        Map<String, Object> anne = jdbc.queryForMap("SELECT bio FROM users WHERE username = 'anne'");
        assertThat(anne.get("bio")).isNull();
        assertThat(login("jake@example.com", "newpass1").getResponse().getStatus()).isEqualTo(200);
        assertThat(login("jake@example.com", PASSWORD).getResponse().getStatus()).isEqualTo(401);
        MvcResult current = perform(get("/api/user").header("Authorization", "Token " + jake));
        assertThat(body(current).at("/user/bio").asText()).isEqualTo("I like to skateboard");
    }
}
