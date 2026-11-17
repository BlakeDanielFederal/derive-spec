package io.conduit.core.model;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

/**
 * A comment, mapped onto the legacy {@code comments} table: it requires an article and an author
 * (both NOT NULL foreign keys); the body column itself is nullable.
 */
@Entity
@Table(name = "comments")
public class Comment extends AuditedEntity implements Owned {

  @Id
  @GeneratedValue(strategy = GenerationType.IDENTITY)
  @Column(name = "id")
  private Long id;

  @Column(name = "body", columnDefinition = "text")
  private String body;

  @ManyToOne(fetch = FetchType.LAZY, optional = false)
  @JoinColumn(name = "article_id", nullable = false)
  private Article article;

  @ManyToOne(fetch = FetchType.LAZY, optional = false)
  @JoinColumn(name = "user_id", nullable = false)
  private User author;

  protected Comment() {}

  public Comment(Article article, User author, String body) {
    this.article = article;
    this.author = author;
    this.body = body;
  }

  public Long getId() {
    return id;
  }

  public String getBody() {
    return body;
  }

  public Article getArticle() {
    return article;
  }

  public User getAuthor() {
    return author;
  }

  @Override
  public Long ownerId() {
    return author == null ? null : author.getId();
  }
}
