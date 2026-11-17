package io.conduit.persistence.adapter;

import io.conduit.core.model.Article;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.persistence.jpa.ArticleJpaRepository;
import java.util.Collection;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

/** Implements the core {@link ArticleRepository} port with Spring Data JPA. */
@Repository
public class ArticleRepositoryAdapter implements ArticleRepository {

  private final ArticleJpaRepository jpa;

  public ArticleRepositoryAdapter(ArticleJpaRepository jpa) {
    this.jpa = jpa;
  }

  /** Flushed at once, so the audited timestamps are set on the returned entity. */
  @Override
  @Transactional
  public Article save(Article article) {
    return jpa.saveAndFlush(article);
  }

  @Override
  public Optional<Article> findFirstBySlug(String slug) {
    return jpa.findFirstBySlugOrderByIdAsc(slug);
  }

  @Override
  public boolean existsByTitle(String title) {
    return jpa.existsByTitle(title);
  }

  @Override
  @Transactional
  public void delete(Article article) {
    jpa.delete(article);
    jpa.flush();
  }

  @Override
  public Map<Long, Long> countFavorites(Collection<Long> articleIds) {
    Map<Long, Long> counts = new HashMap<>();
    for (Object[] row : jpa.countFavorites(articleIds)) {
      counts.put((Long) row[0], (Long) row[1]);
    }
    return counts;
  }

  @Override
  public Set<Long> favoritedBy(Long userId, Collection<Long> articleIds) {
    return jpa.favoritedBy(userId, articleIds);
  }

  @Override
  @Transactional
  public void deleteAllByAuthorId(Long userId) {
    jpa.deleteByAuthorId(userId);
    jpa.flush();
  }
}
