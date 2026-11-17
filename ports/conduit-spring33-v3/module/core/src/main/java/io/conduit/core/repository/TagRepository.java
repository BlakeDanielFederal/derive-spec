package io.conduit.core.repository;

import io.conduit.core.model.Tag;
import java.util.Optional;

/** Tags storage, implemented by the persistence module. */
public interface TagRepository {

  Optional<Tag> findByName(String name);

  Tag save(Tag tag);
}
