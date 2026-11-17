package io.conduit.persistence.jpa;

import io.conduit.core.model.Comment;
import org.springframework.data.jpa.repository.JpaRepository;

/** Spring Data repository for {@link Comment}. */
public interface CommentJpaRepository extends JpaRepository<Comment, Long> {

  /** Derived delete: loads and removes each comment of the author. */
  void deleteByAuthorId(Long authorId);
}
