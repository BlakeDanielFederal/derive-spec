package io.conduit.persistence.jpa;

import io.conduit.core.model.Follow;
import org.springframework.data.jpa.repository.JpaRepository;

public interface FollowJpaRepository extends JpaRepository<Follow, Long> {

  boolean existsByFollowerIdAndFollowingId(Long followerId, Long followingId);

  void deleteByFollowerIdAndFollowingId(Long followerId, Long followingId);

  void deleteByFollowerIdOrFollowingId(Long followerId, Long followingId);
}
