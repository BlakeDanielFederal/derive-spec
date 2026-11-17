package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

/**
 * derive-tags RULE-046: {@code articles_tags} has no effective index or constraint on article or
 * tag (legacy's index is declared on two string literals), so duplicate pairs are accepted.
 */
class ArticleTagAssociationTest extends JpaTestBase {

  private long tag(String name) {
    return jdbc.queryForObject(
        "insert into tags (name, created_at, updated_at) values (?, now(), now()) returning id",
        Long.class,
        name);
  }

  @Test
  void duplicateArticleTagPair_isAccepted() {
    long article = insertArticle(insertUser("r046", "r046@example.com"), "r046 article");
    long tag = tag("r046tag");

    jdbc.update("insert into articles_tags (article_id, tag_id) values (?, ?)", article, tag);
    jdbc.update("insert into articles_tags (article_id, tag_id) values (?, ?)", article, tag);

    assertThat(
            jdbc.queryForObject(
                "select count(*) from articles_tags where article_id = ? and tag_id = ?",
                Integer.class,
                article,
                tag))
        .isEqualTo(2);
  }

  @Test
  void association_hasNoIndexOrConstraintOnArticleOrTag() {
    assertThat(indexes("articles_tags")).isEmpty();
    assertThat(foreignKeys("articles_tags")).isEmpty();
    assertThat(
            jdbc.queryForObject(
                "select count(*) from pg_constraint c join pg_class t on t.oid = c.conrelid"
                    + " where t.relname = 'articles_tags' and c.contype in ('p', 'u')",
                Integer.class))
        .isZero();
  }
}
