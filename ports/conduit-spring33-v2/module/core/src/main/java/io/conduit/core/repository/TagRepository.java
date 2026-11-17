package io.conduit.core.repository;

import io.conduit.core.model.Tag;
import java.util.List;
import java.util.Optional;

/** Port for tag storage; implemented by the persistence module. */
public interface TagRepository {

  /** The names of all tags. */
  List<String> findAllNames();

  Optional<Tag> findByName(String name);

  Tag save(Tag tag);
}
