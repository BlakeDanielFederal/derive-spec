package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.User;
import io.conduit.persistence.jpa.UserJpaRepository;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

/** RULE-061: image and bio are optional; bio has no length limit. */
@PersistenceTest
class ProfileFieldsTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired UserJpaRepository users;

  @Test
  void userWithoutImageOrBioStoresNulls() {
    User user = users.saveAndFlush(new User("pf_u1", "pf_u1@example.com", "digest"));

    Map<String, Object> row =
        jdbc.queryForMap("SELECT image, bio FROM users WHERE id = ?", user.getId());
    assertThat(row.get("image")).isNull();
    assertThat(row.get("bio")).isNull();
  }

  @Test
  void longBioIsStoredIntact() {
    String bio = "b".repeat(20_000);
    User user = new User("pf_u2", "pf_u2@example.com", "digest");
    user.setBio(bio);
    users.saveAndFlush(user);

    assertThat(
            jdbc.queryForObject("SELECT bio FROM users WHERE id = ?", String.class, user.getId()))
        .isEqualTo(bio);
    assertThat(
            jdbc.queryForObject(
                "SELECT data_type FROM information_schema.columns"
                    + " WHERE table_name = 'users' AND column_name = 'bio'",
                String.class))
        .isEqualTo("text");
  }
}
