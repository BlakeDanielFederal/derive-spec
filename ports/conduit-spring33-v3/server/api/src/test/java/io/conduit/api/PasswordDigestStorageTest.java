package io.conduit.api;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.User;
import io.conduit.core.service.NewUser;
import io.conduit.core.service.UserService;
import io.conduit.persistence.testing.PostgresTest;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;

/** RULE-029: registration stores only a BCrypt digest; the stored row holds no password. */
@SpringBootTest
@ActiveProfiles("test")
@Transactional
class PasswordDigestStorageTest extends PostgresTest {

  @Autowired UserService users;
  @Autowired JdbcTemplate jdbc;

  @Test
  void registrationStoresADigest() {
    User user = users.register(new NewUser("r029", "r029@example.com", "pw-r029"));

    Map<String, Object> row = jdbc.queryForMap("select * from users where id = ?", user.getId());
    assertThat(row).doesNotContainKey("password").containsKey("password_digest");
    assertThat((String) row.get("password_digest")).startsWith("$2").isNotEqualTo("pw-r029");
    assertThat(row.values()).doesNotContain("pw-r029");
    assertThat(row.get("created_at")).isNotNull();
  }
}
