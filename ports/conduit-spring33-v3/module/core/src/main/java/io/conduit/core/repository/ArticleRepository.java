package io.conduit.core.repository;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.service.ArticleQuery;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

/**
 * Articles storage, implemented by the persistence module. Every finder returns articles with their
 * author loaded; the per-article tag names and favorite figures are read in one batched query per
 * page (no N+1).
 */
public interface ArticleRepository {

  Article save(Article article);

  /** The first article with this slug; slugs are not unique (RULE-011, RULE-034). */
  Optional<Article> findBySlug(String slug);

  /**
   * {@link #findBySlug(String)}, locking the article's row until the transaction ends, so that
   * favorites of one article are applied one after another (the favorites join table has no unique
   * pair to rely on).
   */
  Optional<Article> findBySlugForUpdate(String slug);

  boolean existsByTitle(String title);

  /** Articles written by this user. */
  List<Article> findAllByAuthor(User author);

  /** Articles this user has favorited ({@code articles_users}). */
  List<Article> findAllFavoritedBy(User user);

  /** The filtered list, newest first, paged when the query says so (RULE-033). */
  List<Article> findAll(ArticleQuery query);

  /**
   * Articles whose author is one of this user's followers (a {@code followers} row with the author
   * as follower and this user as followed), newest first, unpaged (RULE-031).
   */
  List<Article> findByAuthorsFollowing(Long userId);

  /** Tag names per article id, each list in stored order; articles without tags are absent. */
  Map<Long, List<String>> findTagNames(Collection<Long> articleIds);

  /** Favorite records per article id; articles without favorites are absent. */
  Map<Long, Long> countFavorites(Collection<Long> articleIds);

  /** The ids, among those given, of the articles this user favorited. */
  Set<Long> findFavoritedIds(Long userId, Collection<Long> articleIds);

  void delete(Article article);
}
