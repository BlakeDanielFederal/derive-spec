package io.conduit.api.controller;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.willThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.security.TokenService;
import io.conduit.api.support.ApiSliceTest;
import io.conduit.api.support.SliceMocks;
import io.conduit.api.support.TestUsers;
import io.conduit.core.error.NotFoundException;
import io.conduit.core.error.ValidationException;
import io.conduit.core.model.Article;
import io.conduit.core.model.Comment;
import io.conduit.core.model.User;
import io.conduit.core.service.CommentDetails;
import java.lang.reflect.Field;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/**
 * Comments over MockMvc: RULE-024 create (201, Location, top-level body), RULE-015 422, RULE-046
 * list shape, RULE-023 delete, RULE-003 JSON, RULE-051 routes (no update, no single show).
 */
@ApiSliceTest
class CommentsControllerTest extends SliceMocks {

  @Autowired MockMvc mvc;
  @Autowired TokenService tokens;

  User bob;
  String token;
  CommentDetails details;

  static <T> T withId(T entity, long id) throws ReflectiveOperationException {
    Field field = entity.getClass().getDeclaredField("id");
    field.setAccessible(true);
    field.set(entity, id);
    return entity;
  }

  @BeforeEach
  void setUp() throws Exception {
    bob = TestUsers.user(8, "bob", "bob@example.com");
    given(userServiceMock.findById(8L)).willReturn(Optional.of(bob));
    token = tokens.issue(8L);
    Article article =
        withId(new Article(TestUsers.user(7, "al", "al@example.com"), "T", "t", "d", "b"), 3);
    details = new CommentDetails(withId(new Comment(article, bob, "nice"), 12), bob, true);
  }

  MockHttpServletRequestBuilder authed(MockHttpServletRequestBuilder request) {
    return request
        .header("Authorization", "Token " + token)
        .contentType(MediaType.APPLICATION_JSON);
  }

  // RULE-024 Successful creation / RULE-003 JSON: 201, Location, no id or user_id
  @Test
  void createAnswers201WithLocationAndTheComment() throws Exception {
    given(commentServiceMock.create("t", bob, "nice")).willReturn(details);
    mvc.perform(authed(post("/api/articles/t/comments")).content("{\"body\":\"nice\"}"))
        .andExpect(status().isCreated())
        .andExpect(header().string("Location", "http://localhost/comments/12"))
        .andExpect(jsonPath("$.body").value("nice"))
        .andExpect(jsonPath("$.article_id").value(3))
        .andExpect(jsonPath("$.author.username").value("bob"))
        .andExpect(jsonPath("$.author.email").value("bob@example.com"))
        .andExpect(jsonPath("$.following").value(true))
        .andExpect(jsonPath("$.id").doesNotExist())
        .andExpect(jsonPath("$.user_id").doesNotExist())
        .andExpect(jsonPath("$.comment").doesNotExist());
  }

  // RULE-024: only the top-level body is read (a wrapped or extra field changes nothing)
  @Test
  void onlyTheTopLevelBodyIsAccepted() throws Exception {
    given(commentServiceMock.create(eq("t"), eq(bob), isNull()))
        .willThrow(new ValidationException(Map.of("body", List.of("can't be blank"))));
    mvc.perform(
            authed(post("/api/articles/t/comments"))
                .content("{\"comment\":{\"body\":\"wrapped\"},\"user_id\":1,\"article_id\":9}"))
        .andExpect(status().isUnprocessableEntity())
        .andExpect(jsonPath("$.body[0]").value("can't be blank"));
    mvc.perform(authed(post("/api/articles/t/comments")).content("{}"))
        .andExpect(status().isUnprocessableEntity());
  }

  // RULE-024 Unknown article: 404
  @Test
  void unknownArticleIs404() throws Exception {
    given(commentServiceMock.create(eq("nope"), any(), any()))
        .willThrow(new NotFoundException("article"));
    given(commentServiceMock.list("nope")).willThrow(new NotFoundException("article"));
    mvc.perform(authed(post("/api/articles/nope/comments")).content("{\"body\":\"x\"}"))
        .andExpect(status().isNotFound());
    mvc.perform(authed(get("/api/articles/nope/comments"))).andExpect(status().isNotFound());
  }

  // RULE-046 Listing comments: {"comments": [...]}
  @Test
  void listAnswersComments() throws Exception {
    given(commentServiceMock.list("t")).willReturn(List.of(details, details));
    mvc.perform(authed(get("/api/articles/t/comments")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.comments.length()").value(2))
        .andExpect(jsonPath("$.comments[0].body").value("nice"))
        .andExpect(jsonPath("$.comments[0].id").doesNotExist());
  }

  // RULE-023 Deleting own comment: 204
  @Test
  void deleteAnswers204() throws Exception {
    mvc.perform(authed(delete("/api/articles/t/comments/12"))).andExpect(status().isNoContent());
    verify(commentServiceMock).delete("t", bob, 12L);
  }

  // RULE-023 Deleting another user's comment, or an id that is no number: 404
  @Test
  void deletingAnotherUsersCommentIs404() throws Exception {
    willThrow(new NotFoundException("comment")).given(commentServiceMock).delete("t", bob, 13L);
    mvc.perform(authed(delete("/api/articles/t/comments/13"))).andExpect(status().isNotFound());
    mvc.perform(authed(delete("/api/articles/t/comments/abc"))).andExpect(status().isNotFound());
  }

  // RULE-051 Comment update or single show: not provided (404); every route needs a token
  @Test
  void noUpdateNoShowAndTokensRequired() throws Exception {
    mvc.perform(authed(put("/api/articles/t/comments/12")).content("{\"body\":\"x\"}"))
        .andExpect(status().isNotFound());
    mvc.perform(authed(get("/api/articles/t/comments/12"))).andExpect(status().isNotFound());
    mvc.perform(get("/api/articles/t/comments")).andExpect(status().isUnauthorized());
    mvc.perform(post("/api/articles/t/comments")).andExpect(status().isUnauthorized());
    mvc.perform(delete("/api/articles/t/comments/12")).andExpect(status().isUnauthorized());
    verify(commentServiceMock, never()).delete(any(), any(), any());
  }

  // RULE-052 root-level /comments: no article slug, so no article (404); token first
  @Test
  void rootLevelCommentsFindNoArticle() throws Exception {
    mvc.perform(authed(get("/comments"))).andExpect(status().isNotFound());
    mvc.perform(authed(post("/comments")).content("{\"body\":\"x\"}"))
        .andExpect(status().isNotFound());
    mvc.perform(authed(delete("/comments/1"))).andExpect(status().isNotFound());
    mvc.perform(get("/comments")).andExpect(status().isUnauthorized());
    mvc.perform(delete("/comments/1")).andExpect(status().isUnauthorized());
    mvc.perform(get("/comments/1")).andExpect(status().isNotFound());
  }
}
