package io.conduit.persistence.adapter;

import io.conduit.core.repository.CommentRepository;
import io.conduit.persistence.jpa.CommentJpaRepository;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

/** Implements the core {@link CommentRepository} port with Spring Data JPA. */
@Repository
public class CommentRepositoryAdapter implements CommentRepository {

  private final CommentJpaRepository jpa;

  public CommentRepositoryAdapter(CommentJpaRepository jpa) {
    this.jpa = jpa;
  }

  @Override
  @Transactional
  public void deleteAllByAuthorId(Long userId) {
    jpa.deleteByAuthorId(userId);
    jpa.flush();
  }
}
