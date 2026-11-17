package io.conduit.persistence.jpa;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import jakarta.persistence.LockModeType;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

/** Articles; every finder that feeds a response loads the author in the same query. */
public interface ArticleJpaRepository
    extends JpaRepository<Article, Long>, JpaSpecificationExecutor<Article> {

  @EntityGraph(attributePaths = "author")
  Optional<Article> findFirstBySlugOrderByIdAsc(String slug);

  /**
   * The first article with this slug and its author, the article's row read with {@code SELECT ...
   * FOR UPDATE}.
   */
  @Lock(LockModeType.PESSIMISTIC_WRITE)
  @EntityGraph(attributePaths = "author")
  Optional<Article> findFirstForUpdateBySlugOrderByIdAsc(String slug);

  boolean existsByTitle(String title);

  List<Article> findByAuthor(User author);

  List<Article> findByFavoritedBy(User user);

  @Override
  @EntityGraph(attributePaths = "author")
  List<Article> findAll(Specification<Article> spec, Sort sort);

  @Override
  @EntityGraph(attributePaths = "author")
  Page<Article> findAll(Specification<Article> spec, Pageable pageable);

  /** One row per {@code articles_tags} row of the given articles. */
  @Query("select a.id as articleId, t.name as name from Article a join a.tags t where a.id in :ids")
  List<ArticleTagName> findTagNames(@Param("ids") Collection<Long> ids);

  /** The number of {@code articles_users} rows per given article that has any. */
  @Query(
      "select a.id as articleId, count(u) as total from Article a join a.favoritedBy u"
          + " where a.id in :ids group by a.id")
  List<ArticleFavoriteCount> countFavorites(@Param("ids") Collection<Long> ids);

  @Query(
      "select distinct a.id from Article a join a.favoritedBy u"
          + " where u.id = :userId and a.id in :ids")
  List<Long> findFavoritedIds(@Param("userId") Long userId, @Param("ids") Collection<Long> ids);

  /** Projection: a tag name of an article. */
  interface ArticleTagName {
    Long getArticleId();

    String getName();
  }

  /** Projection: an article's favorite count. */
  interface ArticleFavoriteCount {
    Long getArticleId();

    Long getTotal();
  }
}
