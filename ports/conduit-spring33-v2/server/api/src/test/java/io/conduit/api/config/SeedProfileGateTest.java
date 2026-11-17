package io.conduit.api.config;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;

import io.conduit.core.repository.UserRepository;
import io.conduit.core.service.UserService;
import org.junit.jupiter.api.Test;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** RULE-041: the seed runner exists in dev and test, never in the default profile. */
class SeedProfileGateTest {

  @Configuration(proxyBeanMethods = false)
  @EnableConfigurationProperties(ConduitProperties.class)
  static class Mocks {
    @Bean
    UserService userService() {
      return mock(UserService.class);
    }

    @Bean
    UserRepository userRepository() {
      return mock(UserRepository.class);
    }
  }

  private final ApplicationContextRunner runner =
      new ApplicationContextRunner()
          .withUserConfiguration(Mocks.class, DemoUserSeeder.class)
          .withPropertyValues("conduit.secret=" + "x".repeat(32));

  @Test
  void inactiveInTheDefaultProfile() {
    runner.run(ctx -> assertThat(ctx).doesNotHaveBean(DemoUserSeeder.class));
  }

  @Test
  void activeInDevAndTest() {
    runner
        .withPropertyValues("spring.profiles.active=dev")
        .run(ctx -> assertThat(ctx).hasSingleBean(DemoUserSeeder.class));
    runner
        .withPropertyValues("spring.profiles.active=test")
        .run(ctx -> assertThat(ctx).hasSingleBean(DemoUserSeeder.class));
  }
}
