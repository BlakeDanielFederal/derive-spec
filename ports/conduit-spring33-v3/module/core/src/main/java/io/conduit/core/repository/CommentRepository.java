package io.conduit.core.repository;

import io.conduit.core.model.Comment;
import io.conduit.core.model.User;
import java.util.Optional;

/** Comments storage, implemented by the persistence module. */
public interface CommentRepository {

  Comment save(Comment comment);

  Optional<Comment> findById(Long id);

  /** Deletes every comment this user wrote. */
  void deleteAllByAuthor(User author);

  /** Deletes every comment, by anyone, on the articles this user wrote. */
  void deleteAllOnArticlesBy(User author);
}
