package io.conduit.api.controller;

import io.conduit.api.response.TagsResponse;
import io.conduit.core.service.TagService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * The public tag list (RULE-049, RULE-060): every tag name, no credentials needed. It is the only
 * tag route, also at the root-level {@code /tags} path (RULE-052).
 */
@RestController
public class TagsController {

  private final TagService tags;

  public TagsController(TagService tags) {
    this.tags = tags;
  }

  @GetMapping({"/api/tags", "/tags"})
  public TagsResponse list() {
    return new TagsResponse(tags.allNames());
  }
}
