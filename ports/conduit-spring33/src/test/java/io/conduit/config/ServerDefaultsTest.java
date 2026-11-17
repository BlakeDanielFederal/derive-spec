package io.conduit.config;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.context.ApplicationPidFileWriter;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.autoconfigure.web.ServerProperties;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.core.env.Environment;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * The puma.rb defaults (RULE-082/083/084) resolved by a real boot of the application's
 * configuration (application.yml + the environment post-processors), with ENV given as properties.
 */
class ServerDefaultsTest {

    /** Bare configuration class: no beans, only the environment is under test. */
    static class Bare {
    }

    static Environment boot(Map<String, Object> env) {
        SpringApplication app = new SpringApplication(Bare.class);
        app.setWebApplicationType(WebApplicationType.NONE);
        Map<String, Object> defaults = new HashMap<>(env);
        app.setDefaultProperties(defaults);
        try (ConfigurableApplicationContext ctx = app.run("--logging.threshold.console=TRACE", "--logging.file.name=")) {
            return ctx.getEnvironment();
        }
    }

    static ServerDefaults.Properties defaults(Environment env) {
        return Binder.get(env).bind("conduit.server", ServerDefaults.Properties.class)
                .orElse(new ServerDefaults.Properties(null, null));
    }

    static ServerProperties server(Environment env) {
        return Binder.get(env).bind("server", ServerProperties.class).get();
    }

    // RULE-082 Unresponsive worker in development
    @Test
    void developmentWorkerTimeout() {
        Environment env = boot(Map.of("RAILS_ENV", "development"));
        assertThat(env.getActiveProfiles()).containsExactly("dev");
        assertThat(defaults(env).workerTimeout()).isEqualTo(Duration.ofSeconds(3600));
    }

    // RULE-082 Unresponsive worker with no environment set: the development profile stands for the
    // legacy development fallback (deviation: no profile at all is production-like, see below)
    @Test
    void noEnvironmentSetInDevelopmentProfile() {
        Environment env = boot(Map.of("spring.profiles.active", "dev"));
        assertThat(defaults(env).environment()).isEqualTo("development");
        assertThat(defaults(env).workerTimeout()).isEqualTo(Duration.ofSeconds(3600));
    }

    // RULE-082 Other environment
    @Test
    void otherEnvironmentHasNoTimeoutOverride() {
        assertThat(defaults(boot(Map.of("RAILS_ENV", "production"))).workerTimeout()).isNull();
        assertThat(defaults(boot(Map.of())).workerTimeout()).isNull();
    }

    // RULE-083 No configuration supplied
    @Test
    void noConfigurationSupplied() {
        Environment env = boot(Map.of());
        // Deviation (operator decision): 8080 and the production-like default profile.
        assertThat(server(env).getPort()).isEqualTo(8080);
        assertThat(env.getActiveProfiles()).isEmpty();
        assertThat(defaults(env).environment()).isEqualTo("production");
        assertThat(env.getProperty("spring.pid.file")).isEqualTo("tmp/pids/server.pid");
    }

    // RULE-083 Explicit configuration supplied
    @Test
    void explicitConfigurationSupplied(@TempDir Path dir) throws Exception {
        Path pid = dir.resolve("custom.pid");
        Environment env = boot(Map.of("PORT", "4567", "RAILS_ENV", "test", "PIDFILE", pid.toString()));
        assertThat(server(env).getPort()).isEqualTo(4567);
        assertThat(env.getActiveProfiles()).containsExactly("test");
        assertThat(defaults(env).environment()).isEqualTo("test");
        assertThat(env.getProperty("spring.pid.file")).isEqualTo(pid.toString());

        // The pidfile is written where configured (ConduitApplication registers the writer).
        SpringApplication app = new SpringApplication(Bare.class);
        app.setWebApplicationType(WebApplicationType.NONE);
        app.setDefaultProperties(Map.of("PIDFILE", pid.toString()));
        app.addListeners(new ApplicationPidFileWriter());
        try (ConfigurableApplicationContext ignored = app.run("--logging.threshold.console=TRACE", "--logging.file.name=")) {
            assertThat(Files.readString(pid).trim()).isEqualTo(String.valueOf(ProcessHandle.current().pid()));
        }
    }

    // RULE-084 No thread configuration
    @Test
    void noThreadConfiguration() {
        ServerProperties.Tomcat.Threads threads = server(boot(Map.of())).getTomcat().getThreads();
        assertThat(threads.getMax()).isEqualTo(5);
        assertThat(threads.getMinSpare()).isEqualTo(5);
    }

    // RULE-084 Only maximum configured
    @Test
    void onlyMaximumConfigured() {
        ServerProperties.Tomcat.Threads threads = server(boot(Map.of("RAILS_MAX_THREADS", "12"))).getTomcat().getThreads();
        assertThat(threads.getMax()).isEqualTo(12);
        assertThat(threads.getMinSpare()).isEqualTo(12);

        ServerProperties.Tomcat.Threads both =
                server(boot(Map.of("RAILS_MAX_THREADS", "12", "RAILS_MIN_THREADS", "2"))).getTomcat().getThreads();
        assertThat(both.getMax()).isEqualTo(12);
        assertThat(both.getMinSpare()).isEqualTo(2);
    }
}
