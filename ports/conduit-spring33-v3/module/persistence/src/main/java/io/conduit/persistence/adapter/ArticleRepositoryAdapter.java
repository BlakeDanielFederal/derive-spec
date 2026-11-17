package io.conduit.persistence.adapter;

import static io.conduit.persistence.spec.ArticleSpecifications.byFollowersOf;
import static io.conduit.persistence.spec.ArticleSpecifications.favoritedBy;
import static io.conduit.persistence.spec.ArticleSpecifications.taggedWith;
import static io.conduit.persistence.spec.ArticleSpecifications.writtenBy;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.service.ArticleQuery;
import io.conduit.persistence.jpa.ArticleJpaRepository;
import io.conduit.persistence.jpa.ArticleJpaRepository.ArticleFavoriteCount;
import io.conduit.persistence.jpa.ArticleJpaRepository.ArticleTagName;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.stereotype.Repository;

@Repository
class ArticleRepositoryAdapter implements ArticleRepository {

  private static final Sort NEWEST_FIRST = Sort.by(Sort.Direction.DESC, "createdAt");

  private final ArticleJpaRepository jpa;

  ArticleRepositoryAdapter(ArticleJpaRepository jpa) {
    this.jpa = jpa;
  }

  @Override
  public Article save(Article article) {
    return jpa.save(article);
  }

  @Override
  public Optional<Article> findBySlug(String slug) {
    return jpa.findFirstBySlugOrderByIdAsc(slug);
  }

  @Override
  public Optional<Article> findBySlugForUpdate(String slug) {
    return jpa.findFirstForUpdateBySlugOrderByIdAsc(slug);
  }

  @Override
  public boolean existsByTitle(String title) {
    return jpa.existsByTitle(title);
  }

  @Override
  public List<Article> findAllByAuthor(User author) {
    return jpa.findByAuthor(author);
  }

  @Override
  public List<Article> findAllFavoritedBy(User user) {
    return jpa.findByFavoritedBy(user);
  }

  @Override
  public List<Article> findAll(ArticleQuery query) {
    Specification<Article> spec =
        Specification.where(taggedWith(query.tag()))
            .and(writtenBy(query.author()))
            .and(favoritedBy(query.favorited()));
    if (!query.paged()) {
      return jpa.findAll(spec, NEWEST_FIRST);
    }
    if (query.limit() < 1) {
      return List.of();
    }
    return jpa.findAll(
            spec, new OffsetLimitRequest(Math.max(0, query.offset()), query.limit(), NEWEST_FIRST))
        .getContent();
  }

  @Override
  public List<Article> findByAuthorsFollowing(Long userId) {
    return jpa.findAll(byFollowersOf(userId), NEWEST_FIRST);
  }

  @Override
  public Map<Long, List<String>> findTagNames(Collection<Long> articleIds) {
    Map<Long, List<String>> names = new LinkedHashMap<>();
    for (ArticleTagName row : jpa.findTagNames(articleIds)) {
      names.computeIfAbsent(row.getArticleId(), id -> new ArrayList<>()).add(row.getName());
    }
    return names;
  }

  @Override
  public Map<Long, Long> countFavorites(Collection<Long> articleIds) {
    return jpa.countFavorites(articleIds).stream()
        .collect(
            Collectors.toMap(ArticleFavoriteCount::getArticleId, ArticleFavoriteCount::getTotal));
  }

  @Override
  public Set<Long> findFavoritedIds(Long userId, Collection<Long> articleIds) {
    return new HashSet<>(jpa.findFavoritedIds(userId, articleIds));
  }

  @Override
  public void delete(Article article) {
    jpa.delete(article);
  }
}
