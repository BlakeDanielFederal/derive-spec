package io.conduit.core.repository;

/** Port for comment storage; implemented by the persistence module. */
public interface CommentRepository {

  /** Removes every comment written by the given user. */
  void deleteAllByAuthorId(Long userId);
}
