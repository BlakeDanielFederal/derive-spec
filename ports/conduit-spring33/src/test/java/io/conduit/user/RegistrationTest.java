package io.conduit.user;

import com.fasterxml.jackson.databind.JsonNode;
import io.conduit.support.ApiTest;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/** RULE-008: user registration (UsersController#create). */
class RegistrationTest extends ApiTest {

    @Test
    void registrationFailingValidationIs422WithErrorsAndSavesNothing() throws Exception {
        MvcResult blank = perform(jsonBody(post("/api/users"), "{\"user\":{\"username\":\"\",\"email\":\"\",\"password\":\"\"}}"));
        assertThat(blank.getResponse().getStatus()).isEqualTo(422);
        assertThat(blank.getResponse().getContentAsString()).isEqualTo(
                "{\"errors\":{\"password\":[\"can't be blank\"],\"username\":[\"can't be blank\"],\"email\":[\"can't be blank\"]}}");
        register("jake");
        MvcResult taken = register("jake");
        assertThat(taken.getResponse().getStatus()).isEqualTo(422);
        assertThat(taken.getResponse().getContentAsString()).isEqualTo(
                "{\"errors\":{\"email\":[\"has already been taken\"],\"username\":[\"has already been taken\"]}}");
        assertThat(count("users")).isEqualTo(1);
    }

    @Test
    void registrationWithPermittedParametersCreatesTheAccount() throws Exception {
        MvcResult result = perform(jsonBody(post("/api/users"), "{\"user\":{\"username\":\"jake\",\"email\":\"jake@jake.jake\","
                + "\"password\":\"jakejake\",\"bio\":\"I work at statefarm\",\"image\":\"https://i.example/j.png\","
                + "\"id\":99,\"token\":\"x\",\"password_digest\":\"forged\",\"admin\":true}}"));
        assertThat(result.getResponse().getStatus()).isEqualTo(201);
        assertThat(result.getResponse().getHeader("Location")).endsWith("/api/users/1");
        assertThat(result.getResponse().getContentAsString()).isEqualTo("{\"user\":{\"username\":\"jake\","
                + "\"email\":\"jake@jake.jake\",\"image\":\"https://i.example/j.png\",\"bio\":\"I work at statefarm\"}}");
        Map<String, Object> row = jdbc.queryForMap("SELECT * FROM users");
        assertThat(row.get("id")).isEqualTo(1L); // the submitted id is ignored
        assertThat((String) row.get("password_digest")).startsWith("$2a$").isNotEqualTo("forged");
        assertThat(row.get("bio")).isEqualTo("I work at statefarm");
        // optional fields may be omitted
        MvcResult minimal = register("anne");
        assertThat(body(minimal).get("user").get("image").isNull()).isTrue();
        assertThat(body(login("anne@example.com", PASSWORD)).get("username").asText()).isEqualTo("anne");
    }

    @Test
    void missingUserParamIs400AndTopLevelFieldsAreWrappedExceptPassword() throws Exception {
        assertThat(perform(jsonBody(post("/api/users"), "{\"foo\":1}")).getResponse().getStatus()).isEqualTo(400);
        assertThat(perform(jsonBody(post("/api/users"), "{\"user\":{}}")).getResponse().getStatus()).isEqualTo(400);
        // Rails' params wrapper wraps the User columns; password is not a column, so it is lost
        MvcResult wrapped = perform(jsonBody(post("/api/users"),
                "{\"username\":\"jake\",\"email\":\"jake@x.io\",\"password\":\"secret123\"}"));
        assertThat(wrapped.getResponse().getStatus()).isEqualTo(422);
        JsonNode errors = body(wrapped).get("errors");
        assertThat(errors.toString()).isEqualTo("{\"password\":[\"can't be blank\"]}");
        assertThat(count("users")).isZero();
    }
}
