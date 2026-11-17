package io.conduit.core.model;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinTable;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.PrePersist;
import jakarta.persistence.PreUpdate;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

/**
 * An article (table {@code articles}), always owned by a user (RULE-013, RULE-015). Its slug is
 * derived from the title whenever it is saved (RULE-002). Tags live in {@code articles_tags} (a
 * list, so a name given twice is attached twice as in legacy) and favorites in {@code
 * articles_users}; neither join table has keys or uniqueness (RULE-023), and {@code articles_tags}
 * has no index at all (RULE-046): duplicate article/tag pairs are not prevented.
 */
@Entity
@Table(name = "articles")
public class Article extends BaseEntity {

  @Column(name = "title")
  private String title;

  @Column(name = "slug")
  private String slug;

  @Column(name = "description")
  private String description;

  @Column(name = "body")
  private String body;

  @ManyToOne(fetch = FetchType.LAZY, optional = false)
  @JoinColumn(name = "user_id", nullable = false)
  private User author;

  @ManyToMany
  @JoinTable(
      name = "articles_tags",
      joinColumns = @JoinColumn(name = "article_id"),
      inverseJoinColumns = @JoinColumn(name = "tag_id"))
  private List<Tag> tags = new ArrayList<>();

  @ManyToMany
  @JoinTable(
      name = "articles_users",
      joinColumns = @JoinColumn(name = "article_id"),
      inverseJoinColumns = @JoinColumn(name = "user_id"))
  private Set<User> favoritedBy = new HashSet<>();

  protected Article() {}

  public Article(User author, String title, String description, String body) {
    this.author = Objects.requireNonNull(author, "an article must have an author");
    this.title = title;
    this.description = description;
    this.body = body;
    generateSlug();
  }

  /** Applies the given fields; a null argument leaves that field unchanged. */
  public void applyChanges(String title, String description, String body) {
    if (title != null) {
      this.title = title;
    }
    if (description != null) {
      this.description = description;
    }
    if (body != null) {
      this.body = body;
    }
    generateSlug();
  }

  public void addTag(Tag tag) {
    tags.add(Objects.requireNonNull(tag));
  }

  /**
   * The ownership check (RULE-030): true only when this article's recorded user id equals the given
   * user's id.
   */
  public boolean isOwnedBy(User user) {
    return user != null && user.getId() != null && user.getId().equals(author.getId());
  }

  /** Records that the user favorited this article, unless they already have. */
  public void favorite(User user) {
    favoritedBy.add(Objects.requireNonNull(user));
  }

  /** Removes the user's favorite records; nothing happens if there are none. */
  public void unfavorite(User user) {
    favoritedBy.remove(user);
  }

  @PrePersist
  @PreUpdate
  private void generateSlug() {
    this.slug = Slug.of(title);
  }

  public String getTitle() {
    return title;
  }

  public String getSlug() {
    return slug;
  }

  public String getDescription() {
    return description;
  }

  public String getBody() {
    return body;
  }

  public User getAuthor() {
    return author;
  }

  public List<Tag> getTags() {
    return tags;
  }

  /** Users who favorited this article ({@code articles_users}). */
  public Set<User> getFavoritedBy() {
    return favoritedBy;
  }

  @Override
  public String toString() {
    return "Article[id=" + getId() + ", slug=" + slug + "]";
  }
}
