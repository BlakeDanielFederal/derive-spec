package io.conduit.core.model;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

/**
 * One row of the legacy {@code followers} table: {@code follower_id} follows {@code
 * following_id}. Legacy declares no foreign keys, no uniqueness and no timestamps here, so the ids
 * are plain values; duplicate prevention belongs to the follow service.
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
