package io.conduit.core.repository;

import io.conduit.core.model.Follow;

/** Follow records storage, implemented by the persistence module. */
public interface FollowRepository {

  Follow save(Follow follow);

  /** Whether at least one record says {@code followerId} follows {@code followingId}. */
  boolean exists(Long followerId, Long followingId);

  /** Deletes every record saying {@code followerId} follows {@code followingId}. */
  void deleteAll(Long followerId, Long followingId);

  /** Deletes every follow record in which this user follows or is followed. */
  void deleteAllInvolving(Long userId);
}
