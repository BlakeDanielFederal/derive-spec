package io.conduit.persistence.adapter;

import io.conduit.core.model.Follow;
import io.conduit.core.repository.FollowRepository;
import io.conduit.persistence.jpa.FollowJpaRepository;
import org.springframework.stereotype.Repository;

@Repository
class FollowRepositoryAdapter implements FollowRepository {

  private final FollowJpaRepository jpa;

  FollowRepositoryAdapter(FollowJpaRepository jpa) {
    this.jpa = jpa;
  }

  @Override
  public Follow save(Follow follow) {
    return jpa.save(follow);
  }

  @Override
  public void deleteAllInvolving(Long userId) {
    jpa.deleteByFollowerIdOrFollowingId(userId, userId);
  }
}
