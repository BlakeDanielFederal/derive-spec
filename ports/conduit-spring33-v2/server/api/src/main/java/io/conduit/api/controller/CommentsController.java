package io.conduit.api.controller;

import io.conduit.api.error.ErrorResponse;
import io.conduit.api.request.CreateCommentRequest;
import io.conduit.api.response.CommentView;
import io.conduit.api.response.MultipleCommentsResponse;
import io.conduit.core.error.NotFoundException;
import io.conduit.core.error.ValidationException;
import io.conduit.core.model.User;
import io.conduit.core.service.CommentDetails;
import io.conduit.core.service.CommentService;
import java.net.URI;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

/**
 * Comments under an article slug (RULE-051: list, create and delete only; every route needs a
 * token). Create answers 201 with the bare comment and a Location of {@code /comments/{id}}; delete
 * answers 204. On these routes an unknown article, or a comment the current user did not write,
 * answers 404 (legacy's not-found handling here), unlike the article routes. Legacy also routes the
 * root-level {@code /comments} paths to the same actions without an article slug (RULE-052), so
 * they always find no article.
 */
@RestController
public class CommentsController {

  private final CommentService comments;

  public CommentsController(CommentService comments) {
    this.comments = comments;
  }

  @GetMapping("/api/articles/{slug}/comments")
  public MultipleCommentsResponse list(@PathVariable String slug) {
    return new MultipleCommentsResponse(comments.list(slug).stream().map(CommentView::of).toList());
  }

  @PostMapping("/api/articles/{slug}/comments")
  public ResponseEntity<CommentView> create(
      @AuthenticationPrincipal User user,
      @PathVariable String slug,
      @RequestBody(required = false) CreateCommentRequest request) {
    CommentDetails created = comments.create(slug, user, request == null ? null : request.body());
    URI location =
        ServletUriComponentsBuilder.fromCurrentContextPath()
            .path("/comments/{id}")
            .buildAndExpand(created.comment().getId())
            .toUri();
    return ResponseEntity.created(location).body(CommentView.of(created));
  }

  @DeleteMapping("/api/articles/{slug}/comments/{id}")
  @ResponseStatus(HttpStatus.NO_CONTENT)
  public void delete(
      @AuthenticationPrincipal User user, @PathVariable String slug, @PathVariable Long id) {
    comments.delete(slug, user, id);
  }

  /** RULE-052: {@code GET /comments}, legacy's index action without an article slug. */
  @GetMapping("/comments")
  public MultipleCommentsResponse rootList() {
    throw new NotFoundException("article");
  }

  /** RULE-052: {@code POST /comments}, legacy's create action without an article slug. */
  @PostMapping("/comments")
  public void rootCreate() {
    throw new NotFoundException("article");
  }

  /** RULE-052: {@code DELETE /comments/{id}}, legacy's destroy action without an article slug. */
  @DeleteMapping("/comments/{id}")
  public void rootDelete() {
    throw new NotFoundException("article");
  }

  /** Unknown article or comment: 404 on the comment routes. */
  @ExceptionHandler(NotFoundException.class)
  ResponseEntity<ErrorResponse> notFound(NotFoundException e) {
    return ResponseEntity.status(HttpStatus.NOT_FOUND).body(new ErrorResponse("Not Found"));
  }

  /** A comment id that is not a number names no comment: 404. */
  @ExceptionHandler(MethodArgumentTypeMismatchException.class)
  ResponseEntity<ErrorResponse> noSuchId(MethodArgumentTypeMismatchException e) {
    return notFound(new NotFoundException("comment"));
  }

  /**
   * A comment without a body: 422 with the bare field map, {@code {"body": ["can't be blank"]}}.
   */
  @ExceptionHandler(ValidationException.class)
  ResponseEntity<Map<String, List<String>>> invalid(ValidationException e) {
    return ResponseEntity.unprocessableEntity().body(e.getErrors());
  }
}
