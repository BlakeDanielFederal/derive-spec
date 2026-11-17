package io.conduit.config;

import org.junit.jupiter.api.Test;
import org.springframework.boot.env.YamlPropertySourceLoader;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.core.env.PropertySource;
import org.springframework.core.io.ClassPathResource;

import java.io.IOException;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-047: tokens are signed with the configured secret key base, as a string (design D9: fail fast). */
class SigningSecretTest {

    private final ApplicationContextRunner runner = new ApplicationContextRunner()
            .withUserConfiguration(SigningSecretConfig.class);

    @Test
    void secretConfigured() {
        runner.withPropertyValues("conduit.security.secret-key-base=3f9a1c0b7e")
                .run(ctx -> {
                    assertThat(ctx).hasNotFailed();
                    assertThat(ctx.getBean(SigningSecret.class).key()).isEqualTo("3f9a1c0b7e");
                });
    }

    @Test
    void blankSecretFailsStartup() {
        runner.withPropertyValues("conduit.security.secret-key-base=  ")
                .run(ctx -> assertThat(ctx).hasFailed()
                        .getFailure().hasStackTraceContaining("CONDUIT_SECRET_KEY_BASE"));
    }

    @Test
    void missingSecretFailsStartup() {
        runner.run(ctx -> assertThat(ctx).hasFailed());
    }

    @Test
    void defaultProfileTakesTheSecretFromTheEnvironmentOnly() throws IOException {
        List<PropertySource<?>> sources = new YamlPropertySourceLoader()
                .load("application", new ClassPathResource("application.yml"));
        assertThat(sources.get(0).getProperty("conduit.security.secret-key-base"))
                .hasToString("${CONDUIT_SECRET_KEY_BASE:}");
    }
}
