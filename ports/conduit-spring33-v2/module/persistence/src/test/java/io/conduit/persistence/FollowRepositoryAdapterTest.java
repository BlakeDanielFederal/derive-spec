package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.repository.FollowRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

/** RULE-032, RULE-033, RULE-059 against PostgreSQL: the followers rows behind the follow port. */
@PersistenceTest
class FollowRepositoryAdapterTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired FollowRepository follows;

  @Test
  void addStoresOneFollowersRowAndExistsSeesIt() {
    long a = Rows.user(jdbc, "fra_a", "fra_a@example.com");
    long b = Rows.user(jdbc, "fra_b", "fra_b@example.com");

    follows.add(a, b);

    assertThat(follows.exists(a, b)).isTrue();
    assertThat(follows.exists(b, a)).isFalse();
    assertThat(
            jdbc.queryForObject(
                "SELECT count(*) FROM followers WHERE follower_id = ? AND following_id = ?",
                Long.class,
                a,
                b))
        .isEqualTo(1L);
  }

  @Test
  void removeDeletesTheRelationship() {
    long a = Rows.user(jdbc, "frr_a", "frr_a@example.com");
    long b = Rows.user(jdbc, "frr_b", "frr_b@example.com");
    follows.add(a, b);

    follows.remove(a, b);

    assertThat(follows.exists(a, b)).isFalse();
    assertThat(
            jdbc.queryForObject(
                "SELECT count(*) FROM followers WHERE follower_id = ?", Long.class, a))
        .isZero();
  }
}
