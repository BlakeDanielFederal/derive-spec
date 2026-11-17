package io.conduit.core.service;

import io.conduit.core.model.Comment;
import io.conduit.core.repository.CommentRepository;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Consumer;

/** In-memory fake of the comment repository port for core unit tests. */
class InMemoryCommentRepository implements CommentRepository {

  final List<Comment> saved = new ArrayList<>();
  Consumer<Long> onDeleteAllByAuthor = id -> {};
  private long lastId;

  @Override
  public Comment save(Comment comment) {
    if (comment.getId() == null) {
      InMemoryArticleRepository.assignId(comment, ++lastId);
    }
    saved.add(comment);
    return comment;
  }

  @Override
  public List<Comment> findAll() {
    return List.copyOf(saved);
  }

  @Override
  public Optional<Comment> findByIdAndAuthorId(Long id, Long authorId) {
    return saved.stream()
        .filter(c -> Objects.equals(c.getId(), id) && Objects.equals(c.ownerId(), authorId))
        .findFirst();
  }

  @Override
  public void delete(Comment comment) {
    saved.remove(comment);
  }

  @Override
  public void deleteAllByAuthorId(Long userId) {
    onDeleteAllByAuthor.accept(userId);
  }
}
