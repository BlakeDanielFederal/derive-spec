package io.conduit.core.model;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.util.Objects;

/**
 * A comment on an article (table {@code comments}). It references an existing article and user
 * (RULE-013); its timestamps are set by auditing; it has no state and no soft delete (RULE-025).
 */
@Entity
@Table(name = "comments")
public class Comment extends BaseEntity {

  @Column(name = "body")
  private String body;

  @ManyToOne(fetch = FetchType.LAZY, optional = false)
  @JoinColumn(name = "article_id", nullable = false)
  private Article article;

  @ManyToOne(fetch = FetchType.LAZY, optional = false)
  @JoinColumn(name = "user_id", nullable = false)
  private User author;

  /** The {@code article_id} column, read without loading the article (rendered as legacy does). */
  @Column(name = "article_id", insertable = false, updatable = false)
  private Long articleId;

  protected Comment() {}

  public Comment(Article article, User author, String body) {
    this.article = Objects.requireNonNull(article, "a comment must belong to an article");
    this.author = Objects.requireNonNull(author, "a comment must have an author");
    this.articleId = article.getId();
    this.body = body;
  }

  public void changeBody(String body) {
    this.body = body;
  }

  public String getBody() {
    return body;
  }

  public Article getArticle() {
    return article;
  }

  public Long getArticleId() {
    return articleId;
  }

  public User getAuthor() {
    return author;
  }
}
