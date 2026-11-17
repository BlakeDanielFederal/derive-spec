package io.conduit.persistence.jpa;

import io.conduit.core.model.Comment;
import io.conduit.core.model.User;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CommentJpaRepository extends JpaRepository<Comment, Long> {

  void deleteByAuthor(User author);

  void deleteByArticleAuthor(User author);
}
