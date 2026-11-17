package io.conduit.persistence.jpa;

import io.conduit.core.model.Follow;
import org.springframework.data.jpa.repository.JpaRepository;

/** Spring Data repository for {@link Follow}. */
public interface FollowJpaRepository extends JpaRepository<Follow, Long> {

  boolean existsByFollowerIdAndFollowingId(Long followerId, Long followingId);

  /** Derived delete: removes every row of the pair. */
  void deleteByFollowerIdAndFollowingId(Long followerId, Long followingId);
}
