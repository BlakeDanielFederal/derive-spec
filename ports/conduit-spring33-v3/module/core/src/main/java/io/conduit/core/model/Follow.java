package io.conduit.core.model;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

/**
 * A follow relationship record (table {@code followers}, RULE-024): who follows whom. Like the
 * legacy join table it has its own id but no timestamps, and the data store does not guard it: both
 * ids are nullable, with no foreign keys and no unique pair. Idempotency and self-follow rules
 * belong to the follow service.
 */
@Entity
@Table(name = "followers")
public class Follow {

  @Id
  @GeneratedValue(strategy = GenerationType.IDENTITY)
  @Column(name = "id")
  private Long id;

  @Column(name = "follower_id")
  private Long followerId;

  @Column(name = "following_id")
  private Long followingId;

  protected Follow() {}

  public Follow(Long followerId, Long followingId) {
    this.followerId = followerId;
    this.followingId = followingId;
  }

  public Long getId() {
    return id;
  }

  public Long getFollowerId() {
    return followerId;
  }

  public Long getFollowingId() {
    return followingId;
  }
}
