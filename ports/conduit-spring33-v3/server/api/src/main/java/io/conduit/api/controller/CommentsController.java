package io.conduit.api.controller;

import io.conduit.api.request.CreateCommentRequest;
import io.conduit.api.response.CommentView;
import io.conduit.api.response.MultipleCommentsResponse;
import io.conduit.core.model.User;
import io.conduit.core.service.CommentDetails;
import io.conduit.core.service.CommentService;
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

/**
 * Comments of an article, all needing a token: the list (RULE-035), create (RULE-007, RULE-036) and
 * delete (RULE-028); an unknown article slug is 404 for each (RULE-008). Created comments are
 * located at the top-level {@code /comments/:id}, as legacy's Location header names them.
 *
 * <p>Legacy also routes the top-level {@code /comments} (RULE-040): those routes need a token and,
 * carrying no article slug, never find the article, so they answer 404.
 */
@RestController
public class CommentsController {

  private final CommentService comments;

  public CommentsController(CommentService comments) {
    this.comments = comments;
  }

  @GetMapping("/api/articles/{slug}/comments")
  public MultipleCommentsResponse list(@PathVariable String slug) {
    return MultipleCommentsResponse.of(comments.list(slug));
  }

  @PostMapping("/api/articles/{slug}/comments")
  public ResponseEntity<CommentView> create(
      @AuthenticationPrincipal User current,
      @PathVariable String slug,
      @RequestBody(required = false) CreateCommentRequest request) {
    CommentDetails created =
        comments.create(current, slug, request == null ? null : request.body());
    URI location =
        ServletUriComponentsBuilder.fromCurrentContextPath()
            .path("/comments/{id}")
            .buildAndExpand(created.comment().getId())
            .toUri();
    return ResponseEntity.created(location).body(CommentView.of(created));
  }

  @DeleteMapping("/api/articles/{slug}/comments/{id}")
  public ResponseEntity<Void> delete(
      @AuthenticationPrincipal User current, @PathVariable String slug, @PathVariable String id) {
    comments.delete(current, slug, commentId(id));
    return ResponseEntity.noContent().build();
  }

  @GetMapping("/comments")
  public void topLevelIndex() {
    throw noArticle();
  }

  @PostMapping("/comments")
  public void topLevelCreate() {
    throw noArticle();
  }

  @DeleteMapping("/comments/{id}")
  public void topLevelDestroy(@PathVariable String id) {
    throw noArticle();
  }

  /** A comment id from the path; one that is not a number names no comment (null). */
  private static Long commentId(String id) {
    try {
      return Long.valueOf(id);
    } catch (NumberFormatException e) {
      return null;
    }
  }

  private static ResponseStatusException noArticle() {
    return new ResponseStatusException(HttpStatus.NOT_FOUND, "No article slug on this route");
  }
}
