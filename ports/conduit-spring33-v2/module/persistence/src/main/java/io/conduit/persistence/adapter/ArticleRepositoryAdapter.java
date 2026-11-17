package io.conduit.persistence.adapter;

import io.conduit.core.repository.ArticleRepository;
import io.conduit.persistence.jpa.ArticleJpaRepository;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

/** Implements the core {@link ArticleRepository} port with Spring Data JPA. */
@Repository
public class ArticleRepositoryAdapter implements ArticleRepository {

  private final ArticleJpaRepository jpa;

  public ArticleRepositoryAdapter(ArticleJpaRepository jpa) {
    this.jpa = jpa;
  }

  @Override
  @Transactional
  public void deleteAllByAuthorId(Long userId) {
    jpa.deleteByAuthorId(userId);
    jpa.flush();
  }
}
