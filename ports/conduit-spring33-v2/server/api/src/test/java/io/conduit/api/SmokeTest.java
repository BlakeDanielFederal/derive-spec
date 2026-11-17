package io.conduit.api;

import static org.assertj.core.api.Assertions.assertThat;

import java.sql.Connection;
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

/** Boots the whole context under the test profile against PostgreSQL with Flyway applied. */
@SpringBootTest
@ActiveProfiles("test")
class SmokeTest {

  @Autowired DataSource dataSource;
  @Autowired JdbcTemplate jdbc;

  @Test
  void contextStartsAndConnectsToTheTestDatabase() throws Exception {
    try (Connection connection = dataSource.getConnection()) {
      assertThat(connection.isValid(2)).isTrue();
      assertThat(connection.getCatalog()).isEqualTo("conduit_v2_test");
    }
  }

  @Test
  void flywayAppliedBaselineAndLegacySchema() {
    assertThat(
            jdbc.queryForList(
                "SELECT version FROM flyway_schema_history WHERE success ORDER BY installed_rank",
                String.class))
        .containsExactly("0", "1");
  }
}
