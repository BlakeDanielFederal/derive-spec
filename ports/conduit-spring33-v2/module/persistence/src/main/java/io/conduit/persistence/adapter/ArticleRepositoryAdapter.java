package io.conduit.persistence.adapter;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleFilter;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.OffsetLimit;
import io.conduit.persistence.jpa.ArticleJpaRepository;
import io.conduit.persistence.spec.ArticleSpecifications;
import io.conduit.persistence.spec.OffsetPageRequest;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

/** Implements the core {@link ArticleRepository} port with Spring Data JPA. */
@Repository
public class ArticleRepositoryAdapter implements ArticleRepository {

  /** Newest first; equal timestamps fall back to the newer id. */
  static final Sort NEWEST_FIRST = Sort.by(Sort.Order.desc("createdAt"), Sort.Order.desc("id"));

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
  public List<Article> findAll(ArticleFilter filter, OffsetLimit page) {
    var spec = ArticleSpecifications.matching(filter);
    if (page == null) {
      return jpa.findAll(spec, NEWEST_FIRST);
    }
    if (page.limit() == 0) {
      return List.of();
    }
    return jpa.findAll(spec, new OffsetPageRequest(page.offset(), page.limit(), NEWEST_FIRST))
        .getContent();
  }

  @Override
  public List<Article> findByAuthorFollowing(Long userId) {
    return jpa.findAll(ArticleSpecifications.authorFollows(userId), NEWEST_FIRST);
  }

  /** Adds the articles_users link through the article's collection and writes it out. */
  @Override
  @Transactional
  public void addFavorite(Article article, User user) {
    article.getFavoritedBy().add(user);
    jpa.saveAndFlush(article);
  }

  @Override
  @Transactional
  public void removeFavorite(Article article, User user) {
    if (article.getFavoritedBy().removeIf(u -> u.getId().equals(user.getId()))) {
      jpa.saveAndFlush(article);
    }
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
