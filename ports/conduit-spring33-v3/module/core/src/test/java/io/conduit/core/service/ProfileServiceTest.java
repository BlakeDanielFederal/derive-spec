package io.conduit.core.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.error.UserNotFoundException;
import io.conduit.core.model.User;
import io.conduit.core.testing.InMemoryFollowRepository;
import io.conduit.core.testing.InMemoryUserRepository;
import io.conduit.core.testing.PlainTextPasswordEncoder;
import org.junit.jupiter.api.Test;

/** RULE-021 (follow), RULE-022 (unfollow) and RULE-037 (profile lookup) at the domain service. */
class ProfileServiceTest {

  private final InMemoryUserRepository userRows = new InMemoryUserRepository();
  private final InMemoryFollowRepository follows = new InMemoryFollowRepository();
  private final UserService users = new UserService(userRows, new PlainTextPasswordEncoder());
  private final ProfileService profiles = new ProfileService(userRows, follows);
  private final User jo = users.register(new NewUser("jo", "jo@example.com", "pw"));
  private final User ann =
      users.register(new NewUser("ann", "ann@example.com", "pw", "http://img/ann", "bio ann"));

  // RULE-021

  @Test
  void followAUserNotYetFollowed_addsTheTargetAndReportsFollowing() {
    Profile profile = profiles.follow(jo, "ann");

    assertThat(profile.following()).isTrue();
    assertThat(profile.user()).isSameAs(ann);
    assertThat(follows.exists(jo.getId(), ann.getId())).isTrue();
    assertThat(follows.all()).hasSize(1);
  }

  @Test
  void followAUserAlreadyFollowed_recordsNoAdditionalFollow() {
    profiles.follow(jo, "ann");
    Profile again = profiles.follow(jo, "ann");

    assertThat(again.following()).isTrue();
    assertThat(follows.all()).hasSize(1);
  }

  /**
   * Characterisation, not a decision: legacy has no self-follow guard and the store has no unique
   * pair (RULE-021 open questions), so a self-follow is recorded.
   */
  @Test
  void characterisation_selfFollowIsRecorded() {
    assertThat(profiles.follow(jo, "jo").following()).isTrue();
    assertThat(follows.exists(jo.getId(), jo.getId())).isTrue();
  }

  // RULE-022

  @Test
  void unfollowAFollowedUser_removesTheLink() {
    profiles.follow(jo, "ann");

    Profile profile = profiles.unfollow(jo, "ann");

    assertThat(profile.following()).isFalse();
    assertThat(follows.all()).isEmpty();
  }

  @Test
  void unfollowAUserNotFollowed_completesWithoutError() {
    Profile profile = profiles.unfollow(jo, "ann");

    assertThat(profile.following()).isFalse();
    assertThat(follows.exists(jo.getId(), ann.getId())).isFalse();
  }

  @Test
  void unfollowLeavesTheReverseLink() {
    profiles.follow(ann, "jo");
    profiles.unfollow(jo, "ann");

    assertThat(follows.exists(ann.getId(), jo.getId())).isTrue();
  }

  // RULE-037

  @Test
  void showProfile_returnsTheUserWithFollowingFalse() {
    Profile profile = profiles.show("ann");

    assertThat(profile.user()).isSameAs(ann);
    assertThat(profile.following()).isFalse();
  }

  @Test
  void showProfile_isFalseEvenForAFollower() {
    profiles.follow(jo, "ann");

    assertThat(profiles.show("ann").following()).isFalse();
  }

  @Test
  void unknownUsername_isUserNotFound() {
    assertThatThrownBy(() -> profiles.show("nobody")).isInstanceOf(UserNotFoundException.class);
    assertThatThrownBy(() -> profiles.follow(jo, "nobody"))
        .isInstanceOf(UserNotFoundException.class);
    assertThatThrownBy(() -> profiles.unfollow(jo, "nobody"))
        .isInstanceOf(UserNotFoundException.class);
    assertThat(follows.all()).isEmpty();
  }
}
