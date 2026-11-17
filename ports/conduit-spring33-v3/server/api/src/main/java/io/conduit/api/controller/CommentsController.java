package io.conduit.api.controller;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

/**
 * Comments. So far only the top-level {@code /comments} routes legacy exposes (RULE-040): they need
 * a token, and since they carry no article slug they never find the article, so they answer 404.
 * The article-scoped comment endpoints belong to the comments change.
 */
@RestController
public class CommentsController {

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

  private static ResponseStatusException noArticle() {
    return new ResponseStatusException(HttpStatus.NOT_FOUND, "No article slug on this route");
  }
}
