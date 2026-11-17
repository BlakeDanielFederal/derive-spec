package io.conduit.persistence.adapter;

import io.conduit.core.model.Follow;
import io.conduit.core.repository.FollowRepository;
import io.conduit.persistence.jpa.FollowJpaRepository;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

/** Implements the core {@link FollowRepository} port over the legacy followers table. */
@Repository
public class FollowRepositoryAdapter implements FollowRepository {

  private final FollowJpaRepository jpa;

  public FollowRepositoryAdapter(FollowJpaRepository jpa) {
    this.jpa = jpa;
  }

  @Override
  public boolean exists(Long followerId, Long followingId) {
    return jpa.existsByFollowerIdAndFollowingId(followerId, followingId);
  }

  @Override
  public void add(Long followerId, Long followingId) {
    jpa.save(new Follow(followerId, followingId));
  }

  @Override
  @Transactional
  public void remove(Long followerId, Long followingId) {
    jpa.deleteByFollowerIdAndFollowingId(followerId, followingId);
    jpa.flush();
  }
}
