package io.conduit.core.service;

import io.conduit.core.repository.TagRepository;
import java.util.List;

/** Tag reads: the tag listing returns every tag name (RULE-049). */
public class TagService {

  private final TagRepository tags;

  public TagService(TagRepository tags) {
    this.tags = tags;
  }

  public List<String> allNames() {
    return tags.findAllNames();
  }
}
