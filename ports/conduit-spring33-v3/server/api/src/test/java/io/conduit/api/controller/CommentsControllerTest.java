package io.conduit.api.controller;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.ApiWebMvcTest;
import io.conduit.api.WebTestDomain;
import io.conduit.api.security.TokenService;
import io.conduit.core.model.Comment;
import io.conduit.core.model.Follow;
import io.conduit.core.model.User;
import io.conduit.core.service.NewUser;
import io.conduit.core.service.UserService;
import io.conduit.core.testing.InMemoryArticleRepository;
import io.conduit.core.testing.InMemoryCommentRepository;
import io.conduit.core.testing.InMemoryFollowRepository;
import io.conduit.core.testing.InMemoryTagRepository;
import io.conduit.core.testing.InMemoryUserRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/**
 * derive-article-comments over HTTP: {@code GET}, {@code POST /api/articles/:slug/comments} and
 * {@code DELETE /api/articles/:slug/comments/:id} (RULE-007, RULE-008, RULE-028, RULE-035,
 * RULE-036) and the comment JSON (RULE-045).
 */
@ApiWebMvcTest(controllers = {ArticlesController.class, CommentsController.class})
@Import(WebTestDomain.class)
class CommentsControllerTest {

  @Autowired MockMvc mvc;
  @Autowired InMemoryUserRepository userRows;
  @Autowired InMemoryArticleRepository articleRows;
  @Autowired InMemoryTagRepository tagRows;
  @Autowired InMemoryCommentRepository commentRows;
  @Autowired InMemoryFollowRepository follows;
  @Autowired UserService users;
  @Autowired TokenService tokens;

  private User author;
  private User reader;
  private String authorToken;
  private String readerToken;

  @BeforeEach
  void setUp() throws Exception {
    userRows.clear();
    articleRows.clear();
    tagRows.clear();
    commentRows.clear();
    follows.clear();
    author = users.register(new NewUser("cauthor", "cauthor@x.com", "pw"));
    reader = users.register(new NewUser("creader", "creader@x.com", "pw"));
    authorToken = "Bearer " + tokens.issue(author);
    readerToken = "Bearer " + tokens.issue(reader);
    for (String title : new String[] {"First", "Second"}) {
      send(
              post("/api/articles"),
              authorToken,
              "{\"article\":{\"title\":\""
                  + title
                  + "\",\"description\":\"d\",\"body\":\"b\","
                  + "\"tagList\":[]}}")
          .andExpect(status().isOk());
    }
  }

  private ResultActions send(MockHttpServletRequestBuilder request, String auth, String json)
      throws Exception {
    if (auth != null) {
      request.header("Authorization", auth);
    }
    if (json != null) {
      request.contentType(MediaType.APPLICATION_JSON).content(json);
    }
    return mvc.perform(request);
  }

  private ResultActions comment(String slug, String token, String json) throws Exception {
    return send(post("/api/articles/" + slug + "/comments"), token, json);
  }

  private Comment only() {
    assertThat(commentRows.all()).hasSize(1);
    return commentRows.all().get(0);
  }

  // RULE-007

  @Test
  void savedComment_is201_withALocationAndTheCommentJson() throws Exception {
    comment("first", readerToken, "{\"body\":\"hello\"}")
        .andExpect(status().isCreated())
        .andExpect(header().string("Location", "http://localhost/comments/" + only().getId()))
        .andExpect(jsonPath("$.body").value("hello"))
        .andExpect(jsonPath("$.article_id").value(only().getArticleId()))
        .andExpect(jsonPath("$.author.username").value("creader"))
        .andExpect(jsonPath("$.following").value(false));
  }

  @Test
  void blankOrMissingBody_is422WithTheFieldErrors() throws Exception {
    for (String json : new String[] {"{\"body\":\"\"}", "{\"body\":\"  \"}", "{}", null}) {
      comment("first", readerToken, json)
          .andExpect(status().isUnprocessableEntity())
          .andExpect(content().json("{\"body\":[\"can't be blank\"]}", true));
    }
    // Only a top-level body is read: a wrapped one is not a body.
    comment("first", readerToken, "{\"comment\":{\"body\":\"wrapped\"}}")
        .andExpect(status().isUnprocessableEntity());
    assertThat(commentRows.all()).isEmpty();
  }

  @Test
  void onlyTheBodyIsTakenFromTheRequest() throws Exception {
    comment(
            "first",
            readerToken,
            "{\"body\":\"b\",\"id\":777,\"article_id\":999,\"created_at\":\"2000-01-01T00:00:00Z\"}")
        .andExpect(status().isCreated());

    Comment saved = only();
    assertThat(saved.getId()).isNotEqualTo(777L);
    assertThat(saved.getArticleId()).isEqualTo(articleRows.findBySlug("first").get().getId());
  }

  // RULE-036

  @Test
  void authorIsTheCurrentUser_andAClientUserIdIsIgnored() throws Exception {
    comment("second", readerToken, "{\"body\":\"mine\",\"user_id\":" + author.getId() + "}")
        .andExpect(status().isCreated())
        .andExpect(jsonPath("$.author.username").value("creader"));

    assertThat(only().getAuthor()).isEqualTo(reader);
    assertThat(only().getArticle()).isEqualTo(articleRows.findBySlug("second").get());
  }

  // RULE-008

  @Test
  void unknownSlug_is404ForListCreateAndDelete_andNothingChanges() throws Exception {
    comment("first", readerToken, "{\"body\":\"keep\"}");
    long id = only().getId();

    send(get("/api/articles/nope/comments"), readerToken, null).andExpect(status().isNotFound());
    comment("nope", readerToken, "{\"body\":\"x\"}").andExpect(status().isNotFound());
    comment("nope", readerToken, "{\"body\":\"\"}").andExpect(status().isNotFound());
    send(delete("/api/articles/nope/comments/" + id), readerToken, null)
        .andExpect(status().isNotFound());
    assertThat(only().getBody()).isEqualTo("keep");
  }

  @Test
  void knownSlug_proceeds() throws Exception {
    send(get("/api/articles/first/comments"), readerToken, null)
        .andExpect(status().isOk())
        .andExpect(content().json("{\"comments\":[]}", true));
  }

  @Test
  void everyCommentRouteNeedsAToken() throws Exception {
    send(get("/api/articles/first/comments"), null, null).andExpect(status().isUnauthorized());
    comment("first", null, "{\"body\":\"x\"}").andExpect(status().isUnauthorized());
    send(delete("/api/articles/first/comments/1"), null, null).andExpect(status().isUnauthorized());
  }

  // RULE-028

  @Test
  void authorDeletesOwnComment_204WithNoBody_andTheRowIsGone() throws Exception {
    comment("first", readerToken, "{\"body\":\"bye\"}");

    send(delete("/api/articles/first/comments/" + only().getId()), readerToken, null)
        .andExpect(status().isNoContent())
        .andExpect(content().string(""));
    assertThat(commentRows.all()).isEmpty();
  }

  @Test
  void ownCommentDeletedThroughAnotherArticlesUrl_isGone() throws Exception {
    comment("first", readerToken, "{\"body\":\"bye\"}");

    send(delete("/api/articles/second/comments/" + only().getId()), readerToken, null)
        .andExpect(status().isNoContent());
    assertThat(commentRows.all()).isEmpty();
  }

  @Test
  void anotherUsersComment_orAnUnknownOrMalformedId_is404AndStays() throws Exception {
    comment("first", readerToken, "{\"body\":\"mine\"}");
    long id = only().getId();

    send(delete("/api/articles/first/comments/" + id), authorToken, null)
        .andExpect(status().isNotFound());
    send(delete("/api/articles/first/comments/9999"), readerToken, null)
        .andExpect(status().isNotFound());
    send(delete("/api/articles/first/comments/abc"), readerToken, null)
        .andExpect(status().isNotFound());
    assertThat(only().getId()).isEqualTo(id);
  }

  // RULE-035

  @Test
  void list_holdsAllComments_whateverTheArticle() throws Exception {
    comment("first", readerToken, "{\"body\":\"on first\"}");
    comment("second", authorToken, "{\"body\":\"on second\"}");

    send(get("/api/articles/second/comments"), readerToken, null)
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.comments.length()").value(2))
        .andExpect(jsonPath("$.comments[0].body").value("on first"))
        .andExpect(jsonPath("$.comments[1].body").value("on second"));
  }

  @Test
  void listedComments_areRenderedWithoutTheViewer() throws Exception {
    // The author follows the reader, so with the reader as viewer the flag would be true; the list
    // renders without a viewer, as legacy does, so it is false. The author is still rendered.
    comment("first", authorToken, "{\"body\":\"x\"}");
    follows.save(new Follow(author.getId(), reader.getId()));

    send(get("/api/articles/first/comments"), readerToken, null)
        .andExpect(jsonPath("$.comments[0].following").value(false))
        .andExpect(jsonPath("$.comments[0].author.username").value("cauthor"))
        .andExpect(jsonPath("$.comments[0].id").doesNotExist())
        .andExpect(jsonPath("$.comments[0].user_id").doesNotExist());
  }

  // RULE-045

  @Test
  void commentJson_omitsIdAndUserId_andHasAuthorAndFollowing() throws Exception {
    comment("first", readerToken, "{\"body\":\"x\"}")
        .andExpect(jsonPath("$.id").doesNotExist())
        .andExpect(jsonPath("$.user_id").doesNotExist())
        .andExpect(jsonPath("$.author.username").value("creader"))
        .andExpect(jsonPath("$.author.email").value("creader@x.com"))
        .andExpect(jsonPath("$.author.id").doesNotExist())
        .andExpect(jsonPath("$.following").value(false));
  }

  @Test
  void followingIsTrue_whenTheAuthorFollowsTheCurrentUser() throws Exception {
    // On create the current user is the author: the flag is true only for a self-follow record.
    follows.save(new Follow(reader.getId(), reader.getId()));

    comment("first", readerToken, "{\"body\":\"x\"}")
        .andExpect(jsonPath("$.following").value(true));
  }
}
