package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

/** Flyway owns the schema: V1 is applied and holds every legacy table. */
class MigrationTest extends JpaTestBase {

  @Test
  void v1IsAppliedWithTheLegacyTables() {
    assertThat(
            jdbc.queryForObject(
                "select success from flyway_schema_history where version = '1'", Boolean.class))
        .isTrue();
    assertThat(
            jdbc.queryForList(
                "select table_name from information_schema.tables where table_schema ="
                    + " current_schema() and table_name <> 'flyway_schema_history'"
                    + " order by table_name",
                String.class))
        .containsExactly(
            "articles",
            "articles_tags",
            "articles_users",
            "comments",
            "followers",
            "tags",
            "users");
    assertThat(indexes("articles"))
        .containsKeys("index_articles_on_slug", "index_articles_on_user_id")
        .allSatisfy((name, def) -> assertThat(def).doesNotContain("UNIQUE INDEX index_articles"));
    assertThat(indexes("comments"))
        .containsKeys("index_comments_on_article_id", "index_comments_on_user_id");
    assertThat(columns("articles"))
        .containsExactly(
            "id", "title", "slug", "description", "body", "user_id", "created_at", "updated_at");
    assertThat(columns("tags")).containsExactly("id", "name", "created_at", "updated_at");
    assertThat(columns("articles_tags")).containsExactly("article_id", "tag_id");
  }
}
