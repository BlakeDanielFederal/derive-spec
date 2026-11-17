package io.conduit.core.model;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinTable;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/**
 * An article, mapped onto the legacy {@code articles} table. Its author is required ({@code
 * user_id} NOT NULL, foreign key to users). Tags live in {@code articles_tags} and favorites in
 * {@code articles_users}; both join tables have no timestamps.
 */
@Entity
@Table(name = "articles")
public class Article extends AuditedEntity implements Owned {

  @Id
  @GeneratedValue(strategy = GenerationType.IDENTITY)
  @Column(name = "id")
  private Long id;

  @Column(name = "title")
  private String title;

  @Column(name = "slug")
  private String slug;

  @Column(name = "description")
  private String description;

  @Column(name = "body", columnDefinition = "text")
  private String body;

  @ManyToOne(fetch = FetchType.LAZY, optional = false)
  @JoinColumn(name = "user_id", nullable = false)
  private User author;

  /** Tag links in insertion order (articles_tags has no key, so this is a bag). */
  @ManyToMany
  @JoinTable(
      name = "articles_tags",
      joinColumns = @JoinColumn(name = "article_id"),
      inverseJoinColumns = @JoinColumn(name = "tag_id"))
  private List<Tag> tags = new ArrayList<>();

  /** Users who favorited this article (articles_users). */
  @ManyToMany
  @JoinTable(
      name = "articles_users",
      joinColumns = @JoinColumn(name = "article_id"),
      inverseJoinColumns = @JoinColumn(name = "user_id"))
  private Set<User> favoritedBy = new LinkedHashSet<>();

  protected Article() {}

  public Article(User author, String title, String slug, String description, String body) {
    this.author = author;
    this.title = title;
    this.slug = slug;
    this.description = description;
    this.body = body;
  }

  public Long getId() {
    return id;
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

  /** The author's id; reading it does not load the author. */
  @Override
  public Long ownerId() {
    return author == null ? null : author.getId();
  }

  public List<Tag> getTags() {
    return tags;
  }

  public Set<User> getFavoritedBy() {
    return favoritedBy;
  }

  public void setTitle(String title) {
    this.title = title;
  }

  public void setSlug(String slug) {
    this.slug = slug;
  }

  public void setDescription(String description) {
    this.description = description;
  }

  public void setBody(String body) {
    this.body = body;
  }
}
