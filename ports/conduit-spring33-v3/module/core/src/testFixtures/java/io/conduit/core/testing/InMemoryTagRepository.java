package io.conduit.core.testing;

import io.conduit.core.model.Tag;
import io.conduit.core.repository.TagRepository;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicLong;

/** In-memory {@link TagRepository} for unit tests. */
public class InMemoryTagRepository implements TagRepository {

  private final List<Tag> rows = new ArrayList<>();
  private final AtomicLong sequence = new AtomicLong();

  @Override
  public Optional<Tag> findByName(String name) {
    return rows.stream().filter(t -> Objects.equals(t.getName(), name)).findFirst();
  }

  @Override
  public Tag save(Tag tag) {
    if (tag.getId() == null) {
      Ids.assign(tag, sequence.incrementAndGet());
      rows.add(tag);
    }
    return tag;
  }

  @Override
  public List<String> findAllNames() {
    return rows.stream().map(Tag::getName).sorted().toList();
  }

  public void clear() {
    rows.clear();
    sequence.set(0);
  }

  public List<Tag> all() {
    return List.copyOf(rows);
  }
}
