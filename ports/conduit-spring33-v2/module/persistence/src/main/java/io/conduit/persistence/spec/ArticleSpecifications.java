package io.conduit.persistence.spec;

import io.conduit.core.model.Article;
import io.conduit.core.model.Follow;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleFilter;
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.Root;
import jakarta.persistence.criteria.Subquery;
import java.util.ArrayList;
import java.util.List;
import org.springframework.data.jpa.domain.Specification;

/**
 * The article list filters (RULE-058) and the feed (RULE-044) as JPA Specifications. Tag and
 * favorited are membership subqueries, so an article is listed once however many of its links
 * match; every match is exact (case-sensitive equality).
 */
public final class ArticleSpecifications {

  private ArticleSpecifications() {}

  /** The given filters combined with AND; no filter matches every article. */
  public static Specification<Article> matching(ArticleFilter filter) {
    List<Specification<Article>> specs = new ArrayList<>();
    if (filter.tag() != null) {
      specs.add(taggedWith(filter.tag()));
    }
    if (filter.author() != null) {
      specs.add(writtenBy(filter.author()));
    }
    if (filter.favorited() != null) {
      specs.add(favoritedBy(filter.favorited()));
    }
    return Specification.allOf(specs);
  }

  /** Articles with a tag of exactly this name. */
  public static Specification<Article> taggedWith(String name) {
    return (root, query, cb) -> {
      Subquery<Long> tagged = query.subquery(Long.class);
      Root<Article> article = tagged.from(Article.class);
      Join<Article, Tag> tag = article.join("tags");
      tagged.select(article.get("id")).where(cb.equal(tag.get("name"), name));
      return root.get("id").in(tagged);
    };
  }

  /** Articles whose author has exactly this username. */
  public static Specification<Article> writtenBy(String username) {
    return (root, query, cb) -> cb.equal(root.get("author").get("username"), username);
  }

  /** Articles favorited by the user with exactly this username. */
  public static Specification<Article> favoritedBy(String username) {
    return (root, query, cb) -> {
      Subquery<Long> favorited = query.subquery(Long.class);
      Root<Article> article = favorited.from(Article.class);
      Join<Article, User> user = article.join("favoritedBy");
      favorited.select(article.get("id")).where(cb.equal(user.get("username"), username));
      return root.get("id").in(favorited);
    };
  }

  /**
   * The feed of a user, in the legacy direction: articles whose author follows that user (a
   * followers row with {@code follower_id} = author and {@code following_id} = user).
   */
  public static Specification<Article> authorFollows(Long userId) {
    return (root, query, cb) -> {
      Subquery<Long> followers = query.subquery(Long.class);
      Root<Follow> follow = followers.from(Follow.class);
      followers.select(follow.get("followerId")).where(cb.equal(follow.get("followingId"), userId));
      return root.get("author").get("id").in(followers);
    };
  }
}
