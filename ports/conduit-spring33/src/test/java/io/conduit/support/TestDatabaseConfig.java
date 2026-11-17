package io.conduit.support;

import org.springframework.boot.autoconfigure.flyway.FlywayMigrationStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

/**
 * Test profile only: rebuilds the conduit_test schema from the Flyway migrations each time a
 * test application context starts (stand-in for a fresh Testcontainers database).
 */
@Configuration
@Profile("test")
public class TestDatabaseConfig {

    @Bean
    FlywayMigrationStrategy cleanMigrateStrategy() {
        return flyway -> {
            flyway.clean();
            flyway.migrate();
        };
    }
}
