package io.conduit.core.service;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.CommentRepository;
import io.conduit.core.repository.FollowRepository;
import io.conduit.core.repository.UserRepository;
import jakarta.transaction.Transactional;

/**
 * Destroys a user together with their content (RULE-020): their comments, their articles (with the
 * articles' tag and favorite rows), and every follow record that involves them. It runs in one
 * transaction. No endpoint triggers it; how users are retired is an open question.
 */
public class UserRemovalService {

  private final UserRepository users;
  private final ArticleRepository articles;
  private final CommentRepository comments;
  private final FollowRepository follows;

  public UserRemovalService(
      UserRepository users,
      ArticleRepository articles,
      CommentRepository comments,
      FollowRepository follows) {
    this.users = users;
    this.articles = articles;
    this.comments = comments;
    this.follows = follows;
  }

  /** Removes the user and their content; an unknown id is a no-op. */
  @Transactional
  public void remove(Long userId) {
    users.findById(userId).ifPresent(this::remove);
  }

  private void remove(User user) {
    comments.deleteAllByAuthor(user);
    // Other users' comments on the destroyed articles go too: a comment cannot outlive its article.
    comments.deleteAllOnArticlesBy(user);
    for (Article favorited : articles.findAllFavoritedBy(user)) {
      favorited.getFavoritedBy().remove(user);
    }
    for (Article article : articles.findAllByAuthor(user)) {
      articles.delete(article);
    }
    follows.deleteAllInvolving(user.getId());
    users.delete(user);
  }
}
