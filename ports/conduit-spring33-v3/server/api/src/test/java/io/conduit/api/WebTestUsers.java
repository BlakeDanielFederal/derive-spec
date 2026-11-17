package io.conduit.api;

import io.conduit.core.service.UserService;
import io.conduit.core.testing.InMemoryUserRepository;
import io.conduit.core.testing.PlainTextPasswordEncoder;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

/**
 * The user service of the web slices: the real domain service over the in-memory repository, so a
 * test registers users and issues tokens without a database.
 */
@TestConfiguration(proxyBeanMethods = false)
public class WebTestUsers {

  @Bean
  InMemoryUserRepository userRepository() {
    return new InMemoryUserRepository();
  }

  @Bean
  UserService userService(InMemoryUserRepository users) {
    return new UserService(users, new PlainTextPasswordEncoder());
  }
}
