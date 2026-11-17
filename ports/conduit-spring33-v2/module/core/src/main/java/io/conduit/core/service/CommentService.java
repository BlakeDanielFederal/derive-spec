package io.conduit.core.service;

import io.conduit.core.error.NotFoundException;
import io.conduit.core.error.ValidationException;
import io.conduit.core.model.Article;
import io.conduit.core.model.Comment;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.CommentRepository;
import io.conduit.core.repository.FollowRepository;
import jakarta.transaction.Transactional;
import java.util.List;
import java.util.Map;

/**
 * Comments under an article slug (RULE-024, 015, 046, 023, 003). Every operation first resolves the
 * article; an unknown slug is a {@link NotFoundException}. The legacy contract is kept where the
 * design leaves questions open: the listing returns every comment (RULE-046), a delete looks the
 * comment up among the current user's own comments only, whatever the article (RULE-023), and
 * {@code following} says whether the comment's author follows the viewer (RULE-003).
 */
public class CommentService {

  static final String BLANK = "can't be blank";

  private final ArticleRepository articles;
  private final CommentRepository comments;
  private final FollowRepository follows;

  public CommentService(
      ArticleRepository articles, CommentRepository comments, FollowRepository follows) {
    this.articles = articles;
    this.comments = comments;
    this.follows = follows;
  }

  /**
   * RULE-046: every comment in the system, oldest first. Legacy renders the list without a viewer,
   * so {@code following} is false throughout.
   */
  @Transactional
  public List<CommentDetails> list(String slug) {
    article(slug);
    return comments.findAll().stream()
        .map(c -> new CommentDetails(c, c.getAuthor(), false))
        .toList();
  }

  /** RULE-024 / RULE-015: a comment by {@code author}; the body is required on create. */
  @Transactional
  public CommentDetails create(String slug, User author, String body) {
    Article article = article(slug);
    if (body == null || body.isBlank()) {
      throw new ValidationException(Map.of("body", List.of(BLANK)));
    }
    Comment comment = comments.save(new Comment(article, author, body));
    return new CommentDetails(comment, author, follows.exists(author.getId(), author.getId()));
  }

  /**
   * RULE-023: deletes the comment with this id if {@code current} wrote it; another user's comment,
   * or no comment at all, is a {@link NotFoundException}. The article must exist but is not checked
   * against the comment.
   */
  @Transactional
  public void delete(String slug, User current, Long id) {
    article(slug);
    Comment comment =
        comments
            .findByIdAndAuthorId(id, current.getId())
            .orElseThrow(() -> new NotFoundException("comment"));
    comments.delete(comment);
  }

  private Article article(String slug) {
    return articles.findFirstBySlug(slug).orElseThrow(() -> new NotFoundException("article"));
  }
}
