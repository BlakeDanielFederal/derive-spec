package io.conduit.article;

import io.conduit.common.OwnedRecord;
import io.conduit.common.TimestampedEntity;
import io.conduit.tag.Tag;
import io.conduit.user.User;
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
import jakarta.validation.constraints.NotBlank;

import java.util.LinkedHashSet;
import java.util.Set;

/** Legacy {@code articles} table (db/schema.rb:14-24). */
@Entity
@Table(name = "articles")
public class Article extends TimestampedEntity implements OwnedRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NotBlank(message = "can't be blank")
    private String title;

    private String slug;

    @NotBlank(message = "can't be blank")
    private String description;

    @NotBlank(message = "can't be blank")
    @Column(columnDefinition = "text")
    private String body;

    /** Author (legacy belongs_to :user). */
    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "user_id")
    private User user;

    /** Legacy has_and_belongs_to_many :tags over articles_tags. */
    @ManyToMany(fetch = FetchType.LAZY)
    @JoinTable(name = "articles_tags",
            joinColumns = @JoinColumn(name = "article_id"),
            inverseJoinColumns = @JoinColumn(name = "tag_id"))
    private Set<Tag> tags = new LinkedHashSet<>();

    /** Users who favourited this article (legacy has_and_belongs_to_many :users over articles_users). */
    @ManyToMany(fetch = FetchType.LAZY)
    @JoinTable(name = "articles_users",
            joinColumns = @JoinColumn(name = "article_id"),
            inverseJoinColumns = @JoinColumn(name = "user_id"))
    private Set<User> favoritedBy = new LinkedHashSet<>();

    public Article() {
    }

    public Article(User user, String title, String description, String body) {
        this.user = user;
        this.title = title;
        this.description = description;
        this.body = body;
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }
    public String getSlug() { return slug; }
    public void setSlug(String slug) { this.slug = slug; }
    public String getDescription() { return description; }
    public void setDescription(String description) { this.description = description; }
    public String getBody() { return body; }
    public void setBody(String body) { this.body = body; }
    public User getUser() { return user; }
    public void setUser(User user) { this.user = user; }

    /** {@code user_id}; reading the id of a lazy author does not load it. */
    @Override
    public Long getUserId() { return user == null ? null : user.getId(); }
    public Set<Tag> getTags() { return tags; }
    public Set<User> getFavoritedBy() { return favoritedBy; }

    /** Records an article-tag link in articles_tags (legacy {@code tags << tag}). */
    public void addTag(Tag tag) {
        tags.add(tag);
    }

    /** Records a favourite in articles_users (legacy {@code users << user}). */
    public void addFavoritedBy(User user) {
        favoritedBy.add(user);
    }
}
