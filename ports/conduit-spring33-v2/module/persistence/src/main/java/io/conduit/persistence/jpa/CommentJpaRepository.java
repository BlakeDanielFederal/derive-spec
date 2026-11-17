package io.conduit.persistence.jpa;

import io.conduit.core.model.Comment;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;

/** Spring Data repository for {@link Comment}. */
public interface CommentJpaRepository extends JpaRepository<Comment, Long> {

  /** Every comment by id, the authors fetched in the same query. */
  @EntityGraph(attributePaths = "author")
  List<Comment> findAllByOrderByIdAsc();

  Optional<Comment> findByIdAndAuthorId(Long id, Long authorId);

  /** Derived delete: loads and removes each comment of the author. */
  void deleteByAuthorId(Long authorId);
}
