package io.conduit.core.service;

import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.CommentRepository;
import io.conduit.core.repository.UserRepository;
import jakarta.transaction.Transactional;

/**
 * Hard deletion of an account (RULE-020, RULE-039): the user's own comments and articles go with
 * the user. Nothing else is cleaned up: other users' comments on the user's articles still block
 * the deletion through the database foreign keys, and follower rows are left as they are.
 */
public class AccountDeletionService {

  private final UserRepository users;
  private final ArticleRepository articles;
  private final CommentRepository comments;

  public AccountDeletionService(
      UserRepository users, ArticleRepository articles, CommentRepository comments) {
    this.users = users;
    this.articles = articles;
    this.comments = comments;
  }

  /** Deletes the user with their comments and articles; a missing user is a no-op. */
  @Transactional
  public void delete(Long userId) {
    users
        .findById(userId)
        .ifPresent(
            user -> {
              comments.deleteAllByAuthorId(user.getId());
              articles.deleteAllByAuthorId(user.getId());
              users.delete(user);
            });
  }
}
