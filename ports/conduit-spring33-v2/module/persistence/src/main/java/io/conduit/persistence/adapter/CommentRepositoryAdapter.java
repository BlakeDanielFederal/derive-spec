package io.conduit.persistence.adapter;

import io.conduit.core.model.Comment;
import io.conduit.core.repository.CommentRepository;
import io.conduit.persistence.jpa.CommentJpaRepository;
import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

/** Implements the core {@link CommentRepository} port with Spring Data JPA. */
@Repository
public class CommentRepositoryAdapter implements CommentRepository {

  private final CommentJpaRepository jpa;

  public CommentRepositoryAdapter(CommentJpaRepository jpa) {
    this.jpa = jpa;
  }

  /** Flushed at once, so the id and audited timestamps are set on the returned entity. */
  @Override
  @Transactional
  public Comment save(Comment comment) {
    return jpa.saveAndFlush(comment);
  }

  @Override
  public List<Comment> findAll() {
    return jpa.findAllByOrderByIdAsc();
  }

  @Override
  public Optional<Comment> findByIdAndAuthorId(Long id, Long authorId) {
    return jpa.findByIdAndAuthorId(id, authorId);
  }

  @Override
  @Transactional
  public void delete(Comment comment) {
    jpa.delete(comment);
    jpa.flush();
  }

  @Override
  @Transactional
  public void deleteAllByAuthorId(Long userId) {
    jpa.deleteByAuthorId(userId);
    jpa.flush();
  }
}
