package io.conduit.support;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/** HTTP-level tests through MockMvc against the local PostgreSQL test database. */
@AutoConfigureMockMvc
public abstract class ApiTest extends PostgresIntegrationTest {

    public static final String PASSWORD = "secret123";

    @Autowired
    protected MockMvc mvc;

    @Autowired
    protected ObjectMapper json;

    protected MvcResult perform(MockHttpServletRequestBuilder request) throws Exception {
        return mvc.perform(request).andReturn();
    }

    protected MockHttpServletRequestBuilder jsonBody(MockHttpServletRequestBuilder request, String body) {
        return request.contentType(MediaType.APPLICATION_JSON).content(body);
    }

    protected JsonNode body(MvcResult result) throws Exception {
        return json.readTree(result.getResponse().getContentAsString());
    }

    protected MvcResult register(String name) throws Exception {
        return perform(jsonBody(post("/api/users"),
                "{\"user\":{\"username\":\"" + name + "\",\"email\":\"" + name + "@example.com\",\"password\":\"" + PASSWORD + "\"}}"));
    }

    protected MvcResult login(String email, String password) throws Exception {
        return perform(jsonBody(post("/api/auth/login"),
                json.writeValueAsString(java.util.Map.of("email", email, "password", password))));
    }

    /** Registers user {@code name} and logs in; returns the token. */
    protected String signedUp(String name) throws Exception {
        register(name);
        return body(login(name + "@example.com", PASSWORD)).get("token").asText();
    }
}
