package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.FollowRepository;
import io.conduit.core.repository.TagRepository;
import io.conduit.core.repository.UserRepository;
import io.conduit.core.service.ArticleDetails;
import io.conduit.core.service.ArticleDraft;
import io.conduit.core.service.ArticleQuery;
import io.conduit.core.service.ArticleService;
import io.conduit.core.service.ProfileService;
import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.List;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.TestPropertySource;

/**
 * Article reads and writes against PostgreSQL: the list (RULE-033), the feed (RULE-031), storage
 * permissiveness (RULE-011), owner delete (RULE-027) and the batched details (no N+1).
 */
@TestPropertySource(properties = "spring.jpa.properties.hibernate.generate_statistics=true")
class ArticleQueriesTest extends JpaTestBase {

  @Autowired ArticleRepository articles;
  @Autowired TagRepository tags;
  @Autowired UserRepository users;
  @Autowired FollowRepository follows;

  private ArticleService service;
  private long jo;
  private long ann;

  @BeforeEach
  void setUp() {
    service = new ArticleService(articles, tags);
    jo = insertUser("q_jo", "q_jo@example.com");
    ann = insertUser("q_ann", "q_ann@example.com");
  }

  private long article(long userId, String title, int minute) {
    return jdbc.queryForObject(
        "insert into articles (title, slug, description, body, user_id, created_at, updated_at)"
            + " values (?, ?, 'd', 'b', ?, ?, ?) returning id",
        Long.class,
        title,
        title.toLowerCase(java.util.Locale.ROOT).replace(' ', '-'),
        userId,
        Timestamp.valueOf(LocalDateTime.of(2030, 1, 1, 0, minute)),
        Timestamp.valueOf(LocalDateTime.of(2030, 1, 1, 0, minute)));
  }

  private long tag(String name) {
    return jdbc.queryForObject(
        "insert into tags (name, created_at, updated_at) values (?, now(), now()) returning id",
        Long.class,
        name);
  }

  private void tagArticle(long articleId, long tagId) {
    jdbc.update("insert into articles_tags (article_id, tag_id) values (?, ?)", articleId, tagId);
  }

  private void favorite(long articleId, long userId) {
    jdbc.update(
        "insert into articles_users (article_id, user_id) values (?, ?)", articleId, userId);
  }

  private List<String> titles(ArticleQuery query) {
    return articles.findAll(query).stream()
        .map(Article::getTitle)
        .filter(t -> t.startsWith("q "))
        .toList();
  }

  // RULE-033

  @Test
  void defaultOrdering_isNewestFirst() {
    article(jo, "q first", 1);
    article(ann, "q third", 3);
    article(jo, "q second", 2);

    assertThat(titles(ArticleQuery.all())).containsExactly("q third", "q second", "q first");
  }

  @Test
  void filterByTagAuthorOrFavorited_returnsOnlyMatches() {
    long first = article(jo, "q first", 1);
    long second = article(ann, "q second", 2);
    tagArticle(first, tag("q-tag"));
    favorite(second, jo);

    assertThat(titles(new ArticleQuery("q-tag", null, null, null, null)))
        .containsExactly("q first");
    assertThat(titles(new ArticleQuery(null, "q_ann", null, null, null)))
        .containsExactly("q second");
    assertThat(titles(new ArticleQuery(null, null, "q_jo", null, null)))
        .containsExactly("q second");
    assertThat(titles(new ArticleQuery("q-tag", "q_ann", null, null, null))).isEmpty();
  }

  @Test
  void bothOffsetAndLimit_pageTheList() {
    article(jo, "q first", 1);
    article(jo, "q second", 2);
    article(jo, "q third", 3);

    assertThat(
            articles.findAll(new ArticleQuery(null, "q_jo", null, 1, 1)).stream()
                .map(Article::getTitle))
        .containsExactly("q second");
  }

  @Test
  void onlyOffsetOrOnlyLimit_isIgnored() {
    article(jo, "q first", 1);
    article(jo, "q second", 2);

    assertThat(articles.findAll(new ArticleQuery(null, "q_jo", null, 1, null))).hasSize(2);
    assertThat(articles.findAll(new ArticleQuery(null, "q_jo", null, null, 1))).hasSize(2);
  }

  // RULE-031

  @Test
  void feed_holdsArticlesOfTheReadersFollowers() {
    article(jo, "q by jo", 1);
    article(ann, "q by ann", 2);
    new ProfileService(users, follows).follow(users.findById(jo).orElseThrow(), "q_ann");
    em.flush();

    assertThat(articles.findByAuthorsFollowing(ann))
        .extracting(Article::getTitle)
        .containsExactly("q by jo");
    assertThat(articles.findByAuthorsFollowing(jo)).isEmpty();
  }

  // RULE-011

  @Test
  void missingTitleOrSlug_isAcceptedByTheStore() {
    jdbc.update(
        "insert into articles (title, slug, description, body, user_id, created_at, updated_at)"
            + " values (null, null, null, null, ?, now(), now())",
        jo);

    assertThat(
            jdbc.queryForObject(
                "select count(*) from articles where user_id = ? and title is null and slug is null",
                Integer.class,
                jo))
        .isEqualTo(1);
  }

  @Test
  void duplicateSlug_isAcceptedByTheStore_andLookupUsesTheFirst() {
    long first = article(jo, "q same", 1);
    article(ann, "q same", 2);

    assertThat(
            jdbc.queryForObject(
                "select count(*) from articles where slug = 'q-same'", Integer.class))
        .isEqualTo(2);
    assertThat(articles.findBySlug("q-same")).get().extracting(Article::getId).isEqualTo(first);
  }

  // RULE-027

  @Test
  void ownerDelete_removesTheArticleAndItsTagAndFavoriteRows() {
    User author = users.findById(jo).orElseThrow();
    Article article =
        service.create(author, new ArticleDraft("Q Delete", "d", "b", List.of("q-del")));
    em.flush();
    favorite(article.getId(), ann);
    em.clear();

    service.delete(author, "q-delete");
    em.flush();

    assertThat(count("articles where id = ?", article.getId())).isZero();
    assertThat(count("articles_tags where article_id = ?", article.getId())).isZero();
    assertThat(count("articles_users where article_id = ?", article.getId())).isZero();
    assertThat(count("tags where name = ?", "q-del")).isEqualTo(1);
  }

  @Test
  void anArticleWithComments_cannotBeDeleted() {
    long id = article(jo, "q commented", 1);
    jdbc.update(
        "insert into comments (body, article_id, user_id, created_at, updated_at)"
            + " values ('c', ?, ?, now(), now())",
        id,
        ann);

    assertThatThrownBy(
            () -> {
              service.delete(users.findById(jo).orElseThrow(), "q-commented");
              em.flush();
            })
        .isInstanceOf(RuntimeException.class);
  }

  // Details: stored tag order, counts, and a bounded number of queries per page

  @Test
  void detailsOfAPage_takeAFixedNumberOfQueries() {
    long older = tag("q-older");
    for (int i = 1; i <= 5; i++) {
      long id = article(i % 2 == 0 ? jo : ann, "q page " + i, i);
      tagArticle(id, tag("q-new-" + i));
      tagArticle(id, older);
      favorite(id, jo);
    }
    em.clear();
    Statistics stats =
        em.getEntityManager()
            .getEntityManagerFactory()
            .unwrap(SessionFactory.class)
            .getStatistics();
    stats.clear();

    List<Article> page = articles.findAll(new ArticleQuery(null, null, null, 0, 5));
    List<ArticleDetails> details = service.describe(page, users.findById(jo).orElseThrow());
    details.forEach(d -> d.article().getAuthor().getUsername());

    assertThat(details).hasSize(5);
    assertThat(details.get(0).tagList()).containsExactly("q-new-5", "q-older");
    assertThat(details).allSatisfy(d -> assertThat(d.favoritesCount()).isEqualTo(1));
    assertThat(details).allSatisfy(d -> assertThat(d.favorited()).isTrue());
    // page (+ count) + tags + favorite counts + favorited + the viewer: independent of page size
    assertThat(stats.getPrepareStatementCount()).isLessThanOrEqualTo(6);
  }

  private int count(String fromWhere, Object arg) {
    return jdbc.queryForObject("select count(*) from " + fromWhere, Integer.class, arg);
  }
}
