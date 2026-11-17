package io.conduit.api;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.persistence.testing.PostgresTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

/** Boots the whole application on a random port against the test database. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
class ApplicationSmokeTest extends PostgresTest {

  @Autowired TestRestTemplate http;
  @Autowired JdbcTemplate jdbc;

  @Test
  void applicationStarts_flywayV1Applied() {
    assertThat(
            jdbc.queryForObject(
                "select count(*) from flyway_schema_history where version = '1' and success",
                Integer.class))
        .isEqualTo(1);
  }

  @Test
  void unknownRoute_is404NotUnauthorized() {
    ResponseEntity<String> response = http.getForEntity("/api/no-such-route", String.class);

    assertThat(response.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);
    assertThat(response.getHeaders().getFirst("X-Request-Id")).isNotBlank();
  }
}
