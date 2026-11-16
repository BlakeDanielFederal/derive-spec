package io.conduit.comment;

import io.conduit.common.TimestampedEntity;
import io.conduit.article.Article;
import io.conduit.user.User;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.validation.constraints.NotBlank;

/** Legacy {@code comments} table (db/schema.rb:38-46). */
@Entity
@Table(name = "comments")
public class Comment extends TimestampedEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    /** Required on create only (validates :body, presence: true, on: :create). */
    @NotBlank(message = "can't be blank")
    @Column(columnDefinition = "text")
    private String body;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "article_id")
    private Article article;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "user_id")
    private User user;

    public Comment() {
    }

    public Comment(Article article, User user, String body) {
        this.article = article;
        this.user = user;
        this.body = body;
    }

    public Long getId() { return id; }
    public String getBody() { return body; }
    public void setBody(String body) { this.body = body; }
    public Article getArticle() { return article; }
    public void setArticle(Article article) { this.article = article; }
    public User getUser() { return user; }
    public void setUser(User user) { this.user = user; }
}
