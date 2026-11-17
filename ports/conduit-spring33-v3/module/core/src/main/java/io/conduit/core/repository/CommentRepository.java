package io.conduit.core.repository;

import io.conduit.core.model.Comment;
import io.conduit.core.model.User;
import java.util.List;
import java.util.Optional;

/** Comments storage, implemented by the persistence module. */
public interface CommentRepository {

  Comment save(Comment comment);

  Optional<Comment> findById(Long id);

  /** Every comment, in id order, with its author loaded (one query, no N+1). */
  List<Comment> findAll();

  /** The comment with this id if this user wrote it. */
  Optional<Comment> findByIdAndAuthor(Long id, User author);

  void delete(Comment comment);

  /** Deletes every comment this user wrote. */
  void deleteAllByAuthor(User author);

  /** Deletes every comment, by anyone, on the articles this user wrote. */
  void deleteAllOnArticlesBy(User author);
}
