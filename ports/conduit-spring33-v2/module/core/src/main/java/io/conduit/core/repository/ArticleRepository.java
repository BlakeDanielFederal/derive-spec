package io.conduit.core.repository;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

/** Port for article storage; implemented by the persistence module. */
public interface ArticleRepository {

  /** Inserts or updates the article (with its tag links) and writes it out at once. */
  Article save(Article article);

  /**
   * The article with this slug, with its author loaded. Slugs are not unique (RULE-056); when
   * several articles share one, the oldest (lowest id) is the one found.
   */
  Optional<Article> findFirstBySlug(String slug);

  /** Whether an article with exactly this title exists (case-sensitive). */
  boolean existsByTitle(String title);

  /** Removes the article with its tag and favorite links. */
  void delete(Article article);

  /**
   * The articles matching the filter, newest first (ties by id, newest first), each article once,
   * with their authors loaded; only the given page of them when {@code page} is not null.
   */
  List<Article> findAll(ArticleFilter filter, OffsetLimit page);

  /**
   * The feed of a user (RULE-044): the articles whose author follows that user, newest first, with
   * their authors loaded.
   */
  List<Article> findByAuthorFollowing(Long userId);

  /** Favorite counts per article id, in one query; articles without favorites are absent. */
  Map<Long, Long> countFavorites(Collection<Long> articleIds);

  /** Which of the given articles the user favorited, in one query. */
  Set<Long> favoritedBy(Long userId, Collection<Long> articleIds);

  /** Records that the user favorited the article (one articles_users row). */
  void addFavorite(Article article, User user);

  /** Removes every record of the user favoriting the article. */
  void removeFavorite(Article article, User user);

  /** Removes every article written by the given user (with their tag and favorite links). */
  void deleteAllByAuthorId(Long userId);
}
