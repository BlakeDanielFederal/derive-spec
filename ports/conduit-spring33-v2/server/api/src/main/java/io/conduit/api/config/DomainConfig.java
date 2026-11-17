package io.conduit.api.config;

import io.conduit.core.repository.UserRepository;
import io.conduit.core.service.PasswordEncoder;
import io.conduit.core.service.UserService;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** Domain services of module:core, which carries no Spring annotations, wired as beans. */
@Configuration(proxyBeanMethods = false)
public class DomainConfig {

  @Bean
  UserService userService(UserRepository users, PasswordEncoder passwordEncoder) {
    return new UserService(users, passwordEncoder);
  }
}
