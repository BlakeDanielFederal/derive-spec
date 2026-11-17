package io.conduit.api.seed;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.persistence.testing.PostgresTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.DefaultApplicationArguments;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

/** RULE-026 against PostgreSQL: the test profile seeds the demo users, and reseeding is a no-op. */
@SpringBootTest
@ActiveProfiles("test")
class DemoSeedIntegrationTest extends PostgresTest {

  @Autowired DemoSeedRunner runner;
  @Autowired JdbcTemplate jdbc;

  private int demoUsers() {
    return jdbc.queryForObject(
        "select count(*) from users where username in ('John', 'Steve', 'Jenna')"
            + " and email in ('john@email.com', 'steve@email.com', 'jenna@email.com')"
            + " and password_digest like '$2%'",
        Integer.class);
  }

  @Test
  void seededAtStartup_andSeedingAgainCreatesNoDuplicates() throws Exception {
    assertThat(demoUsers()).isEqualTo(3);

    runner.run(new DefaultApplicationArguments());

    assertThat(demoUsers()).isEqualTo(3);
  }
}
