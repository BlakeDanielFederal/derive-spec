package io.conduit.core.service;

import io.conduit.core.repository.TagRepository;
import jakarta.transaction.Transactional;
import java.util.List;

/** The tag names, sorted by name as legacy lists them. */
public class TagService {

  private final TagRepository tags;

  public TagService(TagRepository tags) {
    this.tags = tags;
  }

  @Transactional
  public List<String> allNames() {
    return tags.findAllNames();
  }
}
