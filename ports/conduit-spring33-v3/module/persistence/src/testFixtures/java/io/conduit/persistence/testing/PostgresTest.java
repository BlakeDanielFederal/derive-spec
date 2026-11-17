package io.conduit.persistence.testing;

import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/** Base class for tests that need the PostgreSQL test database (see {@link TestDatabase}). */
public abstract class PostgresTest {

  @DynamicPropertySource
  static void postgres(DynamicPropertyRegistry registry) {
    TestDatabase.register(registry);
  }
}
