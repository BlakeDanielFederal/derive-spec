package io.conduit.core.testing;

import io.conduit.core.model.Article;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.service.ArticleQuery;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Predicate;
import java.util.stream.Collectors;
import java.util.stream.Stream;

/** In-memory {@link ArticleRepository} for unit tests. */
public class InMemoryArticleRepository implements ArticleRepository {

  private final List<Article> rows = new ArrayList<>();
  private final AtomicLong sequence = new AtomicLong();
  private int saves;
  private InMemoryFollowRepository follows;

  @Override
  public Article save(Article article) {
    saves++;
    if (article.getId() == null) {
      Ids.assign(article, sequence.incrementAndGet());
      rows.add(article);
    }
    return article;
  }

  @Override
  public Optional<Article> findBySlug(String slug) {
    return rows.stream().filter(a -> Objects.equals(a.getSlug(), slug)).findFirst();
  }

  /** No concurrency in memory: the same as {@link #findBySlug(String)}. */
  @Override
  public Optional<Article> findBySlugForUpdate(String slug) {
    return findBySlug(slug);
  }

  @Override
  public boolean existsByTitle(String title) {
    return rows.stream().anyMatch(a -> Objects.equals(a.getTitle(), title));
  }

  @Override
  public List<Article> findAllByAuthor(User author) {
    return rows.stream().filter(a -> a.getAuthor().equals(author)).toList();
  }

  @Override
  public List<Article> findAllFavoritedBy(User user) {
    return rows.stream().filter(a -> a.getFavoritedBy().contains(user)).toList();
  }

  /** Newest first; creation order stands in for the timestamp, which auditing sets in storage. */
  @Override
  public List<Article> findAll(ArticleQuery query) {
    Predicate<Article> matches = a -> true;
    if (query.tag() != null) {
      matches =
          matches.and(a -> a.getTags().stream().anyMatch(t -> query.tag().equals(t.getName())));
    }
    if (query.author() != null) {
      matches = matches.and(a -> query.author().equals(a.getAuthor().getUsername()));
    }
    if (query.favorited() != null) {
      matches =
          matches.and(
              a ->
                  a.getFavoritedBy().stream()
                      .anyMatch(u -> query.favorited().equals(u.getUsername())));
    }
    Stream<Article> newestFirst = newestFirst().filter(matches);
    if (query.paged()) {
      newestFirst = newestFirst.skip(query.offset()).limit(query.limit());
    }
    return newestFirst.toList();
  }

  @Override
  public List<Article> findByAuthorsFollowing(Long userId) {
    if (follows == null) {
      return List.of();
    }
    return newestFirst().filter(a -> follows.exists(a.getAuthor().getId(), userId)).toList();
  }

  @Override
  public Map<Long, List<String>> findTagNames(Collection<Long> articleIds) {
    Map<Long, List<String>> names = new HashMap<>();
    for (Article a : rows) {
      if (articleIds.contains(a.getId()) && !a.getTags().isEmpty()) {
        names.put(a.getId(), a.getTags().stream().map(Tag::getName).toList());
      }
    }
    return names;
  }

  @Override
  public Map<Long, Long> countFavorites(Collection<Long> articleIds) {
    return rows.stream()
        .filter(a -> articleIds.contains(a.getId()) && !a.getFavoritedBy().isEmpty())
        .collect(Collectors.toMap(Article::getId, a -> (long) a.getFavoritedBy().size()));
  }

  @Override
  public Set<Long> findFavoritedIds(Long userId, Collection<Long> articleIds) {
    return rows.stream()
        .filter(a -> articleIds.contains(a.getId()))
        .filter(a -> a.getFavoritedBy().stream().anyMatch(u -> userId.equals(u.getId())))
        .map(Article::getId)
        .collect(Collectors.toSet());
  }

  /** Lets the feed see follow records. */
  public InMemoryArticleRepository withFollows(InMemoryFollowRepository follows) {
    this.follows = follows;
    return this;
  }

  private Stream<Article> newestFirst() {
    return rows.stream().sorted(Comparator.comparing(Article::getId).reversed());
  }

  @Override
  public void delete(Article article) {
    rows.remove(article);
  }

  public List<Article> all() {
    return List.copyOf(rows);
  }

  public int saveCount() {
    return saves;
  }

  public void clear() {
    rows.clear();
    sequence.set(0);
  }
}
