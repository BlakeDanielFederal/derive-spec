package io.conduit.core.testing;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleRepository;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicLong;

/** In-memory {@link ArticleRepository} for unit tests. */
public class InMemoryArticleRepository implements ArticleRepository {

  private final List<Article> rows = new ArrayList<>();
  private final AtomicLong sequence = new AtomicLong();
  private int saves;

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
}
