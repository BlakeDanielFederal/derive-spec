package io.conduit.core.repository;

import java.util.List;

/** Port for tag storage; implemented by the persistence module. */
public interface TagRepository {

  /** The names of all tags. */
  List<String> findAllNames();
}
