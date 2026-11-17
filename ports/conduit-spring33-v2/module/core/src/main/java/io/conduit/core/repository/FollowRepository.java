package io.conduit.core.repository;

/** Port for the follow relationship (legacy {@code followers} rows); persistence implements it. */
public interface FollowRepository {

  /** Whether {@code followerId} follows {@code followingId}. */
  boolean exists(Long followerId, Long followingId);

  /** Records that {@code followerId} follows {@code followingId}. */
  void add(Long followerId, Long followingId);

  /** Removes every record of {@code followerId} following {@code followingId}. */
  void remove(Long followerId, Long followingId);
}
