package io.conduit.persistence.spec;

import io.conduit.core.model.Article;
import io.conduit.core.model.Follow;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.Subquery;
import org.springframework.data.jpa.domain.Specification;

/** The article list filters (RULE-033) and the feed's author condition (RULE-031). */
public final class ArticleSpecifications {

  private ArticleSpecifications() {}

  /** Articles with a tag of this name; no restriction when the name is null. */
  public static Specification<Article> taggedWith(String tag) {
    return (root, query, cb) -> {
      if (tag == null) {
        return null;
      }
      Join<Article, Tag> tags = root.join("tags");
      return cb.equal(tags.get("name"), tag);
    };
  }

  /** Articles written by the user with this username; no restriction when null. */
  public static Specification<Article> writtenBy(String username) {
    return (root, query, cb) -> {
      if (username == null) {
        return null;
      }
      Join<Article, User> author = root.join("author");
      return cb.equal(author.get("username"), username);
    };
  }

  /** Articles favorited by the user with this username; no restriction when null. */
  public static Specification<Article> favoritedBy(String username) {
    return (root, query, cb) -> {
      if (username == null) {
        return null;
      }
      Join<Article, User> users = root.join("favoritedBy");
      return cb.equal(users.get("username"), username);
    };
  }

  /** Articles whose author has a {@code followers} row following this user. */
  public static Specification<Article> byFollowersOf(Long userId) {
    return (root, query, cb) -> {
      Subquery<Long> followers = query.subquery(Long.class);
      var follow = followers.from(Follow.class);
      followers.select(follow.get("followerId")).where(cb.equal(follow.get("followingId"), userId));
      return root.get("author").get("id").in(followers);
    };
  }
}
