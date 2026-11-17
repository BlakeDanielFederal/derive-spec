package io.conduit;

import io.conduit.article.Article;
import io.conduit.article.ArticleRepository;
import io.conduit.comment.Comment;
import io.conduit.comment.CommentRepository;
import io.conduit.support.PostgresIntegrationTest;
import io.conduit.tag.Tag;
import io.conduit.tag.TagRepository;
import io.conduit.user.User;
import io.conduit.user.UserRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.sql.Timestamp;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-042: created_at / updated_at set automatically on users, articles, comments and tags. */
class TimestampsTest extends PostgresIntegrationTest {

    @Autowired
    UserRepository users;

    @Autowired
    ArticleRepository articles;

    @Autowired
    CommentRepository comments;

    @Autowired
    TagRepository tags;

    private Map<String, Object> stamps(String table, Long id) {
        return jdbc.queryForMap("SELECT created_at, updated_at FROM " + table + " WHERE id = ?", id);
    }

    private void assertCreated(String table, Long id) {
        Map<String, Object> row = stamps(table, id);
        assertThat(row.get("created_at")).as(table + ".created_at").isNotNull();
        assertThat(row.get("updated_at")).as(table + ".updated_at").isNotNull();
        assertThat(row.get("created_at")).as(table + ": both times equal on create").isEqualTo(row.get("updated_at"));
    }

    private void assertUpdated(String table, Long id, Map<String, Object> before) {
        Map<String, Object> after = stamps(table, id);
        assertThat(after.get("created_at")).isEqualTo(before.get("created_at"));
        assertThat((Timestamp) after.get("updated_at")).isAfter((Timestamp) before.get("updated_at"));
    }

    @Test
    void recordCreated() {
        User user = users.saveAndFlush(new User("u", "u@example.com", null));
        Article article = articles.saveAndFlush(new Article(user, "T", "D", "B"));
        Comment comment = comments.saveAndFlush(new Comment(article, user, "C"));
        Tag tag = tags.saveAndFlush(new Tag("t"));
        assertCreated("users", user.getId());
        assertCreated("articles", article.getId());
        assertCreated("comments", comment.getId());
        assertCreated("tags", tag.getId());
    }

    @Test
    void recordUpdated() throws InterruptedException {
        User user = users.saveAndFlush(new User("u", "u@example.com", null));
        Article article = articles.saveAndFlush(new Article(user, "T", "D", "B"));
        Comment comment = comments.saveAndFlush(new Comment(article, user, "C"));
        Tag tag = tags.saveAndFlush(new Tag("t"));
        Map<String, Object> u0 = stamps("users", user.getId());
        Map<String, Object> a0 = stamps("articles", article.getId());
        Map<String, Object> c0 = stamps("comments", comment.getId());
        Map<String, Object> t0 = stamps("tags", tag.getId());
        Thread.sleep(5);

        user.setBio("bio");
        users.saveAndFlush(user);
        article.setBody("B2");
        articles.saveAndFlush(article);
        comment.setBody("C2");
        comments.saveAndFlush(comment);
        tag.setName("t2");
        tags.saveAndFlush(tag);

        assertUpdated("users", user.getId(), u0);
        assertUpdated("articles", article.getId(), a0);
        assertUpdated("comments", comment.getId(), c0);
        assertUpdated("tags", tag.getId(), t0);
    }

    @Test
    void timestampColumnsAreNotNullOnTheFourMainTablesOnly() {
        List<Map<String, Object>> cols = jdbc.queryForList(
                "SELECT table_name, is_nullable FROM information_schema.columns "
                        + "WHERE table_schema = 'public' AND column_name IN ('created_at', 'updated_at')");
        assertThat(cols).extracting(c -> c.get("table_name")).containsOnly("users", "articles", "comments", "tags");
        assertThat(cols).hasSize(8).allSatisfy(c -> assertThat(c.get("is_nullable")).isEqualTo("NO"));
    }
}
