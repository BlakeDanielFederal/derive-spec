package io.conduit;

import io.conduit.article.Article;
import io.conduit.comment.Comment;
import io.conduit.support.PostgresIntegrationTest;
import io.conduit.tag.Tag;
import io.conduit.user.User;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.metamodel.EntityType;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import static org.assertj.core.api.Assertions.assertThat;

/** Task 1.2: migrations apply to an empty database and the entity mappings load. */
class SchemaMigrationTest extends PostgresIntegrationTest {

    @Autowired
    EntityManagerFactory emf;

    private List<String> columns(String table) {
        return jdbc.queryForList("SELECT column_name FROM information_schema.columns "
                + "WHERE table_schema = 'public' AND table_name = ? ORDER BY ordinal_position", String.class, table);
    }

    @Test
    void migrationsCreateTheLegacyTablesAndColumns() {
        assertThat(columns("users")).containsExactly(
                "id", "username", "email", "password_digest", "image", "bio", "created_at", "updated_at");
        assertThat(columns("articles")).containsExactly(
                "id", "title", "slug", "description", "body", "user_id", "created_at", "updated_at");
        assertThat(columns("comments")).containsExactly(
                "id", "body", "article_id", "user_id", "created_at", "updated_at");
        assertThat(columns("tags")).containsExactly("id", "name", "created_at", "updated_at");
        assertThat(columns("followers")).containsExactly("id", "follower_id", "following_id");
        assertThat(columns("articles_tags")).containsExactly("article_id", "tag_id");
        assertThat(columns("articles_users")).containsExactly("article_id", "user_id");
    }

    @Test
    void entityMappingsLoad() {
        Map<Class<?>, String> entities = emf.getMetamodel().getEntities().stream()
                .collect(Collectors.toMap(EntityType::getJavaType, EntityType::getName));
        assertThat(entities).containsKeys(User.class, Article.class, Comment.class, Tag.class);
    }

    @Test
    void databaseIsPostgres16WithPinnedCollation() {
        String version = jdbc.queryForObject("SHOW server_version", String.class);
        assertThat(version).startsWith("16.");
        String encoding = jdbc.queryForObject("SHOW server_encoding", String.class);
        assertThat(encoding).isEqualTo("UTF8");
        // C collation: byte-wise, case-sensitive comparison like the legacy SQLite BINARY default.
        String collation = jdbc.queryForObject(
                "SELECT datcollate FROM pg_database WHERE datname = current_database()", String.class);
        assertThat(collation).isEqualTo("C.UTF-8");
    }
}
