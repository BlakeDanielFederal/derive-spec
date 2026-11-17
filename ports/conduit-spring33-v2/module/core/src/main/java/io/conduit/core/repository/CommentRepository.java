package io.conduit.core.repository;

import io.conduit.core.model.Comment;
import java.util.List;
import java.util.Optional;

/** Port for comment storage; implemented by the persistence module. */
public interface CommentRepository {

  /** Inserts the comment and writes it out at once (its id and timestamps are set). */
  Comment save(Comment comment);

  /** Every comment, oldest first (by id), with its author loaded. */
  List<Comment> findAll();

  /** The comment with this id, if the given user wrote it. */
  Optional<Comment> findByIdAndAuthorId(Long id, Long authorId);

  void delete(Comment comment);

  /** Removes every comment written by the given user. */
  void deleteAllByAuthorId(Long userId);
}
