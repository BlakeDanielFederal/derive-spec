package io.conduit.persistence;

import java.time.Clock;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Optional;
import org.springframework.boot.autoconfigure.domain.EntityScan;
import org.springframework.boot.autoconfigure.orm.jpa.HibernatePropertiesCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

/**
 * Wires the persistence module: entity scan of the core model, the Spring Data repositories, the
 * repository adapters and JPA auditing in UTC.
 */
@Configuration(proxyBeanMethods = false)
@EntityScan(basePackages = "io.conduit.core.model")
@EnableJpaRepositories(basePackages = "io.conduit.persistence.jpa")
@EnableJpaAuditing(dateTimeProviderRef = "auditingDateTimeProvider")
@ComponentScan(basePackages = "io.conduit.persistence.adapter")
public class PersistenceConfiguration {

  /** Audit timestamps: UTC instants at the column's microsecond precision. */
  @Bean
  DateTimeProvider auditingDateTimeProvider() {
    Clock clock = Clock.systemUTC();
    return () -> Optional.of(Instant.now(clock).truncatedTo(ChronoUnit.MICROS));
  }

  /**
   * Timestamps are stored in {@code timestamp without time zone} columns (as in the legacy schema)
   * and always hold UTC.
   */
  @Bean
  HibernatePropertiesCustomizer utcTimestampsCustomizer() {
    return properties -> {
      properties.put("hibernate.jdbc.time_zone", "UTC");
      properties.put("hibernate.type.preferred_instant_jdbc_type", "TIMESTAMP");
    };
  }
}
