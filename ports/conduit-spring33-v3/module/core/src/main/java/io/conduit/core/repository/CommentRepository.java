package io.conduit.core.repository;

import io.conduit.core.model.Comment;
import java.util.Optional;

/** Comments storage, implemented by the persistence module. */
public interface CommentRepository {

  Comment save(Comment comment);

  Optional<Comment> findById(Long id);
}
