package io.conduit.core.service;

import io.conduit.core.model.Article;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleFilter;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.OffsetLimit;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.function.Consumer;

/** In-memory fake of the article repository port for core unit tests. */
class InMemoryArticleRepository implements ArticleRepository {

  final List<Article> saved = new ArrayList<>();

  /** Favorites as (article id, user id) pairs. */
  final Set<List<Long>> favorites = new HashSet<>();

  /** Usernames of the users who favorited something, by id (for the favorited filter). */
  final Map<Long, String> usernames = new HashMap<>();

  /** The follow rows the feed reads; tests that use the feed set it. */
  InMemoryFollowRepository follows = new InMemoryFollowRepository();

  Consumer<Long> onDeleteAllByAuthor = id -> {};
  private long lastId;

  static void assignId(Object entity, long id) {
    try {
      java.lang.reflect.Field field = entity.getClass().getDeclaredField("id");
      field.setAccessible(true);
      field.set(entity, id);
    } catch (ReflectiveOperationException e) {
      throw new IllegalStateException(e);
    }
  }

  void favorite(Article article, User user) {
    favorites.add(List.of(article.getId(), user.getId()));
    usernames.put(user.getId(), user.getUsername());
  }

  private static final Comparator<Article> NEWEST_FIRST =
      Comparator.comparing(Article::getCreatedAt, Comparator.nullsFirst(Comparator.naturalOrder()))
          .thenComparing(Article::getId)
          .reversed();

  @Override
  public List<Article> findAll(ArticleFilter filter, OffsetLimit page) {
    List<Article> list =
        saved.stream()
            .filter(
                a ->
                    filter.tag() == null
                        || a.getTags().stream().map(Tag::getName).anyMatch(filter.tag()::equals))
            .filter(
                a -> filter.author() == null || filter.author().equals(a.getAuthor().getUsername()))
            .filter(
                a ->
                    filter.favorited() == null
                        || favorites.stream()
                            .anyMatch(
                                f ->
                                    f.get(0).equals(a.getId())
                                        && filter.favorited().equals(usernames.get(f.get(1)))))
            .sorted(NEWEST_FIRST)
            .toList();
    if (page == null) {
      return list;
    }
    return list.stream().skip(page.offset()).limit(page.limit()).toList();
  }

  @Override
  public List<Article> findByAuthorFollowing(Long userId) {
    return saved.stream()
        .filter(a -> follows.exists(a.getAuthor().getId(), userId))
        .sorted(NEWEST_FIRST)
        .toList();
  }

  @Override
  public void addFavorite(Article article, User user) {
    favorite(article, user);
  }

  @Override
  public void removeFavorite(Article article, User user) {
    favorites.remove(List.of(article.getId(), user.getId()));
  }

  @Override
  public Article save(Article article) {
    if (article.getId() == null) {
      assignId(article, ++lastId);
    }
    if (!saved.contains(article)) {
      saved.add(article);
    }
    return article;
  }

  @Override
  public Optional<Article> findFirstBySlug(String slug) {
    return saved.stream()
        .filter(a -> Objects.equals(a.getSlug(), slug))
        .min(Comparator.comparing(Article::getId));
  }

  @Override
  public boolean existsByTitle(String title) {
    return saved.stream().anyMatch(a -> Objects.equals(a.getTitle(), title));
  }

  @Override
  public void delete(Article article) {
    saved.remove(article);
  }

  @Override
  public Map<Long, Long> countFavorites(Collection<Long> articleIds) {
    Map<Long, Long> counts = new HashMap<>();
    for (List<Long> f : favorites) {
      if (articleIds.contains(f.get(0))) {
        counts.merge(f.get(0), 1L, Long::sum);
      }
    }
    return counts;
  }

  @Override
  public Set<Long> favoritedBy(Long userId, Collection<Long> articleIds) {
    Set<Long> ids = new HashSet<>();
    for (List<Long> f : favorites) {
      if (articleIds.contains(f.get(0)) && Objects.equals(f.get(1), userId)) {
        ids.add(f.get(0));
      }
    }
    return ids;
  }

  @Override
  public void deleteAllByAuthorId(Long userId) {
    onDeleteAllByAuthor.accept(userId);
  }
}
