package io.conduit.user;

import io.conduit.article.Article;
import io.conduit.article.ArticleService;
import io.conduit.comment.Comment;
import io.conduit.comment.CommentService;
import io.conduit.support.PostgresIntegrationTest;
import io.conduit.support.SqlStates;
import io.conduit.tag.Tag;
import io.conduit.tag.TagRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.transaction.support.TransactionTemplate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/** RULE-033: destroying a user destroys their articles and comments (User has_many ..., dependent: :destroy). */
class UserDestroyTest extends PostgresIntegrationTest {

    @Autowired UserService users;
    @Autowired ArticleService articles;
    @Autowired CommentService comments;
    @Autowired TagRepository tags;
    @Autowired TransactionTemplate tx;

    @Test
    void destroyingAUserDestroysTheirArticlesAndComments() {
        User jake = users.create(new User("jake", "jake@x.io", "secret123"));
        User anne = users.create(new User("anne", "anne@x.io", "secret123"));
        Tag tag = tags.save(new Tag("dragons"));
        Article jakes = new Article(jake, "Jake's article", "d", "b");
        jakes.addTag(tag);
        jakes.addFavoritedBy(anne);
        articles.create(jakes);
        Article annes = articles.create(new Article(anne, "Anne's article", "d", "b"));
        comments.create(new Comment(annes, jake, "jake on anne"));
        comments.create(new Comment(annes, anne, "anne on anne"));
        jdbc.update("INSERT INTO followers (follower_id, following_id) VALUES (?, ?), (?, ?)",
                jake.getId(), anne.getId(), anne.getId(), jake.getId());

        users.destroy(jake.getId());

        assertThat(jdbc.queryForList("SELECT username FROM users", String.class)).containsExactly("anne");
        assertThat(jdbc.queryForList("SELECT title FROM articles", String.class)).containsExactly("Anne's article");
        assertThat(jdbc.queryForList("SELECT body FROM comments", String.class)).containsExactly("anne on anne");
        // destroyed through the lifecycle: the article's HABTM join rows went with it
        assertThat(count("articles_tags")).isZero();
        assertThat(count("articles_users")).isZero();
        assertThat(count("followers")).isZero();
        assertThat(count("tags")).isEqualTo(1);
    }

    @Test
    void anArticleWithCommentsBlocksTheDestroyAndNothingIsRemoved() {
        // Article has_many :comments has no dependent option: legacy raises InvalidForeignKey and rolls back
        User jake = users.create(new User("jake", "jake@x.io", "secret123"));
        Article article = articles.create(new Article(jake, "Jake's article", "d", "b"));
        comments.create(new Comment(article, jake, "own comment"));
        assertThatThrownBy(() -> users.destroy(jake.getId()))
                .satisfies(e -> assertThat(SqlStates.of(e)).isEqualTo(SqlStates.FOREIGN_KEY_VIOLATION));
        assertThat(count("users")).isEqualTo(1);
        assertThat(count("articles")).isEqualTo(1);
        assertThat(count("comments")).isEqualTo(1);
    }
}
