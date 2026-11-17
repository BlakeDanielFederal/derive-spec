package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.Follow;
import io.conduit.core.repository.FollowRepository;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

/** RULE-024: a follow is a followers row; the data store does not guard it. */
class FollowRecordTest extends JpaTestBase {

  @Autowired FollowRepository follows;

  @Test
  void followSaved_createsAFollowersRow() {
    long a = insertUser("r024a", "r024a@example.com");
    long b = insertUser("r024b", "r024b@example.com");

    Follow follow = follows.save(new Follow(a, b));
    em.flush();

    assertThat(follow.getId()).isNotNull();
    assertThat(jdbc.queryForMap("select * from followers where id = ?", follow.getId()))
        .isEqualTo(Map.of("id", follow.getId(), "follower_id", a, "following_id", b));
  }

  @Test
  void nullIdsDuplicatePairsAndSelfFollowsAreNotBlockedByTheDataStore() {
    long a = insertUser("r024a", "r024a@example.com");

    follows.save(new Follow(null, null));
    follows.save(new Follow(a, a));
    follows.save(new Follow(a, a));
    em.flush();

    assertThat(jdbc.queryForObject("select count(*) from followers", Integer.class))
        .isGreaterThanOrEqualTo(3);
    assertThat(
            jdbc.queryForObject(
                "select count(*) from followers where follower_id = ? and following_id = ?",
                Integer.class,
                a,
                a))
        .isEqualTo(2);
  }
}
