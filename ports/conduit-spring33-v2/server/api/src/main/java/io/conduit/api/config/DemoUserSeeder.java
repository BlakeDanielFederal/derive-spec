package io.conduit.api.config;

import io.conduit.core.repository.UserRepository;
import io.conduit.core.service.UserRegistration;
import io.conduit.core.service.UserService;
import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

/**
 * Loads the legacy demo users (John, Steve, Jenna) in the dev and test profiles only. Idempotent: a
 * user whose username or email already exists is skipped. The shared password comes from {@code
 * conduit.seed.password} in the dev/test configuration.
 */
@Component
@Profile({"dev", "test"})
public class DemoUserSeeder implements ApplicationRunner {

  private static final Logger log = LoggerFactory.getLogger(DemoUserSeeder.class);

  /** Username and email of each demo user, as in the legacy db/seeds.rb. */
  static final List<String[]> DEMO_USERS =
      List.of(
          new String[] {"John", "john@email.com"},
          new String[] {"Steve", "steve@email.com"},
          new String[] {"Jenna", "jenna@email.com"});

  private final UserService userService;
  private final UserRepository users;
  private final ConduitProperties properties;

  public DemoUserSeeder(
      UserService userService, UserRepository users, ConduitProperties properties) {
    this.userService = userService;
    this.users = users;
    this.properties = properties;
  }

  @Override
  public void run(ApplicationArguments args) {
    String password = properties.seed().password();
    if (password == null || password.isBlank()) {
      log.warn("conduit.seed.password is not set; demo users not seeded");
      return;
    }
    for (String[] demo : DEMO_USERS) {
      if (users.existsByUsername(demo[0]) || users.existsByEmail(demo[1])) {
        continue;
      }
      userService.register(new UserRegistration(demo[0], demo[1], password));
      log.info("seeded demo user {}", demo[0]);
    }
  }
}
