package io.conduit.persistence.config;

import java.time.Clock;
import java.time.Instant;
import java.util.Optional;
import org.springframework.boot.autoconfigure.domain.EntityScan;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.PropertySource;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

/**
 * Wires the persistence module: entity scan over the core model, the Spring Data repositories,
 * the repository adapters, and JPA auditing in UTC. Defaults (Hibernate {@code validate}, UTC
 * timestamps) come from {@code persistence-defaults.properties} and can be overridden.
 */
@Configuration(proxyBeanMethods = false)
@EntityScan(basePackages = "io.conduit.core.model")
@EnableJpaRepositories(basePackages = "io.conduit.persistence.jpa")
@EnableJpaAuditing(dateTimeProviderRef = "auditingDateTimeProvider")
@ComponentScan(basePackages = "io.conduit.persistence.adapter")
@PropertySource("classpath:persistence-defaults.properties")
public class PersistenceConfig {

  @Bean
  DateTimeProvider auditingDateTimeProvider() {
    Clock utc = Clock.systemUTC();
    return () -> Optional.of(Instant.now(utc));
  }
}
