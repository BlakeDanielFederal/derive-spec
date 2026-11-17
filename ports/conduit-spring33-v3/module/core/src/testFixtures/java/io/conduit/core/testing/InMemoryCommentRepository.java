package io.conduit.core.testing;

import io.conduit.core.model.Comment;
import io.conduit.core.model.User;
import io.conduit.core.repository.CommentRepository;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicLong;

/** In-memory {@link CommentRepository} for unit tests. */
public class InMemoryCommentRepository implements CommentRepository {

  private final List<Comment> rows = new ArrayList<>();
  private final AtomicLong sequence = new AtomicLong();

  @Override
  public Comment save(Comment comment) {
    if (comment.getId() == null) {
      Ids.assign(comment, sequence.incrementAndGet());
      rows.add(comment);
    }
    return comment;
  }

  @Override
  public Optional<Comment> findById(Long id) {
    return rows.stream().filter(c -> Objects.equals(c.getId(), id)).findFirst();
  }

  @Override
  public List<Comment> findAll() {
    return rows.stream().sorted(Comparator.comparing(Comment::getId)).toList();
  }

  @Override
  public Optional<Comment> findByIdAndAuthor(Long id, User author) {
    return findById(id).filter(c -> c.getAuthor().equals(author));
  }

  @Override
  public void delete(Comment comment) {
    rows.remove(comment);
  }

  @Override
  public void deleteAllByAuthor(User author) {
    rows.removeIf(c -> c.getAuthor().equals(author));
  }

  @Override
  public void deleteAllOnArticlesBy(User author) {
    rows.removeIf(c -> c.getArticle().getAuthor().equals(author));
  }

  public List<Comment> all() {
    return List.copyOf(rows);
  }

  public void clear() {
    rows.clear();
    sequence.set(0);
  }
}
