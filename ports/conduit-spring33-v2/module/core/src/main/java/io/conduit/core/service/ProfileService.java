package io.conduit.core.service;

import io.conduit.core.error.NotFoundException;
import io.conduit.core.model.User;
import io.conduit.core.repository.FollowRepository;
import io.conduit.core.repository.UserRepository;
import jakarta.transaction.Transactional;

/**
 * Profiles and the follow relationship (RULE-025, RULE-032, RULE-033, RULE-059). Users are found by
 * username; an unknown one is a {@link NotFoundException}. Follow is idempotent, unfollow removes
 * the relationship, and both report the follow status after the change. The profile view always
 * reports {@code following: false} (the legacy contract, an open question in design.md);
 * self-follow is not blocked (likewise).
 */
public class ProfileService {

  private final UserRepository users;
  private final FollowRepository follows;

  public ProfileService(UserRepository users, FollowRepository follows) {
    this.users = users;
    this.follows = follows;
  }

  public Profile view(String username) {
    return new Profile(find(username), false);
  }

  @Transactional
  public Profile follow(User current, String username) {
    User target = find(username);
    if (!isFollowing(current, target)) {
      follows.add(current.getId(), target.getId());
    }
    return new Profile(target, isFollowing(current, target));
  }

  @Transactional
  public Profile unfollow(User current, String username) {
    User target = find(username);
    follows.remove(current.getId(), target.getId());
    return new Profile(target, isFollowing(current, target));
  }

  /** RULE-059: whether {@code user} follows {@code other}. */
  public boolean isFollowing(User user, User other) {
    return follows.exists(user.getId(), other.getId());
  }

  private User find(String username) {
    return users.findByUsername(username).orElseThrow(() -> new NotFoundException("user"));
  }
}
