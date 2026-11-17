package io.conduit.api.seed;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.api.config.ConduitProperties;
import io.conduit.core.model.User;
import io.conduit.core.service.UserService;
import io.conduit.core.testing.InMemoryUserRepository;
import io.conduit.core.testing.PlainTextPasswordEncoder;
import java.time.Duration;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.boot.DefaultApplicationArguments;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;

/** RULE-026: the demo users, seeded idempotently and only outside the default profile. */
class DemoSeedRunnerTest {

  private final InMemoryUserRepository users = new InMemoryUserRepository();
  private final UserService service = new UserService(users, new PlainTextPasswordEncoder());
  private final ConduitProperties properties =
      new ConduitProperties(
          new ConduitProperties.Jwt("k".repeat(32), Duration.ofHours(48)),
          new ConduitProperties.Cors(List.of()),
          new ConduitProperties.Seed("secret"));

  private void seed() throws Exception {
    new DemoSeedRunner(service, users, properties).run(new DefaultApplicationArguments());
  }

  @Test
  void seedingAnEmptyDatabase_createsJohnSteveAndJenna() throws Exception {
    seed();

    assertThat(users.all())
        .extracting(User::getUsername, User::getEmail)
        .containsExactly(
            org.assertj.core.groups.Tuple.tuple("John", "john@email.com"),
            org.assertj.core.groups.Tuple.tuple("Steve", "steve@email.com"),
            org.assertj.core.groups.Tuple.tuple("Jenna", "jenna@email.com"));
    assertThat(users.all())
        .allSatisfy(u -> assertThat(u.getPasswordDigest()).isEqualTo("digest:secret"));
  }

  @Test
  void seedingAgain_doesNotFailAndCreatesNoDuplicates() throws Exception {
    seed();
    seed();

    assertThat(users.all()).hasSize(3);
  }

  private final ApplicationContextRunner contexts =
      new ApplicationContextRunner()
          .withBean(UserService.class, () -> service)
          .withBean(InMemoryUserRepository.class, () -> users)
          .withBean(ConduitProperties.class, () -> properties)
          .withUserConfiguration(DemoSeedRunner.class);

  @Test
  void theRunnerIsAbsentUnderTheDefaultProfile() {
    contexts.run(ctx -> assertThat(ctx).doesNotHaveBean(DemoSeedRunner.class));
    contexts
        .withPropertyValues("spring.profiles.active=prod")
        .run(ctx -> assertThat(ctx).doesNotHaveBean(DemoSeedRunner.class));
  }

  @Test
  void theRunnerIsPresentInDevAndTest() {
    contexts
        .withPropertyValues("spring.profiles.active=dev")
        .run(ctx -> assertThat(ctx).hasSingleBean(DemoSeedRunner.class));
    contexts
        .withPropertyValues("spring.profiles.active=test")
        .run(ctx -> assertThat(ctx).hasSingleBean(DemoSeedRunner.class));
  }
}
