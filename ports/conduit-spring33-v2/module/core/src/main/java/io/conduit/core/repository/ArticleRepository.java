package io.conduit.core.repository;

/** Port for article storage; implemented by the persistence module. */
public interface ArticleRepository {

  /** Removes every article written by the given user (with their tag and favorite links). */
  void deleteAllByAuthorId(Long userId);
}
