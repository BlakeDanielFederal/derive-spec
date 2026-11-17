package io.conduit.api.controller;

import io.conduit.api.response.TagsResponse;
import io.conduit.core.service.TagService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * The tag list, open to anyone (RULE-042; a token is not even read), at {@code /api/tags} and at
 * the top-level {@code /tags} (RULE-040). Names in name order, as legacy serves them.
 */
@RestController
public class TagsController {

  private final TagService tags;

  public TagsController(TagService tags) {
    this.tags = tags;
  }

  @GetMapping({"/api/tags", "/tags"})
  public TagsResponse index() {
    return new TagsResponse(tags.allNames());
  }
}
