package io.conduit.core.repository;

import io.conduit.core.model.Follow;

/** Follow records storage, implemented by the persistence module. */
public interface FollowRepository {

  Follow save(Follow follow);
}
