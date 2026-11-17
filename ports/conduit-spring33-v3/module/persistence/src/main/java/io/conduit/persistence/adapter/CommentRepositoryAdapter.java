package io.conduit.persistence.adapter;

import io.conduit.core.model.Comment;
import io.conduit.core.model.User;
import io.conduit.core.repository.CommentRepository;
import io.conduit.persistence.jpa.CommentJpaRepository;
import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Repository;

@Repository
class CommentRepositoryAdapter implements CommentRepository {

  private final CommentJpaRepository jpa;

  CommentRepositoryAdapter(CommentJpaRepository jpa) {
    this.jpa = jpa;
  }

  @Override
  public Comment save(Comment comment) {
    return jpa.save(comment);
  }

  @Override
  public Optional<Comment> findById(Long id) {
    return jpa.findById(id);
  }

  @Override
  public List<Comment> findAll() {
    return jpa.findAllByOrderByIdAsc();
  }

  @Override
  public Optional<Comment> findByIdAndAuthor(Long id, User author) {
    return jpa.findByIdAndAuthor(id, author);
  }

  @Override
  public void delete(Comment comment) {
    jpa.delete(comment);
  }

  @Override
  public void deleteAllByAuthor(User author) {
    jpa.deleteByAuthor(author);
  }

  @Override
  public void deleteAllOnArticlesBy(User author) {
    jpa.deleteByArticleAuthor(author);
  }
}
