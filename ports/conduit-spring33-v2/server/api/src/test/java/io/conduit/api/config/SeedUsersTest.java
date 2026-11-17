package io.conduit.api.config;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.DefaultApplicationArguments;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Profile;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.test.context.ActiveProfiles;

/** RULE-041: the dev/test seed runner creates John, Steve and Jenna with hashed passwords. */
@SpringBootTest
@ActiveProfiles("test")
class SeedUsersTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired DemoUserSeeder seeder;

  private List<Map<String, Object>> demoRows() {
    return jdbc.queryForList(
        "SELECT username, email, password_digest FROM users"
            + " WHERE username IN ('John', 'Steve', 'Jenna') ORDER BY id");
  }

  @Test
  void seedCreatesTheThreeDemoUsersWithHashedPasswords() {
    List<Map<String, Object>> rows = demoRows();

    assertThat(rows)
        .extracting(r -> r.get("username") + "/" + r.get("email"))
        .containsExactly("John/john@email.com", "Steve/steve@email.com", "Jenna/jenna@email.com");
    BCryptPasswordEncoder bcrypt = new BCryptPasswordEncoder();
    for (Map<String, Object> row : rows) {
      String digest = (String) row.get("password_digest");
      assertThat(digest).startsWith("$2").isNotEqualTo("secret");
      assertThat(bcrypt.matches("secret", digest)).isTrue();
    }
  }

  @Test
  void secondRunCreatesNoDuplicates() {
    seeder.run(new DefaultApplicationArguments());
    seeder.run(new DefaultApplicationArguments());

    assertThat(demoRows()).hasSize(3);
  }

  @Test
  void runnerIsLimitedToDevAndTestProfiles() {
    assertThat(DemoUserSeeder.class.getAnnotation(Profile.class).value())
        .containsExactlyInAnyOrder("dev", "test");
  }
}
