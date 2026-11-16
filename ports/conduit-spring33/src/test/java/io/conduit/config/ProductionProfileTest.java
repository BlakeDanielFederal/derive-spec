package io.conduit.config;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.conduit.mail.ApplicationMailer;
import io.conduit.mail.MailMessage;
import io.conduit.storage.DiskStorage;
import org.apache.catalina.connector.Connector;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.config.BeanDefinition;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.web.embedded.tomcat.TomcatWebServer;
import org.springframework.boot.web.servlet.context.ServletWebServerApplicationContext;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.MessageSource;
import org.springframework.core.env.Environment;
import org.springframework.http.ResponseEntity;
import org.springframework.util.ClassUtils;

import java.util.List;
import java.util.Locale;
import org.apache.tomcat.util.threads.ThreadPoolExecutor;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * The default (production-like) profile booted for real (no profile active), against the test
 * database. Logging stays on the console here (the production destination is proven in a child
 * process by {@link ProductionLoggingTest}) so this JVM's log configuration is not changed.
 */
class ProductionProfileTest {

    static final String DB = "spring.datasource.url=jdbc:postgresql://localhost:5432/conduit_test";
    static final String SECRET = "conduit.security.secret-key-base=production-profile-test-secret";
    static final String CONSOLE = "logging.threshold.console=TRACE";
    static final String NO_FILE = "logging.file.name=";

    @Nested
    @SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
            properties = {DB, SECRET, CONSOLE, NO_FILE, "RAILS_SERVE_STATIC_FILES="})
    class Booted {

        @Autowired
        ConfigurableApplicationContext context;

        @Autowired
        Environment env;

        @Autowired
        TestRestTemplate http;

        @Autowired
        ObjectMapper json;

        @Autowired
        MessageSource messages;

        @Autowired
        DiskStorage storage;

        // RULE-035 Code is loaded at boot
        @Test
        void allCodeIsLoadedAtBoot() {
            assertThat(env.getProperty("spring.main.lazy-initialization", Boolean.class)).isFalse();
            var factory = context.getBeanFactory();
            List<String> notCreated = java.util.Arrays.stream(factory.getBeanDefinitionNames())
                    .filter(name -> {
                        BeanDefinition d = factory.getBeanDefinition(name);
                        return d.isSingleton() && !d.isAbstract() && !d.isLazyInit()
                                && d.getBeanClassName() != null && d.getBeanClassName().startsWith("io.conduit.");
                    })
                    .filter(name -> !factory.containsSingleton(name))
                    .toList();
            assertThat(notCreated).isEmpty();
            assertThat(factory.containsSingleton("tagsController")).isTrue();
        }

        // RULE-035 Code change requires restart
        @Test
        void noCodeReloading() {
            // No restarter on the production classpath (devtools is developmentOnly, never packaged).
            assertThat(ClassUtils.isPresent("org.springframework.boot.devtools.restart.Restarter", null)).isFalse();
            assertThat(env.getProperty("spring.devtools.restart.enabled")).isNull();
        }

        // RULE-058 Request raises an error
        @Test
        void errorResponseIsGeneric() throws Exception {
            ResponseEntity<String> failed = http.getForEntity("/api/profiles/nobody", String.class);
            assertThat(failed.getStatusCode().value()).isEqualTo(500);
            JsonNode body = json.readTree(failed.getBody());
            assertThat(body.toString()).isEqualTo("{\"status\":500,\"error\":\"Internal Server Error\"}");
            assertThat(failed.getBody()).doesNotContain("LegacyServerError", "trace", "exception", "nil");

            ResponseEntity<String> unrouted = http.getForEntity("/no/such/route", String.class);
            assertThat(unrouted.getStatusCode().value()).isEqualTo(404);
            assertThat(json.readTree(unrouted.getBody()).toString()).isEqualTo("{\"status\":404,\"error\":\"Not Found\"}");
        }

        // RULE-059 Variable unset / blank: no static file serving
        @Test
        void staticFilesNotServed() {
            assertThat(env.getProperty("spring.web.resources.add-mappings", Boolean.class)).isFalse();
            assertThat(http.getForEntity("/robots.txt", String.class).getStatusCode().value()).isEqualTo(404);
        }

        // RULE-060 File upload in production: the local Disk service
        @Test
        void uploadsUseLocalDiskService() {
            assertThat(storage.service()).isEqualTo("local");
            assertThat(storage.root().toString()).isEqualTo("storage");
        }

        // RULE-077 Missing translation
        @Test
        void missingTranslationFallsBackToDefaultLocale() {
            assertThat(messages.getMessage("hello", null, Locale.FRENCH)).isEqualTo("Hello world");
            assertThat(messages.getMessage("hello", null, Locale.forLanguageTag("pt-BR"))).isEqualTo("Hello world");
        }

        // RULE-077 Mailer renders: no fragment caching
        @Test
        void mailerRendersWithoutCaching() {
            assertThat(env.getProperty("conduit.mailer.perform-caching", Boolean.class)).isFalse();
            class Probe extends ApplicationMailer {
                MailMessage build(String body) {
                    return mail(null, List.of("a@example.com"), "s", body, body);
                }
            }
            Probe mailer = new Probe();
            assertThat(mailer.build("first").htmlBody()).contains("first");
            assertThat(mailer.build("second").htmlBody()).contains("second").doesNotContain("first");
        }

        // RULE-078: deprecations silenced in production
        @Test
        void deprecationsSilenced() {
            assertThat(env.getProperty("conduit.deprecation.behavior")).isEqualTo("silence");
            assertThat(context.getBean(io.conduit.common.Deprecations.class).disallowed()).isEmpty();
            context.getBean(io.conduit.common.Deprecations.class).warn("something old"); // no throw
        }

        // RULE-084 No thread configuration: 5 max, min = max, applied to the server
        @Test
        void serverThreadPoolDefaults() {
            TomcatWebServer server = (TomcatWebServer) ((ServletWebServerApplicationContext) context).getWebServer();
            Connector connector = server.getTomcat().getConnector();
            ThreadPoolExecutor executor = (ThreadPoolExecutor) connector.getProtocolHandler().getExecutor();
            assertThat(executor.getMaximumPoolSize()).isEqualTo(5);
            assertThat(executor.getCorePoolSize()).isEqualTo(5);
        }

        // RULE-083 (port side): pid file default
        @Test
        void pidFileDefault() {
            assertThat(env.getProperty("spring.pid.file")).isEqualTo("tmp/pids/server.pid");
        }
    }

    // RULE-059 Variable set to a value
    @Nested
    @SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
            properties = {DB, SECRET, CONSOLE, NO_FILE, "RAILS_SERVE_STATIC_FILES=1"})
    class StaticFilesEnabled {

        @Autowired
        TestRestTemplate http;

        @Test
        void staticFilesServed() {
            ResponseEntity<String> robots = http.getForEntity("/robots.txt", String.class);
            assertThat(robots.getStatusCode().value()).isEqualTo(200);
            assertThat(robots.getBody()).startsWith("# See https://www.robotstxt.org/robotstxt.html");
        }
    }

    // RULE-059 Variable blank or whitespace
    @Nested
    @SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
            properties = {DB, SECRET, CONSOLE, NO_FILE, "RAILS_SERVE_STATIC_FILES=   "})
    class StaticFilesBlank {

        @Autowired
        TestRestTemplate http;

        @Test
        void whitespaceCountsAsUnset() {
            assertThat(http.getForEntity("/robots.txt", String.class).getStatusCode().value()).isEqualTo(404);
        }
    }
}
