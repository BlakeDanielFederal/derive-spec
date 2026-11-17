package io.conduit.core.service;

import io.conduit.core.error.NotFoundException;
import io.conduit.core.error.ValidationErrors;
import io.conduit.core.model.Article;
import io.conduit.core.model.Comment;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.CommentRepository;
import io.conduit.core.repository.FollowRepository;
import jakarta.transaction.Transactional;
import java.util.List;
import java.util.Optional;

/**
 * Comment rules: every action needs the article named by its slug (RULE-008); a comment is written
 * by the current user on that article and needs a body (RULE-036, RULE-007); the list holds every
 * comment, whatever the article (RULE-035); a user deletes only their own comments, through any
 * article's slug (RULE-028); and the following flag says whether the comment's author follows the
 * viewer (RULE-045).
 *
 * <p>The unscoped list, the unscoped delete and the flag's direction are legacy behavior kept as
 * the contract while the SME questions in design.md are open.
 */
public class CommentService {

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
   * Every comment, in id order, described without a viewer as legacy renders the list (RULE-035).
   *
   * @throws NotFoundException for an unknown slug
   */
  @Transactional
  public List<CommentDetails> list(String slug) {
    requireArticle(slug);
    return comments.findAll().stream().map(c -> describe(c, null)).toList();
  }

  /**
   * Saves {@code current}'s comment on the article with this slug and describes it for {@code
   * current} (RULE-007, RULE-036, RULE-045).
   *
   * @throws NotFoundException for an unknown slug
   * @throws io.conduit.core.error.ValidationException when the body is blank
   */
  @Transactional
  public CommentDetails create(User current, String slug, String body) {
    Article article = requireArticle(slug);
    new ValidationErrors().requirePresent("body", body).throwIfAny();
    return describe(comments.save(new Comment(article, current, body)), current);
  }

  /**
   * Hard-deletes {@code current}'s comment with this id (RULE-028). The slug must name an article,
   * but not necessarily the comment's.
   *
   * @throws NotFoundException for an unknown slug, or when the id is null or not one of {@code
   *     current}'s comments
   */
  @Transactional
  public void delete(User current, String slug, Long commentId) {
    requireArticle(slug);
    Comment comment =
        (commentId == null
                ? Optional.<Comment>empty()
                : comments.findByIdAndAuthor(commentId, current))
            .orElseThrow(() -> new NotFoundException("No comment " + commentId + " of this user"));
    comments.delete(comment);
  }

  /**
   * The comment with its following flag: true when the comment's author follows {@code viewer}
   * (RULE-045, legacy direction); false without a viewer.
   */
  @Transactional
  public CommentDetails describe(Comment comment, User viewer) {
    boolean following =
        viewer != null
            && viewer.getId() != null
            && follows.exists(comment.getAuthor().getId(), viewer.getId());
    return new CommentDetails(comment, following);
  }

  private Article requireArticle(String slug) {
    return articles
        .findBySlug(slug)
        .orElseThrow(() -> new NotFoundException("No article with slug " + slug));
  }
}
