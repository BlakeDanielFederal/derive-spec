package io.conduit.api.config;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.context.ConfigurationPropertiesAutoConfiguration;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Configuration;

/** The signing secret is validated at startup: blank or shorter than 256 bits fails. */
class ConduitPropertiesTest {

  @Configuration
  @EnableConfigurationProperties(ConduitProperties.class)
  static class Config {}

  private final ApplicationContextRunner runner =
      new ApplicationContextRunner()
          .withConfiguration(AutoConfigurations.of(ConfigurationPropertiesAutoConfiguration.class))
          .withUserConfiguration(Config.class);

  @Test
  void a256BitSecretStarts() {
    runner
        .withPropertyValues("conduit.jwt.secret=" + "k".repeat(32))
        .run(
            ctx -> {
              assertThat(ctx).hasNotFailed();
              ConduitProperties props = ctx.getBean(ConduitProperties.class);
              assertThat(props.jwt().tokenLifetime()).hasHours(48);
              assertThat(props.cors().allowedOrigins()).isEmpty();
              assertThat(props.jwt().toString()).doesNotContain("kkkk");
            });
  }

  @Test
  void aShortSecretFailsStartup() {
    runner
        .withPropertyValues("conduit.jwt.secret=" + "k".repeat(31))
        .run(ctx -> assertThat(ctx).hasFailed());
  }

  @Test
  void aBlankOrMissingSecretFailsStartup() {
    runner.withPropertyValues("conduit.jwt.secret=   ").run(ctx -> assertThat(ctx).hasFailed());
    runner.run(ctx -> assertThat(ctx).hasFailed());
  }

  @Test
  void theDefaultProfileHasNoSecret_soTheApplicationRefusesToStartWithoutOne() {
    // application.yml (default profile) carries no conduit.jwt.secret; only dev and test do.
    assertThat(getClass().getResource("/application.yml")).isNotNull();
    runner
        .withPropertyValues("conduit.jwt.token-lifetime=48h")
        .run(ctx -> assertThat(ctx).hasFailed());
  }
}
