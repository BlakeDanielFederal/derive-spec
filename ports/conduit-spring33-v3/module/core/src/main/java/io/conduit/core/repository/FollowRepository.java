package io.conduit.core.repository;

import io.conduit.core.model.Follow;

/** Follow records storage, implemented by the persistence module. */
public interface FollowRepository {

  Follow save(Follow follow);

  /** Deletes every follow record in which this user follows or is followed. */
  void deleteAllInvolving(Long userId);
}
