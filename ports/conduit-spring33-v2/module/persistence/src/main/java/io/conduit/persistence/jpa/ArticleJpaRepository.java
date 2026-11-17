package io.conduit.persistence.jpa;

import io.conduit.core.model.Article;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

/** Spring Data repository for {@link Article}; list filters use Specifications. */
public interface ArticleJpaRepository
    extends JpaRepository<Article, Long>, JpaSpecificationExecutor<Article> {

  /** The oldest article with this slug, its author fetched in the same query. */
  @EntityGraph(attributePaths = "author")
  Optional<Article> findFirstBySlugOrderByIdAsc(String slug);

  /** A filtered list, the authors fetched in the same query. */
  @Override
  @EntityGraph(attributePaths = "author")
  List<Article> findAll(Specification<Article> spec, Sort sort);

  /** A page of a filtered list, the authors fetched in the same query. */
  @Override
  @EntityGraph(attributePaths = "author")
  Page<Article> findAll(Specification<Article> spec, Pageable pageable);

  boolean existsByTitle(String title);

  /** One aggregate query: [article id, favorite count] for each favorited article of the list. */
  @Query(
      "select a.id, count(u) from Article a join a.favoritedBy u"
          + " where a.id in :ids group by a.id")
  List<Object[]> countFavorites(@Param("ids") Collection<Long> ids);

  /** The ids among {@code ids} of the articles the user favorited. */
  @Query("select a.id from Article a join a.favoritedBy u where a.id in :ids and u.id = :userId")
  Set<Long> favoritedBy(@Param("userId") Long userId, @Param("ids") Collection<Long> ids);

  /**
   * Derived delete: loads and removes each article of the author, so Hibernate also removes the
   * article's own articles_tags and articles_users links.
   */
  void deleteByAuthorId(Long authorId);
}
