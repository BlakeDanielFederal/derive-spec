package io.conduit.persistence.testing;

import org.springframework.test.context.DynamicPropertyRegistry;
import org.testcontainers.DockerClientFactory;
import org.testcontainers.containers.PostgreSQLContainer;

/**
 * The PostgreSQL database tests run against: a Testcontainers PostgreSQL 16 when a Docker daemon is
 * available, otherwise the local {@code conduit_v3_test} database (overridable with the {@code
 * CONDUIT_TEST_DB_URL}, {@code CONDUIT_TEST_DB_USER} and {@code CONDUIT_TEST_DB_PASSWORD}
 * environment variables).
 */
public final class TestDatabase {

  private static final String LOCAL_URL = "jdbc:postgresql://localhost:5432/conduit_v3_test";

  private static PostgreSQLContainer<?> container;
  private static boolean resolved;

  private TestDatabase() {}

  /** Registers the datasource properties; call from a {@code @DynamicPropertySource} method. */
  public static void register(DynamicPropertyRegistry registry) {
    PostgreSQLContainer<?> db = container();
    if (db != null) {
      registry.add("spring.datasource.url", db::getJdbcUrl);
      registry.add("spring.datasource.username", db::getUsername);
      registry.add("spring.datasource.password", db::getPassword);
    } else {
      registry.add("spring.datasource.url", () -> env("CONDUIT_TEST_DB_URL", LOCAL_URL));
      registry.add("spring.datasource.username", () -> env("CONDUIT_TEST_DB_USER", "conduit"));
      registry.add("spring.datasource.password", () -> env("CONDUIT_TEST_DB_PASSWORD", "conduit"));
    }
  }

  private static synchronized PostgreSQLContainer<?> container() {
    if (!resolved) {
      resolved = true;
      if (System.getenv("CONDUIT_TEST_DB_URL") == null && dockerAvailable()) {
        container = new PostgreSQLContainer<>("postgres:16-alpine");
        container.start();
      }
    }
    return container;
  }

  private static boolean dockerAvailable() {
    try {
      return DockerClientFactory.instance().isDockerAvailable();
    } catch (RuntimeException e) {
      return false;
    }
  }

  private static String env(String name, String fallback) {
    String value = System.getenv(name);
    return value == null || value.isBlank() ? fallback : value;
  }
}
