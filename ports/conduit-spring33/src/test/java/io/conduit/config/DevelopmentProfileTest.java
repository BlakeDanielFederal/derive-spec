package io.conduit.config;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.conduit.common.Deprecations;
import io.conduit.mail.ApplicationMailer;
import io.conduit.mail.MailDelivery;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.cache.CacheManager;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import org.springframework.cache.support.NoOpCacheManager;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.core.env.Environment;
import org.springframework.http.ResponseEntity;
import org.springframework.test.context.ActiveProfiles;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatCode;

/** The dev profile booted for real against the test database (development environment policy). */
class DevelopmentProfileTest {

    static final String DB = "spring.datasource.url=jdbc:postgresql://localhost:5432/conduit_test";

    static final String NO_MARKER_ROOT = "build/dev-root/without-marker";
    static final String MARKER_ROOT = "build/dev-root/with-marker";

    /** A fresh application root; the root must be a constant property, read once at boot. */
    static Path tempRoot(String dir, boolean marker) {
        try {
            Path root = Path.of(dir);
            Files.deleteIfExists(root.resolve(RuntimeToggles.DEV_CACHING_MARKER));
            Files.createDirectories(root.resolve("tmp"));
            if (marker) {
                Files.writeString(root.resolve(RuntimeToggles.DEV_CACHING_MARKER), "");
            }
            return root;
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    @Nested
    @SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
            properties = {DB, "conduit.runtime.root=" + NO_MARKER_ROOT})
    @ActiveProfiles("dev")
    @ExtendWith(OutputCaptureExtension.class)
    class WithoutCachingMarker {

        static final Path ROOT = tempRoot(NO_MARKER_ROOT, false);

        @BeforeAll
        static void prepareRoot() {
            assertThat(ROOT).isDirectory(); // created before the context boots
        }

        @Autowired
        ConfigurableApplicationContext context;

        @Autowired
        Environment env;

        @Autowired
        TestRestTemplate http;

        @Autowired
        ObjectMapper json;

        @Autowired
        CacheManager cacheManager;

        // RULE-041 Application boots in development: nothing created up front
        @Test
        void codeIsNotEagerlyLoaded() {
            assertThat(env.getProperty("spring.main.lazy-initialization", Boolean.class)).isTrue();
            // Checked before any request reaches a controller in this context.
            assertThat(context.getBeanFactory().containsSingleton("commentsController")).isFalse();
        }

        // RULE-041 Code changes while running: devtools restarts the app on a classpath change
        @Test
        void codeIsReloadedOnChange() throws IOException {
            assertThat(env.getProperty("spring.devtools.restart.enabled", Boolean.class)).isTrue();
            assertThat(Files.readString(Path.of("build.gradle")))
                    .contains("developmentOnly 'org.springframework.boot:spring-boot-devtools'");
        }

        // RULE-073 Request handled in development
        @Test
        void serverTimingHeader() {
            ResponseEntity<String> tags = http.getForEntity("/api/tags", String.class);
            assertThat(tags.getStatusCode().value()).isEqualTo(200);
            assertThat(tags.getHeaders().getFirst("Server-Timing"))
                    .matches("process_action\\.action_controller;dur=\\d+\\.\\d\\d");
            ResponseEntity<String> missing = http.getForEntity("/no/such/route", String.class);
            assertThat(missing.getHeaders().containsKey("Server-Timing")).isTrue();
        }

        // RULE-073 Request fails in development: detailed error report
        @Test
        void detailedErrorPage() throws Exception {
            JsonNode unrouted = json.readTree(http.getForEntity("/no/such/route", String.class).getBody());
            assertThat(unrouted.get("status").asInt()).isEqualTo(404);
            assertThat(unrouted.get("error").asText()).isEqualTo("Not Found");
            assertThat(unrouted.get("exception").asText())
                    .isEqualTo("#<ActionController::RoutingError: No route matches [GET] \"/no/such/route\">");
            assertThat(unrouted.get("traces").fieldNames()).toIterable()
                    .containsExactly("Application Trace", "Framework Trace", "Full Trace");

            ResponseEntity<String> failed = http.getForEntity("/api/profiles/nobody", String.class);
            assertThat(failed.getStatusCode().value()).isEqualTo(500);
            JsonNode report = json.readTree(failed.getBody());
            assertThat(report.get("exception").asText())
                    .isEqualTo("#<NoMethodError: undefined method `username' for nil>");
            assertThat(report.get("traces").get("Application Trace").size()).isPositive();
        }

        // RULE-018 Migrations applied: pages are served
        @Test
        void migratedDatabaseServesPages() {
            assertThat(env.getProperty("conduit.dev.reject-requests-with-pending-migrations", Boolean.class)).isTrue();
            assertThat(http.getForEntity("/api/tags", String.class).getStatusCode().value()).isEqualTo(200);
        }

        // RULE-074 no marker: null cache store, no static cache header; created after boot changes nothing
        @Test
        void markerCreatedAfterBootChangesNothing() throws IOException {
            assertThat(cacheManager).isInstanceOf(NoOpCacheManager.class);
            ResponseEntity<String> before = http.getForEntity("/robots.txt", String.class);
            assertThat(before.getStatusCode().value()).isEqualTo(200);
            assertThat(String.valueOf(before.getHeaders().getCacheControl())).doesNotContain("172800");

            Files.writeString(ROOT.resolve(RuntimeToggles.DEV_CACHING_MARKER), "");
            ResponseEntity<String> after = http.getForEntity("/robots.txt", String.class);
            assertThat(String.valueOf(after.getHeaders().getCacheControl())).doesNotContain("172800");
            assertThat(context.getBean(CacheManager.class)).isInstanceOf(NoOpCacheManager.class);
        }

        // RULE-075 Mail delivery fails: nothing raised (no SMTP server on localhost:25)
        @Test
        void mailDeliveryErrorsIgnored(CapturedOutput output) {
            MailDelivery delivery = context.getBean(MailDelivery.class);
            assertThat(delivery.method()).isEqualTo("smtp");
            class Probe extends ApplicationMailer {
                void send() {
                    delivery.deliver(mail(null, List.of("someone@example.com"), "hi", "<p>hi</p>", "hi"));
                }
            }
            assertThatCode(() -> new Probe().send()).doesNotThrowAnyException();
            assertThat(output.getOut()).contains("Mail delivery failed");
        }

        // RULE-075 Deprecation fires: logged, not raised
        @Test
        void deprecationLogged(CapturedOutput output) {
            Deprecations deprecations = context.getBean(Deprecations.class);
            assertThat(deprecations.disallowed()).isEmpty();
            assertThatCode(() -> deprecations.warn("dev-probe-deprecation")).doesNotThrowAnyException();
            assertThat(output.getOut()).contains("WARN").contains("DEPRECATION WARNING: dev-probe-deprecation");
        }
    }

    // RULE-074 Marker file present at boot
    @Nested
    @SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
            properties = {DB, "conduit.runtime.root=" + MARKER_ROOT})
    @ActiveProfiles("dev")
    class WithCachingMarker {

        static final Path ROOT = tempRoot(MARKER_ROOT, true);

        @BeforeAll
        static void prepareRoot() {
            assertThat(ROOT).isDirectory(); // created before the context boots
        }

        @Autowired
        TestRestTemplate http;

        @Autowired
        CacheManager cacheManager;

        @Test
        void memoryStoreAndTwoDayStaticCacheHeader() {
            assertThat(cacheManager).isInstanceOf(ConcurrentMapCacheManager.class);
            ResponseEntity<String> robots = http.getForEntity("/robots.txt", String.class);
            assertThat(robots.getStatusCode().value()).isEqualTo(200);
            assertThat(robots.getHeaders().getCacheControl()).isEqualTo("max-age=172800, public");
        }
    }
}
