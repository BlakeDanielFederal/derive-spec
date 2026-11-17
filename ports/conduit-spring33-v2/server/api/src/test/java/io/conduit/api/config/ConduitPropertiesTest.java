package io.conduit.api.config;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.validation.ValidationAutoConfiguration;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Configuration;

/** The conduit.* settings are validated at startup: the secret must be at least 256 bits. */
class ConduitPropertiesTest {

  @Configuration(proxyBeanMethods = false)
  @EnableConfigurationProperties(ConduitProperties.class)
  static class Props {}

  private final ApplicationContextRunner runner =
      new ApplicationContextRunner()
          .withConfiguration(AutoConfigurations.of(ValidationAutoConfiguration.class))
          .withUserConfiguration(Props.class);

  @Test
  void missingSecretFailsStartup() {
    runner.run(ctx -> assertThat(ctx).hasFailed());
  }

  @Test
  void blankSecretFailsStartup() {
    runner.withPropertyValues("conduit.secret=   ").run(ctx -> assertThat(ctx).hasFailed());
  }

  @Test
  void secretShorterThan256BitsFailsStartup() {
    runner
        .withPropertyValues("conduit.secret=" + "x".repeat(31))
        .run(
            ctx ->
                assertThat(ctx)
                    .getFailure()
                    .rootCause()
                    .hasMessageContaining("at least 256 bits"));
  }

  @Test
  void secretOf256BitsStartsWithDefaults() {
    runner
        .withPropertyValues("conduit.secret=" + "x".repeat(32))
        .run(
            ctx -> {
              assertThat(ctx).hasNotFailed();
              ConduitProperties p = ctx.getBean(ConduitProperties.class);
              assertThat(p.tokenLifetime()).isEqualTo(Duration.ofHours(48));
              assertThat(p.passwordCost()).isEqualTo(12);
              assertThat(p.cors().allowedOrigins()).isEmpty();
              assertThat(p.seed().password()).isNull();
            });
  }
}
