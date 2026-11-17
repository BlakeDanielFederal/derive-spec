package io.conduit.core.service;

import io.conduit.core.error.UserNotFoundException;
import io.conduit.core.model.Follow;
import io.conduit.core.model.User;
import io.conduit.core.repository.FollowRepository;
import io.conduit.core.repository.UserRepository;
import jakarta.transaction.Transactional;

/**
 * Profiles and the follow relationship: show (RULE-037), idempotent follow (RULE-021) and unfollow
 * (RULE-022).
 *
 * <p>Open questions kept as legacy behaves, pending the business: a user may follow themselves, and
 * nothing but this service's check keeps a pair from being recorded twice (no unique pair in
 * storage, so concurrent follows can still race).
 */
public class ProfileService {

  private final UserRepository users;
  private final FollowRepository follows;

  public ProfileService(UserRepository users, FollowRepository follows) {
    this.users = users;
    this.follows = follows;
  }

  /**
   * The profile of the named user. Following is always false: legacy's show does not identify the
   * caller, even when a valid token is sent (RULE-037 open question).
   *
   * @throws UserNotFoundException for an unknown username
   */
  @Transactional
  public Profile show(String username) {
    return new Profile(find(username), false);
  }

  /** Makes {@code current} follow the named user unless they already do; returns the new state. */
  @Transactional
  public Profile follow(User current, String username) {
    User target = find(username);
    if (!follows.exists(current.getId(), target.getId())) {
      follows.save(new Follow(current.getId(), target.getId()));
    }
    return new Profile(target, follows.exists(current.getId(), target.getId()));
  }

  /** Removes every follow link from {@code current} to the named user; no error if none existed. */
  @Transactional
  public Profile unfollow(User current, String username) {
    User target = find(username);
    follows.deleteAll(current.getId(), target.getId());
    return new Profile(target, follows.exists(current.getId(), target.getId()));
  }

  private User find(String username) {
    return users.findByUsername(username).orElseThrow(() -> new UserNotFoundException(username));
  }
}
