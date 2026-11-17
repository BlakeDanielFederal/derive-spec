package io.conduit.persistence.jpa;

import io.conduit.core.model.Comment;
import io.conduit.core.model.User;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CommentJpaRepository extends JpaRepository<Comment, Long> {

  /** Every comment in id order, each with its author in the same query. */
  @EntityGraph(attributePaths = "author")
  List<Comment> findAllByOrderByIdAsc();

  @EntityGraph(attributePaths = "author")
  Optional<Comment> findByIdAndAuthor(Long id, User author);

  void deleteByAuthor(User author);

  void deleteByArticleAuthor(User author);
}
