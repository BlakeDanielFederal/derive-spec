package io.conduit.core.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.error.NotFoundException;
import io.conduit.core.model.User;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

/** RULE-025, RULE-032, RULE-033, RULE-059: profile view and the follow relationship. */
class ProfileServiceTest {

  InMemoryUserRepository users;
  InMemoryFollowRepository follows;
  ProfileService profiles;
  User alice;
  User bob;

  @BeforeEach
  void setUp() {
    users = new InMemoryUserRepository();
    follows = new InMemoryFollowRepository();
    profiles = new ProfileService(users, follows);
    alice = users.save(new User("alice", "alice@example.com", "d"));
    bob = users.save(new User("bob", "bob@example.com", "d"));
    bob.setBio("bob bio");
  }

  // RULE-025 View a profile
  @Test
  void viewReturnsTheProfileWithFollowingFalse() {
    Profile profile = profiles.view("bob");
    assertThat(profile.user()).isSameAs(bob);
    assertThat(profile.following()).isFalse();
  }

  // RULE-025: show reports false even for a follower (legacy contract)
  @Test
  void viewReportsFalseEvenWhenTheViewerFollows() {
    profiles.follow(alice, "bob");
    assertThat(profiles.view("bob").following()).isFalse();
  }

  @Test
  void unknownUsernameIsNotFound() {
    assertThatThrownBy(() -> profiles.view("nobody")).isInstanceOf(NotFoundException.class);
    assertThatThrownBy(() -> profiles.follow(alice, "nobody"))
        .isInstanceOf(NotFoundException.class);
    assertThatThrownBy(() -> profiles.unfollow(alice, "nobody"))
        .isInstanceOf(NotFoundException.class);
  }

  // RULE-025 Follow a profile
  @Test
  void followReturnsTheProfileWithTheCurrentStatus() {
    Profile profile = profiles.follow(alice, "bob");
    assertThat(profile.user()).isSameAs(bob);
    assertThat(profile.following()).isTrue();
  }

  // RULE-025 Unfollow a profile
  @Test
  void unfollowReturnsTheProfileWithTheCurrentStatus() {
    profiles.follow(alice, "bob");
    Profile profile = profiles.unfollow(alice, "bob");
    assertThat(profile.user()).isSameAs(bob);
    assertThat(profile.following()).isFalse();
  }

  // RULE-032 Follow a new user
  @Test
  void followANewUserAddsTheRelationship() {
    profiles.follow(alice, "bob");
    assertThat(follows.rows)
        .containsExactly(new InMemoryFollowRepository.Row(alice.getId(), bob.getId()));
  }

  // RULE-032 Follow twice
  @Test
  void followTwiceKeepsOneRelationship() {
    profiles.follow(alice, "bob");
    Profile again = profiles.follow(alice, "bob");
    assertThat(follows.rows).hasSize(1);
    assertThat(again.following()).isTrue();
  }

  // RULE-032 open question: self-follow is not blocked (legacy)
  @Test
  void selfFollowIsAllowed() {
    assertThat(profiles.follow(alice, "alice").following()).isTrue();
  }

  // RULE-033 Unfollow a followed user
  @Test
  void unfollowRemovesTheRelationship() {
    profiles.follow(alice, "bob");
    profiles.unfollow(alice, "bob");
    assertThat(follows.rows).isEmpty();
    assertThat(profiles.unfollow(alice, "bob").following()).isFalse();
  }

  // RULE-059 User follows another
  @Test
  void followCheckIsTrueWhenFollowing() {
    profiles.follow(alice, "bob");
    assertThat(profiles.isFollowing(alice, bob)).isTrue();
  }

  // RULE-059 User does not follow another
  @Test
  void followCheckIsFalseWhenNotFollowing() {
    profiles.follow(bob, "alice");
    assertThat(profiles.isFollowing(alice, bob)).isFalse();
  }
}
