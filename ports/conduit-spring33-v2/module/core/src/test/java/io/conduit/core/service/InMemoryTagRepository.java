package io.conduit.core.service;

import io.conduit.core.model.Tag;
import io.conduit.core.repository.TagRepository;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

/** In-memory fake of the tag repository port. */
class InMemoryTagRepository implements TagRepository {

  final List<Tag> saved = new ArrayList<>();
  private long lastId;

  @Override
  public List<String> findAllNames() {
    return saved.stream().map(Tag::getName).toList();
  }

  @Override
  public Optional<Tag> findByName(String name) {
    return saved.stream().filter(t -> Objects.equals(t.getName(), name)).findFirst();
  }

  @Override
  public Tag save(Tag tag) {
    if (tag.getId() == null) {
      InMemoryArticleRepository.assignId(tag, ++lastId);
    }
    saved.add(tag);
    return tag;
  }
}
