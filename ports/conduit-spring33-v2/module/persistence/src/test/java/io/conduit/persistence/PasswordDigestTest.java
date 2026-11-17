package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.User;
import io.conduit.core.service.PasswordEncoder;
import io.conduit.core.service.UserRegistration;
import io.conduit.core.service.UserService;
import io.conduit.persistence.adapter.UserRepositoryAdapter;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;

/** RULE-043: a registered user's password is stored only as a BCrypt digest. */
@PersistenceTest
class PasswordDigestTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired UserRepositoryAdapter userRepository;

  @Test
  void onlyTheDigestIsStored() {
    BCryptPasswordEncoder bcrypt = new BCryptPasswordEncoder(4);
    PasswordEncoder encoder =
        new PasswordEncoder() {
          @Override
          public String encode(String raw) {
            return bcrypt.encode(raw);
          }

          @Override
          public boolean matches(String raw, String digest) {
            return bcrypt.matches(raw, digest);
          }
        };
    UserService service = new UserService(userRepository, encoder);

    User user =
        service.register(new UserRegistration("pd_user", "pd@example.com", "plain-secret-123"));
    userRepository.findById(user.getId()); // flush through the adapter's repository
    jdbc.execute("SELECT 1");

    Map<String, Object> row =
        jdbc.queryForMap("SELECT * FROM users WHERE username = ?", "pd_user");
    String digest = (String) row.get("password_digest");
    assertThat(digest).startsWith("$2").isNotEqualTo("plain-secret-123");
    assertThat(bcrypt.matches("plain-secret-123", digest)).isTrue();
    assertThat(row.values()).doesNotContain("plain-secret-123");
    assertThat(row.keySet()).doesNotContain("password");
  }
}
