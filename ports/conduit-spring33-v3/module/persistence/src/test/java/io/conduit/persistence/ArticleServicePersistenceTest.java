package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.TagRepository;
import io.conduit.core.repository.UserRepository;
import io.conduit.core.service.ArticleDraft;
import io.conduit.core.service.ArticleService;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

/** RULE-015, RULE-017 and RULE-002 through the real adapters: the stored rows. */
class ArticleServicePersistenceTest extends JpaTestBase {

  @Autowired ArticleRepository articles;
  @Autowired TagRepository tags;
  @Autowired UserRepository users;

  @Test
  void validArticle_storedWithOwnerSlugAndTagRows() {
    User author = users.save(new User("r015", "r015@example.com", "digest"));
    ArticleService service = new ArticleService(articles, tags);

    Article first =
        service.create(author, new ArticleDraft("R015 First!", "d", "b", List.of("shared")));
    Article second =
        service.create(
            author, new ArticleDraft("R015 Second", "d", "b", List.of("shared", "fresh")));
    em.flush();

    Map<String, Object> row =
        jdbc.queryForMap("select user_id, slug from articles where id = ?", first.getId());
    assertThat(row).containsEntry("user_id", author.getId()).containsEntry("slug", "r015-first");
    assertThat(
            jdbc.queryForList(
                "select name from tags where name in ('shared', 'fresh') order by id",
                String.class))
        .containsExactly("shared", "fresh");
    assertThat(
            jdbc.queryForList(
                "select t.name from articles_tags at join tags t on t.id = at.tag_id"
                    + " where at.article_id = ? order by t.id",
                String.class,
                second.getId()))
        .containsExactly("shared", "fresh");
    assertThat(articles.findBySlug("r015-second")).containsSame(second);
  }
}
