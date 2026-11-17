package io.conduit.auth;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.context.ActiveProfiles;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * Routing and error statuses are not turned into 401 by the authorization step: legacy routes
 * first (unknown path: 404; GET /api/users/:id has no action: 404 even without a token), and a
 * 400 raised in a public action stays a 400.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
class ErrorDispatchTest {

    @Autowired
    TestRestTemplate http;

    @Test
    void errorStatusesAreNotReplacedByUnauthorized() {
        assertThat(http.getForEntity("/api/no-such-route", String.class).getStatusCode().value()).isEqualTo(404);
        assertThat(http.getForEntity("/api/users/1", String.class).getStatusCode().value()).isEqualTo(404);
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        ResponseEntity<String> missing = http.exchange("/api/users", HttpMethod.POST,
                new HttpEntity<>("{\"foo\":1}", headers), String.class);
        assertThat(missing.getStatusCode().value()).isEqualTo(400);
    }
}
