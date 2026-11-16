package io.conduit.config;

import io.conduit.auth.SkipAuthorization;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.support.RequestContextUtils;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-057: API-only pipeline, no session, cookie or flash handling (config/application.rb:25). */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
@Import(ApiOnlyPipelineTest.ProbeController.class)
class ApiOnlyPipelineTest {

    /** Public probe: the pipeline is under test here, not authorization (RULE-054 opt-out). */
    @RestController
    @SkipAuthorization
    static class ProbeController {

        /** Tries to use flash and reports whether a session exists afterwards. */
        @GetMapping("/__probe/flash")
        String flash(HttpServletRequest request, HttpServletResponse response) {
            RequestContextUtils.getOutputFlashMap(request).put("notice", "hello");
            RequestContextUtils.saveOutputFlashMap("/elsewhere", request, response);
            return request.getSession(false) == null ? "no-session" : "session";
        }

        @PostMapping("/__probe/echo")
        String echo() {
            return "ok";
        }
    }

    @Autowired
    TestRestTemplate http;

    @Autowired
    ApplicationContext context;

    @Test
    void requestProcessedWithoutSessionCookieOrFlash() {
        ResponseEntity<String> response = http.getForEntity("/__probe/flash", String.class);
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(response.getBody()).isEqualTo("no-session");
        assertThat(response.getHeaders().get(HttpHeaders.SET_COOKIE)).isNull();
    }

    @Test
    void statelessSecurityWithoutCsrfOrFormLogin() {
        assertThat(context.getBeansOfType(SecurityFilterChain.class)).hasSize(1);

        ResponseEntity<String> post = http.postForEntity("/__probe/echo", null, String.class);
        assertThat(post.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(post.getHeaders().get(HttpHeaders.SET_COOKIE)).isNull();

        ResponseEntity<String> login = http.getForEntity("/login", String.class);
        assertThat(login.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);
        assertThat(login.getHeaders().get(HttpHeaders.SET_COOKIE)).isNull();
    }
}
