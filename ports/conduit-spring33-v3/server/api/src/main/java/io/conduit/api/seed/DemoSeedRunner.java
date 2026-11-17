package io.conduit.api.seed;

import io.conduit.api.config.ConduitProperties;
import io.conduit.core.repository.UserRepository;
import io.conduit.core.service.NewUser;
import io.conduit.core.service.UserService;
import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

/**
 * Loads the demo users John, Steve and Jenna (RULE-026) through the normal registration path, with
 * the shared password from {@code conduit.seed.password}. Active only in the dev and test profiles;
 * idempotent: a user whose username or email already exists is skipped.
 */
@Component
@Profile({"dev", "test"})
public class DemoSeedRunner implements ApplicationRunner {

  private static final Logger LOG = LoggerFactory.getLogger(DemoSeedRunner.class);

  private static final List<String[]> DEMO_USERS =
      List.of(
          new String[] {"John", "john@email.com"},
          new String[] {"Steve", "steve@email.com"},
          new String[] {"Jenna", "jenna@email.com"});

  private final UserService userService;
  private final UserRepository users;
  private final ConduitProperties properties;

  public DemoSeedRunner(
      UserService userService, UserRepository users, ConduitProperties properties) {
    this.userService = userService;
    this.users = users;
    this.properties = properties;
  }

  @Override
  public void run(ApplicationArguments args) {
    String password = properties.seed().password();
    if (password == null || password.isBlank()) {
      LOG.warn("conduit.seed.password is not set; demo users not seeded");
      return;
    }
    for (String[] demo : DEMO_USERS) {
      String username = demo[0];
      String email = demo[1];
      if (users.existsByUsername(username) || users.existsByEmail(email)) {
        continue;
      }
      userService.register(new NewUser(username, email, password));
      LOG.info("Seeded demo user {}", username);
    }
  }
}
