package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.Follow;
import io.conduit.persistence.jpa.FollowJpaRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

/** RULE-036: a follow is a followers row with follower_id and following_id, no timestamps. */
@PersistenceTest
class FollowersTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired FollowJpaRepository follows;

  @Test
  void recordingAFollowStoresTheRow() {
    long a = Rows.user(jdbc, "fo_a", "fo_a@example.com");
    long b = Rows.user(jdbc, "fo_b", "fo_b@example.com");

    Follow saved = follows.saveAndFlush(new Follow(a, b));

    assertThat(
            jdbc.queryForMap(
                "SELECT follower_id, following_id FROM followers WHERE id = ?", saved.getId()))
        .containsEntry("follower_id", a)
        .containsEntry("following_id", b);
  }

  @Test
  void followersTableHasNoTimestampsAndIndexesBothIds() {
    assertThat(Rows.columns(jdbc, "followers"))
        .containsExactly("id", "follower_id", "following_id");
    assertThat(
            jdbc.queryForList(
                "SELECT indexname FROM pg_indexes WHERE tablename = 'followers'", String.class))
        .contains("index_followers_on_follower_id", "index_followers_on_following_id");
  }
}
