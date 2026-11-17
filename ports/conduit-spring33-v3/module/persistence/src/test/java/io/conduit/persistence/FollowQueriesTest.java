package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.Follow;
import io.conduit.core.repository.FollowRepository;
import io.conduit.core.repository.UserRepository;
import io.conduit.core.service.ProfileService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

/** RULE-021 and RULE-022 through the real adapters: the followers rows. */
class FollowQueriesTest extends JpaTestBase {

  @Autowired FollowRepository follows;
  @Autowired UserRepository users;

  private int pairs(long follower, long following) {
    return jdbc.queryForObject(
        "select count(*) from followers where follower_id = ? and following_id = ?",
        Integer.class,
        follower,
        following);
  }

  @Test
  void followTwice_storesOneRow() {
    long a = insertUser("f_a", "f_a@example.com");
    insertUser("f_b", "f_b@example.com");
    long b = users.findByUsername("f_b").orElseThrow().getId();
    ProfileService profiles = new ProfileService(users, follows);

    profiles.follow(users.findById(a).orElseThrow(), "f_b");
    profiles.follow(users.findById(a).orElseThrow(), "f_b");
    em.flush();

    assertThat(pairs(a, b)).isEqualTo(1);
  }

  @Test
  void unfollow_removesEveryRowOfThePair_andToleratesNone() {
    long a = insertUser("f_a", "f_a@example.com");
    long b = insertUser("f_b", "f_b@example.com");
    follows.save(new Follow(a, b));
    follows.save(new Follow(a, b));
    follows.save(new Follow(b, a));
    em.flush();
    ProfileService profiles = new ProfileService(users, follows);

    assertThat(profiles.unfollow(users.findById(a).orElseThrow(), "f_b").following()).isFalse();
    assertThat(profiles.unfollow(users.findById(a).orElseThrow(), "f_b").following()).isFalse();
    em.flush();

    assertThat(pairs(a, b)).isZero();
    assertThat(pairs(b, a)).isEqualTo(1);
  }
}
