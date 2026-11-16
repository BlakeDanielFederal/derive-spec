package io.conduit.article;

import io.conduit.support.PostgresIntegrationTest;
import io.conduit.tag.Tag;
import io.conduit.tag.TagRepository;
import io.conduit.user.User;
import io.conduit.user.UserRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-039: tagging an article inserts an articles_tags row. */
class ArticleTagAssociationTest extends PostgresIntegrationTest {

    @Autowired
    ArticleRepository articles;

    @Autowired
    TagRepository tags;

    @Autowired
    UserRepository users;

    @Autowired
    TransactionTemplate tx;

    @Test
    void articleIsTagged() {
        User author = users.saveAndFlush(new User("author", "author@example.com", null));
        Long articleId = articles.saveAndFlush(new Article(author, "T", "D", "B")).getId();
        Long tagId = tags.saveAndFlush(new Tag("dragons")).getId();

        tx.executeWithoutResult(s -> articles.findById(articleId).orElseThrow()
                .addTag(tags.findById(tagId).orElseThrow()));

        List<Map<String, Object>> rows = jdbc.queryForList("SELECT article_id, tag_id FROM articles_tags");
        assertThat(rows).hasSize(1);
        assertThat(((Number) rows.get(0).get("article_id")).longValue()).isEqualTo(articleId);
        assertThat(((Number) rows.get(0).get("tag_id")).longValue()).isEqualTo(tagId);
        tx.executeWithoutResult(s -> assertThat(articles.findById(articleId).orElseThrow().getTags())
                .extracting(Tag::getName).containsExactly("dragons"));
    }
}
