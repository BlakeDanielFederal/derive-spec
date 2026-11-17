package io.conduit.config;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.boot.SpringApplication;
import org.springframework.mock.env.MockEnvironment;

import java.nio.file.Files;
import java.nio.file.Path;

import static org.assertj.core.api.Assertions.assertThat;

/** The boot-time switches computed from ENV and the file system (RuntimeToggles). */
class RuntimeTogglesTest {

    @TempDir
    Path root;

    private MockEnvironment boot(String... keyValues) {
        MockEnvironment env = new MockEnvironment();
        env.setProperty("conduit.runtime.root", root.toString());
        for (int i = 0; i < keyValues.length; i += 2) {
            env.setProperty(keyValues[i], keyValues[i + 1]);
        }
        new RuntimeToggles().postProcessEnvironment(env, new SpringApplication());
        return env;
    }

    private MockEnvironment bootWithProfile(String profile, String... keyValues) {
        MockEnvironment env = new MockEnvironment();
        env.setActiveProfiles(profile);
        env.setProperty("conduit.runtime.root", root.toString());
        for (int i = 0; i < keyValues.length; i += 2) {
            env.setProperty(keyValues[i], keyValues[i + 1]);
        }
        new RuntimeToggles().postProcessEnvironment(env, new SpringApplication());
        return env;
    }

    // RULE-059: 1 / empty / whitespace / unset
    @Test
    void staticFilesToggle() {
        assertThat(boot("RAILS_SERVE_STATIC_FILES", "1").getProperty("conduit.runtime.serve-static-files")).isEqualTo("true");
        assertThat(boot("RAILS_SERVE_STATIC_FILES", "").getProperty("conduit.runtime.serve-static-files")).isEqualTo("false");
        assertThat(boot("RAILS_SERVE_STATIC_FILES", "   ").getProperty("conduit.runtime.serve-static-files")).isEqualTo("false");
        assertThat(boot().getProperty("conduit.runtime.serve-static-files")).isEqualTo("false");
    }

    // RULE-079: stdout vs file
    @Test
    void stdoutToggle() {
        MockEnvironment on = boot("RAILS_LOG_TO_STDOUT", "yes");
        assertThat(on.getProperty("conduit.runtime.console-log-threshold")).isEqualTo("TRACE");
        assertThat(on.getProperty("conduit.runtime.file-log-threshold")).isEqualTo("OFF");
        for (MockEnvironment off : new MockEnvironment[] {boot(), boot("RAILS_LOG_TO_STDOUT", " ")}) {
            assertThat(off.getProperty("conduit.runtime.console-log-threshold")).isEqualTo("OFF");
            assertThat(off.getProperty("conduit.runtime.file-log-threshold")).isEqualTo("TRACE");
        }
    }

    // RULE-080: CI non-blank -> eager
    @Test
    void ciToggle() {
        assertThat(boot("CI", "true").getProperty("conduit.runtime.lazy-unless-ci")).isEqualTo("false");
        assertThat(boot("CI", "0").getProperty("conduit.runtime.lazy-unless-ci")).isEqualTo("false");
        assertThat(boot("CI", "").getProperty("conduit.runtime.lazy-unless-ci")).isEqualTo("true");
        assertThat(boot("CI", "  ").getProperty("conduit.runtime.lazy-unless-ci")).isEqualTo("true");
        assertThat(boot().getProperty("conduit.runtime.lazy-unless-ci")).isEqualTo("true");
    }

    // RULE-074: marker file in development only
    @Test
    void devCachingMarker() throws Exception {
        MockEnvironment without = bootWithProfile("dev");
        assertThat(without.getProperty("spring.cache.type")).isEqualTo("none");
        assertThat(without.getProperty("spring.web.resources.cache.cachecontrol.max-age")).isNull();

        Files.createDirectories(root.resolve("tmp"));
        Files.writeString(root.resolve(RuntimeToggles.DEV_CACHING_MARKER), "");
        MockEnvironment with = bootWithProfile("dev");
        assertThat(with.getProperty("spring.cache.type")).isEqualTo("simple");
        assertThat(with.getProperty("spring.web.resources.cache.cachecontrol.max-age")).isEqualTo("172800s");
        assertThat(with.getProperty("spring.web.resources.cache.cachecontrol.cache-public")).isEqualTo("true");

        // the marker means nothing outside development
        assertThat(boot().getProperty("conduit.runtime.dev-caching")).isEqualTo("false");
    }

    // RULE-082 / RULE-083: environment and worker timeout
    @Test
    void environmentAndWorkerTimeout() {
        MockEnvironment dev = boot("RAILS_ENV", "development");
        assertThat(dev.getProperty("conduit.server.environment")).isEqualTo("development");
        assertThat(dev.getProperty("conduit.server.worker-timeout")).isEqualTo("3600s");

        MockEnvironment devProfile = bootWithProfile("dev");
        assertThat(devProfile.getProperty("conduit.server.environment")).isEqualTo("development");
        assertThat(devProfile.getProperty("conduit.server.worker-timeout")).isEqualTo("3600s");

        for (MockEnvironment other : new MockEnvironment[] {boot("RAILS_ENV", "production"), boot("RAILS_ENV", "staging"),
                bootWithProfile("test")}) {
            assertThat(other.getProperty("conduit.server.worker-timeout")).isNull();
        }
        // Deviation (operator decision): unset RAILS_ENV with the default profile is production.
        assertThat(boot().getProperty("conduit.server.environment")).isEqualTo("production");
        assertThat(boot().getProperty("conduit.server.worker-timeout")).isNull();
    }

    // RULE-083: RAILS_ENV selects the profile when none is chosen
    @Test
    void railsEnvSelectsProfile() {
        assertThat(RailsEnvProfile.profileFor("development")).isEqualTo("dev");
        assertThat(RailsEnvProfile.profileFor("test")).isEqualTo("test");
        assertThat(RailsEnvProfile.profileFor("production")).isNull();

        MockEnvironment env = new MockEnvironment().withProperty("RAILS_ENV", "development");
        new RailsEnvProfile().postProcessEnvironment(env, new SpringApplication());
        assertThat(env.getProperty("spring.profiles.active")).isEqualTo("dev");

        MockEnvironment chosen = new MockEnvironment().withProperty("RAILS_ENV", "development");
        chosen.setActiveProfiles("test");
        new RailsEnvProfile().postProcessEnvironment(chosen, new SpringApplication());
        assertThat(chosen.getProperty("spring.profiles.active")).isNull();
    }
}
